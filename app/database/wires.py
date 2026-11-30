# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — physical wires and wire IDs.

A drawn wire is one wire_connection. A wire continuing on another sheet
through matching sheet ports is drawn as two (or more) wire_connections but
is ONE physical wire: one wire ID (W001…), one route and length through the
harness, one row in the Device Tree and, later, the wire list. Its ends are
the pins at the far ends of the chain (the ends at the ports are not ends).

Wire IDs are stable: assigned once, in connection order, from a counter in
project_settings ('next_wire_number'), so a deleted wire's number is never
given to another wire. Wires joined through ports share the lowest number of
the group.

A wire can be given its own ID instead of W001 (Wire Properties, the Device
Tree's Rename Wire…; design log §110): stored by wire number in wire_names,
shown wherever the ID is (wire_label). A part split off later gets a new
number, so its own automatic ID — never a second copy of the name.
"""

from __future__ import annotations

from app.database.connection import db
from app.models.net import WireConnectionData


_names_cache: tuple[tuple[int, int], dict[int, str]] | None = None


def custom_wire_names() -> dict[int, str]:
    """wire number → the ID given to it by hand (read once per change of the project)."""
    global _names_cache
    if not db.is_open:
        return {}
    key = (db.generation, db.conn.total_changes)
    if _names_cache is not None and _names_cache[0] == key:
        return _names_cache[1]
    try:
        names = {r["wire_number"]: r["name"] for r in db.fetchall("SELECT wire_number, name FROM wire_names")}
    except Exception:            # an old file before the table exists (opened read-only in a test)
        names = {}
    _names_cache = (key, names)
    return names


def automatic_label(number: int | None) -> str:
    return f"W{number:03d}" if number else ""


def wire_label(number: int | None) -> str:
    """The wire's ID: the one given by hand, else W001…"""
    if not number:
        return ""
    return custom_wire_names().get(number) or automatic_label(number)


def harness_by_number(groups: list[list[WireConnectionData]] | None = None) -> dict[int, int | None]:
    """wire number → the harness the wire is in (None: in no harness)."""
    groups = groups if groups is not None else physical_wire_groups()
    numbers = ensure_wire_numbers(groups)
    out: dict[int, int | None] = {}
    for g in groups:
        number = numbers.get(g[0].id)
        if number:
            out[number] = group_harness(g)
    return out


def _clean_name(name: str) -> str:
    return " ".join(name.split())


def rename_wires(renames: list[tuple[int, str]]) -> None:
    """
    Give several wires new IDs at once ([(connection id, name)]; "" or the
    wire's own W-number: its automatic ID). The result must be unique within
    each harness — checked on the final state, so IDs can be swapped (W001 ↔
    W002). Raises ValueError (nothing changed) on a clash or a name too long.
    """
    groups = physical_wire_groups()
    numbers = ensure_wire_numbers(groups)
    harness = harness_by_number(groups)
    new: dict[int, str] = {}
    for connection_id, name in renames:
        number = numbers.get(connection_id)
        if not number:
            raise ValueError("A wire has no ID yet (draw it onto a pin first).")
        name = _clean_name(name)
        if len(name) > 40:
            raise ValueError("A wire ID can be at most 40 characters long.")
        new[number] = name or automatic_label(number)
    final = {n: new.get(n, wire_label(n)) for n in harness}
    seen: dict[tuple[int | None, str], int] = {}
    for number, label in sorted(final.items()):
        key = (harness[number], label)
        if key in seen and (number in new or seen[key] in new):
            where = ""
            if harness[number] is not None:
                row = db.fetchone("SELECT name FROM harnesses WHERE id = ?", (harness[number],))
                where = f" in {row['name']}" if row else ""
            else:
                where = " among the wires in no harness"
            raise ValueError(f"Another wire{where} is already called {label}.")
        seen.setdefault(key, number)
    # Names of wires that no longer exist are dropped.
    db.execute("DELETE FROM wire_names WHERE wire_number NOT IN "
               "(SELECT wire_number FROM wire_connections WHERE wire_number IS NOT NULL)")
    for number, label in new.items():
        if label == automatic_label(number):
            db.execute("DELETE FROM wire_names WHERE wire_number = ?", (number,))
        else:
            db.execute("INSERT OR REPLACE INTO wire_names (wire_number, name) VALUES (?, ?)", (number, label))
    db.commit()


def set_wire_name(connection_id: int, name: str) -> str:
    """
    Give a wire (all its parts) its own ID, or "" (or its W-number) for the
    automatic one. Returns the ID now shown. IDs are unique per harness
    (design log §111): raises ValueError for one another wire of the same
    harness has, or one that is too long.
    """
    rename_wires([(connection_id, name)])
    return wire_label(ensure_wire_numbers().get(connection_id))


def duplicate_ids() -> dict[tuple[int | None, str], list[int]]:
    """(harness, ID) → the wire numbers sharing it, where more than one wire does (WIRE_ID_DUPLICATE)."""
    harness = harness_by_number()
    by_key: dict[tuple[int | None, str], list[int]] = {}
    for number, hid in harness.items():
        by_key.setdefault((hid, wire_label(number)), []).append(number)
    return {k: sorted(v) for k, v in by_key.items() if len(v) > 1}


def qualified_label(number: int | None, harness: dict[int, int | None] | None = None) -> str:
    """
    The ID, with its harness when another harness has a wire of the same ID
    ("W002 (Body Harness)") — for project-wide lists and messages.
    """
    label = wire_label(number)
    if not number:
        return label
    harness = harness if harness is not None else harness_by_number()
    mine = harness.get(number)
    if any(wire_label(n) == label and h != mine for n, h in harness.items() if n != number):
        if mine is None:
            return f"{label} (no harness)"
        row = db.fetchone("SELECT name FROM harnesses WHERE id = ?", (mine,))
        return f"{label} ({row['name']})" if row else label
    return label


def physical_wire_groups() -> list[list[WireConnectionData]]:
    """Every physical wire as the list of its wire_connections (lowest id first)."""
    from app.database import wire_type_queries as wtq
    from app.database.net_queries import port_joined_groups
    conns = {r["id"]: wtq._row_to_connection(r)
             for r in db.fetchall("SELECT * FROM wire_connections ORDER BY id")}
    grouped: set[int] = set()
    groups: list[list[WireConnectionData]] = []
    for g in port_joined_groups():
        members = [conns[i] for i in sorted(g) if i in conns]
        if len(members) >= 2:
            groups.append(members)
            grouped.update(c.id for c in members)
    groups += [[c] for cid, c in conns.items() if cid not in grouped]
    return sorted(groups, key=lambda g: g[0].id)


def pin_ends(group: list[WireConnectionData]) -> list[tuple[int, int]]:
    """(instance id, pin id) of the ends on pins — for a port-joined wire, its far ends."""
    out = []
    for c in group:
        for inst, pin in ((c.from_instance_id, c.from_pin_id), (c.to_instance_id, c.to_pin_id)):
            if inst is not None and pin is not None:
                out.append((inst, pin))
    return out


def group_harness(group: list[WireConnectionData]) -> int | None:
    """The harness a physical wire is in: the one harness its parts agree on, else none."""
    from app.database import wire_type_queries as wtq
    found = {wtq.effective_harness(c) for c in group} - {None}
    return found.pop() if len(found) == 1 else None


def ensure_wire_numbers(groups: list[list[WireConnectionData]] | None = None) -> dict[int, int]:
    """
    Give every physical wire an ID number and return {connection id: number}.
    New wires get the next number from the project counter; parts of a
    port-joined wire all get the group's lowest existing number. A number is
    one wire's only: when parts that shared it are no longer joined (a port
    renamed and disconnected), the first part keeps it and the others get
    new numbers.
    """
    groups = groups if groups is not None else physical_wire_groups()
    current = {r["id"]: r["wire_number"]
               for r in db.fetchall("SELECT id, wire_number FROM wire_connections")}
    used = [n for n in current.values() if n]
    try:
        counter = int(db.get_project_setting("next_wire_number", 0) or 0)
    except (TypeError, ValueError):
        counter = 0
    counter = max(counter, max(used, default=0) + 1, 1)
    out: dict[int, int] = {}
    changed = False
    claimed: set[int] = set()
    for group in sorted(groups, key=lambda g: min((c.id for c in g), default=0)):
        existing = sorted({n for c in group if (n := current.get(c.id))})
        number = next((n for n in existing if n not in claimed), None)
        if number is None:
            number, counter = counter, counter + 1
        claimed.add(number)
        for c in group:
            out[c.id] = number
            if current.get(c.id) != number:
                db.execute("UPDATE wire_connections SET wire_number = ? WHERE id = ?", (number, c.id))
                changed = True
    if str(counter) != str(db.get_project_setting("next_wire_number", "")):
        db.set_project_setting("next_wire_number", counter)
    elif changed:
        db.commit()
    return out


def physical_wire_of(connection_id: int) -> list[WireConnectionData]:
    """The parts of the physical wire this connection belongs to."""
    for group in physical_wire_groups():
        if any(c.id == connection_id for c in group):
            return group
    return []


# ═══════════════════════════════════════════════════════════════════
# DEVICE TREE ROWS
# ═══════════════════════════════════════════════════════════════════

def physical_wire_rows(typed_only: bool = True) -> list[dict]:
    """
    One row per physical wire, for the Device Tree: [{number, label,
    connection (first part), connection_ids, segment_id, sheet_id, net_name,
    from_label, to_label, wire_type, cross_section, colour, harness_id,
    conflict (harness names when its ends disagree), loom_id}]. With
    typed_only, wires none of whose parts has a wire type are left out.
    """
    import json

    from app.database import wire_type_queries as wtq
    groups = physical_wire_groups()
    numbers = ensure_wire_numbers(groups)
    comps = {r["id"]: (r["name"], json.loads(r["attributes_json"] or "{}"))
             for r in db.fetchall("SELECT id, name, attributes_json FROM components "
                                  "WHERE component_type = 'wire'")}
    harness_names = {r["id"]: r["name"] for r in db.fetchall("SELECT id, name FROM harnesses")}
    ends = wtq._end_labels()
    first_seg = {r["connection_id"]: (r["id"], r["sheet_id"]) for r in db.fetchall(
        "SELECT MIN(id) AS id, sheet_id, connection_id FROM wire_segments "
        "WHERE connection_id IS NOT NULL GROUP BY connection_id")}
    nets = {r["id"]: r["name"] for r in db.fetchall("SELECT id, name FROM nets")}
    looms = loom_memberships()
    out = []
    for group in groups:
        typed = [c for c in group if c.wire_type_id is not None]
        if typed_only and not typed:
            continue
        rep = group[0]
        wire_type_id = typed[0].wire_type_id if typed else None
        name, attrs = comps.get(wire_type_id, ("", {})) if wire_type_id else ("", {})
        pins = pin_ends(group)
        labels = [ends.get(p, "—") for p in pins] + ["—", "—"]
        found = sorted({h for c in group for h in wtq.auto_harness(c)[1]})
        hid = group_harness(group)
        seg = next((first_seg[c.id] for c in group if c.id in first_seg), (0, rep.sheet_id))
        loom = next((looms[c.id] for c in group if c.id in looms), None)
        out.append({
            "number": numbers.get(rep.id), "label": wire_label(numbers.get(rep.id)),
            "connection": rep, "connection_ids": [c.id for c in group],
            "segment_id": seg[0], "sheet_id": seg[1],
            "net_name": nets.get(rep.net_id, ""),
            "from_label": labels[0], "to_label": labels[1],
            "wire_type": name, "cross_section": attrs.get("cross_section_mm2"),
            "colour": attrs.get("color") or attrs.get("colour") or "",
            "harness_id": hid,
            "conflict": [harness_names.get(h, "?") for h in found] if len(found) > 1 else [],
            "loom_id": loom if loom is not None and _loom_harness(loom) == hid else None,
        })
    return out


# ═══════════════════════════════════════════════════════════════════
# LOOMS (spec §27): named groups of wires that travel together in a
# harness. Organisational only: no part number, no BOM entry. A wire is in
# at most one loom; a wire whose harness changes leaves its loom.
# ═══════════════════════════════════════════════════════════════════

def looms_for_harness(harness_id: int) -> list[tuple[int, str]]:
    return [(r["id"], r["name"]) for r in db.fetchall(
        "SELECT id, name FROM looms WHERE harness_id = ? ORDER BY name, id", (harness_id,))]


def create_loom(harness_id: int, name: str) -> int:
    name = name.strip()
    if not name:
        raise ValueError("A loom needs a name.")
    return db.lastrowid("INSERT INTO looms (harness_id, name) VALUES (?, ?)", (harness_id, name))


def rename_loom(loom_id: int, name: str) -> None:
    name = name.strip()
    if not name:
        raise ValueError("A loom needs a name.")
    db.execute("UPDATE looms SET name = ? WHERE id = ?", (name, loom_id))
    db.commit()


def delete_loom(loom_id: int) -> None:
    """Remove a loom; its wires become standalone (the members table cascades)."""
    db.execute("DELETE FROM looms WHERE id = ?", (loom_id,))
    db.commit()


def _loom_harness(loom_id: int) -> int | None:
    row = db.fetchone("SELECT harness_id FROM looms WHERE id = ?", (loom_id,))
    return row["harness_id"] if row else None


def loom_memberships() -> dict[int, int]:
    """wire_connection id → loom id."""
    return {r["connection_id"]: r["loom_id"]
            for r in db.fetchall("SELECT loom_id, connection_id FROM loom_members")}


def set_wire_loom(connection_ids: list[int], loom_id: int | None) -> None:
    """Put a physical wire (all its parts) in a loom, or none (standalone)."""
    if loom_id is not None:
        group = physical_wire_of(connection_ids[0]) if connection_ids else []
        if _loom_harness(loom_id) != group_harness(group):
            raise ValueError("A wire can only be in a loom of its own harness.")
    marks = ",".join("?" * len(connection_ids))
    db.execute(f"DELETE FROM loom_members WHERE connection_id IN ({marks})", tuple(connection_ids))
    if loom_id is not None and connection_ids:
        db.execute("INSERT INTO loom_members (loom_id, connection_id) VALUES (?, ?)",
                   (loom_id, min(connection_ids)))
    db.commit()
