# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — placing an item's parts (Phase 8c-3, design log §141).

When a device, a device assembly or a cable assembly is placed on a logical
sheet, its parts come with it:

- child items (component_instances.parent_instance_id), designated inside
  their parent (A1-X1, W5-X2), in the parent's section / harness: a device's
  built-in connectors, its attached cables' end connectors, a device
  assembly's fitted connectors, a cable assembly's two ends;
- their symbols, next to the parent;
- the conductors of each attached cable (and of a cable assembly): wires
  drawn already, from pin to pin (or to a loose end — flying leads), owned
  by the parent (wire_connections.owner_instance_id) and so locked, grouped
  as one cable (owned too, named A1-W1 / W5) with its marker.

Only what is missing is made: placing an item again (orphaned, or on another
sheet) brings back the parts it has no instance of on any sheet.
"""

from __future__ import annotations

from PySide6.QtCore import QPointF

from app.database import cable_queries as cabq
from app.database import component_queries as cq
from app.database import instance_queries as iq
from app.database import net_queries as nq
from app.database import wire_type_queries as wtq
from app.database.connection import db
from app.models import device_parts as dp
from app.models.instance import STATE_NORMAL, InstanceData, PlacementData
from app.models.net import Point, WireConnectionData, WireSegmentData

_GAP = 25.0           # mm between a device and its built-in connectors (room for cable lanes)
_CABLE_RUN = 45.0     # mm from a device to its attached cable's end connector
_LEAD_RUN = 30.0      # mm a flying lead sticks out
_ASSEMBLY_RUN = 70.0  # mm between a cable assembly's two ends


class PartsError(ValueError):
    """The library definition cannot be placed (shown to the user)."""


def _component(cid: int | None):
    return cq.get_component(cid) if cid else None


def _children(parent_id: int) -> dict[str, InstanceData]:
    return {i.part_slot: i for i in (iq.get_instance(r["id"]) for r in db.fetchall(
        "SELECT id FROM component_instances WHERE parent_instance_id = ?", (parent_id,))) if i is not None}


def _make_child(parent: InstanceData, slot: str, role: str, component_id: int) -> InstanceData:
    child = InstanceData(component_id=component_id, designation=f"{parent.designation}-{slot}",
                         vehicle_section_id=parent.vehicle_section_id, harness_id=parent.harness_id,
                         parent_instance_id=parent.id, part_slot=slot, part_role=role)
    iq.create_instance(child)
    return child


def _wanted_children(parent: InstanceData) -> list[tuple[str, str, int]]:
    """(slot, role, connector component) for every part the parent should have."""
    comp = _component(parent.component_id)
    if comp is None:
        return []
    out: list[tuple[str, str, int]] = []
    if comp.component_type == "cable_assembly":
        ca = dp.cable_assembly(comp.attributes)
        for slot, cid in ((dp.END_A_SLOT, ca.end_a_id), (dp.END_B_SLOT, ca.end_b_id)):
            if cid:
                out.append((slot, dp.ROLE_ASSEMBLY_END, cid))
        return out
    parts = dp.device_parts(comp.attributes)
    out += [(b.slot, dp.ROLE_BUILTIN, b.connector_id) for b in parts.builtin if b.connector_id and b.slot]
    out += [(c.end_slot, dp.ROLE_CABLE_END, c.end_connector_id) for c in parts.cables
            if c.end_connector_id and c.end_slot]
    for f in _fitted(parent):
        if f.connector_id and f.slot:
            out.append((f.slot, dp.ROLE_FITTED, f.connector_id))
    return out


def _fitted(parent: InstanceData) -> list[dp.Fitted]:
    asm = _component(parent.assembly_component_id)
    return dp.device_assembly(asm.attributes).fitted if asm is not None else []


def _placement(instance_id: int, sheet_id: int) -> PlacementData | None:
    return next((p for p in iq.get_placements_for_sheet(sheet_id) if p.instance_id == instance_id), None)


def _item(pl: PlacementData):
    """An off-screen symbol, for its pins' positions."""
    from app.canvas.items.placement_item import PlacementItem
    comp = _component(pl.component_id)
    return PlacementItem(pl, pins=cq.get_pins(pl.component_id),
                         default_gender=comp.attributes.get("gender") if comp else None)


