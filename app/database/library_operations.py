# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — the AI's library operations (Phase 10d, design log §155).

Claude Code reads a datasheet itself and sends what it found; these
operations check it and store it in the project's library, with the
Database Editor's rules:

    create_component      a connector, terminal, wire, cable, accessory, splice or device, with its pins
    set_component         change one (its fields, attributes, datasheet link)
    set_pins              add or change pins by number (a pin with wires is never removed)
    delete_component      only when nothing is made from it (component_queries.delete_refusal)
    create_terminal_group / set_terminal_group / assign_terminal_group
    add_mate / remove_mate
    import_views          a connector's or device's views from its STEP model (Phase 11e, §163)
    copy_views            another part's views and 3D model (the same housing)
    set_device_parts      a device's built-in connectors and attached cables (§139, §163)
    create_symbol / set_symbol / use_symbol   drawn symbols for devices (§163)

Adding and changing are allowed separately (Tools → Connect Claude Code…,
§155): `operations.LIBRARY` says what this change set may do, and what it
created itself — a component or group made earlier in the same change set
counts as added, not changed. A change to a component in use says how far
it reaches ("used by 7 items"). Nothing is invented: what the datasheet
does not say is left empty, and `not_given` lists it on the change's line.
No Qt.
"""

from __future__ import annotations

from typing import Any

from app.database import component_queries as cq
from app.database.connection import db
from app.database.op_base import LIBRARY, Change, OperationRefused
from app.models.component import COMPONENT_TYPES, Component, ComponentPin

# What Claude Code may create in 10d (assemblies, busbars and device parts: later).
CREATABLE = {"device", "connector", "wire", "splice", "terminal", "cable", "accessory", "test_contact"}
GENDERS = ("unspecified", "male", "female")
PIN_TYPES = ("signal", "power", "shield", "ground", "hvil")

# (key, kind, default) per type, as on the Database Editor's page. Kinds: "num", "text", "bool", or choices.
_FIELDS: dict[str, list[tuple[str, Any, Any]]] = {
    "device": [("designation_prefix", "text", "A"),
               ("value", "text", ""), ("rating", "text", ""),   # §175: "2.2 kΩ", "1/4 W", kept as typed
               ("voltage_rating_v", "num", 12.0),
               ("current_rating_a", "num", 0.0), ("ip_rating", "text", ""),
               ("no_terminals", "bool", False),      # §170: wires end on its pins without terminals
               ("show_builtin_pin_names", "bool", False)],   # §172: names inside the box
    "connector": [("num_cavities", "num", 1), ("pitch_mm", "num", 0.0), ("gender", GENDERS, "unspecified"),
                  ("ip_rating", "text", ""), ("mating_system", "text", "")],
    "wire": [("cross_section_mm2", "num", 0.5), ("insulation_material", "text", ""),
             ("voltage_rating_v", "num", 60.0), ("temperature_rating_c", "num", 105.0),
             ("outer_diameter_mm", "num", 0.0), ("color", "text", "")],
    "splice": [("max_total_cross_section_mm2", "num", 25.0), ("max_port_count", "num", 4), ("waterproof", "bool", False)],
    "test_contact": [("designation_prefix", "text", "TC"), ("gender", GENDERS, "unspecified")],   # §171, TC: §180
    "terminal": [("min_cross_section_mm2", "num", 0.35), ("max_cross_section_mm2", "num", 1.5),
                 ("crimp_tool_ref", "text", ""), ("crimp_height_mm", "num", 0.0), ("seal_required", "bool", False),
                 ("extraction_tool_ref", "text", ""), ("inner_diameter_mm", "num", 0.0)],
}


def _fields(ctype: str, sub: str | None) -> list[tuple[str, Any, Any]]:
    if ctype == "cable":
        from app.models import cable as cm
        return [(k, "num" if kind in ("mm", "mm2", "c", "v", "a", "ka", "pct", "mohm", "pf", "uh") else kind, d)
                for k, _label, kind, d in cm.fields(sub)] + [("conductors", "conductors", None)]
    if ctype == "accessory":
        from app.models import accessory as acc
        return [(k, "num" if kind in ("mm", "pct", "deg") else kind, d)
                for k, _label, kind, d in acc.FIELDS.get(sub or "", [])]
    out = list(_FIELDS.get(ctype, []))
    if ctype == "connector" and sub == "hv_connector":
        from app.database.hv_assembly import HV_FIELDS
        out += [(k, "num" if kind in ("nm", "v", "mohm") else kind, d) for k, _label, kind, d in HV_FIELDS]
    return out


def _type(text: str) -> tuple[str, str | None, str]:
    """ "connector", "Connector (HV)", "ring terminal", "corrugated sleeve" … → (type, sub-type, label)."""
    want = (text or "").strip().lower().replace("_", " ")
    for ct in COMPONENT_TYPES:
        if ct["type"] not in CREATABLE or ct["sub_type"] == "cable_conductor":
            continue
        names = {ct["label"].lower(), (ct["sub_type"] or "").replace("_", " ")}
        if ct["sub_type"] is None:
            names.add(ct["type"])
        if want in names - {""}:
            return ct["type"], ct["sub_type"], ct["label"]
    aliases = {"terminal": ("terminal", "signal"), "hv connector": ("connector", "hv_connector"),
               "multi-core cable": ("cable", None), "id tag": ("accessory", "label")}
    if want in aliases:
        t, sub = aliases[want]
        label = next(ct["label"] for ct in COMPONENT_TYPES if ct["type"] == t and ct["sub_type"] == sub)
        return t, sub, label
    kinds = sorted({ct["label"] for ct in COMPONENT_TYPES if ct["type"] in CREATABLE and ct["sub_type"] != "cable_conductor"})
    raise OperationRefused(f'No component type "{text}" for Claude Code to create. Types: ' + ", ".join(kinds) + ".")


def _word(label: str) -> str:
    """ "Connector (LV)" → "connector", "Connector (HV)" → "HV connector", "HV Cable" → "HV cable"."""
    if label.endswith("(LV)"):
        return label[:-5].lower()
    if label.endswith("(HV)"):
        return "HV " + label[:-5].lower()
    return " ".join(w if w.isupper() else w.lower() for w in label.split())


def _attributes(ctype: str, sub: str | None, given: dict | None, base: dict) -> dict:
    """Checked attributes over `base` (the type's defaults, or the component's own)."""
    fields = {k: (kind, d) for k, kind, d in _fields(ctype, sub)}
    out = dict(base)
    for key, value in (given or {}).items():
        if key == "datasheet":
            out[key] = str(value or "").strip()
            continue
        if key not in fields:
            raise OperationRefused(f'"{key}" is not a field of a {ctype}. Fields: ' + ", ".join(fields) + ".")
        kind = fields[key][0]
        if kind == "num":
            try:
                out[key] = float(value)
            except (TypeError, ValueError):
                raise OperationRefused(f"{key} is a number, not {value!r}.") from None
            if key in ("num_cavities", "max_port_count"):
                out[key] = int(out[key])
        elif kind == "bool":
            out[key] = bool(value)
        elif kind == "conductors":
            out[key] = _conductors(value)
        elif isinstance(kind, tuple):
            if str(value) not in kind:
                raise OperationRefused(f"{key} is one of: " + ", ".join(kind) + f" — not {value!r}.")
            out[key] = str(value)
        else:
            out[key] = str(value or "").strip()
    return out


def _conductors(value) -> list[dict]:
    if not isinstance(value, list) or not value:
        raise OperationRefused('conductors is a list like [{"colour": "BN", "cross_section_mm2": 0.5}, …].')
    out = []
    for i, c in enumerate(value, 1):
        try:
            xs = float(c.get("cross_section_mm2") or 0)
        except (TypeError, ValueError, AttributeError):
            xs = 0.0
        if xs <= 0:
            raise OperationRefused(f"Conductor {i} needs a cross_section_mm2.")
        out.append({"no": i, "colour": str(c.get("colour", "")).strip(), "cross_section_mm2": xs})
    return out


def _component(name: str) -> Component:
    want = (name or "").strip()
    row = db.fetchone("SELECT id FROM components WHERE lower(name) = lower(?)", (want,)) or \
        db.fetchone("SELECT id FROM components WHERE lower(part_number) = lower(?) AND part_number <> ''", (want,))
    comp = cq.get_component(row["id"]) if row else None
    if comp is None:
        raise OperationRefused(f'No component "{name}" in the library (search_library finds them).')
    return comp


def _group(name: str):
    row = db.fetchone("SELECT id FROM terminal_groups WHERE lower(name) = lower(?)", ((name or "").strip(),))
    g = cq.get_terminal_group(row["id"]) if row else None
    if g is None:
        raise OperationRefused(f'No terminal group "{name}" (get_component shows a connector\'s groups).')
    return g


def reach(component_id: int) -> str:
    """ "used by 7 items (X2, X14, …)" — how far a change to it goes; "" when nothing is made from it."""
    used = [r["designation"] or "?" for r in db.fetchall(
        "SELECT designation FROM component_instances WHERE component_id = ? OR assembly_component_id = ? "
        "ORDER BY designation", (component_id, component_id))]
    if not used:
        return ""
    return f"used by {len(used)} item{'s' if len(used) != 1 else ''} ({', '.join(used[:5])}{', …' if len(used) > 5 else ''})"


def _may_add(what: str) -> None:
    if not LIBRARY.add:
        raise OperationRefused(f"{what}: adding to the library is switched off in Dendrite "
                               "(Tools → Connect Claude Code…).")


def _may_change(comp_id: int, name: str) -> None:
    if comp_id in LIBRARY.created_components:
        return                                   # made earlier in this change set: still being added
    if not LIBRARY.change:
        raise OperationRefused(f"{name} exists already, and changing existing components is switched off in "
                               "Dendrite (Tools → Connect Claude Code…). Tell the user what you would change.")


def _may_change_group(group_id: int, name: str) -> None:
    if group_id in LIBRARY.created_groups:
        return
    if not LIBRARY.change:
        raise OperationRefused(f"The terminal group {name} exists already, and changing existing library entries "
                               "is switched off in Dendrite (Tools → Connect Claude Code…).")


def _gaps(not_given: list[str] | None) -> str:
    items = [str(x).strip() for x in (not_given or []) if str(x).strip()]
    return f" — not in the datasheet: {', '.join(items)}" if items else ""


def _pins(pins: list | None, groups: dict[str, int] | None = None) -> list[ComponentPin]:
    out: list[ComponentPin] = []
    seen: set[str] = set()
    for i, p in enumerate(pins or [], 1):
        if not isinstance(p, dict) or not str(p.get("number", "")).strip():
            raise OperationRefused(f'Pin {i}: each pin is {{"number": "1", "name"?, "gender"?, "type"?, '
                                   '"terminal_group"?}.')
        number = str(p["number"]).strip()
        if number.lower() in seen:
            raise OperationRefused(f"Pin {number} is given twice.")
        seen.add(number.lower())
        gender = str(p.get("gender") or "unspecified")
        ptype = str(p.get("type") or "signal")
        if gender not in GENDERS:
            raise OperationRefused(f"Pin {number}: gender is one of " + ", ".join(GENDERS) + ".")
        if ptype not in PIN_TYPES:
            raise OperationRefused(f"Pin {number}: type is one of " + ", ".join(PIN_TYPES) + ".")
        group_id = None
        if p.get("terminal_group"):
            group_id = (groups or {}).get(str(p["terminal_group"]).lower()) or _group(str(p["terminal_group"])).id
        out.append(ComponentPin(pin_number=number, pin_name=str(p.get("name") or f"Pin {number}"),
                                gender=gender, pin_type=ptype, terminal_group_id=group_id))
    return out


# ── Components ──────────────────────────────────────────────────────────────

def create_component(type: str, name: str, part_number: str = "", manufacturer: str = "", description: str = "",
                     datasheet: str = "", internal_part_number: str = "", attributes: dict | None = None,
                     pins: list | None = None, not_given: list | None = None) -> list[Change]:
    """A new library component (connector, terminal, wire, cable, accessory, splice, device) with its pins; nothing invented."""
    ctype, sub, label = _type(type)
    new = (name or "").strip()
    _may_add(f"{new or 'A new component'}")
    if not new:
        raise OperationRefused("A component needs a name (for a connector: its part number).")
    if cq.component_name_exists(new):
        raise OperationRefused(f"{new} exists already in the library — change it instead (set_component).")
    pn = (part_number or "").strip()
    if pn:
        same = db.fetchone("SELECT name FROM components WHERE lower(part_number) = lower(?) AND component_type = ?",
                           (pn, ctype))
        if same:
            raise OperationRefused(f"The part number {pn} is {same['name']}'s already — change it instead.")
    ipn = (internal_part_number or "").strip()
    owner = cq.internal_part_number_owner(ipn)
    if owner:
        raise OperationRefused(f"The internal part number {ipn} is {owner}'s already.")
    defaults = {k: d for k, _kind, d in _fields(ctype, sub) if k != "conductors"}
    if ctype == "cable":
        from app.models import cable as cm
        defaults = cm.default_attributes(sub)
    attrs = _attributes(ctype, sub, attributes, defaults)
    if datasheet.strip():
        attrs["datasheet"] = datasheet.strip()
    pin_list = _pins(pins)
    if ctype == "test_contact":                 # one contact: the wire on one side, the tip on the other (§169)
        pin_list = [ComponentPin(pin_number="1", pin_name="Contact")]
    if ctype == "connector":
        if not pin_list:
            n = int(attrs.get("num_cavities") or 1)
            pin_list = [ComponentPin(pin_number=str(i), pin_name=f"Pin {i}") for i in range(1, n + 1)]
        attrs["num_cavities"] = len(pin_list)
        if attrs.get("gender") in ("male", "female"):
            for p in pin_list:
                if p.gender == "unspecified":
                    p.gender = attrs["gender"]
    comp = Component(name=new, component_type=ctype, sub_type=sub, manufacturer=(manufacturer or "").strip(),
                     part_number=pn, description=(description or "").strip(), internal_part_number=ipn,
                     attributes=attrs, pins=pin_list)
    cq.create_component(comp)
    LIBRARY.created_components.add(comp.id)
    count = f", {len(pin_list)} pin{'s' if len(pin_list) != 1 else ''}" if pin_list else ""
    maker = f", {comp.manufacturer}" if comp.manufacturer else ""
    return [Change("add", f"New {_word(label)} {new}{count}{maker}{_gaps(not_given)}")]


def set_component(component: str, name: str | None = None, part_number: str | None = None,
                  manufacturer: str | None = None, description: str | None = None, datasheet: str | None = None,
                  internal_part_number: str | None = None, attributes: dict | None = None,
                  not_given: list | None = None) -> list[Change]:
    """Change a library component's fields, attributes or datasheet link (its pins: set_pins)."""
    comp = _component(component)
    _may_change(comp.id, comp.name)
    said = []
    if name is not None and name.strip() != comp.name:
        if not name.strip():
            raise OperationRefused("A component needs a name.")
        if cq.component_name_exists(name.strip(), comp.id):
            raise OperationRefused(f"{name.strip()} is the name of another component.")
        said.append(f"name {name.strip()}")
        comp.name = name.strip()
    for field, value in (("part_number", part_number), ("manufacturer", manufacturer), ("description", description)):
        if value is not None and value.strip() != getattr(comp, field):
            setattr(comp, field, value.strip())
            said.append(f"{field.replace('_', ' ')} {value.strip() or '—'}")
    if internal_part_number is not None and internal_part_number.strip() != comp.internal_part_number:
        owner = cq.internal_part_number_owner(internal_part_number, comp.id)
        if owner:
            raise OperationRefused(f"The internal part number {internal_part_number.strip()} is {owner}'s already.")
        comp.internal_part_number = internal_part_number.strip()
        said.append(f"internal part number {comp.internal_part_number or '—'}")
    if attributes:
        comp.attributes = _attributes(comp.component_type, comp.sub_type, attributes, comp.attributes)
        said += [f"{k} {v}" for k, v in attributes.items()]
    if datasheet is not None:
        if datasheet.strip():
            comp.attributes["datasheet"] = datasheet.strip()
        else:
            comp.attributes.pop("datasheet", None)
        said.append("datasheet link")
    if not said:
        return []
    cq.update_component(comp)
    far = reach(comp.id)
    return [Change("change", f"{comp.name}: " + ", ".join(said) + (f" — {far}" if far else "") + _gaps(not_given),
                   [])]


