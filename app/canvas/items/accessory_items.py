# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — harness accessories drawn on harness sheets (Phase 7a).

SpanAccessoryItem  conduit / sleeve / tape: a translucent band along the
                   segments it covers, with short end ticks and a label
                   ("Conduit Ø13 · 950 mm"). Several on one segment are
                   drawn side by side (lanes).
PointAccessoryItem clamp, grommet or label: a small symbol across the
                   bundle at its position (a label shows its text).
SplitterItem       TPU splitter: a badge (Y / T / 3D) on its breakout point.
Sizes follow the sheet's text size (Sheet → Text Size…), so they stay
visible on 1:1 sheets. Colours mark the kind of accessory.
Scene units are mm.
"""

from __future__ import annotations

import math

from PySide6.QtCore import QLineF, QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QPainter, QPainterPath, QPainterPathStroker, QPen
from PySide6.QtWidgets import QGraphicsItem, QStyleOptionGraphicsItem, QWidget

from app.models.accessory import (
    ACC_CLAMP, ACC_CONDUIT, ACC_GROMMET, ACC_LABEL, ACC_SLEEVE, ACC_TAPE, AccessoryPlacement,
)
from app.utils import theme
from app.utils.theme import PAL

COLOURS = {
    ACC_CONDUIT: QColor("#4A6FA5"),   # slate blue
    ACC_SLEEVE: QColor("#2E8B7A"),    # teal
    ACC_TAPE: QColor("#B7791F"),      # ochre
    ACC_CLAMP: QColor("#374151"),
    ACC_GROMMET: QColor("#6B4F9E"),
    ACC_LABEL: QColor("#374151"),
}
SPLITTER_COLOUR = QColor("#0E7490")
_BAND_MM = 3.4        # band width at text size 100 %
_LANE_GAP_MM = 0.5
_TEXT_MM = 1.8


def _colour(sub_type: str) -> QColor:
    return QColor(COLOURS.get(sub_type, QColor("#4A6FA5")))


def _offset_polyline(points: list[QPointF], d: float) -> list[QPointF]:
    """The polyline moved sideways by d (mitred joins, capped at sharp corners)."""
    if d == 0 or len(points) < 2:
        return list(points)
    normals = []
    for a, b in zip(points, points[1:]):
        length = QLineF(a, b).length() or 1.0
        normals.append(QPointF(-(b.y() - a.y()) / length, (b.x() - a.x()) / length))
    out = [points[0] + normals[0] * d]
    for i in range(1, len(points) - 1):
        n = normals[i - 1] + normals[i]
        k = math.hypot(n.x(), n.y())
        if k < 1e-6:
            out.append(points[i] + normals[i] * d)
            continue
        n = n * (1.0 / k)
        cos = n.x() * normals[i].x() + n.y() * normals[i].y()
        out.append(points[i] + n * (d / max(cos, 0.3)))
    out.append(points[-1] + normals[-1] * d)
    return out


class _AccessoryItem(QGraphicsItem):
    def __init__(self, placement: AccessoryPlacement, k: float = 1.0) -> None:
        super().__init__()
        self.placement = placement
        self._k = k
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, True)

    @property
    def placement_id(self) -> int:
        return self.placement.id


class SpanAccessoryItem(_AccessoryItem):
    def __init__(self, placement: AccessoryPlacement, points: list[QPointF], label: str,
                 lane: int = 0, k: float = 1.0) -> None:
        super().__init__(placement, k)
        self.setZValue(0.8)   # under the segment line, so the bundle shows through
        self._label = label
        width = _BAND_MM * k
        self._width = width
        self._points = _offset_polyline(points, lane * (width + _LANE_GAP_MM * k))
        self._path = QPainterPath(self._points[0]) if self._points else QPainterPath()
        for p in self._points[1:]:
            self._path.lineTo(p)
        stroker = QPainterPathStroker()
        stroker.setWidth(width)
        stroker.setCapStyle(Qt.PenCapStyle.FlatCap)
        stroker.setJoinStyle(Qt.PenJoinStyle.MiterJoin)
        self._band = stroker.createStroke(self._path)
        self._font = theme.mm_font(bold=True)

    @property
    def points(self) -> list[QPointF]:
        return list(self._points)

    @property
    def label(self) -> str:
        return self._label

    def _label_rect(self) -> QRectF:
        total = sum(QLineF(a, b).length() for a, b in zip(self._points, self._points[1:]))
        acc, mid, angle = 0.0, self._points[0] if self._points else QPointF(), 0.0
        for a, b in zip(self._points, self._points[1:]):
            seg = QLineF(a, b).length()
            if acc + seg >= total / 2 and seg > 0:
                mid = QLineF(a, b).pointAt((total / 2 - acc) / seg)
                angle = math.atan2(b.y() - a.y(), b.x() - a.x())
                break
            acc += seg
        h = _TEXT_MM * self._k
        w = theme.text_width_mm(self._font, h, self._label) + 0.6 * self._k
        # Beside the band, on its lower / right side: segment labels sit on the
        # upper side, so the two never cover each other.
        nx, ny = -math.sin(angle), math.cos(angle)
        if ny < 0 or (ny == 0 and nx < 0):
            nx, ny = -nx, -ny
        off = self._width / 2 + 0.4 * self._k + abs(nx) * w / 2 + abs(ny) * h * 0.65
        cx, cy = mid.x() + nx * off, mid.y() + ny * off
        return QRectF(cx - w / 2, cy - h * 0.65, w, h * 1.3)

    def boundingRect(self) -> QRectF:
        return self._band.boundingRect().adjusted(-1, -1, 1, 1).united(self._label_rect())

    def shape(self) -> QPainterPath:  # type: ignore[override]
        path = QPainterPath(self._band)
        path.addRect(self._label_rect())
        return path

    def paint(self, painter: QPainter, option: QStyleOptionGraphicsItem,
              widget: QWidget | None = None) -> None:
        colour = _colour(self.placement.sub_type)
        fill = QColor(colour)
        fill.setAlpha(80 if not self.isSelected() else 120)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(fill))
        painter.drawPath(self._band)
        line = QColor(PAL.select if self.isSelected() else colour)
        painter.setPen(QPen(line, 0.18 * self._k if not self.isSelected() else 0.3 * self._k))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(self._band)
        # end ticks, so where it starts and stops reads clearly
        if len(self._points) >= 2:
            for p, q in ((self._points[0], self._points[1]), (self._points[-1], self._points[-2])):
                d = QLineF(p, q)
                n = QPointF(-d.dy(), d.dx()) * ((self._width * 0.85) / (d.length() or 1.0))
                painter.setPen(QPen(line, 0.3 * self._k))
                painter.drawLine(QLineF(p - n, p + n))
        rect = self._label_rect()
        backing = QColor("#FFFFFF")
        backing.setAlpha(215)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(backing))
        painter.drawRoundedRect(rect, 0.5 * self._k, 0.5 * self._k)
        painter.setPen(colour.darker(130))
        theme.draw_text_mm(painter, rect, Qt.AlignmentFlag.AlignCenter, self._label,
                           self._font, _TEXT_MM * self._k)


class PointAccessoryItem(_AccessoryItem):
    """Clamp, grommet or label at a point, turned to lie across the bundle."""

    def __init__(self, placement: AccessoryPlacement, at: QPointF, angle_deg: float,
                 k: float = 1.0) -> None:
        super().__init__(placement, k)
        self.setZValue(2.5)
        self.setPos(at)
        self.setRotation(angle_deg)
        self._font = theme.mm_font(bold=True)
        self._upright = 90.0 < angle_deg % 360.0 <= 270.0   # keep a label's text readable

    def _label_rect(self) -> QRectF:
        k = self._k
        text = self.placement.text or "LABEL"
        w = theme.text_width_mm(self._font, _TEXT_MM * k, text) + 1.2 * k
        return QRectF(-w / 2, -5.6 * k, w, 2.8 * k)

    def boundingRect(self) -> QRectF:
        k = self._k
        r = QRectF(-2.2 * k, -3.0 * k, 4.4 * k, 7.0 * k)
        if self.placement.sub_type == ACC_LABEL:
            r = r.united(self._label_rect())
        return r.adjusted(-0.4, -0.4, 0.4, 0.4)

    def paint(self, painter: QPainter, option: QStyleOptionGraphicsItem,
              widget: QWidget | None = None) -> None:
        k = self._k
        sub = self.placement.sub_type
        colour = QColor(PAL.select) if self.isSelected() else _colour(sub)
        pen = QPen(colour, 0.35 * k)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        if sub == ACC_CLAMP:
            # a clip around the bundle, with its fixing below
            painter.drawLine(QPointF(-1.1 * k, -2.6 * k), QPointF(-1.1 * k, 2.4 * k))
            painter.drawLine(QPointF(1.1 * k, -2.6 * k), QPointF(1.1 * k, 2.4 * k))
            painter.drawLine(QPointF(-1.1 * k, -2.6 * k), QPointF(1.1 * k, -2.6 * k))
            painter.drawLine(QPointF(-2.0 * k, 2.4 * k), QPointF(2.0 * k, 2.4 * k))
            painter.drawLine(QPointF(0, 2.4 * k), QPointF(0, 3.6 * k))
        elif sub == ACC_GROMMET:
            painter.drawEllipse(QPointF(0, 0), 1.1 * k, 2.6 * k)
            painter.drawEllipse(QPointF(0, 0), 0.45 * k, 1.5 * k)
        else:   # label: a tag above the bundle, on a short stem
            rect = self._label_rect()
            painter.drawLine(QPointF(0, -0.6 * k), QPointF(0, rect.bottom()))
            painter.setBrush(QBrush(QColor("#FFFFFF")))
            painter.drawRect(rect)
            painter.setPen(colour)
            if self._upright:
                painter.save()
                painter.translate(rect.center())
                painter.rotate(180)
                painter.translate(-rect.center())
            theme.draw_text_mm(painter, rect, Qt.AlignmentFlag.AlignCenter,
                               self.placement.text or "LABEL", self._font, _TEXT_MM * k)
            if self._upright:
                painter.restore()


class SplitterItem(_AccessoryItem):
    """A TPU splitter badge on its breakout point."""

    def __init__(self, placement: AccessoryPlacement, at: QPointF, k: float = 1.0) -> None:
        super().__init__(placement, k)
        self.setZValue(3.5)   # over the breakout dot
        self.setPos(at)
        self._font = theme.mm_font(bold=True)

    def _rect(self) -> QRectF:
        s = 2.6 * self._k
        return QRectF(-s, -s, 2 * s, 2 * s)

    def boundingRect(self) -> QRectF:
        return self._rect().adjusted(-0.4, -0.4, 0.4, 0.4)

    def paint(self, painter: QPainter, option: QStyleOptionGraphicsItem,
              widget: QWidget | None = None) -> None:
        colour = QColor(PAL.select) if self.isSelected() else SPLITTER_COLOUR
        painter.setPen(QPen(colour, 0.3 * self._k))
        painter.setBrush(QBrush(QColor("#FFFFFF")))
        painter.drawRoundedRect(self._rect(), 1.0 * self._k, 1.0 * self._k)
        painter.setPen(colour)
        theme.draw_text_mm(painter, self._rect(), Qt.AlignmentFlag.AlignCenter,
                           self.placement.short_label, self._font, 2.2 * self._k)
