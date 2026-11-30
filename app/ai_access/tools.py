# SPDX-License-Identifier: AGPL-3.0-or-later
"""
The AI's read tools (Phase 10a, §149): plain functions that read the open
project and answer in the UI's words (item, instance, component — §127).
They run on the Qt GUI thread (server.py hands them over) and change
nothing: upkeep they trigger (wire numbers) is kept out of the undo history.

A refusal is a ToolRefusal with a readable reason; the server sends it to
the AI as the tool's error. Long lists come in pages: `offset` / `limit`,
and the answer says `total` and the `next_offset` while there is more.
"""

from __future__ import annotations

import re
from dataclasses import asdict
from typing import Any

from app.database.connection import db
from app.models.project import project

PAGE = 200          # rows per page unless the AI asks for fewer / more
PAGE_MAX = 1000


class ToolRefusal(Exception):
    """What the AI asked for cannot be answered; the message says why."""


# ── Helpers ─────────────────────────────────────────────────────────────────

def require_project() -> None:
    if not project.is_open:
        raise ToolRefusal("No project is open in Dendrite.")


def _natural(text: str) -> list:
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", text or "")]


def _page(rows: list, offset: int = 0, limit: int = PAGE, key: str = "rows") -> dict[str, Any]:
    offset = max(0, int(offset or 0))
    limit = max(1, min(PAGE_MAX, int(limit or PAGE)))
    out: dict[str, Any] = {"total": len(rows), key: rows[offset:offset + limit]}
    if offset + limit < len(rows):
        out["next_offset"] = offset + limit
    return out


def _sheet_kind(row) -> str:
    return "harness sheet" if row["sheet_type"] == "harness" else "logical sheet"


def _sheets() -> list[dict]:
    from app.database.sheet_numbers import sheet_numbers
    numbers = sheet_numbers()
    return [dict(s, number=numbers.get(s["id"], "")) for s in project.get_sheets()]


def _find_sheet(ref: str) -> dict:
    """A sheet by its name or its number ("3", "01_A1"), ignoring case."""
    want = (ref or "").strip().lower()
    sheets = _sheets()
    for s in sheets:
        if want in ((s["name"] or "").lower(), str(s["number"] or "").lower()):
            return s
    names = ", ".join(f'"{s["name"]}"' for s in sheets) or "none"
    raise ToolRefusal(f'No sheet "{ref}". Sheets: {names}.')


def _find_harness(ref: str) -> tuple[int, str]:
    from app.database.instance_queries import get_all_harnesses
    harnesses = get_all_harnesses()
    for h in harnesses:
        if h.name.lower() == (ref or "").strip().lower():
            return h.id, h.name
    names = ", ".join(f'"{h.name}"' for h in harnesses) or "none"
    raise ToolRefusal(f'No harness "{ref}". Harnesses: {names}.')


def _harness_names() -> dict[int, str]:
    from app.database.instance_queries import get_all_harnesses
    return {h.id: h.name for h in get_all_harnesses()}


def _section_names() -> dict[int, str]:
    from app.database.instance_queries import get_all_vehicle_sections
    return {s.id: s.name for s in get_all_vehicle_sections()}


def _designation(instance_id: int | None) -> str:
    if not instance_id:
        return ""
    r = db.fetchone("SELECT designation FROM component_instances WHERE id = ?", (instance_id,))
    return (r["designation"] or "?") if r else ""


def _find_item(designation: str) -> int:
    want = (designation or "").strip()
    row = db.fetchone("SELECT id FROM component_instances WHERE designation = ?", (want,)) or \
        db.fetchone("SELECT id FROM component_instances WHERE lower(designation) = lower(?)", (want,))
    if row is None:
        raise ToolRefusal(f'No item "{designation}" in this project (list_items finds them).')
    return row["id"]