def set_pins(component: str, pins: list, remove_others: bool = False) -> list[Change]:
    """Add or change a component's pins by number (name, gender, type, terminal group); a field not sent stays as it was; a pin with wires is never removed."""
    comp = _component(component)
    _may_change(comp.id, comp.name)
    given = {p.pin_number.lower(): p for p in _pins(pins)}
    # Which fields each pin's dict names: an existing pin keeps what is not sent (found in use
    # 2026-11-18: sending only genders wiped every pin name). null or "" resets a field.
    sent = {str(d["number"]).strip().lower(): d for d in pins}
    current = [p for p in comp.pins if p.instance_id is None]
    out: list[ComponentPin] = []
    removed = []
    for p in current:
        new = given.pop(p.pin_number.lower(), None)
        if new is not None:
            keys = sent[p.pin_number.lower()]
            if "name" in keys:
                p.pin_name = new.pin_name
            if "gender" in keys:
                p.gender = new.gender
            if "type" in keys:
                p.pin_type = new.pin_type
            if new.terminal_group_id is not None:
                p.terminal_group_id = new.terminal_group_id
            out.append(p)
        elif remove_others:
            if cq.count_wire_connections_on_pins([p.id]):
                raise OperationRefused(f"Pin {p.pin_number} of {comp.name} has wires on a sheet: it is not removed.")
            removed.append(p.pin_number)
        else:
            out.append(p)
    added = list(given.values())
    out += added
    cq.save_pins(comp.id, out)
    if comp.component_type == "connector":
        comp = cq.get_component(comp.id) or comp
        comp.attributes["num_cavities"] = len([p for p in comp.pins if p.instance_id is None])
        cq.update_component(comp)
    parts = [f"{len(pins)} pin{'s' if len(pins) != 1 else ''} set"]
    if added:
        parts.append("added " + ", ".join(p.pin_number for p in added))
    if removed:
        parts.append("removed " + ", ".join(removed))
    far = reach(comp.id)
    return [Change("change", f"{comp.name}: " + "; ".join(parts) + (f" — {far}" if far else ""))]


