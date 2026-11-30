# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — WireItem.
QGraphicsItem that renders a drawn wire polyline on the canvas.
Scene coordinates are in mm.
"""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QGraphicsItem, QStyleOptionGraphicsItem, QWidget

from app.utils.theme import PAL
from app.models.net import WireSegmentData

# Visual constants
_WIRE_WIDTH_MM      = 0.35   # line width in mm (scene units)
_WIRE_CONFLICT_COLOR = QColor("#C8007E")   # ends in two different harnesses
_WIRE_HV_COLOR = QColor("#F07800")      # a conductor of an HV cable (orange, design log §107)
_WIRE_LOCKED_COLOR = QColor("#8A94A6")   # pre-wired conductors (§141)
_WIRE_OVERLAP_COLOR = QColor("#C62828")    # on top of another wire against the rule
_HIT_PADDING_MM     = 1.0    # extra hit area padding in mm

# Stacking: wires sit above the page and below components (z 5), labels and
# junction dots (z 2). A selected or hovered wire is lifted above the other
# wires, so where wires overlap its highlight is not painted over.
_Z_WIRE          = 1.0
_Z_WIRE_HOVERED  = 1.4
_Z_WIRE_SELECTED = 1.5


class WireItem(QGraphicsItem):
    """
    Renders a wire as an orthogonal polyline.
    Stores a reference to its WireSegmentData.
    """

    def __init__(
        self,
        segment: WireSegmentData,
        parent: QGraphicsItem | None = None,
    ) -> None:
        super().__init__(parent)
        self._segment = segment
        self._hovered = False
        self._harness_conflict = False
        self._conflict_tip = ""
        self._overlap = False       # lies on top of another wire against the rule
        self._overlap_tip = ""
        self.cable = ""             # "C001 / 2 BU" when the wire is a conductor of a cable
        self._hv = False            # a conductor of an HV cable: drawn orange
        # The leg (index of its first point) picked by the last click on the
        # wire; None when the whole wire is selected (e.g. from the tree).
        self.selected_leg: int | None = None

        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, True)
        self.setAcceptHoverEvents(True)
        self.setZValue(_Z_WIRE)   # above page background, below components

        self._path = QPainterPath()
        self._build_path()

    # ── Public API ────────────────────────────────────────────────────────────

    def set_colour(self, colour) -> None:
        """Its wire type's colour (View → Wire Colours, §170), or None: drawn as usual."""
        if getattr(self, "_colour", None) != colour:
            self._colour = colour
            self.update()

    @property
    def segment(self) -> WireSegmentData:
        return self._segment

    @property
    def segment_id(self) -> int:
        return self._segment.id

    @property
    def harness_conflict(self) -> bool:
        return self._harness_conflict

    def set_harness_conflict(self, conflict: bool, message: str = "") -> None:
        """Mark a wire whose ends are in different harnesses (drawn magenta)."""
        self._conflict_tip = message
        self._update_tip()
        if conflict != self._harness_conflict:
            self._harness_conflict = conflict
            self.update()

    @property
    def overlap(self) -> bool:
        return self._overlap

    def set_overlap(self, on: bool, message: str = "") -> None:
        """Mark a wire lying on top of another against the rule (drawn red, utils/wire_rules)."""
        self._overlap_tip = message
        self._update_tip()
        if on != self._overlap:
            self._overlap = on
            self.update()

    @property
    def hv(self) -> bool:
        return self._hv

    def set_cable(self, text: str, hv: bool) -> None:
        """The cable and conductor this wire is (or ""), and whether it is HV (orange)."""
        self.cable = text
        self._update_tip()
        if hv != self._hv:
            self._hv = hv
            self.update()

    def _update_tip(self) -> None:
        cable = f"Cable {self.cable}" if self.cable else ""
        self.setToolTip("\n".join(t for t in (cable, self._overlap_tip, self._conflict_tip) if t))

    def leg_at(self, pos: QPointF) -> int | None:
        """Index of the leg nearest pos (item coordinates), or None."""
        import math
        pts = self._segment.points
        best, best_d = None, float("inf")
        for i, (a, b) in enumerate(zip(pts, pts[1:])):
            dx, dy = b.x - a.x, b.y - a.y
            length2 = dx * dx + dy * dy
            t = 0.0 if length2 == 0 else max(0.0, min(1.0, ((pos.x() - a.x) * dx + (pos.y() - a.y) * dy) / length2))
            d = math.hypot(a.x + t * dx - pos.x(), a.y + t * dy - pos.y())
            if d < best_d:
                best, best_d = i, d
        return best

    @property
    def leg_count(self) -> int:
        return max(len(self._segment.points) - 1, 0)

    def update_points(self, segment: WireSegmentData) -> None:
        """Replace the underlying segment data and rebuild the path."""
        self._segment = segment
        self.selected_leg = None
        self.prepareGeometryChange()
        self._build_path()
        self.update()

    # ── Path building ─────────────────────────────────────────────────────────

    def _build_path(self) -> None:
        self._path = QPainterPath()
        pts = self._segment.points
        if not pts:
            return
        self._path.moveTo(QPointF(pts[0].x, pts[0].y))
        for pt in pts[1:]:
            self._path.lineTo(QPointF(pt.x, pt.y))

    # ── QGraphicsItem interface ───────────────────────────────────────────────

    def boundingRect(self) -> QRectF:
        pad = _HIT_PADDING_MM
        return self._path.boundingRect().adjusted(-pad, -pad, pad, pad)

    def shape(self):  # type: ignore[override]
        """Thick stroked shape for hit testing."""
        from PySide6.QtGui import QPainterPathStroker
        stroker = QPainterPathStroker()
        stroker.setWidth(_HIT_PADDING_MM * 2)
        stroker.setCapStyle(Qt.PenCapStyle.FlatCap)
        return stroker.createStroke(self._path)

    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionGraphicsItem,
        widget: QWidget | None = None,
    ) -> None:
        leg_only = self.isSelected() and self.selected_leg is not None and self.leg_count > 1
        if self.isSelected() and not leg_only:
            color = PAL.select
        elif self._hovered:
            color = PAL.wire_hover
        elif self._overlap:
            color = _WIRE_OVERLAP_COLOR
        elif self._harness_conflict:
            color = _WIRE_CONFLICT_COLOR
        elif self._hv:
            color = _WIRE_HV_COLOR
        else:
            color = PAL.wire

        if self._segment.locked:
            # Pre-wired (§141): a double line, grey unless selected / hovered / HV.
            if color == PAL.wire:
                color = _WIRE_LOCKED_COLOR
            for c, width in ((color, _WIRE_WIDTH_MM * 3.2), (PAL.canvas_bg, _WIRE_WIDTH_MM * 1.2)):
                pen = QPen(c, width)
                pen.setCapStyle(Qt.PenCapStyle.FlatCap)
                pen.setJoinStyle(Qt.PenJoinStyle.MiterJoin)
                painter.setPen(pen)
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawPath(self._path)
        elif color == PAL.wire and getattr(self, "_colour", None) is not None:
            # View → Wire Colours (§170): the wire type's colour inside a thin dark edge.
            for c, width in ((QColor("#303030"), _WIRE_WIDTH_MM * 2.4), (self._colour, _WIRE_WIDTH_MM * 1.5)):
                pen = QPen(c, width)
                pen.setCapStyle(Qt.PenCapStyle.RoundCap)
                pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
                painter.setPen(pen)
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawPath(self._path)
        else:
            pen = QPen(color, _WIRE_WIDTH_MM)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            pen.setCosmetic(False)
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPath(self._path)
        leg = self.selected_leg
        if leg_only and leg is not None and leg < self.leg_count:
            # Only the clicked leg is selected: Delete removes just that leg.
            a = self._segment.points[leg]
            b = self._segment.points[leg + 1]
            leg_pen = QPen(PAL.select, _WIRE_WIDTH_MM * 2.2)
            leg_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(leg_pen)
            painter.drawLine(QPointF(a.x, a.y), QPointF(b.x, b.y))

    # ── Hover ─────────────────────────────────────────────────────────────────

    def mousePressEvent(self, event) -> None:  # type: ignore[override]
        self.selected_leg = self.leg_at(event.pos())
        self.update()
        super().mousePressEvent(event)

    def _restack(self) -> None:
        self.setZValue(_Z_WIRE_SELECTED if self.isSelected()
                       else _Z_WIRE_HOVERED if self._hovered else _Z_WIRE)

    def itemChange(self, change, value):  # type: ignore[override]
        if change == QGraphicsItem.GraphicsItemChange.ItemSelectedHasChanged:
            if not value:
                self.selected_leg = None
            result = super().itemChange(change, value)
            self._restack()
            return result
        return super().itemChange(change, value)

    def hoverEnterEvent(self, event) -> None:  # type: ignore[override]
        self._hovered = True
        self._restack()
        self.update()
        super().hoverEnterEvent(event)

    def hoverLeaveEvent(self, event) -> None:  # type: ignore[override]
        self._hovered = False
        self._restack()
        self.update()
        super().hoverLeaveEvent(event)