def _drawn_on(instance_id: int) -> list[dict]:
    """Where the item is drawn: its instances on logical sheets and its nodes on harness sheets."""
    rows = db.fetchall(
        "SELECT s.name, s.sheet_type, p.is_main FROM placements p JOIN sheets s ON s.id = p.sheet_id "
        "WHERE p.instance_id = ? ORDER BY p.is_main DESC, p.id", (instance_id,))
    out = [{"sheet": r["name"], "kind": _sheet_kind(r), **({"main": True} if r["is_main"] else {})} for r in rows]
    out += [{"sheet": r["name"], "kind": "harness sheet"} for r in db.fetchall(
        "SELECT DISTINCT s.name FROM harness_nodes n JOIN sheets s ON s.id = n.sheet_id "
        "WHERE n.instance_id = ? ORDER BY s.name", (instance_id,))]
    return out


def _wire_labels() -> dict[int, str]:
    """wire connection id → its wire ID (W001…), as the UI shows it."""
    from app.database.undo import undo
    from app.database.wires import ensure_wire_numbers, wire_label
    with undo.background():                    # numbering missing wires is upkeep, not an edit
        numbers = ensure_wire_numbers()
    return {cid: wire_label(n) for cid, n in numbers.items() if wire_label(n)}


def _end(instance_id: int | None, pin_id: int | None) -> str:
    if instance_id is None or pin_id is None:
        return "(loose end)"
    r = db.fetchone("SELECT ci.designation, p.pin_number FROM component_instances ci, pins p "
                    "WHERE ci.id = ? AND p.id = ?", (instance_id, pin_id))
    return f"{r['designation'] or '?'}:{r['pin_number']}" if r else "?"


def _drop(d: dict, *keys: str) -> dict:
    return {k: v for k, v in d.items() if k not in keys}


# ── Project and view ────────────────────────────────────────────────────────

def _markups_of(sheet_id: int) -> dict[str, Any]:
    """A sheet's markups (§182) for Claude Code: the texts as notes, the shapes counted."""
    from app.database import markup_queries as mq
    found = mq.get_markups(sheet_id)
    if not found:
        return {}
    texts = [m.text for m in found if m.kind == "text"]
    shapes = [m.words for m in found if m.kind != "text"]
    return {"markups": {**({"notes": texts} if texts else {}), **({"shapes": shapes} if shapes else {}),
                        **({"hidden": True} if not mq.shown(sheet_id) else {})}}


def get_project() -> dict[str, Any]:
    require_project()
    from app.database.instance_queries import get_all_vehicle_sections
    from app.database.harness_queries import harness_sheet_id
    from app.database.migrations import SCHEMA_VERSION
    harnesses = _harness_names()
    sheets = [{"number": s["number"], "name": s["name"], "kind": _sheet_kind(s),
               "revision": (s.get("revision") or "").strip() or "draft",
               **({"harness": harnesses.get(s["harness_id"], "")} if s.get("harness_id") else {}),
               **_markups_of(s["id"])}
              for s in _sheets()]
    sheet_name = {s["id"]: s["name"] for s in project.get_sheets()}
    dirty = bool(project.is_dirty)              # before the upkeep below (wire numbers) can run
    from app.database.undo import undo
    from app.database.wires import ensure_wire_numbers
    with undo.background():
        wires = len(set(ensure_wire_numbers().values()))
    def count(sql: str) -> int:
        row = db.fetchone(sql)
        return row["n"] if row else 0
    counts = {
        "items": count("SELECT COUNT(*) AS n FROM component_instances"),
        "wires": wires,
        "nets": count("SELECT COUNT(DISTINCT name) AS n FROM nets"),
        "library components": count("SELECT COUNT(*) AS n FROM components"),
    }
    from app.database import title_block as tb
    return {
        "name": project.name,
        "title_block_fields": tb.project_fields(),      # shown on every sheet (§159)
        "file": str(project.path) if project.path else "",
        "unsaved_changes": dirty,
        "file_format_version": SCHEMA_VERSION,
        "sheets": sheets,
        "harnesses": [{"name": name, "harness_sheet": sheet_name.get(harness_sheet_id(hid) or 0, "")}
                      for hid, name in harnesses.items()],
        "vehicle_sections": [s.name for s in get_all_vehicle_sections()],
        "counts": counts,
    }


