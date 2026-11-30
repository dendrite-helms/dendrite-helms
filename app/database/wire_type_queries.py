# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — wire type assignment and automatic terminal assignment.

Ties together three things that already existed independently:
  - a wire component's attributes (cross_section_mm2, temperature_rating_c)
  - a pin's assigned Terminal Group (pins.terminal_group_id) and that
    group's cross-section-ranged entries
  - the wire_connections table (previously unused/dead) linking a net to
    the two specific pins it connects

Automatic terminal assignment: given a wire_connection's wire_type_id and
each end's pin, pick the terminal whose Terminal Group entry range covers
the wire's cross-section. Manual override replaces that pick and is logged
to terminal_assignment_log. Changing the wire type re-evaluates both ends.
Enforcement (Off/Warn/Strict, project_settings key "wire_enforcement")
governs whether an unresolved/violating assignment blocks the change.
"""

from __future__ import annotations

from dataclasses import replace

from app.database.connection import db
from app.database.component_queries import get_component, get_pin, get_terminal_group
from app.models.net import WireConnectionData
from app.utils import wire_calc

_ENDS = ("from", "to")


# ═══════════════════════════════════════════════════════════════════
# WIRE CONNECTIONS — CRUD
# ═══════════════════════════════════════════════════════════════════

def create_wire_connection(conn: WireConnectionData) -> int:
    cid = db.lastrowid(
        """
        INSERT INTO wire_connections
            (net_id, sheet_id, from_instance_id, from_pin_id,
             to_instance_id, to_pin_id, wire_type_id, expected_current_a,
             from_terminal_id, from_terminal_source,
             to_terminal_id, to_terminal_source, harness_id, harness_source)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            conn.net_id, conn.sheet_id, conn.from_instance_id, conn.from_pin_id,
            conn.to_instance_id, conn.to_pin_id, conn.wire_type_id, conn.expected_current_a,
            conn.from_terminal_id, conn.from_terminal_source,
            conn.to_terminal_id, conn.to_terminal_source,
            conn.harness_id, conn.harness_source,
        ),
    )
    conn.id = cid
    return cid


def get_wire_connection(connection_id: int) -> WireConnectionData | None:
    row = db.fetchone("SELECT * FROM wire_connections WHERE id = ?", (connection_id,))
    if not row:
        return None
    return _row_to_connection(row)


def get_wire_connection_for_net(net_id: int) -> WireConnectionData | None:
    row = db.fetchone("SELECT * FROM wire_connections WHERE net_id = ?", (net_id,))
    return _row_to_connection(row) if row else None


def _row_to_connection(row) -> WireConnectionData:
    return WireConnectionData(
        id=row["id"],
        net_id=row["net_id"],
        sheet_id=row["sheet_id"],
        from_instance_id=row["from_instance_id"],
        from_pin_id=row["from_pin_id"],
        to_instance_id=row["to_instance_id"],
        to_pin_id=row["to_pin_id"],
        wire_type_id=row["wire_type_id"],
        expected_current_a=row["expected_current_a"],
        from_terminal_id=row["from_terminal_id"],
        from_terminal_source=row["from_terminal_source"],
        to_terminal_id=row["to_terminal_id"],
        to_terminal_source=row["to_terminal_source"],
        harness_id=row["harness_id"],
        harness_source=row["harness_source"],
        length_mm=row["length_mm"],
    )


def _save_connection(conn: WireConnectionData) -> None:
    db.execute(
        """
        UPDATE wire_connections SET
            from_instance_id      = ?,
            from_pin_id           = ?,
            to_instance_id        = ?,
            to_pin_id             = ?,
            wire_type_id          = ?,
            expected_current_a    = ?,
            from_terminal_id      = ?,
            from_terminal_source  = ?,
            to_terminal_id        = ?,
            to_terminal_source    = ?,
            harness_id            = ?,
            harness_source        = ?
        WHERE id = ?
        """,
        (
            conn.from_instance_id, conn.from_pin_id,
            conn.to_instance_id, conn.to_pin_id,
            conn.wire_type_id, conn.expected_current_a,
            conn.from_terminal_id, conn.from_terminal_source,
            conn.to_terminal_id, conn.to_terminal_source,
            conn.harness_id, conn.harness_source,
            conn.id,
        ),
    )
    db.commit()


