# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — moving items from one logical sheet to another (design log §157).

Only where a drawing is changes: the item in the Device Tree, its
designation, harness, nets and wire IDs stay (§9).

    plan_move(sheet, …selected ids…)  → SheetMovePlan: what goes along, what
                                        is bridged, what stays and why
    target_refusal(plan, sheet)       → why it cannot go to that sheet ("" = it can)
    apply_move(plan, sheet, dx, dy)   → the database changes; the window then
                                        redraws both sheets (nets are derived there)

What moves:
  - the selected items, each with its unit: a device with its built-in
    connectors, attached cables and fitted connectors; a mated pair;
  - a wire moves whole when none of its ends stays behind: on pins of moving
    items, loose, on a sheet port, or on a junction with wires that move.
    Selecting a wire, or a label / port / junction on it, asks for it too —
    a wire held by an item that stays, stays;
  - net labels, sheet ports, junctions and cable markers on wires that move.
A wire with one end on a moving item and the other on one that stays is
bridged: its path stays as drawn and ends in a sheet port where the pin was;
on the new sheet a short stub runs from the pin to the matching port. The
stub is a part of the same physical wire (app/database/wires.py), so the
wire ID, wire type, net, Wire List and BOM do not change.

Qt-free; refusals are OperationRefused, in the UI's words.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field, replace

from app.database import net_queries as nq
from app.database import wire_type_queries as wtq
from app.database.connection import db
from app.database.op_base import OperationRefused
from app.models.net import PORT_SHOWS_ZONE, Point, SheetPortData, WireSegmentData

STUB_MM = 10.0        # the stub from a moved pin to its new sheet port
_TOL = 0.05           # mm: "on" a point


@dataclass
class Bridge:
    """A wire that stays, with one end on something that moves: a sheet port pair takes that end over."""
    segment_id: int
    connection_id: int
    at_start: bool                    # the moving end is the wire's first point
    x: float                          # where that end is on the old sheet
    y: float
    ux: float                         # the way the wire leaves that end (unit, along the grid)
    uy: float
    port_name: str
    what: str                         # "K1:86", or the wire's ID at a junction

    @property
    def stub(self) -> list[Point]:
        """The stub on the new sheet, before the move's offset: from the end outwards."""
        return [Point(self.x, self.y), Point(round(self.x + self.ux * STUB_MM, 6), round(self.y + self.uy * STUB_MM, 6))]


@dataclass
class SheetMovePlan:
    sheet_id: int
    placements: list[int] = field(default_factory=list)       # placement ids
    instances: list[int] = field(default_factory=list)        # their items
    designations: list[str] = field(default_factory=list)     # the items asked for and their units, by name
    wires: list[int] = field(default_factory=list)            # wire_segments ids moving whole
    labels: list[int] = field(default_factory=list)
    ports: list[int] = field(default_factory=list)
    junctions: list[int] = field(default_factory=list)
    markers: list[int] = field(default_factory=list)
    bridges: list[Bridge] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)            # "X13 goes along with its mated connector X12"
    stays: list[str] = field(default_factory=list)            # asked for, but held: "W012 stays: …"

    @property
    def empty(self) -> bool:
        return not (self.placements or self.wires or self.labels or self.ports)

    @property
    def count(self) -> int:
        return len(self.placements) + len(self.wires) + len(self.labels) + len(self.ports)


# ── Geometry ────────────────────────────────────────────────────────────────

def _near(ax: float, ay: float, bx: float, by: float) -> bool:
    return math.hypot(ax - bx, ay - by) <= _TOL


def _through(points: list[Point], x: float, y: float) -> bool:
    return len(points) >= 2 and nq._on_polyline(points, x, y, tol=_TOL)


def _leg_way(points: list[Point], x: float, y: float) -> str:
    """ "h" / "v" / "": how the leg through (x, y) runs."""
    for a, b in zip(points, points[1:]):
        if nq._on_polyline([a, b], x, y, tol=_TOL):
            if abs(a.y - b.y) < 1e-6:
                return "h"
            if abs(a.x - b.x) < 1e-6:
                return "v"
    return ""


