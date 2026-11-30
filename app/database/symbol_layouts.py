# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — symbol layouts (design log §125, built in §129).

A symbol layout says where the texts of a symbol go: per text whether it is
shown, how far it is moved (mm, in the symbol's own frame), its size (a
factor of the standard size) and its alignment (which end of the text sits
at its anchor; "" = the standard one). Only the texts move; the symbol
itself is still generated.

A connector's or device's designation and name are placed from an anchor,
a point of the symbol's body (top / middle / bottom × left / centre /
right): dx is from the anchor to the text's aligned end, dy to its top. The
body's size varies (pin count, a resized box), so a text above a connector
stays above every connector. Without an anchor (the other texts, and
Standard) a text moves from its standard place.

Layouts are named and belong to a symbol type (connector, device, splice,
sheet port, net label). One per type is its default. A component can choose
another layout of its type (components.symbol_layout_id; NULL = the
default). Sheet ports and net labels always use their type's default.

"Standard" — every text unchanged — is what every project starts with, so a
project looks exactly as before until a layout is edited.
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import asdict, dataclass, field

from app.database.connection import db

STANDARD = "Standard"

# symbol type → (title, [(text key, title)])
SYMBOL_TYPES: dict[str, tuple[str, list[tuple[str, str]]]] = {
    "connector": ("Connector", [("designation", "Designation"), ("name", "Part number / name"),
                                ("pin_numbers", "Pin numbers")]),
    # Test contacts' own kind (§176): designation, and the pin chosen for it (when Show pin is ticked).
    "test_contact": ("Test contact", [("designation", "Designation"), ("name", "Pin")]),
    "device": ("Device", [("designation", "Designation"), ("value", "Value"), ("name", "Name")]),
    "splice": ("Splice", [("designation", "Designation")]),
    "sheet_port": ("Sheet port", [("net", "Net name"), ("far", "Zones / port name")]),
    "net_label": ("Net label", [("name", "Net name"), ("info", "Wire info")]),
}
ALIGNMENTS = ("", "left", "center", "right")     # "" = the text's standard alignment
# Points of the symbol's body a text can be placed from ("" = its standard place).
ANCHORS = ("", "top-left", "top", "top-right", "left", "center", "right",
           "bottom-left", "bottom", "bottom-right")
# The texts that take an anchor: those whose standard place depends on the body's size.
ANCHORED_TEXTS = {("connector", "designation"), ("connector", "name"),
                  ("device", "designation"), ("device", "value"), ("device", "name"),
                  ("test_contact", "designation"), ("test_contact", "name")}
SIZE_RANGE = (0.25, 4.0)
OFFSET_RANGE = 200.0                              # mm, either way


@dataclass
class TextStyle:
    shown: bool = True
    dx: float = 0.0           # mm, in the symbol's own frame (+x right, +y down)
    dy: float = 0.0
    size: float = 1.0         # factor of the standard size
    align: str = ""           # "", "left", "center", "right"
    anchor: str = ""          # "" = from its standard place; else a point of the body (ANCHORS)

    @property
    def is_standard(self) -> bool:
        return self == TextStyle()

    @staticmethod
    def from_dict(d: dict) -> "TextStyle":
        st = TextStyle(
            shown=bool(d.get("shown", True)),
            dx=float(d.get("dx", 0.0)), dy=float(d.get("dy", 0.0)),
            size=float(d.get("size", 1.0)), align=str(d.get("align", "") or ""),
            anchor=str(d.get("anchor", "") or ""),
        )
        st.size = min(max(st.size, SIZE_RANGE[0]), SIZE_RANGE[1])
        st.dx = min(max(st.dx, -OFFSET_RANGE), OFFSET_RANGE)
        st.dy = min(max(st.dy, -OFFSET_RANGE), OFFSET_RANGE)
        if st.align not in ALIGNMENTS:
            st.align = ""
        if st.anchor not in ANCHORS:
            st.anchor = ""
        return st


@dataclass
class SymbolLayout:
    id: int = 0
    symbol_type: str = ""
    name: str = STANDARD
    is_default: bool = False
    texts: dict[str, TextStyle] = field(default_factory=dict)

    def text(self, key: str) -> TextStyle:
        return self.texts.get(key) or TextStyle()


_STANDARD_LAYOUT = SymbolLayout()


