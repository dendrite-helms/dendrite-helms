# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — component seed library import / export.

A seed file is JSON holding reusable library content — components (with pins
and symbol dimensions), vehicle sections and harnesses — so a new project can
be populated in one step instead of re-entering test components by hand.
Used by both scripts/seed_db.py and the Database Editor's Library menu.

Format (version 1):
    {
      "_format_version": 1,
      "vehicle_sections": [{"name": ..., "order_index": 0}],
      "harnesses":        [{"name": ..., "description": ..., "order_index": 0}],
      "components": [{
          "name": ..., "component_type": ..., "sub_type": null,
          "manufacturer": ..., "part_number": ..., "description": ...,
          "internal_part_number": "",               # optional, unique (§140)
          "attributes": {...},                      # stored verbatim
          "pins":    [{"pin_number": "1", "pin_name": "A",
                       "gender": "female", "pin_type": "signal"}],   # busbars also: stud_size,
                                                                    # position_mm, purpose
          "symbols": [{"slot_index": 0, "slot_name": "", "width_mm": 12,
                       "height_mm": 8, "pin_coverage": ["1", "2"],
                       "dxf_data": ""}],             # optional
          "symbol_layout": "Compact",               # optional: its layout's name (§129)
          "mates_with": ["DT04-2P"],                # connectors, optional: Mates with by name (§137)
          "hv_assembly": {"based_on": "HVC-SERIES",   # HV connectors, optional (§131)
                          "rows": [{"role": "housing", "part_number": ..., "description": ...,
                                    "quantity": 1, "per": "connector", "step": 1, "note": "",
                                    "replaces": {"role": ..., "part_number": ...}}],   # optional
                          "hidden": [{"role": ..., "part_number": ...}]}
      }],
      "symbol_layouts": [{"symbol_type": "connector", "name": "Compact",   # optional
                          "is_default": false, "texts": {...}}]
    }

Symbol pin_coverage is stored by pin *number* in the file (pin ids are
project-local) and mapped back to ids on import.

Conflict strategy: skip. A component, section or harness whose name already
exists in the project is left untouched, so importing is idempotent. So is
a symbol layout of the same type and name. An imported layout marked default
becomes the project's default only while the project's own is an unchanged
Standard.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from app.database import component_queries as cq
from app.database.connection import db
from app.database import instance_queries as iq
from app.models.component import Component, ComponentPin, ComponentSymbol
from app.models.instance import HarnessData, VehicleSection

FORMAT_VERSION = 1

# Default library shipped with the project.
DEFAULT_SEED_PATH = Path(__file__).resolve().parents[2] / "seeds" / "components.json"


class SeedFormatError(ValueError):
    """The seed file is not valid seed JSON; nothing was imported."""


@dataclass
class SeedImportResult:
    components_added: list[str] = field(default_factory=list)
    components_skipped: list[str] = field(default_factory=list)
    sections_added: list[str] = field(default_factory=list)
    sections_skipped: list[str] = field(default_factory=list)
    harnesses_added: list[str] = field(default_factory=list)
    harnesses_skipped: list[str] = field(default_factory=list)
    layouts_added: list[str] = field(default_factory=list)
    layouts_skipped: list[str] = field(default_factory=list)
    # Imported without their internal part number: another component has it (§140).
    internal_pn_left_out: list[str] = field(default_factory=list)

    def summary(self) -> str:
        def line(label: str, added: list, skipped: list) -> str:
            return f"{label}: {len(added)} imported, {len(skipped)} skipped (already present)"
        return "\n".join([
            line("Components", self.components_added, self.components_skipped),
            line("Vehicle sections", self.sections_added, self.sections_skipped),
            line("Harnesses", self.harnesses_added, self.harnesses_skipped),
            line("Symbol layouts", self.layouts_added, self.layouts_skipped),
        ] + ([f"Internal part number left out (already used by another component): "
              f"{', '.join(self.internal_pn_left_out)}"] if self.internal_pn_left_out else []))


# ═══════════════════════════════════════════════════════════════════
# IMPORT
# ═══════════════════════════════════════════════════════════════════

