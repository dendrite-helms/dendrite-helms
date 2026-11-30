# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — cables in a project (Phase 8a, design log §107).

A cable (C001 …) is an instance of a library cable type. Wires are assigned
to its conductors (every part of a port-joined wire), and keep their wire
IDs. A conductor's wire type becomes the cable's core for it (a library wire
of sub-type cable_conductor, made when first needed), so terminals, current
capacity, mm² and colour work as for any wire.

The conductors of a cable run along one route — the cable is one jacket: at
its ends they may fan out to their connectors, but not part in the middle
(route_problem). A cable is ordered by length: its longest conductor's
route (cable_length).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from app.database.connection import db
from app.models import cable as cm


@dataclass
class CableData:
    id: int
    number: int
    component_id: int | None
    type_name: str = ""
    part_number: str = ""
    sub_type: str | None = None
    attributes: dict = field(default_factory=dict)
    # conductor no → the wire_connection ids assigned to it (all parts of one wire)
    assigned: dict[int, list[int]] = field(default_factory=dict)
    name: str = ""                 # an ID given by hand instead of C001 (unique per harness)

    @property
    def label(self) -> str:
        return self.name or cm.cable_label(self.number)

    @property
    def automatic_label(self) -> str:
        return cm.cable_label(self.number)

    @property
    def hv(self) -> bool:
        return cm.is_hv(self.sub_type)

    @property
    def conductors(self) -> list[dict]:
        return cm.conductors(self.attributes)

    def conductor(self, no: int) -> dict | None:
        return next((c for c in self.conductors if c["no"] == no), None)

    def free_conductors(self) -> list[dict]:
        return [c for c in self.conductors if c["no"] not in self.assigned]

    @property
    def outer_diameter_mm(self) -> float:
        try:
            return float(self.attributes.get("outer_diameter_mm") or 0)
        except (TypeError, ValueError):
            return 0.0


class CableError(ValueError):
    """A cable change that is refused (shown to the user as is)."""


# ═══════════════════════════════════════════════════════════════════
# READING
# ═══════════════════════════════════════════════════════════════════

def _load(rows) -> list[CableData]:
    import json
    assigned: dict[int, dict[int, list[int]]] = {}
    for r in db.fetchall("SELECT connection_id, cable_id, conductor_no FROM cable_conductors ORDER BY connection_id"):
        assigned.setdefault(r["cable_id"], {}).setdefault(r["conductor_no"], []).append(r["connection_id"])
    out = []
    for r in rows:
        try:
            attrs = json.loads(r["attributes_json"] or "{}")
        except (TypeError, ValueError):
            attrs = {}
        out.append(CableData(r["id"], r["cable_number"], r["component_id"], r["name"] or "?",
                             r["part_number"] or "", r["sub_type"], attrs, assigned.get(r["id"], {}),
                             r["cable_name"] or ""))
    return out


_SELECT = ("SELECT cb.id, cb.cable_number, cb.component_id, cb.name AS cable_name, c.name, c.part_number, "
           "c.sub_type, c.attributes_json FROM cables cb LEFT JOIN components c ON c.id = cb.component_id ")


def get_cables() -> list[CableData]:
    return _load(db.fetchall(_SELECT + "ORDER BY cb.cable_number"))


def get_cable(cable_id: int) -> CableData | None:
    found = _load(db.fetchall(_SELECT + "WHERE cb.id = ?", (cable_id,)))
    return found[0] if found else None


def conductor_map() -> dict[int, tuple[int, int]]:
    """wire_connection id → (cable id, conductor no), for every conductor."""
    return {r["connection_id"]: (r["cable_id"], r["conductor_no"])
            for r in db.fetchall("SELECT connection_id, cable_id, conductor_no FROM cable_conductors")}


def cable_of(connection_id: int) -> tuple[CableData, int] | None:
    """The cable this wire is a conductor of, and its conductor number."""
    row = db.fetchone("SELECT cable_id, conductor_no FROM cable_conductors WHERE connection_id = ?",
                      (connection_id,))
    if row is None:
        return None
    cable = get_cable(row["cable_id"])
    return (cable, row["conductor_no"]) if cable is not None else None


