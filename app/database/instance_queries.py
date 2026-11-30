# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — instance database queries.
CRUD for vehicle_sections, harnesses, component_instances, placements.
Column names match the Phase 1 schema exactly.
"""

from __future__ import annotations

import json

from app.database import item_values
from app.database.connection import db
from app.models.instance import (
    HarnessData, InstanceData, PlacementData, VehicleSection,
    STATE_NORMAL, STATE_UNPLACED, STATE_ORPHANED,
    default_prefix, next_designation,
)


# ═══════════════════════════════════════════════════════════════════
# VEHICLE SECTIONS
# ═══════════════════════════════════════════════════════════════════

def create_vehicle_section(section: VehicleSection) -> int:
    sid = db.lastrowid(
        "INSERT INTO vehicle_sections (name, order_index) VALUES (?,?)",
        (section.name, section.sort_order),
    )
    section.id = sid
    return sid


def update_vehicle_section(section: VehicleSection) -> None:
    db.execute(
        "UPDATE vehicle_sections SET name=?, order_index=? WHERE id=?",
        (section.name, section.sort_order, section.id),
    )
    db.commit()


def delete_vehicle_section(section_id: int) -> None:
    db.execute("DELETE FROM vehicle_sections WHERE id=?", (section_id,))
    db.commit()


def get_all_vehicle_sections() -> list[VehicleSection]:
    rows = db.fetchall("SELECT * FROM vehicle_sections ORDER BY order_index, name")
    return [
        VehicleSection(
            id=r["id"], name=r["name"],
            description=r["location_code"] or "",
            sort_order=r["order_index"],
        )
        for r in rows
    ]


# ═══════════════════════════════════════════════════════════════════
# HARNESSES
# ═══════════════════════════════════════════════════════════════════

def create_harness(harness: HarnessData) -> int:
    hid = db.lastrowid(
        "INSERT INTO harnesses (name, description, order_index) VALUES (?,?,?)",
        (harness.name, harness.description, harness.sort_order),
    )
    harness.id = hid
    return hid


def update_harness(harness: HarnessData) -> None:
    db.execute(
        "UPDATE harnesses SET name=?, description=?, order_index=? WHERE id=?",
        (harness.name, harness.description, harness.sort_order, harness.id),
    )
    db.commit()


def delete_harness(harness_id: int) -> None:
    # Wires placed in this harness by hand go back to following their connectors.
    db.execute(
        "UPDATE wire_connections SET harness_source='auto', harness_id=NULL WHERE harness_id=?",
        (harness_id,),
    )
    db.execute("DELETE FROM harnesses WHERE id=?", (harness_id,))
    db.commit()


def get_all_harnesses() -> list[HarnessData]:
    rows = db.fetchall("SELECT * FROM harnesses ORDER BY order_index, name")
    return [
        HarnessData(
            id=r["id"], name=r["name"],
            description=r["description"] or "",
            sort_order=r["order_index"],
        )
        for r in rows
    ]


# ═══════════════════════════════════════════════════════════════════
# COMPONENT INSTANCES  (master layer)
# ═══════════════════════════════════════════════════════════════════

def _check_assignment(inst: InstanceData) -> None:
    """An instance belongs to a vehicle section or a harness, never both."""
    if inst.vehicle_section_id is not None and inst.harness_id is not None:
        raise ValueError(
            f"Item {inst.designation or inst.id} cannot belong to both a "
            "vehicle section and a harness."
        )


def create_instance(inst: InstanceData) -> int:
    _check_assignment(inst)
    iid = db.lastrowid(
        """
        INSERT INTO component_instances
            (component_id, designation, location, section_id, harness_id,
             instance_state, notes, parent_instance_id, part_slot, part_role, assembly_component_id)
        VALUES (?,?,?,?,?,?,?,?,?,?,?)
        """,
        (
            inst.component_id,
            inst.designation,
            inst.location_description,
            inst.vehicle_section_id,
            inst.harness_id,
            inst.state or STATE_UNPLACED,
            "",
            inst.parent_instance_id,
            inst.part_slot,
            inst.part_role,
            inst.assembly_component_id,
        ),
    )
    inst.id = iid
    return iid


def update_instance(inst: InstanceData) -> None:
    """
    Store an item. Its parts (§141) keep their parent's assignment and are
    renamed with it (A1 → A7: A1-X1 → A7-X1), as are the cables it owns.
    """
    _check_assignment(inst)
    old = db.fetchone("SELECT designation FROM component_instances WHERE id = ?", (inst.id,))
    db.execute(
        "UPDATE component_instances SET section_id = ?, harness_id = ? WHERE parent_instance_id = ?",
        (inst.vehicle_section_id, inst.harness_id, inst.id))
    if old is not None and (old["designation"] or "") != (inst.designation or ""):
        db.execute("UPDATE component_instances SET designation = ? || '-' || part_slot "
                   "WHERE parent_instance_id = ?", (inst.designation, inst.id))
        db.execute("UPDATE cables SET name = ? || CASE WHEN name LIKE '%-%' "
                   "THEN substr(name, instr(name, '-')) ELSE '' END WHERE owner_instance_id = ?",
                   (inst.designation, inst.id))
    db.execute(
        """
        UPDATE component_instances SET
            designation   = ?,
            location      = ?,
            section_id    = ?,
            harness_id    = ?,
            instance_state= ?
        WHERE id = ?
        """,
        (
            inst.designation,
            inst.location_description,
            inst.vehicle_section_id,
            inst.harness_id,
            inst.state,
            inst.id,
        ),
    )
    db.commit()


def delete_instance(instance_id: int) -> None:
    """Delete an item — with its parts (§141: they cascade) and the conductors it and they own."""
    from app.database.net_queries import delete_owned_wires
    for r in db.fetchall("SELECT id FROM component_instances WHERE parent_instance_id = ?", (instance_id,)):
        delete_owned_wires(r["id"])
    delete_owned_wires(instance_id)
    db.execute("DELETE FROM component_instances WHERE id=?", (instance_id,))
    db.commit()


def get_instance(instance_id: int) -> InstanceData | None:
    row = db.fetchone(
        """
        SELECT ci.*, c.name AS comp_name, c.component_type, c.sub_type,
               c.attributes_json AS comp_attrs
        FROM component_instances ci
        JOIN components c ON c.id = ci.component_id
        WHERE ci.id = ?
        """,
        (instance_id,),
    )
    return _row_to_instance(row) if row else None


def get_all_instances() -> list[InstanceData]:
    rows = db.fetchall(
        """
        SELECT ci.*, c.name AS comp_name, c.component_type, c.sub_type,
               c.attributes_json AS comp_attrs
        FROM component_instances ci
        JOIN components c ON c.id = ci.component_id
        ORDER BY ci.designation
        """
    )
    return [_row_to_instance(r) for r in rows]


def get_instances_for_section(section_id: int) -> list[InstanceData]:
    rows = db.fetchall(
        """
        SELECT ci.*, c.name AS comp_name, c.component_type, c.sub_type,
               c.attributes_json AS comp_attrs
        FROM component_instances ci
        JOIN components c ON c.id = ci.component_id
        WHERE ci.section_id = ?
        ORDER BY ci.designation
        """,
        (section_id,),
    )
    return [_row_to_instance(r) for r in rows]


def get_instances_for_harness(harness_id: int) -> list[InstanceData]:
    rows = db.fetchall(
        """
        SELECT ci.*, c.name AS comp_name, c.component_type, c.sub_type,
               c.attributes_json AS comp_attrs
        FROM component_instances ci
        JOIN components c ON c.id = ci.component_id
        WHERE ci.harness_id = ?
        ORDER BY ci.designation
        """,
        (harness_id,),
    )
    return [_row_to_instance(r) for r in rows]


def get_instances_unassigned() -> list[InstanceData]:
    """Instances with no section and no harness."""
    rows = db.fetchall(
        """
        SELECT ci.*, c.name AS comp_name, c.component_type, c.sub_type,
               c.attributes_json AS comp_attrs
        FROM component_instances ci
        JOIN components c ON c.id = ci.component_id
        WHERE ci.section_id IS NULL AND ci.harness_id IS NULL
        ORDER BY ci.designation
        """
    )
    return [_row_to_instance(r) for r in rows]


def _row_to_instance(row) -> InstanceData:
    comp_attrs: dict = {}
    try:
        comp_attrs = json.loads(row["comp_attrs"] or "{}")
    except Exception:
        pass
    return InstanceData(
        id=row["id"],
        component_id=row["component_id"],
        component_name=row["comp_name"] or "",
        component_type=row["component_type"] or "",
        sub_type=row["sub_type"],
        designation=row["designation"] or "",
        vehicle_section_id=row["section_id"],
        harness_id=row["harness_id"],
        location_description=row["location"] or "",
        state=row["instance_state"] or STATE_UNPLACED,
        attributes=comp_attrs,
        parent_instance_id=row["parent_instance_id"],
        part_slot=row["part_slot"] or "",
        part_role=row["part_role"] or "",
        assembly_component_id=row["assembly_component_id"],
        value=_value_of(row, comp_attrs),
    )


def _value_of(row, comp_attrs: dict) -> str:
    """A device item's value (its own, else its part's) from a row of ci.* (§175)."""
    keys = row.keys()
    if "value" not in keys:
        return ""
    values = item_values.resolve(row["component_type"], comp_attrs, row["value"],
                                 row["rating"] if "rating" in keys else None, 1)
    return values.value if values is not None else ""


# ── Designation helpers ────────────────────────────────────────────────────────

def all_used_designations() -> set[str]:
    rows = db.fetchall(
        "SELECT designation FROM component_instances WHERE designation != '' AND designation IS NOT NULL"
    )
    return {r["designation"] for r in rows}


def auto_designate(component_id: int) -> str:
    row = db.fetchone(
        "SELECT component_type, attributes_json FROM components WHERE id=?",
        (component_id,),
    )
    if not row:
        return "?"
    attrs: dict = {}
    try:
        attrs = json.loads(row["attributes_json"] or "{}")
    except Exception:
        pass
    prefix = default_prefix(row["component_type"], attrs)
    return next_designation(prefix, all_used_designations())


# ═══════════════════════════════════════════════════════════════════
# PLACEMENTS  (graphical layer)
# ═══════════════════════════════════════════════════════════════════

def create_placement(pl: PlacementData) -> int:
    pid = db.lastrowid(
        """
        INSERT INTO placements
            (instance_id, sheet_id, symbol_slot, x_mm, y_mm, rotation_deg,
             mirror_x, mirror_y, is_main)
        VALUES (?,?,?,?,?,?,?,?,?)
        """,
        (
            pl.instance_id, pl.sheet_id, pl.slot_index,
            pl.x_mm, pl.y_mm, pl.rotation,
            1 if pl.mirror_x else 0, 1 if pl.mirror_y else 0,
            1 if pl.is_main else 0,
        ),
    )
    pl.id = pid
    # Promote instance state from unplaced/orphaned → normal
    db.execute(
        "UPDATE component_instances SET instance_state=? WHERE id=? AND instance_state IN (?,?)",
        (STATE_NORMAL, pl.instance_id, STATE_UNPLACED, STATE_ORPHANED),
    )
    db.commit()
    return pid


def update_placement_position(placement_id: int, x: float, y: float) -> None:
    """Persist a drag-move. Deliberately does not touch rotation/mirror —
    those are independent, set only via update_placement_transform()."""
    db.execute(
        "UPDATE placements SET x_mm=?, y_mm=? WHERE id=?",
        (x, y, placement_id),
    )
    db.commit()


def update_placement_size(placement_id: int, width_mm: float, height_mm: float) -> None:
    """Persist a per-instance resize (overrides the symbol's default size)."""
    db.execute(
        "UPDATE placements SET width_override_mm=?, height_override_mm=? WHERE id=?",
        (width_mm, height_mm, placement_id),
    )
    db.commit()


def update_placement_transform(
    placement_id: int, rotation: float, mirror_x: bool, mirror_y: bool
) -> None:
    """Persist rotation (degrees clockwise) and mirror state (Y/X/R shortcuts)."""
    db.execute(
        "UPDATE placements SET rotation_deg=?, mirror_x=?, mirror_y=? WHERE id=?",
        (rotation % 360.0, 1 if mirror_x else 0, 1 if mirror_y else 0, placement_id),
    )
    db.commit()


def delete_placement(placement_id: int) -> int | None:
    """Delete one placement; the master instance survives. If that was the
    instance's last placement it becomes orphaned. Returns the instance id
    (None if the placement didn't exist)."""
    row = db.fetchone("SELECT instance_id FROM placements WHERE id=?", (placement_id,))
    if not row:
        return None
    instance_id = row["instance_id"]
    db.execute("DELETE FROM placements WHERE id=?", (placement_id,))
    db.commit()
    orphan_unplaced_instances()
    return instance_id


def orphan_unplaced_instances() -> None:
    """Mark every previously placed instance that no longer has any placement
    as orphaned — covers placements removed one at a time as well as those
    removed by a sheet delete's cascade."""
    db.execute(
        """
        UPDATE component_instances SET instance_state=?
        WHERE instance_state=?
          AND NOT EXISTS (SELECT 1 FROM placements p WHERE p.instance_id = component_instances.id)
          AND NOT EXISTS (SELECT 1 FROM placements p JOIN component_instances k ON k.id = p.instance_id
                          WHERE k.parent_instance_id = component_instances.id)
        """,
        (STATE_ORPHANED, STATE_NORMAL),
    )
    db.commit()


def get_placements_for_sheet(sheet_id: int) -> list[PlacementData]:
    rows = db.fetchall(
        """
        SELECT
            p.id, p.instance_id, p.sheet_id, p.symbol_slot,
            p.x_mm, p.y_mm, p.rotation_deg, p.mirror_x, p.mirror_y, p.is_main,
            p.width_override_mm, p.height_override_mm,
            ci.designation, ci.part_role, ci.parent_instance_id, ci.part_slot,
            ci.value AS own_value, ci.rating AS own_rating, ci.show_value,
            ci.pin_terminal_id, ci.show_pin,
            p.pin_layout_json, c.attributes_json AS comp_attrs_json,
            c.id            AS component_id,
            c.name          AS comp_name,
            c.component_type,
            c.sub_type,
            COALESCE(s.width_mm,  10.0)  AS sym_w,
            COALESCE(s.height_mm, 10.0)  AS sym_h,
            COALESCE(s.dxf_data,  '')    AS dxf_data,
            COALESCE(s.pin_coverage, '[]') AS pin_coverage
        FROM placements p
        JOIN component_instances ci ON ci.id = p.instance_id
        JOIN components c           ON c.id  = ci.component_id
        LEFT JOIN symbols s
               ON s.component_id = c.id AND s.slot_index = p.symbol_slot
        WHERE p.sheet_id = ?
        ORDER BY p.id
        """,
        (sheet_id,),
    )
    result = []
    for r in rows:
        coverage: list[int] = []
        try:
            coverage = json.loads(r["pin_coverage"])
        except Exception:
            pass
        result.append(PlacementData(
            id=r["id"],
            instance_id=r["instance_id"],
            sheet_id=r["sheet_id"],
            slot_index=r["symbol_slot"],
            x_mm=r["x_mm"],
            y_mm=r["y_mm"],
            rotation=r["rotation_deg"],
            mirror_x=bool(r["mirror_x"]),
            mirror_y=bool(r["mirror_y"]),
            is_main=bool(r["is_main"]),
            component_id=r["component_id"],
            component_name=r["comp_name"] or "",
            component_type=r["component_type"] or "",
            sub_type=r["sub_type"],
            designation=r["designation"] or "",
            symbol_width_mm=r["sym_w"],
            symbol_height_mm=r["sym_h"],
            width_override_mm=r["width_override_mm"],
            height_override_mm=r["height_override_mm"],
            dxf_data=r["dxf_data"],
            pin_coverage=coverage,
            part_role=r["part_role"] or "",
            parent_instance_id=r["parent_instance_id"],
            part_slot=r["part_slot"] or "",
            pin_layout=_json_dict(r["pin_layout_json"]),
            pin_sides=_json_dict(r["comp_attrs_json"]).get("pin_sides") or {},
        ))
        values = item_values.resolve(r["component_type"], r["comp_attrs_json"], r["own_value"],
                                     r["own_rating"], r["show_value"])
        if values is not None:
            result[-1].value, result[-1].rating = values.shown, values.rating
        if r["component_type"] == "test_contact" and r["show_pin"] and r["pin_terminal_id"]:
            from app.database.contacts import pin_words
            result[-1].pin_text = pin_words(r["pin_terminal_id"])      # §176
    return result


def _json_dict(text) -> dict:
    try:
        value = json.loads(text or "{}")
    except (TypeError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


def update_placement_pin_layout(placement_id: int, layout: dict | None) -> None:
    """A device's pin layout in this drawing (§142); None / {} = the library's again."""
    db.execute("UPDATE placements SET pin_layout_json = ? WHERE id = ?",
               (json.dumps(layout) if layout else None, placement_id))
    db.commit()


def get_placements_for_instance(instance_id: int) -> list[PlacementData]:
    rows = db.fetchall(
        "SELECT * FROM placements WHERE instance_id=? ORDER BY is_main DESC, id",
        (instance_id,),
    )
    return [
        PlacementData(
            id=r["id"], instance_id=r["instance_id"],
            sheet_id=r["sheet_id"], slot_index=r["symbol_slot"],
            x_mm=r["x_mm"], y_mm=r["y_mm"], rotation=r["rotation_deg"],
            is_main=bool(r["is_main"]),
        )
        for r in rows
    ]


def placement_sheet_ids(instance_id: int) -> list[int]:
    rows = db.fetchall(
        "SELECT DISTINCT sheet_id FROM placements WHERE instance_id=?",
        (instance_id,),
    )
    return [r["sheet_id"] for r in rows]


def get_child_placements() -> dict[int, list[dict]]:
    """
    instance id → its placements other than the main one, for the Device
    Tree (spec §7.3: later placements are children of the main instance):
    further logical placements, and its nodes on harness sheets.
    [{kind: 'placement'|'node', id, sheet_id, sheet_name, sheet_type}]
    """
    out: dict[int, list[dict]] = {}
    rows = db.fetchall(
        """
        SELECT p.id, p.instance_id, p.sheet_id, p.is_main, s.name AS sheet_name
        FROM placements p JOIN sheets s ON s.id = p.sheet_id
        ORDER BY p.instance_id, p.is_main DESC, p.id   -- as get_placements_for_instance
        """
    )
    first: set[int] = set()
    for r in rows:
        # The main placement (or, if none is marked main, the first one) is
        # the instance row itself.
        if r["instance_id"] not in first:
            first.add(r["instance_id"])
            continue
        out.setdefault(r["instance_id"], []).append(
            {"kind": "placement", "id": r["id"], "sheet_id": r["sheet_id"],
             "sheet_name": r["sheet_name"], "sheet_type": "logical"})
    for r in db.fetchall(
        """
        SELECT hn.id, hn.instance_id, hn.sheet_id, s.name AS sheet_name
        FROM harness_nodes hn JOIN sheets s ON s.id = hn.sheet_id
        WHERE hn.instance_id IS NOT NULL
        ORDER BY s.order_index, hn.id
        """
    ):
        out.setdefault(r["instance_id"], []).append(
            {"kind": "node", "id": r["id"], "sheet_id": r["sheet_id"],
             "sheet_name": r["sheet_name"], "sheet_type": "harness"})
    return out