def delete_component(component: str) -> list[Change]:
    """Delete a library component — only when nothing is made from it and nothing uses it."""
    comp = _component(component)
    _may_change(comp.id, comp.name)
    why = cq.delete_refusal(comp.id)
    if why:
        raise OperationRefused(f"{comp.name} is not deleted: {why}")
    cq.delete_component(comp.id)
    return [Change("remove", f"Deleted {comp.name} from the library")]


# ── Terminal groups ─────────────────────────────────────────────────────────

def _entries(terminals: list | None, seals: list | None):
    from app.models.component import TerminalGroupEntry, TerminalGroupSeal
    entries, out_seals = [], []
    for i, t in enumerate(terminals or [], 1):
        if not isinstance(t, dict) or not t.get("terminal"):
            raise OperationRefused(f'Terminal {i}: {{"terminal": <a terminal in the library>, "min_mm2", "max_mm2"}}.')
        term = _component(str(t["terminal"]))
        if term.component_type != "terminal":
            raise OperationRefused(f"{term.name} is not a terminal.")
        try:
            lo, hi = float(t.get("min_mm2", 0)), float(t.get("max_mm2", 0))
        except (TypeError, ValueError):
            raise OperationRefused(f"Terminal {term.name}: min_mm2 and max_mm2 are numbers.") from None
        if not 0 < lo <= hi:
            raise OperationRefused(f"Terminal {term.name}: 0 < min_mm2 ≤ max_mm2.")
        entries.append(TerminalGroupEntry(terminal_component_id=term.id, min_cross_section_mm2=lo, max_cross_section_mm2=hi))
    for i, sl in enumerate(seals or [], 1):
        if not isinstance(sl, dict) or not str(sl.get("seal", "")).strip():
            raise OperationRefused(f'Seal {i}: {{"seal": <its part number>, "min_diameter_mm", "max_diameter_mm"}}.')
        try:
            lo, hi = float(sl.get("min_diameter_mm", 0)), float(sl.get("max_diameter_mm", 0))
        except (TypeError, ValueError):
            raise OperationRefused(f"Seal {sl.get('seal')}: the diameters are numbers.") from None
        if not 0 < lo <= hi:
            raise OperationRefused(f"Seal {sl['seal']}: 0 < min_diameter_mm ≤ max_diameter_mm.")
        out_seals.append(TerminalGroupSeal(min_wire_diameter_mm=lo, max_wire_diameter_mm=hi,
                                           seal_part_number=str(sl["seal"]).strip()))
    return entries, out_seals


