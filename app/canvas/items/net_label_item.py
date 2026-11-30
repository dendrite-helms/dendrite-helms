# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — NetLabelItem.
Text flag drawn on a wire: the net name, and under it the wire type of the
wire it sits on (when one is set). Classic style: a green box on a leader;
refined style (View → Appearance): one line of plain text just above the
wire — the net name, then in grey the wire's ID and its type without the
"WIRE-" prefix (e.g. "IGN_FEED  W002 · 1.0mm²-RD") — and a short "/" tick
across the wire where the label sits.

A label only *shows* its wire's net, whatever it is currently called; it
never names or joins anything (design log §126). Typing a name into it
(double-click) renames that net. The name is in italics while the net has
only an automatic name (Net7), upright once it has a real one.

Where the name and the wire info go follows the net label symbol layout
(§125, §129). Refined style: each text on its own. Classic style: the box
moves and sizes with the name's settings; the wire info is shown or not.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.database.symbol_layouts import SymbolLayout

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (
    QBrush, QColor, QFont, QFontMetricsF, QPainter, QPen,
)
from PySide6.QtWidgets import (
    QGraphicsItem, QGraphicsObject, QStyleOptionGraphicsItem, QWidget,
)

from app.canvas import text_layout as tl
from app.models.net import NetLabelData
from app.utils import theme
from app.utils.theme import PAL

_LABEL_FONT_SIZE_MM  = 2.5
_TYPE_FONT_SIZE_MM   = 2.0
_LEADER_LEN_MM       = 3.0
_PAD_MM              = 0.8
# Refined style
_R_NAME_MM   = 2.2      # net name height
_R_TYPE_MM   = 1.6      # wire type height
_R_GAP_MM    = 0.45     # text clear of the wire
_R_INSET_MM  = 0.9      # text starts this far right of the attach point
_R_INFO_GAP_MM = 1.2    # between the net name and the wire info


