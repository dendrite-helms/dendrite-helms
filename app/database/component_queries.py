# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — component database queries.
All CRUD for components, pins, symbols, and terminal groups.
"""

from __future__ import annotations

import json

from app.database.connection import db
from app.models.component import (
    Component, ComponentPin, ComponentSymbol,
    TerminalGroup, TerminalGroupEntry, TerminalGroupSeal,
)


# ═══════════════════════════════════════════════════════════════════
# COMPONENTS
# ═══════════════════════════════════════════════════════════════════

class InternalPartNumberTaken(ValueError):
    """Another component already has this internal part number (§140)."""

    def __init__(self, number: str, owner: str) -> None:
        super().__init__(f"The internal part number {number} is already used by {owner}.")
        self.number, self.owner = number, owner


def internal_part_number_owner(number: str, exclude_id: int | None = None) -> str | None:
    """The name of the component that has this internal part number (ignoring case), else None."""
    number = (number or "").strip()
    if not number:
        return None
    row = db.fetchone("SELECT name FROM components WHERE internal_part_number = ? COLLATE NOCASE AND id <> ?",
                      (number, exclude_id or 0))
    return row["name"] if row else None


def _check_internal_part_number(comp: Component) -> None:
    comp.internal_part_number = (comp.internal_part_number or "").strip()
    owner = internal_part_number_owner(comp.internal_part_number, comp.id or None)
    if owner is not None:
        raise InternalPartNumberTaken(comp.internal_part_number, owner)


def create_component(comp: Component) -> int:
    """Insert a new component and return its id. Raises InternalPartNumberTaken."""
    _check_internal_part_number(comp)
    cid = db.lastrowid(
        """
        INSERT INTO components
            (name, component_type, sub_type, manufacturer,
             part_number, description, attributes_json, internal_part_number)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            comp.name,
            comp.component_type,
            comp.sub_type,
            comp.manufacturer,
            comp.part_number,
            comp.description,
            comp.attributes_json(),
            comp.internal_part_number,
        ),
    )
    comp.id = cid

    for pin in comp.pins:
        pin.component_id = cid
        create_pin(pin)

    return cid


def update_component(comp: Component) -> None:
    """Update all fields of an existing component. Raises InternalPartNumberTaken."""
    _check_internal_part_number(comp)
    db.execute(
        """
        UPDATE components SET
            name           = ?,
            component_type = ?,
            sub_type       = ?,
            manufacturer   = ?,
            part_number    = ?,
            description    = ?,
            attributes_json = ?,
            internal_part_number = ?,
            modified_at    = datetime('now')
        WHERE id = ?
        """,
        (
            comp.name,
            comp.component_type,
            comp.sub_type,
            comp.manufacturer,
            comp.part_number,
            comp.description,
            comp.attributes_json(),
            comp.internal_part_number,
            comp.id,
        ),
    )
    db.commit()


def parts_users(component_id: int) -> list[str]:
    """The library components whose parts use this one (§141): it cannot be deleted while they do."""
    from app.models.device_parts import referenced_ids
    out = []
    for r in db.fetchall("SELECT id, name, component_type, attributes_json FROM components WHERE id <> ?",
                         (component_id,)):
        try:
            attrs = json.loads(r["attributes_json"] or "{}")
        except (TypeError, ValueError):
            continue
        if component_id in referenced_ids(r["component_type"], attrs):
            out.append(r["name"])
    return sorted(out)


def delete_refusal(component_id: int) -> str:
    """
    Why a library component may not be deleted, or "" — said before "are you
    sure?" (§144); shared by the Database Editor and the AI (§155): items are
    made from it, it is the base of other HV connectors (§131), or a part of
    a device or an assembly (§141).
    """
    from app.database.hv_assembly import check_delete
    used = [r["designation"] or "?" for r in db.fetchall(
        "SELECT designation FROM component_instances WHERE component_id = ? OR assembly_component_id = ? "
        "ORDER BY designation", (component_id, component_id))]
    if used:
        listed = ", ".join(used[:6]) + (" …" if len(used) > 6 else "")
        return (f"{len(used)} item{'s are' if len(used) != 1 else ' is'} made from it ({listed}) — "
                "delete or change those first.")
    try:
        check_delete(component_id)            # a base of other HV connectors stays (§131)
    except ValueError as exc:
        return str(exc)
    users = parts_users(component_id)         # a part of a device or an assembly stays (§141)
    if users:
        return (f"it is a part of {', '.join(users[:5])}{' …' if len(users) > 5 else ''} — "
                "remove it from their Parts first.")
    return ""