def _pins_at(pl: PlacementData) -> dict[str, Point]:
    item = _item(pl)
    out = {}
    for pp in item.pin_points():
        p = item.mapToScene(QPointF(pp.x, pp.y))
        out[pp.pin_number] = Point(round(p.x(), 3), round(p.y(), 3))
    return out


def _height(component_id: int) -> float:
    return 4.0 * (len(cq.get_pins(component_id)) + 1)


def _place(instance_id: int, sheet_id: int, x: float, y: float, mirror: bool = False) -> PlacementData:
    pl = PlacementData(instance_id=instance_id, sheet_id=sheet_id, x_mm=round(x * 2) / 2, y_mm=round(y * 2) / 2,
                       mirror_x=mirror, is_main=not iq.get_placements_for_instance(instance_id))
    iq.create_placement(pl)
    placed = _placement(instance_id, sheet_id)
    assert placed is not None
    return placed


def _route(a: Point, b: Point, k: int, left: bool) -> list[Point]:
    """A conductor from a to b: out sideways, along a lane of its own (k), into b from its side."""
    if abs(a.y - b.y) < 1e-6 and not left and b.x > a.x:
        return [a, b]
    if left:                                  # leaves the device to the left: round below it
        out = a.x - 4.0 - 2.0 * k
        low = max(a.y, b.y) + 6.0 + 2.0 * k
        lane = b.x - 6.0 - 2.0 * k
        return [a, Point(out, a.y), Point(out, low), Point(lane, low), Point(lane, b.y), b]
    lane = a.x + 5.0 + 2.0 * k
    return [a, Point(lane, a.y), Point(lane, b.y), b]


def _conductor(sheet_id: int, owner: int, points: list[Point], start: tuple[int | None, int | None],
               end: tuple[int | None, int | None]) -> int:
    net = nq.get_or_create_net(nq._next_auto_net_name(sheet_id), sheet_id)
    cid = wtq.create_wire_connection(WireConnectionData(
        net_id=net, sheet_id=sheet_id, from_instance_id=start[0], from_pin_id=start[1],
        to_instance_id=end[0], to_pin_id=end[1]))
    db.execute("UPDATE wire_connections SET owner_instance_id = ? WHERE id = ?", (owner, cid))
    nq.create_wire_segment(WireSegmentData(sheet_id=sheet_id, connection_id=cid, points=points))
    return cid


def _extension(sheet_id: int, owner: int, loose: Point, cavity: Point, end: tuple[int | None, int | None],
               ext: dp.Extension, k: int) -> None:
    """A lead's extension as the library's assembly has it (§145): from its loose end to the cavity, joined there."""
    pts = [loose, Point(loose.x + 6.0 + 2.0 * k, loose.y), Point(loose.x + 6.0 + 2.0 * k, cavity.y), cavity]
    cid = _conductor(sheet_id, owner, pts, (None, None), end)
    db.execute("UPDATE wire_connections SET extension = 1, wire_type_id = ?, length_mm = ? WHERE id = ?",
               (ext.wire_type_id, ext.length_mm, cid))
    nq.create_junction(sheet_id, loose.x, loose.y)


def _cable(owner: int, cable_component: int | None, name: str, sheet_id: int,
           wires: list[tuple[int, int]], at: Point) -> None:
    """Group the conductors as one cable of the library cable (its marker at `at`), owned and named."""
    if not cable_component or not wires:
        return
    cable = cabq.create_cable(cable_component)
    db.execute("UPDATE cables SET name = ?, owner_instance_id = ? WHERE id = ?", (name, owner, cable))
    db.commit()
    record = cabq.get_cable(cable)
    valid = {c["no"] for c in record.conductors} if record is not None else set()
    try:
        cabq.assign(cable, [(cid, no) for cid, no in wires if no in valid])
    except cabq.CableError as exc:
        raise PartsError(str(exc)) from exc
    cabq.create_marker(cable, sheet_id, at.x, at.y)


