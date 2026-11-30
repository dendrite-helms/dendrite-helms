# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — moving items to another harness; renaming and deleting a
harness (design log §134).

Strict, by the user's rules:

1. A connector or splice moves to another harness only if every wire it has
   ends loose, on an item moving with it, on an item already in the target
   harness, or on a device (devices are in no harness). Any other wire
   refuses the move: cut it first (Split Wire Here / Split Wires Along a
   Line) or move the other item too. A wire joined through sheet ports is
   one physical wire: its ends on every sheet count.
2. An item still drawn on its old harness's harness sheet refuses the move:
   it has to be placed on the new harness's sheet anyway. Instances on
   logical sheets do not.

A move takes the wires along (they follow their connectors). Moved wires
leave their loom (looms belong to one harness) and follow their connectors
again if they had been put in a harness by hand. An ID given by hand that
another wire of the target harness has falls back to the wire's automatic
ID (W012), which is unique.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from app.database.connection import db

_MOVING_TYPES = ("connector", "splice", "test_contact")   # a test contact counts as a connector here (§176)


@dataclass
class MovePlan:
    """What moving some items to an assignment (section or harness) would do."""
    instance_ids: list[int]
    section_id: int | None
    harness_id: int | None
    target_name: str = ""
    blocked: list[str] = field(default_factory=list)       # items that cannot go at all (a part, a busbar)
    refusals: list[str] = field(default_factory=list)      # wires running to items that stay
    on_sheet: list[str] = field(default_factory=list)      # items still on their old harness sheet
    wires: list[str] = field(default_factory=list)         # wires going along
    renamed: list[tuple[str, str]] = field(default_factory=list)   # (ID, the automatic one it falls back to)
    leaving_looms: int = 0
    _groups: list = field(default_factory=list, repr=False)          # the physical wires going along
    _fall_back: list[int] = field(default_factory=list, repr=False)  # their wire numbers losing a given ID

    @property
    def ok(self) -> bool:
        return not self.blocked and not self.refusals and not self.on_sheet

    def refusal_text(self) -> str:
        lines = list(self.blocked)                 # said alone: nothing else matters for them (§144)
        if self.on_sheet:
            if lines:
                lines.append("")
            lines.append("Still on their old harness sheet — delete them there first (they are placed "
                         "on the new harness's sheet afterwards):")
            lines += [f"  • {t}" for t in self.on_sheet]
        if self.refusals:
            if lines:
                lines.append("")
            lines.append("Wires running to items that stay — cut them first (right-click a wire → "
                         "Split Wire Here, or Draw → Split Wires Along a Line), or move those items too:")
            lines += [f"  • {t}" for t in self.refusals[:25]]
            if len(self.refusals) > 25:
                lines.append(f"  • … and {len(self.refusals) - 25} more")
        return "\n".join(lines)

    def summary_text(self) -> str:
        n = len(self.wires)
        lines = [f"{n} wire{'s go' if n != 1 else ' goes'} along" + (f": {', '.join(self.wires[:20])}"
                                                                     + (" …" if n > 20 else "") if n else ".")]
        if self.renamed:
            lines.append("IDs another wire of " + self.target_name + " already has fall back to the "
                         "automatic ID: " + ", ".join(f"{a} → {b}" for a, b in self.renamed))
        if self.leaving_looms:
            lines.append(f"{self.leaving_looms} wire{'s leave their loom' if self.leaving_looms != 1 else ' leaves its loom'}"
                         " (looms belong to one harness).")
        return "\n".join(lines)


def _names() -> dict[int, str]:
    return {r["id"]: r["name"] for r in db.fetchall("SELECT id, name FROM harnesses")}


