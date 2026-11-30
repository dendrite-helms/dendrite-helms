# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — a connector's other view on its harness sheet (Phase 11e,
design log §163).

ViewItem draws the pin side (or cable side) view of a connector beside its
node — a second instance of the connector, not part of the routing: a
caption "X1 – pin side" above the picture, a dashed leader line to the
node, moved by dragging and resized freely with the corner handle (the
picture has no pins, nothing has to stay on the grid). Real size at 100 %.
Scene units are mm; the picture's own geometry is at scale 1.
"""

from __future__ import annotations

from PySide6.QtCore import QLineF, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QFontMetricsF, QPainter, QPen
from PySide6.QtWidgets import QGraphicsItem, QGraphicsLineItem, QGraphicsObject, QStyleOptionGraphicsItem, QWidget

from app.cad import view_geometry as vg
from app.canvas.view_drawing import view_path
from app.utils.theme import PAL

_CAPTION_PX = 2.4
_CAPTION_H = 3.6
_PEN_MM = 0.12
_HANDLE = 2.0
_MIN_SCALE, _MAX_SCALE = 0.25, 20.0


def _font(px: float, bold: bool = False) -> QFont:
    f = QFont("Arial")
    f.setPixelSize(max(1, round(px)))
    f.setBold(bold)
    return f


class ViewItem(QGraphicsObject):
    moved = Signal(int, float, float)   # view item id, x, y (on release, if moved)
    resized = Signal(int, float)        # view item id, new scale (on release)

    def __init__(self, data, view, designation: str, anchor: QPointF, hv: bool = False,
                 parent: QGraphicsItem | None = None) -> None:
        super().__init__(parent)
        self.record = data                     # part_views.ViewItemData
        self._view = view                      # part_views.StoredView
        self._path = view_path(view.lines)
        self._caption = f"{designation} – {str(vg.NAMES.get(view.name, view.name)).lower()}"
        self._anchor = QPointF(anchor)
        self._hv = hv
        self._font = _font(_CAPTION_PX, bold=True)
        self._press_pos: QPointF | None = None
        self._resizing = False
        self._press_scale = data.scale
        self.leader = QGraphicsLineItem()
        pen = QPen(PAL.leader, 0.25)
        pen.setStyle(Qt.PenStyle.DashLine)
        self.leader.setPen(pen)
        self.leader.setZValue(0.5)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges, True)
        self.setZValue(4)
        self.setPos(QPointF(data.x, data.y))
        self.setScale(data.scale)
        self.setToolTip(f"{self._caption} — a picture of {designation}, not part of the routing.\n"
                        "Drag to move, drag the corner handle to resize. Right-click: size, hide")
        self._update_leader()

    @property
    def item_id(self) -> int:
        return self.record.id

    @property
    def node_id(self) -> int:
        return self.record.node_id

    @property
    def view_name(self) -> str:
        return self.record.view

    @property
    def caption(self) -> str:
        return self._caption

    def set_anchor(self, anchor: QPointF) -> None:
        self._anchor = QPointF(anchor)
        self._update_leader()

    # ── Geometry ──────────────────────────────────────────────────────────────

    def picture_rect(self) -> QRectF:
        return QRectF(0, _CAPTION_H, self._view.w, self._view.h)

    def _caption_rect(self) -> QRectF:
        w = max(QFontMetricsF(self._font).horizontalAdvance(self._caption) + 1, self._view.w)
        return QRectF(0, 0, w, _CAPTION_H)

    def _handle_rect(self) -> QRectF:
        r = self.picture_rect()
        h = _HANDLE / min(self.scale(), 1.0)
        return QRectF(r.right() - h / 2, r.bottom() - h / 2, h, h)

    def boundingRect(self) -> QRectF:
        return (self.picture_rect().united(self._caption_rect()).united(self._handle_rect())
                .adjusted(-0.5, -0.5, 0.5, 0.5))

    def shape(self):  # type: ignore[override]
        from PySide6.QtGui import QPainterPath
        path = QPainterPath()
        path.addRect(self.picture_rect().united(self._caption_rect()))
        return path

    def _update_leader(self) -> None:
        rect = self.mapRectToScene(self.picture_rect())
        a = self._anchor
        if rect.contains(a):
            self.leader.setLine(QLineF())
            return
        p = QPointF(min(max(a.x(), rect.left()), rect.right()), min(max(a.y(), rect.top()), rect.bottom()))
        self.leader.setLine(QLineF(p, a))

    # ── Painting ──────────────────────────────────────────────────────────────

    def paint(self, painter: QPainter, option: QStyleOptionGraphicsItem, widget: QWidget | None = None) -> None:
        sel = self.isSelected()
        painter.setPen(PAL.text)
        painter.setFont(self._font)
        painter.drawText(self._caption_rect(), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                         self._caption)
        colour = PAL.select if sel else QColor("#F07800") if self._hv else PAL.comp_border
        pen = QPen(colour, _PEN_MM * (2 if sel else 1))
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.save()
        painter.translate(0, _CAPTION_H)
        painter.drawPath(self._path)
        painter.restore()
        if sel:
            painter.setPen(QPen(PAL.select, 0.2))
            painter.setBrush(QBrush(QColor("#FFFFFF")))
            painter.drawRect(self._handle_rect())

    # ── Moving and resizing ───────────────────────────────────────────────────

    def itemChange(self, change, value):  # type: ignore[override]
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionChange and self.scene():
            g = getattr(self.scene(), "snap_grid_mm", 0) or 0
            if g > 0:
                return QPointF(round(value.x() / g) * g, round(value.y() / g) * g)
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged:
            self.record.x, self.record.y = self.pos().x(), self.pos().y()
            self._update_leader()
        return super().itemChange(change, value)

    def on_handle(self, scene_pos: QPointF) -> bool:
        return self.isSelected() and self._handle_rect().adjusted(-0.5, -0.5, 0.5, 0.5).contains(
            self.mapFromScene(scene_pos))

    def resize_to(self, scene_pos: QPointF) -> None:
        """Scale so the bottom-right corner follows scene_pos (width decides)."""
        base = self._view.w or 1.0
        scale = (scene_pos.x() - self.pos().x()) / base
        scale = round(min(max(scale, _MIN_SCALE), _MAX_SCALE) / 0.05) * 0.05
        self.setScale(scale)
        self.record.scale = scale
        self._update_leader()

    def mousePressEvent(self, event) -> None:  # type: ignore[override]
        if event.button() == Qt.MouseButton.LeftButton and self.on_handle(event.scenePos()):
            self._resizing = True
            self._press_scale = self.scale()
            event.accept()
            return
        self._press_pos = QPointF(self.pos())
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # type: ignore[override]
        if self._resizing:
            self.resize_to(event.scenePos())
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # type: ignore[override]
        if self._resizing:
            self._resizing = False
            if self.scale() != self._press_scale:
                self.resized.emit(self.record.id, self.scale())
            event.accept()
            return
        super().mouseReleaseEvent(event)
        if self._press_pos is not None and self._press_pos != self.pos():
            self.moved.emit(self.record.id, self.record.x, self.record.y)
        self._press_pos = None
