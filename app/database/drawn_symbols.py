# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — drawn symbols in the library (Phase 11e part 2, design log §163).

Symbols are library entries of their own, shared by many parts. A device
chooses one (components.drawn_symbol_id; NULL = the generated box) and may
say which of its pins sits on which symbol pin where the names differ
(attributes "symbol_pin_map": {symbol pin name: part pin number}). A device
whose pins or built-in connectors have no place on its symbol is drawn as
the box — never with a pin missing. No Qt here.

    all_symbols() / get(id) / by_name(name)
    create(name, data) / save(id, data) / rename / duplicate / delete
    users(id)                       the parts that chose it
    part_needs(component_id)        its pins, its cable pins, its built-in connector slots
    problems(component_id, symbol)  what the part misses on a symbol
    use(component_id, symbol_id, pin_map)   choose it (None: the box again)
    for_component(component_id)     the resolved symbol a placement draws, or None
    add_starter_set()               the symbols Dendrite comes with, those missing
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field

from app.database.connection import db
from app.models import symbol as sm


class SymbolRefused(Exception):
    """Not done; the message says why."""


@dataclass
class DrawnSymbol:
    id: int = 0
    name: str = ""
    description: str = ""
    data: dict = field(default_factory=sm.empty)


@dataclass
class PartNeeds:
    """What a device needs placed on its symbol."""
    pins: list[str] = field(default_factory=list)            # every pin number
    cable_pins: dict[str, str] = field(default_factory=dict)  # pin number → the cable that starts there ("W1")
    slots: list[str] = field(default_factory=list)           # its built-in connectors' slots
    slot_names: dict[str, str] = field(default_factory=dict)  # slot → the connector's name


def _row(r) -> DrawnSymbol:
    try:
        data = sm.clean(json.loads(r["data_json"]))
    except (ValueError, sm.SymbolError):
        data = sm.empty()
    return DrawnSymbol(r["id"], r["name"], r["description"] or "", data)


def all_symbols() -> list[DrawnSymbol]:
    return [_row(r) for r in db.fetchall("SELECT * FROM drawn_symbols ORDER BY name COLLATE NOCASE")]


def get(symbol_id: int | None) -> DrawnSymbol | None:
    if not symbol_id:
        return None
    r = db.fetchone("SELECT * FROM drawn_symbols WHERE id = ?", (symbol_id,))
    return _row(r) if r else None


def by_name(name: str) -> DrawnSymbol | None:
    r = db.fetchone("SELECT * FROM drawn_symbols WHERE lower(name) = lower(?)", ((name or "").strip(),))
    return _row(r) if r else None


def _free_name(name: str, own_id: int = 0) -> str:
    name = (name or "").strip()
    if not name:
        raise SymbolRefused("A symbol needs a name.")
    other = by_name(name)
    if other is not None and other.id != own_id:
        raise SymbolRefused(f'There is a symbol called "{other.name}" already.')
    return name


def create(name: str, data: dict | None = None, description: str = "") -> DrawnSymbol:
    name = _free_name(name)
    try:
        tidy = sm.clean(data or sm.empty())
    except sm.SymbolError as exc:
        raise SymbolRefused(str(exc)) from None
    new_id = db.lastrowid("INSERT INTO drawn_symbols (name, description, data_json) VALUES (?, ?, ?)",
                          (name, description.strip(), json.dumps(tidy, separators=(",", ":"))))
    return DrawnSymbol(new_id, name, description.strip(), tidy)


def save(symbol_id: int, data: dict, description: str | None = None) -> DrawnSymbol:
    """Store a symbol's drawing. Parts that no longer fit it show their box (see `misfits`)."""
    sym = get(symbol_id)
    if sym is None:
        raise SymbolRefused("That symbol is no longer in the library.")
    try:
        tidy = sm.clean(data)
    except sm.SymbolError as exc:
        raise SymbolRefused(str(exc)) from None
    db.execute("UPDATE drawn_symbols SET data_json = ?, description = ?, modified_at = datetime('now') WHERE id = ?",
               (json.dumps(tidy, separators=(",", ":")),
                sym.description if description is None else description.strip(), symbol_id))
    db.commit()
    return get(symbol_id) or sym


