# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — harness sheet items (Phase 6).

HarnessNodeItem    — a connector (box with its designation) or a breakout
                     point (filled dot, BP1…). Movable; segments follow.
                     A connector or device with a top view (§163) shows
                     that instead of the box: real size, its cable side
                     where the segment ends, turned along the segment.
HarnessSegmentItem — the bundle between two nodes, labelled with its
                     designator and length. Line weight grows with the
                     number of wires routed through it. A segment with no
                     length yet is drawn dashed amber. On a 1:1 sheet with
                     the scale check on, a segment is green when drawn to
                     scale and red when not.
JumperLoopItem     — a jumper (both ends on one connector): a small loop on
                     top of the connector box, labelled with its length;
                     amber while it is the default ("Default — verify").
Scene units are mm.
"""

from __future__ import annotations

import math

from PySide6.QtCore import QLineF, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (
    QBrush, QColor, QFont, QFontMetricsF, QPainter, QPainterPath, QPainterPathStroker, QPen, QPolygonF,
    QTransform,
)
from PySide6.QtWidgets import (
    QGraphicsItem, QGraphicsObject, QStyleOptionGraphicsItem, QWidget,
)

from app.utils.theme import PAL
from app.models.harness import (
    NODE_BREAKOUT, NODE_CONNECTOR, NODE_DEVICE, NODE_SPLICE, HarnessNodeData, HarnessSegmentData, WireRoute,
)

_SPLICE_HALF = 1.8   # mm — half the diamond's diagonal

SEGMENT_NORMAL = QColor("#333333")   # classic; drawn with PAL.segment (View → Appearance)
SEGMENT_UNSET = QColor("#D08000")      # no length typed yet
SEGMENT_TO_SCALE = QColor("#1E8E3E")   # 1:1 sheet, drawn length matches
SEGMENT_OFF_SCALE = QColor("#C62828")  # 1:1 sheet, drawn length differs

_DESIG_FONT_PX = 3.2
_SUB_FONT_PX = 2.2
_BOX_H = 7.0
_BOX_MIN_W = 12.0
_CONTACT_LEAD_MM = 7.0   # a test contact's lead, diamond to pin end (§176: turned away from its segment)
_BREAKOUT_R = 1.3
_HIT_MM = 2.0

STYLE_NORMAL, STYLE_UNSET, STYLE_TO_SCALE, STYLE_OFF_SCALE = "normal", "unset", "to_scale", "off_scale"
_STYLE_COLORS = {
    STYLE_NORMAL: SEGMENT_NORMAL, STYLE_UNSET: SEGMENT_UNSET,
    STYLE_TO_SCALE: SEGMENT_TO_SCALE, STYLE_OFF_SCALE: SEGMENT_OFF_SCALE,
}


def _font(px: float, bold: bool = False) -> QFont:
    f = QFont("Arial")
    f.setPixelSize(max(1, round(px)))   # pixel size = scene mm (see placement_item)
    f.setBold(bold)
    return f


_HV_OUTLINE = QColor("#F07800")   # an HV connector node: orange, no ⚡ (§107, §131)
_VIEW_PEN_MM = 0.12               # a top view's lines (§163)
_VIEW_TEXT_GAP = 0.8              # mm between a top view and its texts


def view_transform(attach: tuple[float, float, float, float] | None, w: float, h: float,
                   direction: tuple[float, float] | None, flip: bool) -> QTransform:
    """
    Picture → node: the attach point (the middle of the cable-side edge) on the
    node, the cable side facing `direction` (towards the segment); `flip`
    mirrors it across that line (seen from the other face).
    """
    import math
    ax, ay, dx, dy = attach if attach else (w, h / 2, 1.0, 0.0)
    if flip:
        r = ((dx * dx - dy * dy, 2 * dx * dy), (2 * dx * dy, dy * dy - dx * dx))
    else:
        r = ((1.0, 0.0), (0.0, 1.0))
    sx, sy = direction if direction and (direction[0] or direction[1]) else (dx, dy)
    theta = math.atan2(sy, sx) - math.atan2(dy, dx)
    c, s_ = math.cos(theta), math.sin(theta)
    m = ((c * r[0][0] - s_ * r[1][0], c * r[0][1] - s_ * r[1][1]),
         (s_ * r[0][0] + c * r[1][0], s_ * r[0][1] + c * r[1][1]))
    tx = -(m[0][0] * ax + m[0][1] * ay)
    ty = -(m[1][0] * ax + m[1][1] * ay)
    return QTransform(m[0][0], m[1][0], m[0][1], m[1][1], tx, ty)


class HarnessNodeItem(QGraphicsObject):
    """A connector or breakout point on a harness sheet."""

    moved = Signal(int)                         # node id, while dragging
    move_finished = Signal(int, float, float)   # node id, x, y (on release, if moved)

    def __init__(self, node: HarnessNodeData, parent: QGraphicsItem | None = None) -> None:
        super().__init__(parent)
        self._node = node
        self._press_pos: QPointF | None = None
        self._label_dir = QPointF(1, -1)   # breakout label: up-right unless set_label_direction
        self._desig_font = _font(_DESIG_FONT_PX, bold=True)
        self._sub_font = _font(_SUB_FONT_PX)
        self._view = None                  # its part's top view (part_views.StoredView), §163
        self._view_path: QPainterPath | None = None
        self._view_rect = QRectF()
        self._view_dir: tuple[float, float] | None = None
        # A test contact (§169): drawn as its contact, labelled with the pin it goes on.
        self._contact_on: str | None = None
        self._contact_gender = "unspecified"
        # Its lead points away from its segment (§176): the diamond, where the wire comes in, at the node.
        self._contact_dir: tuple[float, float] | None = None
        if node.instance_id is not None and node.node_type == NODE_CONNECTOR:
            from app.database.connection import db as _db
            r = _db.fetchone("SELECT c.component_type, ci.part_role FROM component_instances ci JOIN components c "
                             "ON c.id = ci.component_id WHERE ci.id = ?", (node.instance_id,))
            # One test point is drawn as its lead; a set (TP1) as a box standing for its test points (§176).
            if r is not None and r["component_type"] == "test_contact" and r["part_role"] == "contact":
                from app.database.contacts import where_on
                self._contact_on = where_on(node.instance_id)
                g = _db.fetchone("SELECT json_extract(c.attributes_json, '$.gender') AS g FROM component_instances ci "
                                 "JOIN components c ON c.id = ci.component_id WHERE ci.id = ?", (node.instance_id,))
                self._contact_gender = g["g"] if g is not None and g["g"] in ("male", "female") else "unspecified"
        self.setPos(QPointF(node.x, node.y))
        # A splice sits on its segment: it moves with the segment's ends and
        # with lengths, not by dragging.
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, node.node_type != NODE_SPLICE)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges, True)
        self.setZValue(3)
        if self.is_splice:
            self.setToolTip(f"Splice {node.designation}  {node.component_name}")
        elif self.is_reference:
            self.setToolTip(f"{node.designation}  {node.component_name}\n"
                            "Reference endpoint — in its vehicle section, not in this harness.")
        elif self.is_connector:
            self.setToolTip(f"{node.designation}  {node.component_name}")
        else:
            self.setToolTip(f"Breakout point {node.label}")

    # ── Data ──────────────────────────────────────────────────────────────────

    @property
    def node(self) -> HarnessNodeData:
        return self._node

    @property
    def node_id(self) -> int:
        return self._node.id

    @property
    def is_box(self) -> bool:
        """Drawn as a box: connectors and device references (not breakout points)."""
        return self._node.node_type not in (NODE_BREAKOUT, NODE_SPLICE)

    @property
    def is_connector(self) -> bool:
        return self.is_box and not self.is_reference

    @property
    def is_reference(self) -> bool:
        return self._node.node_type == NODE_DEVICE

    @property
    def is_splice(self) -> bool:
        return self._node.node_type == NODE_SPLICE

    def _diamond(self) -> QPainterPath:
        h = _SPLICE_HALF
        path = QPainterPath(QPointF(0, -h))
        for x, y in ((h, 0), (0, h), (-h, 0)):
            path.lineTo(QPointF(x, y))
        path.closeSubpath()
        return path

    def _splice_label_rect(self) -> QRectF:
        w = QFontMetricsF(self._desig_font).horizontalAdvance(self._node.display_name) + 1
        return QRectF(-w / 2, -_SPLICE_HALF - _DESIG_FONT_PX - 1.2, w, _DESIG_FONT_PX + 1)

    @property
    def instance_id(self) -> int | None:
        """For Ctrl+click cross-navigation (None for breakout points)."""
        return self._node.instance_id

    # ── Top view (§163) ───────────────────────────────────────────────────────

    @property
    def has_view(self) -> bool:
        return self.is_box and self._view_path is not None

    @property
    def view_direction(self) -> tuple[float, float] | None:
        return self._view_dir

    def set_top_view(self, view, direction: tuple[float, float] | None = None) -> None:
        """Show the part's top view (None: the box), its cable side towards `direction`."""
        from app.canvas.view_drawing import view_path
        self.prepareGeometryChange()
        self._view = view if self.is_box else None
        self._view_dir = direction
        if self._view is None:
            self._view_path, self._view_rect = None, QRectF()
        else:
            t = view_transform(view.attach, view.w, view.h, direction, self._node.view_flip)
            self._view_path = t.map(view_path(view.lines))
            self._view_rect = t.mapRect(QRectF(0, 0, view.w, view.h))
        self.update()

    def set_view_direction(self, direction: tuple[float, float] | None) -> None:
        if self.is_test_contact:
            self.set_contact_direction(direction)
        elif self._view is not None and direction != self._view_dir:
            self.set_top_view(self._view, direction)

    # ── A test contact's lead (§176: it turns with its segment) ──────────────

    def set_contact_direction(self, direction: tuple[float, float] | None) -> None:
        """Where its segment goes from it; the lead points the other way (None: to the right)."""
        if direction == self._contact_dir:
            return
        self.prepareGeometryChange()
        self._contact_dir = direction
        self.update()

    def _contact_way(self) -> QPointF:
        """The unit direction from the diamond to the pin end: away from the segment."""
        d = self._contact_dir
        if not d or (abs(d[0]) < 1e-9 and abs(d[1]) < 1e-9):
            return QPointF(1.0, 0.0)
        length = (d[0] ** 2 + d[1] ** 2) ** 0.5
        return QPointF(-d[0] / length, -d[1] / length)

    def _contact_lead_rect(self) -> QRectF:
        """The lead from the diamond (at the node) to the pin end, as a rect around both, in item mm."""
        tip = self._contact_way() * _CONTACT_LEAD_MM
        r = QRectF(QPointF(0, 0), tip).normalized()
        return r.adjusted(-1.5, -1.5, 1.5, 1.5)

    def _contact_upright(self) -> bool:
        """The lead points up or down (its segment comes from above or below): texts go beside it."""
        way = self._contact_way()
        return abs(way.y()) > abs(way.x())

    def _contact_desig_rect(self) -> QRectF:
        w = QFontMetricsF(self._desig_font).horizontalAdvance(self._node.display_name) + 1
        r = self._contact_lead_rect()
        if self._contact_upright():          # beside the lead, clear of a segment coming from above / below
            return QRectF(r.right() + 0.3, r.center().y() - _DESIG_FONT_PX - 0.6, w, _DESIG_FONT_PX + 1)
        return QRectF(r.center().x() - w / 2, r.top() - _DESIG_FONT_PX - 1.0, w, _DESIG_FONT_PX + 1)

    def _contact_sub_rect(self) -> QRectF:
        w = QFontMetricsF(self._sub_font).horizontalAdvance(self._sub_text()) + 2
        r = self._contact_lead_rect()
        if self._contact_upright():
            return QRectF(r.right() + 0.3, r.center().y() + 0.6, w, _SUB_FONT_PX + 1)
        return QRectF(r.center().x() - w / 2, r.bottom() + 0.2, w, _SUB_FONT_PX + 1)

    def set_flip(self, flip: bool) -> None:
        self._node.view_flip = flip
        if self._view is not None:
            self.set_top_view(self._view, self._view_dir)

    def _view_desig_rect(self) -> QRectF:
        w = QFontMetricsF(self._desig_font).horizontalAdvance(self._node.display_name) + 1
        r = self._view_rect
        return QRectF(r.center().x() - w / 2, r.top() - _VIEW_TEXT_GAP - _DESIG_FONT_PX - 1, w, _DESIG_FONT_PX + 1)

    def _view_sub_rect(self) -> QRectF:
        w = QFontMetricsF(self._sub_font).horizontalAdvance(self._sub_text()) + 2
        r = self._view_rect
        return QRectF(r.center().x() - w / 2, r.bottom() + _VIEW_TEXT_GAP, w, _SUB_FONT_PX + 1)

    # ── Geometry ──────────────────────────────────────────────────────────────

    def _box(self) -> QRectF:
        w = max(_BOX_MIN_W, QFontMetricsF(self._desig_font).horizontalAdvance(self._node.display_name) + 4)
        return QRectF(-w / 2, -_BOX_H / 2, w, _BOX_H)

    @property
    def is_test_contact(self) -> bool:
        return self._contact_on is not None

    def _sub_text(self) -> str:
        if self.is_test_contact:
            return f"→ {self._contact_on}" if self._contact_on else f"{self._node.component_name} — on no pin"
        return self._node.component_name + ("  (ref)" if self.is_reference else "")

    def _sub_rect(self) -> QRectF:
        w = QFontMetricsF(self._sub_font).horizontalAdvance(self._sub_text()) + 2
        return QRectF(-w / 2, _BOX_H / 2 + 0.3, w, _SUB_FONT_PX + 1)

    def set_label_direction(self, dx: float, dy: float) -> None:
        """Which diagonal the breakout label sits on (signs of dx, dy), away from segments."""
        self.prepareGeometryChange()
        self._label_dir = QPointF(1 if dx >= 0 else -1, 1 if dy >= 0 else -1)
        self.update()

    def _bp_label_rect(self) -> QRectF:
        w = QFontMetricsF(self._sub_font).horizontalAdvance(self._node.label) + 1
        h = _SUB_FONT_PX + 1
        gap = _BREAKOUT_R + 0.4
        x = gap if self._label_dir.x() > 0 else -gap - w
        y = -gap - h if self._label_dir.y() < 0 else gap
        return QRectF(x, y, w, h)

    def boundingRect(self) -> QRectF:
        if self.is_splice:
            h = _SPLICE_HALF + 0.4
            return QRectF(-h, -h, 2 * h, 2 * h).united(self._splice_label_rect())
        if self.has_view:
            return (self._view_rect.united(self._view_desig_rect()).united(self._view_sub_rect())
                    .adjusted(-0.5, -0.5, 0.5, 0.5))
        if self.is_test_contact:
            return (self._contact_lead_rect().united(self._contact_desig_rect()).united(self._contact_sub_rect())
                    .adjusted(-0.5, -0.5, 0.5, 0.5))
        if self.is_box:
            return self._box().united(self._sub_rect()).adjusted(-0.5, -0.5, 0.5, 0.5)
        r = _BREAKOUT_R + 0.5
        return QRectF(-r, -r, 2 * r, 2 * r).united(self._bp_label_rect())

    def shape(self) -> QPainterPath:  # type: ignore[override]
        path = QPainterPath()
        if self.is_splice:
            return self._diamond()
        if self.has_view:
            path.addRect(self._view_rect.adjusted(-0.5, -0.5, 0.5, 0.5))
        elif self.is_test_contact:
            path.addRect(self._contact_lead_rect())
            path.addRect(self._contact_desig_rect())
        elif self.is_box:
            path.addRect(self._box())
        else:
            r = _BREAKOUT_R + 0.7   # a little larger than drawn: easier to grab
            path.addEllipse(QPointF(0, 0), r, r)
        return path

    def paint(self, painter: QPainter, option: QStyleOptionGraphicsItem,
              widget: QWidget | None = None) -> None:
        sel = self.isSelected()
        if self.is_splice:
            colour = PAL.select if sel else PAL.splice
            painter.setPen(QPen(colour, 0.2))
            painter.setBrush(QBrush(colour))
            painter.drawPath(self._diamond())
            painter.setPen(PAL.text)
            painter.setFont(self._desig_font)
            painter.drawText(self._splice_label_rect(), Qt.AlignmentFlag.AlignCenter,
                             self._node.display_name)
            return
        if self.has_view and self._view_path is not None:
            colour = (PAL.select if sel else PAL.ref_border if self.is_reference
                      else _HV_OUTLINE if self._node.hv else PAL.comp_border)
            pen = QPen(colour, _VIEW_PEN_MM * (2 if sel else 1))
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPath(self._view_path)
            painter.setPen(PAL.text)
            painter.setFont(self._desig_font)
            painter.drawText(self._view_desig_rect(), Qt.AlignmentFlag.AlignCenter, self._node.display_name)
            painter.setPen(PAL.subtext)
            painter.setFont(self._sub_font)
            painter.drawText(self._view_sub_rect(), Qt.AlignmentFlag.AlignCenter, self._sub_text())
            return
        if self.is_test_contact:
            # The wire's end as on the logical sheet (§171): a violet lead from an open diamond to a
            # female half-circle / male bar (an arrow tip when unspecified); the pin it goes on below.
            colour = PAL.select if sel else QColor("#7A3DB8")
            pen = QPen(colour, 0.4)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.save()
            way = self._contact_way()              # the lead, drawn along +x, turned away from its segment
            painter.rotate(math.degrees(math.atan2(way.y(), way.x())))
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            y = 0.0
            d = 1.0
            start, tip = QPointF(d, y), QPointF(_CONTACT_LEAD_MM, y)
            if self._contact_gender == "female":
                painter.drawLine(start, tip - QPointF(1.3, 0))
                painter.drawArc(QRectF(tip.x() - 1.3, y - 1.3, 2.6, 2.6), 90 * 16, 180 * 16)
            elif self._contact_gender == "male":
                painter.drawLine(start, tip - QPointF(2.0, 0))
                bar = QPen(colour, 1.1)
                bar.setCapStyle(Qt.PenCapStyle.FlatCap)
                painter.setPen(bar)
                painter.drawLine(tip - QPointF(2.0, 0), tip)
                painter.setPen(pen)
            else:
                painter.drawLine(start, tip - QPointF(1.6, 0))
                painter.setBrush(QBrush(colour))
                painter.drawPolygon(QPolygonF([tip, tip - QPointF(1.8, 1.0), tip - QPointF(1.8, -1.0)]))
            c = QPointF(0.0, y)
            painter.setBrush(QBrush(QColor("#FFFFFF")))
            painter.drawPolygon(QPolygonF([c + QPointF(d, 0), c + QPointF(0, d), c + QPointF(-d, 0), c + QPointF(0, -d)]))
            painter.restore()
            painter.setPen(PAL.text)                # the texts stay level: above / below the lead, or beside it
            painter.setFont(self._desig_font)
            painter.drawText(self._contact_desig_rect(), Qt.AlignmentFlag.AlignCenter, self._node.display_name)
            painter.setPen(PAL.subtext)
            painter.setFont(self._sub_font)
            painter.drawText(self._contact_sub_rect(), Qt.AlignmentFlag.AlignCenter, self._sub_text())
            return
        if self.is_box:
            border = PAL.ref_border if self.is_reference else _HV_OUTLINE if self._node.hv else PAL.comp_border
            pen = QPen(PAL.select if sel else border, 0.6 if self._node.hv else 0.4)
            if self.is_reference:
                pen.setStyle(Qt.PenStyle.DashLine)
            painter.setPen(pen)
            painter.setBrush(QBrush(PAL.ref_fill if self.is_reference else PAL.comp_fill))
            painter.drawRect(self._box())
            painter.setPen(PAL.text)
            painter.setFont(self._desig_font)
            painter.drawText(self._box(), Qt.AlignmentFlag.AlignCenter, self._node.display_name)
            painter.setPen(PAL.subtext)
            painter.setFont(self._sub_font)
            painter.drawText(self._sub_rect(), Qt.AlignmentFlag.AlignCenter, self._sub_text())
        else:
            colour = PAL.select if sel else PAL.breakout
            painter.setPen(QPen(colour, 0.2))
            painter.setBrush(QBrush(colour))
            painter.drawEllipse(QPointF(0, 0), _BREAKOUT_R, _BREAKOUT_R)
            painter.setPen(PAL.subtext)
            painter.setFont(self._sub_font)
            painter.drawText(self._bp_label_rect(), Qt.AlignmentFlag.AlignLeft, self._node.label)

    # ── Moving ────────────────────────────────────────────────────────────────

    def apply_text_scale(self) -> None:
        """Sheet → Text Size…: the box / dot and its names grow about the node's centre."""
        self.setScale(getattr(self.scene(), "text_scale", 1.0) if self.scene() is not None else 1.0)

    def itemChange(self, change, value):  # type: ignore[override]
        if change == QGraphicsItem.GraphicsItemChange.ItemSceneHasChanged:
            self.apply_text_scale()
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionChange and self.scene():
            g = getattr(self.scene(), "snap_grid_mm", 0) or 0
            if g > 0:
                return QPointF(round(value.x() / g) * g, round(value.y() / g) * g)
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged:
            self._node.x, self._node.y = self.pos().x(), self.pos().y()
            self.moved.emit(self._node.id)
        return super().itemChange(change, value)

    def mousePressEvent(self, event) -> None:  # type: ignore[override]
        self._press_pos = QPointF(self.pos())
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # type: ignore[override]
        super().mouseReleaseEvent(event)
        if self._press_pos is not None and self._press_pos != self.pos():
            self.move_finished.emit(self._node.id, self._node.x, self._node.y)
        self._press_pos = None