def get_view(window) -> dict[str, Any]:
    """The active sheet, the sheets open in tabs, and what the user has selected."""
    require_project()
    from app.canvas.items.markup_item import MarkupItem
    from app.canvas.items.placement_item import PlacementItem
    from app.canvas.items.wire_item import WireItem
    names = {s["id"]: s["name"] for s in project.get_sheets()}
    active = window._current_sheet_id
    out: dict[str, Any] = {
        "active_sheet": names.get(active or 0, ""),
        "open_sheets": [names[s] for s in window._views if s in names],
        "selection": [],
    }
    scene = window._scene
    if scene is None:
        return out
    labels = None
    for it in scene.selectedItems():
        if isinstance(it, PlacementItem):
            out["selection"].append({"kind": "item", "designation": it.placement_data.designation or "?"})
        elif isinstance(it, MarkupItem):
            out["selection"].append({"kind": "markup", "what": it.markup.words,
                                     **({"text": it.markup.text} if it.is_text else {})})
        elif isinstance(it, WireItem):
            labels = labels if labels is not None else _wire_labels()
            cid = it.segment.connection_id
            out["selection"].append({"kind": "wire", "wire_id": labels.get(cid or 0, ""),
                                     "net": it.segment.net_name if hasattr(it.segment, "net_name") else ""})
        else:
            kind = re.sub(r"(?<!^)(?=[A-Z])", " ", type(it).__name__.removesuffix("Item")).lower()
            out["selection"].append({"kind": kind})
    return out


# ── Items ───────────────────────────────────────────────────────────────────

def list_items(type: str = "", harness: str = "", text: str = "", offset: int = 0,
               limit: int = PAGE) -> dict[str, Any]:
    """Items (X1, A2, W3…): component, type, harness, vehicle section, the sheets they are drawn on."""
    require_project()
    harnesses, sections = _harness_names(), _section_names()
    hid = _find_harness(harness)[0] if harness else None
    rows = db.fetchall(
        "SELECT ci.id, ci.designation, ci.harness_id, ci.section_id AS vehicle_section_id, ci.parent_instance_id, "
        "c.name, c.component_type FROM component_instances ci JOIN components c ON c.id = ci.component_id")
    want_type, want = (type or "").strip().lower(), (text or "").strip().lower()
    from app.database import item_values
    values = item_values.by_item()
    sheets: dict[int, list[str]] = {}
    for r in db.fetchall("SELECT DISTINCT p.instance_id, s.name FROM placements p JOIN sheets s ON s.id = p.sheet_id"):
        sheets.setdefault(r["instance_id"], []).append(r["name"])
    out = []
    for r in rows:
        ctype = (r["component_type"] or "").replace("_", " ")
        if want_type and want_type not in (ctype, r["component_type"]):
            continue
        if hid is not None and r["harness_id"] != hid:
            continue
        if want and want not in (r["designation"] or "").lower() and want not in (r["name"] or "").lower():
            continue
        row: dict[str, Any] = {"designation": r["designation"] or "", "component": r["name"], "type": ctype}
        v = values.get(r["id"])
        if v is not None and v.value:
            row["value"] = v.value
        if v is not None and v.rating:
            row["rating"] = v.rating
        if r["harness_id"]:
            row["harness"] = harnesses.get(r["harness_id"], "")
        if r["vehicle_section_id"]:
            row["vehicle_section"] = sections.get(r["vehicle_section_id"], "")
        if r["parent_instance_id"]:
            row["part_of"] = _designation(r["parent_instance_id"])
        row["drawn_on"] = sheets.get(r["id"], [])
        out.append(row)
    out.sort(key=lambda d: _natural(d["designation"]))
    return _page(out, offset, limit, "items")