def check_move(instance_ids: list[int], section_id: int | None, harness_id: int | None) -> MovePlan:
    """The plan for assigning these items to a section or harness (at most one is set)."""
    from app.database.wires import (
        automatic_label, custom_wire_names, ensure_wire_numbers, group_harness, loom_memberships,
        physical_wire_groups, pin_ends, wire_label,
    )
    harnesses = _names()
    sections = {r["id"]: r["name"] for r in db.fetchall("SELECT id, name FROM vehicle_sections")}
    plan = MovePlan(list(instance_ids), section_id, harness_id,
                    target_name=harnesses.get(harness_id, "") if harness_id else
                    sections.get(section_id, "") if section_id else "no harness")
    rows = {r["id"]: r for r in db.fetchall(
        "SELECT ci.id, ci.designation, ci.harness_id, ci.parent_instance_id, c.component_type "
        "FROM component_instances ci JOIN components c ON c.id = ci.component_id")}
    # A part (§141) goes only with its item; an item takes its parts along.
    plan.blocked += [f"{rows[i]['designation'] or '?'} is part of "
                      f"{rows[rows[i]['parent_instance_id']]['designation'] or '?'}: move that instead"
                      for i in instance_ids if i in rows and rows[i]["parent_instance_id"] is not None
                      and rows[i]["parent_instance_id"] not in instance_ids
                      and rows[i]["parent_instance_id"] in rows]
    parts = [r["id"] for r in rows.values() if r["parent_instance_id"] in set(instance_ids)]
    checked = list(dict.fromkeys(list(instance_ids) + parts))
    pins = {r["id"]: r["pin_number"] for r in db.fetchall("SELECT id, pin_number FROM pins")}
    if harness_id is not None:          # a busbar belongs to a vehicle section, never a harness (§136)
        plan.blocked += [f"{rows[i]['designation'] or '?'} is a busbar: it belongs to a vehicle section, "
                          "not a harness (to list it in a harness's BOM, use Also in harness BOM)"
                          for i in instance_ids if i in rows and rows[i]["component_type"] == "busbar"]
    if plan.blocked:
        return plan                                # its other checks would only confuse (its own conductors…)
    moving = {i for i in checked if i in rows and rows[i]["component_type"] in _MOVING_TYPES
              and rows[i]["harness_id"] != harness_id}
    if not moving:
        return plan

    # Rule 2: not while still on the old harness's sheet.
    marks = ",".join("?" * len(moving))
    for r in db.fetchall(
            f"SELECT hn.instance_id, s.name FROM harness_nodes hn JOIN sheets s ON s.id = hn.sheet_id "
            f"WHERE hn.instance_id IN ({marks}) AND hn.harness_id IS NOT ?", (*sorted(moving), harness_id)):
        plan.on_sheet.append(f"{rows[r['instance_id']]['designation'] or '?'} on '{r['name']}'")

    # Rule 1: every wire of a moving item ends loose, on a device, on an item moving
    # along, or on one already in the target harness.
    groups = physical_wire_groups()
    numbers = ensure_wire_numbers(groups)
    loomed = loom_memberships()

    def end_text(inst: int, pin: int) -> str:
        return f"{rows[inst]['designation'] or '?'}:{pins.get(pin, '?')}" if inst in rows else "?"

    for group in groups:
        ends = pin_ends(group)
        if not any(inst in moving for inst, _pin in ends):
            continue
        label = wire_label(numbers.get(group[0].id)) or "a wire"
        route = " → ".join(end_text(i, p) for i, p in ends) or "open ends"
        blocking = []
        for inst, _pin in ends:
            row = rows.get(inst)
            if inst in moving or row is None or row["component_type"] not in _MOVING_TYPES:
                continue                                     # moving along, or a device
            if harness_id is not None and row["harness_id"] == harness_id:
                continue                                     # already in the target harness
            where = harnesses.get(row["harness_id"], "no harness") if row["harness_id"] else "no harness"
            blocking.append(f"{row['designation'] or '?'} in {where}")
        if blocking:
            plan.refusals.append(f"{label} ({route}) runs to {', '.join(dict.fromkeys(blocking))}")
            continue
        plan._groups.append(group)
        plan.wires.append(label)
        if any(c.id in loomed for c in group):
            plan.leaving_looms += 1

    # Hand-given IDs another wire of the target harness already has.
    if harness_id is not None and plan._groups:
        names = custom_wire_names()
        going = {numbers.get(g[0].id) for g in plan._groups}
        taken = {wire_label(numbers.get(g[0].id)) for g in groups
                 if numbers.get(g[0].id) not in going and group_harness(g) == harness_id}
        for g in plan._groups:
            number = numbers.get(g[0].id)
            if number in names and names[number] in taken:
                plan.renamed.append((names[number], automatic_label(number)))
                plan._fall_back.append(number)
    return plan


