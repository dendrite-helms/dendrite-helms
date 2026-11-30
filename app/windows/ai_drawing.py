# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — the AI's drawing operations (Phase 10c, design log §153).

What Claude Code creates on logical sheets, through the window's own place
and draw-wire paths (so the same rules hold as for the place tool and the
wire tool):

    place_item              an item from the library, placed in free space
                            beside the items it will connect to (`near`),
                            never on top of anything
    connect                 a wire between two pins on one sheet, routed
                            with right angles around the items and under the
                            wire rules; no clean path → refused
    connect_across_sheets   a pair of sheet ports with one name, one wire on
                            each sheet from the pin to its port
    create_sheet            a new logical sheet
    move_to_sheet           items moved to another logical sheet, into free
                            space; wires to items that stay continue through
                            sheet port pairs (§157)

They need the sheet's drawing (item sizes, pin positions, wires), so they
take the window; they open the sheet they work on. Refusals are
operations.OperationRefused, as for the other operations. Harness sheets
are not drawn on here (later, §153).
"""

from __future__ import annotations

import inspect
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from PySide6.QtCore import QPointF, QRectF

from app.database import operations as ops
from app.database.connection import db
from app.database.operations import Change, OperationRefused
from app.models.net import Point

if TYPE_CHECKING:
    from app.canvas.sheet_scene import PinHit

PLACEABLE = ("connector", "device", "splice", "device_assembly", "cable_assembly", "busbar", "test_contact")
GAP_MM = 15.0                 # between a new item and what it is placed beside
CLEAR_MM = 3.0                # free margin around a new item
STEP_MM = 5.0                 # the search grid for free space
STUB_MM = 5.0                 # a wire leaves its pin straight out this far before turning
LABEL_BAND_MM = (130.0, 14.0)  # the sheet label, bottom right of the frame: kept free


# ── Finding things ──────────────────────────────────────────────────────────

def _sheet(name: str) -> dict:
    from app.ai_access.tools import ToolRefusal, _find_sheet
    try:
        s = _find_sheet(name)
    except ToolRefusal as exc:
        raise OperationRefused(str(exc)) from None
    if s["sheet_type"] == "harness":
        raise OperationRefused(f'"{s["name"]}" is a harness sheet: Claude Code places and draws on logical '
                               "sheets only (drawing on harness sheets comes later).")
    return s


def _open(win, sheet_id: int) -> None:
    from app.database import revisions
    locked = revisions.lock_refusal(sheet_id)       # a released, locked sheet is not drawn on (§160)
    if locked:
        raise OperationRefused(locked)
    if win._current_sheet_id != sheet_id or win._scene is None:
        win._open_sheet(sheet_id)
    if win._scene is None or win._current_sheet_id != sheet_id:
        raise OperationRefused("Dendrite could not open that sheet.")


def _placement_items(win, instance_ids: set[int]) -> list:
    from app.canvas.items.placement_item import PlacementItem
    return [it for it in win._scene.items() if isinstance(it, PlacementItem) and it.instance_id in instance_ids]


def _family(instance_id: int) -> set[int]:
    """The item and its parts (built-in, cable ends, fitted, joint)."""
    return {instance_id} | {r["id"] for r in db.fetchall(
        "SELECT id FROM component_instances WHERE parent_instance_id = ?", (instance_id,))}


def _body(item) -> QRectF:
    """An item's symbol on the sheet (not its texts)."""
    return item.mapToScene(item._symbol_bounds()).boundingRect()


def _obstacle(item) -> QRectF:
    """What a wire may not cross: the drawn symbol only — a connector's spine and pin stubs, a box, a splice dot
    (not the label band _body keeps free when placing)."""
    if item.is_connector:
        return item.mapToScene(item._body_rect.adjusted(-1.0, -0.5, 2.0, 0.5)).boundingRect()
    if item.is_splice:
        return item.mapToScene(QRectF(-2.0, -2.0, 4.0, 4.0)).boundingRect()
    return _body(item)


def _root_family(instance_id: int) -> set[int]:
    """The item a pin belongs to, with the device it is part of and that device's other parts."""
    r = db.fetchone("SELECT parent_instance_id FROM component_instances WHERE id = ?", (instance_id,))
    return _family(r["parent_instance_id"] if r and r["parent_instance_id"] else instance_id)


def _is_splice(instance_id: int) -> bool:
    r = db.fetchone("SELECT c.component_type FROM component_instances ci JOIN components c ON c.id = ci.component_id "
                    "WHERE ci.id = ?", (instance_id,))
    return r is not None and r["component_type"] == "splice"


def _pin(ref: str) -> tuple[int, str, str]:
    """ "X80:1" → (instance id, designation, pin number); a splice "S1" or "S1:<any>" → (…, "") — a new port."""
    text = (ref or "").strip()
    if ":" not in text:
        it = ops._item(text) if text else None
        if it is not None and _is_splice(it["id"]):
            return it["id"], it["designation"], ""
        raise OperationRefused(f'"{ref}": a pin is written item:pin, e.g. "X80:1" (a splice: "S1").')
    designation, number = (t.strip() for t in text.rsplit(":", 1))
    it = ops._item(designation)
    if _is_splice(it["id"]):
        return it["id"], it["designation"], ""     # each wire gets a port of its own, as drawn by hand
    pins = {r["pin_number"].lower(): r["pin_number"] for r in db.fetchall(
        "SELECT p.pin_number FROM pins p JOIN component_instances ci ON ci.component_id = p.component_id "
        "WHERE ci.id = ? UNION SELECT pin_number FROM pins WHERE instance_id = ?", (it["id"], it["id"]))}
    if number.lower() not in pins and pins:
        raise OperationRefused(f"{it['designation']} has no pin {number}. Its pins: "
                               + ", ".join(sorted(pins.values(), key=ops_natural)) + ".")
    return it["id"], it["designation"], pins.get(number.lower(), number)


def ops_natural(text: str):
    import re
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", text)]


def _sheets_of(instance_id: int) -> list[int]:
    return [r["sheet_id"] for r in db.fetchall(
        "SELECT DISTINCT p.sheet_id FROM placements p JOIN sheets s ON s.id = p.sheet_id "
        "WHERE p.instance_id = ? AND s.sheet_type != 'harness' ORDER BY p.is_main DESC, p.id", (instance_id,))]


def _sheet_name(sheet_id: int) -> str:
    r = db.fetchone("SELECT name FROM sheets WHERE id = ?", (sheet_id,))
    return r["name"] if r else "?"


# ── Free space ──────────────────────────────────────────────────────────────