def get_item(designation: str) -> dict[str, Any]:
    """One item in full: component, pins with nets and wires, where it is drawn, its parts, mating, assembly."""
    require_project()
    from app.database import instance_queries as iq
    from app.database import matings as mq
    from app.database.component_queries import get_component
    from app.database.net_editing import pin_nets
    iid = _find_item(designation)
    inst = iq.get_instance(iid)
    if inst is None:
        raise ToolRefusal(f'No item "{designation}".')
    comp = get_component(inst.component_id)
    out: dict[str, Any] = {
        "designation": inst.designation,
        "component": inst.component_name,
        "type": (inst.component_type or "").replace("_", " "),
    }
    if comp is not None:
        out["part_number"] = comp.part_number
        if comp.internal_part_number:
            out["internal_part_number"] = comp.internal_part_number
        if comp.description:
            out["description"] = comp.description
    if inst.component_type == "test_contact" and inst.part_role == "contact":      # §176
        from app.database import contacts as tc
        on = tc.where_on(iid)
        out["sits_on"] = on or "no pin"
        pin, shown = tc.pin_of(iid)
        out["pin"] = tc.pin_words(pin) or "none"
        out["pin_shown"] = shown
    from app.database import item_values
    values = item_values.of_item(iid)
    if values is not None:                       # a device's value and rating (§175)
        for key, text, own in (("value", values.value, values.own_value),
                               ("rating", values.rating, values.own_rating)):
            if text:
                out[key] = text + ("" if own is None else "  (this item's own; the component's: "
                                   f"{(values.part_value if key == 'value' else values.part_rating) or 'none'})")
        if not values.show:
            out["value_shown"] = False
    if inst.harness_id:
        out["harness"] = _harness_names().get(inst.harness_id, "")
    if inst.vehicle_section_id:
        out["vehicle_section"] = _section_names().get(inst.vehicle_section_id, "")
    if inst.location_description:
        out["location"] = inst.location_description
    if inst.parent_instance_id:
        out["part_of"] = {"item": _designation(inst.parent_instance_id), "as": inst.part_role.replace("_", " ")}
    parts = db.fetchall("SELECT ci.designation, ci.part_role, c.name FROM component_instances ci "
                        "JOIN components c ON c.id = ci.component_id WHERE ci.parent_instance_id = ? "
                        "ORDER BY ci.part_slot", (iid,))
    if parts:
        out["parts"] = [{"designation": p["designation"], "role": (p["part_role"] or "").replace("_", " "),
                         "component": p["name"]} for p in parts]
    if inst.component_type == "device":
        if inst.assembly_component_id:
            asm = get_component(inst.assembly_component_id)
            out["device_assembly"] = asm.name if asm else ""
        elif any(p["part_role"] == "fitted" for p in parts):
            out["device_assembly"] = "connectors fitted on the sheet — not in the library"
    partner = mq.counterpart(iid)
    if partner:
        out["mated_with"] = _designation(partner)
    out["drawn_on"] = _drawn_on(iid)
    pins = []
    for p in pin_nets([iid]):
        row: dict[str, Any] = {"pin": p.pin_number}
        if p.pin_name:
            row["name"] = p.pin_name
        row["net"] = p.net_name
        row["wires"] = p.wires
        if p.through:                      # "X2:1" a mated pin (§137); "TP3.1" a test contact on it (§176)
            row["net_through_mated_pin" if ":" in p.through else "net_through_test_contact"] = p.through
        pins.append(row)
    out["pins"] = pins
    return out


# ── Nets ────────────────────────────────────────────────────────────────────

