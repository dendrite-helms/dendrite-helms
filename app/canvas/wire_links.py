# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — keeping drawn wires attached to component pins.

A wire end is attached to a pin when it sits exactly on the pin's position
on the canvas (the wire tool snaps it there). The attachment is stored on
the wire's wire_connection (from = first polyline point, to = last), which
is what terminal assignment, wire lists and current checks read.

  sync_wire_links(scene)  — re-derive every wire's attachments from geometry,
                            then its net (shared pins, splices, junctions, ports)
  follow_pins(scene)      — after placements move / rotate / mirror / resize,
                            drag attached wire ends to their pins' new spots
  snap_to_wire(scene, …)  — where a net label dropped near a wire lands on it

A net label only shows the net of the wire its anchor point lies on; it
never names or joins anything (design log §126).
"""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF

from app.canvas.items.net_label_item import NetLabelItem
from app.canvas.items.wire_item import WireItem
from app.canvas.sheet_scene import PinHit, SheetScene
from app.database import net_queries
from app.database import wire_type_queries as wtq
from app.models.net import Point
from app.utils.wire_geometry import move_end, route_to_box_pin, runs_through_box

_ON_PIN_TOL = 0.01   # mm — a wire end this close to a pin is on it
LABEL_SNAP_RADIUS_MM = 2.0   # a label dropped this close to a wire snaps onto it


def _wire_items(scene: SheetScene) -> list[WireItem]:
    return [it for it in scene.items() if isinstance(it, WireItem)]


def _pin_at(hits: list[PinHit], pt: Point) -> PinHit | None:
    for hit in hits:
        if math.hypot(hit.x - pt.x, hit.y - pt.y) <= _ON_PIN_TOL:
            return hit
    return None


def pin_points(scene: SheetScene) -> list[Point]:
    """Pins and free splice slots: wire ends there terminate, they never merge."""
    return [Point(h.x, h.y) for h in scene.pin_hits() + scene.splice_slot_hits()]


def _splice_items(scene: SheetScene) -> dict:
    from app.canvas.items.placement_item import PlacementItem
    return {it.instance_id: it for it in scene.items()
            if isinstance(it, PlacementItem) and it.is_splice}


def _materialise_splice_ports(scene: SheetScene) -> None:
    """A wire end on a free splice slot gets a new port there."""
    from app.database import splice_queries as spq
    splices = _splice_items(scene)
    if not splices:
        return
    slots = scene.splice_slot_hits()
    for item in _wire_items(scene):
        for pt in (item.segment.points[:1] + item.segment.points[-1:]):
            slot = _pin_at(slots, pt)
            if slot is None:
                continue
            sp_item = splices[slot.instance_id]
            local = sp_item.mapFromScene(QPointF(slot.x, slot.y))
            spq.create_port(slot.instance_id, round(local.x(), 6), round(local.y(), 6))
            sp_item.set_pins(spq.get_ports(slot.instance_id))
            slots = scene.splice_slot_hits()


def _drop_unused_splice_ports(scene: SheetScene) -> None:
    """
    Ports no wire ends on any more are removed again — for every splice, not
    only those on this sheet (a deleted splice placement leaves its wires
    loose, and its ports unused).
    """
    from app.database import splice_queries as spq
    if spq.remove_unused_ports(spq.splice_instance_ids()):
        for inst, item in _splice_items(scene).items():
            item.set_pins(spq.get_ports(inst))


def _closest_on_polyline(points: list[Point], x: float, y: float) -> tuple[Point, float] | None:
    best: tuple[Point, float] | None = None
    for a, b in zip(points, points[1:]):
        dx, dy = b.x - a.x, b.y - a.y
        length2 = dx * dx + dy * dy
        t = 0.0 if length2 == 0 else max(0.0, min(1.0, ((x - a.x) * dx + (y - a.y) * dy) / length2))
        p = Point(a.x + t * dx, a.y + t * dy)
        d = math.hypot(p.x - x, p.y - y)
        if best is None or d < best[1]:
            best = (p, d)
    return best


def snap_to_wire(scene: SheetScene, x: float, y: float,
                 radius: float = LABEL_SNAP_RADIUS_MM) -> Point | None:
    """The nearest point on any wire within radius of (x, y), or None."""
    best: tuple[Point, float] | None = None
    for item in _wire_items(scene):
        hit = _closest_on_polyline(item.segment.points, x, y)
        if hit and hit[1] <= radius and (best is None or hit[1] < best[1]):
            best = hit
    return Point(round(best[0].x, 6), round(best[0].y, 6)) if best else None


def port_net_name(port) -> str:
    """
    The net a sheet port carries — never its port name: a port with none
    names nothing and takes its wire's net (design log §118).
    """
    return port.net_name.strip()


def ports_on_wires(scene: SheetScene) -> dict[int, list[str]]:
    """
    wire_segments id → the nets carried by the sheet ports whose anchor lies
    on it. A port names its wire's net; a port carrying the same net on
    another sheet names that sheet's wire the same, and same-named nets on
    different sheets are one net. Net labels name nothing (design log §126).
    """
    from app.canvas.items.port_item import SheetPortItem
    named = [(it.port_data.x, it.port_data.y, port_net_name(it.port_data)) for it in scene.items()
             if isinstance(it, SheetPortItem) and port_net_name(it.port_data)]
    out: dict[int, list[str]] = {}
    for item in _wire_items(scene):
        for x, y, name in named:
            hit = _closest_on_polyline(item.segment.points, x, y)
            if hit and hit[1] <= _ON_PIN_TOL:
                out.setdefault(item.segment_id, []).append(name)
    return out


def _wires_under_labels(scene: SheetScene) -> set[int]:
    """wire_segments ids with a net label on them: they get a net to show, even on no pin."""
    out: set[int] = set()
    for it in scene.items():
        if isinstance(it, NetLabelItem):
            wire = wire_under_label(scene, it.label_data.x, it.label_data.y, horizontal=not it.is_vertical)
            if wire is not None:
                out.add(wire.segment_id)
    return out


def wire_under_label(scene: SheetScene, x: float, y: float,
                     horizontal: bool | None = None) -> WireItem | None:
    """
    The wire a label anchored at (x, y) sits on, if any. Where wires cross
    there, `horizontal` (the label's direction) prefers the wire running
    the same way — a horizontal label sits on a horizontal leg.
    """
    found = []
    for item in _wire_items(scene):
        hit = _closest_on_polyline(item.segment.points, x, y)
        if hit and hit[1] <= _ON_PIN_TOL:
            if horizontal is None:
                return item
            found.append(item)
    if not found:
        return None

    def runs_that_way(item: WireItem) -> bool:
        pts = item.segment.points
        for a, b in zip(pts, pts[1:]):
            on = _closest_on_polyline([a, b], x, y)
            if on and on[1] <= _ON_PIN_TOL:
                flat = abs(b.y - a.y) < 1e-6
                return flat if horizontal else abs(b.x - a.x) < 1e-6
        return False
    return next((w for w in found if runs_that_way(w)), found[0])


def wires_along(scene: SheetScene, wire: WireItem, x: float, y: float) -> list[WireItem]:
    """
    The other wires lying along the same leg as `wire` at (x, y) — wires
    running together there, e.g. from one pin. A wire merely crossing at
    that point is not one of them.
    """
    from app.utils.wire_rules import _line_key
    hit = _closest_on_polyline(wire.segment.points, x, y)
    if not hit or hit[1] > _ON_PIN_TOL:
        return []

    def leg_line(points: list[Point]):
        best, best_d = None, float("inf")
        for a, b in zip(points, points[1:]):
            dx, dy = b.x - a.x, b.y - a.y
            l2 = dx * dx + dy * dy
            if l2 == 0:
                continue
            t = max(0.0, min(1.0, ((x - a.x) * dx + (y - a.y) * dy) / l2))
            d = math.hypot(a.x + t * dx - x, a.y + t * dy - y)
            if d < best_d:
                best, best_d = _line_key(a, b), d
        return best if best_d <= _ON_PIN_TOL else None

    mine = leg_line(wire.segment.points)
    out = []
    for other in _wire_items(scene):
        if other is wire:
            continue
        line = leg_line(other.segment.points)
        if line is not None and line == mine:
            out.append(other)
    return out


def wires_through(scene: SheetScene, x: float, y: float) -> list[int]:
    """wire_segments ids whose path passes through (x, y), at an end or in the middle."""
    out = []
    for item in _wire_items(scene):
        hit = _closest_on_polyline(item.segment.points, x, y)
        if hit and hit[1] <= _ON_PIN_TOL:
            out.append(item.segment_id)
    return out


def tee_junctions(scene: SheetScene) -> list[tuple[int, int, Point]]:
    """
    Wire pairs joined by the sheet's junctions: (wire, wire, junction point).
    Only stored junctions join wires — wires that merely touch, run along
    each other or cross are not joined. A junction with fewer than two wires
    through it any more (one was deleted or moved away) is removed.
    """
    out: list[tuple[int, int, Point]] = []
    for jid, x, y in net_queries.get_junctions(scene.sheet_id):
        through = wires_through(scene, x, y)
        if len(through) < 2:
            net_queries.delete_junction(jid)
            continue
        for a, b in zip(through, through[1:]):
            out.append((a, b, Point(x, y)))
    return out


def junction_on_wire_middle(scene: SheetScene, pt: Point, exclude: int | None = None) -> bool:
    """pt lies on the middle of an existing wire (not on one of its ends)."""
    for item in _wire_items(scene):
        pts = item.segment.points
        if item.segment_id == exclude or len(pts) < 2:
            continue
        if any(math.hypot(e.x - pt.x, e.y - pt.y) <= _ON_PIN_TOL for e in (pts[0], pts[-1])):
            continue
        hit = _closest_on_polyline(pts, pt.x, pt.y)
        if hit and hit[1] <= _ON_PIN_TOL:
            return True
    return False


def refresh_junction_dots(scene: SheetScene, points: list[Point] | None = None) -> None:
    """One dot per stored junction (drawing only; a junction is not a splice)."""
    from app.canvas.items.junction_item import JunctionItem
    for it in [i for i in scene.items() if isinstance(i, JunctionItem)]:
        scene.removeItem(it)
    for jid, x, y in net_queries.get_junctions(scene.sheet_id):
        scene.addItem(JunctionItem(x, y, jid))


def refresh_label_displays(scene: SheetScene) -> None:
    """
    Show each label's wire net name, wire type and wire ID. Writes nothing,
    except giving a new wire its stable ID number (W00n) the first time.
    """
    from app.database.connection import db
    from app.database.wires import ensure_wire_numbers, wire_label
    if db.fetchone("SELECT 1 FROM wire_connections WHERE wire_number IS NULL LIMIT 1"):
        ensure_wire_numbers()
    info = {
        r["seg_id"]: (r["net_name"] or "", r["wire_type"] or "", wire_label(r["wire_number"]))
        for r in db.fetchall(
            """
            SELECT ws.id AS seg_id, n.name AS net_name, c.name AS wire_type, wc.wire_number
            FROM wire_segments ws
            LEFT JOIN wire_connections wc ON wc.id = ws.connection_id
            LEFT JOIN nets n ON n.id = wc.net_id
            LEFT JOIN components c ON c.id = wc.wire_type_id
            WHERE ws.sheet_id = ?
            """,
            (scene.sheet_id,),
        )
    }
    automatic = {r["seg_id"] for r in db.fetchall(
        "SELECT ws.id AS seg_id FROM wire_segments ws JOIN wire_connections wc ON wc.id = ws.connection_id "
        "JOIN nets n ON n.id = wc.net_id WHERE ws.sheet_id = ? AND n.name_source = 'auto'", (scene.sheet_id,))}
    numbers = {r["seg_id"]: r["wire_number"] or 0 for r in db.fetchall(
        "SELECT ws.id AS seg_id, wc.wire_number FROM wire_segments ws "
        "LEFT JOIN wire_connections wc ON wc.id = ws.connection_id WHERE ws.sheet_id = ?",
        (scene.sheet_id,))}
    for it in scene.items():
        if isinstance(it, NetLabelItem):
            wire = wire_under_label(scene, it.label_data.x, it.label_data.y, horizontal=not it.is_vertical)
            if wire is None:
                it.set_wire_info("", "", "")
                continue
            net = info.get(wire.segment_id, ("", "", ""))[0]
            # Wires running along the same leg here (from a shared pin) are shown
            # too, all in wire-ID order; the net is the one the label sits on.
            here = sorted([wire] + wires_along(scene, wire, it.label_data.x, it.label_data.y),
                          key=lambda w: (numbers.get(w.segment_id, 0), w.segment_id))
            rows = [info.get(w.segment_id, ("", "", "")) for w in here]
            it.set_wire_info(net, rows[0][1], rows[0][2], [(r[2], r[1]) for r in rows[1:]],
                             automatic=wire.segment_id in automatic)
    scene.relayout_labels()
    refresh_wire_conflicts(scene)


def refresh_wire_conflicts(scene: SheetScene) -> list[tuple[int, int]]:
    """
    Colour wires whose ends are on connectors of different harnesses
    (magenta), and wires lying on top of each other against the rule (red).
    Returns the overlapping pairs (wire_segments ids).
    """
    for item in _wire_items(scene):
        conn = (wtq.get_wire_connection(item.segment.connection_id)
                if item.segment.connection_id else None)
        msg = wtq.harness_conflict_message(conn) if conn else ""
        item.set_harness_conflict(bool(msg), f"Not in a harness: this wire {msg}." if msg else "")
    from app.database.wire_rule_queries import sheet_overlaps
    pairs = sheet_overlaps(scene.sheet_id) if scene.sheet_id else []
    partners: dict[int, int] = {}
    for a, b in pairs:
        partners.setdefault(a, b)
        partners.setdefault(b, a)
    for item in _wire_items(scene):
        other = partners.get(item.segment_id)
        item.set_overlap(other is not None,
                         "On top of another wire without splitting to a different pin — "
                         "move one of them (select it, then drag its leg)." if other else "")
    return pairs


def sync_wire_links(scene: SheetScene) -> list[str]:
    """
    Update every wire's pin attachments to match where its ends now are,
    then re-derive nets. Returns net-naming warnings (ports or names that disagree).
    """
    _materialise_splice_ports(scene)
    from app.canvas.matings import refresh_matings
    notes = refresh_matings(scene)          # mated pairs first: nets pass through them (§137)
    from app.canvas.contact_links import refresh as refresh_contacts
    from app.canvas.contact_links import take_wires
    notes += refresh_contacts(scene)        # test contacts on pins, too (§169)
    for contact, pin in dict.fromkeys((c, p) for c, p, _s in take_wires(scene)):   # a device pin's wires (§176)
        notes.append(f"{contact} on {pin}: its wires now start at {contact}.")
    hits = scene.pin_hits()
    for item in _wire_items(scene):
        seg = item.segment
        if not seg.points:
            continue
        start = _pin_at(hits, seg.points[0])
        end = _pin_at(hits, seg.points[-1])
        conn = wtq.link_segment_to_pins(
            seg.id,
            (start.instance_id, start.pin_id) if start else None,
            (end.instance_id, end.pin_id) if end else None,
        )
        if conn is not None and seg.connection_id != conn.id:
            seg.connection_id = conn.id
    mark_extensions(scene)             # a lead's extension is the device's wire (§145)

    warnings = _derive_nets(scene)
    rederive, more = _ports_take_nets(scene)
    if rederive:                       # a port took the connection's net: its wire is renamed
        warnings = _derive_nets(scene)
    warnings = notes + warnings + more
    refresh_junction_dots(scene)
    _drop_unused_splice_ports(scene)
    refresh_label_displays(scene)
    return warnings


def _derive_nets(scene: SheetScene) -> list[str]:
    """Nets from pins, splices, T-junctions and ports; the wire items take theirs."""
    ports = ports_on_wires(scene)
    tees = tee_junctions(scene)
    needs = set(ports) | {seg for (a, b, _pt) in tees for seg in (a, b)} | _wires_under_labels(scene)
    for item in _wire_items(scene):
        if item.segment_id in needs and not item.segment.connection_id:
            item.segment.connection_id = wtq.ensure_segment_connection(item.segment_id).id
    warnings = net_queries.recompute_sheet_nets(
        scene.sheet_id, ports, [(a, b) for (a, b, _pt) in tees])
    nets = {s.id: s for s in net_queries.get_wire_segments_for_sheet(scene.sheet_id)}
    for item in _wire_items(scene):
        fresh = nets.get(item.segment_id)
        if fresh is not None:
            item.segment.connection_id = fresh.connection_id
            item.segment.net_id = fresh.net_id
            item.segment.net_name = fresh.net_name
    return warnings


def _ports_take_nets(scene: SheetScene) -> tuple[bool, list[str]]:
    """
    Sheet ports and their nets (design log §118). A port carrying no net
    (or only an automatic one, Net12) that sits on a wire takes one: the
    wire's net when it has a real name (typed, or from a label), else the
    net its matching ports carry — also onto a wire with no net yet (on no
    pin) — else the wire's automatic net. A port's net then goes to the
    matching ports on other sheets that carry none (or only an automatic
    one), every time, so a net renamed later reaches them too. Returns
    whether a wire's net changed here (derive again) and warnings.
    """
    from app.canvas.items.port_item import SheetPortItem
    from app.database.connection import db
    automatic = net_queries.is_automatic_net_name
    rederive, warnings = False, []
    sources: dict[int, str] | None = None
    for it in scene.items():
        if not isinstance(it, SheetPortItem):
            continue
        port = it.port_data
        carried = port.net_name.strip()
        if carried and not automatic(carried):
            warnings += net_queries.carry_net_to_matching_ports(port)
            continue
        theirs = net_queries.matching_ports_net(port)
        wire = next((w for w in _wire_items(scene)
                     if (hit := _closest_on_polyline(w.segment.points, port.x, port.y))
                     and hit[1] <= _ON_PIN_TOL), None)
        if carried:                                  # an automatic net: a real one replaces it
            net = theirs if theirs and not automatic(theirs) else carried
        elif wire is None:
            continue                                 # on no wire: no net yet (PORT_OPEN)
        else:
            own = wire.segment.net_name if wire.segment.net_id else ""
            if own and sources is None:
                sources = {r["id"]: r["name_source"] for r in db.fetchall(
                    "SELECT id, name_source FROM nets WHERE sheet_id = ?", (scene.sheet_id,))}
            named_here = bool(own) and (sources or {}).get(wire.segment.net_id) != "auto" \
                and not automatic(own)
            net = theirs if theirs and not named_here else own
            if theirs and theirs != net and not automatic(theirs):
                warnings.append(f"Sheet port {port.port_name} carries net {net} here but {theirs} on the "
                                "other sheets — rename one of them (DRC: PORT_NET).")
        if not net:
            continue                                 # a wire with no net, no matching net
        if net != carried:
            rederive |= wire is not None and net != (wire.segment.net_name if wire.segment.net_id else "")
            port.net_name = net
            net_queries.update_sheet_port(port)
            it.refresh()
        warnings += net_queries.carry_net_to_matching_ports(port)
    return rederive, warnings


def _box_exits(scene: SheetScene) -> dict:
    """(instance id, pin id) → (box, outward direction) for every device box's pin on the sheet."""
    from app.canvas.items.placement_item import PlacementItem
    out: dict = {}
    for item in scene.items():
        if isinstance(item, PlacementItem):
            for pin_id, exit_ in item.box_exits().items():
                out[(item.instance_id, pin_id)] = exit_
    return out


def follow_pins(scene: SheetScene) -> list[str]:
    """
    Move each attached wire end to where its pin is now, rerouting the
    polyline to stay orthogonal, then re-sync attachments. Ends whose pin
    is gone (placement deleted) stay where they are and become unattached.
    """
    pins: dict[tuple[int | None, int | None], Point] = {
        (h.instance_id, h.pin_id): Point(h.x, h.y) for h in scene.pin_hits()}
    exits = _box_exits(scene)
    grid = float(getattr(scene, "wire_snap_grid_mm", 0) or getattr(scene, "snap_grid_mm", 0) or 0)
    for item in _wire_items(scene):
        seg = item.segment
        if not seg.connection_id or len(seg.points) < 1:
            continue
        conn = wtq.get_wire_connection(seg.connection_id)
        if conn is None:
            continue
        points = list(seg.points)
        for at_start, inst, pin in (
            (True, conn.from_instance_id, conn.from_pin_id),
            (False, conn.to_instance_id, conn.to_pin_id),
        ):
            target = pins.get((inst, pin))
            if target is None:
                continue
            current = points[0] if at_start else points[-1]
            if math.hypot(current.x - target.x, current.y - target.y) > _ON_PIN_TOL:
                moved = move_end(points, at_start, target)
                box = exits.get((inst, pin))
                if box is not None and runs_through_box(moved, at_start, *box):
                    # a device's pin moved round its box (§142): leave the box outward, round it
                    moved = route_to_box_pin(points, at_start, target, *box, grid=grid,
                                             clearance=max(grid, 2.5)) or moved
                points = moved
        if points != seg.points:
            net_queries.update_wire_segment_points(seg.id, points)
            seg.points = points
            item.update_points(seg)
    return sync_wire_links(scene)



# ═══════════════════════════════════════════════════════════════════
# WIRES ON TOP OF EACH OTHER (utils/wire_rules) — from the drawing
# ═══════════════════════════════════════════════════════════════════

def end_key_at(scene: SheetScene, pt: Point) -> tuple:
    """What a wire end at pt is on: a pin, a sheet port, else just that point."""
    from app.canvas.items.port_item import SheetPortItem
    from app.utils.wire_rules import point_key
    for hit in scene.pin_hits():
        if math.hypot(hit.x - pt.x, hit.y - pt.y) <= _ON_PIN_TOL:
            return ("pin", hit.instance_id, hit.pin_id)
    for item in scene.items():
        if isinstance(item, SheetPortItem) and math.hypot(item.pos().x() - pt.x,
                                                          item.pos().y() - pt.y) <= 0.05:
            return ("port", item.port_data.port_name)
    return point_key(pt)


def scene_wire_ends(scene: SheetScene) -> list:
    """The drawn wires of the open sheet with the keys of their ends (from the drawing)."""
    from app.utils.wire_rules import WireEnds
    out = []
    for item in _wire_items(scene):
        pts = item.segment.points
        if len(pts) >= 2:
            out.append(WireEnds(item.segment_id, pts,
                                (end_key_at(scene, pts[0]), end_key_at(scene, pts[-1]))))
    return out


def contact_pin_refusal(scene: SheetScene, points: list[Point], finished: bool = True) -> str:
    """
    A device pin holds wires or a test contact, never both (§176): a wire may
    not start (or, finished, end) on a device pin that has a contact on it.
    """
    from app.canvas.items.placement_item import PlacementItem
    from app.database import contacts as tc
    links = tc.sheet_links(getattr(scene, "sheet_id", 0) or 0)
    if not links or not points:
        return ""
    taken = {(target, pin): contact for contact, (target, pin) in links.items()}
    items = {it.placement_id: it for it in scene.items() if isinstance(it, PlacementItem)}
    by_instance = {it.instance_id: it for it in items.values()}
    for pt in ([points[0], points[-1]] if finished and len(points) >= 2 else [points[0]]):
        key = end_key_at(scene, pt)
        if key[0] != "pin":
            continue
        dev = by_instance.get(int(key[1]))
        if dev is None or dev.is_connector:
            continue
        contact = taken.get((dev.placement_id, int(key[2])))
        if contact is None:
            continue
        c = items.get(contact)
        name = c.placement_data.designation if c else "a test contact"
        number = next((h.pin_number for h in scene.pin_hits() if h.pin_id == key[2]), "?")
        return (f"Not drawn there: {dev.placement_data.designation}:{number} has a test contact ({name}) — a device "
                f"pin takes a wire or a test contact, not both. Draw the wire to {name} instead.")
    return ""


def part_connector_refusal(scene: SheetScene, points: list[Point], finished: bool = True) -> str:
    """
    Why a wire with these points may not be drawn: it starts (or, finished,
    ends) on a pin of a connector that is part of a device or a cable
    assembly (§146) — or "" if it may. The one exception (§145): a wire
    between a flying lead's loose end and a connector fitted (or free to be
    fitted) to that device — an extension; see lead_fit_plan.
    """
    from app.database.matings import part_connector_refusal as refusal_for
    if finished and len(points) >= 2:
        return lead_fit_plan(scene, points)[0]
    if not points:
        return ""
    key = end_key_at(scene, points[0])
    if key[0] != "pin":
        return ""
    instance_id = int(key[1])
    item = _placement_items(scene).get(instance_id)
    if item is not None and item.placement_data.part_role == "fitted":
        return ""                      # may become an extension: decided where the wire ends
    return refusal_for(instance_id)


def _placement_items(scene: SheetScene) -> dict:
    from app.canvas.items.placement_item import PlacementItem
    return {it.instance_id: it for it in scene.items() if isinstance(it, PlacementItem)}


def lead_ends(scene: SheetScene, but=None) -> list[tuple[Point, int]]:
    """
    Where a wire can take up a device's flying lead: (point, device item id)
    for every pre-wired conductor's loose end, and for the ports of a splice
    such a conductor ends on (the joint replaced by a splice, §145).
    """
    hits = scene.pin_hits()
    items = _placement_items(scene)
    out: list[tuple[Point, int]] = []
    for w in _wire_items(scene):
        seg = w.segment
        if w is but or not seg.locked or len(seg.points) < 2 or seg.owner_instance_id is None:
            continue
        for pt in (seg.points[0], seg.points[-1]):
            hit = _pin_at(hits, pt)
            if hit is None:
                out.append((pt, seg.owner_instance_id))
            elif hit.instance_id in items and items[hit.instance_id].is_splice:
                out += [(Point(h.x, h.y), seg.owner_instance_id) for h in hits
                        if h.instance_id == hit.instance_id and h is not hit]
    return out


def _lead_owner_at(ends: list[tuple[Point, int]], pt: Point) -> int | None:
    return next((owner for p, owner in ends if math.hypot(p.x - pt.x, p.y - pt.y) <= _ON_PIN_TOL), None)


def lead_fit_plan(scene: SheetScene, points: list[Point], wire: WireItem | None = None
                  ) -> tuple[str, int | None, int | None]:
    """
    A wire with these points (one being drawn, or `wire` with an end moved):
    (why it may not be there or "", the device, the connector to fit to it).
    A flying lead ends in a connector that is — or then becomes — a fitted
    part of its device (§145); so does a wire drawn on from the lead's loose
    end (an extension). Any other wire into a part connector is refused (§146).
    """
    from app.database import lead_fitting as lf
    from app.database.matings import part_connector_refusal as refusal_for
    if len(points) < 2:
        return "", None, None
    hits = scene.pin_hits()
    items = _placement_items(scene)
    ends = None
    seg = wire.segment if wire is not None else None
    own = seg.owner_instance_id if seg is not None and seg.locked else None
    conn = (seg.connection_id or 0) if seg is not None else 0
    plan: tuple[str, int | None, int | None] = ("", None, None)
    for here, other in ((points[0], points[-1]), (points[-1], points[0])):
        hit = _pin_at(hits, here)
        item = items.get(hit.instance_id) if hit is not None else None
        if hit is None or item is None or hit.instance_id == own or item.is_splice:
            continue
        pl = item.placement_data
        if own is not None:                               # a flying lead itself
            device = own
            if pl.parent_instance_id == own and pl.part_role != "fitted":
                continue                                  # its own cable's end connector, as made
        else:
            if ends is None:
                ends = lead_ends(scene, but=wire)
            device = _lead_owner_at(ends, other)
            if device is None:
                if pl.part_role:
                    return refusal_for(hit.instance_id), None, None
                continue                                  # an ordinary wire to an ordinary pin
        refusal = lf.fit_refusal(device, hit.instance_id, hit.pin_id, but=conn)
        if refusal:
            return refusal, None, None
        if pl.parent_instance_id != device:
            plan = ("", device, hit.instance_id)
    return plan


def mark_extensions(scene: SheetScene) -> bool:
    """
    Which hand-drawn wires are extensions of a flying lead (§145): from a
    lead's loose end (or the splice it ends on) straight to a pin of a
    connector fitted to the same device. Such a wire is the device's
    (owned, in no harness or wire list) though not locked; one that no
    longer is, is an ordinary wire again. True if anything changed.
    """
    from app.database.connection import db
    hits = scene.pin_hits()
    items = _placement_items(scene)
    ends = lead_ends(scene)
    changed = False
    for w in _wire_items(scene):
        seg = w.segment
        if seg.locked or len(seg.points) < 2 or not seg.connection_id:
            continue
        device = None
        if ends:
            for here, other in ((seg.points[0], seg.points[-1]), (seg.points[-1], seg.points[0])):
                hit = _pin_at(hits, here)
                item = items.get(hit.instance_id) if hit is not None else None
                if item is None or item.placement_data.part_role != "fitted":
                    continue
                owner = _lead_owner_at(ends, other)
                if owner is not None and owner == item.placement_data.parent_instance_id:
                    device = owner
                    break
        if (device, device is not None) != (seg.owner_instance_id, seg.extension):
            db.execute("UPDATE wire_connections SET owner_instance_id = ?, extension = ? WHERE id = ?",
                       (device, 1 if device is not None else 0, seg.connection_id))
            seg.owner_instance_id, seg.extension = device, device is not None
            w.update()
            changed = True
    if changed:
        db.commit()
    return changed


def new_wire_refusal(scene: SheetScene, points: list[Point], finished: bool) -> str:
    """
    While drawing: why the wire drawn so far may not go there (into a
    connector that is part of a device, §146; on top of another wire against
    the rule), or "" if it may.
    """
    from app.database.wires import ensure_wire_numbers, wire_label
    from app.utils.wire_rules import refusal
    msg = part_connector_refusal(scene, points, finished) or contact_pin_refusal(scene, points, finished)
    if msg or len(points) < 2:
        return msg
    start = end_key_at(scene, points[0])
    end = end_key_at(scene, points[-1]) if finished else None
    hit = refusal(points, (start, end), scene_wire_ends(scene))
    if hit is None:
        return ""
    item = next((w for w in _wire_items(scene) if w.segment_id == hit), None)
    number = ensure_wire_numbers().get(item.segment.connection_id or 0) if item else None
    name = wire_label(number) or "another wire"
    if finished:
        return (f"Not drawn there: it would lie on top of {name} without splitting off to a "
                "different pin. Route it another way, or end it on another pin.")
    return (f"Not drawn there: it would lie on top of {name}, which does not start at the same "
            "pin. Wires may only run together from a shared pin.")
