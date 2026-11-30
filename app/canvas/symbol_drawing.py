# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — drawing a drawn symbol with Qt (Phase 11e part 2, design log §163).

Shared by the sheets (PlacementItem), the symbol editor and the thumbnails:
`paint_shape` draws one shape of app/models/symbol.py, `paint_symbol` all of
them with the pins' dots and names, `symbol_image` a small picture.
Lines keep their width whatever the symbol's scale; texts scale with it.
"""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QFontMetricsF, QImage, QPainter, QPainterPath, QPen

from app.models import symbol as sm

_FONT_PX = 100                      # texts are laid out at this size and scaled to their height
PIN_DOT_MM = 0.9
PIN_NAME_MM = 2.0
_PIN_NAME_GAP = 0.7


def _font(bold: bool = False) -> QFont:
    f = QFont("Arial")
    f.setPixelSize(_FONT_PX)
    f.setBold(bold)
    return f


def shape_path(s: dict) -> QPainterPath:
    """The outline of a line, polyline, rectangle, circle or arc."""
    path = QPainterPath()
    t, p = s["t"], s["p"]
    if t == "line":
        path.moveTo(p[0], p[1])
        path.lineTo(p[2], p[3])
    elif t == "polyline":
        path.moveTo(p[0], p[1])
        for i in range(2, len(p) - 1, 2):
            path.lineTo(p[i], p[i + 1])
        if s.get("closed"):
            path.closeSubpath()
    elif t == "rect":
        path.addRect(QRectF(p[0], p[1], p[2], p[3]))
    elif t == "circle":
        path.addEllipse(QPointF(p[0], p[1]), p[2], p[2])
    elif t == "arc":
        cx, cy, r, a0, a1 = p
        span = (a1 - a0) % 360 or 360
        rect = QRectF(cx - r, cy - r, 2 * r, 2 * r)
        path.arcMoveTo(rect, -a0)               # Qt counts counter-clockwise
        path.arcTo(rect, -a0, -span)
    return path


def text_rect(s: dict, text: str | None = None) -> QRectF:
    """Where a text shape's text lies (its anchor: the left / middle / right of its vertical middle)."""
    text = s["s"] if text is None else text
    h = float(s.get("h", sm.DEFAULT_TEXT_MM))
    w = QFontMetricsF(_font()).horizontalAdvance(text) * h / _FONT_PX
    x, y = s["p"][0], s["p"][1]
    a = s.get("a", "left")
    left = x if a == "left" else x - w if a == "right" else x - w / 2
    return QRectF(left, y - h * 0.6, w, h * 1.2)


SQUEEZE_MIN = 0.6                   # a text too long for its width is squeezed to this, then cut (§164)


def fitted(text: str, h: float, max_width: float) -> tuple[str, float]:
    """A text for a width it must fit: (the text — cut with "…" if need be —, its horizontal squeeze 0.6 … 1)."""
    if max_width <= 0 or not text:
        return text, 1.0
    metrics = QFontMetricsF(_font())
    width = metrics.horizontalAdvance(text) * h / _FONT_PX
    if width <= max_width:
        return text, 1.0
    if width * SQUEEZE_MIN <= max_width:
        return text, max_width / width
    cut = text
    while len(cut) > 1 and metrics.horizontalAdvance(cut + "…") * h / _FONT_PX * SQUEEZE_MIN > max_width:
        cut = cut[:-1]
    return cut.rstrip() + "…", SQUEEZE_MIN


def paint_text(painter: QPainter, x: float, y: float, text: str, h: float, align: str, colour: QColor,
               bold: bool = False, max_width: float = 0.0) -> None:
    text, squeeze = fitted(text, h, max_width)
    k = h / _FONT_PX
    painter.save()
    painter.translate(x, y)
    painter.scale(k * squeeze, k)
    painter.setFont(_font(bold))
    painter.setPen(colour)
    A = Qt.AlignmentFlag
    big = 100000.0
    if align == "right":
        rect, flags = QRectF(-big, -_FONT_PX, big, 2 * _FONT_PX), A.AlignRight | A.AlignVCenter
    elif align == "center":
        rect, flags = QRectF(-big / 2, -_FONT_PX, big, 2 * _FONT_PX), A.AlignHCenter | A.AlignVCenter
    else:
        rect, flags = QRectF(0, -_FONT_PX, big, 2 * _FONT_PX), A.AlignLeft | A.AlignVCenter
    painter.drawText(rect, int(flags), text)
    painter.restore()