def delete_wire_connection(connection_id: int) -> None:
    db.execute("DELETE FROM wire_connections WHERE id = ?", (connection_id,))
    db.commit()


# ═══════════════════════════════════════════════════════════════════
# AUTOMATIC TERMINAL ASSIGNMENT
# ═══════════════════════════════════════════════════════════════════

def auto_assign_terminal(pin_id: int | None, cross_section_mm2: float | None) -> int | None:
    """
    Return the terminal component id whose Terminal Group entry range
    covers cross_section_mm2, for the Terminal Group assigned to pin_id.
    None if the pin has no group assigned, or no entry's range matches.
    """
    if pin_id is None or cross_section_mm2 is None:
        return None
    pin = get_pin(pin_id)
    if pin is None or pin.terminal_group_id is None:
        return None
    group = get_terminal_group(pin.terminal_group_id)
    if group is None:
        return None
    for entry in group.entries:
        if entry.min_cross_section_mm2 <= cross_section_mm2 <= entry.max_cross_section_mm2:
            return entry.terminal_component_id
    return None


def _wire_cross_section(wire_type_id: int | None) -> float | None:
    if wire_type_id is None:
        return None
    comp = get_component(wire_type_id)
    if comp is None:
        return None
    return comp.attributes.get("cross_section_mm2")


def evaluate_connection(conn: WireConnectionData) -> WireConnectionData:
    """
    Re-run automatic terminal assignment for both ends of a connection
    whose terminal_source is currently 'auto' or 'none' (a 'manual'
    override is left untouched — that's the whole point of overriding).
    Does not persist; call _save_connection() with the result if desired.
    """
    cross_section = _wire_cross_section(conn.wire_type_id)
    conn = replace(conn)

    if conn.from_terminal_source != "manual":
        picked = auto_assign_terminal(conn.from_pin_id, cross_section)
        conn.from_terminal_id = picked
        conn.from_terminal_source = "auto" if picked is not None else "none"

    if conn.to_terminal_source != "manual":
        picked = auto_assign_terminal(conn.to_pin_id, cross_section)
        conn.to_terminal_id = picked
        conn.to_terminal_source = "auto" if picked is not None else "none"

    return conn


def set_wire_type(connection_id: int, wire_type_id: int | None) -> WireConnectionData:
    """Assign a wire type and re-evaluate (auto-reassign) both ends' terminals."""
    conn = get_wire_connection(connection_id)
    if conn is None:
        raise ValueError(f"No wire_connection with id {connection_id}")
    conn.wire_type_id = wire_type_id
    conn = evaluate_connection(conn)
    _save_connection(conn)
    return conn


def set_terminal_override(
    connection_id: int, end: str, terminal_id: int | None, note: str = ""
) -> WireConnectionData:
    """Manually pin one end's terminal, overriding auto-assignment, and log it."""
    if end not in _ENDS:
        raise ValueError(f"end must be 'from' or 'to', got {end!r}")
    conn = get_wire_connection(connection_id)
    if conn is None:
        raise ValueError(f"No wire_connection with id {connection_id}")

    old_terminal_id = conn.from_terminal_id if end == "from" else conn.to_terminal_id
    if end == "from":
        conn.from_terminal_id = terminal_id
        conn.from_terminal_source = "manual"
    else:
        conn.to_terminal_id = terminal_id
        conn.to_terminal_source = "manual"

    _save_connection(conn)
    _log_terminal_change(connection_id, end, old_terminal_id, terminal_id, "manual", note)
    return conn