def _occupied(win, but: set[int]) -> list[QRectF]:
    """What is drawn on the open sheet (items, wire legs, labels, ports, junctions), but `but`'s items."""
    from app.canvas.items.placement_item import PlacementItem
    from app.canvas.items.wire_item import WireItem
    owned = _owned_connections(but)
    out: list[QRectF] = []
    for it in win._scene.items():
        if isinstance(it, PlacementItem):
            if it.instance_id not in but:
                out.append(it.sceneBoundingRect())
        elif isinstance(it, WireItem):
            if it.segment.connection_id in owned:
                continue
            pts = it.segment.points
            for a, b in zip(pts, pts[1:]):
                out.append(QRectF(QPointF(min(a.x, b.x), min(a.y, b.y)),
                                  QPointF(max(a.x, b.x), max(a.y, b.y))).adjusted(-1.5, -1.5, 1.5, 1.5))
        # By type alone: these are always top-level. Never it.parentItem() on a top-level item — with
        # PySide6 6.10 that hands the item to Python, which deletes it when the loop moves on (found 2026-11-18).
        elif type(it).__name__ in ("NetLabelItem", "SheetPortItem", "JunctionItem"):
            out.append(it.sceneBoundingRect())
    block = win._scene.title_block_rect()
    if block is not None:                     # nothing is placed on the title block (§159)
        out.append(block)
    return out


def _owned_connections(instance_ids: set[int]) -> set[int]:
    if not instance_ids:
        return set()
    marks = ",".join("?" * len(instance_ids))
    return {r["id"] for r in db.fetchall(f"SELECT id FROM wire_connections WHERE owner_instance_id IN ({marks})",
                                         tuple(instance_ids))}


def _drawing_area(scene) -> QRectF:
    left, top, right, bottom = scene.frame.inner
    return QRectF(left + 2, top + 2, right - left - 4, bottom - top - 4)


def _free_spot(win, size: QRectF, beside: QRectF | None, taken: list[QRectF]) -> QPointF | None:
    """The top-left corner for a box of `size` in free space: right of `beside` first, then around it."""
    area = _drawing_area(win._scene)
    w, h = size.width() + 2 * CLEAR_MM, size.height() + 2 * CLEAR_MM
    label = QRectF(area.right() - LABEL_BAND_MM[0], area.bottom() - LABEL_BAND_MM[1], *LABEL_BAND_MM)
    blocked = taken + [label]
    if beside is not None:
        target = QPointF(beside.right() + GAP_MM, beside.center().y() - h / 2)
    else:
        target = QPointF(area.left() + 4 * GAP_MM, area.top() + 2 * GAP_MM)   # room for wires and ports
    best = None
    best_d = None
    max_r = int(max(area.width(), area.height()) / STEP_MM) + 1
    for r in range(0, max_r):
        for i in range(-r, r + 1):
            for j in (-r, r) if abs(i) != r else range(-r, r + 1):
                x = round((target.x() + i * STEP_MM) / STEP_MM) * STEP_MM
                y = round((target.y() + j * STEP_MM) / STEP_MM) * STEP_MM
                box = QRectF(x, y, w, h)
                if not area.contains(box) or any(box.intersects(b) for b in blocked):
                    continue
                d = (x - target.x()) ** 2 + (y - target.y()) ** 2
                if beside is not None and x + w <= beside.left():
                    d *= 1.5                  # left of what it connects to: only when the right is full
                if best_d is None or d < best_d:
                    best, best_d = QPointF(x + CLEAR_MM, y + CLEAR_MM), d
        if best is not None and r * STEP_MM > (best_d ** 0.5 if best_d else 0) + STEP_MM:
            break
    return best


# ── place_item ──────────────────────────────────────────────────────────────

