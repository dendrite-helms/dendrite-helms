# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — SheetPortItem.
Arrow-flag drawn on the canvas for inter-sheet connections.
Matching port_name on different sheets = electrically connected.

The port's look (design log §121, §123, §124): a 2 mm black lead from the
connection point, then a 2 × 2 mm triangle, in both styles (classic purple,
refined light grey), after the user's example: "in" points at the wire,
"out" away from it, "both" is a diamond.
The net it carries is written above the wire, next to where the wire leaves
the port. On the far side, per port, either the zones of its matching ports
on the other sheets ("3.F8, 4.B2"; hover: "Power & Signals / F8") or its
port name — with no matching port, the port name in grey. Text stays
upright; on a vertical wire it reads bottom to top. While no wire reaches
it, its connection point is marked with a small open circle (§122), so an
"in" and an "out" port can be told apart on their own.

Where the two texts go follows the sheet port symbol layout (§125, §129):
moved along the wire (dx, away from the connection point) and across it
(dy, negative = the net name's side, kept so when the port is turned).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.database.symbol_layouts import SymbolLayout

from dataclasses import replace

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (
    QGraphicsItem, QGraphicsObject, QStyleOptionGraphicsItem, QWidget,
)

from app.canvas import text_layout as tl
from app.models.net import PORT_SHOWS_ZONE, SheetPortData
from app.utils import theme
from app.utils.theme import PAL

_LEAD_MM         = 2.0     # the black line from the connection point to the triangle
_LEAD_WIDTH_MM   = 0.35    # as thick as a wire
_SYMBOL_W_MM     = 2.0     # the triangle's length along the wire (fixed: the text is outside it)
_SYMBOL_H_MM     = 2.0     # its height across the wire
_FONT_SIZE_MM    = 2.2     # classic text
_R_TEXT_MM       = 1.8     # refined text
_GAP_MM          = 0.8     # symbol → far-side text
_NET_GAP_MM      = 0.6     # net name: off the port end, and above the wire
_MARK_R_MM       = 0.4     # the open circle at the connection point, with no wire on it

_DIR_ICONS = {"in": "◀", "out": "▶", "bidir": "◆"}


class SheetPortItem(QGraphicsObject):
    """
    A moveable sheet port / inter-sheet connector on the canvas.
    Direction: 'in' draws arrow pointing left (signal enters),
               'out' points right, 'bidir' is diamond.
    """

    move_finished = Signal(int, float, float)  # id, x_mm, y_mm (on mouse release / rotate)
    edit_requested = Signal(int)                # port id (double-click)

    def __init__(
        self,
        port_data: SheetPortData,
        parent: QGraphicsItem | None = None,
    ) -> None:
        super().__init__(parent)
        self._data = port_data
        # The matching ports' zones: [("3.F8", "Power & Signals / F8")] (set_references).
        self._refs: list[tuple[str, str]] = []
        self._on_wire = True               # set_on_wire: else its connection point is marked
        self.layout_override: "SymbolLayout | None" = None        # a SymbolLayout to draw with instead (layout preview)

        self.setPos(QPointF(port_data.x, port_data.y))
        # Rotated about its connection point (the item origin), so it stays on its wire.
        self.setRotation(port_data.rotation % 360.0)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges, True)
        self.setZValue(3)

        self._name_font = theme.mm_font(bold=True)
        self._net_font = theme.mm_font()
        self._update_tooltip()

    @property
    def port_data(self) -> SheetPortData:
        return self._data

    def rotate_clockwise(self) -> None:
        """R: 90° clockwise about the connection point; saved via move_finished."""
        self._data.rotation = (self._data.rotation + 90.0) % 360.0
        self.setRotation(self._data.rotation)
        self.prepareGeometryChange()           # the texts move to stay upright
        self.move_finished.emit(self._data.id, self._data.x, self._data.y)

    def flip(self, axis: str) -> None:
        """
        Y: flip left/right; X: flip top/bottom — about the connection point.
        The arrow is symmetric along its own axis, so a flip across that axis
        changes nothing, and a flip across the other is a half turn.
        """
        horizontal = round(self._data.rotation % 180.0) == 0
        if (axis == "y") == horizontal:
            self._data.rotation = (self._data.rotation + 180.0) % 360.0
            self.setRotation(self._data.rotation)
            self.prepareGeometryChange()
            self.move_finished.emit(self._data.id, self._data.x, self._data.y)

    def refresh(self) -> None:
        """Redraw after the port's name, net, direction or what it shows changed."""
        self.prepareGeometryChange()
        self._update_tooltip()
        self.update()

    def set_references(self, refs: list[tuple[str, str]]) -> None:
        """The matching ports' zones (net_queries.port_references)."""
        if refs != self._refs:
            self._refs = list(refs)
            self.refresh()

    @property
    def references(self) -> list[tuple[str, str]]:
        return list(self._refs)

    def set_on_wire(self, on_wire: bool) -> None:
        """Whether a wire reaches the port; if not, its connection point is marked."""
        if on_wire != self._on_wire:
            self._on_wire = on_wire
            self.prepareGeometryChange()
            self.update()

    @property
    def on_wire(self) -> bool:
        return self._on_wire

    def mouseDoubleClickEvent(self, event) -> None:  # type: ignore[override]
        self.edit_requested.emit(self._data.id)
        event.accept()

    def restyle(self) -> None:
        """View → Appearance changed: new shape and size."""
        self.prepareGeometryChange()
        self.update()

    # ── What is written ───────────────────────────────────────────────────────

    def far_text(self) -> tuple[str, bool]:
        """
        The far side's text and whether it is the plain port name: the zones of
        the matching ports, or the port name (chosen per port; also when there
        is no matching port).
        """
        if self._data.shows == PORT_SHOWS_ZONE and self._refs:
            return ", ".join(short for short, _long in self._refs), False
        return self._data.port_name, True

    def net_text(self) -> str:
        """The net it carries, written above the wire ('' with none yet)."""
        return self._data.net_name.strip()

    def _update_tooltip(self) -> None:
        lines = [f"Sheet port {self._data.port_name}"]
        if self.net_text():
            lines.append(f"Net: {self.net_text()}")
        if self._refs:
            lines += [f"→ {long}" for _short, long in self._refs]
        else:
            lines.append("No matching port on another sheet")
        self.setToolTip("\n".join(lines))

    # ── Geometry ──────────────────────────────────────────────────────────────

    def _size(self) -> float:
        return _R_TEXT_MM if theme.refined() else _FONT_SIZE_MM

    def _symbol_w(self) -> float:
        """From the connection point to the triangle's far end: the lead and the triangle."""
        return _LEAD_MM + _SYMBOL_W_MM

    def _symbol_h(self) -> float:
        return _SYMBOL_H_MM

    def _upright_flip(self) -> bool:
        """At 90° … 270° the text is turned a half turn to stay readable."""
        return 90.0 <= self._data.rotation % 360.0 < 270.0

    def _style(self, key: str):
        """The text's layout style; turned upright, across the wire is the other way locally."""
        if self.layout_override is not None:
            style = self.layout_override.text(key)
        else:
            from app.database.symbol_layouts import layout_for
            style = layout_for("sheet_port").text(key)
        return replace(style, dy=-style.dy) if self._upright_flip() and style.dy else style

    def _far_rect(self) -> QRectF:
        """The far-side text: just past the symbol, centred on the wire's line."""
        text, plain = self.far_text()
        size = self._size()
        w = theme.text_width_mm(self._name_font if plain else self._net_font, size, text) + 0.3
        h = size * 1.5
        return tl.styled_rect(QRectF(self._symbol_w() + _GAP_MM, -h / 2, w, h),
                              Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, self._style("far"))[0]

    def _net_rect(self) -> QRectF:
        """
        The net name: on the wire's side of the port (negative x), just off its
        end, above the wire. Turned upright (rotation 90 … 270) the half turn
        also swaps the sides, so it is placed below the axis then.
        """
        text = self.net_text()
        size = self._size()
        w = theme.text_width_mm(self._net_font, size, text) + 0.3 if text else 0.0
        h = size * 1.4
        y = _NET_GAP_MM if self._upright_flip() else -_NET_GAP_MM - h
        flags = Qt.AlignmentFlag.AlignRight | (Qt.AlignmentFlag.AlignTop if self._upright_flip()
                                               else Qt.AlignmentFlag.AlignBottom)
        return tl.styled_rect(QRectF(-_NET_GAP_MM - w, y, w, h), flags, self._style("net"))[0]

    def text_rects(self) -> dict[str, QRectF]:
        """Layout preview: each text's rect in local mm, shown or not."""
        return {"net": self._net_rect(), "far": self._far_rect()}

    # The symbol: a triangle (or a diamond), by direction.

    def _r_parts(self) -> tuple[str, str]:
        """(port name, net) — what the port is called and carries."""
        return self._data.port_name, self.net_text()

    def _r_outline(self) -> QPolygonF:
        """
        The triangle (both styles), past the lead: in — pointing at the wire;
        out — away; both — a diamond.
        """
        a, w, h = _LEAD_MM, _SYMBOL_W_MM, _SYMBOL_H_MM / 2
        d = self._data.direction
        if d == "in":
            pts = [QPointF(a, 0), QPointF(a + w, -h), QPointF(a + w, h)]
        elif d == "out":
            pts = [QPointF(a, -h), QPointF(a + w, 0), QPointF(a, h)]
        else:
            pts = [QPointF(a, 0), QPointF(a + w / 2, -h), QPointF(a + w, 0), QPointF(a + w / 2, h)]
        return QPolygonF(pts)

    def boundingRect(self) -> QRectF:
        h = self._symbol_h()
        rect = QRectF(0, -h / 2, self._symbol_w(), h)
        if self._style("far").shown:
            rect = rect.united(self._far_rect())
        if self.net_text() and self._style("net").shown:
            rect = rect.united(self._net_rect())
        if not self._on_wire:
            r = _MARK_R_MM
            rect = rect.united(QRectF(-r, -r, 2 * r, 2 * r))
        return rect.adjusted(-0.4, -0.4, 0.4, 0.4)

    # ── Paint ─────────────────────────────────────────────────────────────────

    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionGraphicsItem,
        widget: QWidget | None = None,
    ) -> None:
        sel = self.isSelected()
        lead = QPen(PAL.text, _LEAD_WIDTH_MM)          # the black lead, where the wire connects
        lead.setCosmetic(False)
        lead.setCapStyle(Qt.PenCapStyle.FlatCap)
        painter.setPen(lead)
        painter.drawLine(QPointF(0, 0), QPointF(_LEAD_MM, 0))
        pen = QPen(PAL.select if sel and theme.refined() else PAL.port_line,
                   0.22 if theme.refined() else 0.3)
        pen.setCosmetic(False)
        pen.setJoinStyle(Qt.PenJoinStyle.MiterJoin)
        painter.setPen(pen)
        painter.setBrush(QBrush(PAL.port_fill_sel if sel else PAL.port_fill))
        painter.drawPolygon(self._r_outline())

        if not self._on_wire:                         # where a wire is to connect
            mark = QPen(PAL.select if sel else PAL.port_line, 0.25)
            mark.setCosmetic(False)
            painter.setPen(mark)
            painter.setBrush(QBrush(PAL.port_fill))
            painter.drawEllipse(QPointF(0, 0), _MARK_R_MM, _MARK_R_MM)

        size = self._size()
        flip = self._upright_flip()
        text, plain = self.far_text()
        far, net = self._style("far"), self._style("net")
        if far.shown:
            painter.setPen(PAL.subtext if plain and self._data.shows == PORT_SHOWS_ZONE else PAL.port_text)
            self._draw_upright(painter, self._far_rect(), text, self._name_font if plain else self._net_font,
                               size * far.size, Qt.AlignmentFlag.AlignRight if flip else Qt.AlignmentFlag.AlignLeft)
        if self.net_text() and net.shown:
            painter.setPen(PAL.label_text)
            self._draw_upright(painter, self._net_rect(), self.net_text(), self._net_font, size * net.size,
                               Qt.AlignmentFlag.AlignLeft if flip else Qt.AlignmentFlag.AlignRight)

    def _draw_upright(self, painter: QPainter, rect: QRectF, text: str, font, size: float, align) -> None:
        """Drawing convention: upright text, vertical text reading bottom to top."""
        flags = align | Qt.AlignmentFlag.AlignVCenter
        if self._upright_flip():
            painter.save()
            painter.translate(rect.center())
            painter.rotate(180.0)
            painter.translate(-rect.center())
            theme.draw_text_mm(painter, rect, flags, text, font, size)
            painter.restore()
        else:
            theme.draw_text_mm(painter, rect, flags, text, font, size)

    # ── Position tracking ─────────────────────────────────────────────────────

    def itemChange(self, change, value):  # type: ignore[override]
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionChange:
            scene = self.scene()
            # Dragged (alone or with a selection): the connection point steps on the
            # snap grid, like a connector's first pin. Loading and set positions stay exact.
            g = getattr(scene, "snap_grid_mm", 0) or 0
            if scene is not None and scene.mouseGrabberItem() is not None and g > 0:
                return QPointF(round(value.x() / g) * g, round(value.y() / g) * g)
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged:
            pos = self.pos()
            self._data.x = pos.x()
            self._data.y = pos.y()
        elif change == QGraphicsItem.GraphicsItemChange.ItemSceneHasChanged:
            self.apply_text_scale()
        return super().itemChange(change, value)

    def apply_text_scale(self) -> None:
        """Own text size if set, else the sheet's; scaled about where it sits on its wire."""
        own = self._data.text_scale
        sheet = getattr(self.scene(), "text_scale", 1.0) if self.scene() is not None else 1.0
        self.setScale(own if own else sheet)

    @property
    def text_scale(self) -> float | None:
        return self._data.text_scale

    def set_own_text_scale(self, scale: float | None) -> None:
        self._data.text_scale = scale
        self.apply_text_scale()

    def mouseReleaseEvent(self, event) -> None:  # type: ignore[override]
        super().mouseReleaseEvent(event)
        self.move_finished.emit(self._data.id, self._data.x, self._data.y)
