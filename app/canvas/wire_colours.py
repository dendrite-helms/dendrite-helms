# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — wires drawn in their colour (design log §170).

View → Wire Colours (off to start with, remembered on this computer): a wire
whose wire type has a colour code (attributes "color" / "colour": BN, RD,
WH …, IEC 60757; two codes such as GNYE give the first) is drawn in that
colour with a thin dark edge, so white and yellow stay visible. Printing and
PDF follow the switch (they draw the same scenes).
"""

from __future__ import annotations

from PySide6.QtGui import QColor

SETTING = "wire_colours"

CODES: dict[str, str] = {
    "BK": "#1A1A1A", "BN": "#8B4513", "RD": "#E02020", "OG": "#FF8C00", "YE": "#F2D600", "GN": "#1E9E3A",
    "BU": "#1F5FD0", "VT": "#8A2BE2", "GY": "#8C8C8C", "WH": "#FFFFFF", "PK": "#FF6FB5", "TQ": "#20B2AA",
    "GD": "#D4AF37", "SR": "#C0C0C0",
}
WORDS = {"BLACK": "BK", "BROWN": "BN", "RED": "RD", "ORANGE": "OG", "YELLOW": "YE", "GREEN": "GN",
         "BLUE": "BU", "VIOLET": "VT", "PURPLE": "VT", "GREY": "GY", "GRAY": "GY", "WHITE": "WH", "PINK": "PK"}


def colour_of(code: str | None) -> QColor | None:
    """ "RD" / "red" / "GNYE" → its colour, else None."""
    text = (code or "").strip().upper()
    if not text:
        return None
    text = WORDS.get(text, text)
    hex_ = CODES.get(text[:2]) if len(text) >= 2 else None
    return QColor(hex_) if hex_ else None


def enabled() -> bool:
    from app.utils.settings import app_settings
    v = app_settings("Appearance").value(SETTING, False)
    return v in (True, "true", "1", 1)


def set_enabled(on: bool) -> None:
    from app.utils.settings import app_settings
    s = app_settings("Appearance")
    s.setValue(SETTING, bool(on))
    s.sync()


def apply(scene) -> None:
    """Give each wire of this logical sheet its colour (or none, with the switch off)."""
    from app.canvas.items.wire_item import WireItem
    from app.database.connection import db
    on = enabled()
    colours: dict[int, QColor | None] = {}
    if on:
        import json
        for r in db.fetchall("SELECT wc.id, c.attributes_json FROM wire_connections wc "
                             "JOIN components c ON c.id = wc.wire_type_id WHERE wc.wire_type_id IS NOT NULL"):
            try:
                attrs = json.loads(r["attributes_json"] or "{}")
            except ValueError:
                attrs = {}
            colours[r["id"]] = colour_of(attrs.get("color") or attrs.get("colour"))
    for it in scene.items():
        if isinstance(it, WireItem):
            it.set_colour(colours.get(it.segment.connection_id or 0) if on else None)