def place_item(win, component: str, sheet: str, designation: str | None = None,
               near: list[str] | None = None, harness: str | None = None,
               vehicle_section: str | None = None, to: dict | None = None,
               leave_out: list[str] | None = None, count: int | None = None,
               rotate: int | None = None, mirror: bool | None = None) -> list[Change]:
    """Place an item from the library on a logical sheet, in free space beside the items in near (it will connect to), or at a place as move_items' to; leave_out: built-in connectors not drawn ("C2"), still part of the device; count: a test contact set's number of contacts (TP1.1 …, then put_contact); rotate 0/90/180/270 (clockwise, from the library's drawing) and mirror turn it."""
    from app.canvas import parts_placing as parts
    from app.database import component_queries as cq
    from app.database import instance_queries as iq
    from app.database import net_queries as nq
    from app.models.device_parts import device_assembly
    from app.models.instance import InstanceData
    s = _sheet(sheet)
    row = db.fetchone("SELECT id FROM components WHERE (lower(name) = lower(?) OR lower(part_number) = lower(?)) "
                      f"AND component_type IN ({','.join('?' * len(PLACEABLE))})",
                      (component.strip(), component.strip(), *PLACEABLE))
    if row is None:
        raise OperationRefused(f'No placeable component "{component}" in the library — connectors, devices, '
                               "splices, busbars, device and cable assemblies (search_library finds them).")
    comp = cq.get_component(row["id"])
    assert comp is not None
    problem = parts.placing_problem(comp.id)
    if problem:
        raise OperationRefused(problem)
    if (harness is not None) and (vehicle_section is not None):
        raise OperationRefused("Give harness or vehicle_section, not both.")
    if to and near:
        raise OperationRefused("Give near or to, not both.")
    if leave_out is not None and not isinstance(leave_out, list):
        raise OperationRefused('leave_out: a list of the device\'s built-in connector slots, e.g. ["C2"].')
    desig = ops.check_designation(0, designation) if designation else iq.auto_designate(comp.id)
    inst = InstanceData(component_id=comp.id, designation=desig,
                        harness_id=ops._harness(harness)[0] if harness else None,
                        vehicle_section_id=ops._section(vehicle_section)[0] if vehicle_section else None)
    if comp.component_type == "device_assembly":
        inst.assembly_component_id = comp.id
        inst.component_id = device_assembly(comp.attributes).device_id or comp.id
    _open(win, s["id"])
    beside = None
    if near:
        rects = []
        for d in near:
            it = ops._item(d)
            items = _placement_items(win, {it["id"]})
            if not items:
                where = ", ".join(_sheet_name(x) for x in _sheets_of(it["id"])) or "no sheet"
                raise OperationRefused(f"{it['designation']} is not on {s['name']} (it is on {where}): "
                                       "place the new item on that sheet, or connect across sheets.")
            rects += [_body(i) for i in items]
        beside = rects[0]
        for r in rects[1:]:
            beside = beside.united(r)
    if count is not None and comp.component_type != "test_contact":
        raise OperationRefused("count is for a test contact set only.")
    from app.windows import ai_layout
    rotate, mirror = ai_layout.check_turn(rotate, mirror)
    if (rotate is not None or mirror is not None) and comp.component_type in ("test_contact", "cable_assembly"):
        raise OperationRefused("rotate / mirror: a set's contacts or an assembly's ends are turned one by one "
                               "with move_items.")
    try:
        iq.create_instance(inst)
        if comp.component_type == "test_contact":        # the set's contacts (§169)
            from app.database.contacts import make_contacts
            make_contacts(inst, int(count or 1))
    except (TypeError, ValueError) as exc:
        raise OperationRefused(str(exc)) from None
    # Placed off the page first, to see how much room it and its parts take; then moved into free space.
    page = win._scene.page_rect
    probe = QPointF(page.right() + 2000, page.bottom() + 2000)
    win._put_on_sheet(comp, inst, probe.x(), probe.y())
    left_out = _leave_out(win, inst.id, desig, leave_out or [])
    turned = ai_layout.turn(win, inst.id, rotate, mirror)   # off the page, before it is measured (§176, 14b)
    family = _family(inst.id)
    mine = _placement_items(win, family)
    if not mine and comp.component_type != "cable_assembly":
        raise OperationRefused(f"{desig} could not be placed.")
    from app.canvas.items.wire_item import WireItem
    owned = _owned_connections(family)
    shapes = [it.sceneBoundingRect() for it in mine] + [
        it.sceneBoundingRect() for it in win._scene.items()
        if isinstance(it, WireItem) and it.segment.connection_id in owned]
    if not shapes:
        raise OperationRefused(f"{desig} could not be placed.")
    footprint = shapes[0]
    for r in shapes[1:]:
        footprint = footprint.united(r)
    if to:
        from app.windows import ai_layout
        dx, dy, _words = ai_layout.offset_for(win, footprint, to, family, desig)
        grid = win._scene.snap_grid_mm or 0.5
        dx, dy = round(dx / grid) * grid, round(dy / grid) * grid
        why = ai_layout._move_refusal(win, mine, dx, dy)
        if why:
            raise OperationRefused(f"{desig} not placed there: {why}.")
    else:
        spot = _free_spot(win, footprint, beside, _occupied(win, family))
        if spot is None:
            raise OperationRefused(_no_room(win, comp, desig, footprint, s))
        dx, dy = spot.x() - footprint.left(), spot.y() - footprint.top()
    marks = ",".join("?" * len(family))
    for r in db.fetchall(f"SELECT id, x_mm, y_mm FROM placements WHERE sheet_id = ? AND instance_id IN ({marks})",
                         (s["id"], *family)):
        iq.update_placement_position(r["id"], r["x_mm"] + dx, r["y_mm"] + dy)
    for seg in nq.get_wire_segments_for_sheet(s["id"]):
        if seg.connection_id in owned:
            nq.update_wire_segment_points(seg.id, [Point(p.x + dx, p.y + dy) for p in seg.points])
    for r in db.fetchall(f"SELECT m.id, m.x_mm, m.y_mm FROM cable_markers m JOIN cables c ON c.id = m.cable_id "
                         f"WHERE m.sheet_id = ? AND c.owner_instance_id IN ({marks})", (s["id"], *family)):
        db.execute("UPDATE cable_markers SET x_mm = ?, y_mm = ? WHERE id = ?", (r["x_mm"] + dx, r["y_mm"] + dy, r["id"]))
    db.commit()
    win._open_sheet(s["id"])
    where = f" beside {', '.join(near)}" if near else ""
    if left_out:
        where += f"; {', '.join(left_out)} not drawn (part of {desig}, in the Device Tree)"
    if comp.component_type == "test_contact":
        n = int(count or 1)
        where += f": {n} contact{'s' if n != 1 else ''} {desig}.1" + (f"–{desig}.{n}" if n > 1 else "")
    return [Change("add", f"Placed {desig} ({comp.name}) on {s['name']}{turned}{where}", [desig])]


def _no_room(win, comp, desig: str, footprint: QRectF, sheet: dict) -> str:
    """Why an item does not fit, and what helps (§169 point 6c)."""
    from app.database import drawn_symbols as ds
    from app.models import device_parts as dp
    size = f"{footprint.width():.0f} × {footprint.height():.0f} mm"
    area = _drawing_area(win._scene)
    helps = []
    text = f"No free space on {sheet['name']} for {desig} ({comp.name}, {size})"
    if comp.component_type in ("device", "device_assembly") and ds.symbol_of(comp.id) is None:
        n = len([p for p in comp.pins if p.instance_id is None])
        text = (f"{desig} ({comp.name}) is drawn as a box {size}: {n} pins and no drawn symbol, and "
                f"{sheet['name']} has no free space that big (its drawing area is {area.width():.0f} × "
                f"{area.height():.0f} mm)")
        helps.append("a drawn symbol (create_symbol / use_symbol, its connectors on the outline)")
    if footprint.width() > area.width() or footprint.height() > area.height():
        from app.utils.page_sizes import A0, A1, A2, A3, A4
        bigger = next((p.name for p in (A4, A3, A2, A1, A0) if max(p.width_mm, p.height_mm) - 20 > max(
            footprint.width(), footprint.height()) and p.width_mm * p.height_mm > sheet["page_width_mm"]
            * sheet["page_height_mm"]), None)
        helps.append(f"a bigger page ({bigger})" if bigger else "a bigger page")
    else:
        helps.append("making room (move_items), or another sheet")
    if comp.component_type == "device" and dp.device_parts(comp.attributes).builtin:
        helps.append("leaving out built-in connectors (leave_out)")
    return text + " — it fits with " + (helps[0] if len(helps) == 1 else ", ".join(helps[:-1]) + " or "
                                        + helps[-1]) + "."


def _leave_out(win, instance_id: int, desig: str, slots: list[str]) -> list[str]:
    """Built-in connectors of the item just placed, taken off the sheet again: still its parts (§169 point 5)."""
    if not slots:
        return []
    kids = {r["part_slot"].lower(): r for r in db.fetchall(
        "SELECT id, designation, part_slot FROM component_instances WHERE parent_instance_id = ? "
        "AND part_role = 'builtin'", (instance_id,)) if r["part_slot"]}
    gone, ids = [], []
    for slot in slots:
        key = str(slot).strip().lower()
        if key.startswith(desig.lower() + "-"):
            key = key[len(desig) + 1:]
        row = kids.get(key)
        if row is None:
            have = ", ".join(sorted(r["part_slot"] for r in kids.values())) or "none"
            raise OperationRefused(f"leave_out: {desig} has no built-in connector {slot} (it has: {have}).")
        gone.append(row["designation"])
        ids.append(row["id"])
    placements = [it.placement_id for it in _placement_items(win, set(ids))]
    if placements:
        win._delete_placements(placements)
    return gone


