# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — BOMs, wire list and segment report (Phase 7b, spec §15;
the user's decisions in design log §90).

Harness BOM      connectors, splices (BOM class), wires (per type, total
                 length + end allowance), terminals, seals, cavity plugs,
                 accessories (total with the placed pieces nested), and the
                 consumables (small splices) at the bottom.
Section BOM      the devices filed in one vehicle section.
Infrastructure   all busbars and devices (busbars: Phase 8c-1, §136).
Wire list        one row per physical wire.
Segment report   each harness segment with its length and wires.

Lines are grouped by part number, falling back to the component name.
Nothing is left out silently: what cannot be counted or measured shows as
an amber note on its line ("+ 2 wires without length", "seal: diameter
missing", "end without a terminal").
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field

from app.database import item_values
from app.database.connection import db

UNITS = {"mm": 1.0, "cm": 10.0, "m": 1000.0}


# ═══════════════════════════════════════════════════════════════════
# MODEL
# ═══════════════════════════════════════════════════════════════════

@dataclass
class BomPiece:
    """One counted / measured thing under a BOM line (a wire, a placed accessory…)."""
    text: str
    quantity: float | None = None   # in the line's unit; None = unknown
    warn: bool = False
    # What it counts, for showing it on a sheet: ("instance", id), ("wire",
    # connection id) or ("accessory", placement id).
    ref: tuple = ()


@dataclass
class BomLine:
    category: str
    part_number: str
    name: str
    description: str = ""
    quantity: float = 0.0
    unit: str = "pc"                # "pc", or the project's length unit
    note: str = ""                  # amber: what could not be counted / measured
    pieces: list[BomPiece] = field(default_factory=list)
    internal_part_number: str = ""  # the component's own (§140), when the line is a library component
    value: str = ""                 # a device's value and rating (§175): different values, different lines
    rating: str = ""

    @property
    def key(self) -> str:
        return self.part_number or self.name

    @property
    def warn(self) -> bool:
        return bool(self.note)


@dataclass
class Bom:
    title: str
    lines: list[BomLine] = field(default_factory=list)
    harness_id: int | None = None   # a harness BOM: its pieces are shown on its harness sheet

    def categories(self) -> list[str]:
        seen: list[str] = []
        for line in self.lines:
            if line.category not in seen:
                seen.append(line.category)
        return seen

    def in_category(self, category: str) -> list[BomLine]:
        return [ln for ln in self.lines if ln.category == category]

    @property
    def has_values(self) -> bool:
        """A line has a value or rating (§175): only then are the Value and Rating columns shown."""
        return any(ln.value or ln.rating for ln in self.lines)


CATEGORIES = ["Busbars", "Devices", "Device assemblies", "Device assembly parts", "Cable assemblies", "Connectors",
              "Test contacts", "HV assembly parts", "Splices", "Wires", "Cables",
              "Terminals", "Seals", "Cavity plugs", "Accessories", "Consumables"]


# ═══════════════════════════════════════════════════════════════════
# SETTINGS
# ═══════════════════════════════════════════════════════════════════

def length_unit() -> str:
    unit = str(db.get_project_setting("bom_length_unit", "mm") or "mm").lower()
    return unit if unit in UNITS else "mm"


def wire_end_allowance_mm() -> float:
    """Extra length per wire end (stripping, crimping, service loop) for BOM wire lengths."""
    try:
        return max(0.0, float(db.get_project_setting("wire_end_allowance_mm", 0) or 0))
    except (TypeError, ValueError):
        return 0.0


def _in_unit(mm: float) -> float:
    return round(mm / UNITS[length_unit()], 3)


# ═══════════════════════════════════════════════════════════════════
# HELPERS
# ═══════════════════════════════════════════════════════════════════

def _components() -> dict[int, dict]:
    out = {}
    for r in db.fetchall("SELECT id, name, part_number, description, component_type, sub_type, "
                         "attributes_json FROM components"):
        try:
            attrs = json.loads(r["attributes_json"] or "{}")
        except ValueError:
            attrs = {}
        out[r["id"]] = {"name": r["name"], "pn": r["part_number"] or "", "desc": r["description"] or "",
                        "type": r["component_type"], "sub": r["sub_type"], "attrs": attrs}
    return out


def _num(attrs: dict, key: str) -> float | None:
    try:
        v = float(attrs.get(key) or 0)
    except (TypeError, ValueError):
        return None
    return v if v > 0 else None


class _Lines:
    """Collects lines by category and key."""

    def __init__(self) -> None:
        self._by: dict[tuple[str, str, str, str], BomLine] = {}

    def line(self, category: str, part_number: str, name: str, description: str = "",
             unit: str = "pc", value: str = "", rating: str = "") -> BomLine:
        key = (category, part_number or name, value, rating)
        if key not in self._by:
            self._by[key] = BomLine(category, part_number, name, description, 0.0, unit,
                                    value=value, rating=rating)
        return self._by[key]

    def lines(self) -> list[BomLine]:
        order = {c: i for i, c in enumerate(CATEGORIES)}
        # A line of a library component carries its internal part number (§140): found by its
        # name (unique), and by its part number when that is the component's.
        internal = {(r["name"], r["part_number"] or ""): r["internal_part_number"] for r in db.fetchall(
            "SELECT name, part_number, internal_part_number FROM components WHERE internal_part_number <> ''")}
        for ln in self._by.values():
            ln.internal_part_number = internal.get((ln.name, ln.part_number or ""), "")
        return sorted(self._by.values(), key=lambda ln: (order.get(ln.category, 99), ln.key, ln.value, ln.rating))


def _add_note(line: BomLine, text: str) -> None:
    line.note = "; ".join(t for t in (line.note, text) if t)


# ═══════════════════════════════════════════════════════════════════
# HARNESS BOM
# ═══════════════════════════════════════════════════════════════════

def harness_bom(harness_id: int) -> Bom:
    from app.database import harness_queries as hq
    from app.database import splice_queries as spq
    from app.database.wires import ensure_wire_numbers, wire_label
    comps = _components()
    name_row = db.fetchone("SELECT name FROM harnesses WHERE id = ?", (harness_id,))
    bom = Bom(f"Harness BOM — {name_row['name'] if name_row else '?'}", harness_id=harness_id)
    acc = _Lines()
    unit = length_unit()

    # Connectors and splices of the harness.
    instances = db.fetchall(
        "SELECT ci.id, ci.designation, ci.component_id FROM component_instances ci "
        "JOIN components c ON c.id = ci.component_id WHERE ci.harness_id = ? "
        "AND c.component_type IN ('connector', 'splice') AND ci.parent_instance_id IS NULL "
        "ORDER BY ci.designation", (harness_id,))     # a cable assembly's ends come with it (§141)
    for r in instances:
        c = comps[r["component_id"]]
        if c["type"] == "connector":
            ln = acc.line("Connectors", c["pn"], c["name"], c["desc"])
            ln.quantity += 1
            ln.pieces.append(BomPiece(r["designation"] or "?", 1, ref=("instance", r["id"])))
            continue
        info = spq.splice_info(r["id"])
        if info.classification == spq.CLASS_CONSUMABLE:
            ln = acc.line("Consumables", c["pn"], c["name"], c["desc"])
            ln.pieces.append(BomPiece(f"{r['designation']} ({info.total_mm2:g} mm²)", 1,
                                      ref=("instance", r["id"])))
        else:
            ln = acc.line("Splices", c["pn"], c["name"], c["desc"])
            unknown = info.classification == spq.CLASS_UNKNOWN
            ln.pieces.append(BomPiece(r["designation"] or "?", 1, warn=unknown, ref=("instance", r["id"])))
            if unknown:
                _add_note(ln, f"{r['designation']}: BOM class unknown (a wire has no type)")
        ln.quantity += 1

    _test_contacts(acc, comps, "AND ci.harness_id = ?", (harness_id,))     # §169

    # Wires (physical wires: port-joined parts are one), per type, with allowance.
    # Pre-wired conductors (a cable assembly's, §141) come with their item, not as wires.
    owned = {r["id"] for r in db.fetchall("SELECT id FROM wire_connections WHERE owner_instance_id IS NOT NULL")}
    groups = [g for g in hq._harness_groups(harness_id) if not any(c.id in owned for c in g)]
    routes = hq.compute_routes(harness_id)
    numbers = ensure_wire_numbers()
    allowance = wire_end_allowance_mm()
    missing: dict[str, int] = {}
    from app.database import cable_queries as cabq
    conductors = cabq.conductor_map()
    for g in groups:
        if any(c.id in conductors for c in g):
            continue                  # a cable's conductor: ordered as the cable (below), not as a wire
        typed = next((c for c in g if c.wire_type_id is not None), None)
        label = wire_label(numbers.get(g[0].id)) or "wire"
        route = routes.get(g[0].id)
        length = route.length_mm if route is not None else None
        wire_ref = ("wire", g[0].id)
        if typed is None:              # cannot be ordered: listed apart, with its length if known
            ln = acc.line("Wires", "", "(no wire type)", "", unit)
            known = _in_unit(length + 2 * allowance) if length is not None else None
            if known is not None:
                ln.quantity = round(ln.quantity + known, 3)
            ln.pieces.append(BomPiece(f"{label} — no wire type", known, warn=True, ref=wire_ref))
            missing["(no wire type)"] = missing.get("(no wire type)", 0) + 1
            continue
        c = comps[typed.wire_type_id]  # type: ignore[index]
        ln = acc.line("Wires", c["pn"], c["name"], c["desc"], unit)
        if length is None:
            ln.pieces.append(BomPiece(f"{label} — {route.message if route else 'not routed'}", None,
                                      warn=True, ref=wire_ref))
            missing[ln.key] = missing.get(ln.key, 0) + 1
            continue
        cut = length + 2 * allowance
        ln.quantity = round(ln.quantity + _in_unit(cut), 3)
        ln.pieces.append(BomPiece(label + (f"  ({length:g} mm + 2 × {allowance:g} mm)" if allowance else ""),
                                  _in_unit(cut), ref=wire_ref))
    for line in acc.lines():
        if line.category == "Wires" and missing.get(line.key):
            n = missing[line.key]
            plural = "s" if n != 1 else ""
            _add_note(line, f"{n} wire{plural} without a wire type" if line.name == "(no wire type)"
                      else f"+ {n} wire{plural} without length")

    # Cables (Phase 8a): per cable type, the cable's length — its longest conductor — + 2 × allowance.
    for cable in cabq.cables_for_harness(harness_id):
        if cabq.owner_of(cable.id):
            continue                  # a cable assembly's cable: the assembly is the line (below)
        comp = comps.get(cable.component_id or 0, {"pn": "", "name": cable.type_name, "desc": ""})
        ln = acc.line("Cables", comp["pn"], comp["name"], comp["desc"], unit)
        wires = sorted({wire_label(numbers.get(ids[0])) or "wire" for ids in cable.assigned.values() if ids})
        length, unknown = cabq.cable_length(cable, routes)
        text = f"{cable.label}  ({', '.join(wires)})"
        ref = ("wire", next(iter(cable.assigned.values()))[0]) if cable.assigned else ()
        if length is None:
            ln.pieces.append(BomPiece(text + " — no length", None, warn=True, ref=ref))
            _add_note(ln, f"{cable.label} without length")
            continue
        cut = length + 2 * allowance
        ln.quantity = round(ln.quantity + _in_unit(cut), 3)
        ln.pieces.append(BomPiece(text + (f"  ({length:g} mm + 2 × {allowance:g} mm)" if allowance else ""),
                                  _in_unit(cut), warn=bool(unknown), ref=ref))
        if unknown:
            _add_note(ln, f"{cable.label}: {unknown} conductor{'s' if unknown != 1 else ''} without length")

    # Terminals and seals at every wire end on a pin (not splice ports).
    splice_ids = spq.splice_instance_ids()
    pin_group = {r["id"]: r["terminal_group_id"] for r in db.fetchall(
        "SELECT id, terminal_group_id FROM pins")}
    seals = {}
    for r in db.fetchall("SELECT group_id, min_wire_diameter_mm, max_wire_diameter_mm, seal_part_number "
                         "FROM terminal_group_seals ORDER BY min_wire_diameter_mm"):
        seals.setdefault(r["group_id"], []).append((r["min_wire_diameter_mm"], r["max_wire_diameter_mm"],
                                                    r["seal_part_number"]))
    desig = {r["id"]: r["designation"] or "?" for r in db.fetchall(
        "SELECT id, designation FROM component_instances")}
    pin_no = {r["id"]: r["pin_number"] for r in db.fetchall("SELECT id, pin_number FROM pins")}
    used_pins: set[tuple[int, int]] = set()
    no_terminal = 0
    for g in groups:
        typed = next((c for c in g if c.wire_type_id is not None), None)
        od = _num(comps[typed.wire_type_id]["attrs"], "outer_diameter_mm") if typed else None  # type: ignore[index]
        label = wire_label(numbers.get(g[0].id)) or "wire"
        for c in g:
            for end, inst, pin in (("from", c.from_instance_id, c.from_pin_id),
                                   ("to", c.to_instance_id, c.to_pin_id)):
                if inst is None or pin is None or inst in splice_ids:
                    continue
                used_pins.add((inst, pin))
                where = f"{desig.get(inst, '?')}:{pin_no.get(pin, '?')} ({label})"
                at = ("instance", inst)
                tid = c.from_terminal_id if end == "from" else c.to_terminal_id
                if tid is None:
                    no_terminal += 1
                    ln = acc.line("Terminals", "", "(no terminal)")
                    ln.quantity += 1
                    ln.pieces.append(BomPiece(where, 1, warn=True, ref=at))
                else:
                    t = comps.get(tid, {"pn": "", "name": "?", "desc": ""})
                    ln = acc.line("Terminals", t["pn"], t["name"], t["desc"])
                    ln.quantity += 1
                    ln.pieces.append(BomPiece(where, 1, ref=at))
                group_seals = seals.get(pin_group.get(pin))
                if not group_seals:
                    continue                      # not a sealed cavity
                if od is None:
                    ln = acc.line("Seals", "", "(seal: diameter missing)")
                    ln.quantity += 1
                    ln.pieces.append(BomPiece(where + " — the wire type has no outer diameter", 1, warn=True, ref=at))
                    continue
                fit = next((pn for lo, hi, pn in group_seals if lo <= od <= hi), None)
                if fit is None:
                    ln = acc.line("Seals", "", f"(no seal for Ø {od:g} mm)")
                    ln.quantity += 1
                    ln.pieces.append(BomPiece(where, 1, warn=True, ref=at))
                else:
                    ln = acc.line("Seals", fit, "Seal")
                    ln.quantity += 1
                    ln.pieces.append(BomPiece(where, 1, ref=at))
    for line in acc.lines():
        if line.category == "Terminals" and line.name == "(no terminal)":
            _add_note(line, f"{no_terminal} wire end{'s' if no_terminal != 1 else ''} without a terminal")
        if line.category == "Seals" and not line.part_number:
            _add_note(line, "cannot be chosen")

    # Cavity plugs: empty cavities of the harness's connectors whose group has one.
    plug_of = {r["id"]: r["cavity_plug_part_num"] for r in db.fetchall(
        "SELECT id, cavity_plug_part_num FROM terminal_groups") if r["cavity_plug_part_num"]}
    for r in instances:
        c = comps[r["component_id"]]
        if c["type"] != "connector":
            continue
        for p in db.fetchall("SELECT id, pin_number, terminal_group_id FROM pins "
                             "WHERE component_id = ? AND instance_id IS NULL", (r["component_id"],)):
            plug = plug_of.get(p["terminal_group_id"])
            if plug and (r["id"], p["id"]) not in used_pins:
                ln = acc.line("Cavity plugs", plug, "Cavity plug")
                ln.quantity += 1
                ln.pieces.append(BomPiece(f"{r['designation']}:{p['pin_number']}", 1, ref=("instance", r["id"])))

    # HV connectors: every row of their Parts Assembly Table (§131), per connector
    # or per used cavity.
    from app.database import hv_assembly as hva
    for r in instances:
        c = comps[r["component_id"]]
        if not hva.is_hv_connector(c["type"], c["sub"]):
            continue
        cavities = hva.used_cavities(r["id"])                   # HV cavities: HVIL pins not counted
        for t in hva.table(r["component_id"]):
            qty = hva.quantity(t.row, cavities)
            ln = acc.line("HV assembly parts", t.row.part_number, t.row.role_title, t.row.description)
            ln.quantity = round(ln.quantity + qty, 3)
            per = f", {cavities} used cavit{'ies' if cavities != 1 else 'y'}" if t.row.per == hva.PER_CAVITY else ""
            ln.pieces.append(BomPiece(f"{r['designation'] or '?'} ({c['name']}{per})", qty,
                                      warn=qty == 0, ref=("instance", r["id"])))

    # Cable assemblies (§141): one line each — bought as one, with their ends and conductors.
    _cable_assemblies(acc, comps, "AND ci.harness_id = ?", (harness_id,))

    # Busbars delivered with this harness ("Also in harness BOM", §136).
    for r in db.fetchall("SELECT id, designation, component_id FROM component_instances WHERE bom_harness_id = ? "
                         "ORDER BY designation", (harness_id,)):
        c = comps[r["component_id"]]
        ln = acc.line("Busbars", c["pn"], c["name"], c["desc"])
        ln.quantity += 1
        ln.pieces.append(BomPiece(f"{r['designation'] or '?'} (delivered with this harness)", 1,
                                  ref=("instance", r["id"])))

    # Accessories: total per part, with the placed pieces nested.
    from app.database import accessory_queries as aq
    from app.models.accessory import KIND_SPAN, LABELS
    for p in aq.get_placements_for_harness(harness_id):
        c = comps.get(p.component_id, {"pn": "", "name": p.component_name, "desc": ""})
        qty, q_unit = aq.quantity(p)
        span = p.kind == KIND_SPAN
        ln = acc.line("Accessories", c["pn"], c["name"], LABELS.get(p.sub_type, ""),
                      unit if span else "pc")
        text = aq.path_text(p) + (f"  “{p.text}”" if p.text else "") + (
            f"  ({p.layers} layers)" if p.sub_type == "tape" and p.layers > 1 else "")
        if span and qty is None:
            ln.pieces.append(BomPiece(text + " — length unknown", None, warn=True, ref=("accessory", p.id)))
            _add_note(ln, "a piece without length")
            continue
        value = _in_unit(qty) if span and qty is not None else (qty or 1.0)
        ln.quantity = round(ln.quantity + value, 3)
        ln.pieces.append(BomPiece(text, value, ref=("accessory", p.id)))

    bom.lines = acc.lines()
    return bom


# ═══════════════════════════════════════════════════════════════════
# SECTION AND INFRASTRUCTURE BOM
# ═══════════════════════════════════════════════════════════════════

def _cable_assemblies(acc: _Lines, comps: dict, where: str, args: tuple) -> None:
    """Cable assemblies (§141): one line per assembly component, a piece per item with its length."""
    for r in db.fetchall(
        "SELECT ci.id, ci.designation, ci.component_id FROM component_instances ci "
        "JOIN components c ON c.id = ci.component_id "
        f"WHERE c.component_type = 'cable_assembly' {where} ORDER BY ci.designation", args):
        c = comps[r["component_id"]]
        ln = acc.line("Cable assemblies", c["pn"], c["name"], c["desc"])
        ln.quantity += 1
        length = _num(c["attrs"], "length_mm")
        ln.pieces.append(BomPiece(f"{r['designation'] or '?'}" + (f"  ({length:g} mm)" if length else ""), 1,
                                  ref=("instance", r["id"])))


def _device_assembly(acc: _Lines, comps: dict, r) -> None:
    """
    A device placed as a device assembly (§141): the assembly as a line, and its
    parts — the device, the fitted connectors, their terminals and seals — as
    order lines of their own, each piece saying which assembly it is for.
    """
    asm = comps.get(r["assembly_component_id"]) if r["assembly_component_id"] else None
    dev = comps[r["component_id"]]
    if asm is None:                  # fitted on the sheet, not in the library yet (§145)
        asm = {"pn": "", "name": f"{dev['name']} + fitted (not in the library)", "desc": ""}
    desig = r["designation"] or "?"
    ln = acc.line("Device assemblies", asm["pn"], asm["name"], asm["desc"])
    ln.quantity += 1
    ln.pieces.append(BomPiece(desig, 1, ref=("instance", r["id"])))
    for_text = f"for {desig} ({asm['name']})"
    v = item_values.of_item(r["id"])
    ln = acc.line("Device assembly parts", dev["pn"], dev["name"], dev["desc"],
                  value=v.value if v else "", rating=v.rating if v else "")
    ln.quantity += 1
    ln.pieces.append(BomPiece(f"{desig} — {for_text}", 1, ref=("instance", r["id"])))
    fitted = db.fetchall("SELECT id, designation, component_id FROM component_instances "
                         "WHERE parent_instance_id = ? AND part_role = 'fitted' ORDER BY designation", (r["id"],))
    for j in db.fetchall("SELECT id, designation, component_id FROM component_instances "
                         "WHERE parent_instance_id = ? AND part_role = 'joint' ORDER BY designation", (r["id"],)):
        c = comps[j["component_id"]]                    # a splice joining a lead to its extension
        ln = acc.line("Device assembly parts", c["pn"], c["name"], c["desc"])
        ln.quantity += 1
        ln.pieces.append(BomPiece(f"{j['designation'] or '?'} — {for_text}", 1, ref=("instance", j["id"])))
    for e in db.fetchall("SELECT id, wire_type_id, length_mm, wire_number FROM wire_connections "
                         "WHERE owner_instance_id = ? AND extension = 1 ORDER BY id", (r["id"],)):
        t = comps.get(e["wire_type_id"]) if e["wire_type_id"] else None      # a lead's extension (§145)
        ln = acc.line("Device assembly parts", t["pn"] if t else "", t["name"] if t else "(no wire type)",
                      t["desc"] if t else "")
        length = e["length_mm"]
        ln.quantity += 1
        ln.pieces.append(BomPiece(f"extension of a lead of {desig}"
                                  + (f"  ({length:g} mm)" if length is not None else "  (length not typed)")
                                  + f" — {for_text}", 1, warn=length is None or t is None))
        if length is None:
            _add_note(ln, "an extension whose length is not typed — Default, verify")
    for f in fitted:
        c = comps[f["component_id"]]
        ln = acc.line("Device assembly parts", c["pn"], c["name"], c["desc"])
        ln.quantity += 1
        ln.pieces.append(BomPiece(f"{f['designation'] or '?'} — {for_text}", 1, ref=("instance", f["id"])))
    if not fitted:
        return
    marks = ",".join("?" * len(fitted))
    seals: dict = {}
    for s_ in db.fetchall("SELECT group_id, min_wire_diameter_mm, max_wire_diameter_mm, seal_part_number "
                          "FROM terminal_group_seals ORDER BY min_wire_diameter_mm"):
        seals.setdefault(s_["group_id"], []).append((s_["min_wire_diameter_mm"], s_["max_wire_diameter_mm"],
                                                    s_["seal_part_number"]))
    ids = [f["id"] for f in fitted]
    for w in db.fetchall(                  # the cavities: leads, or their extensions, at either end (§145)
            f"SELECT wc.to_instance_id, wc.to_terminal_id, wc.wire_type_id, p.pin_number, p.terminal_group_id, "
            f"ci.designation FROM wire_connections wc JOIN pins p ON p.id = wc.to_pin_id "
            f"JOIN component_instances ci ON ci.id = wc.to_instance_id "
            f"WHERE wc.owner_instance_id = ? AND wc.to_instance_id IN ({marks}) "
            f"UNION ALL "
            f"SELECT wc.from_instance_id, wc.from_terminal_id, wc.wire_type_id, p.pin_number, p.terminal_group_id, "
            f"ci.designation FROM wire_connections wc JOIN pins p ON p.id = wc.from_pin_id "
            f"JOIN component_instances ci ON ci.id = wc.from_instance_id "
            f"WHERE wc.owner_instance_id = ? AND wc.from_instance_id IN ({marks})",
            (r["id"], *ids, r["id"], *ids)):
        where = f"{w['designation']}:{w['pin_number']} — {for_text}"
        t = comps.get(w["to_terminal_id"]) if w["to_terminal_id"] else None
        ln = acc.line("Device assembly parts", t["pn"] if t else "", t["name"] if t else "(no terminal)",
                      t["desc"] if t else "")
        ln.quantity += 1
        ln.pieces.append(BomPiece(where, 1, warn=t is None, ref=("instance", w["to_instance_id"])))
        if t is None:
            _add_note(ln, "a fitted cavity without a terminal")
        group_seals = seals.get(w["terminal_group_id"])
        od = _num(comps[w["wire_type_id"]]["attrs"], "outer_diameter_mm") if w["wire_type_id"] in comps else None
        if group_seals and od is not None:
            fit = next((pn for lo, hi, pn in group_seals if lo <= od <= hi), None)
            if fit:
                ln = acc.line("Device assembly parts", fit, "Seal")
                ln.quantity += 1
                ln.pieces.append(BomPiece(where, 1, ref=("instance", w["to_instance_id"])))


def _device_bom(title: str, where: str, args: tuple) -> Bom:
    comps = _components()
    values = item_values.by_item()
    acc = _Lines()
    for r in db.fetchall(
        "SELECT ci.id, ci.designation, ci.component_id, ci.assembly_component_id, vs.name AS section "
        "FROM component_instances ci "
        "JOIN components c ON c.id = ci.component_id LEFT JOIN vehicle_sections vs ON vs.id = ci.section_id "
        f"WHERE c.component_type IN ('device', 'busbar') AND ci.parent_instance_id IS NULL {where} "
        "ORDER BY ci.designation", args):
        c = comps[r["component_id"]]
        busbar = c["type"] == "busbar"
        fitted_here = db.fetchone("SELECT 1 FROM component_instances WHERE parent_instance_id = ? "
                                  "AND part_role = 'fitted' LIMIT 1", (r["id"],)) is not None
        if r["assembly_component_id"] or fitted_here:   # ordered as its parts, grouped under the assembly (§141, §145)
            _device_assembly(acc, comps, r)
            continue
        v = values.get(r["id"])
        ln = acc.line("Busbars" if busbar else "Devices", c["pn"], c["name"], c["desc"],
                      value=v.value if v else "", rating=v.rating if v else "")
        ln.quantity += 1
        ln.pieces.append(BomPiece(r["designation"] + (f"  ({r['section']})" if r["section"] else
                                                       "  (in no section)"), 1, warn=not r["section"],
                                    ref=("instance", r["id"])))
        if not r["section"]:
            _add_note(ln, f"a {'busbar' if busbar else 'device'} in no section")
    # Cable assemblies on their own (in no harness, §141).
    _cable_assemblies(acc, comps, "AND ci.harness_id IS NULL " + where, args)
    return Bom(title, acc.lines())


def device_assemblies() -> list[tuple[str, list[BomLine]]]:
    """
    Per device assembly in the project (§141): ("A1  DA-PUMP-KIT  (DH-0001)",
    the lines of what goes into it) — for the assembly sheet of the exports.
    """
    comps = _components()
    internal = {r["id"]: r["internal_part_number"] for r in db.fetchall(
        "SELECT id, internal_part_number FROM components")}
    out = []
    for r in db.fetchall("SELECT id, designation, component_id, assembly_component_id FROM component_instances ci "
                         "WHERE parent_instance_id IS NULL AND (assembly_component_id IS NOT NULL OR EXISTS ("
                         "SELECT 1 FROM component_instances f WHERE f.parent_instance_id = ci.id "
                         "AND f.part_role = 'fitted')) ORDER BY designation"):
        acc = _Lines()
        _device_assembly(acc, comps, r)
        asm = comps.get(r["assembly_component_id"]) or {
            "name": f"{comps[r['component_id']]['name']} + fitted (not in the library)"}
        ipn = internal.get(r["assembly_component_id"]) or ""
        title = f"{r['designation'] or '?'}  {asm['name']}" + (f"  ({ipn})" if ipn else "")
        out.append((title, [ln for ln in acc.lines() if ln.category == "Device assembly parts"]))
    return out


def section_bom(section_id: int) -> Bom:
    row = db.fetchone("SELECT name FROM vehicle_sections WHERE id = ?", (section_id,))
    return _device_bom(f"Section BOM — {row['name'] if row else '?'}", "AND ci.section_id = ?", (section_id,))


def _test_contacts(acc: _Lines, comps: dict, where: str, args: tuple) -> None:
    """Test contacts (§169): one line per library part, a piece per contact ("TP1.2 → A2-C1:7")."""
    from app.database.contacts import ROLE_CONTACT, where_on
    for r in db.fetchall(
            "SELECT ci.id, ci.designation, ci.component_id, ci.pin_terminal_id FROM component_instances ci "
            "JOIN components c ON c.id = ci.component_id WHERE c.component_type = 'test_contact' "
            f"AND ci.part_role = ? {where} ORDER BY ci.designation", (ROLE_CONTACT, *args)):
        c = comps[r["component_id"]]
        ln = acc.line("Test contacts", c["pn"], c["name"], c["desc"])
        ln.quantity += 1
        on = where_on(r["id"])
        ln.pieces.append(BomPiece((r["designation"] or "?") + (f" → {on}" if on else ""), 1,
                                  ref=("instance", r["id"])))
        t = comps.get(r["pin_terminal_id"]) if r["pin_terminal_id"] else None
        if t is not None:                         # the pin chosen for it (§176), counted as a terminal
            ln = acc.line("Terminals", t["pn"], t["name"], t["desc"])
            ln.quantity += 1
            ln.pieces.append(BomPiece(f"{r['designation'] or '?'} (test contact)", 1, ref=("instance", r["id"])))


def test_material_bom() -> Bom:
    """The test contacts in no harness (§169): what to take from storage for a bench test."""
    acc = _Lines()
    _test_contacts(acc, _components(), "AND ci.harness_id IS NULL", ())
    bom = Bom("Test material — test contacts in no harness")
    bom.lines = acc.lines()
    return bom


def infrastructure_bom() -> Bom:
    """All busbars and devices (§136), device assemblies and cable assemblies on their own (§141)."""
    return _device_bom("Infrastructure BOM — busbars and devices", "", ())


# ═══════════════════════════════════════════════════════════════════
# WIRE LIST
# ═══════════════════════════════════════════════════════════════════

@dataclass
class WireRow:
    wire_id: str
    net: str
    harness: str
    from_end: str
    to_end: str
    wire_type: str
    cross_section: float | None
    colour: str
    length_mm: float | None
    length_source: str          # "Segments" / "Manual" / "Default — verify" / why not
    jumper: bool
    capacity_a: float | None
    current_a: float | None
    voltage_drop_v: float | None
    cable: str = ""             # Phase 8
    conductor: str = ""         # Phase 8
    connection_id: int = 0
    sheet_id: int = 0
    segment_id: int = 0
    harness_id: int | None = None
    warn: bool = False


def wire_list(harness_id: int | None = None, only_without_harness: bool = False) -> list[WireRow]:
    """One row per physical wire (all, one harness's, or those in no harness)."""
    from app.database import harness_queries as hq
    from app.database import wire_type_queries as wtq
    from app.database.wires import physical_wire_rows
    from app.models.harness import LENGTH_DEFAULT, LENGTH_MANUAL, LENGTH_SEGMENTS
    from app.utils import wire_calc
    comps = _components()
    routes = hq.all_wire_routes()
    harnesses = {r["id"]: r["name"] for r in db.fetchall("SELECT id, name FROM harnesses")}
    ambient = wtq.get_ambient_temp_c()
    from app.database import cable_queries as cabq
    conductors = cabq.conductor_map()
    cables = {c.id: c for c in cabq.get_cables()}
    out = []
    owned = {r["id"] for r in db.fetchall("SELECT id FROM wire_connections WHERE owner_instance_id IS NOT NULL")}
    for w in physical_wire_rows(typed_only=False):
        if owned & set(w["connection_ids"]):
            continue                  # pre-wired (§141): part of its device / cable assembly, not cut
        hid = w["harness_id"]
        if only_without_harness and hid is not None:
            continue
        if harness_id is not None and hid != harness_id:
            continue
        conn = w["connection"]
        typed_id = next((c.wire_type_id for c in [conn] if c.wire_type_id), conn.wire_type_id)
        attrs = comps.get(typed_id, {}).get("attrs", {}) if typed_id else {}
        xs = _num(attrs, "cross_section_mm2")
        route = routes.get(conn.id)
        length = route.length_mm if route is not None else None
        source = {LENGTH_SEGMENTS: "Segments", LENGTH_MANUAL: "Manual",
                  LENGTH_DEFAULT: "Default — verify"}.get(route.length_source if route else "", "")
        if length is None:
            source = route.message if route is not None else ("not in a harness" if hid is None else "")
        capacity = (wire_calc.current_capacity_a(xs, ambient, float(attrs.get("temperature_rating_c") or 105.0))
                    if xs else None)
        current = conn.expected_current_a
        drop = (wire_calc.wire_voltage_drop_v(xs, length, current)
                if xs and length is not None and current else None)
        found = conductors.get(conn.id)
        cable = cables.get(found[0]) if found else None
        out.append(WireRow(
            cable=cable.label if cable else "",
            conductor=cabq.conductor_label(cable, found[1]) if cable and found else "",
            wire_id=w["label"], net=w["net_name"], harness=harnesses.get(hid, "") if hid else "",
            from_end=w["from_label"], to_end=w["to_label"], wire_type=w["wire_type"],
            cross_section=xs, colour=w.get("colour", ""), length_mm=length, length_source=source,
            jumper=bool(route and route.is_jumper), capacity_a=round(capacity, 1) if capacity else None,
            current_a=current, voltage_drop_v=round(drop, 3) if drop is not None else None,
            connection_id=conn.id, sheet_id=w["sheet_id"], segment_id=w["segment_id"], harness_id=hid,
            warn=length is None or not typed_id or (route is not None and route.needs_verify)
                 or (capacity is not None and current is not None and current > capacity)))
    return out


# ═══════════════════════════════════════════════════════════════════
# SEGMENT / BUNDLE REPORT
# ═══════════════════════════════════════════════════════════════════

@dataclass
class SegmentRow:
    label: str
    from_node: str
    to_node: str
    length_mm: float | None
    wires: list[str]
    segment_id: int = 0


def segment_report(harness_id: int) -> list[SegmentRow]:
    """Each segment as drawn and routed through (split segments: their parts)."""
    from app.database import harness_queries as hq
    from app.database.wires import ensure_wire_numbers, wire_label
    sheet_id = hq.harness_sheet_id(harness_id)
    if sheet_id is None:
        return []
    nodes = {n.id: n.display_name for n in hq.get_nodes(sheet_id)}
    through = hq.segment_wires(hq.compute_routes(harness_id))
    numbers = ensure_wire_numbers()
    rows = []
    for s in sorted(hq.get_leaf_segments(sheet_id), key=lambda s: s.label):
        wires = sorted(wire_label(numbers.get(c)) or "wire" for c in through.get(s.id, []))
        rows.append(SegmentRow(s.label, nodes.get(s.from_node_id, "?"), nodes.get(s.to_node_id, "?"),
                               s.length_mm, wires, s.id))
    return rows