def load_seed_file(path: Path) -> dict:
    """Read and validate a seed file. Raises SeedFormatError on any problem,
    before anything is written to the project."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise SeedFormatError(f"Cannot read seed file {path}: {e}") from e

    if not isinstance(data, dict):
        raise SeedFormatError("Seed file must be a JSON object.")
    version = data.get("_format_version")
    if version != FORMAT_VERSION:
        raise SeedFormatError(
            f"Unsupported seed format version {version!r} (expected {FORMAT_VERSION})."
        )
    for key in ("components", "vehicle_sections", "harnesses", "symbol_layouts"):
        if not isinstance(data.get(key, []), list):
            raise SeedFormatError(f"'{key}' must be a list.")
    from app.database.symbol_layouts import SYMBOL_TYPES
    for i, lay in enumerate(data.get("symbol_layouts", [])):
        if (not isinstance(lay, dict) or lay.get("symbol_type") not in SYMBOL_TYPES or not lay.get("name")
                or not isinstance(lay.get("texts", {}), dict)):
            raise SeedFormatError(f"Symbol layout #{i + 1} needs a known 'symbol_type', a 'name' "
                                  "and 'texts' as an object.")

    for i, c in enumerate(data.get("components", [])):
        if not isinstance(c, dict) or not c.get("name") or not c.get("component_type"):
            raise SeedFormatError(f"Component #{i + 1} needs a 'name' and 'component_type'.")
        for p in c.get("pins", []):
            if not isinstance(p, dict) or not str(p.get("pin_number", "")).strip():
                raise SeedFormatError(f"Component '{c['name']}' has a pin without 'pin_number'.")
    for key in ("vehicle_sections", "harnesses"):
        for i, entry in enumerate(data.get(key, [])):
            if not isinstance(entry, dict) or not entry.get("name"):
                raise SeedFormatError(f"{key} entry #{i + 1} needs a 'name'.")
    return data


def import_seed_file(path: Path = DEFAULT_SEED_PATH) -> SeedImportResult:
    """Import a seed file into the currently open project."""
    return import_seed_data(load_seed_file(path))


def import_seed_data(data: dict) -> SeedImportResult:
    result = SeedImportResult()

    existing_sections = {s.name for s in iq.get_all_vehicle_sections()}
    for s in data.get("vehicle_sections", []):
        if s["name"] in existing_sections:
            result.sections_skipped.append(s["name"])
            continue
        iq.create_vehicle_section(VehicleSection(
            name=s["name"], sort_order=int(s.get("order_index", 0)),
        ))
        existing_sections.add(s["name"])
        result.sections_added.append(s["name"])

    existing_harnesses = {h.name for h in iq.get_all_harnesses()}
    for h in data.get("harnesses", []):
        if h["name"] in existing_harnesses:
            result.harnesses_skipped.append(h["name"])
            continue
        iq.create_harness(HarnessData(
            name=h["name"], description=h.get("description") or "",
            sort_order=int(h.get("order_index", 0)),
        ))
        existing_harnesses.add(h["name"])
        result.harnesses_added.append(h["name"])

    _import_layouts(data.get("symbol_layouts", []), result)
    from app.database import drawn_symbols as dsy
    dsy.from_portable(data.get("drawn_symbols", []))          # those not there yet, by name (§163)
    drawn_choices: list[tuple[int, str]] = []

    hv_tables: list[tuple[int, dict]] = []
    mates: list[tuple[int, list]] = []
    for c in data.get("components", []):
        if cq.component_name_exists(c["name"]):
            result.components_skipped.append(c["name"])
            _add_missing_views(c)
            continue
        ipn = str(c.get("internal_part_number") or "").strip()
        if ipn and cq.internal_part_number_owner(ipn) is not None:
            c = {**c, "internal_part_number": ""}
            result.internal_pn_left_out.append(f"{c['name']} ({ipn})")
        cid = _import_component(c)
        if isinstance(c.get("mates_with"), list):
            mates.append((cid, c["mates_with"]))
        if c.get("symbol_layout"):
            _choose_layout(cid, c["component_type"], c["symbol_layout"])
        if c.get("drawn_symbol"):
            drawn_choices.append((cid, str(c["drawn_symbol"])))
        if isinstance(c.get("hv_assembly"), dict):
            hv_tables.append((cid, c["hv_assembly"]))
        result.components_added.append(c["name"])
    _import_hv_tables(hv_tables)
    _import_mates(mates)
    _resolve_parts(result.components_added)
    _choose_drawn_symbols(drawn_choices)

    return result


def dsy_all() -> list[dict]:
    from app.database import drawn_symbols as dsy
    return dsy.to_portable()


def _choose_drawn_symbols(choices: list[tuple[int, str]]) -> None:
    """Devices' drawn symbols (§163), by name — once their parts are resolved; one that does not fit keeps its box."""
    from app.database import drawn_symbols as dsy
    for cid, name in choices:
        sym = dsy.by_name(name)
        if sym is None:
            continue
        try:
            dsy.use(cid, sym.id, dsy.pin_map(cid))
        except dsy.SymbolRefused:
            pass