# ── connect ─────────────────────────────────────────────────────────────────

def _pin_hit(win, instance_id: int, number: str):
    return next((h for h in win._scene.pin_hits() if h.instance_id == instance_id and h.pin_number == number), None)


def _end_hit(win, instance_id: int, number: str, designation: str, toward=None):
    """
    The pin a wire ends on: the named pin, or for a splice ("" — §169 item 8) a
    new port at its free attach point facing `toward` (a point, or None), as a
    wire drawn onto the dot by hand gets one (wire_links._materialise_splice_ports).
    """
    if number:
        return _pin_hit(win, instance_id, number)
    from app.database import splice_queries as spq
    items = _placement_items(win, {instance_id})
    if not items:
        return None
    item = items[0]
    free = item.free_slots()
    if not free:
        raise OperationRefused(f"{designation} has no free attach point left ({len(item.pin_points())} wires on "
                               "it): use another splice.")
    x, y = _facing_slot(item, free, toward)
    port = spq.create_port(instance_id, x, y)
    item.set_pins(spq.get_ports(instance_id))
    return _pin_hit(win, instance_id, port.pin_number)


def _facing_slot(item, slots, toward) -> tuple[float, float]:
    """Of a splice's attach points, the one facing `toward` (the four on the axes first)."""
    centre = item.mapToScene(QPointF(0, 0))
    tx, ty = (toward.x - centre.x(), toward.y - centre.y()) if toward is not None else (1.0, 0.0)
    n = (tx * tx + ty * ty) ** 0.5 or 1.0

    def score(slot) -> float:
        sp = item.mapToScene(QPointF(*slot)) - centre
        length = (sp.x() ** 2 + sp.y() ** 2) ** 0.5 or 1.0
        straight = 0.15 if abs(slot[0]) < 1e-6 or abs(slot[1]) < 1e-6 else 0.0
        return (sp.x() * tx + sp.y() * ty) / (length * n) + straight
    return max(slots, key=score)


def turn_splice_port(win, hit: PinHit, toward) -> PinHit:
    """
    A wire drawn again from a splice port: the port moves to the free attach
    point facing the wire's other end (or stays), so the wire does not loop
    round the dot from where it was first drawn (§169 item 9c). Returns its pin hit.
    """
    from app.database import splice_queries as spq
    if hit is None or not _is_splice(hit.instance_id):
        return hit
    items = _placement_items(win, {hit.instance_id})
    if not items:
        return hit
    item = items[0]
    port = next((pp for pp in item.pin_points() if pp.pin_id == hit.pin_id), None)
    if port is None:
        return hit
    here = (round(port.x, 6), round(port.y, 6))
    best = _facing_slot(item, item.free_slots() + [here], toward)
    if (round(best[0], 6), round(best[1], 6)) == here:
        return hit
    spq.move_port(hit.pin_id, best[0], best[1])
    item.set_pins(spq.get_ports(hit.instance_id))
    return _pin_hit(win, hit.instance_id, port.pin_number) or hit


def _exit(win, hit, toward=None) -> tuple[int, int]:
    """
    Which way a wire leaves this pin: a device box's pin out of its side; a
    connector's out of its wire side (the side of the bar away from the
    symbol's middle, in the item's own coordinates, then turned with the
    item); a splice's toward the other end.
    """
    items = _placement_items(win, {hit.instance_id})
    item = next((i for i in items if any(p.pin_id == hit.pin_id for p in i.pin_points())), items[0] if items else None)
    if item is None:
        return (1, 0)
    exits = item.box_exits()
    if hit.pin_id in exits:
        return exits[hit.pin_id][1]
    if item.is_splice:
        # Out of the dot the way its port lies (as drawn by hand); a corner port the one of its two
        # ways nearer the other end — so wires on neighbouring ports do not run on top of each other.
        port = next((p for p in item.pin_points() if p.pin_id == hit.pin_id), None)
        centre = item.mapToScene(QPointF(0, 0))
        ox, oy = (hit.x - centre.x(), hit.y - centre.y()) if port is not None else (0.0, 0.0)
        dx, dy = (toward.x - hit.x, toward.y - hit.y) if toward is not None else (ox, oy)
        sx, sy = (1 if ox > 1e-6 else -1 if ox < -1e-6 else 0), (1 if oy > 1e-6 else -1 if oy < -1e-6 else 0)
        if sx and not sy:
            return (sx, 0)
        if sy and not sx:
            return (0, sy)
        if sx and sy:
            return (sx, 0) if abs(dx) >= abs(dy) else (0, sy)
        return (1 if dx >= 0 else -1, 0) if abs(dx) >= abs(dy) else (0, 1 if dy >= 0 else -1)
    pp = next((p for p in item.pin_points() if p.pin_id == hit.pin_id), None)
    if pp is None:
        return (1, 0)
    local = QPointF(-1, 0) if pp.x <= item._body_rect.center().x() else QPointF(1, 0)
    t = item.sceneTransform()
    d = t.map(local) - t.map(QPointF(0, 0))
    return (round(d.x()), round(d.y()))


def _simplify(pts: list[Point]) -> list[Point]:
    out: list[Point] = []
    for p in pts:
        if out and abs(out[-1].x - p.x) < 1e-6 and abs(out[-1].y - p.y) < 1e-6:
            continue
        if len(out) >= 2:
            a, b = out[-2], out[-1]
            if (abs(a.x - b.x) < 1e-6 and abs(b.x - p.x) < 1e-6) or (abs(a.y - b.y) < 1e-6 and abs(b.y - p.y) < 1e-6):
                out[-1] = p
                continue
        out.append(p)
    return out