def _has_conductors(owner: int, cable_name: str) -> bool:
    return db.fetchone("SELECT 1 FROM cables WHERE owner_instance_id = ? AND name = ?",
                       (owner, cable_name)) is not None


def place_parts(parent_id: int, sheet_id: int, x: float | None = None, y: float | None = None) -> list[str]:
    """
    Make and place what the item is made of, on this sheet (see the module
    notes). x, y: where a cable assembly goes (it has no symbol of its own);
    a device's parts go beside its instance here. Returns notes for the
    status bar (parts the library definition leaves incomplete).
    """
    parent = iq.get_instance(parent_id)
    if parent is None:
        return []
    comp = _component(parent.component_id)
    if comp is None:
        return []
    notes: list[str] = []
    children = _children(parent.id)
    for slot, role, cid in _wanted_children(parent):
        if slot not in children:
            children[slot] = _make_child(parent, slot, role, cid)

    if comp.component_type == "cable_assembly":
        _place_cable_assembly(parent, comp, children, sheet_id, x or 0.0, y or 0.0, notes)
    elif comp.component_type == "test_contact":
        _place_test_contacts(parent, sheet_id, x or 0.0, y or 0.0)
    else:
        _place_device_parts(parent, comp, children, sheet_id, notes)
    if parent.state != STATE_NORMAL:
        parent.state = STATE_NORMAL
        iq.update_instance(parent)
    db.commit()
    return notes


CONTACT_PITCH_MM = 8.0      # a new test contact set: its contacts one under the other (§169)


def _place_test_contacts(parent: InstanceData, sheet_id: int, x: float, y: float) -> None:
    """A test contact set's contacts not drawn anywhere: in a column from (x, y), tips to the right."""
    from app.database.contacts import contacts_of
    drawn = {r["instance_id"] for r in db.fetchall("SELECT DISTINCT instance_id FROM placements")}
    row = 0
    for c in contacts_of(parent.id):
        if c["id"] in drawn:
            continue
        _place(c["id"], sheet_id, x, y + row * CONTACT_PITCH_MM)
        row += 1