def clear_terminal_override(connection_id: int, end: str, note: str = "") -> WireConnectionData:
    """Revert one end back to automatic assignment and log it."""
    if end not in _ENDS:
        raise ValueError(f"end must be 'from' or 'to', got {end!r}")
    conn = get_wire_connection(connection_id)
    if conn is None:
        raise ValueError(f"No wire_connection with id {connection_id}")

    old_terminal_id = conn.from_terminal_id if end == "from" else conn.to_terminal_id
    if end == "from":
        conn.from_terminal_source = "none"
    else:
        conn.to_terminal_source = "none"
    conn = evaluate_connection(conn)
    _save_connection(conn)

    new_terminal_id = conn.from_terminal_id if end == "from" else conn.to_terminal_id
    _log_terminal_change(connection_id, end, old_terminal_id, new_terminal_id, "auto", note)
    return conn


# ═══════════════════════════════════════════════════════════════════
# LINKING DRAWN WIRES TO PINS
# ═══════════════════════════════════════════════════════════════════

PinEnd = tuple[int, int]   # (instance_id, pin_id)


def link_segment_to_pins(
    segment_id: int, from_end: PinEnd | None, to_end: PinEnd | None
) -> WireConnectionData | None:
    """
    Record which pins a drawn wire's ends sit on. from_end is the pin at
    the polyline's first point, to_end the pin at its last point; None
    means that end is not on a pin.

    The first time an end lands on a pin, a wire_connection (on a new
    auto-named net) is created and the segment linked to it. After that the
    connection keeps its wire type and current, and only its ends are
    updated. Swapped ends (the polyline was reversed by a merge) carry their
    terminal data with them. A manual terminal override on an end that now
    sits on a different pin no longer applies, so it is cleared and logged.
    Terminals are then re-assigned automatically.
    """
    row = db.fetchone("SELECT connection_id FROM wire_segments WHERE id = ?", (segment_id,))
    if row is None:
        raise ValueError(f"No wire_segment with id {segment_id}")
    conn = get_wire_connection(row["connection_id"]) if row["connection_id"] else None
    if conn is None:
        if from_end is None and to_end is None:
            return None
        conn = ensure_segment_connection(segment_id)

    old_from = _pin_end(conn.from_instance_id, conn.from_pin_id)
    old_to = _pin_end(conn.to_instance_id, conn.to_pin_id)
    if old_from != old_to and (from_end, to_end) == (old_to, old_from):
        conn = replace(
            conn,
            from_instance_id=conn.to_instance_id, from_pin_id=conn.to_pin_id,
            from_terminal_id=conn.to_terminal_id, from_terminal_source=conn.to_terminal_source,
            to_instance_id=conn.from_instance_id, to_pin_id=conn.from_pin_id,
            to_terminal_id=conn.from_terminal_id, to_terminal_source=conn.from_terminal_source,
        )
        old_from, old_to = old_to, old_from

    cleared: list[tuple[str, int | None]] = []
    if from_end != old_from:
        conn.from_instance_id, conn.from_pin_id = from_end or (None, None)
        if conn.from_terminal_source == "manual":
            cleared.append(("from", conn.from_terminal_id))
            conn.from_terminal_source = "none"
    if to_end != old_to:
        conn.to_instance_id, conn.to_pin_id = to_end or (None, None)
        if conn.to_terminal_source == "manual":
            cleared.append(("to", conn.to_terminal_id))
            conn.to_terminal_source = "none"

    conn = evaluate_connection(conn)
    _save_connection(conn)
    for end, old_terminal_id in cleared:
        new_terminal_id = conn.from_terminal_id if end == "from" else conn.to_terminal_id
        _log_terminal_change(
            conn.id, end, old_terminal_id, new_terminal_id, "auto",
            "manual override cleared: wire end moved to a different pin",
        )
    return conn