def create_terminal_group(name: str, terminals: list, seals: list | None = None, cavity_plug: str = "",
                          description: str = "", connectors: list | None = None) -> list[Change]:
    """A terminal group: terminals by mm² range, seals by wire diameter, the cavity plug; optionally on connectors' pins."""
    from app.models.component import TerminalGroup
    new = (name or "").strip()
    _may_add(f"The terminal group {new}")
    if not new:
        raise OperationRefused("A terminal group needs a name.")
    if cq.terminal_group_name_exists(new):
        raise OperationRefused(f"A terminal group {new} exists already — change it instead (set_terminal_group).")
    entries, out_seals = _entries(terminals, seals)
    if not entries:
        raise OperationRefused("A terminal group needs at least one terminal.")
    group = TerminalGroup(name=new, description=(description or "").strip(), cavity_plug_part_num=(cavity_plug or "").strip(),
                          entries=entries, seals=out_seals)
    cq.create_terminal_group(group)
    LIBRARY.created_groups.add(group.id)
    out = [Change("add", f"New terminal group {new}: {len(entries)} terminal{'s' if len(entries) != 1 else ''}, "
                         f"{len(out_seals)} seal{'s' if len(out_seals) != 1 else ''}"
                         + (f", cavity plug {group.cavity_plug_part_num}" if group.cavity_plug_part_num else ""))]
    for c in connectors or []:
        out += assign_terminal_group(str(c), new)
    return out


