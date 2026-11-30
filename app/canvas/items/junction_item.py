# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — JunctionItem.
Filled dot of a T-junction on a logical sheet (stored in the junctions
table). Selectable: Delete removes the junction (the wires are then no
longer joined); right-click offers Replace with Splice.
"""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF
from PySide6.QtGui import QBrush, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QGraphicsItem, QStyleOptionGraphicsItem, QWidget

from app.utils.theme import PAL

_JUNCTION_RADIUS_MM = 0.75
_HIT_RADIUS_MM      = 1.5     # easier to click than it is drawn


class JunctionItem(QGraphicsItem):
    """A filled dot placed at a wire junction."""

    def __init__(
        self,
        x: float,
        y: float,
        junction_id: int = 0,
        parent: QGraphicsItem | None = None,
    ) -> None:
        super().__init__(parent)
        self.junction_id = junction_id
        self.setPos(QPointF(x, y))
        self.setZValue(2)   # above wires
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, True)
        self.setToolTip("T-junction: the wires through it are one net.\n"
                        "Delete removes it · right-click → Replace with Splice…")

    def boundingRect(self) -> QRectF:
        r = _HIT_RADIUS_MM
        return QRectF(-r, -r, r * 2, r * 2)

    def shape(self) -> QPainterPath:  # type: ignore[override]
        path = QPainterPath()
        path.addEllipse(QPointF(0, 0), _HIT_RADIUS_MM, _HIT_RADIUS_MM)
        return path

    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionGraphicsItem,
        widget: QWidget | None = None,
    ) -> None:
        colour = PAL.select if self.isSelected() else PAL.wire
        painter.setPen(QPen(colour, 0))
        painter.setBrush(QBrush(colour))
        r = _JUNCTION_RADIUS_MM * (1.4 if self.isSelected() else 1.0)
        painter.drawEllipse(QRectF(-r, -r, r * 2, r * 2))