def ensure_segment_connection(segment_id: int) -> WireConnectionData:
    """
    The segment's wire_connection, creating one (on a new auto-named net)
    if it has none yet — e.g. to give a wire touching no pin a wire type,
    or to let a net label name it.
    """
    from app.database import net_queries

    row = db.fetchone(
        "SELECT sheet_id, connection_id FROM wire_segments WHERE id = ?", (segment_id,)
    )
    if row is None:
        raise ValueError(f"No wire_segment with id {segment_id}")
    if row["connection_id"]:
        conn = get_wire_connection(row["connection_id"])
        if conn is not None:
            return conn
    sheet_id = row["sheet_id"]
    net_id = net_queries.get_or_create_net(net_queries._next_auto_net_name(sheet_id), sheet_id)
    conn = WireConnectionData(net_id=net_id, sheet_id=sheet_id)
    create_wire_connection(conn)
    db.execute("UPDATE wire_segments SET connection_id = ? WHERE id = ?", (conn.id, segment_id))
    db.commit()
    return conn


# ═══════════════════════════════════════════════════════════════════
# WIRE PROPERTIES (wire type, load current, terminal per end)
# ═══════════════════════════════════════════════════════════════════
# A terminal choice per end is either None (automatic, from the pin's
# Terminal Group) or a terminal component id (manual override).

def _with_properties(
    conn: WireConnectionData, wire_type_id: int | None, expected_current_a: float | None,
    from_terminal: int | None, to_terminal: int | None,
) -> WireConnectionData:
    new = replace(conn, wire_type_id=wire_type_id, expected_current_a=expected_current_a)
    for end, choice in (("from", from_terminal), ("to", to_terminal)):
        if choice is None:
            setattr(new, f"{end}_terminal_source", "none")   # re-evaluated below
        else:
            setattr(new, f"{end}_terminal_id", choice)
            setattr(new, f"{end}_terminal_source", "manual")
    return evaluate_connection(new)


def preview_wire_properties(
    conn: WireConnectionData, wire_type_id: int | None, expected_current_a: float | None,
    from_terminal: int | None, to_terminal: int | None,
) -> tuple[WireConnectionData, list[str], bool]:
    """
    What applying these properties would give, without saving:
    (resulting connection, violations, blocked). blocked is True when the
    project's enforcement mode is 'strict' and there are violations.
    """
    preview = _with_properties(conn, wire_type_id, expected_current_a, from_terminal, to_terminal)
    violations = get_connection_violations(preview)
    blocked = get_wire_enforcement_mode() == "strict" and bool(violations)
    return preview, violations, blocked


def apply_wire_properties(
    connection_id: int, wire_type_id: int | None, expected_current_a: float | None,
    from_terminal: int | None, to_terminal: int | None, note: str = "",
) -> WireConnectionData:
    """Save wire type, load current and terminal choices; log override changes."""
    old = get_wire_connection(connection_id)
    if old is None:
        raise ValueError(f"No wire_connection with id {connection_id}")
    new = _with_properties(old, wire_type_id, expected_current_a, from_terminal, to_terminal)
    _save_connection(new)
    for end in _ENDS:
        old_id, old_src = getattr(old, f"{end}_terminal_id"), getattr(old, f"{end}_terminal_source")
        new_id, new_src = getattr(new, f"{end}_terminal_id"), getattr(new, f"{end}_terminal_source")
        if new_src == "manual" and (old_src != "manual" or old_id != new_id):
            _log_terminal_change(connection_id, end, old_id, new_id, "manual", note)
        elif old_src == "manual" and new_src != "manual":
            _log_terminal_change(connection_id, end, old_id, new_id, "auto",
                                 note or "manual override cleared")
    return new