def _resolve_parts(names: list[str]) -> None:
    """Devices' and assemblies' parts (§141) refer to components by name in the file: now by id."""
    from app.models.device_parts import from_portable
    id_of = {c.name: c.id for c in cq.get_all_components()}
    for name in names:
        comp = cq.get_component(id_of[name]) if name in id_of else None
        if comp is None or comp.component_type not in ("device", "cable_assembly", "device_assembly"):
            continue
        comp.attributes = from_portable(comp.component_type, comp.attributes, id_of)
        cq.update_component(comp)


def _import_mates(mates: list[tuple[int, list]]) -> None:
    """Mates with lists (§137), by name: to components imported now or already in the project."""
    from app.database import matings as mq
    for cid, names in mates:
        for name in names:
            found = db.fetchone("SELECT id FROM components WHERE name = ?", (str(name),))
            if found is not None:
                try:
                    mq.add_mate(cid, found["id"])
                except ValueError:
                    pass                      # not a connector, or other pins: left out


def _import_hv_tables(tables: list[tuple[int, dict]]) -> None:
    """
    The imported HV connectors' Parts Assembly Tables (§131). Bases may come
    later in the file, so: bases and plain rows first, then the rows that
    replace a base row and the hidden ones (found by role and part number).
    """
    from dataclasses import fields

    from app.database import hv_assembly as hva
    known = {f.name for f in fields(hva.AssemblyRow)} - {"id", "component_id", "replaces_row_id"}

    def row_of(d: dict) -> hva.AssemblyRow:
        return hva.AssemblyRow(**{k: v for k, v in d.items() if k in known})

    def base_row(cid: int, ref: dict):
        base = hva.base_of(cid)
        return next((t.row for t in (hva.table(base) if base else [])
                     if t.row.role == ref.get("role") and t.row.part_number == (ref.get("part_number") or "")), None)

    for cid, t in tables:
        base = t.get("based_on")
        found = db.fetchone("SELECT id FROM components WHERE name = ?", (base,)) if base else None
        try:
            if found is not None:
                hva.set_base(cid, found["id"])
            for d in t.get("rows", []):
                if isinstance(d, dict) and not d.get("replaces"):
                    hva.add_row(cid, row_of(d))
        except (ValueError, TypeError):
            continue                          # not an HV connector, or a bad row: left out
    for cid, t in tables:
        for d in t.get("rows", []):
            if isinstance(d, dict) and isinstance(d.get("replaces"), dict):
                target = base_row(cid, d["replaces"])
                try:
                    if target is not None:
                        hva.replace_row(cid, target.id, row_of(d))
                    else:
                        hva.add_row(cid, row_of(d))
                except (ValueError, TypeError):
                    pass
        for ref in t.get("hidden", []):
            target = base_row(cid, ref) if isinstance(ref, dict) else None
            if target is not None:
                hva.hide_row(cid, target.id)


def _import_layouts(layouts: list[dict], result: SeedImportResult) -> None:
    from app.database import symbol_layouts as sl
    for lay in layouts:
        label = f"{sl.SYMBOL_TYPES[lay['symbol_type']][0]}: {lay['name']}"
        existing = {x.name.lower(): x for x in sl.get_layouts(lay["symbol_type"])}
        if lay["name"].lower() in existing:
            result.layouts_skipped.append(label)
            continue
        texts = {k: sl.TextStyle.from_dict(v) for k, v in lay.get("texts", {}).items() if isinstance(v, dict)}
        current = next((x for x in existing.values() if x.is_default), None)
        take_default = bool(lay.get("is_default")) and (
            current is None or (current.name == sl.STANDARD and not current.texts))
        sl.create_layout(lay["symbol_type"], lay["name"], texts, is_default=take_default)
        result.layouts_added.append(label)