def _routes(a, ea, b, eb) -> list[list[Point]]:
    """
    Right-angle candidates from pin a (leaving ea) to pin b (leaving eb):
    out of each pin by a stub, then an L, or a Z through a middle line.
    A candidate that doubles back on itself is dropped (it would hide a leg
    under another, and could run back through the pin's own item).
    """
    # Ends close together: the stubs shrink to half the gap they point across, so they do not cross
    # and force a loop (§169 item 9b, found in use: a splice 9–11 mm from a resistor's pin).
    def stub(p, e, q) -> float:
        ahead = (q.x - p.x) * e[0] + (q.y - p.y) * e[1]
        return min(STUB_MM, ahead / 2) if 0 < ahead < 2 * STUB_MM else STUB_MM
    sa, sb = stub(a, ea, b), stub(b, eb, a)
    s = Point(a.x + ea[0] * sa, a.y + ea[1] * sa)
    t = Point(b.x + eb[0] * sb, b.y + eb[1] * sb)
    raw = [[s, Point(t.x, s.y), t], [s, Point(s.x, t.y), t]]
    facing = ea[0] == -eb[0] and ea[1] == -eb[1] and (
        (ea[0] and abs(a.y - b.y) < 1e-6 and (b.x - a.x) * ea[0] > 0)
        or (ea[1] and abs(a.x - b.x) < 1e-6 and (b.y - a.y) * ea[1] > 0))
    if facing:                             # in line and facing each other: straight across
        raw.insert(0, [s, t])
    mid_x, mid_y = (s.x + t.x) / 2, (s.y + t.y) / 2
    for mx in sorted({v + k * STEP_MM for v in (s.x, t.x, mid_x) for k in range(-12, 13)}, key=lambda v: abs(v - mid_x)):
        raw.append([s, Point(mx, s.y), Point(mx, t.y), t])
    for my in sorted({v + k * STEP_MM for v in (s.y, t.y, mid_y) for k in range(-12, 13)}, key=lambda v: abs(v - mid_y)):
        raw.append([s, Point(s.x, my), Point(t.x, my), t])
    # Out further before turning (past a cable bundle beside the pin, round a box): the stub of one end
    # lengthened, then an L or Z to the other.
    for k in range(2, 9):
        for (p0, e0, q0, flip) in ((s, ea, t, False), (t, eb, s, True)):
            far = Point(p0.x + e0[0] * k * STEP_MM, p0.y + e0[1] * k * STEP_MM)
            middles = ([Point(far.x, my) for my in (q0.y, *(q0.y + j * STEP_MM for j in range(-12, 13)))]
                       if e0[0] else [Point(mx, far.y) for mx in (q0.x, *(q0.x + j * STEP_MM for j in range(-12, 13)))])
            for m in middles:
                corner = Point(q0.x, m.y) if e0[0] else Point(m.x, q0.y)
                legs = [p0, far, m, corner, q0]
                raw.append(list(reversed(legs)) if flip else legs)
    out = []
    for r in raw:
        pts = _dedupe([Point(a.x, a.y), *r, Point(b.x, b.y)])
        if _doubles_back(pts):
            continue
        out.append(_simplify(pts))
    return out


def _dedupe(pts: list[Point]) -> list[Point]:
    out: list[Point] = []
    for p in pts:
        if not out or abs(out[-1].x - p.x) > 1e-6 or abs(out[-1].y - p.y) > 1e-6:
            out.append(p)
    return out


def _doubles_back(pts: list[Point]) -> bool:
    """Two legs in a row on one line, the second going back."""
    for p, q, r in zip(pts, pts[1:], pts[2:]):
        d1 = (q.x - p.x, q.y - p.y)
        d2 = (r.x - q.x, r.y - q.y)
        if abs(d1[0] * d2[1] - d1[1] * d2[0]) < 1e-9 and d1[0] * d2[0] + d1[1] * d2[1] < 0:
            return True
    return False


def _leg_hits(a: Point, b: Point, box: QRectF) -> bool:
    leg = QRectF(QPointF(min(a.x, b.x), min(a.y, b.y)), QPointF(max(a.x, b.x), max(a.y, b.y))).adjusted(
        -0.01, -0.01, 0.01, 0.01)
    return leg.intersects(box)


def _cost(pts: list[Point], legs, labels: list[QRectF], wire_legs) -> float:
    """
    Which clean route reads best: short, few bends, few crossings, not
    through item labels, not close alongside another wire (inside a cable's
    bundle, say).
    """
    cost = _length(pts) + 4.0 * (len(pts) - 2)
    for i, (p, q) in enumerate(legs):
        if 0 < i < len(legs) - 1:                 # the first and last start inside their own item's label band
            cost += 15.0 * sum(1 for r in labels if _leg_hits(p, q, r))
        for a, b in wire_legs:
            if _crosses(p, q, a, b):
                cost += 8.0
            else:
                along = _alongside(p, q, a, b)
                if along:                         # on top of / close beside a wire: the less, the better
                    cost += 10.0 + 3.0 * along
    return cost


def _crosses(p: Point, q: Point, a: Point, b: Point) -> bool:
    """A horizontal and a vertical leg crossing in their middles."""
    h1, h2 = abs(p.y - q.y) < 1e-6, abs(a.y - b.y) < 1e-6
    if h1 == h2:
        return False
    (hp, hq), (vp, vq) = ((p, q), (a, b)) if h1 else ((a, b), (p, q))
    return (min(hp.x, hq.x) < vp.x < max(hp.x, hq.x)) and (min(vp.y, vq.y) < hp.y < max(vp.y, vq.y))


def _alongside(p: Point, q: Point, a: Point, b: Point, near: float = 2.5) -> float:
    """How far (mm) two parallel legs run closer than `near` — 0 when not, or not over more than 2 mm."""
    if abs(p.y - q.y) < 1e-6 and abs(a.y - b.y) < 1e-6:
        if abs(p.y - a.y) >= near:
            return 0.0
        lo, hi = max(min(p.x, q.x), min(a.x, b.x)), min(max(p.x, q.x), max(a.x, b.x))
    elif abs(p.x - q.x) < 1e-6 and abs(a.x - b.x) < 1e-6:
        if abs(p.x - a.x) >= near:
            return 0.0
        lo, hi = max(min(p.y, q.y), min(a.y, b.y)), min(max(p.y, q.y), max(a.y, b.y))
    else:
        return 0.0
    return hi - lo if hi - lo > 2.0 else 0.0


def _length(pts: list[Point]) -> float:
    return sum(abs(q.x - p.x) + abs(q.y - p.y) for p, q in zip(pts, pts[1:]))


