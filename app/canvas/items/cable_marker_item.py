# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — cable marker on a logical sheet (Phase 8a, design log §107).

An oval across a cable's wires, with the cable's ID and type beside it
("C001  CABLE-4C-1.0mm²-S"). It sits where it was placed (its anchor) and
encloses the nearest point of each of the cable's conductors on this sheet,
so it follows the wires when they move. Orange for an HV cable. Drag it to
move it; right-click: take the wires out of the cable, or delete the marker.
"""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QGraphicsItem, QGraphicsObject, QWidget

from app.models.net import Point

_HV = QColor("#F07800")
_PAD_MM = 1.1
_MIN_MM = 2.6
_FONT_MM = 1.9
_Z = 6.0          # above wires and labels


def nearest_on_polyline(points: list[Point], x: float, y: float) -> QPointF | None:
    best, best_d = None, math.inf
    for a, b in zip(points, points[1:]):
        dx, dy = b.x - a.x, b.y - a.y
        length2 = dx * dx + dy * dy
        t = 0.0 if length2 == 0 else max(0.0, min(1.0, ((x - a.x) * dx + (y - a.y) * dy) / length2))
        px, py = a.x + t * dx, a.y + t * dy
        d = math.hypot(px - x, py - y)
        if d < best_d:
            best, best_d = QPointF(px, py), d
    return best


class CableMarkerItem(QGraphicsObject):
    move_finished = Signal(int, float, float)     # marker id, anchor x, y
    remove_cable_requested = Signal(int)          # cable id: its wires leave the cable
    delete_requested = Signal(int)                # marker id

    def __init__(self, marker_id: int, cable_id: int, x: float, y: float, text: str, hv: bool,
                 parent: QGraphicsItem | None = None) -> None:
        super().__init__(parent)
        self.marker_id = marker_id
        self.cable_id = cable_id
        self.text = text
        self.hv = hv
        self._paths: list[list[Point]] = []
        self._points: list[QPointF] = []      # item coordinates
        self._oval = QRectF(-_MIN_MM / 2, -_MIN_MM / 2, _MIN_MM, _MIN_MM)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges, True)
        self.setZValue(_Z)
        self.setPos(QPointF(x, y))
        self.setToolTip(f"Cable {text}\nDrag to move; right-click to take its wires out of the cable")

    # ── Geometry ──────────────────────────────────────────────────────────────

    def set_conductor_paths(self, paths: list[list[Point]]) -> None:
        """The polylines of the cable's wires on this sheet (scene mm)."""
        self._paths = [p for p in paths if len(p) >= 2]
        self._fit()

    def _fit(self) -> None:
        here = self.pos()
        pts = [nearest_on_polyline(p, here.x(), here.y()) for p in self._paths]
        self.prepareGeometryChange()
        self._points = [p - here for p in pts if p is not None]
        if self._points:
            xs = [p.x() for p in self._points]
            ys = [p.y() for p in self._points]
            w, h = max(xs) - min(xs) + 2 * _PAD_MM, max(ys) - min(ys) + 2 * _PAD_MM
            cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
            w, h = max(w, _MIN_MM), max(h, _MIN_MM)
            self._oval = QRectF(cx - w / 2, cy - h / 2, w, h)
        else:
            self._oval = QRectF(-_MIN_MM / 2, -_MIN_MM / 2, _MIN_MM, _MIN_MM)
        self.update()

    def _size_mm(self) -> float:
        scale = getattr(self.scene(), "text_scale", 1.0) if self.scene() is not None else 1.0
        return _FONT_MM * float(scale or 1.0)

    def _text_rect(self) -> QRectF:
        """
        Below the oval when the wires run across it horizontally (a tall oval: the
        wire labels sit beside the wires), else to its right.
        """
        from app.utils import theme
        size = self._size_mm()
        width = theme.text_width_mm(theme.mm_font(), size, self.text) + 0.4
        o = self._oval
        if o.height() >= o.width():
            return QRectF(o.center().x() - width / 2, o.bottom() + 0.4, width, size * 1.4)
        return QRectF(o.right() + 0.8, o.center().y() - size * 0.7, width, size * 1.4)

    def boundingRect(self) -> QRectF:  # type: ignore[override]
        return self._oval.united(self._text_rect()).adjusted(-0.5, -0.5, 0.5, 0.5)

    def shape(self):  # type: ignore[override]
        from PySide6.QtGui import QPainterPath
        path = QPainterPath()
        path.addEllipse(self._oval.adjusted(-0.4, -0.4, 0.4, 0.4))
        path.addRect(self._text_rect())
        return path

    def itemChange(self, change, value):  # type: ignore[override]
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged:
            self._fit()
        return super().itemChange(change, value)

    # ── Drawing ───────────────────────────────────────────────────────────────

    def paint(self, painter: QPainter, option, widget: QWidget | None = None) -> None:  # type: ignore[override]
        from app.utils.theme import PAL
        color = PAL.select if self.isSelected() else (_HV if self.hv else PAL.wire)
        pen = QPen(color, 0.28)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(self._oval)
        from app.utils import theme
        theme.draw_text_mm(painter, self._text_rect(), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                           self.text, theme.mm_font(), self._size_mm())

    # ── Interaction ───────────────────────────────────────────────────────────

    def mouseReleaseEvent(self, event) -> None:  # type: ignore[override]
        super().mouseReleaseEvent(event)
        p = self.pos()
        self.move_finished.emit(self.marker_id, p.x(), p.y())

    def contextMenuEvent(self, event) -> None:  # type: ignore[override]
        from PySide6.QtWidgets import QMenu
        menu = QMenu()
        remove = menu.addAction(f"Remove Cable {self.text.split()[0]} (its wires stay)")
        delete = menu.addAction("Delete This Marker")
        chosen = menu.exec(event.screenPos())
        if chosen is remove:
            self.remove_cable_requested.emit(self.cable_id)
        elif chosen is delete:
            self.delete_requested.emit(self.marker_id)
        event.accept()