def symbol_type_of(component_type: str | None) -> str:
    """The layout type a placed component draws with: connectors, test contacts (their own, §176), splices, else a box (device)."""
    if component_type == "test_contact":
        return "test_contact"
    if component_type == "connector":
        return "connector"
    if component_type == "splice":
        return "splice"
    return "device"


def _texts_json(texts: dict[str, TextStyle]) -> str:
    return json.dumps({k: asdict(v) for k, v in sorted(texts.items()) if not v.is_standard},
                      sort_keys=True)


def _from_row(r) -> SymbolLayout:
    raw = json.loads(r["texts"] or "{}")
    return SymbolLayout(id=r["id"], symbol_type=r["symbol_type"], name=r["name"],
                        is_default=bool(r["is_default"]),
                        texts={k: TextStyle.from_dict(v) for k, v in raw.items() if isinstance(v, dict)})


# ── Standard layouts (every project) ──────────────────────────────────────────

def seed_standard_layouts(conn: sqlite3.Connection) -> None:
    """
    Give every symbol type a "Standard" layout (the look before layouts
    existed) when it has none, and make sure each type has one default.
    Plain sqlite3: runs while the project file is being opened.
    """
    for symbol_type in SYMBOL_TYPES:
        if conn.execute("SELECT 1 FROM symbol_layouts WHERE symbol_type = ?", (symbol_type,)).fetchone() is None:
            conn.execute("INSERT INTO symbol_layouts (symbol_type, name, is_default, texts) "
                         "VALUES (?, ?, 1, '{}')", (symbol_type, STANDARD))
        elif conn.execute("SELECT 1 FROM symbol_layouts WHERE symbol_type = ? AND is_default = 1",
                          (symbol_type,)).fetchone() is None:
            conn.execute("UPDATE symbol_layouts SET is_default = 1 WHERE id = (SELECT MIN(id) FROM "
                         "symbol_layouts WHERE symbol_type = ?)", (symbol_type,))
    conn.commit()


# ── Cache (symbols are drawn often; layouts change rarely) ───────────────────

_cache: dict | None = None


def invalidate() -> None:
    global _cache
    _cache = None


def _loaded() -> dict:
    global _cache
    conn = db.conn
    if _cache is None or _cache["conn"] is not conn:
        layouts = {r["id"]: _from_row(r) for r in db.fetchall("SELECT * FROM symbol_layouts")}
        _cache = {
            "conn": conn,
            "by_id": layouts,
            "default": {lay.symbol_type: lay for lay in layouts.values() if lay.is_default},
            "component": {r["id"]: r["symbol_layout_id"] for r in db.fetchall(
                "SELECT id, symbol_layout_id FROM components WHERE symbol_layout_id IS NOT NULL")},
        }
    return _cache


def layout_for(symbol_type: str, component_id: int | None = None) -> SymbolLayout:
    """The layout a symbol is drawn with: its component's choice, else its type's default."""
    if not db.is_open:
        return _STANDARD_LAYOUT
    try:
        cache = _loaded()
    except sqlite3.Error:                 # an older file not migrated (should not happen)
        return _STANDARD_LAYOUT
    chosen = cache["by_id"].get(cache["component"].get(component_id)) if component_id else None
    if chosen is not None and chosen.symbol_type == symbol_type:
        return chosen
    return cache["default"].get(symbol_type) or _STANDARD_LAYOUT


# ── Reading ──────────────────────────────────────────────────────────────────

def get_layouts(symbol_type: str | None = None) -> list[SymbolLayout]:
    """By type (in SYMBOL_TYPES order), then the default first, then by name."""
    rows = db.fetchall("SELECT * FROM symbol_layouts" + (" WHERE symbol_type = ?" if symbol_type else ""),
                       (symbol_type,) if symbol_type else ())
    order = list(SYMBOL_TYPES)
    layouts = [_from_row(r) for r in rows]
    return sorted(layouts, key=lambda lay: (order.index(lay.symbol_type) if lay.symbol_type in order else 99,
                                            not lay.is_default, lay.name.lower()))


def get_layout(layout_id: int) -> SymbolLayout | None:
    r = db.fetchone("SELECT * FROM symbol_layouts WHERE id = ?", (layout_id,))
    return _from_row(r) if r else None


def users(layout_id: int) -> list[str]:
    """Names of the components that chose this layout."""
    return [r["name"] for r in db.fetchall(
        "SELECT name FROM components WHERE symbol_layout_id = ? ORDER BY name", (layout_id,))]