def _unit(from_pt: Point, to_pt: Point) -> tuple[float, float]:
    """The grid direction from one point towards another (the larger of dx, dy)."""
    dx, dy = to_pt.x - from_pt.x, to_pt.y - from_pt.y
    if abs(dx) < 1e-9 and abs(dy) < 1e-9:
        return (1.0, 0.0)
    if abs(dx) >= abs(dy):
        return (1.0 if dx > 0 else -1.0, 0.0)
    return (0.0, 1.0 if dy > 0 else -1.0)


def rotation_of(ux: float, uy: float) -> float:
    """A sheet port's rotation when its wire arrives heading (ux, uy): the symbol lies beyond the wire's end."""
    if abs(ux) >= abs(uy):
        return 0.0 if ux > 0 else 180.0
    return 90.0 if uy > 0 else 270.0


# ── The plan ────────────────────────────────────────────────────────────────

def _designations(instance_ids) -> dict[int, str]:
    ids = list(instance_ids)
    if not ids:
        return {}
    marks = ",".join("?" * len(ids))
    return {r["id"]: r["designation"] or "?" for r in db.fetchall(
        f"SELECT id, designation FROM component_instances WHERE id IN ({marks})", tuple(ids))}


def _unit_of(instance_id: int, parents: dict[int, int | None]) -> set[int]:
    """An item with the device it is a part of and that device's other parts."""
    root = instance_id
    seen = {root}
    while True:
        parent = parents.get(root)
        if parent is None or parent in seen:
            break
        root = parent
        seen.add(root)
    out = {root}
    grew = True
    while grew:
        grew = False
        for child, parent in parents.items():
            if parent in out and child not in out:
                out.add(child)
                grew = True
    return out