def delete_component(component_id: int) -> None:
    """Delete a component (cascades to pins and symbols)."""
    db.execute("DELETE FROM components WHERE id = ?", (component_id,))
    db.commit()


def get_component(component_id: int) -> Component | None:
    """Fetch a single component with its pins and symbols."""
    row = db.fetchone(
        "SELECT * FROM components WHERE id = ?", (component_id,)
    )
    if not row:
        return None
    comp = _row_to_component(row)
    comp.pins    = get_pins(component_id)
    comp.symbols = get_symbols(component_id)
    return comp


def get_all_components(
    component_type: str | None = None,
    sub_type: str | None = None,
) -> list[Component]:
    """
    Fetch all components, optionally filtered by type/sub_type.
    Pins and symbols are NOT loaded here — call get_component() for full detail.
    """
    if component_type and sub_type:
        rows = db.fetchall(
            "SELECT * FROM components WHERE component_type=? AND sub_type=? ORDER BY name",
            (component_type, sub_type),
        )
    elif component_type:
        rows = db.fetchall(
            "SELECT * FROM components WHERE component_type=? ORDER BY name",
            (component_type,),
        )
    else:
        rows = db.fetchall("SELECT * FROM components ORDER BY component_type, name")

    return [_row_to_component(r) for r in rows]


def component_name_exists(name: str, exclude_id: int = 0) -> bool:
    row = db.fetchone(
        "SELECT id FROM components WHERE name=? AND id!=?", (name, exclude_id)
    )
    return row is not None


def _row_to_component(row) -> Component:
    attrs: dict = {}
    if row["attributes_json"]:
        try:
            attrs = json.loads(row["attributes_json"])
        except (json.JSONDecodeError, TypeError):
            attrs = {}
    return Component(
        id=row["id"],
        name=row["name"],
        component_type=row["component_type"],
        sub_type=row["sub_type"],
        manufacturer=row["manufacturer"] or "",
        part_number=row["part_number"] or "",
        description=row["description"] or "",
        attributes=attrs,
        internal_part_number=row["internal_part_number"] or "",
    )


# ═══════════════════════════════════════════════════════════════════
# PINS
# ═══════════════════════════════════════════════════════════════════