def _choose_layout(component_id: int, component_type: str, name: str) -> None:
    """A newly imported component's layout, by name, when the project has one of its type."""
    from app.database import symbol_layouts as sl
    match = next((x for x in sl.get_layouts(sl.symbol_type_of(component_type))
                  if x.name.lower() == str(name).lower()), None)
    if match is not None:
        sl.set_component_layout(component_id, match.id)


def _add_missing_views(c: dict) -> None:
    """A part already in the library without views takes the file's (§163); its own are never replaced."""
    if not (c.get("views") or c.get("model")):
        return
    from app.database import part_views as pv
    row = db.fetchone("SELECT id FROM components WHERE name = ?", (c["name"],))
    if row is not None and not pv.has_views(row["id"]) and not pv.has_model(row["id"]):
        pv.from_portable(row["id"], c)


def _import_component(c: dict) -> int:
    comp = Component(
        name=c["name"],
        component_type=c["component_type"],
        sub_type=c.get("sub_type"),
        manufacturer=c.get("manufacturer") or "",
        part_number=c.get("part_number") or "",
        description=c.get("description") or "",
        internal_part_number=str(c.get("internal_part_number") or "").strip(),
        attributes=dict(c.get("attributes") or {}),
        pins=[
            ComponentPin(
                pin_number=str(p["pin_number"]),
                pin_name=p.get("pin_name") or "",
                gender=p.get("gender") or "unspecified",
                pin_type=p.get("pin_type") or "signal",
                x_offset_mm=float(p.get("x_offset_mm", 0.0)),
                y_offset_mm=float(p.get("y_offset_mm", 0.0)),
                stud_size=str(p.get("stud_size") or ""),
                position_mm=float(p["position_mm"]) if p.get("position_mm") is not None else None,
                purpose=str(p.get("purpose") or ""),
            )
            for p in c.get("pins", [])
        ],
    )
    cid = cq.create_component(comp)

    if c.get("views") or c.get("model"):              # its views and 3D model (§163)
        from app.database import part_views as pv
        pv.from_portable(cid, c)
    pin_ids = {p.pin_number: p.id for p in comp.pins}
    for s in c.get("symbols", []):
        cq.create_symbol(ComponentSymbol(
            component_id=cid,
            slot_index=int(s.get("slot_index", 0)),
            slot_name=s.get("slot_name") or "",
            dxf_data=s.get("dxf_data") or "",
            pin_coverage=[
                pin_ids[str(n)] for n in s.get("pin_coverage", []) if str(n) in pin_ids
            ],
            width_mm=float(s.get("width_mm", 10.0)),
            height_mm=float(s.get("height_mm", 10.0)),
        ))
    return cid


# ═══════════════════════════════════════════════════════════════════
# EXPORT
# ═══════════════════════════════════════════════════════════════════

