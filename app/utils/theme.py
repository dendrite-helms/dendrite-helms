# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — appearance styles (View → Appearance).

Two styles, switchable at any time (a user preference, not part of the
project):
  classic — the original look: blue component boxes, green net-label boxes,
            purple port arrows, orange selection, emoji icons in the trees;
  refined — calmer: slate ink on white, one blue accent for selection,
            net labels as plain text on the wire, slim outlined sheet ports,
            line icons in the trees, a lighter grid.
Colours that carry meaning (unset length amber, scale check green / red,
harness conflict magenta, HV orange, verify amber, the Device Tree
highlight) are the same in both.

Canvas items read the palette (PAL) when they paint, so a switch shows at
once on a redraw; the trees are rebuilt.
"""

from __future__ import annotations

from dataclasses import dataclass, fields

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QIcon, QPainter, QPainterPath, QPen, QPixmap

from app.utils.settings import app_settings

CLASSIC = "classic"
REFINED = "refined"
STYLES = {CLASSIC: "Classic", REFINED: "Refined"}
DEFAULT_STYLE = REFINED
_SECTION = "Appearance"


@dataclass
class Palette:
    # components and harness nodes
    comp_fill: QColor
    comp_fill_sel: QColor
    comp_border: QColor
    text: QColor
    subtext: QColor
    pin: QColor
    handle: QColor
    splice: QColor
    # wires
    wire: QColor
    wire_hover: QColor
    # selection (wires, components, nodes, segments, tables…)
    select: QColor
    # harness sheets
    segment: QColor
    breakout: QColor
    ref_border: QColor
    ref_fill: QColor
    # wiring tables
    table_grid: QColor
    table_head: QColor
    leader: QColor
    # sheet
    canvas_bg: QColor
    page_border: QColor
    grid_minor: QColor
    grid_major: QColor
    # net labels and sheet ports
    label_text: QColor
    label_type: QColor
    label_box: QColor        # classic only: box border / leader
    label_fill: QColor       # classic only
    label_fill_sel: QColor
    port_line: QColor
    port_fill: QColor
    port_fill_sel: QColor
    port_text: QColor
    port_net: QColor


def _p(**kw: str) -> Palette:
    return Palette(**{k: QColor(v) for k, v in kw.items()})


_PALETTES = {
    CLASSIC: _p(
        comp_fill="#F0F4FF", comp_fill_sel="#FFFDE0", comp_border="#2244AA",
        text="#000030", subtext="#333333", pin="#2244AA", handle="#2244AA", splice="#1A1A8C",
        wire="#1A1A8C", wire_hover="#0055FF", select="#FF6600",
        segment="#333333", breakout="#222222", ref_border="#777777", ref_fill="#F4F4F4",
        table_grid="#9AA6C8", table_head="#E4EAF8", leader="#6070A0",
        canvas_bg="#C8C8C8", page_border="#888888", grid_minor="#E0E0E0", grid_major="#C0C0C0",
        label_text="#006600", label_type="#1A1A8C", label_box="#009900",
        label_fill="#E8FFE8", label_fill_sel="#FFFFCC",
        port_line="#800080", port_fill="#F5E6FF", port_fill_sel="#FFDDFF",
        port_text="#800080", port_net="#800080",
    ),
    REFINED: _p(
        comp_fill="#FFFFFF", comp_fill_sel="#EEF4FF", comp_border="#475569",
        text="#0F172A", subtext="#64748B", pin="#475569", handle="#2563EB", splice="#334155",
        wire="#334155", wire_hover="#60A5FA", select="#2563EB",
        segment="#475569", breakout="#334155", ref_border="#94A3B8", ref_fill="#F8FAFC",
        table_grid="#CBD5E1", table_head="#F1F5F9", leader="#94A3B8",
        canvas_bg="#E2E5E9", page_border="#B8BEC6", grid_minor="#EEF0F3", grid_major="#DCE0E5",
        label_text="#0E6B5C", label_type="#64748B", label_box="#0E6B5C",
        label_fill="#FFFFFF", label_fill_sel="#DBEAFE",
        port_line="#475569", port_fill="#E5E7EB", port_fill_sel="#DBEAFE",
        port_text="#0F172A", port_net="#64748B",
    ),
}


def _read_style() -> str:
    value = str(app_settings(_SECTION).value("style", DEFAULT_STYLE) or DEFAULT_STYLE)
    return value if value in _PALETTES else DEFAULT_STYLE


_current = _read_style()
# The one palette object items read; its fields are swapped on a style change.
PAL = Palette(**{f.name: QColor(getattr(_PALETTES[_current], f.name)) for f in fields(Palette)})


def style() -> str:
    return _current


def refined() -> bool:
    return _current == REFINED


def set_style(name: str) -> None:
    """Switch style (stored as a preference); redraw / rebuild views afterwards."""
    global _current
    if name not in _PALETTES:
        raise ValueError(f"Unknown style {name!r}")
    _current = name
    app_settings(_SECTION).setValue("style", name)
    for f in fields(Palette):
        setattr(PAL, f.name, QColor(getattr(_PALETTES[name], f.name)))
    _icon_cache.clear()


# ═══════════════════════════════════════════════════════════════════
# TREE TEXT AND ICONS
# ═══════════════════════════════════════════════════════════════════

def tree_text(emoji: str, text: str) -> str:
    """Classic rows start with an emoji; refined rows are the text alone (the icon is drawn)."""
    return f"{emoji}  {text}" if _current == CLASSIC else text


def plus(text: str) -> str:
    """Button captions: '＋ New Sheet' in classic, 'New Sheet' in refined."""
    return f"＋ {text}" if _current == CLASSIC else text


_icon_cache: dict[tuple, QIcon] = {}


def tree_icon(kind: str, badge: QColor | None = None, ink: QColor | None = None) -> QIcon:
    """
    A small line icon for tree rows (refined only; classic returns an empty
    icon). badge: an optional status dot in the lower right corner. ink: a
    colour of its own (an HV connector's icon is orange, §131).
    kinds: folder, sheet, harness_sheet, section, harness, connector,
    splice, device, wire, wires, loom, terminal, unassigned, placement,
    locked.
    """
    if _current == CLASSIC:
        return QIcon()
    key = (kind, badge.name() if badge is not None else "", ink.name() if ink is not None else "")
    if key in _icon_cache:
        return _icon_cache[key]
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance()
    if ink is None:
        ink = (app.palette().color(app.palette().ColorRole.Text)   # type: ignore[union-attr]
               if app is not None else QColor("#334155"))
        ink = QColor(ink)
        ink.setAlpha(200)
    size = 32                       # drawn at 2x, shown at 16 px
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(size / 16, size / 16)
    pen = QPen(ink, 1.1)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    _draw_icon(p, kind, ink)
    if badge is not None:
        p.setPen(QPen(QColor("#FFFFFF"), 1.0))
        p.setBrush(badge)
        p.drawEllipse(QPointF(12.2, 12.2), 3.0, 3.0)
    p.end()
    icon = QIcon(pm)
    _icon_cache[key] = icon
    return icon


def _draw_lock(p: QPainter, cx: float, cy: float, k: float) -> None:
    """A lock in the icons' line style: a square body, a shackle above it, a keyhole dot."""
    body = QRectF(cx - 3 * k, cy - 1 * k, 6 * k, 4.6 * k)
    p.drawRoundedRect(body, 0.6 * k, 0.6 * k)
    shackle = QPainterPath(QPointF(cx - 1.8 * k, cy - 1 * k))
    shackle.lineTo(QPointF(cx - 1.8 * k, cy - 2.4 * k))
    shackle.cubicTo(QPointF(cx - 1.8 * k, cy - 4.6 * k), QPointF(cx + 1.8 * k, cy - 4.6 * k),
                    QPointF(cx + 1.8 * k, cy - 2.4 * k))
    shackle.lineTo(QPointF(cx + 1.8 * k, cy - 1 * k))
    p.drawPath(shackle)
    p.drawPoint(QPointF(cx, cy + 1.3 * k))


def _draw_icon(p: QPainter, kind: str, ink: QColor) -> None:
    if kind == "folder":
        path = QPainterPath(QPointF(2, 4.5))
        for x, y in ((6, 4.5), (7.5, 6), (14, 6), (14, 13), (2, 13)):
            path.lineTo(QPointF(x, y))
        path.closeSubpath()
        p.drawPath(path)
    elif kind == "locked":
        # a released, locked sheet (§165) — the lock alone: inside a sheet outline it was a blob at 16 px
        _draw_lock(p, 8, 8.5, 1.25)
    elif kind in ("sheet", "harness_sheet"):
        path = QPainterPath(QPointF(3.5, 2))
        for x, y in ((10, 2), (12.5, 4.5), (12.5, 14), (3.5, 14)):
            path.lineTo(QPointF(x, y))
        path.closeSubpath()
        p.drawPath(path)
        if kind == "sheet":
            for y in (7, 9.5, 12):
                p.drawLine(QPointF(5.5, y), QPointF(10.5, y))
        else:
            wave = QPainterPath(QPointF(5, 10))
            wave.cubicTo(QPointF(6.5, 6.5), QPointF(8.5, 13), QPointF(11, 8))
            p.drawPath(wave)
    elif kind == "section":
        p.drawRoundedRect(QRectF(2, 3, 12, 10), 1.5, 1.5)
        p.drawLine(QPointF(2, 6.5), QPointF(14, 6.5))
    elif kind == "harness":
        # a trunk branching in two
        p.drawLine(QPointF(2, 8), QPointF(8, 8))
        p.drawLine(QPointF(8, 8), QPointF(14, 4))
        p.drawLine(QPointF(8, 8), QPointF(14, 12))
        p.setBrush(ink)
        p.drawEllipse(QPointF(8, 8), 1.2, 1.2)
    elif kind == "connector":
        p.drawRoundedRect(QRectF(3, 3.5, 10, 9), 1.5, 1.5)
        p.setBrush(ink)
        for x in (6, 10):
            p.drawEllipse(QPointF(x, 8), 0.9, 0.9)
    elif kind == "splice":
        path = QPainterPath(QPointF(8, 3))
        for x, y in ((13, 8), (8, 13), (3, 8)):
            path.lineTo(QPointF(x, y))
        path.closeSubpath()
        p.drawPath(path)
    elif kind == "device":
        p.drawRect(QRectF(3, 3, 10, 10))
        for y in (6, 10):
            p.drawLine(QPointF(1, y), QPointF(3, y))
            p.drawLine(QPointF(13, y), QPointF(15, y))
    elif kind in ("wire", "wires"):
        wave = QPainterPath(QPointF(2, 10))
        wave.cubicTo(QPointF(5, 3), QPointF(10, 14), QPointF(14, 6))
        p.drawPath(wave)
        if kind == "wires":
            wave2 = QPainterPath(QPointF(2, 13))
            wave2.cubicTo(QPointF(5, 6), QPointF(10, 17), QPointF(14, 9))
            p.drawPath(wave2)
    elif kind == "loom":
        p.drawEllipse(QRectF(3, 4, 10, 8))
        for x in (6, 8, 10):
            p.drawLine(QPointF(x, 4.5), QPointF(x, 11.5))
    elif kind == "terminal":
        p.drawEllipse(QPointF(8, 8), 4.5, 4.5)
        p.drawLine(QPointF(8, 5), QPointF(8, 11))
        p.drawLine(QPointF(5, 8), QPointF(11, 8))
    elif kind == "unassigned":
        path = QPainterPath(QPointF(8, 2.5))
        path.lineTo(QPointF(14, 13))
        path.lineTo(QPointF(2, 13))
        path.closeSubpath()
        p.drawPath(path)
        p.drawLine(QPointF(8, 6.5), QPointF(8, 9.5))
        p.drawPoint(QPointF(8, 11.3))
    elif kind == "accessory":
        # a sleeve around a bundle
        p.drawRoundedRect(QRectF(2, 5.5, 12, 5), 2.2, 2.2)
        for x in (5, 8, 11):
            p.drawLine(QPointF(x, 5.5), QPointF(x, 10.5))
    elif kind == "placement":
        p.drawLine(QPointF(4, 3), QPointF(4, 10))
        p.drawLine(QPointF(4, 10), QPointF(12, 10))
        p.drawLine(QPointF(9.5, 7.5), QPointF(12, 10))
        p.drawLine(QPointF(9.5, 12.5), QPointF(12, 10))


def component_icon_kind(component_type: str) -> str:
    return {"connector": "connector", "splice": "splice", "wire": "wire",
            "terminal": "terminal"}.get(component_type, "device")


# ═══════════════════════════════════════════════════════════════════
# TEXT AT ANY SIZE IN MM
# ═══════════════════════════════════════════════════════════════════
# Scene units are mm and font pixel sizes are whole numbers, so a font set
# straight in mm can only be 2 or 3 mm tall. These draw at 100 px and scale
# down, so the refined annotations can use 1.6–2.2 mm text.

_BIG = 100


def mm_font(family: str = "Arial", bold: bool = False, italic: bool = False) -> QFont:
    f = QFont(family)
    f.setPixelSize(_BIG)
    if bold:
        f.setWeight(QFont.Weight.DemiBold)
    f.setItalic(italic)
    return f


def text_width_mm(font: QFont, size_mm: float, text: str) -> float:
    return QFontMetricsF(font).horizontalAdvance(text) * size_mm / _BIG


def draw_text_mm(painter: QPainter, rect: QRectF, flags, text: str, font: QFont, size_mm: float) -> None:
    k = size_mm / _BIG
    painter.save()
    painter.translate(rect.topLeft())
    painter.scale(k, k)
    painter.setFont(font)
    painter.drawText(QRectF(0, 0, rect.width() / k, rect.height() / k), flags, text)
    painter.restore()