def rename(symbol_id: int, name: str) -> None:
    name = _free_name(name, symbol_id)
    db.execute("UPDATE drawn_symbols SET name = ? WHERE id = ?", (name, symbol_id))
    db.commit()


def duplicate(symbol_id: int, name: str) -> DrawnSymbol:
    sym = get(symbol_id)
    if sym is None:
        raise SymbolRefused("That symbol is no longer in the library.")
    return create(name, sym.data, sym.description)


def users(symbol_id: int) -> list[str]:
    return [r["name"] for r in db.fetchall(
        "SELECT name FROM components WHERE drawn_symbol_id = ? ORDER BY name COLLATE NOCASE", (symbol_id,))]


def delete(symbol_id: int) -> None:
    used = users(symbol_id)
    if used:
        raise SymbolRefused(f"The symbol is used by {len(used)} part{'s' if len(used) != 1 else ''} "
                            f"({', '.join(used[:5])}{', …' if len(used) > 5 else ''}): "
                            "give them another symbol or the box first.")
    db.execute("DELETE FROM drawn_symbols WHERE id = ?", (symbol_id,))
    db.commit()


# ── A symbol on a part ──────────────────────────────────────────────────────

def _component(component_id: int):
    return db.fetchone("SELECT id, name, component_type, attributes_json, drawn_symbol_id FROM components "
                       "WHERE id = ?", (component_id,))