def plan_move(sheet_id: int, placement_ids=(), segment_ids=(), label_ids=(), port_ids=(),
              junction_ids=()) -> SheetMovePlan:
    """What a move of this selection off its sheet takes along, bridges and leaves."""
    from app.database import matings as mq
    from app.database.wires import ensure_wire_numbers, wire_label
    sheet = db.fetchone("SELECT id, name, sheet_type FROM sheets WHERE id = ?", (sheet_id,))
    if sheet is None:
        raise OperationRefused("That sheet no longer exists.")
    if sheet["sheet_type"] == "harness":
        raise OperationRefused(f"{sheet['name']} is a harness sheet: items move between logical sheets only "
                               "(a harness sheet shows its harness — Move to Harness changes that).")
    plan = SheetMovePlan(sheet_id)

    # Items: the selected ones with their units (device and parts, mated pairs).
    rows = db.fetchall("SELECT p.id, p.instance_id, ci.parent_instance_id FROM placements p "
                       "JOIN component_instances ci ON ci.id = p.instance_id WHERE p.sheet_id = ?", (sheet_id,))
    here: dict[int, list[int]] = {}                 # instance → its placements on this sheet
    for r in rows:
        here.setdefault(r["instance_id"], []).append(r["id"])
    parents = {r["id"]: r["parent_instance_id"] for r in db.fetchall(
        "SELECT id, parent_instance_id FROM component_instances")}
    instance_of = {r["id"]: r["instance_id"] for r in rows}
    asked = {instance_of[p] for p in placement_ids if p in instance_of}
    moving: set[int] = set()
    with_device: dict[int, int] = {}                # part → the item it goes along with
    with_mate: dict[int, int] = {}
    pairs = [(instance_of[a], instance_of[b]) for a, b in mq.sheet_pairs(sheet_id)
             if a in instance_of and b in instance_of]
    todo = list(asked)
    while todo:
        iid = todo.pop()
        if iid in moving:
            continue
        moving.add(iid)
        for other in _unit_of(iid, parents):
            if other in here and other not in moving:
                with_device.setdefault(other, iid)
                todo.append(other)
        for a, b in pairs:
            if iid in (a, b):
                other = b if iid == a else a
                if other not in moving:
                    with_mate.setdefault(other, iid)
                    todo.append(other)
    names = _designations(moving)
    plan.instances = sorted(moving)
    plan.placements = sorted(p for iid in moving for p in here.get(iid, []))
    plan.designations = sorted(names[i] for i in moving)
    for other, iid in sorted(with_mate.items(), key=lambda kv: names[kv[0]]):
        if other not in asked:
            plan.notes.append(f"{names[other]} goes along with its mated connector {names[iid]}.")
    along = sorted(names[o] for o in with_device if o not in asked and o not in with_mate)
    if along:
        roots = sorted({names[next(iter(_unit_of(o, parents) & asked), with_device[o])]
                        for o in with_device if o not in asked and o not in with_mate})
        plan.notes.append(f"{', '.join(along[:4])}{' …' if len(along) > 4 else ''} "
                          f"go{'es' if len(along) == 1 else ''} along with {', '.join(roots)}.")

    # Wires: which move whole.
    segs = {s.id: s for s in nq.get_wire_segments_for_sheet(sheet_id) if len(s.points) >= 2}
    conns = {r["id"]: r for r in db.fetchall(
        "SELECT id, from_instance_id, from_pin_id, to_instance_id, to_pin_id, owner_instance_id, extension "
        "FROM wire_connections WHERE sheet_id = ?", (sheet_id,))}
    junctions = nq.get_junctions(sheet_id)
    through = {jid: {sid for sid, s in segs.items() if _through(s.points, x, y)} for jid, x, y in junctions}
    labels = nq.get_net_labels_for_sheet(sheet_id)
    ports = nq.get_sheet_ports_for_sheet(sheet_id)

    def wires_at(x: float, y: float) -> list[int]:
        return [sid for sid, s in segs.items() if _through(s.points, x, y)]

    def wire_of_label(lab) -> int | None:
        on = wires_at(lab.x, lab.y)
        way = "v" if round(lab.rotation) % 180 == 90 else "h"
        return next((sid for sid in on if _leg_way(segs[sid].points, lab.x, lab.y) == way), on[0] if on else None)

    ends: dict[int, list[tuple]] = {}               # wire → its two ends: ("pin", instance, pin) | ("j", id) | ("free",)
    for sid, s in segs.items():
        c = conns.get(s.connection_id)
        out = []
        for first, pt in ((True, s.points[0]), (False, s.points[-1])):
            inst = (c["from_instance_id"] if first else c["to_instance_id"]) if c is not None else None
            pin = (c["from_pin_id"] if first else c["to_pin_id"]) if c is not None else None
            jid = next((j for j, x, y in junctions if _near(pt.x, pt.y, x, y)), None)
            if inst is not None and inst in here:
                out.append(("pin", inst, pin))
            elif jid is not None:
                out.append(("j", jid))
            else:
                out.append(("free",))
        ends[sid] = out

    pulled = {sid for sid in segment_ids if sid in segs}
    label_wire = {lab.id: wire_of_label(lab) for lab in labels}
    pulled |= {label_wire[i] for i in label_ids if label_wire.get(i) is not None}       # type: ignore[misc]
    port_wires = {p.id: wires_at(p.x, p.y) for p in ports}
    for i in port_ids:
        pulled |= set(port_wires.get(i, []))
    for j in junction_ids:
        pulled |= through.get(j, set())
    for sid, s in segs.items():
        if s.locked and s.owner_instance_id in moving:
            pulled.add(sid)                         # a pre-wired lead goes with its device, loose end and all
        if any(e[0] == "pin" and e[1] in moving for e in ends[sid]):
            pulled.add(sid)

    # May move: no end on an item that stays, and every junction end on a junction other wires
    # that may move pass through. Moves: those, reached from a pulled wire through junctions.
    may = {sid for sid in segs if not any(e[0] == "pin" and e[1] not in moving for e in ends[sid])}
    changed = True
    while changed:
        changed = False
        for sid in list(may):
            if any(e[0] == "j" and not (through[e[1]] - {sid}) & may for e in ends[sid]):
                may.discard(sid)
                changed = True
    whole: set[int] = set()
    todo = [sid for sid in pulled if sid in may]
    while todo:
        sid = todo.pop()
        if sid in whole:
            continue
        whole.add(sid)
        for wires in through.values():
            if sid in wires:
                todo += [w for w in wires if w in may and w not in whole]
    plan.wires = sorted(whole)

    numbers = ensure_wire_numbers()

    def wire_name(sid: int) -> str:
        return wire_label(numbers.get(segs[sid].connection_id or 0)) or "a wire"

    # Junctions go with the wires through them; a wire that only crosses one stays joined nowhere.
    for jid, _x, _y in junctions:
        if not through[jid] & whole:
            continue
        for sid in through[jid] - whole:
            if not any(e == ("j", jid) for e in ends[sid]):
                mover = wire_name(next(iter(through[jid] & whole)))
                raise OperationRefused(f"{wire_name(sid)} and {mover} are joined at a junction that neither ends "
                                       f"on, and only {mover} would move — move both, or delete the junction first.")
        plan.junctions.append(jid)

    # Bridges: a wire that stays, with an end on a moving pin or on a junction that moves.
    taken = {pt.port_name.lower() for r in db.fetchall("SELECT id FROM sheets")
             for pt in nq.get_sheet_ports_for_sheet(r["id"])}
    pin_numbers: dict[int, str] = {}
    for sid in sorted(segs):
        if sid in whole:
            continue
        s = segs[sid]
        for first, e in ((True, ends[sid][0]), (False, ends[sid][1])):
            on_moving_pin = e[0] == "pin" and e[1] in moving
            on_moving_junction = e[0] == "j" and e[1] in plan.junctions
            if not (on_moving_pin or on_moving_junction):
                continue
            if s.locked:
                owner = nq.locked_wire_owner(sid)
                raise OperationRefused(f"A pre-wired conductor of {owner} would be cut in two — move {owner} "
                                       "with what it is wired to.")
            run = s.points if first else list(reversed(s.points))
            pt = run[0]                             # the end, and the first point of the wire away from it
            nxt = next((p for p in run[1:] if not _near(p.x, p.y, pt.x, pt.y)), run[1])
            ux, uy = _unit(pt, nxt)
            if on_moving_pin:
                if e[2] not in pin_numbers:
                    r = db.fetchone("SELECT pin_number FROM pins WHERE id = ?", (e[2],))
                    pin_numbers[e[2]] = r["pin_number"] if r else "?"
                what = f"{names[e[1]]}:{pin_numbers[e[2]]}"
                base = f"{names[e[1]]}.{pin_numbers[e[2]]}"
            else:
                what = base = wire_name(sid)
            base = base.replace(":", ".").strip() or "P"
            name, n = base, 1
            while name.lower() in taken:
                n += 1
                name = f"{base}-{n}"
            taken.add(name.lower())
            plan.bridges.append(Bridge(sid, s.connection_id, first, pt.x, pt.y, ux, uy, name, what))

    # Labels, ports and cable markers on wires that move; free ones that were asked for.
    for lab in labels:
        w = label_wire.get(lab.id)
        if w in whole or (w is None and lab.id in label_ids):
            plan.labels.append(lab.id)
        elif lab.id in label_ids:
            plan.stays.append(f"The net label on {wire_name(w)} stays with its wire.")      # type: ignore[arg-type]
    for p in ports:
        on = port_wires.get(p.id, [])
        if any(w in whole for w in on) or (not on and p.id in port_ids):
            plan.ports.append(p.id)
        elif p.id in port_ids:
            plan.stays.append(f"The sheet port {p.port_name} stays with its wire.")
    for sid in sorted(pulled - whole):
        if sid in segment_ids:
            held = [names.get(e[1]) or _designations([e[1]]).get(e[1], "an item")
                    for e in ends[sid] if e[0] == "pin" and e[1] not in moving]
            plan.stays.append(f"{wire_name(sid)} stays: it is connected to "
                              f"{' and '.join(dict.fromkeys(held)) if held else 'a wire that stays'}.")
    moving_conns = {segs[sid].connection_id for sid in whole if segs[sid].connection_id}
    for m in db.fetchall("SELECT id, cable_id FROM cable_markers WHERE sheet_id = ?", (sheet_id,)):
        on_sheet = {r["connection_id"] for r in db.fetchall(
            "SELECT cc.connection_id FROM cable_conductors cc JOIN wire_connections wc ON wc.id = cc.connection_id "
            "WHERE cc.cable_id = ? AND wc.sheet_id = ?", (m["cable_id"], sheet_id))}
        if on_sheet and on_sheet <= moving_conns:
            plan.markers.append(m["id"])
    return plan