def set_terminal_group(group: str, terminals: list | None = None, seals: list | None = None,
                       cavity_plug: str | None = None, description: str | None = None) -> list[Change]:
    """Change a terminal group (the lists given replace its terminals / seals)."""
    g = _group(group)
    _may_change_group(g.id, g.name)
    said = []
    if terminals is not None or seals is not None:
        entries, out_seals = _entries(terminals if terminals is not None else [], seals if seals is not None else [])
        if terminals is not None:
            if not entries:
                raise OperationRefused("A terminal group needs at least one terminal.")
            g.entries = entries
            said.append(f"{len(entries)} terminals")
        if seals is not None:
            g.seals = out_seals
            said.append(f"{len(out_seals)} seals")
    if cavity_plug is not None:
        g.cavity_plug_part_num = cavity_plug.strip()
        said.append(f"cavity plug {g.cavity_plug_part_num or '—'}")
    if description is not None:
        g.description = description.strip()
        said.append("description")
    if not said:
        return []
    cq.update_terminal_group(g)
    users = db.fetchall("SELECT DISTINCT c.id FROM pins p JOIN components c ON c.id = p.component_id "
                        "WHERE p.terminal_group_id = ?", (g.id,))
    reaches = [r for r in (reach(u["id"]) for u in users) if r]
    return [Change("change", f"Terminal group {g.name}: " + ", ".join(said)
                   + (f" — on {len(users)} component{'s' if len(users) != 1 else ''}" if users else "")
                   + (" (" + "; ".join(reaches[:2]) + ")" if reaches else ""))]


def assign_terminal_group(connector: str, group: str, pins: list | None = None) -> list[Change]:
    """Put a terminal group on a connector's pins (all, or those listed by number)."""
    comp = _component(connector)
    _may_change(comp.id, comp.name)
    g = _group(group)
    want = {str(p).strip().lower() for p in pins} if pins else None
    lib_pins = [p for p in comp.pins if p.instance_id is None]
    chosen = [p.id for p in lib_pins if want is None or p.pin_number.lower() in want]
    if want is not None and len(chosen) != len(want):
        have = {p.pin_number.lower() for p in lib_pins}
        missing = sorted(want - have)
        raise OperationRefused(f"{comp.name} has no pin " + ", ".join(missing) + ".")
    if not chosen:
        raise OperationRefused(f"{comp.name} has no pins to give the group.")
    cq.set_pins_terminal_group(chosen, g.id)
    far = reach(comp.id)
    return [Change("change", f"{comp.name}: terminal group {g.name} on "
                   + ("all pins" if want is None else f"pins {', '.join(sorted(want))}") + (f" — {far}" if far else ""))]


# ── Mates with ──────────────────────────────────────────────────────────────

def _mate_policy(a: Component, b: Component, what: str) -> None:
    """A link with a connector made in this change set adds; between two that were there, it changes."""
    if a.id in LIBRARY.created_components or b.id in LIBRARY.created_components:
        _may_add(what)
    else:
        _may_change(a.id, f"{a.name} and {b.name} exist already; {what.lower()}")