class HarnessSegmentItem(QGraphicsItem):
    """A segment line between two nodes, with its designator and length."""

    def __init__(self, segment: HarnessSegmentData, a: QPointF, b: QPointF,
                 parent: QGraphicsItem | None = None) -> None:
        super().__init__(parent)
        self._seg = segment
        self._line = QLineF(a, b)
        self._style = STYLE_UNSET if segment.length_mm is None else STYLE_NORMAL
        self._wire_count = 0
        self.hv = False        # an HV cable runs through it: drawn orange (design log §107)
        self._font = _font(_SUB_FONT_PX)
        self._k = 1.0          # text size (Sheet → Text Size…); the line keeps its width
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, True)
        self.setZValue(1)

    def apply_text_scale(self) -> None:
        self.prepareGeometryChange()
        self._k = getattr(self.scene(), "text_scale", 1.0) if self.scene() is not None else 1.0
        self.update()

    def itemChange(self, change, value):  # type: ignore[override]
        if change == QGraphicsItem.GraphicsItemChange.ItemSceneHasChanged:
            self.apply_text_scale()
        return super().itemChange(change, value)

    # ── Data ──────────────────────────────────────────────────────────────────

    @property
    def segment(self) -> HarnessSegmentData:
        return self._seg

    @property
    def segment_id(self) -> int:
        return self._seg.id

    @property
    def style(self) -> str:
        return self._style

    @property
    def wire_count(self) -> int:
        return self._wire_count

    @property
    def line(self) -> QLineF:
        return QLineF(self._line)

    def set_ends(self, a: QPointF, b: QPointF) -> None:
        self.prepareGeometryChange()
        self._line = QLineF(a, b)

    def set_state(self, segment: HarnessSegmentData, style: str, wire_count: int, hv: bool = False) -> None:
        self.prepareGeometryChange()
        self._seg, self._style, self._wire_count, self.hv = segment, style, wire_count, hv
        self.update()

    def label_text(self) -> str:
        length = f"{self._seg.length_mm:g} mm" if self._seg.length_mm is not None else "length not set"
        return f"{self._seg.label}  {length}"

    def pen_width(self) -> float:
        """Bundle thickness: grows with the number of wires routed through."""
        return min(3.0, 0.6 + 0.15 * self._wire_count)

    # ── Geometry ──────────────────────────────────────────────────────────────

    def _label_rect(self) -> QRectF:
        mid = self._line.pointAt(0.5)
        fm = QFontMetricsF(self._font)
        k = self._k
        w, h = (fm.horizontalAdvance(self.label_text()) + 1) * k, (_SUB_FONT_PX + 1) * k
        # Offset the label perpendicular to the line, away from it.
        length = self._line.length() or 1.0
        nx, ny = -self._line.dy() / length, self._line.dx() / length
        if ny > 0 or (ny == 0 and nx > 0):
            nx, ny = -nx, -ny   # always to the upper side
        # Clear of the line: half the box's extent along the normal, plus a gap.
        off = 1.0 + self.pen_width() / 2 + abs(nx) * w / 2 + abs(ny) * h / 2
        cx, cy = mid.x() + nx * off, mid.y() + ny * off
        return QRectF(cx - w / 2, cy - h / 2, w, h)

    def _line_path(self) -> QPainterPath:
        path = QPainterPath(self._line.p1())
        path.lineTo(self._line.p2())
        return path

    def boundingRect(self) -> QRectF:
        pad = max(_HIT_MM, self.pen_width())
        r = QRectF(self._line.p1(), self._line.p2()).normalized().adjusted(-pad, -pad, pad, pad)
        return r.united(self._label_rect())

    def shape(self) -> QPainterPath:  # type: ignore[override]
        stroker = QPainterPathStroker()
        stroker.setWidth(max(_HIT_MM * 2, self.pen_width()))
        path = stroker.createStroke(self._line_path())
        path.addRect(self._label_rect())
        return path

    def paint(self, painter: QPainter, option: QStyleOptionGraphicsItem,
              widget: QWidget | None = None) -> None:
        if self.isSelected():
            colour = PAL.select
        elif self.hv and self._style in (STYLE_NORMAL, STYLE_UNSET):   # the scale check's colours win
            colour = _HV_SEGMENT
        else:
            colour = PAL.segment if self._style == STYLE_NORMAL else _STYLE_COLORS[self._style]
        pen = QPen(colour, self.pen_width())
        pen.setCapStyle(Qt.PenCapStyle.FlatCap)
        if self._style == STYLE_UNSET:
            pen.setStyle(Qt.PenStyle.DashLine)
        painter.setPen(pen)
        painter.drawLine(self._line)
        painter.setPen(colour if self._style != STYLE_NORMAL else PAL.subtext)
        painter.setFont(self._font)
        rect, k = self._label_rect(), self._k
        painter.save()
        painter.translate(rect.topLeft())
        painter.scale(k, k)
        painter.drawText(QRectF(0, 0, rect.width() / k, rect.height() / k),
                         Qt.AlignmentFlag.AlignCenter, self.label_text())
        painter.restore()