def target_refusal(plan: SheetMovePlan, target_sheet_id: int) -> str:
    """Why the plan's items cannot go to that sheet; "" when they can."""
    target = db.fetchone("SELECT id, name, sheet_type FROM sheets WHERE id = ?", (target_sheet_id,))
    if target is None:
        return "That sheet no longer exists."
    if target["sheet_type"] == "harness":
        return (f"{target['name']} is a harness sheet: items move between logical sheets only "
                "(a harness sheet shows what is in its harness).")
    if target_sheet_id == plan.sheet_id:
        return f"The selection is on {target['name']} already."
    if plan.empty:
        return (plan.stays[0] if plan.stays else "Nothing selected that can move to another sheet.")
    if plan.instances:
        marks = ",".join("?" * len(plan.instances))
        twice = [r["designation"] for r in db.fetchall(
            f"SELECT DISTINCT ci.designation FROM placements p JOIN component_instances ci ON ci.id = p.instance_id "
            f"WHERE p.sheet_id = ? AND p.instance_id IN ({marks}) ORDER BY ci.designation",
            (target_sheet_id, *plan.instances))]
        if twice:
            return (f"{', '.join(twice)} {'is' if len(twice) == 1 else 'are'} drawn on {target['name']} already.")
    return ""


# ── The move ────────────────────────────────────────────────────────────────