def _net_rows() -> dict[str, dict[str, Any]]:
    """Net name → its sheets, pins and wires (a net is one name on any sheet)."""
    labels = _wire_labels()
    sheet_name = {s["id"]: s["name"] for s in project.get_sheets()}
    nets: dict[str, dict[str, Any]] = {}
    for n in db.fetchall("SELECT id, name, sheet_id FROM nets ORDER BY name"):
        entry = nets.setdefault(n["name"], {"sheets": [], "pins": [], "wires": [], "ids": []})
        entry["ids"].append(n["id"])
        if n["sheet_id"] in sheet_name and sheet_name[n["sheet_id"]] not in entry["sheets"]:
            entry["sheets"].append(sheet_name[n["sheet_id"]])
    by_id = {i: name for name, e in nets.items() for i in e["ids"]}
    for wc in db.fetchall("SELECT id, net_id, from_instance_id, from_pin_id, to_instance_id, to_pin_id "
                          "FROM wire_connections WHERE net_id IS NOT NULL"):
        name = by_id.get(wc["net_id"])
        if name is None:
            continue
        e = nets[name]
        for iid, pid in ((wc["from_instance_id"], wc["from_pin_id"]), (wc["to_instance_id"], wc["to_pin_id"])):
            if iid is not None and pid is not None and (end := _end(iid, pid)) not in e["pins"]:
                e["pins"].append(end)
        if (lbl := labels.get(wc["id"])) and lbl not in e["wires"]:
            e["wires"].append(lbl)
    for e in nets.values():
        e["pins"].sort(key=_natural)
        e["wires"].sort(key=_natural)
    return nets


def list_nets(text: str = "", offset: int = 0, limit: int = PAGE) -> dict[str, Any]:
    require_project()
    want = (text or "").strip().lower()
    rows = [{"net": name, "sheets": e["sheets"], "pins": len(e["pins"]), "wires": len(e["wires"])}
            for name, e in _net_rows().items() if not want or want in name.lower()]
    rows.sort(key=lambda d: _natural(d["net"]))
    return _page(rows, offset, limit, "nets")


def get_net(name: str) -> dict[str, Any]:
    require_project()
    nets = _net_rows()
    want = (name or "").strip().removeprefix("Net ").strip()
    key = want if want in nets else next((k for k in nets if k.lower() == want.lower()), None)
    if key is None:
        raise ToolRefusal(f'No net "{name}" (list_nets finds them).')
    e = nets[key]
    return {"net": key, "sheets": e["sheets"], "pins": e["pins"], "wires": e["wires"]}


# ── Reports ─────────────────────────────────────────────────────────────────

def wire_list(harness: str = "", offset: int = 0, limit: int = PAGE) -> dict[str, Any]:
    """The Wire List (Project Navigator): one row per wire."""
    require_project()
    from app.database import report_queries as rq
    hid = _find_harness(harness)[0] if harness else None
    rows = [{k: v for k, v in asdict(r).items()
             if k not in ("connection_id", "sheet_id", "segment_id", "harness_id", "warn") and v not in ("", [])}
            for r in rq.wire_list(hid)]
    return _page(rows, offset, limit, "wires") | {"length_unit": "mm"}


def harness_segments(harness: str) -> dict[str, Any]:
    """A harness's segments with their typed lengths and the wires in each, and its accessories."""
    require_project()
    from app.database import accessory_queries as aq
    from app.database import report_queries as rq
    hid, name = _find_harness(harness)
    segments = [_drop(asdict(r), "segment_id") for r in rq.segment_report(hid)]
    for s in segments:
        if s["length_mm"] is None:
            s["length_mm"] = "not typed"
    return {"harness": name, "segments": segments,
            "accessories": [aq.tree_text(p) for p in aq.get_placements_for_harness(hid)]}


def _bom_dict(bom) -> dict[str, Any]:
    return {"title": bom.title, "lines": [
        {k: v for k, v in (_drop(asdict(ln), "pieces") | {"pieces": [p.text for p in ln.pieces]}).items()
         if v not in ("", None, [])}
        for ln in bom.lines]}