def get_net_wire_list() -> list[dict]:
    """
    Every net in the project with its wires, for the Net List panel:
    [{net_id, net_name, sheet_id, wires: [{connection, segment_id,
      from_label, to_label, wire_type, from_terminal, to_terminal,
      violations}]}], ordered by net name. Nets with no wires are included
    (e.g. a label not yet on any wire).
    """
    names = {r["id"]: r["name"] for r in db.fetchall("SELECT id, name FROM components")}
    ends = _end_labels()
    harness = _harness_resolver()
    nets = [
        {"net_id": r["id"], "net_name": r["name"], "sheet_id": r["sheet_id"],
         "name_source": r["name_source"], "wires": []}
        for r in db.fetchall("SELECT id, name, sheet_id, name_source FROM nets ORDER BY name, sheet_id")
    ]
    by_id = {n["net_id"]: n for n in nets}
    rows = db.fetchall(
        """
        SELECT wc.*, MIN(ws.id) AS segment_id
        FROM wire_connections wc
        LEFT JOIN wire_segments ws ON ws.connection_id = wc.id
        GROUP BY wc.id ORDER BY wc.id
        """
    )
    for r in rows:
        conn = _row_to_connection(r)
        net = by_id.get(conn.net_id)
        if net is None:
            continue
        net["wires"].append({
            "connection": conn,
            "segment_id": r["segment_id"],
            "from_label": ends.get((conn.from_instance_id, conn.from_pin_id), "—"),
            "to_label": ends.get((conn.to_instance_id, conn.to_pin_id), "—"),
            "wire_type": names.get(conn.wire_type_id, ""),
            "from_terminal": names.get(conn.from_terminal_id, ""),
            "to_terminal": names.get(conn.to_terminal_id, ""),
            "harness": harness(conn)[1],
            "harness_id": harness(conn)[0],
            "violations": get_connection_violations(conn)
                          + ([m] if (m := harness_conflict_message(conn)) else []),
        })
    return nets


def _end_labels() -> dict[tuple[int | None, int | None], str]:
    """(instance_id, pin_id) → 'X1:2' for every wire end on a pin; a test contact 'TP1.2 (on A2-C1:7)' (§169)."""
    from app.database.contacts import where_on
    out = {}
    for r in db.fetchall(
            """
            SELECT DISTINCT ci.id AS iid, p.id AS pid, ci.designation, p.pin_number, c.component_type
            FROM wire_connections wc
            JOIN component_instances ci ON ci.id IN (wc.from_instance_id, wc.to_instance_id)
            JOIN components c ON c.id = ci.component_id
            JOIN pins p ON p.id IN (wc.from_pin_id, wc.to_pin_id)
            WHERE p.component_id = ci.component_id
            """):
        desig = r["designation"] or "?"
        if r["component_type"] == "test_contact":
            on = where_on(r["iid"])
            out[(r["iid"], r["pid"])] = f"{desig} (on {on})" if on else desig
        else:
            out[(r["iid"], r["pid"])] = f"{desig}:{r['pin_number']}"
    return out


# ═══════════════════════════════════════════════════════════════════
# WIRE → HARNESS
# ═══════════════════════════════════════════════════════════════════
# A wire belongs to the harness of the connectors it is crimped into. Devices
# (ECU, relay, fuse) sit in vehicle sections, not harnesses, so they do not
# count. Worked out on read, so it follows connectors moving between
# harnesses. One wire belongs to one harness: a wire whose ends are in two
# different harnesses is in none (whatever was chosen by hand), is drawn in
# a warning colour and reported, until the drawing is corrected. Otherwise
# the engineer can choose a harness by hand (harness_source = 'manual').

def auto_harness(conn: WireConnectionData) -> tuple[int | None, list[int]]:
    """(harness id, or None) and the distinct harness ids found at the ends."""
    found: list[int] = []
    for inst in (conn.from_instance_id, conn.to_instance_id):
        if inst is None:
            continue
        row = db.fetchone("SELECT harness_id FROM component_instances WHERE id = ?", (inst,))
        if row and row["harness_id"] is not None and row["harness_id"] not in found:
            found.append(row["harness_id"])
    return (found[0] if len(found) == 1 else None), found


def harness_conflict(conn: WireConnectionData) -> list[int]:
    """The harnesses of its ends, when they are more than one (else [])."""
    found = auto_harness(conn)[1]
    return found if len(found) > 1 else []