def conductor_label(cable: CableData, no: int) -> str:
    """'2 BU' — the conductor's number and colour."""
    c = cable.conductor(no)
    return f"{no} {c['colour']}".strip() if c else str(no)


def hv_connections() -> set[int]:
    """Wire_connection ids that are conductors of an HV cable (drawn orange)."""
    return {r["connection_id"] for r in db.fetchall(
        "SELECT cc.connection_id FROM cable_conductors cc JOIN cables cb ON cb.id = cc.cable_id "
        "JOIN components c ON c.id = cb.component_id WHERE c.sub_type = ?", (cm.SUB_HV_CABLE,))}


def owner_of(cable_id: int) -> int | None:
    """The item whose cable this is — a device's attached cable or a cable assembly (§141) — else None."""
    r = db.fetchone("SELECT owner_instance_id FROM cables WHERE id = ?", (cable_id,))
    return r["owner_instance_id"] if r else None


def cable_harness(cable: CableData) -> int | None:
    """The harness a cable is in: the one its conductors agree on, else none."""
    from app.database import wire_type_queries as wtq
    found = set()
    for ids in cable.assigned.values():
        for cid in ids:
            conn = wtq.get_wire_connection(cid)
            if conn is not None:
                found.add(wtq.effective_harness(conn))
    found.discard(None)
    return found.pop() if len(found) == 1 else None


def cable_harnesses(cable: CableData) -> set[int]:
    from app.database import wire_type_queries as wtq
    found: set[int] = set()
    for ids in cable.assigned.values():
        for cid in ids:
            conn = wtq.get_wire_connection(cid)
            hid = wtq.effective_harness(conn) if conn is not None else None
            if hid is not None:
                found.add(hid)
    return found


def cables_for_harness(harness_id: int) -> list[CableData]:
    return [c for c in get_cables() if cable_harness(c) == harness_id]


# ═══════════════════════════════════════════════════════════════════
# CORES (the wire types of conductors)
# ═══════════════════════════════════════════════════════════════════

def core_type_id(cable: CableData, no: int) -> int:
    """The library wire for this conductor (CORE-{mm²}mm²-{colour}), made if missing."""
    from app.database.component_queries import create_component
    from app.models.component import CTYPE_WIRE, Component
    c = cable.conductor(no)
    if c is None:
        raise CableError(f"{cable.label} has no conductor {no}.")
    name = cm.core_name(c["cross_section_mm2"], c["colour"])
    row = db.fetchone("SELECT id FROM components WHERE name = ?", (name,))
    if row is not None:
        return row["id"]
    a = cable.attributes
    attrs = {"cross_section_mm2": c["cross_section_mm2"], "color": c["colour"],
             "outer_diameter_mm": float(a.get("core_outer_diameter_mm") or 0),
             "insulation_material": str(a.get("core_insulation") or ""),
             "temperature_rating_c": float(a.get("temperature_rating_c") or 105),
             "voltage_rating_v": float(a.get("voltage_rating_v") or 60)}
    return create_component(Component(
        name=name, component_type=CTYPE_WIRE, sub_type=cm.SUB_CABLE_CONDUCTOR,
        description=f"Cable core {c['cross_section_mm2']:g} mm² {c['colour']} (made for {cable.type_name})",
        attributes=attrs))


# ═══════════════════════════════════════════════════════════════════
# CHANGING
# ═══════════════════════════════════════════════════════════════════

def create_cable(component_id: int) -> int:
    """A new cable of this type, numbered from the project counter (C001 …)."""
    used = [r["cable_number"] for r in db.fetchall("SELECT cable_number FROM cables")]
    try:
        counter = int(db.get_project_setting("next_cable_number", 0) or 0)
    except (TypeError, ValueError):
        counter = 0
    number = max(counter, max(used, default=0) + 1, 1)
    cid = db.lastrowid("INSERT INTO cables (cable_number, component_id) VALUES (?, ?)", (number, component_id))
    db.set_project_setting("next_cable_number", number + 1)
    return cid