def _marks(ids) -> str:
    return ",".join("?" * len(ids))


def apply_move(plan: SheetMovePlan, target_sheet_id: int, dx: float, dy: float) -> str:
    """
    Move the plan's items to the target sheet, offset by (dx, dy), and
    bridge the wires that stay. Nets and pin links are derived again when
    the window redraws the two sheets. Returns what was done, in a line.
    """
    why = target_refusal(plan, target_sheet_id)
    if why:
        raise OperationRefused(why)
    source = plan.sheet_id
    net_cache: dict[int, int] = {}

    def net_there(net_id: int) -> int:
        """The net of the same name on the target sheet (a name is one net on any sheet)."""
        if net_id not in net_cache:
            old = db.fetchone("SELECT name, color, name_source FROM nets WHERE id = ?", (net_id,))
            if old is None:
                net_cache[net_id] = net_id
            else:
                row = db.fetchone("SELECT id, name_source FROM nets WHERE name = ? AND sheet_id = ?",
                                  (old["name"], target_sheet_id))
                if row is None:
                    new = nq.get_or_create_net(old["name"], target_sheet_id)
                    db.execute("UPDATE nets SET name_source = ?, color = ? WHERE id = ?",
                               (old["name_source"], old["color"], new))
                else:
                    new = row["id"]
                    if row["name_source"] == "auto" and old["name_source"] != "auto":
                        db.execute("UPDATE nets SET name_source = ? WHERE id = ?", (old["name_source"], new))
                net_cache[net_id] = new
        return net_cache[net_id]

    if plan.placements:
        m = _marks(plan.placements)
        db.execute(f"UPDATE placements SET sheet_id = ?, x_mm = x_mm + ?, y_mm = y_mm + ? WHERE id IN ({m})",
                   (target_sheet_id, dx, dy, *plan.placements))
        db.execute(f"UPDATE connector_matings SET sheet_id = ? WHERE placement_a IN ({m}) AND placement_b IN ({m})",
                   (target_sheet_id, *plan.placements, *plan.placements))
    segs = {s.id: s for s in nq.get_wire_segments_for_sheet(source)}
    for sid in plan.wires:
        s = segs.get(sid)
        if s is None:
            continue
        points = [[round(p.x + dx, 6), round(p.y + dy, 6)] for p in s.points]
        db.execute("UPDATE wire_segments SET sheet_id = ?, points_json = ? WHERE id = ?",
                   (target_sheet_id, json.dumps(points), sid))
        if s.connection_id:
            db.execute("UPDATE wire_connections SET sheet_id = ?, net_id = ? WHERE id = ?",
                       (target_sheet_id, net_there(s.net_id) if s.net_id else s.net_id, s.connection_id))
    for table, ids in (("net_labels", plan.labels + plan.ports), ("junctions", plan.junctions),
                       ("cable_markers", plan.markers)):
        if ids:
            db.execute(f"UPDATE {table} SET sheet_id = ?, x_mm = x_mm + ?, y_mm = y_mm + ? "
                       f"WHERE id IN ({_marks(ids)})", (target_sheet_id, dx, dy, *ids))

    for b in plan.bridges:
        s = segs.get(b.segment_id)
        if s is None:
            continue
        conn = wtq.get_wire_connection(s.connection_id) if s.connection_id else None
        if conn is None:
            conn = wtq.ensure_segment_connection(b.segment_id)
        net = db.fetchone("SELECT name FROM nets WHERE id = ?", (conn.net_id,))
        net_name = net["name"] if net else ""
        # The old sheet: the wire as drawn, now ending in a port where the pin was.
        nq.create_sheet_port(SheetPortData(
            sheet_id=source, port_name=b.port_name, net_name=net_name, direction="bidir",
            x=b.x, y=b.y, rotation=rotation_of(-b.ux, -b.uy), shows=PORT_SHOWS_ZONE))
        # The new sheet: a stub from the pin to the matching port, a part of the same wire — it
        # takes over this end's pin and terminal. The wire's From stays its From: the part with
        # the From pin keeps the wire's own record, the other part gets a copy of its properties.
        there = net_there(conn.net_id)
        if b.at_start:
            copy = replace(conn, id=0, from_instance_id=None, from_pin_id=None, from_terminal_id=None,
                           from_terminal_source="none")
            wtq.create_wire_connection(copy)                     # the drawn wire on the old sheet
            db.execute("UPDATE wire_segments SET connection_id = ? WHERE id = ?", (copy.id, b.segment_id))
            db.execute("UPDATE wire_connections SET sheet_id = ?, net_id = ?, to_instance_id = NULL, "
                       "to_pin_id = NULL, to_terminal_id = NULL, to_terminal_source = 'none' WHERE id = ?",
                       (target_sheet_id, there, conn.id))
            stub_connection = conn.id
        else:
            copy = replace(conn, id=0, sheet_id=target_sheet_id, net_id=there, from_instance_id=None,
                           from_pin_id=None, from_terminal_id=None, from_terminal_source="none")
            wtq.create_wire_connection(copy)                     # the stub on the new sheet
            db.execute("UPDATE wire_connections SET to_instance_id = NULL, to_pin_id = NULL, "
                       "to_terminal_id = NULL, to_terminal_source = 'none' WHERE id = ?", (conn.id,))
            stub_connection = copy.id
        db.execute("UPDATE wire_connections SET length_mm = (SELECT length_mm FROM wire_connections WHERE id = ?) "
                   "WHERE id = ?", (conn.id, copy.id))
        cable = db.fetchone("SELECT cable_id, conductor_no FROM cable_conductors WHERE connection_id = ?", (conn.id,))
        if cable is not None:
            db.execute("INSERT OR REPLACE INTO cable_conductors (connection_id, cable_id, conductor_no) "
                       "VALUES (?, ?, ?)", (copy.id, cable["cable_id"], cable["conductor_no"]))
        pin, port = (Point(round(p.x + dx, 6), round(p.y + dy, 6)) for p in b.stub)
        nq.create_wire_segment(WireSegmentData(
            sheet_id=target_sheet_id, connection_id=stub_connection,
            points=[pin, port] if b.at_start else [port, pin]))
        nq.create_sheet_port(SheetPortData(
            sheet_id=target_sheet_id, port_name=b.port_name, net_name=net_name, direction="bidir",
            x=port.x, y=port.y, rotation=rotation_of(b.ux, b.uy), shows=PORT_SHOWS_ZONE))
    db.commit()
    return summary(plan, target_sheet_id)


def summary(plan: SheetMovePlan, target_sheet_id: int) -> str:
    """ "Moved K1, K2 from Power to Signals — 3 sheet port pairs added." """
    names = {r["id"]: r["name"] for r in db.fetchall("SELECT id, name FROM sheets WHERE id IN (?, ?)",
                                                     (plan.sheet_id, target_sheet_id))}
    if plan.designations:
        what = ", ".join(plan.designations[:4]) + (f" +{len(plan.designations) - 4}"
                                                   if len(plan.designations) > 4 else "")
    else:
        n = len(plan.wires)
        what = (f"{n} wire{'s' if n != 1 else ''}" if n else
                f"{len(plan.labels) + len(plan.ports)} label{'s' if len(plan.labels) + len(plan.ports) != 1 else ''}")
    text = f"Moved {what} from {names.get(plan.sheet_id, '?')} to {names.get(target_sheet_id, '?')}"
    n = len(plan.bridges)
    if n:
        text += f" — {n} sheet port pair{'s' if n != 1 else ''} added"
    return text + "."