def bom(kind: str = "harness", name: str = "") -> dict[str, Any]:
    """A bill of materials as in the Project Navigator: a harness's, a vehicle section's, or Infrastructure."""
    require_project()
    from app.database import report_queries as rq
    k = (kind or "harness").strip().lower()
    if k == "harness":
        if not name:
            raise ToolRefusal("Which harness? Give its name (get_project lists them).")
        return _bom_dict(rq.harness_bom(_find_harness(name)[0]))
    if k in ("section", "vehicle section", "vehicle_section"):
        from app.database.instance_queries import get_all_vehicle_sections
        sec = next((s for s in get_all_vehicle_sections() if s.name.lower() == (name or "").strip().lower()), None)
        if sec is None:
            raise ToolRefusal(f'No vehicle section "{name}". Sections: '
                              + ", ".join(f'"{s.name}"' for s in get_all_vehicle_sections()) + ".")
        return _bom_dict(rq.section_bom(sec.id))
    if k == "infrastructure":
        return _bom_dict(rq.infrastructure_bom())
    if k in ("test", "test material", "test_material"):
        return _bom_dict(rq.test_material_bom())
    raise ToolRefusal('kind is "harness", "section", "infrastructure" or "test material".')


MANUFACTURING_SHEETS = ("pin_table", "connections", "unconnected_pins", "unassigned", "design_rules")


def manufacturing(harness: str, sheet: str = "pin_table", offset: int = 0, limit: int = PAGE) -> dict[str, Any]:
    """One sheet of a harness's Manufacturing workbook."""
    require_project()
    from app.database import manufacturing_queries as mq
    hid, name = _find_harness(harness)
    which = (sheet or "pin_table").strip().lower().replace(" ", "_")
    if which not in MANUFACTURING_SHEETS:
        raise ToolRefusal("sheet is one of: " + ", ".join(MANUFACTURING_SHEETS) + ".")
    rows = [{k: v for k, v in asdict(r).items() if v not in ("", None, [], False)}
            for r in getattr(mq, which)(hid)]
    return {"harness": name, "sheet": which} | _page(rows, offset, limit)


def run_drc(sheet: str = "") -> dict[str, Any]:
    """The design rule check of one sheet, or of every sheet."""
    require_project()
    from app.database.net_queries import run_basic_drc
    sheets = [_find_sheet(sheet)] if sheet else _sheets()
    findings = []
    for s in sheets:
        for v in run_basic_drc(s["id"]):
            findings.append({"sheet": s["name"], "severity": v.severity, "rule": v.rule, "message": v.message})
    order = {"error": 0, "warning": 1}
    findings.sort(key=lambda f: (order.get(f["severity"], 2), f["sheet"], f["rule"]))
    return {"checked": [s["name"] for s in sheets],
            "errors": sum(f["severity"] == "error" for f in findings),
            "warnings": sum(f["severity"] == "warning" for f in findings),
            "findings": findings}


# ── Library ─────────────────────────────────────────────────────────────────

def search_library(text: str = "", type: str = "", offset: int = 0, limit: int = PAGE) -> dict[str, Any]:
    """Library components by name, part number, manufacturer or description, and by type."""
    require_project()
    from app.database.component_queries import get_all_components
    want, want_type = (text or "").strip().lower(), (type or "").strip().lower().replace(" ", "_")
    rows = []
    for c in get_all_components(want_type or None):
        hay = " ".join((c.name, c.part_number, c.manufacturer, c.description, c.internal_part_number)).lower()
        if want and want not in hay:
            continue
        rows.append({k: v for k, v in {
            "name": c.name, "type": c.component_type.replace("_", " "), "part_number": c.part_number,
            "internal_part_number": c.internal_part_number, "manufacturer": c.manufacturer,
            "description": c.description}.items() if v})
    return _page(rows, offset, limit, "components")


def _find_component(name: str):
    from app.database.component_queries import get_all_components, get_component
    want = (name or "").strip().lower()
    for c in get_all_components():
        if want in (c.name.lower(), (c.part_number or "").lower()):
            return get_component(c.id)
    raise ToolRefusal(f'No component "{name}" in the library (search_library finds them).')