def harness_conflict_message(conn: WireConnectionData) -> str:
    found = harness_conflict(conn)
    if not found:
        return ""
    names = {r["id"]: r["name"] for r in db.fetchall("SELECT id, name FROM harnesses")}
    return ("connects connectors in different harnesses ("
            + " and ".join(names.get(h, "?") for h in found)
            + "); one wire belongs to one harness")


def effective_harness(conn: WireConnectionData) -> int | None:
    """The harness this wire is in: none if its ends disagree, else the manual
    choice, else the automatic one."""
    auto_id, found = auto_harness(conn)
    if len(found) > 1:
        return None
    if conn.harness_source == "manual":
        return conn.harness_id
    return auto_id


def _harness_resolver():
    """conn → (harness id or None, harness name or '') with names cached."""
    names = {r["id"]: r["name"] for r in db.fetchall("SELECT id, name FROM harnesses")}

    def resolve(conn: WireConnectionData) -> tuple[int | None, str]:
        hid = effective_harness(conn)
        return hid, names.get(hid, "")
    return resolve


def set_wire_harness(connection_id: int, choice: int | None | str) -> WireConnectionData:
    """
    choice: 'auto' (follow its connectors), a harness id, or None for
    deliberately not in any harness.
    """
    conn = get_wire_connection(connection_id)
    if conn is None:
        raise ValueError(f"No wire_connection with id {connection_id}")
    if choice == "auto":
        conn.harness_source, conn.harness_id = "auto", None
    else:
        conn.harness_source = "manual"
        conn.harness_id = choice if isinstance(choice, int) else None
    _save_connection(conn)
    return conn


def get_harness_wires() -> list[dict]:
    """
    Every wire with a wire type, for the Device Tree: [{connection, segment_id,
    sheet_id, net_name, from_label, to_label, wire_type, harness_id,
    conflict}] where conflict names the harnesses of the ends when they
    disagree and no harness was chosen.
    """
    names = {r["id"]: r["name"] for r in db.fetchall("SELECT id, name FROM components")}
    harness_names = {r["id"]: r["name"] for r in db.fetchall("SELECT id, name FROM harnesses")}
    ends = _end_labels()
    rows = db.fetchall(
        """
        SELECT wc.*, MIN(ws.id) AS segment_id, n.name AS net_name
        FROM wire_connections wc
        LEFT JOIN wire_segments ws ON ws.connection_id = wc.id
        LEFT JOIN nets n ON n.id = wc.net_id
        WHERE wc.wire_type_id IS NOT NULL
        GROUP BY wc.id ORDER BY n.name, wc.id
        """
    )
    out = []
    for r in rows:
        conn = _row_to_connection(r)
        _auto_id, found = auto_harness(conn)
        hid = effective_harness(conn)
        conflict = [harness_names.get(h, "?") for h in found] if len(found) > 1 else []
        out.append({
            "connection": conn, "segment_id": r["segment_id"], "sheet_id": conn.sheet_id,
            "net_name": r["net_name"] or "",
            "from_label": ends.get((conn.from_instance_id, conn.from_pin_id), "—"),
            "to_label": ends.get((conn.to_instance_id, conn.to_pin_id), "—"),
            "wire_type": names.get(conn.wire_type_id, ""),
            "harness_id": hid, "conflict": conflict,
        })
    return out


def _pin_end(instance_id: int | None, pin_id: int | None) -> PinEnd | None:
    if instance_id is None or pin_id is None:
        return None
    return (instance_id, pin_id)