def _route(win, ha, hb) -> tuple[list[Point] | None, str]:
    """The shortest clean route between two pin hits, or (None, why not)."""
    from app.canvas.items.placement_item import PlacementItem
    from app.canvas.wire_links import new_wire_refusal
    from app.canvas.wire_links import end_key_at, scene_wire_ends
    from app.utils.wire_rules import refusal as overlap_refusal
    scene = win._scene
    ends = _root_family(ha.instance_id) | _root_family(hb.instance_id)
    boxes: list[tuple[QRectF, str]] = []
    own: list[tuple[QRectF, str]] = []
    for it in scene.items():
        if isinstance(it, PlacementItem):
            name = it.placement_data.designation or "an item"
            if it.instance_id in ends:            # its own drawn body, the pins on its edge
                if it.instance_id in (ha.instance_id, hb.instance_id):
                    name = ""                     # a route back through the pin's own item is no way: not named
                own.append((it.mapToScene(it._body_rect).boundingRect().adjusted(0.2, 0.2, -0.2, -0.2), name))
            else:
                boxes.append((_obstacle(it), name))
    from app.canvas.items.wire_item import WireItem
    labels = [it.sceneBoundingRect() for it in scene.items() if isinstance(it, PlacementItem)]
    wire_legs = [(p, q) for it in scene.items() if isinstance(it, WireItem)
                 for p, q in zip(it.segment.points, it.segment.points[1:])]
    clean = []
    blocked: list[tuple[float, set[str]]] = []    # what stopped each route: its length, the names in the way
    for pts in _routes(ha, _exit(win, ha, hb), hb, _exit(win, hb, ha)):
        legs = list(zip(pts, pts[1:]))
        hits = {n for p, q in legs for box, n in boxes if _leg_hits(p, q, box.adjusted(-1, -1, 1, 1))}
        mine = {n for p, q in legs for box, n in own if _leg_hits(p, q, box)}   # never through its own items
        if hits or mine:
            if hits or mine - {""}:
                blocked.append((_length(pts), hits | (mine - {""})))
            continue
        clean.append((_cost(pts, legs, labels, wire_legs), pts))
    first_why = ""
    for _cost_value, pts in sorted(clean, key=lambda c: c[0]):
        why = new_wire_refusal(scene, pts, True)
        if why:
            first_why = first_why or why
            wid = overlap_refusal(pts, (end_key_at(scene, pts[0]), end_key_at(scene, pts[-1])),
                                  scene_wire_ends(scene))
            item = next((w for w in scene.items() if isinstance(w, WireItem) and w.segment_id == wid), None)
            blocked.append((_length(pts), {scene.wire_name(item)} if item is not None else set()))
            continue
        return pts, ""
    return None, _blockers(blocked) or first_why


def _blockers(blocked: list[tuple[float, set[str]]]) -> str:
    """What is in the way of the shortest routes, the most often first (§169 point 6a)."""
    from collections import Counter
    count: Counter[str] = Counter()
    for _length_mm, names in sorted(blocked, key=lambda b: b[0])[:12]:
        count.update(names)
    names = [n for n, _c in sorted(count.items(), key=lambda kv: (-kv[1], ops_natural(kv[0])))][:5]
    if not names:
        return ""
    listed = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]
    return f"the shortest routes are blocked by {listed}"


def _connection_between(a: tuple[int, int], b: tuple[int, int]) -> int | None:
    r = db.fetchone("SELECT id FROM wire_connections WHERE (from_instance_id = ? AND from_pin_id = ? AND "
                    "to_instance_id = ? AND to_pin_id = ?) OR (from_instance_id = ? AND from_pin_id = ? AND "
                    "to_instance_id = ? AND to_pin_id = ?)", (*a, *b, *b, *a))
    return r["id"] if r else None


def connect(win, from_pin: str, to_pin: str) -> list[Change]:
    """A wire between two pins on one logical sheet ("X80:1" to "A10:3"), routed with right angles; refused without a clean path."""
    from app.database.wires import ensure_wire_numbers, wire_label
    ia, da, na = _pin(from_pin)
    ib, dbg, nb = _pin(to_pin)
    if (ia, na) == (ib, nb):
        raise OperationRefused("A wire needs two different pins.")
    common = [s for s in _sheets_of(ia) if s in _sheets_of(ib)]
    if not common:
        wa = ", ".join(_sheet_name(s) for s in _sheets_of(ia)) or "no sheet"
        wb = ", ".join(_sheet_name(s) for s in _sheets_of(ib)) or "no sheet"
        raise OperationRefused(f"{da} ({wa}) and {dbg} ({wb}) are not on one sheet — use connect_across_sheets.")
    sheet_id = win._current_sheet_id if win._current_sheet_id in common else common[0]
    _open(win, sheet_id)
    ha = _pin_hit(win, ia, na) if na else None
    hb = _pin_hit(win, ib, nb) if nb else None
    if (na and ha is None) or (nb and hb is None):
        raise OperationRefused(f"{from_pin} or {to_pin} is not drawn on {_sheet_name(sheet_id)}.")
    if ha is not None and hb is not None and _connection_between((ia, ha.pin_id), (ib, hb.pin_id)) is not None:
        return []                          # connected already

    def centre_of(instance_id: int):
        found = _placement_items(win, {instance_id})
        return Point(found[0].pos().x(), found[0].pos().y()) if found else None
    if ha is None:                         # a splice: a new port facing the other end (§169 item 8)
        ha = _end_hit(win, ia, "", da, Point(hb.x, hb.y) if hb is not None else centre_of(ib))
    if hb is None:
        hb = _end_hit(win, ib, "", dbg, Point(ha.x, ha.y) if ha is not None else None)
    if ha is None or hb is None:
        raise OperationRefused(f"{from_pin} or {to_pin} is not drawn on {_sheet_name(sheet_id)}.")
    na, nb = ha.pin_number, hb.pin_number
    pts, why = _route(win, ha, hb)
    label_a, label_b = f"{da}:{na}", f"{dbg}:{nb}"
    if pts is None:
        raise OperationRefused(f"No clean path from {label_a} to {label_b} on {_sheet_name(sheet_id)}"
                               + (f": {why}" if why else " — items are in the way")
                               + ". Move an item to make room (move_items), or connect through sheet ports.")
    win._on_wire_drawn(pts)
    cid = _connection_between((ia, ha.pin_id), (ib, hb.pin_id))
    if cid is None:
        msg = win.statusBar().currentMessage() or "the wire was not made"
        raise OperationRefused(f"{label_a} → {label_b}: {msg}")
    label = wire_label(ensure_wire_numbers().get(cid)) or "wire"
    return [Change("add", f"Wire {label}: {label_a} → {label_b} on {_sheet_name(sheet_id)}", [label])]


# ── connect_across_sheets ───────────────────────────────────────────────────