def get_component(name: str) -> dict[str, Any]:
    """A library component in full: pins, Mates with list, terminal groups, device parts and assemblies."""
    require_project()
    from app.database import component_queries as cq
    from app.database.matings import mates_of
    from app.models import device_parts as dp
    comp = _find_component(name)
    if comp is None:
        raise ToolRefusal(f'No component "{name}".')
    names = {c.id: c.name for c in cq.get_all_components()}
    groups = {g.id: g for g in cq.get_all_terminal_groups()}
    out: dict[str, Any] = {k: v for k, v in {
        "name": comp.name, "type": comp.component_type.replace("_", " "), "part_number": comp.part_number,
        "internal_part_number": comp.internal_part_number, "manufacturer": comp.manufacturer,
        "description": comp.description,
        "datasheet": str(comp.attributes.get("datasheet", "") or "")}.items() if v}
    if comp.component_type == "device":                 # §175
        from app.database.item_values import part_values
        value, rating = part_values(comp.attributes)
        out.update({k: v for k, v in (("value", value), ("rating", rating)) if v})
    pins = []
    used_groups: list[int] = []
    for p in comp.pins:
        row: dict[str, Any] = {"pin": p.pin_number}
        for key, val in (("name", p.pin_name), ("gender", p.gender if p.gender != "unspecified" else ""),
                         ("type", p.pin_type), ("stud_size", p.stud_size), ("purpose", p.purpose)):
            if val:
                row[key] = val
        if p.position_mm is not None:
            row["position_mm"] = p.position_mm
        if p.terminal_group_id:
            g = groups.get(p.terminal_group_id)
            row["terminal_group"] = g.name if g else ""
            if p.terminal_group_id not in used_groups:
                used_groups.append(p.terminal_group_id)
        pins.append(row)
    out["pins"] = pins
    mates = [names.get(m, "?") for m in mates_of(comp.id)]
    if mates:
        out["mates_with"] = mates
    if used_groups:
        out["terminal_groups"] = []
        for gid in used_groups:
            g = cq.get_terminal_group(gid)
            if g is None:
                continue
            out["terminal_groups"].append({k: v for k, v in {
                "name": g.name, "description": g.description, "cavity_plug": g.cavity_plug_part_num,
                "terminals": [{"terminal": names.get(e.terminal_component_id, "?"),
                               "mm2": [e.min_cross_section_mm2, e.max_cross_section_mm2]} for e in g.entries],
                "seals": [{"seal": s.seal_part_number,
                           "wire_diameter_mm": [s.min_wire_diameter_mm, s.max_wire_diameter_mm]}
                          for s in g.seals]}.items() if v})
    if comp.component_type == "device":
        parts = dp.device_parts(comp.attributes)
        if parts.builtin or parts.cables:
            out["built_in_connectors"] = [{"slot": b.slot, "connector": names.get(b.connector_id or 0, "?")}
                                          for b in parts.builtin]
            out["attached_cables"] = [{
                "slot": c.slot, "cable": names.get(c.cable_id or 0, "?"), "length_mm": c.length_mm,
                "end_connector": f"{c.end_slot} {names.get(c.end_connector_id, '?')}" if c.end_connector_id
                else "flying leads",
                "leads": [{"conductor": ld.no, "from_pin": ld.start_pin, "to_cavity": ld.end_pin or "(loose)"}
                          for ld in c.leads]} for c in parts.cables]
        assemblies = [c.name for c in cq.get_all_components(dp.CTYPE_DEVICE_ASSEMBLY)
                      if dp.device_assembly(c.attributes).device_id == comp.id]
        if assemblies:
            out["device_assemblies"] = assemblies
    elif comp.component_type == dp.CTYPE_DEVICE_ASSEMBLY:
        da = dp.device_assembly(comp.attributes)
        out["device"] = names.get(da.device_id or 0, "?")
        out["fitted_connectors"] = [{
            "slot": f.slot, "connector": names.get(f.connector_id or 0, "?"), "on_cable": f.cable_slot,
            "conductor_to_cavity": {str(k): v for k, v in sorted(f.cavities.items())},
            **({"extensions": {str(k): {"wire_type": names.get(e.wire_type_id or 0, ""), "length_mm": e.length_mm}
                               for k, e in f.extensions.items()}} if f.extensions else {})}
            for f in da.fitted]
    if comp.component_type in ("connector", "device"):          # views from its STEP model (§163)
        from app.database import part_views as pv
        found = pv.views(comp.id)
        out["views"] = [{"name": v.label, "size_mm": [round(v.w, 1), round(v.h, 1)], "from": v.source}
                        for v in found] or "none (import_views from its STEP model)"
        out["model_3d"] = pv.has_model(comp.id)
    if comp.component_type == "device":                         # its drawn symbol (§163)
        from app.database import drawn_symbols as ds
        sym = ds.symbol_of(comp.id)
        out["symbol"] = sym.name if sym is not None else "box"
        if sym is not None:
            found = ds.problems(comp.id, sym.data)
            if found:
                out["symbol_problems"] = found
    return out