_HV_SEGMENT = QColor("#F07800")     # carries an HV cable

_JUMPER_BLOCKED = QColor("#888888")
_LOOP_W = 1.6     # mm — distance between the loop's two feet
_LOOP_H = 3.2     # mm — loop height above the box


class JumperLoopItem(QGraphicsItem):
    """
    One jumper, drawn as a loop standing on the top edge of its connector
    box (a child of the HarnessNodeItem, so it moves with it). Not
    selectable: a press on it drags the connector; double-click and
    right-click go to the harness editor.
    """

    def __init__(self, route: WireRoute, wire_label: str, parent: HarnessNodeItem,
                 x_offset: float = 0.0) -> None:
        super().__init__(parent)
        self.route = route
        self.wire_label = wire_label
        self._font = _font(_SUB_FONT_PX)
        self._base_y = -_BOX_H / 2
        self.setPos(QPointF(x_offset, 0))
        self.setZValue(1)

    @property
    def connection_id(self) -> int:
        return min(self.route.connection_ids) if self.route.connection_ids else 0

    def label_text(self) -> str:
        return f"{self.route.length_mm:g} mm" if self.route.length_mm is not None else "—"

    def label_width(self) -> float:
        return QFontMetricsF(self._font).horizontalAdvance(self.label_text()) + 1

    def colour(self) -> QColor:
        if self.route.length_mm is None:
            return _JUMPER_BLOCKED
        return SEGMENT_UNSET if self.route.needs_verify else PAL.segment

    def _loop_path(self) -> QPainterPath:
        y0, h, w = self._base_y, _LOOP_H, _LOOP_W / 2
        path = QPainterPath(QPointF(-w, y0))
        path.cubicTo(QPointF(-w - 1.6, y0 - h * 1.3), QPointF(w + 1.6, y0 - h * 1.3), QPointF(w, y0))
        return path

    def _label_rect(self) -> QRectF:
        w, h = self.label_width(), _SUB_FONT_PX + 1
        return QRectF(-w / 2, self._base_y - _LOOP_H - h - 0.2, w, h)

    def boundingRect(self) -> QRectF:
        return self._loop_path().boundingRect().adjusted(-0.4, -0.4, 0.4, 0.4).united(self._label_rect())

    def shape(self) -> QPainterPath:  # type: ignore[override]
        path = QPainterPath()
        path.addRect(self.boundingRect())
        return path

    def paint(self, painter: QPainter, option: QStyleOptionGraphicsItem,
              widget: QWidget | None = None) -> None:
        colour = self.colour()
        pen = QPen(colour, 0.35)
        if self.route.needs_verify:
            pen.setStyle(Qt.PenStyle.DashLine)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(self._loop_path())
        painter.setPen(colour)
        painter.setFont(self._font)
        painter.drawText(self._label_rect(), Qt.AlignmentFlag.AlignCenter, self.label_text())