def assign(cable_id: int, wires: list[tuple[int, int]]) -> None:
    """
    Make wires conductors of a cable: [(wire_connection id, conductor no)].
    Every part of a port-joined wire goes with it; its wire type becomes the
    conductor's core. Refused (nothing changed) when a conductor would be
    used twice or does not exist.
    """
    from app.database import wire_type_queries as wtq
    from app.database.wires import physical_wire_of
    cable = get_cable(cable_id)
    if cable is None:
        raise CableError("That cable no longer exists.")
    valid = {c["no"] for c in cable.conductors}
    wanted: dict[int, list[int]] = {}
    for connection_id, no in wires:
        if no not in valid:
            raise CableError(f"{cable.label} has no conductor {no}.")
        parts = [c.id for c in physical_wire_of(connection_id)] or [connection_id]
        if no in wanted and not set(parts) & set(wanted[no]):
            raise CableError(f"Conductor {no} of {cable.label} is given to two wires.")
        wanted.setdefault(no, [])
        wanted[no] = sorted(set(wanted[no]) | set(parts))
    for no, parts in wanted.items():
        taken = [cid for cid in cable.assigned.get(no, []) if cid not in parts]
        if taken:
            raise CableError(f"Conductor {no} of {cable.label} already carries another wire.")
    moved_from = {r["cable_id"] for no, parts in wanted.items() for cid in parts
                  if (r := db.fetchone("SELECT cable_id FROM cable_conductors WHERE connection_id = ?", (cid,)))
                  and r["cable_id"] != cable_id}
    for no, parts in wanted.items():
        core = core_type_id(cable, no)
        for cid in parts:
            db.execute("INSERT OR REPLACE INTO cable_conductors (connection_id, cable_id, conductor_no) "
                       "VALUES (?, ?, ?)", (cid, cable_id, no))
            wtq.set_wire_type(cid, core)
    db.commit()
    # Only a cable a wire was taken from may now be empty (a new one still waits for its wires).
    for old_id in moved_from:
        if not db.fetchone("SELECT 1 FROM cable_conductors WHERE cable_id = ?", (old_id,)):
            delete_cable(old_id)


def remove_wires(connection_ids: list[int]) -> None:
    """Take wires out of their cables (all parts of each); a cable left empty is deleted."""
    from app.database.wires import physical_wire_of
    ids: set[int] = set()
    for cid in connection_ids:
        ids |= {c.id for c in physical_wire_of(cid)} | {cid}
    for cid in ids:
        db.execute("DELETE FROM cable_conductors WHERE connection_id = ?", (cid,))
    db.commit()
    prune()


def rename_cables(renames: list[tuple[int, str]]) -> None:
    """
    New IDs for cables ([(cable id, name)]; "" or its C-number: automatic).
    Unique per harness, checked on the final state (swaps work). Raises
    ValueError, nothing changed, on a clash or a name over 40 characters.
    """
    cables = {c.id: c for c in get_cables()}
    new: dict[int, str] = {}
    for cable_id, name in renames:
        cable = cables.get(cable_id)
        if cable is None:
            raise CableError("A cable no longer exists.")
        name = " ".join(name.split())
        if len(name) > 40:
            raise CableError("A cable ID can be at most 40 characters long.")
        new[cable_id] = "" if not name or name == cable.automatic_label else name
    seen: dict[tuple[int | None, str], int] = {}
    names = {r["id"]: r["name"] for r in db.fetchall("SELECT id, name FROM harnesses")}
    for cid in sorted(cables):
        cable = cables[cid]
        label = (new[cid] or cable.automatic_label) if cid in new else cable.label
        key = (cable_harness(cable), label)
        if key in seen and (cid in new or seen[key] in new):
            where = f" in {names.get(key[0], '?')}" if key[0] is not None else " among the cables in no harness"
            raise CableError(f"Another cable{where} is already called {label}.")
        seen.setdefault(key, cid)
    for cid, name in new.items():
        db.execute("UPDATE cables SET name = ? WHERE id = ?", (name or None, cid))
    db.commit()