def apply_move(plan: MovePlan) -> None:
    """Carry out a plan that is ok: the items' assignment, their wires' looms, IDs and harness choice."""
    if not plan.ok:
        raise ValueError(plan.refusal_text())
    from app.database import instance_queries as iq
    for iid in plan.instance_ids:
        inst = iq.get_instance(iid)
        if inst is None:
            continue
        inst.vehicle_section_id, inst.harness_id = plan.section_id, plan.harness_id
        iq.update_instance(inst)
    ids = [c.id for g in plan._groups for c in g]
    if ids:
        marks = ",".join("?" * len(ids))
        db.execute(f"DELETE FROM loom_members WHERE connection_id IN ({marks})", tuple(ids))
        db.execute(f"UPDATE wire_connections SET harness_source = 'auto', harness_id = NULL WHERE id IN ({marks})",
                   tuple(ids))
    for number in plan._fall_back:
        db.execute("DELETE FROM wire_names WHERE wire_number = ?", (number,))
    db.commit()


def harness_items(harness_id: int) -> list[int]:
    """Everything in a harness (Move Everything to Harness…)."""
    return [r["id"] for r in db.fetchall("SELECT id FROM component_instances WHERE harness_id = ? ORDER BY id",
                                         (harness_id,))]


# ── Rename / delete a harness ────────────────────────────────────────────────

def rename_harness(harness_id: int, name: str, rename_sheet: bool = False) -> None:
    """Only the name changes; with rename_sheet, its harness sheet takes the name too (§133)."""
    from app.database import instance_queries as iq
    name = name.strip()
    if not name:
        raise ValueError("A harness needs a name.")
    if db.fetchone("SELECT 1 FROM harnesses WHERE lower(name) = lower(?) AND id <> ?", (name, harness_id)):
        raise ValueError(f"A harness named '{name}' already exists.")
    har = next((h for h in iq.get_all_harnesses() if h.id == harness_id), None)
    if har is None:
        raise ValueError("That harness no longer exists.")
    har.name = name
    iq.update_harness(har)
    if rename_sheet:
        db.execute("UPDATE sheets SET name = ? WHERE harness_id = ? AND sheet_type = 'harness'", (name, harness_id))
        db.commit()


def delete_harness(harness_id: int) -> None:
    """
    Only an empty harness: no items, no wire put in it by hand, and its harness
    sheet (if any) with nothing drawn on it; that sheet then shows no harness.
    """
    from app.database import harness_queries as hq
    from app.database import instance_queries as iq
    name = _names().get(harness_id, "?")
    n = len(harness_items(harness_id))
    if n:
        raise ValueError(f"{name} still has {n} item{'s' if n != 1 else ''}: move them to another "
                         "harness first (right-click the harness → Move Everything to Harness…).")
    if db.fetchone("SELECT 1 FROM wire_connections WHERE harness_source = 'manual' AND harness_id = ?",
                   (harness_id,)):
        raise ValueError(f"Wires were put in {name} by hand: give them another harness first (Wire Properties).")
    sheet = hq.harness_sheet_id(harness_id)
    if sheet is not None and not hq.sheet_is_empty(sheet):
        raise ValueError(f"The harness sheet of {name} still has something drawn on it: clear it first.")
    iq.delete_harness(harness_id)
