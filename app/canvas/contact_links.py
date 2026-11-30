# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — which pin each test contact sits on (design log §169).

A test contact sits on a connector's pin while its tip is drawn on that pin's
mating face (the female half-circle's centre, the male bar's end), pointing
into it — any connector, any pin, any gender. Worked out from the drawing
whenever it changes (refresh, run with the matings before nets are derived)
and stored per sheet (database/contacts.py).
"""

from __future__ import annotations

import math

TOL_MM = 0.05


def links_on(items) -> dict:
    """{contact item: (connector or device item, pin id, pin number)} for the contacts whose tips sit on a pin."""
    connectors = [it for it in items if it.takes_contacts and it.pin_points()]
    out = {}
    for c in (it for it in items if it.is_test_contact):
        tip, way = c.contact_tip()
        for con in connectors:
            pin_ids = {pp.pin_number: pp.pin_id for pp in con.pin_points()}
            hit = next(((num, pin_ids.get(num)) for num, (face, d, _g) in con.contact_faces().items()
                        if math.hypot(face.x() - tip.x(), face.y() - tip.y()) <= TOL_MM
                        and way.x() * d.x() + way.y() * d.y() <= -0.7), None)
            if hit is not None and hit[1]:
                out[c] = (con, hit[1], hit[0])
                break
    return out


def refresh(scene) -> list[str]:
    """Store the open logical sheet's contact links and mark the contacts; notes for the status bar."""
    from app.canvas.items.placement_item import PlacementItem
    from app.database import contacts as tc
    if not getattr(scene, "sheet_id", None) or getattr(scene, "harness_editor", None) is not None:
        return []
    items = [it for it in scene.items() if isinstance(it, PlacementItem)]
    contacts = [it for it in items if it.is_test_contact]
    if not contacts and not tc.sheet_links(scene.sheet_id):
        return []
    found = links_on(items)
    for c in contacts:
        on = found.get(c)
        text = f"{on[0].placement_data.designation}:{on[2]}" if on else None
        if c.contact_on != text:
            c.prepareGeometryChange()
            c.contact_on = text
            c.update()
    on, off = tc.set_sheet_links(scene.sheet_id, {c.placement_id: (con.placement_id, pin)
                                                 for c, (con, pin, _n) in found.items()})
    by_id = {it.placement_id: it for it in contacts}
    notes = [f"{by_id[p].placement_data.designation} on {by_id[p].contact_on}." for p in sorted(on) if p in by_id]
    notes += [f"{by_id[p].placement_data.designation} off its pin." for p in sorted(off) if p in by_id]
    return notes


# ── A test point on a device pin takes its wires (§176) ─────────────────────

def _close(a, b) -> bool:
    return math.hypot(a.x - b.x, a.y - b.y) <= TOL_MM


def _moved_end(points: list, pin, end) -> list:
    """A wire's points starting at the device pin `pin`, now starting at the contact's wire end `end`."""
    from app.models.net import Point
    rest = points[1:]
    if not rest:
        return [end]
    q = rest[0]
    dx, dy = end.x - pin.x, end.y - pin.y
    along = (q.x - pin.x) * dx + (q.y - pin.y) * dy
    same_line = abs((q.x - pin.x) * dy - (q.y - pin.y) * dx) < 1e-6
    if same_line and along >= dx * dx + dy * dy - 1e-9:
        return [end] + rest                       # the first leg ran out through the contact: it is shortened
    horizontal = abs(dy) < 1e-9
    elbow = Point(q.x, end.y) if horizontal else Point(end.x, q.y)
    out = [end] + ([elbow] if not (_close(elbow, end) or _close(elbow, q)) else []) + rest
    return out


def take_wires(scene) -> list[tuple[str, str, int]]:
    """
    A device pin holds wires or a test contact, never both (§176): a wire still
    ending on a device pin that has a contact on it moves to the contact's
    wire end — the same wire (its ID, net, type, harness); only its first leg
    changes. Returns (contact, device pin "R2:1", segment id) for each wire moved.
    """
    from dataclasses import replace

    from PySide6.QtCore import QPointF

    from app.canvas.items.placement_item import PlacementItem
    from app.canvas.items.wire_item import WireItem
    from app.database import net_queries as nq
    from app.models.net import Point
    items = [it for it in scene.items() if isinstance(it, PlacementItem)]
    found = [(c, on) for c, on in links_on(items).items() if not on[0].is_connector]
    moved: list[tuple[str, str, int]] = []
    if not found:
        return moved
    wires = [w for w in scene.items() if isinstance(w, WireItem) and w.segment.points]

    def scene_point(item, x: float, y: float) -> Point:
        p = item.mapToScene(QPointF(x, y))
        return Point(round(p.x(), 6), round(p.y(), 6))
    for c, (dev, pin_id, number) in found:
        pp = next((p for p in dev.pin_points() if p.pin_id == pin_id), None)
        if pp is None or not c.pin_points():
            continue
        pin = scene_point(dev, pp.x, pp.y)
        cp = c.pin_points()[0]
        end = scene_point(c, cp.x, cp.y)
        for w in wires:
            seg = w.segment
            if seg.locked:
                continue                      # a device's own conductor stays on its pin
            pts = list(seg.points)
            if _close(pts[0], pin):
                new = _moved_end(pts, pin, end)
            elif _close(pts[-1], pin):
                new = list(reversed(_moved_end(list(reversed(pts)), pin, end)))
            else:
                continue
            nq.update_wire_segment_points(seg.id, new)
            w.update_points(replace(seg, points=new))
            moved.append((c.placement_data.designation, f"{dev.placement_data.designation}:{number}", seg.id))
    return moved