def _place_device_parts(parent: InstanceData, comp, children: dict[str, InstanceData], sheet_id: int,
                        notes: list[str]) -> None:
    home = _placement(parent.id, sheet_id)
    if home is None:
        return
    parts = dp.device_parts(comp.attributes)
    if parts.empty:
        return
    width = home.width_override_mm or home.symbol_width_mm or 12.0
    dev_pins = _pins_at(home)
    pin_id = {p.pin_number: p.id for p in cq.get_pins(comp.id)}
    centre_x = home.x_mm + width / 2
    col_x = home.x_mm + width + _GAP
    y = home.y_mm
    placed_elsewhere = {r["instance_id"] for r in db.fetchall("SELECT DISTINCT instance_id FROM placements")}

    seat = False
    for b in parts.builtin:                                 # built-in connectors: on the device's border
        child = children.get(b.slot)
        if child is None or b.connector_id is None:
            continue
        if child.id not in placed_elsewhere:
            _place(child.id, sheet_id, col_x, y)
            seat = True
        y += _height(b.connector_id) + 8.0
    if seat:
        home = _seat_builtins(home, sheet_id)
        dev_pins = _pins_at(home)

    fitted = _fitted(parent)
    lane = 0
    for cable in parts.cables:
        name = f"{parent.designation}-{cable.slot}"
        if not cable.cable_id:
            notes.append(f"{name}: no cable chosen in the library — its conductors are not drawn.")
            continue
        # Where its leads go: its end connector, or the connectors fitted to them (one or several, §145).
        if cable.open_end:
            ends = [(f, f.slot, f.connector_id) for f in fitted if f.cable_slot == cable.slot]
        else:
            ends = [(None, cable.end_slot, cable.end_connector_id)]
        placed_ends: dict[str, tuple] = {}
        for fit, end_slot, end_comp in ends:
            end_child = children.get(end_slot) if end_slot else None
            end_pl = _placement(end_child.id, sheet_id) if end_child is not None else None
            if end_child is not None and end_pl is None and end_child.id not in placed_elsewhere and end_comp:
                end_pl = _place(end_child.id, sheet_id, col_x + _CABLE_RUN, y)
                y += _height(end_comp) + 8.0
            placed_ends[end_slot] = (fit, end_child, end_pl, end_comp)
        if _has_conductors(parent.id, name):
            continue
        wires: list[tuple[int, int]] = []
        mids: list[Point] = []
        for lead in cable.leads:
            a = dev_pins.get(lead.start_pin)
            if a is None:
                notes.append(f"{name}: conductor {lead.no} has no device pin — not drawn.")
                continue
            fit, end_child, end_pl, end_comp = next(
                (v for v in placed_ends.values() if v[0] is None or lead.no in v[0].cavities),
                (None, None, None, None))
            target = fit.cavities.get(lead.no, "") if fit is not None else lead.end_pin
            end_pins = _pins_at(end_pl) if end_pl is not None else {}
            end_pin_id = {p.pin_number: p.id for p in cq.get_pins(end_comp)} if end_comp else {}
            ext = fit.extensions.get(lead.no) if fit is not None else None
            left = a.x < centre_x
            if end_pl is not None and target in end_pins and ext is None:
                pts = _route(a, end_pins[target], lane, left)
                end = (end_child.id if end_child else None, end_pin_id.get(target))
            else:                                           # flying lead: a loose end
                out = (a.x - _LEAD_RUN - 2.0 * lane) if left else (a.x + _LEAD_RUN + 2.0 * lane)
                pts = [a, Point(out, a.y)]
                end = (None, None)
                if ext is not None and end_pl is not None and target in end_pins and end_child is not None:
                    _extension(sheet_id, parent.id, pts[-1], end_pins[target],
                               (end_child.id, end_pin_id.get(target)), ext, lane)
            lane += 1
            wires.append((_conductor(sheet_id, parent.id, pts, (parent.id, pin_id.get(lead.start_pin)), end),
                          lead.no))
            mids.append(pts[len(pts) // 2])
        if mids:
            at = Point(sum(p.x for p in mids) / len(mids) + 3.0, sum(p.y for p in mids) / len(mids))
            _cable(parent.id, cable.cable_id, name, sheet_id, wires, at)


def _seat_builtins(home: PlacementData, sheet_id: int) -> PlacementData:
    """
    A device's built-in connectors onto its border (§142), the box made tall
    enough for them first. Returns the device's placement as it is now.
    """
    from app.canvas import parts_layout
    kids_pl = [p for p in iq.get_placements_for_sheet(sheet_id)
               if p.parent_instance_id == home.instance_id and p.part_role == dp.ROLE_BUILTIN]
    kids = [_item(p) for p in kids_pl]
    need = round(parts_layout.needed_height(kids) * 2) / 2
    dev = _item(home)
    if not dev.is_drawn and dev._body_rect.height() < need:      # a drawn symbol has its own spots (§163)
        iq.update_placement_size(home.id, dev._body_rect.width(), need)
        home = _placement(home.instance_id, sheet_id) or home
        dev = _item(home)
    parts_layout.place_on_border(dev, kids)
    for k in kids:
        pl = k.placement_data
        iq.update_placement_transform(pl.id, pl.rotation, pl.mirror_x, pl.mirror_y)
        iq.update_placement_position(pl.id, pl.x_mm, pl.y_mm)
    return home


def _place_cable_assembly(parent: InstanceData, comp, children: dict[str, InstanceData], sheet_id: int,
                          x: float, y: float, notes: list[str]) -> None:
    ca = dp.cable_assembly(comp.attributes)
    if not ca.cable_id:
        raise PartsError(f"{comp.name} has no cable yet: choose it in the library (its Parts).")
    placed = {r["instance_id"] for r in db.fetchall("SELECT DISTINCT instance_id FROM placements")}
    ends: dict[str, tuple[PlacementData | None, InstanceData | None, int | None]] = {}
    for slot, cid, dx, mirror in ((dp.END_A_SLOT, ca.end_a_id, 0.0, True),
                                  (dp.END_B_SLOT, ca.end_b_id, _ASSEMBLY_RUN, False)):
        child = children.get(slot)
        pl = _placement(child.id, sheet_id) if child is not None else None
        if child is not None and pl is None and child.id not in placed and cid:
            pl = _place(child.id, sheet_id, x + dx, y, mirror)
        ends[slot] = (pl, child, cid)
    if _has_conductors(parent.id, parent.designation):
        return
    a_pl, a_child, a_comp = ends[dp.END_A_SLOT]
    b_pl, b_child, b_comp = ends[dp.END_B_SLOT]
    a_pins = _pins_at(a_pl) if a_pl else {}
    b_pins = _pins_at(b_pl) if b_pl else {}
    a_id = {p.pin_number: p.id for p in cq.get_pins(a_comp)} if a_comp else {}
    b_id = {p.pin_number: p.id for p in cq.get_pins(b_comp)} if b_comp else {}
    wires, mids = [], []
    for k, lead in enumerate(ca.leads):
        pa = a_pins.get(lead.start_pin)
        pb = b_pins.get(lead.end_pin)
        if pa is not None and pb is not None:
            a, b = pa, pb
        elif pb is not None:                                # flying leads at End A
            a, b = Point(pb.x - _LEAD_RUN - 2.0 * k, pb.y), pb
        elif pa is not None:                                # flying leads at End B
            a, b = pa, Point(pa.x + _LEAD_RUN + 2.0 * k, pa.y)
        else:                                               # leads at both ends: a loose wire
            a, b = Point(x, y + 4.0 * (k + 1)), Point(x + _ASSEMBLY_RUN, y + 4.0 * (k + 1))
        pts = _route(a, b, k, False)
        start = (a_child.id if a_child and lead.start_pin in a_pins else None, a_id.get(lead.start_pin))
        end = (b_child.id if b_child and lead.end_pin in b_pins else None, b_id.get(lead.end_pin))
        wires.append((_conductor(sheet_id, parent.id, pts, start, end), lead.no))
        mids.append(Point((a.x + b.x) / 2, (a.y + b.y) / 2))
    if not wires:
        notes.append(f"{parent.designation}: {comp.name} has no conductors yet (its Parts in the library).")
    if mids:
        _cable(parent.id, ca.cable_id, parent.designation, sheet_id, wires,
               Point(sum(p.x for p in mids) / len(mids), sum(p.y for p in mids) / len(mids)))


def has_parts(component_id: int) -> bool:
    """Placing this component brings parts with it (or it is a cable / device assembly)."""
    comp = _component(component_id)
    if comp is None:
        return False
    if comp.component_type in ("cable_assembly", dp.CTYPE_DEVICE_ASSEMBLY, "test_contact"):
        return True
    return comp.component_type == "device" and not dp.device_parts(comp.attributes).empty


def placing_problem(component_id: int) -> str:
    """Why this component cannot be placed yet ('' when it can)."""
    comp = _component(component_id)
    if comp is None:
        return ""
    if comp.component_type == "cable_assembly" and not dp.cable_assembly(comp.attributes).cable_id:
        return f"{comp.name} has no cable yet: Database Editor → {comp.name} → Parts."
    if comp.component_type == dp.CTYPE_DEVICE_ASSEMBLY:
        da = dp.device_assembly(comp.attributes)
        if not da.device_id or _component(da.device_id) is None:
            return f"{comp.name} has no device yet: Database Editor → {comp.name} → Parts."
    return ""