def export_seed_data() -> dict:
    """Serialise the open project's library to seed-file form."""
    from dataclasses import asdict

    from app.database import hv_assembly as hva
    from app.database import symbol_layouts as sl
    layouts = sl.get_layouts()
    names = {x.id: x.name for x in layouts}
    chosen = {r["id"]: names[r["symbol_layout_id"]] for r in db.fetchall(
        "SELECT id, symbol_layout_id FROM components WHERE symbol_layout_id IS NOT NULL")
        if r["symbol_layout_id"] in names}
    components = []
    all_names = {c.id: c.name for c in cq.get_all_components()}
    for comp in cq.get_all_components():
        pins = cq.get_pins(comp.id)
        pin_numbers = {p.id: p.pin_number for p in pins}
        entry = {
            "name": comp.name,
            "component_type": comp.component_type,
            "sub_type": comp.sub_type,
            "manufacturer": comp.manufacturer,
            "part_number": comp.part_number,
            "description": comp.description,
            **({"internal_part_number": comp.internal_part_number} if comp.internal_part_number else {}),
            "attributes": comp.attributes,
            "pins": [
                {
                    "pin_number": p.pin_number, "pin_name": p.pin_name,
                    "gender": p.gender, "pin_type": p.pin_type,
                    **({"stud_size": p.stud_size} if p.stud_size else {}),
                    **({"position_mm": p.position_mm} if p.position_mm is not None else {}),
                    **({"purpose": p.purpose} if p.purpose else {}),
                }
                for p in pins
            ],
        }
        symbols = []
        for s in cq.get_symbols(comp.id):
            sym = {
                "slot_index": s.slot_index, "slot_name": s.slot_name,
                "width_mm": s.width_mm, "height_mm": s.height_mm,
                "pin_coverage": [pin_numbers[i] for i in s.pin_coverage if i in pin_numbers],
            }
            if s.dxf_data:
                sym["dxf_data"] = s.dxf_data
            symbols.append(sym)
        if symbols:
            entry["symbols"] = symbols
        if comp.component_type in ("connector", "device"):     # views and 3D model (§163)
            from app.database import part_views as pv
            entry.update(pv.to_portable(comp.id))
        if comp.component_type == "device":                     # its drawn symbol, by name (§163)
            from app.database import drawn_symbols as dsy
            sym = dsy.symbol_of(comp.id)
            if sym is not None:
                entry["drawn_symbol"] = sym.name
        if comp.id in chosen:
            entry["symbol_layout"] = chosen[comp.id]
        if hva.is_hv_connector(comp.component_type, comp.sub_type):
            entry["hv_assembly"] = _export_hv_table(comp.id)
        if comp.component_type in ("device", "cable_assembly", "device_assembly"):
            from app.models.device_parts import to_portable          # parts by name, not id (§141)
            entry["attributes"] = to_portable(comp.component_type, comp.attributes, all_names)
        mate_names = [r["name"] for r in db.fetchall(
            "SELECT name FROM components WHERE id IN (SELECT component_b FROM component_mates WHERE component_a = ? "
            "UNION SELECT component_a FROM component_mates WHERE component_b = ?) ORDER BY name",
            (comp.id, comp.id))]
        if mate_names:
            entry["mates_with"] = mate_names
        components.append(entry)

    return {
        "_format_version": FORMAT_VERSION,
        "vehicle_sections": [
            {"name": s.name, "order_index": s.sort_order}
            for s in iq.get_all_vehicle_sections()
        ],
        "harnesses": [
            {"name": h.name, "description": h.description, "order_index": h.sort_order}
            for h in iq.get_all_harnesses()
        ],
        "components": components,
        "drawn_symbols": dsy_all(),
        "symbol_layouts": [
            {"symbol_type": x.symbol_type, "name": x.name, "is_default": x.is_default,
             "texts": {k: asdict(v) for k, v in sorted(x.texts.items()) if not v.is_standard}}
            for x in layouts
        ],
    }


def _export_hv_table(component_id: int) -> dict:
    """An HV connector's base (by name), own rows and hidden base rows (by role and part number)."""
    from app.database import hv_assembly as hva
    base = hva.base_of(component_id)
    base_rows = {t.row.id: t.row for t in (hva.table(base, hidden_too=True) if base else [])}

    def ref(row_id: int | None) -> dict | None:
        r = base_rows.get(row_id) if row_id else None
        return {"role": r.role, "part_number": r.part_number} if r else None

    rows = []
    for r in hva.own_rows(component_id):
        d = {"role": r.role, "part_number": r.part_number, "description": r.description,
             "quantity": r.quantity, "per": r.per, "step": r.step, "note": r.note}
        if ref(r.replaces_row_id):
            d["replaces"] = ref(r.replaces_row_id)
        rows.append(d)
    base_name = db.fetchone("SELECT name FROM components WHERE id = ?", (base,)) if base else None
    return {"based_on": base_name["name"] if base_name else None, "rows": rows,
            "hidden": [x for x in (ref(i) for i in sorted(hva.hidden_rows(component_id))) if x]}


def export_to_seed_file(path: Path) -> int:
    """Write the open project's library to a seed file. Returns the number
    of components written."""
    path = Path(path)
    # <project>.json is the project's own snapshot, rewritten on every save —
    # an export there would be silently overwritten.
    if db.file_path and path.resolve() == db.file_path.resolve().with_suffix(".json"):
        raise ValueError(
            f"{path.name} is this project's save snapshot and would be "
            "overwritten on the next save — choose another file name."
        )
    data = export_seed_data()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return len(data["components"])