def component_layout_id(component_id: int) -> int | None:
    r = db.fetchone("SELECT symbol_layout_id FROM components WHERE id = ?", (component_id,))
    return r["symbol_layout_id"] if r else None


# ── Writing ──────────────────────────────────────────────────────────────────

def _check_name(symbol_type: str, name: str, exclude: int | None = None) -> str:
    name = name.strip()
    if not name:
        raise ValueError("A layout needs a name.")
    clash = db.fetchone("SELECT id FROM symbol_layouts WHERE symbol_type = ? AND lower(name) = lower(?)",
                        (symbol_type, name))
    if clash is not None and clash["id"] != exclude:
        title = SYMBOL_TYPES.get(symbol_type, (symbol_type, []))[0]
        raise ValueError(f"A {title.lower()} layout named '{name}' already exists.")
    return name


def create_layout(symbol_type: str, name: str, texts: dict[str, TextStyle] | None = None,
                  is_default: bool = False) -> int:
    if symbol_type not in SYMBOL_TYPES:
        raise ValueError(f"Unknown symbol type {symbol_type!r}.")
    name = _check_name(symbol_type, name)
    if is_default:
        db.execute("UPDATE symbol_layouts SET is_default = 0 WHERE symbol_type = ?", (symbol_type,))
    lid = db.lastrowid("INSERT INTO symbol_layouts (symbol_type, name, is_default, texts) VALUES (?, ?, ?, ?)",
                       (symbol_type, name, 1 if is_default else 0, _texts_json(texts or {})))
    db.commit()
    invalidate()
    return lid


def duplicate_layout(layout_id: int, name: str) -> int:
    src = get_layout(layout_id)
    if src is None:
        raise ValueError("That layout no longer exists.")
    return create_layout(src.symbol_type, name, dict(src.texts))


def rename_layout(layout_id: int, name: str) -> None:
    lay = get_layout(layout_id)
    if lay is None:
        raise ValueError("That layout no longer exists.")
    db.execute("UPDATE symbol_layouts SET name = ? WHERE id = ?",
               (_check_name(lay.symbol_type, name, exclude=layout_id), layout_id))
    db.commit()
    invalidate()


def save_texts(layout_id: int, texts: dict[str, TextStyle]) -> None:
    db.execute("UPDATE symbol_layouts SET texts = ? WHERE id = ?", (_texts_json(texts), layout_id))
    db.commit()
    invalidate()


def set_default(layout_id: int) -> None:
    lay = get_layout(layout_id)
    if lay is None:
        raise ValueError("That layout no longer exists.")
    db.execute("UPDATE symbol_layouts SET is_default = (id = ?) WHERE symbol_type = ?",
               (layout_id, lay.symbol_type))
    db.commit()
    invalidate()


def delete_layout(layout_id: int) -> None:
    """Not one a component uses, nor its type's last. A deleted default passes to Standard (or the first)."""
    lay = get_layout(layout_id)
    if lay is None:
        return
    used = users(layout_id)
    if used:
        more = f" and {len(used) - 3} more" if len(used) > 3 else ""
        raise ValueError(f"'{lay.name}' is used by {', '.join(used[:3])}{more}: "
                         "choose another layout for them first.")
    others = [o for o in get_layouts(lay.symbol_type) if o.id != layout_id]
    if not others:
        raise ValueError(f"'{lay.name}' is the last {SYMBOL_TYPES[lay.symbol_type][0].lower()} "
                         "layout: a type always keeps one.")
    db.execute("DELETE FROM symbol_layouts WHERE id = ?", (layout_id,))
    if lay.is_default:
        heir = next((o for o in others if o.name == STANDARD), others[0])
        db.execute("UPDATE symbol_layouts SET is_default = 1 WHERE id = ?", (heir.id,))
    db.commit()
    invalidate()


def set_component_layout(component_id: int, layout_id: int | None) -> None:
    """A component's choice: a layout of its own symbol type, or None for the type's default."""
    row = db.fetchone("SELECT component_type FROM components WHERE id = ?", (component_id,))
    if row is None:
        raise ValueError("That component no longer exists.")
    if layout_id is not None:
        lay = get_layout(layout_id)
        if lay is None or lay.symbol_type != symbol_type_of(row["component_type"]):
            raise ValueError("That layout is not for this kind of symbol.")
    db.execute("UPDATE components SET symbol_layout_id = ? WHERE id = ?", (layout_id, component_id))
    db.commit()
    invalidate()
