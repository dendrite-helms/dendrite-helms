# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — connector wiring table on a harness sheet (Phase 6c, spec §19).

WiringTableItem draws one connector's table: a title (designation and part),
a header row and a line per cavity / wire (wiring_table_queries.wiring_rows).
It is moved by dragging and resized with the handle at its bottom-right
corner (shown when selected), which scales the whole table, text included,
so it stays readable on a large 1:1 sheet. A dashed leader line ties it to
its connector. HV cavities have an orange background; a jumper length still
on the default is amber.
Scene units are mm; the table's own geometry is at scale 1.
"""

from __future__ import annotations

from PySide6.QtCore import QLineF, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QFontMetricsF, QPainter, QPen
from PySide6.QtWidgets import (
    QGraphicsItem, QGraphicsLineItem, QGraphicsObject, QStyleOptionGraphicsItem, QWidget,
)

from app.utils.theme import PAL
from app.models.harness import WiringRow, WiringTableData

_TITLE_PX = 3
_TEXT_PX = 2
_ROW_H = 3.2
_HEAD_H = 3.6
_TITLE_H = 4.4
_PAD = 0.8            # mm left/right of each cell's text
_HANDLE = 2.0         # mm, resize handle size at scale 1
_MIN_SCALE, _MAX_SCALE = 0.25, 20.0

_UNUSED = QColor("#999999")
_HV_FILL = QColor("#FFE0B8")
_VERIFY = QColor("#D08000")


def _font(px: int, bold: bool = False) -> QFont:
    f = QFont("Arial")
    f.setPixelSize(px)   # pixel size = scene mm (see placement_item)
    f.setBold(bold)
    return f


class WiringTableItem(QGraphicsObject):
    moved = Signal(int, float, float)   # table id, x, y (on release, if moved)
    resized = Signal(int, float)        # table id, new scale (on release)

    def __init__(self, table: WiringTableData, title: str, headers: dict[str, str],
                 rows: list[WiringRow], anchor: QPointF,
                 parent: QGraphicsItem | None = None) -> None:
        super().__init__(parent)
        self.table = table
        self._title = title
        self._headers = headers
        self._rows: list[WiringRow] = []
        self._widths: list[float] = []
        self._anchor = QPointF(anchor)
        self._title_font = _font(_TITLE_PX, bold=True)
        self._head_font = _font(_TEXT_PX, bold=True)
        self._text_font = _font(_TEXT_PX)
        self._press_pos: QPointF | None = None
        self._resizing = False
        self._press_scale = table.scale
        self.leader = QGraphicsLineItem()
        pen = QPen(PAL.leader, 0.25)
        pen.setStyle(Qt.PenStyle.DashLine)
        self.leader.setPen(pen)
        self.leader.setZValue(0.5)   # under segments and connectors
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges, True)
        self.setZValue(4)
        self.setPos(QPointF(table.x, table.y))
        self.setScale(table.scale)
        self.setToolTip("Wiring table — drag to move, drag the corner handle to resize.\n"
                        "Right-click: columns, size, remove")
        self.set_rows(rows)

    # ── Data ──────────────────────────────────────────────────────────────────

    @property
    def table_id(self) -> int:
        return self.table.id

    @property
    def rows(self) -> list[WiringRow]:
        return list(self._rows)

    @property
    def columns(self) -> list[str]:
        return list(self.table.columns)

    def set_rows(self, rows: list[WiringRow], title: str | None = None) -> None:
        self.prepareGeometryChange()
        self._rows = rows
        if title is not None:
            self._title = title
        self._layout()
        self._update_leader()
        self.update()

    def set_columns(self, columns: list[str]) -> None:
        self.prepareGeometryChange()
        self.table.columns = list(columns)
        self._layout()
        self._update_leader()
        self.update()

    def set_anchor(self, anchor: QPointF) -> None:
        self._anchor = QPointF(anchor)
        self._update_leader()

    def cell_text(self, row: int, key: str) -> str:
        return self._rows[row].cells.get(key, "")

    # ── Geometry ──────────────────────────────────────────────────────────────

    def _layout(self) -> None:
        head = QFontMetricsF(self._head_font)
        body = QFontMetricsF(self._text_font)
        self._widths = []
        for key in self.table.columns:
            w = head.horizontalAdvance(self._headers.get(key, key))
            for r in self._rows:
                w = max(w, body.horizontalAdvance(r.cells.get(key, "")))
            self._widths.append(w + 2 * _PAD)
        title_w = QFontMetricsF(self._title_font).horizontalAdvance(self._title) + 2 * _PAD
        total = sum(self._widths)
        if title_w > total and self._widths:   # widen the last column to fit the title
            self._widths[-1] += title_w - total

    def table_rect(self) -> QRectF:
        """The table at scale 1, in item coordinates."""
        n = max(len(self._rows), 1)
        return QRectF(0, 0, sum(self._widths) or 20.0, _TITLE_H + _HEAD_H + n * _ROW_H)

    def _handle_rect(self) -> QRectF:
        r = self.table_rect()
        h = _HANDLE / min(self.scale(), 1.0)   # never smaller than 2 mm on the sheet
        return QRectF(r.right() - h / 2, r.bottom() - h / 2, h, h)

    def boundingRect(self) -> QRectF:
        return self.table_rect().united(self._handle_rect()).adjusted(-0.5, -0.5, 0.5, 0.5)

    def _update_leader(self) -> None:
        """Dashed line from the table's nearest edge point to its connector."""
        rect = self.mapRectToScene(self.table_rect())
        a = self._anchor
        if rect.contains(a):
            self.leader.setLine(QLineF())
            return
        p = QPointF(min(max(a.x(), rect.left()), rect.right()),
                    min(max(a.y(), rect.top()), rect.bottom()))
        self.leader.setLine(QLineF(p, a))

    # ── Painting ──────────────────────────────────────────────────────────────

    def paint(self, painter: QPainter, option: QStyleOptionGraphicsItem,
              widget: QWidget | None = None) -> None:
        rect = self.table_rect()
        sel = self.isSelected()
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor("#FFFFFF")))
        painter.drawRect(rect)
        # Title
        title = QRectF(0, 0, rect.width(), _TITLE_H)
        painter.setPen(PAL.text)
        painter.setFont(self._title_font)
        painter.drawText(title.adjusted(_PAD, 0, -_PAD, 0),
                         Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, self._title)
        # Header
        y = _TITLE_H
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(PAL.table_head))
        painter.drawRect(QRectF(0, y, rect.width(), _HEAD_H))
        painter.setFont(self._head_font)
        painter.setPen(PAL.text)
        x = 0.0
        for key, w in zip(self.table.columns, self._widths):
            painter.drawText(QRectF(x + _PAD, y, w - 2 * _PAD, _HEAD_H),
                             Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                             self._headers.get(key, key))
            x += w
        # Body
        y += _HEAD_H
        painter.setFont(self._text_font)
        if not self._rows:
            painter.setPen(_UNUSED)
            painter.drawText(QRectF(_PAD, y, rect.width(), _ROW_H),
                             Qt.AlignmentFlag.AlignVCenter, "(no cavities)")
        for r in self._rows:
            if r.hv:
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(_HV_FILL))
                painter.drawRect(QRectF(0, y, rect.width(), _ROW_H))
            x = 0.0
            for key, w in zip(self.table.columns, self._widths):
                colour = _VERIFY if (key == "length" and r.verify) else (PAL.text if r.used else _UNUSED)
                painter.setPen(colour)
                painter.drawText(QRectF(x + _PAD, y, w - 2 * _PAD, _ROW_H),
                                 Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                                 r.cells.get(key, ""))
                x += w
            y += _ROW_H
        # Grid: a full line above each cavity, a light one between wires of one cavity.
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(PAL.table_grid, 0.12))
        x = 0.0
        for w in self._widths[:-1]:
            x += w
            painter.drawLine(QLineF(x, _TITLE_H, x, rect.bottom()))
        y = _TITLE_H + _HEAD_H
        painter.drawLine(QLineF(0, _TITLE_H, rect.width(), _TITLE_H))
        for r in self._rows:
            pen = QPen(PAL.table_grid, 0.12)
            if not r.first:
                pen.setStyle(Qt.PenStyle.DotLine)
            painter.setPen(pen)
            painter.drawLine(QLineF(0, y, rect.width(), y))
            y += _ROW_H
        painter.setPen(QPen(PAL.select if sel else PAL.comp_border, 0.3))
        painter.drawRect(rect)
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
            self.table.x, self.table.y = self.pos().x(), self.pos().y()
            self._update_leader()
        return super().itemChange(change, value)

    def on_handle(self, scene_pos: QPointF) -> bool:
        return self.isSelected() and self._handle_rect().adjusted(-0.5, -0.5, 0.5, 0.5).contains(
            self.mapFromScene(scene_pos))

    def resize_to(self, scene_pos: QPointF) -> None:
        """Scale so the bottom-right corner follows scene_pos (width decides)."""
        base = self.table_rect().width() or 1.0
        scale = (scene_pos.x() - self.pos().x()) / base
        scale = round(min(max(scale, _MIN_SCALE), _MAX_SCALE) / 0.05) * 0.05
        self.setScale(scale)
        self.table.scale = scale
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
                self.resized.emit(self.table.id, self.scale())
            event.accept()
            return
        super().mouseReleaseEvent(event)
        if self._press_pos is not None and self._press_pos != self.pos():
            self.moved.emit(self.table.id, self.table.x, self.table.y)
        self._press_pos = None
