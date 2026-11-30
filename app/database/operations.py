# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — edits as operations (Phase 9a / 10b, design log §152).

Each operation checks its inputs, makes the change with the same functions
the window uses, and returns what it changed in words (the Claude Code
Changes panel, the AI's answer). A change it cannot make raises
OperationRefused with the reason — where the window would ask ("connect?",
"move the wires along?"), the reason says which parameter answers it
(join: true, confirm: true). No Qt, no dialogs.

    apply(change)        one change: {"op": "rename_item", "item": "X16", "new_designation": "X26"}
    OPERATIONS           name → (function, one-line description for the AI)

The window calls the checks too (check_designation in the Properties panel,
separate_from_net for Separate from Net), so both follow one rule.
Not offered on purpose: saving, opening or closing projects, deleting sheets
with anything on them (an empty one: ai_layout.delete_sheet, §169),
library changes (§152), placing and drawing (Phase 10c).
"""

from __future__ import annotations

import inspect
from collections.abc import Callable
from typing import Any

from app.database.connection import db


from app.database.op_base import LIBRARY, Change, LibraryPolicy, OperationRefused  # noqa: E402, F401


# ── Finding things by the names the user sees ───────────────────────────────

def _item(designation: str) -> dict:
    want = (designation or "").strip()
    row = db.fetchone("SELECT id, designation, parent_instance_id, part_slot FROM component_instances "
                      "WHERE designation = ?", (want,)) or \
        db.fetchone("SELECT id, designation, parent_instance_id, part_slot FROM component_instances "
                    "WHERE lower(designation) = lower(?)", (want,))
    if row is None:
        raise OperationRefused(f'No item "{designation}".')
    return dict(row)


def _not_a_part(item: dict, what: str) -> None:
    if item["parent_instance_id"]:
        parent = db.fetchone("SELECT designation FROM component_instances WHERE id = ?",
                             (item["parent_instance_id"],))
        owner = parent["designation"] if parent else "?"
        raise OperationRefused(f"{item['designation']} is part of {owner}: {what} {owner} instead.")


def _harness(name: str) -> tuple[int, str]:
    row = db.fetchone("SELECT id, name FROM harnesses WHERE lower(name) = lower(?)", ((name or "").strip(),))
    if row is None:
        names = ", ".join(f'"{r["name"]}"' for r in db.fetchall("SELECT name FROM harnesses ORDER BY name"))
        raise OperationRefused(f'No harness "{name}". Harnesses: {names or "none"}.')
    return row["id"], row["name"]


def _section(name: str) -> tuple[int, str]:
    row = db.fetchone("SELECT id, name FROM vehicle_sections WHERE lower(name) = lower(?)", ((name or "").strip(),))
    if row is None:
        names = ", ".join(f'"{r["name"]}"' for r in db.fetchall("SELECT name FROM vehicle_sections ORDER BY name"))
        raise OperationRefused(f'No vehicle section "{name}". Sections: {names or "none"}.')
    return row["id"], row["name"]


def _wire(ref: str) -> tuple[str, list[int]]:
    """A wire by its ID ("W012", or "Body/W012" where two harnesses use it): (its ID, its parts' ids)."""
    from app.database.undo import undo
    from app.database.wires import ensure_wire_numbers, group_harness, physical_wire_of, wire_label
    text = (ref or "").strip()
    harness = None
    if "/" in text:
        hname, text = (t.strip() for t in text.rsplit("/", 1))
        harness = _harness(hname)[0]
    with undo.background():
        numbers = ensure_wire_numbers()
    by_number: dict[int, list[int]] = {}
    for cid, n in numbers.items():
        if wire_label(n).lower() == text.lower():
            by_number.setdefault(n, []).append(cid)
    groups = []
    for cids in by_number.values():
        parts = [c.id for c in physical_wire_of(cids[0])] or cids
        hid = group_harness(physical_wire_of(cids[0]))
        if harness is None or hid == harness:
            groups.append((hid, parts))
    if not groups:
        raise OperationRefused(f'No wire "{ref}" (wire_list finds them).')
    if len(groups) > 1:
        names = {r["id"]: r["name"] for r in db.fetchall("SELECT id, name FROM harnesses")}
        options = ", ".join(f"{names.get(h, 'no harness')}/{text}" for h, _ in groups)
        raise OperationRefused(f'"{ref}" is the ID of {len(groups)} wires — say which: {options}.')
    return wire_label(numbers[groups[0][1][0]]), groups[0][1]


def _net_id(name: str) -> tuple[int, str]:
    want = (name or "").strip()
    want = want[4:].strip() if want.lower().startswith("net ") else want
    row = db.fetchone("SELECT id, name FROM nets WHERE name = ? AND EXISTS (SELECT 1 FROM wire_connections wc "
                      "WHERE wc.net_id = nets.id) ORDER BY id", (want,)) or \
        db.fetchone("SELECT id, name FROM nets WHERE lower(name) = lower(?) AND EXISTS (SELECT 1 FROM "
                    "wire_connections wc WHERE wc.net_id = nets.id) ORDER BY id", (want,))
    if row is None:
        raise OperationRefused(f'No net "{name}" with wires (list_nets finds them).')
    return row["id"], row["name"]


def _component(name: str, ctype: str) -> tuple[int, str]:
    row = db.fetchone("SELECT id, name FROM components WHERE component_type = ? AND "
                      "(lower(name) = lower(?) OR lower(part_number) = lower(?))", (ctype, name.strip(), name.strip()))
    if row is None:
        raise OperationRefused(f'No {ctype.replace("_", " ")} "{name}" in the library (search_library finds them).')
    return row["id"], row["name"]


def _mm(value, what: str) -> float | None:
    if value in (None, "", "default", "none"):
        return None
    try:
        v = float(value)
    except (TypeError, ValueError):
        raise OperationRefused(f"{what} is a number of mm, not {value!r}.") from None
    if v <= 0:
        raise OperationRefused(f"{what} must be greater than 0 mm.")
    return v


# ── Items ───────────────────────────────────────────────────────────────────

def check_designation(instance_id: int, designation: str) -> str:
    """The new designation, stripped — or OperationRefused (empty, another item's, a part's)."""
    new = (designation or "").strip()
    if not new:
        raise OperationRefused("A designation cannot be empty.")
    if any(ch.isspace() for ch in new):
        raise OperationRefused(f'"{new}": a designation has no spaces.')
    clash = db.fetchone("SELECT designation FROM component_instances WHERE lower(designation) = lower(?) "
                        "AND id <> ?", (new, instance_id))
    if clash is not None:
        raise OperationRefused(f"{clash['designation']} is the designation of another item.")
    row = db.fetchone("SELECT parent_instance_id FROM component_instances WHERE id = ?", (instance_id,))
    if row is not None and row["parent_instance_id"]:
        _not_a_part(_item(_designation(instance_id)), "rename")
    return new


def _designation(instance_id: int) -> str:
    r = db.fetchone("SELECT designation FROM component_instances WHERE id = ?", (instance_id,))
    return (r["designation"] or "") if r else ""


def rename_item(item: str, new_designation: str) -> list[Change]:
    """Give an item another designation (its parts follow: A1-X1 → A7-X1)."""
    from app.database import instance_queries as iq
    it = _item(item)
    new = check_designation(it["id"], new_designation)
    if new == it["designation"]:
        return []
    inst = iq.get_instance(it["id"])
    assert inst is not None
    inst.designation = new
    iq.update_instance(inst)
    return [Change("change", f"Renamed {it['designation']} → {new}", [new])]


def set_item(item: str, location_note: str | None = None, value: str | None = None,
             rating: str | None = None, show_value: bool | None = None, pin: str | None = None,
             show_pin: bool | None = None) -> list[Change]:
    """An item's location note; a device's own value / rating ("" = the component's again) and show_value; a test contact's pin (a terminal from the library by name or part number, "" = none) and show_pin."""
    from app.database import instance_queries as iq
    from app.database import item_values
    it = _item(item)
    inst = iq.get_instance(it["id"])
    assert inst is not None
    out = []
    if location_note is not None and location_note.strip() != (inst.location_description or ""):
        inst.location_description = location_note.strip()
        iq.update_instance(inst)
        out.append(Change("change", f"{inst.designation}: location note “{inst.location_description}”"))
    if pin is not None or show_pin is not None:
        out += _set_contact_pin(inst.id, inst.designation, pin, show_pin)
    if value is None and rating is None and show_value is None:
        return out
    before = item_values.of_item(inst.id)
    if before is None:
        raise OperationRefused(f"{inst.designation} is a {inst.component_type.replace('_', ' ')}: "
                               "only devices have a value.")
    after = item_values.set_item(inst.id, value=item_values.KEEP if value is None else value,
                                 rating=item_values.KEEP if rating is None else rating,
                                 show=item_values.KEEP if show_value is None else bool(show_value))
    for word, old, new, own in (("value", before.value, after.value, after.own_value),
                                ("rating", before.rating, after.rating, after.own_rating)):
        if (old, own) != (new, getattr(before, f"own_{word}")):
            whose = "its own" if own is not None else "the component's"
            out.append(Change("change", f"{inst.designation}: {word} “{new or 'none'}” ({whose})",
                              [inst.designation]))
    if before.show != after.show:
        out.append(Change("change", f"{inst.designation}: value {'shown' if after.show else 'hidden'} on the sheet",
                          [inst.designation]))
    return out


_NO_HARNESS = ("none", "no harness", "(no harness)")


def _set_contact_pin(iid: int, desig: str, pin: str | None, show_pin: bool | None) -> list[Change]:
    """A test contact's pin and Show pin tick (§176)."""
    from app.database import contacts as tc
    terminal = tc.KEEP
    if pin is not None:
        want = pin.strip()
        if not want:
            terminal = None
        else:
            r = db.fetchone("SELECT id FROM components WHERE component_type = 'terminal' AND "
                            "(lower(name) = lower(?) OR lower(part_number) = lower(?))", (want, want))
            if r is None:
                raise OperationRefused(f'No terminal "{pin}" in the library (search_library type "terminal").')
            terminal = r["id"]
    before = tc.pin_of(iid)
    try:
        tc.set_pin([iid], pin=terminal, show=tc.KEEP if show_pin is None else bool(show_pin))
    except ValueError as exc:
        raise OperationRefused(str(exc)) from None
    after = tc.pin_of(iid)
    out = []
    if after[0] != before[0]:
        out.append(Change("change", f"{desig}: pin “{tc.pin_words(after[0]) or 'none'}”", [desig]))
    if after[1] != before[1]:
        out.append(Change("change", f"{desig}: pin {'shown' if after[1] else 'hidden'} on the sheet", [desig]))
    return out


def assign_items(items: list[str], harness: str | None = None, vehicle_section: str | None = None,
                 confirm: bool = False) -> list[Change]:
    """Move items to a harness or a vehicle section, under the Move to Harness rules (§134); harness "none" takes them out of their harness (Unassigned)."""
    from app.database import harness_moves as hm
    if (harness is None) == (vehicle_section is None):
        raise OperationRefused("Give either harness or vehicle_section (one of them).")
    found = [_item(d) for d in items]
    for it in found:
        _not_a_part(it, "move")
    if harness is not None and harness.strip().lower() in _NO_HARNESS:    # §176, MCP 12a
        found = [it for it in found if db.fetchone(
            "SELECT 1 FROM component_instances WHERE id = ? AND harness_id IS NOT NULL", (it["id"],))]
        if not found:
            return []                                # none of them is in a harness
        harness = ""
    hid = _harness(harness)[0] if harness else None
    sid = _section(vehicle_section)[0] if vehicle_section else None
    plan = hm.check_move([it["id"] for it in found], sid, hid)
    if not plan.ok:
        raise OperationRefused(f"Not moved to {plan.target_name}: {plan.refusal_text()}")
    if plan.wires and not confirm:
        summary = plan.summary_text().strip()
        summary += "" if summary.endswith((".", "!", "?")) else "."
        raise OperationRefused(f"Moving to {plan.target_name} takes wires along — {summary} "
                               "Ask the user; send confirm: true to move them.")
    hm.apply_move(plan)
    names = ", ".join(it["designation"] for it in found)
    extra = f", with {len(plan.wires)} wire{'s' if len(plan.wires) != 1 else ''}" if plan.wires else ""
    return [Change("change", f"{names} → {plan.target_name}{extra}", [it["designation"] for it in found])]


def delete_item(item: str) -> list[Change]:
    """Delete an item with all its instances (and the parts and cables it owns)."""
    from app.database import instance_queries as iq
    it = _item(item)
    _not_a_part(it, "delete")
    inst = iq.get_instance(it["id"])
    comp = inst.component_name if inst else ""
    from app.database import net_queries as nq
    owned = [r["id"] for r in db.fetchall(
        "SELECT ws.id FROM wire_segments ws JOIN wire_connections wc ON wc.id = ws.connection_id "
        "JOIN component_instances ci ON ci.id = wc.owner_instance_id WHERE ci.id = ? OR ci.parent_instance_id = ?",
        (it["id"], it["id"]))]
    labels = nq.labels_only_on(owned)               # its cable conductors' labels go with them (§173)
    iq.delete_instance(it["id"])
    for lid in labels:
        nq.delete_net_label(lid)
    return [Change("remove", f"Deleted {it['designation']}" + (f" ({comp})" if comp else "") + _labels_too(labels))]


def _labels_too(labels: list[int]) -> str:
    """ " and its label" / " and its 3 labels" — deleted with their wires (§173)."""
    if not labels:
        return ""
    return " and its label" if len(labels) == 1 else f" and its {len(labels)} labels"


# ── Wires ───────────────────────────────────────────────────────────────────

def set_wire(wire: str, wire_type: str | None = None, expected_current_a: float | None = None,
             harness: str | None = None, loom: str | None = None, new_wire_id: str | None = None,
             jumper_length_mm: Any = None, terminals: dict[str, str] | None = None) -> list[Change]:
    """
    A wire's properties, as in Wire Properties: wire type (a library wire, "none"),
    expected current (A, 0 = not set), harness (a name, "automatic", "none"),
    loom (a name, "none"), wire ID ("" = automatic), a jumper's length (mm,
    "default"), terminals per end {"X1:2": "<terminal>" | "automatic"}.
    """
    from app.database import harness_queries as hq
    from app.database import wire_type_queries as wtq
    from app.database.wires import looms_for_harness, physical_wire_of, set_wire_loom, set_wire_name, group_harness
    label, parts = _wire(wire)
    conns = [c for c in (wtq.get_wire_connection(p) for p in parts) if c is not None]
    if not conns:
        raise OperationRefused(f"{label} has no connection to change.")
    said: list[str] = []
    names = {r["id"]: r["name"] for r in db.fetchall("SELECT id, name FROM components")}

    if wire_type is not None or expected_current_a is not None or terminals:
        type_id = conns[0].wire_type_id
        if wire_type is not None:
            type_id = None if wire_type.strip().lower() in ("", "none") else _component(wire_type, "wire")[0]
            said.append(f"wire type {names.get(type_id or 0, 'none')}")
        current = conns[0].expected_current_a
        if expected_current_a is not None:
            current = float(expected_current_a) or None
            said.append(f"current {current:g} A" if current else "current not set")
        choice: dict[tuple[int, str], int | None] = {}
        for c in conns:
            for end in ("from", "to"):
                manual = getattr(c, f"{end}_terminal_source") == "manual"
                choice[(c.id, end)] = getattr(c, f"{end}_terminal_id") if manual else None
        for pin_ref, term in (terminals or {}).items():
            end_key = None
            for c in conns:
                for end in ("from", "to"):
                    iid, pid = getattr(c, f"{end}_instance_id"), getattr(c, f"{end}_pin_id")
                    if iid is None or pid is None:
                        continue
                    r = db.fetchone("SELECT ci.designation, p.pin_number FROM component_instances ci, pins p "
                                    "WHERE ci.id = ? AND p.id = ?", (iid, pid))
                    if r and f"{r['designation']}:{r['pin_number']}".lower() == pin_ref.strip().lower():
                        end_key = (c.id, end)
            if end_key is None:
                raise OperationRefused(f"{label} has no end at {pin_ref}.")
            auto = term.strip().lower() in ("", "automatic", "auto")
            choice[end_key] = None if auto else _component(term, "terminal")[0]
            said.append(f"terminal at {pin_ref} {'automatic' if auto else names.get(choice[end_key] or 0, term)}")
        for c in conns:
            _preview, violations, blocked = wtq.preview_wire_properties(
                c, type_id, current, choice[(c.id, "from")], choice[(c.id, "to")])
            if blocked:
                raise OperationRefused(f"{label}: wire type enforcement is Strict and this breaks its rules — "
                                       + "; ".join(violations))
        for c in conns:
            wtq.apply_wire_properties(c.id, type_id, current, choice[(c.id, "from")], choice[(c.id, "to")],
                                      note="Claude Code")
    if harness is not None:
        h = harness.strip().lower()
        target: int | None | str = "auto" if h in ("automatic", "auto") else None if h in ("", "none") \
            else _harness(harness)[0]
        if wtq.harness_conflict_message(conns[0]) and target != "auto":
            raise OperationRefused(f"{label} {wtq.harness_conflict_message(conns[0])}: it is in no harness until "
                                   "its ends are in one.")
        for c in conns:
            wtq.set_wire_harness(c.id, target)
        said.append("harness " + ("automatic" if target == "auto" else "none" if target is None
                                  else _harness(harness)[1]))
    if loom is not None:
        group = physical_wire_of(parts[0])
        hid = group_harness(group)
        if loom.strip().lower() in ("", "none"):
            loom_id = None
        else:
            loom_id = next((lid for lid, n in looms_for_harness(hid) if n.lower() == loom.strip().lower()), None) \
                if hid else None
            if loom_id is None:
                raise OperationRefused(f'No loom "{loom}" in {label}\'s harness.')
        try:
            set_wire_loom(parts, loom_id)
        except ValueError as exc:
            raise OperationRefused(str(exc)) from None
        said.append(f"loom {loom.strip() or 'none'}")
    if jumper_length_mm is not None:
        length = _mm(jumper_length_mm, "A jumper length")
        try:
            hq.set_jumper_length(parts[0], length)
        except hq.HarnessError as exc:
            raise OperationRefused(f"{label}: {exc}") from None
        said.append(f"jumper length {length:g} mm" if length else "jumper length default")
    if new_wire_id is not None:
        try:
            shown = set_wire_name(parts[0], new_wire_id)
        except ValueError as exc:
            raise OperationRefused(f"{label}: {exc}") from None
        said.append(f"wire ID {shown}")
        label = f"{label} → {shown}"
    return [Change("change", f"{label}: " + ", ".join(said), [label.split(" → ")[-1]])] if said else []


def delete_wire(wire: str) -> list[Change]:
    """Delete a wire (all its parts on every sheet), with the labels that sat only on it. A device's pre-wired conductor is refused."""
    from app.database import net_queries as nq
    label, parts = _wire(wire)
    marks = ",".join("?" * len(parts))
    segments = [r["id"] for r in db.fetchall(f"SELECT id FROM wire_segments WHERE connection_id IN ({marks})",
                                             tuple(parts))]
    for sid in segments:
        if nq.is_locked_wire(sid):
            raise OperationRefused(f"{label} " + nq.LOCKED_WIRE_TEXT.format(owner=nq.locked_wire_owner(sid)))
    labels = nq.labels_only_on(segments)           # else left on no wire, showing "?" (§173)
    for sid in segments:
        nq.delete_wire(sid)
    for lid in labels:
        nq.delete_net_label(lid)
    return [Change("remove", f"Deleted wire {label}{_labels_too(labels)}")]


# ── Nets ────────────────────────────────────────────────────────────────────

def rename_net(net: str, new_name: str, join: bool = False) -> list[Change]:
    """Rename a net on every sheet. A name another net has joins them — only with join: true."""
    from app.database import net_queries as nq
    nid, old = _net_id(net)
    if new_name.strip() == old:
        return []
    try:
        nq.rename_net(nid, new_name, join=join)
    except nq.NetNameTaken as taken:
        raise OperationRefused(f"{taken.name} is the name of another net ({taken.where}): renaming joins "
                               f"{old} to it. Ask the user; send join: true to connect them.") from None
    except ValueError as exc:
        raise OperationRefused(str(exc)) from None
    return [Change("change", f"Net {old} → {new_name.strip()}" + (" (joined)" if join else ""))]


def join_nets(nets: list[str], name: str) -> list[Change]:
    """Same Net for All: these nets become one, called name (joining any other net that has it)."""
    from app.database import net_editing as ne
    found = [_net_id(n) for n in nets]
    if len(found) < 2 and not name.strip():
        raise OperationRefused("Give at least two nets, and the name they share.")
    try:
        ne.join_nets([nid for nid, _ in found], name)
    except ValueError as exc:
        raise OperationRefused(str(exc)) from None
    return [Change("change", f"Nets {', '.join(n for _, n in found)} joined as {name.strip()}")]


def separate_from_net(wire: str) -> list[Change]:
    """The wire's piece of a net that lies in several pieces gets a new automatic name (Separate from Net)."""
    from app.database import net_editing as ne
    label, parts = _wire(wire)
    try:
        old, new, n = ne.separate_from_net(parts[0])
    except ValueError as exc:
        raise OperationRefused(f"{label}: {exc}") from None
    return [Change("change", f"Separated {label} from {old}: {n} wire{'s' if n != 1 else ''} now {new}")]


# ── Harness sheets, harnesses, vehicle sections ─────────────────────────────

def set_segment_length(harness: str, segment: str, length_mm: Any) -> list[Change]:
    """A segment's typed length on the harness's sheet (by its label, S1 …); "none" clears it."""
    from app.database import harness_queries as hq
    hid, hname = _harness(harness)
    sheet = hq.harness_sheet_id(hid)
    if sheet is None:
        raise OperationRefused(f"{hname} has no harness sheet.")
    segs = {s.label.lower(): s for s in hq.get_segments(sheet)}
    seg = segs.get((segment or "").strip().lower())
    if seg is None:
        raise OperationRefused(f'No segment "{segment}" on {hname}\'s sheet. Segments: '
                               + ", ".join(sorted((s.label for s in segs.values()), key=str)) + ".")
    length = _mm(length_mm, "A segment length")
    try:
        hq.set_segment_length(seg.id, length)
    except hq.HarnessError as exc:
        raise OperationRefused(f"{seg.label}: {exc}") from None
    return [Change("change", f"{hname} {seg.label}: " + (f"{length:g} mm" if length else "length cleared"))]


def _table_node(item: str) -> tuple[dict, str, str]:
    """The item's node on its harness sheet, for a wiring table: (node row, designation, harness name)."""
    it = _item(item)
    node = db.fetchone(
        "SELECT hn.id, hn.node_type, hn.x_mm, hn.y_mm, h.name AS harness FROM harness_nodes hn "
        "JOIN harnesses h ON h.id = hn.harness_id WHERE hn.instance_id = ? ORDER BY hn.id LIMIT 1", (it["id"],))
    if node is None:
        raise OperationRefused(f"{it['designation']} is not on a harness sheet — place it there first.")
    if node["node_type"] not in ("connector", "splice"):
        raise OperationRefused(f"{it['designation']}: wiring tables are for connectors and splices.")
    return dict(node), it["designation"], node["harness"]


def place_wiring_table(item: str, x_mm: Any = None, y_mm: Any = None) -> list[Change]:
    """A connector's or splice's wiring table on its harness sheet (§181): its top left at x_mm, y_mm, else beside it."""
    from app.database import wiring_table_queries as wtab
    node, desig, hname = _table_node(item)
    if (x_mm is None) != (y_mm is None):
        raise OperationRefused("Give both x_mm and y_mm, or neither (the table goes beside the item).")
    if x_mm is None:
        x, y = node["x_mm"] + 12, node["y_mm"] - 40              # where the right-click menu puts it
        x, y = round(x * 2) / 2, round(y * 2) / 2
    else:
        try:
            x, y = float(x_mm), float(y_mm)
        except (TypeError, ValueError):
            raise OperationRefused("x_mm and y_mm are positions on the sheet in mm.") from None
    try:
        wtab.place_table(node["id"], x, y)
    except wtab.WiringTableError as exc:
        raise OperationRefused(f"{desig}: {exc}") from None
    return [Change("add", f"Wiring table for {desig} on {hname}'s sheet", [desig])]


def remove_wiring_table(item: str) -> list[Change]:
    """Remove a connector's or splice's wiring table from its harness sheet (the item stays)."""
    from app.database import wiring_table_queries as wtab
    node, desig, hname = _table_node(item)
    table = wtab.table_for_node(node["id"])
    if table is None:
        raise OperationRefused(f"{desig} has no wiring table.")
    wtab.delete_table(table.id)
    return [Change("remove", f"Wiring table for {desig} removed from {hname}'s sheet", [desig])]


def check_new_name(table: str, name: str, what: str, but: int = 0) -> str:
    new = (name or "").strip()
    if not new:
        raise OperationRefused(f"A {what} needs a name.")
    if db.fetchone(f"SELECT 1 FROM {table} WHERE lower(name) = lower(?) AND id <> ?", (new, but)):
        raise OperationRefused(f"A {what} named '{new}' already exists.")
    return new


def create_harness(name: str, description: str = "") -> list[Change]:
    """A new harness (no harness sheet yet)."""
    from app.database import instance_queries as iq
    from app.models.instance import HarnessData
    new = check_new_name("harnesses", name, "harness")
    iq.create_harness(HarnessData(name=new, description=description or ""))
    return [Change("add", f"New harness {new}")]


def rename_harness(harness: str, new_name: str, rename_sheet: bool = True) -> list[Change]:
    """Rename a harness — and its harness sheet, unless rename_sheet: false."""
    from app.database import harness_moves as hm
    hid, old = _harness(harness)
    new = check_new_name("harnesses", new_name, "harness", but=hid)
    hm.rename_harness(hid, new, rename_sheet=rename_sheet)
    return [Change("change", f"Harness {old} → {new}" + (" (and its sheet)" if rename_sheet else ""))]


def create_vehicle_section(name: str) -> list[Change]:
    """A new vehicle section."""
    from app.database import instance_queries as iq
    from app.models.instance import VehicleSection
    new = check_new_name("vehicle_sections", name, "vehicle section")
    iq.create_vehicle_section(VehicleSection(name=new))
    return [Change("add", f"New vehicle section {new}")]


def rename_vehicle_section(vehicle_section: str, new_name: str) -> list[Change]:
    """Rename a vehicle section."""
    from app.database import instance_queries as iq
    sid, old = _section(vehicle_section)
    new = check_new_name("vehicle_sections", new_name, "vehicle section", but=sid)
    sec = next(s for s in iq.get_all_vehicle_sections() if s.id == sid)
    sec.name = new
    iq.update_vehicle_section(sec)
    return [Change("change", f"Vehicle section {old} → {new}")]


# ── Title block (§159) ──────────────────────────────────────────────────────

def _sheet_by(ref: str) -> tuple[int, str]:
    want = (ref or "").strip().lower()
    rows = db.fetchall("SELECT id, name, number FROM sheets ORDER BY order_index, id")
    for r in rows:
        if want and want in ((r["name"] or "").lower(), str(r["number"] or "").lower()):
            return r["id"], r["name"]
    raise OperationRefused(f'No sheet "{ref}". Sheets: ' + (", ".join(f'"{r["name"]}"' for r in rows) or "none") + ".")


def set_title_block(sheet: str, title: str | None = None, drawn_by: str | None = None,
                    drawn_date: str | None = None, checked_by: str | None = None,
                    checked_date: str | None = None, approved_by: str | None = None,
                    approved_date: str | None = None) -> list[Change]:
    """Fill a sheet's title block fields: title ("" = the sheet's name), drawn / checked / approved by and their dates (free text)."""
    from app.database import title_block as tb
    sheet_id, name = _sheet_by(sheet)
    from app.database import revisions
    locked = revisions.lock_refusal(sheet_id)
    if locked:
        raise OperationRefused(locked)
    given = {k: v for k, v in (("title", title), ("drawn_by", drawn_by), ("drawn_date", drawn_date),
                               ("checked_by", checked_by), ("checked_date", checked_date),
                               ("approved_by", approved_by), ("approved_date", approved_date)) if v is not None}
    if not given:
        raise OperationRefused("Give at least one field: title, drawn_by, drawn_date, checked_by, checked_date, "
                               "approved_by, approved_date.")
    try:
        changed = tb.set_sheet_fields(sheet_id, **given)
    except ValueError as exc:
        raise OperationRefused(str(exc)) from None
    if not changed:
        return []
    now = tb.sheet_fields(sheet_id)
    said = ", ".join(f'{tb.FIELD_WORDS[f]} "{now[f]}"' if now[f] else f"{tb.FIELD_WORDS[f]} cleared" for f in changed)
    return [Change("change", f"Title block of {name}: {said}")]


def set_project_fields(company: str | None = None, project_number: str | None = None,
                       customer: str | None = None, vehicle_type: str | None = None,
                       standard: str | None = None) -> list[Change]:
    """Fill the project's title block fields, shown on every sheet: company, project number, customer, vehicle type, standard."""
    from app.database import title_block as tb
    given = {k: v for k, v in (("company", company), ("project_number", project_number), ("customer", customer),
                               ("vehicle_type", vehicle_type), ("standard", standard)) if v is not None}
    if not given:
        raise OperationRefused("Give at least one field: company, project_number, customer, vehicle_type, standard.")
    try:
        changed = tb.set_project_fields(**given)
    except ValueError as exc:
        raise OperationRefused(str(exc)) from None
    if not changed:
        return []
    now = tb.project_fields()
    said = ", ".join(f'{tb.FIELD_WORDS[f]} "{now[f]}"' if now[f] else f"{tb.FIELD_WORDS[f]} cleared" for f in changed)
    return [Change("change", f"Project fields: {said}")]


# ── The list, and applying one change ───────────────────────────────────────

OPERATIONS: dict[str, Callable[..., list[Change]]] = {
    "rename_item": rename_item,
    "set_item": set_item,
    "assign_items": assign_items,
    "delete_item": delete_item,
    "set_wire": set_wire,
    "delete_wire": delete_wire,
    "rename_net": rename_net,
    "join_nets": join_nets,
    "separate_from_net": separate_from_net,
    "set_segment_length": set_segment_length,
    "place_wiring_table": place_wiring_table,
    "remove_wiring_table": remove_wiring_table,
    "create_harness": create_harness,
    "rename_harness": rename_harness,
    "create_vehicle_section": create_vehicle_section,
    "rename_vehicle_section": rename_vehicle_section,
    "set_title_block": set_title_block,
    "set_project_fields": set_project_fields,
}


from app.database.library_operations import LIBRARY_OPERATIONS  # noqa: E402

OPERATIONS.update(LIBRARY_OPERATIONS)


def summary(name: str) -> str:
    """The first line of the operation's description."""
    doc = (OPERATIONS[name].__doc__ or "").strip()
    return doc.splitlines()[0].strip() if doc else ""


def signature(name: str) -> str:
    """"rename_item(item, new_designation)" — for the AI's tool description and refusals."""
    params = inspect.signature(OPERATIONS[name]).parameters
    return f"{name}(" + ", ".join(p if params[p].default is inspect.Parameter.empty else f"{p}?"
                                  for p in params) + ")"


def apply(change: dict) -> list[Change]:
    """One change, {"op": …, its parameters}: what it changed, or OperationRefused."""
    if not isinstance(change, dict) or "op" not in change:
        raise OperationRefused('Each change is an object with "op" and its parameters.')
    name = str(change["op"])
    fn = OPERATIONS.get(name)
    if fn is None:
        raise OperationRefused(f'No operation "{name}". Operations: ' + ", ".join(OPERATIONS) + ".")
    args = {k: v for k, v in change.items() if k != "op"}
    params = inspect.signature(fn).parameters
    unknown = [k for k in args if k not in params]
    missing = [p for p, spec in params.items() if spec.default is inspect.Parameter.empty and p not in args]
    if unknown or missing:
        raise OperationRefused(f"{signature(name)}: " + "; ".join(
            ([f"unknown {', '.join(unknown)}"] if unknown else []) + ([f"missing {', '.join(missing)}"] if missing else [])))
    return fn(**args)