def _port_and_wire(win, instance_id: int, number: str, label: str, port_name: str, sheet_id: int) -> str:
    """
    On this sheet: a sheet port in free space near the pin — straight out of
    its wire side first, else around it — and a wire from the pin to it.
    """
    from app.canvas.items.placement_item import PlacementItem
    from app.canvas.items.port_item import SheetPortItem
    from app.canvas.wire_links import new_wire_refusal
    from app.database import net_queries as nq
    from app.models.net import SheetPortData
    _open(win, sheet_id)
    hit = _end_hit(win, instance_id, number, label.split(":")[0])    # a splice: a new port (§169 item 8)
    if hit is None:
        raise OperationRefused(f"{label} is not drawn on {_sheet_name(sheet_id)}.")
    ex, ey = _exit(win, hit)
    stub = Point(hit.x + ex * STUB_MM, hit.y + ey * STUB_MM)
    taken = _occupied(win, set())
    boxes = [_obstacle(it) for it in win._scene.items() if isinstance(it, PlacementItem)
             and it.instance_id not in _root_family(instance_id)]
    area = _drawing_area(win._scene)
    spots = []
    for i in range(-12, 13):
        for j in range(-12, 13):
            x, y = stub.x + i * STEP_MM, stub.y + j * STEP_MM
            ahead = i * ex + j * ey               # how far out of the wire side
            if ahead < 2:
                continue
            spots.append(((abs(i) + abs(j)) - 0.5 * ahead + (0 if (ex and j == 0) or (ey and i == 0) else 2), x, y))
    for _cost, x, y in sorted(spots):
        port = SheetPortData(sheet_id=sheet_id, port_name=port_name, net_name="", direction="bidir",
                             x=round(x / 0.5) * 0.5, y=round(y / 0.5) * 0.5, rotation=180.0 if ex < 0 else 0.0)
        probe = SheetPortItem(port)
        box = probe.mapToScene(probe.boundingRect()).boundingRect()
        if not area.contains(box) or any(box.intersects(b) for b in taken):
            continue
        for bend in (Point(port.x, stub.y), Point(stub.x, port.y)):
            pts = _simplify([Point(hit.x, hit.y), stub, bend, Point(port.x, port.y)])
            if any(_leg_hits(p, q, b.adjusted(-1, -1, 1, 1)) for p, q in list(zip(pts, pts[1:]))[1:] for b in boxes):
                continue
            if new_wire_refusal(win._scene, pts, True):
                continue
            nq.create_sheet_port(port)
            item = SheetPortItem(port)
            item.move_finished.connect(win._on_port_moved)
            item.edit_requested.connect(win._edit_port)
            win._scene.addItem(item)
            win._on_wire_drawn(pts)
            return _sheet_name(sheet_id)
    raise OperationRefused(f"No free space beside {label} on {_sheet_name(sheet_id)} for a sheet port.")


def connect_across_sheets(win, from_pin: str, to_pin: str, port_name: str | None = None) -> list[Change]:
    """Connect pins on two logical sheets through a pair of sheet ports with one name (given, or made from the pins)."""
    ia, da, na = _pin(from_pin)
    ib, dbg, nb = _pin(to_pin)
    sa, sb = _sheets_of(ia), _sheets_of(ib)
    if not sa or not sb:
        raise OperationRefused(f"{da if not sa else dbg} is not placed on a logical sheet.")
    if set(sa) & set(sb):
        raise OperationRefused(f"{da} and {dbg} are on one sheet ({_sheet_name((set(sa) & set(sb)).pop())}) — "
                               "use connect.")
    name = (port_name or f"{da}{'.' + na if na else ''}-{dbg}{'.' + nb if nb else ''}").strip()
    if not name:
        raise OperationRefused("A sheet port needs a name.")
    if ":" in name:
        raise OperationRefused(f'"{name}": a port name has no ":".')
    from app.database import net_queries as nq
    taken = {pt.port_name.lower() for r in db.fetchall("SELECT id FROM sheets") for pt in
             nq.get_sheet_ports_for_sheet(r["id"])}
    if name.lower() in taken:
        raise OperationRefused(f"The port name {name} is in use already: give another port_name.")
    label_a, label_b = (f"{da}:{na}" if na else da), (f"{dbg}:{nb}" if nb else dbg)
    first = _port_and_wire(win, ia, na, label_a, name, sa[0])
    second = _port_and_wire(win, ib, nb, label_b, name, sb[0])
    return [Change("add", f"{label_a} ({first}) → {label_b} ({second}) through the sheet ports {name}",
                   [f"{da}", f"{dbg}"])]


# ── create_sheet ────────────────────────────────────────────────────────────

def create_sheet(win, name: str, page_size: str = "A3") -> list[Change]:
    """A new logical sheet (page size A4, A3, A2, A1, A0 …; landscape)."""
    from app.models.project import project
    from app.utils.page_sizes import STANDARD_SIZES
    new = (name or "").strip()
    if not new:
        raise OperationRefused("A sheet needs a name.")
    same = db.fetchone("SELECT name FROM sheets WHERE lower(name) = lower(?)", (new,))
    if same is not None:
        raise OperationRefused(f"A sheet named '{same['name']}' exists already.")
    size = next((p for p in STANDARD_SIZES if p.name.lower() == (page_size or "A3").strip().lower()), None)
    if size is None:
        raise OperationRefused("page_size is one of: " + ", ".join(p.name for p in STANDARD_SIZES) + ".")
    size = size.landscape() if hasattr(size, "landscape") else size
    sheet_id = project.create_sheet(new, "logical", size.name, size.width_mm, size.height_mm)
    sheet = project.get_sheet(sheet_id)
    if sheet:
        win._sheet_panel.add_sheet(sheet)
    return [Change("add", f"New sheet {new} ({size.name})", [])]


# ── move_to_sheet ───────────────────────────────────────────────────────────