class NetLabelItem(QGraphicsObject):
    """
    A moveable net name flag on the logical canvas.
    Emits label_edited when the user types a new name for its net (double-click).
    """

    label_edited = Signal(int, str)  # label_id, new_name

    move_finished = Signal(int, float, float)  # id, x_mm, y_mm (on mouse release)

    def __init__(
        self,
        label_data: NetLabelData,
        parent: QGraphicsItem | None = None,
    ) -> None:
        super().__init__(parent)
        self._data = label_data

        self.setPos(QPointF(label_data.x, label_data.y))
        # Rotated about where it sits on its wire: 0 along a horizontal wire,
        # 270 along a vertical one (reading upwards, like drawing text).
        self.setRotation(label_data.rotation % 360.0)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges, True)
        self.setAcceptHoverEvents(True)
        self.setZValue(3)

        # Pixel size = scene mm (see placement_item.py); point sizes go
        # through the paint device's DPI and rendered far too large.
        self._font = QFont("Arial")
        self._font.setPixelSize(round(_LABEL_FONT_SIZE_MM + 0.5))
        self._type_font = QFont("Arial")
        self._type_font.setPixelSize(round(_TYPE_FONT_SIZE_MM))
        self._r_type_font = theme.mm_font()
        self._shown_net = ""     # the net of the wire under the label
        self._automatic = False  # that net has only an automatic name (Net7): italics
        self._wire_type = ""     # that wire's type name, "" if none / not on a wire
        self._wire_id = ""       # that wire's ID (W002), "" if none
        self._more: list[tuple[str, str]] = []   # other wires along the same leg: (ID, type)
        # Column alignment (label_columns): where the wire info starts, at
        # scale 1, when this label is lined up with others; None = after its name.
        self._info_x: float | None = None
        self.layout_override: "SymbolLayout | None" = None       # a SymbolLayout to draw with instead (layout preview)

    # ── Public ────────────────────────────────────────────────────────────────

    @property
    def label_data(self) -> NetLabelData:
        return self._data

    @property
    def automatic(self) -> bool:
        """The net shown has only an automatic name (Net7), drawn in italics (§126)."""
        return self._automatic

    @property
    def display_name(self) -> str:
        return self._shown_net or "?"

    @property
    def wire_type(self) -> str:
        return self._wire_type

    @property
    def wire_id(self) -> str:
        """The wire under the label (W012); "" for a label on no wire."""
        return self._wire_id

    @property
    def shown_net(self) -> str:
        """The net it shows; "" for a label on no wire (drawn "?")."""
        return self._shown_net

    def set_wire_info(self, net_name: str, wire_type: str, wire_id: str = "",
                      more: list[tuple[str, str]] | None = None, automatic: bool = False) -> None:
        """
        What the wire under the label is: its net's name, wire type and wire
        ID (W002); `more` = (wire ID, wire type) of the other wires running
        along the same leg there (they share its pin), all shown.
        """
        more = list(more or [])
        if (net_name, wire_type, wire_id, more, automatic) == (
                self._shown_net, self._wire_type, self._wire_id, self._more, self._automatic):
            return
        self.prepareGeometryChange()
        self._shown_net, self._wire_type, self._wire_id, self._more = net_name, wire_type, wire_id, more
        self._automatic = automatic
        self.update()

    def _types_text(self) -> str:
        """Classic style: the wire type(s) under the name (unless the layout hides the wire info)."""
        if not self._style("info").shown:
            return ""
        types: list[str] = []
        for t in [self._wire_type] + [t for _i, t in self._more]:
            if t and t not in types:
                types.append(t)
        return ", ".join(types)

    # ── Orientation, wire info, column alignment ──────────────────────────────

    @property
    def is_vertical(self) -> bool:
        return round(self._data.rotation % 360.0) == 270

    def rotate(self) -> None:
        """R: horizontal ↔ vertical (reading upwards); saved via move_finished."""
        self._data.rotation = 0.0 if self.is_vertical else 270.0
        self.setRotation(self._data.rotation)
        self.move_finished.emit(self._data.id, self._data.x, self._data.y)

    @property
    def show_info(self) -> bool:
        return self._data.show_info

    def set_show_info(self, on: bool) -> None:
        self.prepareGeometryChange()
        self._data.show_info = on
        self.update()

    def name_end(self) -> float:
        """Where the net name ends, along the text, at scale 1 (refined style)."""
        return self._refined_rects()[0].right()

    @property
    def info_column(self) -> float | None:
        return self._info_x

    def set_info_column(self, x: float | None) -> None:
        if x == self._info_x:
            return
        self.prepareGeometryChange()
        self._info_x = x
        self.update()

    def wire_info_text(self) -> str:
        """Refined style: 'W002 · 1.0mm²-RD' — the wire ID, then its type without 'WIRE-'."""
        if not self._data.show_info:
            return ""
        def one(wire_id: str, spec: str) -> str:
            if spec[:5].upper() == "WIRE-":
                spec = spec[5:]
            return " · ".join(p for p in (wire_id, spec) if p)
        # Every wire running along the leg here, e.g. "W001 · 1.0mm²-RD, W004 · 0.5mm²-BK".
        return ", ".join(t for t in [one(self._wire_id, self._wire_type)]
                         + [one(i, t) for i, t in self._more] if t)

    def restyle(self) -> None:
        """View → Appearance changed: new shape and size."""
        self.prepareGeometryChange()
        self.update()

    # ── Geometry ──────────────────────────────────────────────────────────────

    def _text_rect(self) -> QRectF:
        """Box for the text (one line, or two with a wire type), measured."""
        w = QFontMetricsF(self._font).horizontalAdvance(self.display_name)
        h = _LABEL_FONT_SIZE_MM + _PAD_MM * 2
        if self._types_text():
            w = max(w, QFontMetricsF(self._type_font).horizontalAdvance(self._types_text()))
            h += _TYPE_FONT_SIZE_MM + 0.4
        # The leader line meets the net-name line, so the box hangs below it.
        top = -(_LABEL_FONT_SIZE_MM + _PAD_MM * 2) / 2
        return QRectF(0, top, w + _PAD_MM * 2, h)

    def _style(self, key: str):
        if self.layout_override is not None:
            return self.layout_override.text(key)
        from app.database.symbol_layouts import layout_for
        return layout_for("net_label").text(key)

    def _refined_rects(self, hidden_too: bool = False) -> tuple[QRectF, QRectF | None]:
        """
        One line above the wire: the net name, then the wire info beside it
        (refined style), each placed by its layout style. The info is None
        when there is none or it is hidden (unless hidden_too).
        """
        a = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignBottom
        name_style, info_style = self._style("name"), self._style("info")
        name_w = theme.text_width_mm(self._r_name_font(), _R_NAME_MM, self.display_name)
        bottom = -_R_GAP_MM
        name = tl.styled_rect(QRectF(_R_INSET_MM, bottom - _R_NAME_MM * 1.25, name_w + 0.4, _R_NAME_MM * 1.25),
                              a, name_style)[0]
        info = self.wire_info_text() or ("W001 · 1.0mm²" if hidden_too else "")
        if not info or not (info_style.shown or hidden_too):
            return name, None
        info_w = theme.text_width_mm(self._r_type_font, _R_TYPE_MM, info)
        left = (name.right() if name_style.shown else name.left()) + _R_INFO_GAP_MM
        if self._info_x is not None:        # lined up with the labels next to it
            left = max(left, self._info_x)
        return name, tl.styled_rect(QRectF(left, bottom - _R_TYPE_MM * 1.25, info_w + 0.4, _R_TYPE_MM * 1.25),
                                    a, info_style)[0]

    def text_rects(self) -> dict[str, QRectF]:
        """Layout preview: each text's rect in local mm, shown or not (refined style)."""
        name, info = self._refined_rects(hidden_too=True)
        return {"name": name, "info": info} if info is not None else {"name": name}

    def _classic_transform(self):
        """Classic style: the box moved and sized by the name's layout style (about the attach point)."""
        from PySide6.QtGui import QTransform
        style = self._style("name")
        t = QTransform()
        t.translate(style.dx, style.dy)
        t.scale(style.size, style.size)
        return t

    def _r_name_font(self):
        return theme.mm_font(bold=True, italic=self._automatic)

    def boundingRect(self) -> QRectF:
        tick = QRectF(-0.7, -0.9, 1.4, 1.8)
        if theme.refined():
            name, typ = self._refined_rects()
            r = name if self._style("name").shown else QRectF()
            if typ is not None:
                r = r.united(typ) if not r.isNull() else typ
            return (r.united(tick) if not r.isNull() else tick).adjusted(-0.6, -0.4, 0.6, 0.4)
        tr = self._text_rect()
        box = QRectF(
            -_LEADER_LEN_MM,
            tr.top() - 1,
            tr.width() + _LEADER_LEN_MM + 1,
            tr.height() + 2,
        )
        return self._classic_transform().mapRect(box).united(tick)

    # ── Paint ─────────────────────────────────────────────────────────────────

    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionGraphicsItem,
        widget: QWidget | None = None,
    ) -> None:
        if theme.refined():
            self._paint_refined(painter)
            return
        name_shown = self._style("name").shown
        if not name_shown and not self._types_text():
            self._paint_dot(painter)
            return
        painter.save()
        painter.setTransform(self._classic_transform(), True)
        tr = self._text_rect()

        # Leader line from origin to label box
        pen = QPen(PAL.label_box, 0.25)
        pen.setCosmetic(False)
        painter.setPen(pen)
        painter.drawLine(
            QPointF(0, 0),
            QPointF(tr.left(), 0),
        )

        # Background box
        bg = PAL.label_fill_sel if self.isSelected() else PAL.label_fill
        painter.setBrush(QBrush(bg))
        painter.setPen(QPen(PAL.label_box, 0.2))
        painter.drawRect(tr)

        # Text: net name, then the wire type underneath
        name_h = _LABEL_FONT_SIZE_MM + _PAD_MM * 2
        painter.setPen(PAL.label_text)
        name_font = QFont(self._font)
        name_font.setItalic(self._automatic)    # italic = only an automatic name (Net7)
        painter.setFont(name_font)
        if name_shown:
            painter.drawText(
                QRectF(tr.left() + _PAD_MM, tr.top(), tr.width() - _PAD_MM * 2, name_h),
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                self.display_name,
            )
        if self._types_text():
            painter.setPen(PAL.label_type)
            painter.setFont(self._type_font)
            painter.drawText(
                QRectF(tr.left() + _PAD_MM, tr.top() + name_h - _PAD_MM * 0.6,
                       tr.width() - _PAD_MM * 2, _TYPE_FONT_SIZE_MM + 0.6),
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                self._types_text(),
            )
        painter.restore()
        self._paint_dot(painter)

    def _paint_dot(self, painter: QPainter) -> None:
        """Classic style: a small connection dot where the label sits on its wire."""
        painter.setBrush(QBrush(PAL.label_box))
        painter.setPen(Qt.PenStyle.NoPen)
        r = 0.4
        painter.drawEllipse(QRectF(-r, -r, r * 2, r * 2))

    def _paint_refined(self, painter: QPainter) -> None:
        name, typ = self._refined_rects()
        name_style, info_style = self._style("name"), self._style("info")
        parts = [r for r, shown in ((name, name_style.shown), (typ, typ is not None)) if shown and r]
        if len(parts) == 2 and not (info_style.dx or info_style.dy):
            parts = [parts[0].united(parts[1])]       # the info beside the name: one backing, as always
        for part in parts:
            painter.setPen(Qt.PenStyle.NoPen)
            if self.isSelected():
                painter.setBrush(QBrush(PAL.label_fill_sel))
            else:
                # A faint backing in the page colour, so a wire passing behind the text
                # does not run through it (the classic box hid it completely).
                backing = QColor(PAL.label_fill)
                backing.setAlpha(215)
                painter.setBrush(QBrush(backing))
            painter.drawRoundedRect(part.adjusted(-0.5, -0.2, 0.5, 0.2), 0.6, 0.6)
        # Both on one baseline: bottom-aligned in boxes that end at the same height.
        flags = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignBottom
        if name_style.shown:
            painter.setPen(PAL.label_text)
            theme.draw_text_mm(painter, name, flags, self.display_name, self._r_name_font(),
                               _R_NAME_MM * name_style.size)
        if typ is not None:
            painter.setPen(PAL.label_type)
            theme.draw_text_mm(painter, typ, flags, self.wire_info_text(), self._r_type_font,
                               _R_TYPE_MM * info_style.size)
        # where it sits on the wire: a short "/" tick across it
        pen = QPen(PAL.label_text, 0.25)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.drawLine(QPointF(-0.45, 0.75), QPointF(0.45, -0.75))

    # ── Interaction ───────────────────────────────────────────────────────────

    def mouseDoubleClickEvent(self, event) -> None:  # type: ignore[override]
        self._request_rename()
        super().mouseDoubleClickEvent(event)

    def _request_rename(self) -> None:
        from PySide6.QtWidgets import QInputDialog
        name, ok = QInputDialog.getText(
            None,   # type: ignore[arg-type]
            "Rename Net",
            "New name for this wire's net (on every sheet):",
            text=self.display_name if self.display_name != "?" else "",
        )
        if ok and name.strip() and name.strip() != self.display_name:
            self.label_edited.emit(self._data.id, name.strip())

    def itemChange(self, change, value):  # type: ignore[override]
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