def create_pin(pin: ComponentPin) -> int:
    pid = db.lastrowid(
        """
        INSERT INTO pins
            (component_id, pin_number, pin_name, gender, pin_type,
             x_offset_mm, y_offset_mm, terminal_group_id, stud_size, position_mm, purpose)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            pin.component_id, pin.pin_number, pin.pin_name,
            pin.gender, pin.pin_type,
            pin.x_offset_mm, pin.y_offset_mm, pin.terminal_group_id, pin.stud_size,
            pin.position_mm, pin.purpose,
        ),
    )
    pin.id = pid
    return pid


def update_pin(pin: ComponentPin) -> None:
    db.execute(
        """
        UPDATE pins SET
            pin_number        = ?,
            pin_name          = ?,
            gender            = ?,
            pin_type          = ?,
            x_offset_mm       = ?,
            y_offset_mm       = ?,
            terminal_group_id = ?,
            stud_size         = ?,
            position_mm       = ?,
            purpose           = ?
        WHERE id = ?
        """,
        (
            pin.pin_number, pin.pin_name, pin.gender,
            pin.pin_type, pin.x_offset_mm, pin.y_offset_mm,
            pin.terminal_group_id, pin.stud_size, pin.position_mm, pin.purpose, pin.id,
        ),
    )
    db.commit()


def set_pins_terminal_group(pin_ids: list[int], terminal_group_id: int | None) -> None:
    """
    Assign (or clear, if terminal_group_id is None) a Terminal Group for a
    set of cavities/pins in one call — supports assigning a single cavity,
    a contiguous range, or an arbitrary non-contiguous selection, since the
    caller just passes whichever pin ids are selected in the UI.
    """
    for pin_id in pin_ids:
        db.execute(
            "UPDATE pins SET terminal_group_id = ? WHERE id = ?",
            (terminal_group_id, pin_id),
        )
    db.commit()


def delete_pin(pin_id: int) -> None:
    db.execute("DELETE FROM pins WHERE id = ?", (pin_id,))
    db.commit()


def get_pin(pin_id: int) -> ComponentPin | None:
    row = db.fetchone("SELECT * FROM pins WHERE id = ?", (pin_id,))
    if not row:
        return None
    return ComponentPin(
        id=row["id"],
        component_id=row["component_id"],
        pin_number=row["pin_number"] or "",
        pin_name=row["pin_name"] or "",
        gender=row["gender"] or "unspecified",
        pin_type=row["pin_type"] or "signal",
        x_offset_mm=row["x_offset_mm"] or 0.0,
        y_offset_mm=row["y_offset_mm"] or 0.0,
        terminal_group_id=row["terminal_group_id"],
        instance_id=row["instance_id"],
        stud_size=row["stud_size"] or "",
        position_mm=row["position_mm"],
        purpose=row["purpose"] or "",
    )


def get_pins(component_id: int) -> list[ComponentPin]:
    """The component's library pins (splice ports of single instances excluded)."""
    rows = db.fetchall(
        "SELECT * FROM pins WHERE component_id = ? AND instance_id IS NULL "
        "ORDER BY CAST(pin_number AS INTEGER), pin_number",
        (component_id,),
    )
    return [
        ComponentPin(
            id=r["id"],
            component_id=r["component_id"],
            pin_number=r["pin_number"] or "",
            pin_name=r["pin_name"] or "",
            gender=r["gender"] or "unspecified",
            pin_type=r["pin_type"] or "signal",
            x_offset_mm=r["x_offset_mm"] or 0.0,
            y_offset_mm=r["y_offset_mm"] or 0.0,
            terminal_group_id=r["terminal_group_id"],
            stud_size=r["stud_size"] or "",
            position_mm=r["position_mm"],
            purpose=r["purpose"] or "",
        )
        for r in rows
    ]


def save_pins(component_id: int, pins: list[ComponentPin]) -> None:
    """
    Make a component's pin list match `pins`, in one transaction: pins with
    an id of this component are updated in place, pins with id 0 are added,
    and existing pins missing from the list are deleted.

    Updating in place keeps pin ids stable. Wire connections, symbol slot
    coverage and terminal-group assignments all refer to pins by id, so
    deleting and re-inserting every pin would silently detach them.
    """
    existing = {
        r["id"] for r in db.fetchall(
            "SELECT id FROM pins WHERE component_id = ? AND instance_id IS NULL", (component_id,))
    }
    keep = {p.id for p in pins if p.id in existing}
    conn = db.conn
    try:
        for pid in existing - keep:
            conn.execute("DELETE FROM pins WHERE id = ?", (pid,))
        for pin in pins:
            pin.component_id = component_id
            values = (
                pin.pin_number, pin.pin_name, pin.gender, pin.pin_type,
                pin.x_offset_mm, pin.y_offset_mm, pin.terminal_group_id, pin.stud_size,
                pin.position_mm, pin.purpose,
            )
            if pin.id in keep:
                conn.execute(
                    """
                    UPDATE pins SET pin_number = ?, pin_name = ?, gender = ?,
                        pin_type = ?, x_offset_mm = ?, y_offset_mm = ?,
                        terminal_group_id = ?, stud_size = ?, position_mm = ?, purpose = ?
                    WHERE id = ?
                    """,
                    values + (pin.id,),
                )
            else:
                cur = conn.execute(
                    """
                    INSERT INTO pins (pin_number, pin_name, gender, pin_type,
                        x_offset_mm, y_offset_mm, terminal_group_id, stud_size, position_mm, purpose,
                        component_id)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    values + (component_id,),
                )
                pin.id = cur.lastrowid or 0
        conn.commit()
    except Exception:
        conn.rollback()
        raise


def count_wire_connections_on_pins(pin_ids: list[int]) -> int:
    """How many wire connections have an end on any of these pins."""
    if not pin_ids:
        return 0
    marks = ",".join("?" * len(pin_ids))
    row = db.fetchone(
        f"SELECT COUNT(*) AS c FROM wire_connections "
        f"WHERE from_pin_id IN ({marks}) OR to_pin_id IN ({marks})",
        tuple(pin_ids) * 2,
    )
    return row["c"] if row else 0


def generate_busbar_holes(component_id: int, num_holes: int, stud_size: str) -> None:
    """A new busbar's holes (its pins, §136): Hole 1 … n, each with the given stud size."""
    if db.fetchone("SELECT 1 FROM pins WHERE component_id = ? AND instance_id IS NULL", (component_id,)):
        return
    for i in range(1, num_holes + 1):
        db.execute("INSERT INTO pins (component_id, pin_number, pin_name, gender, pin_type, stud_size) "
                   "VALUES (?, ?, ?, 'unspecified', 'power', ?)", (component_id, str(i), f"Hole {i}", stud_size))
    db.commit()


def generate_connector_pins(
    component_id: int, num_cavities: int
) -> None:
    """
    Auto-generate numbered pins for a connector.
    Only inserts if the component currently has no pins.
    """
    existing = db.fetchone(
        "SELECT COUNT(*) as c FROM pins WHERE component_id=? AND instance_id IS NULL", (component_id,)
    )
    if existing and existing["c"] > 0:
        return
    for i in range(1, num_cavities + 1):
        db.execute(
            """
            INSERT INTO pins (component_id, pin_number, pin_name, gender, pin_type)
            VALUES (?, ?, ?, 'unspecified', 'signal')
            """,
            (component_id, str(i), f"Pin {i}"),
        )
    db.commit()


# ═══════════════════════════════════════════════════════════════════
# SYMBOLS
# ═══════════════════════════════════════════════════════════════════

def create_symbol(sym: ComponentSymbol) -> int:
    sid = db.lastrowid(
        """
        INSERT INTO symbols
            (component_id, slot_index, slot_name, dxf_data,
             pin_coverage, width_mm, height_mm)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            sym.component_id,
            sym.slot_index,
            sym.slot_name,
            sym.dxf_data,
            json.dumps(sym.pin_coverage),
            sym.width_mm,
            sym.height_mm,
        ),
    )
    sym.id = sid
    return sid


def update_symbol(sym: ComponentSymbol) -> None:
    db.execute(
        """
        UPDATE symbols SET
            slot_name    = ?,
            dxf_data     = ?,
            pin_coverage = ?,
            width_mm     = ?,
            height_mm    = ?
        WHERE id = ?
        """,
        (
            sym.slot_name,
            sym.dxf_data,
            json.dumps(sym.pin_coverage),
            sym.width_mm,
            sym.height_mm,
            sym.id,
        ),
    )
    db.commit()


def delete_symbol(symbol_id: int) -> None:
    db.execute("DELETE FROM symbols WHERE id = ?", (symbol_id,))
    db.commit()


def get_symbols(component_id: int) -> list[ComponentSymbol]:
    rows = db.fetchall(
        "SELECT * FROM symbols WHERE component_id=? ORDER BY slot_index",
        (component_id,),
    )
    result = []
    for r in rows:
        coverage: list[int] = []
        if r["pin_coverage"]:
            try:
                coverage = json.loads(r["pin_coverage"])
            except (json.JSONDecodeError, TypeError):
                coverage = []
        result.append(
            ComponentSymbol(
                id=r["id"],
                component_id=r["component_id"],
                slot_index=r["slot_index"],
                slot_name=r["slot_name"] or "",
                dxf_data=r["dxf_data"] or "",
                pin_coverage=coverage,
                width_mm=r["width_mm"] or 10.0,
                height_mm=r["height_mm"] or 10.0,
            )
        )
    return result


# ═══════════════════════════════════════════════════════════════════
# TERMINAL GROUPS
# ═══════════════════════════════════════════════════════════════════

def create_terminal_group(tg: TerminalGroup) -> int:
    gid = db.lastrowid(
        """
        INSERT INTO terminal_groups
            (name, description, connector_family_ref, cavity_plug_part_num)
        VALUES (?, ?, ?, ?)
        """,
        (tg.name, tg.description, tg.connector_family_ref, tg.cavity_plug_part_num),
    )
    tg.id = gid
    for entry in tg.entries:
        entry.group_id = gid
        _create_tg_entry(entry)
    for seal in tg.seals:
        seal.group_id = gid
        _create_tg_seal(seal)
    return gid


def update_terminal_group(tg: TerminalGroup) -> None:
    db.execute(
        """
        UPDATE terminal_groups SET
            name                  = ?,
            description           = ?,
            connector_family_ref  = ?,
            cavity_plug_part_num  = ?
        WHERE id = ?
        """,
        (tg.name, tg.description, tg.connector_family_ref,
         tg.cavity_plug_part_num, tg.id),
    )
    # Replace entries and seals
    db.execute("DELETE FROM terminal_group_entries WHERE group_id=?", (tg.id,))
    db.execute("DELETE FROM terminal_group_seals   WHERE group_id=?", (tg.id,))
    for entry in tg.entries:
        entry.group_id = tg.id
        _create_tg_entry(entry)
    for seal in tg.seals:
        seal.group_id = tg.id
        _create_tg_seal(seal)
    db.commit()


def delete_terminal_group(group_id: int) -> None:
    db.execute("DELETE FROM terminal_groups WHERE id = ?", (group_id,))
    db.commit()


def get_terminal_group(group_id: int) -> TerminalGroup | None:
    row = db.fetchone("SELECT * FROM terminal_groups WHERE id=?", (group_id,))
    if not row:
        return None
    tg = _row_to_tg(row)
    tg.entries = _get_tg_entries(group_id)
    tg.seals   = _get_tg_seals(group_id)
    return tg


def get_all_terminal_groups() -> list[TerminalGroup]:
    rows = db.fetchall("SELECT * FROM terminal_groups ORDER BY name")
    groups = []
    for r in rows:
        tg = _row_to_tg(r)
        tg.entries = _get_tg_entries(tg.id)
        tg.seals   = _get_tg_seals(tg.id)
        groups.append(tg)
    return groups


def terminal_group_name_exists(name: str, exclude_id: int = 0) -> bool:
    row = db.fetchone(
        "SELECT id FROM terminal_groups WHERE name=? AND id!=?", (name, exclude_id)
    )
    return row is not None


def _row_to_tg(row) -> TerminalGroup:
    return TerminalGroup(
        id=row["id"],
        name=row["name"],
        description=row["description"] or "",
        connector_family_ref=row["connector_family_ref"] or "",
        cavity_plug_part_num=row["cavity_plug_part_num"] or "",
    )


def _create_tg_entry(entry: TerminalGroupEntry) -> None:
    db.execute(
        """
        INSERT INTO terminal_group_entries
            (group_id, terminal_component_id,
             min_cross_section_mm2, max_cross_section_mm2)
        VALUES (?, ?, ?, ?)
        """,
        (
            entry.group_id,
            entry.terminal_component_id,
            entry.min_cross_section_mm2,
            entry.max_cross_section_mm2,
        ),
    )


def _create_tg_seal(seal: TerminalGroupSeal) -> None:
    db.execute(
        """
        INSERT INTO terminal_group_seals
            (group_id, min_wire_diameter_mm, max_wire_diameter_mm, seal_part_number)
        VALUES (?, ?, ?, ?)
        """,
        (seal.group_id, seal.min_wire_diameter_mm,
         seal.max_wire_diameter_mm, seal.seal_part_number),
    )


def _get_tg_entries(group_id: int) -> list[TerminalGroupEntry]:
    rows = db.fetchall(
        """
        SELECT e.*, c.name as terminal_name
        FROM terminal_group_entries e
        LEFT JOIN components c ON c.id = e.terminal_component_id
        WHERE e.group_id = ?
        ORDER BY e.min_cross_section_mm2
        """,
        (group_id,),
    )
    return [
        TerminalGroupEntry(
            id=r["id"],
            group_id=r["group_id"],
            terminal_component_id=r["terminal_component_id"],
            terminal_name=r["terminal_name"] or "",
            min_cross_section_mm2=r["min_cross_section_mm2"],
            max_cross_section_mm2=r["max_cross_section_mm2"],
        )
        for r in rows
    ]


def _get_tg_seals(group_id: int) -> list[TerminalGroupSeal]:
    rows = db.fetchall(
        "SELECT * FROM terminal_group_seals WHERE group_id=? ORDER BY min_wire_diameter_mm",
        (group_id,),
    )
    return [
        TerminalGroupSeal(
            id=r["id"],
            group_id=r["group_id"],
            min_wire_diameter_mm=r["min_wire_diameter_mm"],
            max_wire_diameter_mm=r["max_wire_diameter_mm"],
            seal_part_number=r["seal_part_number"],
        )
        for r in rows
    ]
