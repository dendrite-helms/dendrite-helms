# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — a markup on the sheet (design log §182).

A line, arrow, rectangle, circle / oval or text, drawn in mm on top of
everything else. The item's position is the markup's first point (x1, y1):
lines and arrows run to the second point, rectangles and circles fill the
box between the two, a text has its top left there and is turned by its
angle. Only the outline is clickable (a box around a connector does not
hide the connector from clicks), a text all over.

Dragged like any item (snapped to the sheet's snap grid); while selected, it
shows grips: both ends of a line / arrow, eight around a box. Dragging a grip
reshapes it — Shift keeps lines in 45° steps and boxes square. `reshaped` is
called on release with the item (the layer stores it, canvas/markups.py).
"""

from __future__ import annotations

import math
from collections.abc import Callable

from PySide6.QtCore import QLineF, QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush, QColor, QFont, QFontMetricsF, QPainter, QPainterPath, QPainterPathStroker, QPen, QPolygonF,
)
from PySide6.QtWidgets import QGraphicsItem, QGraphicsObject, QStyleOptionGraphicsItem, QWidget

from app.database import markup_queries as mq
from app.database.markup_queries import Markup

Z_BASE = 100.0          # above every other sheet item
_GRIP = 1.6             # mm, a grip's side
_PICK = 1.6             # mm, the clickable band along an outline
_SELECT = QColor("#1E88E5")
_PX = 100               # text is drawn with a 100 px font, scaled to its height
_CAP = 0.72             # cap height / pixel size (Arial): text_mm is the height of a capital


def text_font(bold: bool) -> QFont:
    f = QFont("Arial")
    f.setPixelSize(_PX)
    f.setBold(bold)
    return f


def text_scale(text_mm: float) -> float:
    """Painter scale from the 100 px font to a text whose capitals are text_mm high."""
    return text_mm / (_PX * _CAP)


def text_size(text: str, text_mm: float, bold: bool) -> tuple[float, float]:
    """A text's width and height on the sheet, in mm."""
    fm = QFontMetricsF(text_font(bold))
    lines = text.split("\n") or [""]
    s = text_scale(text_mm)
    return (max(fm.horizontalAdvance(line) for line in lines) * s, fm.lineSpacing() * len(lines) * s)


class MarkupItem(QGraphicsObject):
    def __init__(self, markup: Markup) -> None:
        super().__init__()
        self.markup = markup
        self.reshaped: Callable[[MarkupItem], None] | None = None
        self._grip: int | None = None
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges, True)
        self.setAcceptHoverEvents(True)
        self.set_markup(markup)

    # ── Data ──────────────────────────────────────────────────────────────────

    @property
    def markup_id(self) -> int:
        return self.markup.id

    @property
    def is_text(self) -> bool:
        return self.markup.kind == "text"

    def set_markup(self, markup: Markup) -> None:
        self.prepareGeometryChange()
        self.markup = markup
        self._end = QPointF(markup.x2 - markup.x1, markup.y2 - markup.y1)
        self.setPos(markup.x1, markup.y1)
        self.setRotation(markup.angle if self.is_text else 0.0)
        self.setZValue(Z_BASE + markup.z)
        self.setToolTip(markup.words)
        self.update()

    def geometry(self) -> tuple[float, float, float, float]:
        """(x1, y1, x2, y2) on the sheet as it is drawn now."""
        p = self.pos()
        return (round(p.x(), 4), round(p.y(), 4), round(p.x() + self._end.x(), 4), round(p.y() + self._end.y(), 4))

    def moved(self) -> bool:
        m = self.markup
        return any(abs(a - b) > 1e-6 for a, b in zip(self.geometry(), (m.x1, m.y1, m.x2, m.y2), strict=True))

    # ── Shape ─────────────────────────────────────────────────────────────────

    def _colour(self) -> QColor:
        return QColor(mq.COLOURS.get(self.markup.colour, mq.COLOURS[mq.DEFAULT_COLOUR]))

    def _width(self) -> float:
        return mq.WIDTHS.get(self.markup.line, 0.5)

    def _box(self) -> QRectF:
        return QRectF(QPointF(0, 0), self._end).normalized()

    def _text_rect(self) -> QRectF:
        w, h = text_size(self.markup.text, self.markup.text_mm, self.markup.bold)
        return QRectF(0, 0, max(w, 1.0), max(h, 1.0))

    def _head(self) -> QPolygonF:
        """The arrow's head at its second point: a filled triangle sized by the line."""
        line = QLineF(QPointF(0, 0), self._end)
        length = 2.5 + 2.5 * self._width()
        if line.length() < 1e-6:
            return QPolygonF()
        ux, uy = line.dx() / line.length(), line.dy() / line.length()
        tip = self._end
        base = QPointF(tip.x() - ux * length, tip.y() - uy * length)
        half = length * 0.38
        return QPolygonF([tip, QPointF(base.x() - uy * half, base.y() + ux * half),
                          QPointF(base.x() + uy * half, base.y() - ux * half)])

    def _outline(self) -> QPainterPath:
        path = QPainterPath()
        kind = self.markup.kind
        if kind in ("line", "arrow"):
            path.moveTo(0, 0)
            path.lineTo(self._end)
        elif kind == "rect":
            path.addRect(self._box())
        elif kind == "ellipse":
            path.addEllipse(self._box())
        return path

    def _grips(self) -> list[QPointF]:
        if self.is_text:
            return []
        if self.markup.kind in ("line", "arrow"):
            return [QPointF(0, 0), QPointF(self._end)]
        r = self._box()
        cx, cy = r.center().x(), r.center().y()
        return [r.topLeft(), QPointF(cx, r.top()), r.topRight(), QPointF(r.right(), cy),
                r.bottomRight(), QPointF(cx, r.bottom()), r.bottomLeft(), QPointF(r.left(), cy)]

    def boundingRect(self) -> QRectF:
        if self.is_text:
            return self._text_rect().adjusted(-0.6, -0.6, 0.6, 0.6)
        pad = max(_GRIP, _PICK, self._width() * 3 + 3.0)
        return self._box().adjusted(-pad, -pad, pad, pad)

    def shape(self) -> QPainterPath:
        if self.is_text:
            path = QPainterPath()
            path.addRect(self._text_rect())
            return path
        stroker = QPainterPathStroker()
        stroker.setWidth(max(_PICK, self._width() + 1.0))
        path = stroker.createStroke(self._outline())
        if self.markup.kind == "arrow":
            path.addPolygon(self._head())
        if self.isSelected():
            for g in self._grips():
                path.addRect(QRectF(g.x() - _GRIP / 2, g.y() - _GRIP / 2, _GRIP, _GRIP))
        return path

    # ── Drawing ───────────────────────────────────────────────────────────────

    def paint(self, painter: QPainter, option: QStyleOptionGraphicsItem, widget: QWidget | None = None) -> None:
        colour = self._colour()
        m = self.markup
        if self.is_text:
            painter.save()
            painter.setFont(text_font(m.bold))
            painter.setPen(colour)
            s = text_scale(m.text_mm)
            painter.scale(s, s)
            fm = QFontMetricsF(painter.font())
            for i, line in enumerate(m.text.split("\n")):
                painter.drawText(QPointF(0, fm.ascent() + i * fm.lineSpacing()), line)
            painter.restore()
        else:
            pen = QPen(colour, self._width())
            pen.setCapStyle(Qt.PenCapStyle.FlatCap if m.dashed else Qt.PenCapStyle.RoundCap)
            pen.setJoinStyle(Qt.PenJoinStyle.MiterJoin)
            if m.dashed:
                w = self._width()
                pen.setDashPattern([2.5 / w, 1.5 / w])          # 2.5 mm dashes, 1.5 mm gaps, any width
            painter.setPen(pen)
            if m.fill and m.kind in ("rect", "ellipse"):
                light = QColor(colour)
                light.setAlpha(50)
                painter.setBrush(QBrush(light))
            else:
                painter.setBrush(Qt.BrushStyle.NoBrush)
            if m.kind == "rect":
                painter.drawRect(self._box())
            elif m.kind == "ellipse":
                painter.drawEllipse(self._box())
            else:
                head = self._head() if m.kind == "arrow" else QPolygonF()
                end = self._end
                if not head.isEmpty():                      # the line stops inside the head, not past its tip
                    line = QLineF(QPointF(0, 0), self._end)
                    back = min(line.length(), 2.5 + 2.5 * self._width()) * 0.6
                    end = line.pointAt(max(0.0, 1 - back / line.length())) if line.length() else end
                painter.drawLine(QPointF(0, 0), end)
                if not head.isEmpty():
                    painter.setPen(Qt.PenStyle.NoPen)
                    painter.setBrush(colour)
                    painter.drawPolygon(head)
        if self.isSelected() and not getattr(self.scene(), "printing", False):
            sel = QPen(_SELECT, 0)
            sel.setCosmetic(True)
            sel.setStyle(Qt.PenStyle.DashLine)
            painter.setPen(sel)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            if self.is_text:
                painter.drawRect(self._text_rect().adjusted(-0.4, -0.4, 0.4, 0.4))
            painter.setPen(QPen(_SELECT, 0))
            painter.setBrush(QColor("white"))
            for g in self._grips():
                painter.drawRect(QRectF(g.x() - _GRIP / 2, g.y() - _GRIP / 2, _GRIP, _GRIP))

    # ── Moving and reshaping ──────────────────────────────────────────────────

    def _snap(self, p: QPointF) -> QPointF:
        g = getattr(self.scene(), "snap_grid_mm", 0) or 0
        return QPointF(round(p.x() / g) * g, round(p.y() / g) * g) if g > 0 else QPointF(p)

    def itemChange(self, change, value):  # type: ignore[override]
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionChange and self.scene() is not None:
            return self._snap(value)
        if change == QGraphicsItem.GraphicsItemChange.ItemSelectedHasChanged:
            self.prepareGeometryChange()           # grips become clickable / stop being so
        return super().itemChange(change, value)

    def grip_at(self, scene_pos: QPointF) -> int | None:
        if not self.isSelected():
            return None
        local = self.mapFromScene(scene_pos)
        for i, g in enumerate(self._grips()):
            if abs(local.x() - g.x()) <= _GRIP * 0.75 and abs(local.y() - g.y()) <= _GRIP * 0.75:
                return i
        return None

    def hoverMoveEvent(self, event) -> None:  # type: ignore[override]
        grip = self.grip_at(event.scenePos())
        if grip is None:
            self.unsetCursor()
        elif self.markup.kind in ("line", "arrow"):
            self.setCursor(Qt.CursorShape.CrossCursor)
        else:
            self.setCursor(Qt.CursorShape.SizeFDiagCursor if grip in (0, 4) else
                           Qt.CursorShape.SizeBDiagCursor if grip in (2, 6) else
                           Qt.CursorShape.SizeVerCursor if grip in (1, 5) else Qt.CursorShape.SizeHorCursor)
        super().hoverMoveEvent(event)

    def mousePressEvent(self, event) -> None:  # type: ignore[override]
        if event.button() == Qt.MouseButton.LeftButton and not getattr(self.scene(), "lock_reason", ""):
            grip = self.grip_at(event.scenePos())
            if grip is not None:
                self._grip = grip
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # type: ignore[override]
        if self._grip is None:
            super().mouseMoveEvent(event)
            return
        shift = bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier)
        self.reshape(self._grip, event.scenePos(), shift)
        event.accept()

    def mouseReleaseEvent(self, event) -> None:  # type: ignore[override]
        if self._grip is not None:
            self._grip = None
            if self.reshaped is not None and self.moved():
                self.reshaped(self)
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def reshape(self, grip: int, scene_pos: QPointF, keep: bool = False) -> None:
        """Drag grip `grip` to scene_pos (snapped); keep: 45° steps for lines, square boxes."""
        p = self._snap(scene_pos)
        a = self.pos()
        b = a + self._end
        if self.markup.kind in ("line", "arrow"):
            fixed = b if grip == 0 else a
            p = constrained(fixed, p) if keep else p
            a, b = (p, b) if grip == 0 else (a, p)
        else:
            left, top = min(a.x(), b.x()), min(a.y(), b.y())
            right, bottom = max(a.x(), b.x()), max(a.y(), b.y())
            if grip in (0, 6, 7):
                left = p.x()
            if grip in (2, 3, 4):
                right = p.x()
            if grip in (0, 1, 2):
                top = p.y()
            if grip in (4, 5, 6):
                bottom = p.y()
            if keep:                                       # square: the larger side, from the opposite corner
                side = max(abs(right - left), abs(bottom - top))
                if grip in (0, 6, 7):
                    left = right - side if left < right else right + side
                else:
                    right = left + side if right > left else left - side
                if grip in (0, 1, 2):
                    top = bottom - side if top < bottom else bottom + side
                else:
                    bottom = top + side if bottom > top else top - side
            a, b = QPointF(left, top), QPointF(right, bottom)
        self.prepareGeometryChange()
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges, False)
        self.setPos(a)                                     # (unsnapped: a corner may sit off the grid)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges, True)
        self._end = b - a
        self.update()


def constrained(fixed: QPointF, p: QPointF) -> QPointF:
    """p moved onto the nearest 45° direction from fixed (Shift while drawing a line)."""
    dx, dy = p.x() - fixed.x(), p.y() - fixed.y()
    length = math.hypot(dx, dy)
    if length < 1e-9:
        return QPointF(p)
    angle = round(math.atan2(dy, dx) / (math.pi / 4)) * (math.pi / 4)
    if abs(math.cos(angle)) > 0.9 or abs(math.sin(angle)) > 0.9:     # straight: keep the long side
        return QPointF(fixed.x() + dx, fixed.y()) if abs(math.cos(angle)) > 0.9 else QPointF(fixed.x(), fixed.y() + dy)
    side = max(abs(dx), abs(dy))
    return QPointF(fixed.x() + math.copysign(side, dx), fixed.y() + math.copysign(side, dy))