def paint_shape(painter: QPainter, s: dict, line: QColor, body: QColor, values: dict[str, str] | None = None,
                scale: float = 1.0, text_colour: QColor | None = None) -> None:
    """
    One shape, in the painter's coordinates times `scale` (the painter is not
    scaled: a line keeps its width). `values` fills a text's fields.
    """
    colour = QColor(s["c"]) if s.get("c") else line
    if s["t"] == "text":
        text = sm.fill_fields(s["s"], values) if values is not None else s["s"]
        paint_text(painter, s["p"][0] * scale, s["p"][1] * scale, text, float(s.get("h", sm.DEFAULT_TEXT_MM)) * scale,
                   s.get("a", "left"), QColor(s["c"]) if s.get("c") else (text_colour or line),
                   max_width=float(s.get("mw", 0.0)) * scale if values is not None else 0.0)
        return
    pen = QPen(colour, float(s.get("w", sm.DEFAULT_WIDTH_MM)))
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    fill = s.get("fill")
    painter.setBrush(QBrush(colour if fill == "solid" else body) if fill else Qt.BrushStyle.NoBrush)
    path = shape_path(s)
    if scale != 1.0:
        from PySide6.QtGui import QTransform
        path = QTransform.fromScale(scale, scale).map(path)
    painter.drawPath(path)


def pin_name_place(pin: dict, scale: float = 1.0) -> tuple[float, float, str]:
    """Where a pin's name goes: beside the line that leaves it, clear of the wire (x, y, alignment)."""
    x, y = pin["x"] * scale, pin["y"] * scale
    gap = _PIN_NAME_GAP + PIN_NAME_MM / 2
    d = pin.get("dir", "up")
    if d == "up":
        return x + _PIN_NAME_GAP, y + gap, "left"
    if d == "down":
        return x + _PIN_NAME_GAP, y - gap, "left"
    if d == "left":
        return x + _PIN_NAME_GAP, y - gap, "left"
    return x - _PIN_NAME_GAP, y - gap, "right"


def paint_pins(painter: QPainter, pins: list[dict], colour: QColor, scale: float = 1.0,
               names: bool = True, skip: set[str] | None = None) -> None:
    """The pins' dots (where wires attach) and, where shown, their names."""
    pen = QPen(colour, 0.2)
    for pin in pins:
        if skip and pin["name"] in skip:
            continue
        painter.setPen(pen)
        painter.setBrush(QBrush(QColor("#FFFFFF")))
        painter.drawEllipse(QPointF(pin["x"] * scale, pin["y"] * scale), PIN_DOT_MM / 2, PIN_DOT_MM / 2)
        if names and pin.get("show", True):
            x, y, align = pin_name_place(pin, scale)
            paint_text(painter, x, y, pin["name"], PIN_NAME_MM, align, colour)


def paint_symbol(painter: QPainter, symbol: dict, line: QColor, body: QColor, values: dict[str, str] | None = None,
                 scale: float = 1.0, text_colour: QColor | None = None, pin_colour: QColor | None = None) -> None:
    for s in symbol.get("shapes", []):
        paint_shape(painter, s, line, body, values, scale, text_colour)
    pins = symbol.get("pins", [])
    if isinstance(pins, dict):                       # a resolved symbol: by part pin number
        pins = list(pins.values())
    paint_pins(painter, pins, pin_colour or line, scale)


def flattened(shapes: list[dict]) -> list[list[float]]:
    """Shapes as plain polylines ([x, y, …] each) — a view's lines; texts are left out."""
    out: list[list[float]] = []
    for s in shapes:
        if s["t"] == "text":
            continue
        if s["t"] in ("line", "polyline") and not s.get("closed"):
            out.append([float(v) for v in s["p"]])
            continue
        from PySide6.QtGui import QTransform
        fine = 100.0                    # Qt flattens curves for pixels: do it 100 × larger, for mm
        for polygon in QTransform.fromScale(fine, fine).map(shape_path(s)).toSubpathPolygons():
            flat = [round(v / fine, 3) for i in range(polygon.count())
                    for v in (polygon.at(i).x(), polygon.at(i).y())]
            if len(flat) >= 4:
                out.append(flat)
    return out


def full_bounds(symbol: dict) -> QRectF:
    """The symbol's bounds with its texts as they are drawn."""
    left, top, right, bottom = sm.bounds(symbol)
    rect = QRectF(left, top, right - left, bottom - top)
    for s in symbol.get("shapes", []):
        if s["t"] == "text":
            rect = rect.united(text_rect(s))
    return rect.adjusted(-1, -1, 1, 1)


def symbol_image(symbol: dict, size: int = 160) -> QImage:
    """A white picture of a symbol, fitted."""
    img = QImage(size, size, QImage.Format.Format_ARGB32)
    img.fill(QColor("white"))
    rect = full_bounds(symbol)
    if rect.width() <= 0 or rect.height() <= 0:
        return img
    k = min((size - 16) / rect.width(), (size - 16) / rect.height(), 12.0)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.translate((size - rect.width() * k) / 2 - rect.left() * k, (size - rect.height() * k) / 2 - rect.top() * k)
    p.scale(k, k)
    paint_symbol(p, symbol, QColor("#1F2937"), QColor("#FFFFFF"))
    p.end()
    return img