def _attrs(row) -> dict:
    try:
        value = json.loads(row["attributes_json"] or "{}")
    except (TypeError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


def part_needs(component_id: int) -> PartNeeds:
    from app.models import device_parts as dp
    row = _component(component_id)
    needs = PartNeeds()
    if row is None:
        return needs
    needs.pins = [r["pin_number"] for r in db.fetchall(
        "SELECT pin_number FROM pins WHERE component_id = ? ORDER BY id", (component_id,))]
    parts = dp.device_parts(_attrs(row))
    names = {r["id"]: r["name"] for r in db.fetchall("SELECT id, name FROM components")}
    for b in parts.builtin:
        needs.slots.append(b.slot)
        needs.slot_names[b.slot] = names.get(b.connector_id or 0, "?")
    for c in parts.cables:
        for lead in c.leads:
            if lead.start_pin:
                needs.cable_pins[lead.start_pin] = c.slot
    return needs


def pin_map(component_id: int) -> dict[str, str]:
    row = _component(component_id)
    value = _attrs(row).get("symbol_pin_map") if row is not None else None
    return {str(k): str(v) for k, v in value.items()} if isinstance(value, dict) else {}


def problems(component_id: int, symbol: dict, mapping: dict[str, str] | None = None) -> list[str]:
    """What stops this part from using the symbol ([] = it fits)."""
    row = _component(component_id)
    if row is None:
        return ["No such part."]
    if row["component_type"] != "device":
        return ["Drawn symbols are for devices; connectors, splices and busbars keep their generated symbol."]
    needs = part_needs(component_id)
    return sm.check(symbol, needs.pins, needs.slots, pin_map(component_id) if mapping is None else mapping)


def use(component_id: int, symbol_id: int | None, mapping: dict[str, str] | None = None) -> None:
    """A device's symbol on logical sheets: a drawn one (it must fit), or None for the box."""
    row = _component(component_id)
    if row is None:
        raise SymbolRefused("No such part.")
    attrs = _attrs(row)
    if symbol_id is None:
        attrs.pop("symbol_pin_map", None)
    else:
        sym = get(symbol_id)
        if sym is None:
            raise SymbolRefused("That symbol is no longer in the library.")
        chosen = {str(k): str(v) for k, v in (mapping or {}).items() if str(v).strip()}
        found = problems(component_id, sym.data, chosen)
        if found:
            raise SymbolRefused(f'{row["name"]} cannot use "{sym.name}": ' + " ".join(found))
        if chosen:
            attrs["symbol_pin_map"] = chosen
        else:
            attrs.pop("symbol_pin_map", None)
    db.execute("UPDATE components SET drawn_symbol_id = ?, attributes_json = ?, modified_at = datetime('now') "
               "WHERE id = ?", (symbol_id, json.dumps(attrs), component_id))
    db.commit()


def symbol_of(component_id: int) -> DrawnSymbol | None:
    row = _component(component_id)
    return get(row["drawn_symbol_id"]) if row is not None else None


def for_component(component_id: int | None) -> dict | None:
    """The resolved symbol (models.symbol.resolved) a placement of this part draws; None = the box."""
    if not component_id or not db.is_open:
        return None
    row = db.fetchone("SELECT c.component_type, c.attributes_json, c.name, c.part_number, c.manufacturer, "
                      "s.data_json FROM components c "
                      "JOIN drawn_symbols s ON s.id = c.drawn_symbol_id WHERE c.id = ?", (component_id,))
    if row is None or row["component_type"] != "device":
        return None
    try:
        data = sm.clean(json.loads(row["data_json"]))
    except (ValueError, sm.SymbolError):
        return None
    needs = part_needs(component_id)
    out = sm.resolved(data, needs.pins, needs.slots, pin_map(component_id))
    if out is not None:                       # what its fields show, beside the designation
        values = {str(k).upper(): str(v) for k, v in _attrs(row).items() if isinstance(v, (str, int, float))}
        values.update({"COMPONENT": row["name"] or "", "PART_NUMBER": row["part_number"] or "",
                       "MANUFACTURER": row["manufacturer"] or ""})
        out["values"] = values
    return out


def misfits(symbol_id: int, data: dict | None = None) -> list[str]:
    """The parts using the symbol that do not fit it (as stored, or as `data`): they show their box."""
    sym = get(symbol_id)
    if sym is None:
        return []
    drawing = sym.data if data is None else data
    return [r["name"] for r in db.fetchall(
        "SELECT id, name FROM components WHERE drawn_symbol_id = ? ORDER BY name COLLATE NOCASE", (symbol_id,))
        if problems(r["id"], drawing)]


def box_like(component_id: int) -> dict:
    """
    A drawing to start from for this part (Draw…): a box like today's, its pins
    down the left edge on a 5 mm grid, its built-in connectors' spots down the
    right edge, the designation above — complete as it stands, to be changed.
    """
    import math
    needs = part_needs(component_id)
    counts = {}
    row = _component(component_id)
    if row is not None:
        from app.models import device_parts as dp
        for b in dp.device_parts(_attrs(row)).builtin:
            n = db.fetchone("SELECT COUNT(*) AS c FROM pins WHERE component_id = ?", (b.connector_id or 0,))
            counts[b.slot] = int(n["c"]) if n else 1
    pins = [{"name": number, "x": 0.0, "y": 5.0 + 5.0 * i, "dir": "left", "show": True}
            for i, number in enumerate(needs.pins)]
    spots, y = [], 0.0
    for slot in needs.slots:
        room = max(10.0, math.ceil((4.0 * counts.get(slot, 1) + 6.0) / 5.0) * 5.0)
        spots.append({"slot": slot, "x": 30.0, "y": y + room / 2, "facing": "right"})
        y += room
    height = max(10.0, 5.0 * (len(pins) + 1), y)
    return sm.clean({"shapes": [{"t": "rect", "p": [0, 0, 30, height], "fill": "body"},
                                {"t": "text", "p": [15, -3, ], "s": "{DESIGNATION}", "h": 3.0, "a": "center"}],
                     "pins": pins, "spots": spots})


# ── Portable form (Library → Export / Import Library) and the starter set ───

def to_portable() -> list[dict]:
    return [{"name": s.name, "description": s.description, "data": s.data} for s in all_symbols()]


def from_portable(entries: list) -> tuple[list[str], list[str]]:
    """Add the symbols not there yet (by name). Returns (added, skipped)."""
    added, skipped = [], []
    for e in entries or []:
        if not isinstance(e, dict) or not e.get("name"):
            continue
        if by_name(str(e["name"])) is not None:
            skipped.append(str(e["name"]))
            continue
        try:
            create(str(e["name"]), e.get("data") or sm.empty(), str(e.get("description") or ""))
        except SymbolRefused:
            continue
        added.append(str(e["name"]))
    return added, skipped


def add_starter_set() -> list[str]:
    """The symbols Dendrite comes with (IEC 60617 style, DIN 72552 numbers): those not there yet. Returns the added."""
    from app.database.starter_symbols import STARTER_SYMBOLS
    return from_portable([{"name": name, "description": text, "data": data}
                          for name, text, data in STARTER_SYMBOLS])[0]