def duplicate_cable_ids() -> dict[tuple[int | None, str], list[int]]:
    """(harness, ID) → cable ids sharing it, where more than one cable does."""
    by_key: dict[tuple[int | None, str], list[int]] = {}
    for c in get_cables():
        by_key.setdefault((cable_harness(c), c.label), []).append(c.id)
    return {k: v for k, v in by_key.items() if len(v) > 1}


def delete_cable(cable_id: int) -> None:
    db.execute("DELETE FROM cables WHERE id = ?", (cable_id,))
    db.commit()


def prune() -> None:
    """Cables without conductors (their wires deleted or taken out) go, with their markers."""
    db.execute("DELETE FROM cables WHERE NOT EXISTS "
               "(SELECT 1 FROM cable_conductors cc WHERE cc.cable_id = cables.id)")
    db.commit()


# ═══════════════════════════════════════════════════════════════════
# MARKERS (logical sheets)
# ═══════════════════════════════════════════════════════════════════

@dataclass
class MarkerData:
    id: int
    cable_id: int
    sheet_id: int
    x: float
    y: float


def get_markers(sheet_id: int) -> list[MarkerData]:
    return [MarkerData(r["id"], r["cable_id"], r["sheet_id"], r["x_mm"], r["y_mm"]) for r in db.fetchall(
        "SELECT * FROM cable_markers WHERE sheet_id = ? ORDER BY id", (sheet_id,))]


def create_marker(cable_id: int, sheet_id: int, x: float, y: float) -> int:
    mid = db.lastrowid("INSERT INTO cable_markers (cable_id, sheet_id, x_mm, y_mm) VALUES (?, ?, ?, ?)",
                       (cable_id, sheet_id, x, y))
    return mid


def move_marker(marker_id: int, x: float, y: float) -> None:
    db.execute("UPDATE cable_markers SET x_mm = ?, y_mm = ? WHERE id = ?", (x, y, marker_id))
    db.commit()


def delete_marker(marker_id: int) -> None:
    db.execute("DELETE FROM cable_markers WHERE id = ?", (marker_id,))
    db.commit()


# ═══════════════════════════════════════════════════════════════════
# LENGTH, ROUTE
# ═══════════════════════════════════════════════════════════════════

def _routes_of(cable: CableData, routes: dict) -> list:
    seen, out = set(), []
    for ids in cable.assigned.values():
        route = next((routes[c] for c in ids if c in routes), None)
        if route is not None and id(route) not in seen:
            seen.add(id(route))
            out.append(route)
    return out


def cable_length(cable: CableData, routes: dict) -> tuple[float | None, int]:
    """
    The cable's length: its longest conductor's route (the cable is cut to
    that). Returns (length or None, how many conductors have no length).
    """
    lengths, unknown = [], 0
    for ids in cable.assigned.values():
        route = next((routes[c] for c in ids if c in routes), None)
        if route is None or route.length_mm is None:
            unknown += 1
        else:
            lengths.append(route.length_mm)
    return (max(lengths) if lengths else None), unknown


def route_problem(cable: CableData, routes: dict) -> str:
    """
    Why the conductors do not run as one cable, or "". They must share the
    segments they run through together (the jacket); a conductor may leave
    only at the cable's ends, not part from the others and come back.
    """
    paths = [r.segment_ids for r in _routes_of(cable, routes) if r.segment_ids]
    if len(paths) < 2:
        return ""
    trunk = set(paths[0]).intersection(*map(set, paths[1:]))
    if not trunk:
        return "its conductors share no segment — they do not run together"
    for path in paths:
        where = [i for i, s in enumerate(path) if s in trunk]
        if where != list(range(where[0], where[-1] + 1)):
            return "a conductor leaves the others in the middle of the cable and joins them again"
    return ""