def add_mate(connector_a: str, connector_b: str) -> list[Change]:
    """List two connectors under each other's Mates with (they snap together and carry nets through, §137)."""
    from app.database import matings as mq
    a, b = _component(connector_a), _component(connector_b)
    _mate_policy(a, b, f"Mates with {a.name} ↔ {b.name}")
    try:
        mq.add_mate(a.id, b.id)
    except ValueError as exc:
        raise OperationRefused(f"{a.name} ↔ {b.name}: {exc}") from None
    far = [r for r in (reach(a.id), reach(b.id)) if r]
    return [Change("add" if (a.id in LIBRARY.created_components or b.id in LIBRARY.created_components) else "change",
                   f"Mates with: {a.name} ↔ {b.name}" + (f" — {'; '.join(far)}" if far else ""))]


def remove_mate(connector_a: str, connector_b: str) -> list[Change]:
    """Take two connectors off each other's Mates with."""
    from app.database import matings as mq
    a, b = _component(connector_a), _component(connector_b)
    _mate_policy(a, b, f"Removing Mates with {a.name} ↔ {b.name}")
    mq.remove_mate(a.id, b.id)
    return [Change("change", f"Mates with: {a.name} ↔ {b.name} removed")]


# ── Views from STEP models and device parts (Phase 11e, design log §163) ───

_PICTURE_KEYS = ("+X", "-X", "+Y", "-Y", "+Z", "-Z")      # picture 1 … 6, as step_views shows them
_VIEW_WORDS = {"top": "top", "bottom": "bottom", "pin side": "pin_side", "pin_side": "pin_side",
               "cable side": "cable_side", "cable_side": "cable_side", "left": "left", "side (left)": "left",
               "right": "right", "side (right)": "right"}


def _views_policy(comp: Component, what: str) -> None:
    """Views for a part that has none count as adding (§163); replacing its views as changing."""
    from app.database import part_views as pv
    if pv.has_views(comp.id) or pv.has_model(comp.id):
        _may_change(comp.id, comp.name)
    else:
        _may_add(what)