def _log_terminal_change(
    connection_id: int, end: str, old_terminal_id: int | None,
    new_terminal_id: int | None, source: str, note: str,
) -> None:
    db.execute(
        """
        INSERT INTO terminal_assignment_log
            (wire_connection_id, end, old_terminal_id, new_terminal_id, source, note)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (connection_id, end, old_terminal_id, new_terminal_id, source, note),
    )
    db.commit()


def get_terminal_assignment_log(connection_id: int) -> list[dict]:
    rows = db.fetchall(
        """
        SELECT * FROM terminal_assignment_log
        WHERE wire_connection_id = ?
        ORDER BY id
        """,
        (connection_id,),
    )
    return [dict(r) for r in rows]


# ═══════════════════════════════════════════════════════════════════
# ENFORCEMENT (Off / Warn / Strict) AND CAPACITY
# ═══════════════════════════════════════════════════════════════════

def get_wire_enforcement_mode() -> str:
    return (db.get_project_setting("wire_enforcement", "warn") or "warn").lower()


def get_ambient_temp_c() -> float:
    return float(db.get_project_setting("ambient_temp_c", 85.0))


def _no_terminals(component_id: int | None) -> bool:
    """Wires end on this part's pins without terminals (§170): a device ticked so, or a test contact."""
    comp = get_component(component_id) if component_id else None
    if comp is None:
        return False
    if comp.component_type == "test_contact":
        return True
    return comp.component_type == "device" and bool(comp.attributes.get("no_terminals"))


def get_connection_violations(conn: WireConnectionData) -> list[str]:
    """
    Human-readable violation messages for a connection's current
    wire type / terminal assignment / expected load. Empty list = clean.
    """
    violations: list[str] = []
    if conn.wire_type_id is None:
        return violations  # no wire type chosen yet — nothing to check

    cross_section = _wire_cross_section(conn.wire_type_id)

    for end, pin_id, terminal_id, inst_id in (
        ("from", conn.from_pin_id, conn.from_terminal_id, conn.from_instance_id),
        ("to", conn.to_pin_id, conn.to_terminal_id, conn.to_instance_id),
    ):
        if pin_id is None:
            continue
        pin = get_pin(pin_id)
        if pin is not None and pin.instance_id is not None:
            continue   # a splice port: wires are joined in the splice, no terminal
        if pin is not None and _no_terminals(pin.component_id):
            # A device ticked "without terminals" (soldered, screwed), or a test contact (§170) — whose
            # chosen pin must still take the wire (§176).
            from app.database.contacts import pin_fit
            misfit = pin_fit(inst_id, cross_section) if inst_id else ""
            if misfit:
                desig = db.fetchone("SELECT designation FROM component_instances WHERE id = ?", (inst_id,))
                violations.append(f"{end} end {desig['designation'] if desig else ''}: {misfit}".replace("  ", " "))
            continue
        if pin is not None and pin.terminal_group_id is None:
            violations.append(f"{end} pin has no Terminal Group assigned")
        elif terminal_id is None:
            violations.append(
                f"no terminal in the {end} pin's Terminal Group matches "
                f"{cross_section} mm²"
            )

    if conn.expected_current_a is not None and cross_section is not None:
        wire = get_component(conn.wire_type_id)
        insulation_c = (wire.attributes.get("temperature_rating_c", 105.0)
                         if wire else 105.0)
        capacity = wire_calc.current_capacity_a(
            cross_section, ambient_c=get_ambient_temp_c(),
            insulation_rating_c=insulation_c,
        )
        if conn.expected_current_a > capacity:
            violations.append(
                f"expected load {conn.expected_current_a:.1f} A exceeds derated "
                f"capacity {capacity:.1f} A for {cross_section} mm²"
            )

    return violations


def check_wire_type_change(
    conn: WireConnectionData, new_wire_type_id: int | None
) -> tuple[list[str], bool]:
    """
    Preview the effect of changing conn's wire type without persisting:
    returns (violations, blocked). blocked is True only when enforcement
    mode is 'strict' and violations is non-empty — callers should refuse
    to apply the change in that case (Warn just surfaces the violations).
    """
    preview = replace(conn, wire_type_id=new_wire_type_id)
    preview = evaluate_connection(preview)
    violations = get_connection_violations(preview)
    mode = get_wire_enforcement_mode()
    blocked = mode == "strict" and bool(violations)
    return violations, blocked