def move_to_sheet(win, items: list[str], sheet: str, near: list[str] | None = None) -> list[Change]:
    """Move items to another logical sheet, into free space (beside the items in near, on that sheet); they take their units along (device parts, mated pairs), wires between them move, wires to items that stay continue through sheet port pairs."""
    from app.database import sheet_moves as sm
    from app.windows import sheet_carry
    if not isinstance(items, list) or not items:
        raise OperationRefused("items: a list of designations to move.")
    target = _sheet(sheet)
    found = [ops._item(d) for d in items]
    sources: set[int] = set()
    for it in found:
        on = _sheets_of(it["id"])
        if not on:
            raise OperationRefused(f"{it['designation']} is not drawn on a logical sheet.")
        if target["id"] in on:
            raise OperationRefused(f"{it['designation']} is on {target['name']} already.")
        sources.add(on[0])
    if len(sources) > 1:
        raise OperationRefused("The items are on different sheets (" + ", ".join(_sheet_name(s) for s in sorted(sources))
                               + ") — move them sheet by sheet.")
    source = sources.pop()
    wanted = {it["id"] for it in found}
    marks = ",".join("?" * len(wanted))
    placements = [r["id"] for r in db.fetchall(
        f"SELECT id FROM placements WHERE sheet_id = ? AND instance_id IN ({marks})", (source, *wanted))]
    plan = sm.plan_move(source, placement_ids=placements)
    why = sm.target_refusal(plan, target["id"])
    if why:
        raise OperationRefused(why)
    _open(win, source)
    shapes = sheet_carry.shapes_of(win._scene, plan)
    footprint = shapes.bounds()
    _open(win, target["id"])
    beside = None
    for d in near or []:
        it = ops._item(d)
        rects = [_body(i) for i in _placement_items(win, {it["id"]})]
        if not rects:
            raise OperationRefused(f"{it['designation']} is not on {target['name']}: near names items on the "
                                   "sheet the items move to.")
        for r in rects:
            beside = r if beside is None else beside.united(r)
    spot = _free_spot(win, footprint, beside, _occupied(win, set()))
    if spot is None:
        raise OperationRefused(f"No free space on {target['name']} for {', '.join(plan.designations)} "
                               f"({footprint.width():.0f} × {footprint.height():.0f} mm) — make room, or use "
                               "another sheet.")
    grid = win._scene.snap_grid_mm or 0.5
    dx = round((spot.x() - footprint.left()) / grid) * grid
    dy = round((spot.y() - footprint.top()) / grid) * grid
    why = sheet_carry.collision(win._scene, shapes, dx, dy)
    if why:
        raise OperationRefused(f"Not moved: {why}.")
    text = sheet_carry.move_now(win, plan, target["id"], dx, dy)
    return [Change("change", " ".join([text, *plan.notes]), list(plan.designations))]


# ── The list ────────────────────────────────────────────────────────────────

WINDOW_OPERATIONS: dict[str, Callable[..., list[Change]]] = {
    "place_item": place_item,
    "connect": connect,
    "connect_across_sheets": connect_across_sheets,
    "create_sheet": create_sheet,
    "move_to_sheet": move_to_sheet,
}
SYMBOL_CHANGES = ("use_symbol", "set_symbol")      # pins move on the sheets: their wires are routed again (§169)
# Operations of operations.py that change what a logical sheet shows: the open sheet is drawn again after them.
DRAWING_CHANGES = ("delete_wire", "delete_item", "separate_from_net", "join_nets", "rename_net", "set_wire",
                   "rename_item", "assign_items")


def signature(name: str) -> str:
    params = [p for p in inspect.signature(WINDOW_OPERATIONS[name]).parameters.values() if p.name != "win"]
    return f"{name}(" + ", ".join(p.name if p.default is inspect.Parameter.empty else f"{p.name}?"
                                  for p in params) + ")"


def summary(name: str) -> str:
    doc = (WINDOW_OPERATIONS[name].__doc__ or "").strip()
    return doc.splitlines()[0].strip() if doc else ""


def resolve_placed(change: Any, placed: dict[int, str], number: int) -> Any:
    """
    "$1" in a change stands for the item placed by change 1 of the same
    change set — its designation is not known before the set runs ("$1:2"
    is its pin 2). Replaced in every text and list of texts of the change.
    """
    import re
    if not isinstance(change, dict):
        return change
    pattern = re.compile(r"^\$(\d+)(?=:|$)")

    def one(value):
        if isinstance(value, str):
            m = pattern.match(value.strip())
            if m is None:
                return value
            n = int(m.group(1))
            if n >= number or n not in placed:
                raise OperationRefused(f"{value.strip()}: ${n} stands for the item placed by change {n} of this "
                                       "change set, and that change placed none" + (" (yet)" if n >= number else "")
                                       + ".")
            return placed[n] + value.strip()[m.end():]
        if isinstance(value, list):
            return [one(v) for v in value]
        return value
    return {k: (v if k == "op" else one(v)) for k, v in change.items()}


def apply(win, change: Any) -> list[Change]:
    """One change: a drawing operation here, else an operation of operations.py."""
    if not isinstance(change, dict) or change.get("op") not in WINDOW_OPERATIONS:
        made = ops.apply(change)
        if isinstance(change, dict) and change.get("op") in DRAWING_CHANGES and win._scene is not None \
                and win._current_sheet_id:
            # The open sheet still shows what the database no longer has (a deleted wire): drawn again
            # before the next change of the set works on it (§169 item 9a, found in use).
            win._open_sheet(win._current_sheet_id)
        if isinstance(change, dict) and change.get("op") in SYMBOL_CHANGES and made:
            from app.windows import ai_layout
            words = ai_layout.reroute_after_symbol_change(win, _symbol_users(change))
            if words:
                from dataclasses import replace
                made[-1] = replace(made[-1], text=made[-1].text + words)
        return made
    name = change["op"]
    fn = WINDOW_OPERATIONS[name]
    args = {k: v for k, v in change.items() if k != "op"}
    params = {k: p for k, p in inspect.signature(fn).parameters.items() if k != "win"}
    unknown = [k for k in args if k not in params]
    missing = [k for k, p in params.items() if p.default is inspect.Parameter.empty and k not in args]
    if unknown or missing:
        raise OperationRefused(f"{signature(name)}: " + "; ".join(
            ([f"unknown {', '.join(unknown)}"] if unknown else []) + ([f"missing {', '.join(missing)}"] if missing else [])))
    return fn(win, **args)


def _symbol_users(change: dict) -> set[int]:
    """The devices whose drawing a use_symbol / set_symbol change altered."""
    if change.get("op") == "use_symbol":
        r = db.fetchone("SELECT id FROM components WHERE lower(name) = lower(?)", (str(change.get("device", "")),))
        return {r["id"]} if r else set()
    from app.database import drawn_symbols as ds
    sym = ds.by_name(str(change.get("symbol", "")))
    if sym is None:
        return set()
    return {r["id"] for r in db.fetchall("SELECT id FROM components WHERE drawn_symbol_id = ?", (sym.id,))}


# The rearranging operations (§169) live in ai_layout, which builds on this module and adds them to
# WINDOW_OPERATIONS when it is loaded — imported here so that they are there whichever is loaded first.
from app.windows import ai_layout as _ai_layout  # noqa: E402, F401