def import_views(component: str, step_file: str, views: list) -> list[Change]:
    """A connector's or device's views from its manufacturer's STEP model: name, turn and mirror the six pictures step_views showed."""
    from app.cad import step_run
    from app.cad.view_geometry import NAMES
    from app.database import part_views as pv
    comp = _component(component)
    if comp.component_type not in ("connector", "device"):
        raise OperationRefused(f"{comp.name} is a {comp.component_type}: only connectors and devices have views.")
    _views_policy(comp, f"Views for {comp.name}")
    if not isinstance(views, list) or not views:
        raise OperationRefused('views: [{"picture": 1-6, "name": "top" | "pin side" | "cable side" | "bottom" | '
                               '"left" | "right", "turn"?: 0 | 90 | 180 | 270 (clockwise), "mirror"?: false}].')
    choices: dict[str, tuple[str, int, bool]] = {key: ("", 0, False) for key in _PICTURE_KEYS}
    for i, v in enumerate(views, 1):
        if not isinstance(v, dict):
            raise OperationRefused(f"views[{i}]: an object {{picture, name, turn?, mirror?}}.")
        try:
            picture = int(v.get("picture") or 0)
        except (TypeError, ValueError):
            picture = 0
        if not 1 <= picture <= 6:
            raise OperationRefused(f"views[{i}]: picture is 1 … 6, as step_views numbered them.")
        name = _VIEW_WORDS.get(str(v.get("name") or "").strip().lower())
        if name is None:
            raise OperationRefused(f"views[{i}]: name is one of " + ", ".join(NAMES.values()) + ".")
        try:
            turn = int(v.get("turn") or 0)
        except (TypeError, ValueError):
            turn = -1
        if turn % 90:
            raise OperationRefused(f"views[{i}]: turn is 0, 90, 180 or 270 degrees (clockwise).")
        choices[_PICTURE_KEYS[picture - 1]] = (name, (turn // 90) % 4, bool(v.get("mirror")))
    try:
        result = step_run.run(step_file)
    except step_run.StepRunError as exc:
        raise OperationRefused(str(exc)) from None
    try:
        names = pv.import_step(comp.id, result, choices)
    except pv.ViewError as exc:
        raise OperationRefused(f"{comp.name}: {exc}") from None
    words = ", ".join(NAMES[n].lower() for n in names)
    return [Change("add", f"{comp.name}: views {words} and its 3D model, from {result.get('file', step_file)}",
                   picture=("views", comp.name))]


def copy_views(from_component: str, to_component: str) -> list[Change]:
    """Give a part another part's views and 3D model (the same housing under another part number)."""
    from app.database import part_views as pv
    src, dst = _component(from_component), _component(to_component)
    if dst.component_type != src.component_type:
        raise OperationRefused(f"{src.name} is a {src.component_type}, {dst.name} a {dst.component_type}: "
                               "views are copied between parts of one kind.")
    _views_policy(dst, f"Views for {dst.name}")
    try:
        names = pv.copy_views(src.id, dst.id)
    except pv.ViewError as exc:
        raise OperationRefused(f"{dst.name}: {exc}") from None
    return [Change("add", f"{dst.name}: {len(names)} views and the 3D model copied from {src.name}",
                   picture=("views", dst.name))]


def set_device_parts(device: str, builtin_connectors: list | None = None,
                     attached_cables: list | None = None) -> list[Change]:
    """A device's built-in connectors [{slot, connector}] and attached cables [{slot, cable, length_mm, end: connector | "flying leads", end_slot?, conductors: [{no, device_pin, end_pin?}]}] — replacing what it had."""
    from app.models import device_parts as dp
    comp = _component(device)
    if comp.component_type != "device":
        raise OperationRefused(f"{comp.name} is not a device.")
    _may_change(comp.id, comp.name)
    reach_text = reach(comp.id)
    if reach_text:
        raise OperationRefused(f"{comp.name} is {reach_text}: its parts are changed in the Database Editor "
                               "(Parts…), where the drawings are checked.")
    pins = {p.pin_number for p in cq.get_pins(comp.id)}
    parts = dp.DeviceParts()
    for i, b in enumerate(builtin_connectors or [], 1):
        if not isinstance(b, dict) or not str(b.get("slot") or "").strip() or not b.get("connector"):
            raise OperationRefused(f'builtin_connectors[{i}]: {{"slot": "X1", "connector": "<library connector>"}}.')
        conn = _component(str(b["connector"]))
        if conn.component_type != "connector":
            raise OperationRefused(f"builtin_connectors[{i}]: {conn.name} is not a connector.")
        parts.builtin.append(dp.BuiltinConnector(str(b["slot"]).strip(), conn.id))
    for i, c in enumerate(attached_cables or [], 1):
        if not isinstance(c, dict) or not str(c.get("slot") or "").strip() or not c.get("cable"):
            raise OperationRefused(f'attached_cables[{i}]: {{"slot": "W1", "cable": "<library cable>", '
                                   '"length_mm": 500, "end": "<connector>" | "flying leads", "end_slot"?: "X2", '
                                   '"conductors": [{"no": 1, "device_pin": "+", "end_pin"?: "1"}]}.')
        slot = str(c["slot"]).strip()
        cable = _component(str(c["cable"]))
        if cable.component_type != "cable":
            raise OperationRefused(f"attached_cables[{i}]: {cable.name} is not a cable.")
        try:
            length = float(c.get("length_mm") or 0)
        except (TypeError, ValueError):
            length = 0.0
        if length <= 0:
            raise OperationRefused(f"Attached cable {slot}: its fixed length (length_mm) is missing.")
        end_text = str(c.get("end") or "flying leads").strip()
        end_id, end_slot, end_pins = None, "", set()
        if end_text.lower() not in ("flying leads", "leads", "open", "none", ""):
            end = _component(end_text)
            if end.component_type != "connector":
                raise OperationRefused(f"Attached cable {slot}: its end {end.name} is not a connector.")
            end_id = end.id
            end_slot = str(c.get("end_slot") or "").strip()
            if not end_slot:
                raise OperationRefused(f"Attached cable {slot}: give its end connector a slot (end_slot, e.g. X2).")
            end_pins = {p.pin_number for p in cq.get_pins(end.id)}
        from app.models import cable as cm
        count = len(cm.conductors(cable.attributes))
        leads: list[dp.Lead] = []
        for j, ld in enumerate(c.get("conductors") or [], 1):
            if not isinstance(ld, dict):
                raise OperationRefused(f"Attached cable {slot}, conductor {j}: {{no, device_pin, end_pin?}}.")
            try:
                no = int(ld.get("no") or j)
            except (TypeError, ValueError):
                no = 0
            if not 1 <= no <= max(count, 1):
                raise OperationRefused(f"Attached cable {slot}: {cable.name} has {count} conductors (no {no}?).")
            dpin, epin = str(ld.get("device_pin") or "").strip(), str(ld.get("end_pin") or "").strip()
            if dpin not in pins:
                raise OperationRefused(f"Attached cable {slot}, conductor {no}: {comp.name} has no pin {dpin!r} "
                                       "(add it with set_pins first).")
            if epin and end_id is None:
                raise OperationRefused(f"Attached cable {slot} has flying leads: conductor {no} has no end pin.")
            if epin and epin not in end_pins:
                raise OperationRefused(f"Attached cable {slot}, conductor {no}: the end connector has no pin {epin!r}.")
            leads.append(dp.Lead(no, dpin, epin))
        parts.cables.append(dp.AttachedCable(slot, cable.id, length, end_id, end_slot, leads))
    slots = [b.slot for b in parts.builtin] + [c.slot for c in parts.cables] + \
            [c.end_slot for c in parts.cables if c.end_slot]
    dup = sorted({x for x in slots if slots.count(x) > 1})
    if dup:
        raise OperationRefused(f"Each slot once: {', '.join(dup)} is used twice.")
    attrs = dict(comp.attributes)
    attrs.update(dp.device_parts_attrs(parts))
    if parts.builtin and not attrs.get("pin_sides"):
        attrs["pin_sides"] = {num: "left" for num in pins}     # its own pins left, connectors right (§142)
    comp.attributes = attrs
    cq.update_component(comp)
    bits = [f"built-in {', '.join(b.slot for b in parts.builtin)}"] if parts.builtin else []
    bits += [f"{c.slot} {c.length_mm:g} mm " + ("with flying leads" if c.open_end else f"to {c.end_slot}")
             for c in parts.cables]
    return [Change("change", f"{comp.name}: parts — " + ("; ".join(bits) if bits else "none"))]


# ── Drawn symbols (Phase 11e part 2, design log §163) ───────────────────────

def create_symbol(name: str, shapes: list, pins: list | None = None, connector_spots: list | None = None,
                  description: str = "") -> list[Change]:
    """A new drawn symbol for devices: shapes [{t: line|polyline|rect|circle|arc|text, p: […]}], pins [{name, x, y, dir}], connector_spots [{slot, x, y, facing}] — mm, y down."""
    from app.database import drawn_symbols as ds
    from app.models import symbol as sm
    _may_add(f'The symbol "{name}"')
    data = {"shapes": shapes or [], "pins": pins or [], "spots": connector_spots or []}
    try:
        sym = ds.create(name, data, description)
    except ds.SymbolRefused as exc:
        raise OperationRefused(str(exc)) from None
    left, top, right, bottom = sm.bounds(sym.data)
    gap = "" if "DESIGNATION" in sm.fields_in(sym.data) else " — no {DESIGNATION} field yet: it cannot be used"
    return [Change("add", f'New symbol "{sym.name}": {len(sym.data["shapes"])} shapes, {len(sym.data["pins"])} pins'
                          + (f', {len(sym.data["spots"])} connector spots' if sym.data["spots"] else "")
                          + f", {right - left:g} × {bottom - top:g} mm{gap}", picture=("symbol", sym.name))]


def set_symbol(symbol: str, shapes: list, pins: list | None = None, connector_spots: list | None = None) -> list[Change]:
    """Replace a drawn symbol's drawing (all of it). Parts that no longer fit it show their box."""
    from app.database import drawn_symbols as ds
    sym = ds.by_name(symbol)
    if sym is None:
        raise OperationRefused(f'No symbol "{symbol}" (get_symbol lists them).')
    if not LIBRARY.change:
        raise OperationRefused(f'Changing the symbol "{sym.name}" is changing the library, which is switched off '
                               "in Dendrite (Tools → Connect Claude Code…).")
    try:
        ds.save(sym.id, {"shapes": shapes or [], "pins": pins or [], "spots": connector_spots or []})
    except ds.SymbolRefused as exc:
        raise OperationRefused(str(exc)) from None
    used, lost = ds.users(sym.id), ds.misfits(sym.id)
    return [Change("change", f'Symbol "{sym.name}" redrawn'
                             + (f" — used by {len(used)} parts ({', '.join(used[:5])})" if used else "")
                             + (f"; no longer fits {', '.join(lost)} (drawn as boxes)" if lost else ""),
                   picture=("symbol", sym.name))]


def use_symbol(device: str, symbol: str, pin_map: dict | None = None) -> list[Change]:
    """Draw a device with a drawn symbol on logical sheets ("box" = the generated box again). pin_map {symbol pin: part pin} where names differ."""
    from app.database import drawn_symbols as ds
    comp = _component(device)
    if comp.component_type != "device":
        raise OperationRefused(f"{comp.name} is a {comp.component_type}: only devices use drawn symbols.")
    had = ds.symbol_of(comp.id)
    if had is None and (symbol or "").strip().lower() != "box":
        if comp.id not in LIBRARY.created_components:
            _may_add(f"A symbol for {comp.name}")            # a part with none yet: adding (§163)
    else:
        _may_change(comp.id, comp.name)
    if (symbol or "").strip().lower() == "box":
        ds.use(comp.id, None)
        return [Change("change", f"{comp.name}: drawn as the box again")]
    sym = ds.by_name(symbol)
    if sym is None:
        raise OperationRefused(f'No symbol "{symbol}" (get_symbol lists them).')
    try:
        ds.use(comp.id, sym.id, {str(k): str(v) for k, v in (pin_map or {}).items()})
    except ds.SymbolRefused as exc:
        raise OperationRefused(str(exc)) from None
    far = reach(comp.id)
    return [Change("change", f'{comp.name}: drawn with the symbol "{sym.name}"' + (f" — {far}" if far else ""),
                   picture=("symbol", sym.name))]


LIBRARY_OPERATIONS = {
    "create_component": create_component,
    "set_component": set_component,
    "set_pins": set_pins,
    "delete_component": delete_component,
    "create_terminal_group": create_terminal_group,
    "set_terminal_group": set_terminal_group,
    "assign_terminal_group": assign_terminal_group,
    "add_mate": add_mate,
    "remove_mate": remove_mate,
    "import_views": import_views,
    "copy_views": copy_views,
    "set_device_parts": set_device_parts,
    "create_symbol": create_symbol,
    "set_symbol": set_symbol,
    "use_symbol": use_symbol,
}