def get_symbol(name: str = "") -> list:
    """
    A drawn symbol (§163): its data and a picture of it; without a name, the
    library's symbols with their pins and users. On the GUI thread (painting).
    """
    from mcp.server.mcpserver.utilities.types import Image
    from PySide6.QtCore import QBuffer, QIODevice

    from app.canvas.symbol_drawing import symbol_image
    from app.database import drawn_symbols as ds
    from app.models import symbol as sm
    require_project()
    if not (name or "").strip():
        return [{"symbols": [{"name": s.name, "description": s.description,
                              "pins": [p["name"] for p in s.data["pins"]],
                              "connector_spots": [sp["slot"] for sp in s.data["spots"]],
                              "used_by": ds.users(s.id)} for s in ds.all_symbols()]}]
    sym = ds.by_name(name)
    if sym is None:
        raise ToolRefusal(f'No symbol "{name}" (get_symbol without a name lists them).')
    left, top, right, bottom = sm.bounds(sym.data)
    img = symbol_image(sym.data, 420)
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "PNG")  # type: ignore[call-overload]
    return [{"name": sym.name, "description": sym.description, "size_mm": [right - left, bottom - top],
             "fields": sorted(sm.fields_in(sym.data)), "used_by": ds.users(sym.id),
             "shapes": sym.data["shapes"], "pins": sym.data["pins"], "connector_spots": sym.data["spots"]},
            Image(data=bytes(buf.data().data()), format="png")]


def step_view_pictures(result: dict) -> list:
    """
    The six pictures of a STEP model (step_views): a text with what to do and
    each picture as an image, numbered 1 … 6 as import_views takes them.
    On the GUI thread (painting).
    """
    from mcp.server.mcpserver.utilities.types import Image
    from PySide6.QtCore import QBuffer, QIODevice

    from app.canvas.view_drawing import view_image
    from app.cad import view_geometry as vg
    from app.database import part_views as pv
    raws = pv.raw_views(result)
    size = result.get("size") or []
    text = {
        "file": result.get("file", ""),
        "model_size_mm": [round(v, 1) for v in size],
        "pictures": "Six pictures follow, the model drawn flat from six directions (visible lines only). "
                    "Look at them and name the ones the part needs in import_views: a connector needs its top "
                    "(seen from above, the side a harness drawing shows, the cable leaving at one end) and its "
                    "pin side (the mating face with the cavities); a device its top. Cable side (the rear, "
                    "where the wires enter — seal holes, often numbered), bottom and left / right are optional. "
                    "turn (0/90/180/270, clockwise) so the top view lies with the cable end left or right, "
                    "mirror only when a picture is the mirror image of what the datasheet shows.",
    }
    out: list = [text]
    for i, key in enumerate(vg.DIRECTION_KEYS, 1):
        raw = raws.get(key)
        if raw is None:
            continue
        left, top, right, bottom = vg.bounds(raw.lines)
        lines = vg.shifted(raw.lines, -left, -top)
        img = view_image(lines, right - left, bottom - top, 360, f"Picture {i}  ({right - left:.1f} × {bottom - top:.1f} mm)")
        buf = QBuffer()
        buf.open(QIODevice.OpenModeFlag.WriteOnly)
        img.save(buf, "PNG")  # type: ignore[call-overload]
        out.append(Image(data=bytes(buf.data().data()), format="png"))
    return out
