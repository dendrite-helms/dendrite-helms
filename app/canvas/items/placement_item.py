# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — PlacementItem.
Renders a placed component instance on the logical canvas.

If a DXF symbol is stored, it is rendered via ezdxf (optional).
Connectors are drawn as individual pin stub lines (no box): each stub ends
in an open half-circle for a female cavity, or a short thickened bar for a
male cavity — matching standard harness schematic convention.
Every other type (device, splice, ...) falls back to a resizable box with
the designation and component name.

Where the texts go (designation, name, pin numbers) follows the symbol
layout of the component (design log §125, §129); "Standard" draws them as
before.

A device whose part chose a drawn symbol (design log §163) is drawn from it
instead of the box: its lines and texts, its pins fixed where they were
drawn, no grips — it is resized in steps that keep the pins on the grid
(`set_symbol_scale`).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.database.symbol_layouts import SymbolLayout

import math
from typing import NamedTuple

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (
    QBrush, QColor, QFont, QFontMetricsF, QPainter, QPainterPath, QPen, QPolygonF, QTransform,
)
from PySide6.QtWidgets import (
    QGraphicsItem, QGraphicsObject, QStyleOptionGraphicsItem, QWidget,
)

from app.canvas import text_layout as tl
from app.utils.theme import PAL
from app.models.instance import PlacementData

# Colours
_HV_INDICATOR   = QColor("#FF6600")

_BORDER_W       = 0.4   # mm
_MIN_W          = 16.0  # mm minimum symbol width
_MIN_H          = 10.0  # mm minimum symbol height
_PIN_SIZE       = 1.2   # mm — diameter of a box's pin circle (non-connector fallback)
_PADDING        = 1.8   # mm internal padding

# Font sizes are set with setPixelSize(), not setPointSizeF(): the scene's
# coordinate system is already in mm and QGraphicsView applies its own
# transform to every painted primitive (including text) to turn that into
# screen pixels. setPointSizeF() additionally converts through the paint
# device's logical DPI, which has nothing to do with the mm coordinate
# space here and made text render at an unpredictable, often illegible
# size. setPixelSize() is DPI-independent, so a value of N here means "N
# scene-mm tall", exactly like every rect/line already drawn in this file.
_DESIG_FONT_PX  = 3.2
_NAME_FONT_PX   = 2.4
_BIG_PX         = 100     # a resized text is drawn at this size, then scaled down to its mm

_RESIZE_HANDLE_SIZE = 2.5   # mm — hit/draw size of the resize grip

# ── Connector (pin-stub) symbol constants ─────────────────────────────────────
_STUB_LENGTH_MM     = 6.0
_PIN_SPACING_MM     = 4.0
_FEMALE_CAP_RADIUS  = 1.1   # mm — open half-circle for a female cavity
_MALE_CAP_LENGTH    = 1.8   # mm — thickened bar length for a male cavity
_MALE_CAP_WIDTH_MM  = 1.0   # mm — thickened bar stroke width
_STUB_LINE_WIDTH_MM = 0.35
_PIN_NUM_FONT_PX    = 2.0
_LABEL_BAND_MM      = 34.0  # min width reserved for designation/name text
MATE_SNAP_RADIUS_MM = 3.0   # dragged mating faces this close to a counterpart snap together
_CONTACT_LEN_MM     = 6.0   # a test contact's lead, pin to tip (§169)
_INNER_NAME_MM      = 2.0   # a built-in connector's pin names inside its device (§172; symbol_drawing.PIN_NAME_MM)
_INNER_NAME_GAP_MM  = 1.6   # clear of the box's own pin circles on the edge
_CONTACT_HALF_MM    = 1.2
_CONTACT_DIAMOND_MM = 0.9   # the open diamond (a test point) where the wire attaches (§171)
_TEST_VIOLET        = QColor("#7A3DB8")   # test contacts only (§171): HV is orange, overlaps red
_MATED_NAME_GAP     = 1.0   # a mated connector's name keeps this far from the faces (§137)
_MATE_TOL_MM        = 0.01


def _is_connector(component_type: str) -> bool:
    return component_type == "connector"


# ── Busbar (bar with holes) symbol, §136 ──────────────────────────────────────
_BUSBAR_PITCH_MM  = 8.0     # hole to hole
_BUSBAR_HEIGHT_MM = 5.0
_BUSBAR_HOLE_R    = 1.3
_BUSBAR_FILL      = QColor("#E3B48A")   # copper
_BUSBAR_FILL_SEL  = QColor("#F2D2B4")

_BUSBAR_MIN_GAP   = 3.0     # holes drawn by position: never closer than this


def busbar_hole_xs(positions: list) -> list[float]:
    """
    Where the holes are drawn along the bar (local mm). Evenly, one pitch
    apart — or, when every hole's position from the end is given (§137), by
    those positions, scaled to the same bar length and kept in their order,
    unless two would come closer than _BUSBAR_MIN_GAP.
    """
    n = len(positions)
    even = [_BUSBAR_PITCH_MM * (i + 0.5) for i in range(n)]
    if n < 2 or any(p is None for p in positions):
        return even
    lo, hi = min(positions), max(positions)
    if hi - lo <= 0:
        return even
    span = _BUSBAR_PITCH_MM * (n - 1)
    xs = [round((_BUSBAR_PITCH_MM / 2 + (p - lo) / (hi - lo) * span) * 2) / 2 for p in positions]
    ordered = sorted(xs)
    if any(b - a < _BUSBAR_MIN_GAP for a, b in zip(ordered, ordered[1:])):
        return even
    return xs


# ── Splice (dot) symbol ───────────────────────────────────────────────────────
_SPLICE_DOT_R   = 1.2    # mm
_SPLICE_HIT_R   = 2.4    # mm — clickable / draggable area around the dot


# ── A box symbol's pin layout (§142) ─────────────────────────────────────────

SIDES = ("left", "right", "top", "bottom")
_PIN_STEP_MM = 0.5            # a dragged pin square lands on this step along its side (no sheet grid)
_PIN_HIT_MM = 2.0             # half the size of the area that picks up a box's pin square
_PIN_MIN_GAP_MM = 1.0         # …and not on top of another pin


def side_point(side: str, off: float, w: float, h: float) -> QPointF:
    """The border point of a w × h box: `off` mm along `side` (from its top / left end)."""
    if side == "left":
        return QPointF(0.0, min(max(off, 0.0), h))
    if side == "right":
        return QPointF(w, min(max(off, 0.0), h))
    if side == "top":
        return QPointF(min(max(off, 0.0), w), 0.0)
    return QPointF(min(max(off, 0.0), w), h)


def nearest_side(x: float, y: float, w: float, h: float, step: float = _PIN_STEP_MM) -> tuple[str, float]:
    """The border spot of a w × h box nearest (x, y): (side, distance along it), on `step`."""
    dists = {"left": abs(x), "right": abs(w - x), "top": abs(y), "bottom": abs(h - y)}
    side = min(dists, key=lambda k: dists[k])
    along, length = (y, h) if side in ("left", "right") else (x, w)
    off = min(max(round(along / step) * step, 0.0), length)
    return side, off


def default_sides(pin_numbers: list[str]) -> dict[str, str]:
    """A new device's pin sides (the library default): the first half left, the rest right."""
    n = len(pin_numbers)
    return {num: ("left" if i < n / 2 else "right") for i, num in enumerate(pin_numbers)}


class PinPoint(NamedTuple):
    pin_id: int
    pin_number: str
    x: float    # scene mm
    y: float    # scene mm


class _Text(NamedTuple):
    """One text of the symbol as drawn (local mm), after its layout style (§129)."""
    key: str
    rect: QRectF
    flags: Qt.AlignmentFlag
    text: str
    size: float      # mm
    base_px: int     # the standard size: drawn exactly as before layouts
    bold: bool
    colour: QColor
    shown: bool


class PlacementItem(QGraphicsObject):
    """
    One graphical placement of a component instance on the canvas.
    Emits:
      selected_changed(placement_id, is_selected)
      move_finished(placement_id, x_mm, y_mm)
      resize_finished(placement_id, width_mm, height_mm)
    """

    selected_changed = Signal(int, bool)   # placement_id, selected
    move_finished    = Signal(int, float, float)  # placement_id, x_mm, y_mm
    resize_finished  = Signal(int, float, float)  # placement_id, width_mm, height_mm
    pin_layout_changed = Signal(int, object)      # placement_id, {pin no: [side, mm]} (§142)

    def __init__(
        self,
        placement: PlacementData,
        pins: list | None = None,    # list[ComponentPin]
        default_gender: str | None = None,
        parent: QGraphicsItem | None = None,
    ) -> None:
        super().__init__(parent)
        self._pl    = placement
        self._pins  = pins or []
        self._default_gender = default_gender or "unspecified"
        self._dragging = False
        # Snapped to a counterpart (connectors): set while dragged, and by the
        # canvas from the drawing (canvas/matings.py, §137).
        self.mated_with: "PlacementItem | None" = None
        # Dragged face to face onto a connector its Mates with list does not
        # name: it did not snap; the status bar says why (§137).
        self.refused_by: "PlacementItem | None" = None
        # A test contact (§169): the pin its tip sits on, "A2-C1:7" (set from the drawing), else None.
        self.contact_on: str | None = None
        # A built-in connector whose device shows its pin names inside the box (§172, parts_layout).
        self.inner_names = False
        self.press_pos: QPointF | None = None    # where a drag started (a refused "connect?" goes back)
        # A built-in connector dragged along its device's border (§142): the spot it is at.
        self.border_spot: tuple[str, float] | None = None
        self._pin_points: list[PinPoint] = []
        self._pin_genders: dict[int, str] = {}

        self.setPos(QPointF(placement.x_mm, placement.y_mm))
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges, True)
        self.setAcceptHoverEvents(True)
        self.setZValue(5)

        self._hovered = False
        self._resizing = False
        self._resize_start_size: tuple[float, float] = (0.0, 0.0)
        self._resize_start_mouse: QPointF = QPointF()
        self._grip: str | None = None                 # the grip being dragged (§142)
        self._grip_start: tuple = ()                  # (body rect, scene transform) at the press
        self._grip_layout: tuple = ()                 # (layout, pins, parts, half lengths) at the press
        self._pin_drag: tuple[str, dict] | None = None   # (pin no, the layout before) while a pin is dragged
        self._hover_pin: str | None = None            # the pin square under the mouse (drawn highlighted)
        self._body_rect = QRectF()
        self.layout_override: "SymbolLayout | None" = None       # a SymbolLayout to draw with instead (layout preview)
        # The part's drawn symbol, resolved for it (§163); None: the generated symbol.
        self._drawn: dict | None = None
        self._drawn_bounds = QRectF()
        self.reload_drawn_symbol(compute=False)
        self._compute_geometry()

    # ── Public ────────────────────────────────────────────────────────────────

    @property
    def placement_id(self) -> int:
        return self._pl.id

    @property
    def instance_id(self) -> int:
        return self._pl.instance_id

    @property
    def placement_data(self) -> PlacementData:
        return self._pl

    @property
    def is_connector(self) -> bool:
        return _is_connector(self._pl.component_type)

    @property
    def is_splice(self) -> bool:
        return self._pl.component_type == "splice"

    @property
    def is_busbar(self) -> bool:
        return self._pl.component_type == "busbar"

    @property
    def is_test_contact(self) -> bool:
        """One contact of a test contact set (§169): a short lead whose tip snaps onto any connector pin."""
        return self._pl.component_type == "test_contact"

    # ── A drawn symbol (§163) ─────────────────────────────────────────────────

    @property
    def is_drawn(self) -> bool:
        return self._drawn is not None

    @property
    def symbol_scale(self) -> float:
        try:
            value = float((self._pl.pin_layout or {}).get("scale") or 1.0)
        except (TypeError, ValueError):
            value = 1.0
        return value if 0.1 <= value <= 10 else 1.0

    def reload_drawn_symbol(self, compute: bool = True) -> None:
        """Read the part's drawn symbol again (the library changed it, or the part's choice)."""
        self._drawn = None
        if self._pl.component_type == "device" and self._pl.component_id:
            from app.database import drawn_symbols
            self._drawn = drawn_symbols.for_component(self._pl.component_id)
        if compute:
            self.prepareGeometryChange()
            self._compute_geometry()
            self.update()

    def allowed_scales(self) -> list[float]:
        """The sizes at which every pin of the drawn symbol stays on the sheet's wire grid."""
        if self._drawn is None:
            return []
        from app.models import symbol as sm
        scene = self.scene()
        grid = float((getattr(scene, "wire_snap_grid_mm", 0) or getattr(scene, "snap_grid_mm", 0)) if scene else 0)
        flat = {"pins": list(self._drawn["pins"].values()), "spots": list(self._drawn["spots"].values())}
        return sm.allowed_scales(flat, grid)

    def set_symbol_scale(self, scale: float) -> None:
        """Resize the drawn symbol about its first pin (which stays where it is on the sheet)."""
        if self._drawn is None:
            return
        anchor = self.mapToScene(QPointF(self._pin_points[0].x, self._pin_points[0].y)) if self._pin_points else None
        self.prepareGeometryChange()
        layout = dict(self._pl.pin_layout or {})
        if abs(scale - 1.0) < 1e-9:
            layout.pop("scale", None)
        else:
            layout["scale"] = scale
        self._pl.pin_layout = layout
        self._compute_geometry()
        if anchor is not None and self._pin_points:
            now = self.mapToScene(QPointF(self._pin_points[0].x, self._pin_points[0].y))
            self.setPos(self.pos() + anchor - now)
        self.update()

    def drawn_spot(self, slot: str) -> tuple[QPointF, str] | None:
        """Where a built-in connector sits on the drawn symbol: its spine's middle (local mm) and its facing."""
        if self._drawn is None:
            return None
        sp = self._drawn["spots"].get(slot)
        if sp is None:
            return None
        k = self.symbol_scale
        return QPointF(sp["x"] * k, sp["y"] * k), sp["facing"]

    def _field_values(self) -> dict[str, str]:
        values = dict((self._drawn or {}).get("values") or {})
        values["DESIGNATION"] = self._pl.designation or "—"
        values.setdefault("COMPONENT", self._pl.component_name)
        values["VALUE"] = self._pl.value          # the item's own, else its part's; "" = hidden (§175)
        values["RATING"] = self._pl.rating
        return values

    def _drawn_shown(self) -> dict:
        """The drawn symbol as painted: with the value under the designation when it has no {VALUE} field."""
        drawn = self._drawn or {}
        if not self._pl.value or not drawn.get("shapes"):
            return drawn
        from app.models import symbol as sm
        return {**drawn, "shapes": sm.with_value(drawn["shapes"])}

    def set_value(self, value: str, rating: str) -> None:
        """The item's value as drawn ("" = none or hidden) and its rating changed (§175)."""
        if (self._pl.value, self._pl.rating) == (value, rating):
            return
        self.prepareGeometryChange()
        self._pl.value, self._pl.rating = value, rating
        self._compute_geometry()
        self.update()

    def _compute_drawn_geometry(self) -> None:
        from app.canvas import symbol_drawing as sd
        drawn = self._drawn_shown()
        k = self.symbol_scale
        self._body_rect = QRectF(0, 0, max(drawn.get("w", 0.0) * k, 0.1), max(drawn.get("h", 0.0) * k, 0.1))
        self._pin_points = []
        for i, pin in enumerate(self._pins):
            num = str(getattr(pin, "pin_number", i + 1))
            at = drawn.get("pins", {}).get(num)
            if at is not None:
                self._pin_points.append(PinPoint(getattr(pin, "id", 0), num, at["x"] * k, at["y"] * k))
        rect = QRectF(self._body_rect)
        values = self._field_values()
        from app.models import symbol as sm
        for shape in drawn.get("shapes", []):
            if shape["t"] == "text":
                scaled = {**shape, "p": [shape["p"][0] * k, shape["p"][1] * k], "h": shape.get("h", 2.5) * k}
                rect = rect.united(sd.text_rect(scaled, sm.fill_fields(shape["s"], values)))
        for at in drawn.get("pins", {}).values():
            if at.get("show", True):
                x, y, align = sd.pin_name_place(at, k)
                rect = rect.united(sd.text_rect({"p": [x, y], "h": sd.PIN_NAME_MM, "a": align}, at["name"]))
        self._drawn_bounds = rect.adjusted(-1.2, -1.2, 1.2, 1.2)

    def _paint_drawn(self, painter: QPainter) -> None:
        from app.canvas import symbol_drawing as sd
        selected = self.isSelected()
        line = PAL.select if selected else PAL.comp_border
        fill = PAL.comp_fill_sel if selected else PAL.comp_fill
        sd.paint_symbol(painter, self._drawn_shown(), line, fill, self._field_values(), self.symbol_scale,
                        text_colour=PAL.text, pin_colour=PAL.pin)

    def set_pins(self, pins: list) -> None:
        """Replace the pin list (a splice gains / loses ports as wires change)."""
        self.prepareGeometryChange()
        self._pins = pins or []
        self._compute_geometry()
        self.update()

    def free_slots(self) -> list[tuple[float, float]]:
        """Splice only: attach points (local mm) not used by a port yet."""
        if not self.is_splice:
            return []
        from app.database.splice_queries import PORT_SLOTS
        used = {(round(pp.x, 3), round(pp.y, 3)) for pp in self._pin_points}
        return [s for s in PORT_SLOTS if (round(s[0], 3), round(s[1], 3)) not in used]

    def pin_points(self) -> list[PinPoint]:
        return self._pin_points

    def update_placement(self, pl: PlacementData) -> None:
        self.prepareGeometryChange()
        self._pl = pl
        self._compute_geometry()
        self.update()

    # ── Rotate / flip (Y = flip on Y axis, X = flip on X axis, R = rotate CW) ──

    def flip_y_axis(self) -> None:
        """Flip across the Y axis (mirrors left/right)."""
        self.prepareGeometryChange()
        self._pl.mirror_x = not self._pl.mirror_x
        self._apply_symbol_transform()
        self.update()

    def flip_x_axis(self) -> None:
        """Flip across the X axis (mirrors top/bottom)."""
        self.prepareGeometryChange()
        self._pl.mirror_y = not self._pl.mirror_y
        self._apply_symbol_transform()
        self.update()

    def rotate_clockwise(self) -> None:
        self.prepareGeometryChange()
        self._pl.rotation = (self._pl.rotation + 90.0) % 360.0
        self._apply_symbol_transform()
        self.update()

    # ── Geometry ──────────────────────────────────────────────────────────────

    def _compute_geometry(self) -> None:
        if self.is_connector:
            self._compute_connector_geometry()
        elif self.is_splice:
            self._compute_splice_geometry()
        elif self.is_busbar:
            self._compute_busbar_geometry()
        elif self.is_test_contact:
            self._compute_contact_geometry()
        elif self.is_drawn:
            self._compute_drawn_geometry()
        else:
            self._compute_box_geometry()
        self._apply_symbol_transform()

    def _apply_symbol_transform(self) -> None:
        """
        Apply this placement's rotation/mirror state as the item's own
        QGraphicsItem transform, pivoting around the symbol's own geometric
        center — so Qt keeps hit-testing, selection outlines, and repaint
        regions in sync with the visual result automatically. All drawing
        code stays in plain, untransformed local coordinates.
        """
        cx = self._body_rect.center().x()
        cy = self._body_rect.center().y()
        t = QTransform()
        t.translate(cx, cy)
        t.rotate(self._pl.rotation)
        t.scale(-1.0 if self._pl.mirror_x else 1.0,
                -1.0 if self._pl.mirror_y else 1.0)
        t.translate(-cx, -cy)
        self.setTransform(t)

    def _compute_splice_geometry(self) -> None:
        """A dot at the origin; each port is a short stub to its attach point."""
        r = _SPLICE_DOT_R
        self._body_rect = QRectF(-r, -r, 2 * r, 2 * r)
        self._pin_points = [
            PinPoint(getattr(p, "id", 0), getattr(p, "pin_number", "?"),
                     getattr(p, "x_offset_mm", 0.0), getattr(p, "y_offset_mm", 0.0))
            for p in self._pins
        ]

    def _compute_contact_geometry(self) -> None:
        """A lead from its pin (where the wire attaches, at the origin) to its tip, _CONTACT_LEN_MM along +x."""
        self._body_rect = QRectF(0, -_CONTACT_HALF_MM, _CONTACT_LEN_MM, 2 * _CONTACT_HALF_MM)
        pin = self._pins[0] if self._pins else None
        self._pin_points = [PinPoint(getattr(pin, "id", 0), getattr(pin, "pin_number", "1"), 0.0, 0.0)]

    def contact_tip(self, pos: QPointF | None = None) -> tuple[QPointF, QPointF]:
        """A test contact: (its tip in scene coordinates with the item at `pos`, the unit way it points)."""
        t = self.transform()
        origin = pos if pos is not None else self.pos()
        tip, back = t.map(QPointF(_CONTACT_LEN_MM, 0)), t.map(QPointF(0, 0))
        d = tip - back
        n = math.hypot(d.x(), d.y()) or 1.0
        return origin + tip, QPointF(d.x() / n, d.y() / n)

    def _snap_contact(self, new_pos: QPointF) -> QPointF:
        """While dragged: the tip onto the nearest pin it points at — any connector (§169) or device (§176) pin."""
        self.contact_on = None
        scene = self.scene()
        if scene is None:
            return new_pos
        tip, way = self.contact_tip(new_pos)
        best: tuple[float, QPointF, str] | None = None
        for other in scene.items():
            if not isinstance(other, PlacementItem) or not other.takes_contacts or other.isSelected():
                continue
            for num, (face, d, _gender) in other.contact_faces().items():
                if way.x() * d.x() + way.y() * d.y() > -0.7:      # it must point into the cavity
                    continue
                off = face - tip
                dist = math.hypot(off.x(), off.y())
                if dist <= MATE_SNAP_RADIUS_MM and (best is None or dist < best[0]):
                    best = (dist, off, f"{other.placement_data.designation}:{num}")
        if best is None:
            return new_pos
        self.contact_on = best[2]
        return new_pos + best[1]

    def contact_gender(self) -> str:
        """A test contact's gender (§171): its pin's, else its part's; "unspecified" draws the arrow tip."""
        pin = self._pins[0] if self._pins else None
        g = getattr(pin, "gender", "unspecified")
        if g not in ("male", "female"):
            g = self._default_gender
        return g if g in ("male", "female") else "unspecified"

    def _paint_contact(self, painter: QPainter) -> None:
        """
        A connector's pin end — female half-circle or male bar, the tip on its
        mating face — but violet, and with an open diamond (a test point) where
        the wire attaches instead of a spine (§171). Unspecified: an arrow tip.
        """
        colour = PAL.select if self.isSelected() else _TEST_VIOLET
        pen = QPen(colour, _STUB_LINE_WIDTH_MM)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setCosmetic(False)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        tip = QPointF(_CONTACT_LEN_MM, 0)
        d = _CONTACT_DIAMOND_MM
        start = QPointF(d, 0)
        gender = self.contact_gender()
        if gender == "female":
            r_cap = _FEMALE_CAP_RADIUS
            painter.drawLine(start, QPointF(tip.x() - r_cap, 0))
            painter.drawArc(QRectF(tip.x() - r_cap, -r_cap, 2 * r_cap, 2 * r_cap), 90 * 16, 180 * 16)
        elif gender == "male":
            bar_start = tip.x() - _MALE_CAP_LENGTH
            painter.drawLine(start, QPointF(bar_start, 0))
            bar = QPen(colour, _MALE_CAP_WIDTH_MM)
            bar.setCapStyle(Qt.PenCapStyle.FlatCap)
            bar.setCosmetic(False)
            painter.setPen(bar)
            painter.drawLine(QPointF(bar_start, 0), tip)
            painter.setPen(pen)
        else:
            painter.drawLine(start, tip - QPointF(1.4, 0))
            painter.setBrush(QBrush(colour))
            painter.drawPolygon(QPolygonF([tip, tip - QPointF(1.6, 0.9), tip - QPointF(1.6, -0.9)]))
        painter.setBrush(QBrush(QColor("#FFFFFF")))
        painter.drawPolygon(QPolygonF([QPointF(d, 0), QPointF(0, d), QPointF(-d, 0), QPointF(0, -d)]))
        self._paint_texts(painter)

    def _compute_busbar_geometry(self) -> None:
        """A bar with its holes in a row, one per pin; wires attach at the hole centres."""
        n = max(len(self._pins), 1)
        self._body_rect = QRectF(0, 0, _BUSBAR_PITCH_MM * n, _BUSBAR_HEIGHT_MM)
        xs = busbar_hole_xs([getattr(p, "position_mm", None) for p in self._pins])
        self._pin_points = [
            PinPoint(getattr(p, "id", 0), getattr(p, "pin_number", str(i + 1)), xs[i], _BUSBAR_HEIGHT_MM / 2)
            for i, p in enumerate(self._pins)
        ]

    def _splice_text_rect(self) -> QRectF:
        """The designation, in the corner with the fewest ports (wires leave there least)."""
        used = {(round(pp.x), round(pp.y)) for pp in self._pin_points}

        def crowding(sx: int, sy: int) -> int:
            return sum((x, y) in used for x, y in ((3 * sx, 0), (0, 3 * sy), (3 * sx, 3 * sy)))
        sx, sy = min(((1, -1), (-1, -1), (1, 1), (-1, 1)), key=lambda q: crowding(*q))
        # Outside the ring of attach points (3 mm out), so a wire leaving a
        # port sideways passes under or over the label, not through it.
        w, h = 14.0, _DESIG_FONT_PX + 1
        x = 1.0 if sx > 0 else -1.0 - w
        y = -3.6 - h if sy < 0 else 3.6
        return QRectF(x, y, w, h)

    def _compute_box_geometry(self) -> None:
        """Compute body rect and pin point positions for the fallback box."""
        w = max(self._pl.width_override_mm or self._pl.symbol_width_mm, _MIN_W)
        h = max(self._pl.height_override_mm or self._pl.symbol_height_mm, _MIN_H)
        self._body_rect = QRectF(0, 0, w, h)
        self._compute_pin_points(w, h)

    def _compute_pin_points(self, w: float, h: float) -> None:
        """
        Pin points on the box border (§142). Each pin's place: this drawing's
        layout (side and distance along it), else the library's side for it
        (pins of one side evenly spread, in pin order), else its library x /
        y offset, else the first half on the left edge and the rest on the right.
        """
        self._pin_points = []
        if not self._pins:
            return
        drawn = (self._pl.pin_layout or {}).get("pins") or {}
        library = self._pl.pin_sides or {}
        numbers = [str(getattr(p, "pin_number", i + 1)) for i, p in enumerate(self._pins)]
        fallback = default_sides(numbers)
        sides: dict[str, str] = {}
        for pin, num in zip(self._pins, numbers):
            if num in drawn:
                continue
            ox, oy = getattr(pin, "x_offset_mm", 0.0), getattr(pin, "y_offset_mm", 0.0)
            if num not in library and (ox != 0.0 or oy != 0.0):
                continue
            side = library.get(num) or fallback[num]
            sides[num] = side if side in SIDES else fallback[num]
        spread: dict[str, float] = {}
        for side in SIDES:
            members = [num for num in numbers if sides.get(num) == side]
            length = h if side in ("left", "right") else w
            for k, num in enumerate(members):
                spread[num] = length * (k + 1) / (len(members) + 1)
        for pin, num in zip(self._pins, numbers):
            if num in drawn and isinstance(drawn[num], (list, tuple)) and len(drawn[num]) == 2 \
                    and drawn[num][0] in SIDES:
                pt = side_point(str(drawn[num][0]), float(drawn[num][1]), w, h)
            elif num in sides:
                pt = side_point(sides[num], spread[num], w, h)
            else:
                pt = QPointF(getattr(pin, "x_offset_mm", 0.0), getattr(pin, "y_offset_mm", 0.0))
            self._pin_points.append(PinPoint(getattr(pin, "id", 0), num, pt.x(), pt.y()))

    def box_exits(self) -> dict[int, tuple[tuple[float, float, float, float], tuple[int, int]]]:
        """
        A device box's pins (pin id → (the box on the sheet as left, top,
        right, bottom; the direction out of the pin's side on the sheet)), so
        wires attached to them leave the box outward instead of crossing it.
        """
        if self.is_drawn and self._pin_points:            # the way each pin was drawn to leave (§163)
            r = self.mapToScene(self._body_rect).boundingRect()
            t = self.sceneTransform()
            origin = t.map(QPointF(0, 0))
            ways = {"left": QPointF(-1, 0), "right": QPointF(1, 0), "up": QPointF(0, -1), "down": QPointF(0, 1)}
            found: dict = {}
            for pp in self._pin_points:
                way = ((self._drawn or {}).get("pins", {}).get(pp.pin_number) or {}).get("dir", "up")
                d = t.map(ways[way]) - origin
                found[pp.pin_id] = ((r.left(), r.top(), r.right(), r.bottom()), (round(d.x()), round(d.y())))
            return found
        if not (self._resizable() or self.is_test_contact) or not self._pin_points:
            return {}                           # (a test contact's wire still leaves its end outward)
        w, h = self._body_rect.width(), self._body_rect.height()
        r = self.mapToScene(self._body_rect).boundingRect()
        t = self.sceneTransform()
        origin = t.map(QPointF(0, 0))
        local_out = {"left": QPointF(-1, 0), "right": QPointF(1, 0), "top": QPointF(0, -1), "bottom": QPointF(0, 1)}
        out: dict = {}
        for pp in self._pin_points:
            side, _off = nearest_side(pp.x, pp.y, w, h, 0.001)
            d = t.map(local_out[side]) - origin
            out[pp.pin_id] = ((r.left(), r.top(), r.right(), r.bottom()), (round(d.x()), round(d.y())))
        return out

    def pin_layout_now(self) -> dict[str, list]:
        """Where every pin is drawn now, as a layout ({no: [side, mm]})."""
        w, h = self._body_rect.width(), self._body_rect.height()
        return {pp.pin_number: list(nearest_side(pp.x, pp.y, w, h, 0.001)) for pp in self._pin_points}

    def _pin_gender(self, pin) -> str:
        gender = getattr(pin, "gender", None) or "unspecified"
        if gender not in ("male", "female"):
            # Neither the pin nor its connector has one: drawn as a plain line end (§173), never as female.
            gender = self._default_gender if self._default_gender in ("male", "female") else "unspecified"
        return gender

    def _compute_connector_geometry(self) -> None:
        """
        Compute stub-line endpoints for each cavity: one pin per row,
        stacked top-to-bottom in pin order (pin 1 first), all stubs
        parallel and pointing the same direction off a shared spine.
        """
        self._pin_points = []
        self._pin_genders = {}

        n = len(self._pins)
        rows = max(n, 1)
        spine_h = _PIN_SPACING_MM * (rows + 1)

        self._body_rect = QRectF(0, 0, _STUB_LENGTH_MM, spine_h)
        self._spine_x = 0.0

        if not self._pins:
            return

        step = spine_h / (n + 1)
        for i, pin in enumerate(self._pins):
            pid = getattr(pin, "id", 0)
            pn  = getattr(pin, "pin_number", str(i + 1))
            # Wires attach at the back of the cavity, on the spine. The stub's
            # far end (female half-circle / male bar) is the mating face that
            # meets the counterpart connector, so no wire goes there.
            x = self._spine_x
            y = step * (i + 1)
            self._pin_points.append(PinPoint(pid, pn, x, y))
            self._pin_genders[pid] = self._pin_gender(pin)

    # ── Built-in connector pin names inside the device's box (§172) ──────────

    def set_inner_names(self, on: bool) -> None:
        """Its device's library tick "Show built-in connector pin names" (parts_layout.apply_inner_names)."""
        on = bool(on) and self.is_connector and self._pl.part_role == "builtin"
        if on != getattr(self, "inner_names", False):
            self.prepareGeometryChange()
            self.inner_names = on
            self.update()
        names = [f"{pp.pin_number}  {n}" for pp, n in self._pin_names()] if on else []
        self.setToolTip("\n".join(names) if names else "")

    def _pin_names(self) -> list:
        """(pin point, name) for the pins with a name of their own — not empty, not "Pin 7", not its number."""
        import re
        by_id = {getattr(p, "id", 0): (getattr(p, "pin_name", "") or "").strip() for p in self._pins}
        out = []
        for pp in self._pin_points:
            name = by_id.get(pp.pin_id, "")
            if name and name != pp.pin_number and not re.fullmatch(r"(?i)pin\s*\d+", name):
                out.append((pp, name))
        return out

    def _inner_width(self) -> float:
        """How far the names may run into the box: up to its middle (§172), in mm."""
        dev = self.device_item()
        if dev is None:
            return 20.0
        spine = self.mapToScene(QPointF(self._spine_x, self._body_rect.center().y()))
        inward = self.mapToScene(QPointF(self._spine_x - 1.0, self._body_rect.center().y())) - spine
        centre = dev.mapToScene(dev._body_rect.center()) - spine
        return max(centre.x() * inward.x() + centre.y() * inward.y() - _INNER_NAME_GAP_MM, 3.0)

    def _inner_name_rects(self) -> list[tuple[QRectF, str]]:
        if not getattr(self, "inner_names", False):
            return []
        width = self._inner_width()
        font = QFont("Arial")
        font.setPixelSize(_BIG_PX)
        metrics = QFontMetricsF(font)
        scale = _INNER_NAME_MM / _BIG_PX
        h = _INNER_NAME_MM * 1.3
        out = []
        for pp, name in self._pin_names():
            text = metrics.elidedText(name, Qt.TextElideMode.ElideRight, width / scale)
            out.append((QRectF(self._spine_x - _INNER_NAME_GAP_MM - width, pp.y - h / 2, width, h), text))
        return out

    def _paint_inner_names(self, painter: QPainter) -> None:
        rects = self._inner_name_rects()
        if not rects:
            return
        font = QFont("Arial")
        font.setPixelSize(_BIG_PX)
        painter.setFont(font)
        painter.setPen(PAL.subtext)
        for rect, text in rects:     # inside the box, ending at the spine; mirrored at a left edge (_draw_text)
            self._draw_text(painter, rect, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, text,
                            scale=_INNER_NAME_MM / _BIG_PX)

    def boundingRect(self) -> QRectF:
        rect = self._symbol_bounds()
        for r, _t in self._inner_name_rects():
            rect = rect.united(r)
        for t in self._texts():
            if t.shown:
                rect = rect.united(t.rect.adjusted(-0.5, -0.5, 0.5, 0.5))
        return rect

    def _symbol_bounds(self) -> QRectF:
        if self.is_drawn:
            return QRectF(self._drawn_bounds)
        if self.is_busbar:
            return self._body_rect.adjusted(-1.0, -1.0, 1.0, 1.0)
        if self.is_test_contact:
            return self._body_rect.adjusted(-_CONTACT_DIAMOND_MM - 0.3, -0.3, _FEMALE_CAP_RADIUS + 0.3, 0.3)
        if self.is_splice:
            from app.database.splice_queries import PORT_SLOTS
            reach = max(max(abs(x), abs(y)) for x, y in PORT_SLOTS) + 1.0
            label = QRectF(-15.0, -_DESIG_FONT_PX - 4.6, 30.0, 2 * _DESIG_FONT_PX + 9.2)   # any corner
            return QRectF(-reach, -reach, 2 * reach, 2 * reach).united(label)
        if self.is_connector:
            r = self._body_rect
            label_w = max(r.width(), _LABEL_BAND_MM)
            label_left = r.center().x() - label_w / 2
            top_extra = _DESIG_FONT_PX + _PADDING + 1.0
            bottom_extra = _NAME_FONT_PX + _PADDING + 1.0
            pad_x = max(_FEMALE_CAP_RADIUS, 1.0)
            left = min(r.left(), label_left) - pad_x
            right = max(r.right(), label_left + label_w) + pad_x
            return QRectF(left, r.top() - top_extra,
                          right - left, r.height() + top_extra + bottom_extra)
        pad = max(_PIN_SIZE, _FEMALE_CAP_RADIUS) + 1.0
        return self._body_rect.adjusted(-pad, -pad, pad, pad)

    def shape(self) -> QPainterPath:  # type: ignore[override]
        """
        Clickable area. For connectors this is the drawn stub column plus the
        designation and part-name text as actually measured, not the whole
        bounding rect: that reserves a 34 mm label band, which made empty
        canvas up to ~14 mm either side of a connector grab it.
        """
        if self.is_splice:
            path = QPainterPath()
            path.addEllipse(QPointF(0, 0), _SPLICE_HIT_R, _SPLICE_HIT_R)
            for t in self._texts():
                if t.shown:
                    path.addRect(t.rect)
            return path
        if self.is_drawn:
            return super().shape()                   # its texts are measured already (_drawn_bounds)
        if not self.is_connector:
            # Test contacts, boxes, busbars: the drawing and the texts as measured — not their text
            # bands (a test contact's are 19 and 23 mm wide), which made empty canvas grab it.
            path = QPainterPath()
            path.addRect(self._symbol_bounds())
            for r, _t in self._inner_name_rects():
                path.addRect(r)
            for t in self._texts():
                if t.shown:
                    path.addRect(self._measured(t))
            path.setFillRule(Qt.FillRule.WindingFill)
            return path
        r = self._body_rect
        path = QPainterPath()
        pad = max(_FEMALE_CAP_RADIUS, 1.0)
        path.addRect(r.adjusted(-pad, 0, pad, 0))
        for t in self._texts():
            if not t.shown or t.key == "pin_numbers":     # pin numbers lie on the stubs
                continue
            path.addRect(self._measured(t))
        # Fill the gaps between text and stubs so the symbol is one solid target.
        path.addRect(QRectF(r.left(), r.top() - _PADDING, r.width(), _PADDING))
        path.addRect(QRectF(r.left(), r.bottom(), r.width(), _PADDING * 0.3))
        path.setFillRule(Qt.FillRule.WindingFill)
        return path

    @staticmethod
    def _measured(t) -> QRectF:
        """Where a text itself lies in its band (its measured width, by its alignment) — for clicking."""
        font = QFont("Arial")
        font.setPixelSize(t.base_px)
        font.setBold(t.bold)
        w = QFontMetricsF(font).horizontalAdvance(t.text) * t.size / t.base_px + 1.0
        return tl.text_box(t.rect, t.flags, w)

    # ── Resize handle (box symbols only) ───────────────────────────────────────

    def _resizable(self) -> bool:
        """
        A generated box: eight grips and draggable pins. Not a drawn symbol — its pins are fixed (§163) —
        and not a test contact, which moves like a connector (its grips covered the small lead, and its
        wire end could be dragged along it: found in the hand test, §176).
        """
        return not self.is_connector and not self.is_splice and not self.is_busbar and not self.is_drawn \
            and not self.is_test_contact

    def _grip_rects(self) -> dict[str, QRectF]:
        """Eight grips, like a drawing program (§142): the corners and the middle of each edge."""
        r = self._body_rect
        s = _RESIZE_HANDLE_SIZE
        pts = {"tl": r.topLeft(), "t": QPointF(r.center().x(), r.top()), "tr": r.topRight(),
               "r": QPointF(r.right(), r.center().y()), "br": r.bottomRight(),
               "b": QPointF(r.center().x(), r.bottom()), "bl": r.bottomLeft(), "l": QPointF(r.left(), r.center().y())}
        return {k: QRectF(pt.x() - s / 2, pt.y() - s / 2, s, s) for k, pt in pts.items()}

    def _grip_at(self, pos: QPointF) -> str | None:
        if not (self._resizable() and self.isSelected()) or self._pin_at(pos) is not None:
            return None
        return next((k for k, rect in self._grip_rects().items() if rect.contains(pos)), None)

    def _pin_at(self, pos: QPointF) -> str | None:
        """A box's pin square under pos (§142): picked up from a generous area, selected or not."""
        if not self._resizable():
            return None
        near = [pp for pp in self._pin_points
                if abs(pp.x - pos.x()) <= _PIN_HIT_MM and abs(pp.y - pos.y()) <= _PIN_HIT_MM]
        hit = min(near, key=lambda pp: (pp.x - pos.x()) ** 2 + (pp.y - pos.y()) ** 2, default=None)
        return hit.pin_number if hit is not None else None

    def _pin_spot(self, local: QPointF) -> tuple[str, float]:
        """
        Where a dragged pin square lands (§142): the nearest spot on the border,
        along its side on the sheet's wire grid, so wires drawn on the grid meet it.
        """
        w, h = self._body_rect.width(), self._body_rect.height()
        side, off = nearest_side(local.x(), local.y(), w, h, 0.001)
        scene = self.scene()
        g = (getattr(scene, "wire_snap_grid_mm", 0) or getattr(scene, "snap_grid_mm", 0)) if scene else 0
        if not g:
            return nearest_side(local.x(), local.y(), w, h)
        at = self.mapToScene(side_point(side, off, w, h))
        back = self.mapFromScene(QPointF(round(at.x() / g) * g, round(at.y() / g) * g))
        along, length = (back.y(), h) if side in ("left", "right") else (back.x(), w)
        if along < -1e-6 or along > length + 1e-6:          # the grid point is past the corner: the step
            return nearest_side(local.x(), local.y(), w, h)
        return side, round(min(max(along, 0.0), length), 3)

    def _pos_in_resize_handle(self, pos: QPointF) -> bool:
        return self._grip_at(pos) is not None

    # ── Paint ─────────────────────────────────────────────────────────────────

    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionGraphicsItem,
        widget: QWidget | None = None,
    ) -> None:
        if self.is_connector:
            self._paint_connector(painter)
            self._paint_inner_names(painter)
        elif self.is_splice:
            self._paint_splice(painter)
        elif self.is_busbar:
            self._paint_busbar(painter)
        elif self.is_test_contact:
            self._paint_contact(painter)
        elif self.is_drawn:
            self._paint_drawn(painter)
        else:
            self._paint_box(painter)

    def _paint_busbar(self, painter: QPainter) -> None:
        selected = self.isSelected()
        pen = QPen(PAL.select if selected else PAL.comp_border, _BORDER_W * (1.5 if selected else 1.0))
        pen.setCosmetic(False)
        painter.setPen(pen)
        painter.setBrush(QBrush(_BUSBAR_FILL_SEL if selected else _BUSBAR_FILL))
        painter.drawRoundedRect(self._body_rect, 0.8, 0.8)
        painter.setBrush(QBrush(QColor("#FFFFFF")))
        painter.setPen(QPen(PAL.comp_border, 0.25))
        for pp in self._pin_points:
            painter.drawEllipse(QPointF(pp.x, pp.y), _BUSBAR_HOLE_R, _BUSBAR_HOLE_R)
        self._paint_texts(painter)

    def _paint_splice(self, painter: QPainter) -> None:
        colour = PAL.select if self.isSelected() else PAL.splice
        pen = QPen(colour, _STUB_LINE_WIDTH_MM)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        for pp in self._pin_points:
            painter.drawLine(QPointF(0, 0), QPointF(pp.x, pp.y))
        painter.setBrush(QBrush(colour))
        painter.drawEllipse(QPointF(0, 0), _SPLICE_DOT_R, _SPLICE_DOT_R)
        if self._hovered:   # show where further wires can attach
            hint = QPen(PAL.pin, 0.15)
            hint.setStyle(Qt.PenStyle.DotLine)
            painter.setPen(hint)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            for x, y in self.free_slots():
                painter.drawEllipse(QPointF(x, y), 0.4, 0.4)
        self._paint_texts(painter)

    def _paint_box(self, painter: QPainter) -> None:
        selected = self.isSelected()

        # ── Body ──────────────────────────────────────────────────────────────
        fill = PAL.comp_fill_sel if selected else PAL.comp_fill
        border_color = PAL.select if selected else PAL.comp_border
        border_width = _BORDER_W * (1.5 if selected else 1.0)

        pen = QPen(border_color, border_width)
        pen.setCosmetic(False)
        painter.setPen(pen)
        painter.setBrush(QBrush(fill))
        painter.drawRect(self._body_rect)

        # ── HV indicator ──────────────────────────────────────────────────────
        if self._pl.sub_type and "hv" in (self._pl.sub_type or "").lower():
            painter.setPen(QPen(_HV_INDICATOR, 0.3))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            r = self._body_rect.adjusted(0.5, 0.5, -0.5, -0.5)
            painter.drawRect(r)

        # ── Designation and component name ────────────────────────────────────
        self._paint_texts(painter)

        # ── Pins: circles, unlike the square resize grips (§144) ──────────────
        pin_pen = QPen(PAL.pin, 0.2)
        pin_pen.setCosmetic(False)
        painter.setPen(pin_pen)
        painter.setBrush(QBrush(QColor("#FFFFFF")))
        hs = _PIN_SIZE / 2
        for pp in self._pin_points:
            if pp.pin_number == self._hover_pin or (self._pin_drag and pp.pin_number == self._pin_drag[0]):
                continue
            painter.drawEllipse(QRectF(pp.x - hs, pp.y - hs, _PIN_SIZE, _PIN_SIZE))
        lit = self._pin_drag[0] if self._pin_drag else self._hover_pin
        for pp in self._pin_points:                       # the one under the mouse / being dragged (§142)
            if pp.pin_number == lit:
                painter.setPen(QPen(PAL.select, 0.3))
                painter.setBrush(QBrush(PAL.comp_fill_sel))
                big = _PIN_SIZE * 1.6
                painter.drawEllipse(QRectF(pp.x - big / 2, pp.y - big / 2, big, big))

        # ── Resize grips (§142) ───────────────────────────────────────────────
        if selected:
            painter.setPen(QPen(PAL.handle, 0.25))
            painter.setBrush(QBrush(QColor("#FFFFFF")))
            for hr in self._grip_rects().values():
                painter.drawRect(hr.adjusted(0.4, 0.4, -0.4, -0.4))

    def _paint_connector(self, painter: QPainter) -> None:
        selected = self.isSelected()
        line_color = PAL.select if selected else PAL.pin

        pen = QPen(line_color, _STUB_LINE_WIDTH_MM)
        pen.setCosmetic(False)
        pen.setCapStyle(Qt.PenCapStyle.FlatCap)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)

        r = self._body_rect
        spine_top = QPointF(self._spine_x, 0.0)
        spine_bottom = QPointF(self._spine_x, r.height())
        if self._pin_points:
            painter.drawLine(spine_top, spine_bottom)

        for pp in self._pin_points:
            gender = self._pin_genders.get(pp.pin_id, "unspecified")
            spine_pt = QPointF(self._spine_x, pp.y)
            tip_pt = QPointF(self._spine_x + _STUB_LENGTH_MM, pp.y)   # mating face

            if gender == "female":
                # Draw the stub up to the near edge of the cap circle, then
                # an open (unfilled) half-circle whose OPEN side faces away
                # from the pin line (outward, past the tip) — the line
                # touches the curved outside of the half-circle, not the
                # flat open side.
                r_cap = _FEMALE_CAP_RADIUS
                line_end_x = tip_pt.x() - r_cap
                painter.drawLine(spine_pt, QPointF(line_end_x, pp.y))
                cap_rect = QRectF(tip_pt.x() - r_cap, pp.y - r_cap, r_cap * 2, r_cap * 2)
                painter.drawArc(cap_rect, 90 * 16, 180 * 16)
            elif gender != "male":
                # No gender given anywhere (§173): a plain thin line to the mating face, claiming none.
                painter.drawLine(spine_pt, tip_pt)
            else:
                # Male cavity: plain stub, thickened for the last stretch
                # to read as a solid blade/pin contact.
                bar_start_x = tip_pt.x() - _MALE_CAP_LENGTH
                painter.drawLine(spine_pt, QPointF(bar_start_x, pp.y))
                bar_pen = QPen(line_color, _MALE_CAP_WIDTH_MM)
                bar_pen.setCosmetic(False)
                bar_pen.setCapStyle(Qt.PenCapStyle.FlatCap)
                painter.setPen(bar_pen)
                painter.drawLine(QPointF(bar_start_x, pp.y), tip_pt)
                painter.setPen(pen)

        # ── HV indicator ──────────────────────────────────────────────────────
        if self._pl.sub_type and "hv" in (self._pl.sub_type or "").lower():
            painter.setPen(QPen(_HV_INDICATOR, 0.3))
            painter.drawLine(spine_top + QPointF(-1.0, 0), spine_top + QPointF(1.0, 0))
            painter.drawLine(spine_bottom + QPointF(-1.0, 0), spine_bottom + QPointF(1.0, 0))

        # ── Cavity numbers, designation (above), component name (below) ───────
        self._paint_texts(painter)

    # ── Texts (placed by the symbol layout, §129) ──────────────────────────────

    def _layout(self):
        if self.layout_override is not None:
            return self.layout_override
        from app.database import symbol_layouts as sl
        return sl.layout_for(sl.symbol_type_of(self._pl.component_type), self._pl.component_id or None)

    def _standard_texts(self) -> list[tuple]:
        """(key, rect, flags, text, font px, bold, colour): where the texts stood before layouts."""
        A = Qt.AlignmentFlag
        r = self._body_rect
        desig, name = round(_DESIG_FONT_PX), round(_NAME_FONT_PX)
        if self.is_drawn:                 # its texts are the symbol's own fields (§163)
            return []
        if self.is_splice:
            rect = self._splice_text_rect()
            side = A.AlignLeft if rect.left() > 0 else A.AlignRight
            return [("designation", rect, side | A.AlignVCenter, self._pl.designation or "SP?",
                     desig, True, PAL.text)]
        if self.is_busbar:   # designation above the bar; its name to the right, clear of the wires (§136)
            band = QRectF(r.left() - 10.0, 0, r.width() + 20.0, 0)
            return [
                ("designation", QRectF(band.left(), r.top() - _DESIG_FONT_PX - _PADDING, band.width(),
                                       _DESIG_FONT_PX + 1), A.AlignHCenter | A.AlignBottom,
                 self._pl.designation or "—", desig, True, PAL.text),
                ("name", QRectF(r.right() + _PADDING, r.center().y() - (_NAME_FONT_PX + 1) / 2, _LABEL_BAND_MM,
                                _NAME_FONT_PX + 1),
                 A.AlignLeft | A.AlignVCenter, self._pl.component_name, name, False, PAL.subtext),
            ]
        if self.is_test_contact:
            # At the wire end, ending at the round pin end — away from the tip and the connector's pin
            # numbers (§169): the designation above the wire; below it the pin chosen for the contact,
            # when shown (§176 — the pin it sits on is no longer written there).
            out = [("designation", QRectF(-18.0, r.top() - _DESIG_FONT_PX - 1.0, 18.6, _DESIG_FONT_PX + 1),
                    A.AlignRight | A.AlignBottom, self._pl.designation or "TP?", desig, True, PAL.text)]
            if self._pl.pin_text:
                out.append(("name", QRectF(-22.0, r.bottom() + 0.2, 22.6, _NAME_FONT_PX + 1),
                            A.AlignRight | A.AlignTop, self._pl.pin_text, name, False, PAL.subtext))
            return out
        if not self.is_connector:
            out = [
                ("designation", QRectF(r.left() + _PADDING, r.top() + _PADDING,
                                       r.width() - _PADDING * 2, r.height() * 0.45),
                 A.AlignLeft | A.AlignTop, self._pl.designation or "—", desig, True, PAL.text),
            ]
            name_top = r.top() + r.height() * 0.45
            if self._pl.value:
                # Under the designation, at its height (§175); the name moves down to make room.
                top = r.top() + _PADDING + _DESIG_FONT_PX + 0.4
                out.append(("value", QRectF(r.left() + _PADDING, top, r.width() - _PADDING * 2,
                                            _DESIG_FONT_PX + 1),
                            A.AlignLeft | A.AlignTop, self._pl.value, desig, False, PAL.text))
                name_top = max(name_top, top + _DESIG_FONT_PX + 0.6)
                if name_top + _NAME_FONT_PX + 0.4 > r.bottom():
                    # No room left in a small box: the name goes just under it, uncut (§175).
                    out.append(("name", QRectF(r.left() + _PADDING, r.bottom() + 0.4,
                                               max(r.width() - _PADDING * 2, _LABEL_BAND_MM), _NAME_FONT_PX + 1),
                                A.AlignLeft | A.AlignTop, self._pl.component_name, name, False, PAL.subtext))
                    return out
            out.append(("name", QRectF(r.left() + _PADDING, name_top,
                                       r.width() - _PADDING * 2, max(r.bottom() - _PADDING - name_top, _NAME_FONT_PX + 1)),
                        A.AlignLeft | A.AlignTop, self._pl.component_name, name, False, PAL.subtext))
            return out
        # Each cavity's number just above its stub; a label band at least
        # _LABEL_BAND_MM wide, centred on the (narrow) stub column, for the
        # designation above and the component name below.
        texts = [("pin_numbers", QRectF(self._spine_x + 0.3, pp.y - _PIN_NUM_FONT_PX - 0.4,
                                        _STUB_LENGTH_MM - 0.6, _PIN_NUM_FONT_PX + 0.6),
                  A.AlignLeft | A.AlignBottom, pp.pin_number, round(_PIN_NUM_FONT_PX), False, PAL.subtext)
                 for pp in self._pin_points]
        label_w = max(r.width(), _LABEL_BAND_MM)
        label_left = r.center().x() - label_w / 2
        if self._pl.part_role == "builtin":
            # On its device's border (§142): the texts start at the spine and run outward,
            # off the device box; mirrored (left edge), their alignment is mirrored too.
            side = A.AlignRight if self._pl.mirror_x else A.AlignLeft
            return texts + [
                ("designation", QRectF(r.left() + 0.4, r.top() - _DESIG_FONT_PX - _PADDING, label_w,
                                       _DESIG_FONT_PX + 1),
                 side | A.AlignBottom, self._pl.designation or "—", desig, True, PAL.text),
                ("name", QRectF(r.left() + 0.4, r.bottom() + _PADDING * 0.3, label_w, _NAME_FONT_PX + 1),
                 side | A.AlignTop, self._name_text, name, False, PAL.subtext),
            ]
        if self.mated_with is not None:
            # Mated (§137): the name on this connector's own side of the faces,
            # so the pair's two names do not lie on top of each other. The
            # text keeps to the faces; mirrored, its alignment is mirrored too.
            side = A.AlignLeft if self._pl.mirror_x else A.AlignRight
            return texts + [
                ("designation", QRectF(label_left, r.top() - _DESIG_FONT_PX - _PADDING, label_w,
                                       _DESIG_FONT_PX + 1),
                 A.AlignHCenter | A.AlignBottom, self._pl.designation or "—", desig, True, PAL.text),
                ("name", QRectF(r.right() - _MATED_NAME_GAP - label_w, r.bottom() + _PADDING * 0.3, label_w,
                                _NAME_FONT_PX + 1),
                 side | A.AlignTop, self._name_text, name, False, PAL.subtext),
            ]
        return texts + [
            ("designation", QRectF(label_left, r.top() - _DESIG_FONT_PX - _PADDING, label_w, _DESIG_FONT_PX + 1),
             A.AlignHCenter | A.AlignBottom, self._pl.designation or "—", desig, True, PAL.text),
            ("name", QRectF(label_left, r.bottom() + _PADDING * 0.3, label_w, _NAME_FONT_PX + 1),
             A.AlignHCenter | A.AlignTop, self._name_text, name, False, PAL.subtext),
        ]

    @property
    def _name_text(self) -> str:
        """The component name; a device assembly's fitted connector says so (§141)."""
        return self._pl.component_name + ("  · fitted" if self._pl.part_role == "fitted" else "")

    def _texts(self) -> list[_Text]:
        layout = self._layout()
        out = []
        for key, rect, flags, text, px, bold, colour in self._standard_texts():
            style = layout.text(key)
            styled, styled_flags = tl.styled_rect(rect, flags, style, self.anchor_body(key))
            out.append(_Text(key, styled, styled_flags, text, px * style.size, px, bold, colour, style.shown))
        return out

    def anchor_body(self, key: str) -> QRectF | None:
        """The body a text's anchor is on (connector / device designation and name), else None."""
        from app.database.symbol_layouts import ANCHORED_TEXTS, symbol_type_of
        return self._body_rect if (symbol_type_of(self._pl.component_type), key) in ANCHORED_TEXTS else None

    def layout_rect(self, key: str, style) -> tuple[QRectF, Qt.AlignmentFlag] | None:
        """Where a text (its first, for pin numbers) is drawn under a given style: rect and flags."""
        for k, rect, flags, *_rest in self._standard_texts():
            if k == key:
                return tl.styled_rect(rect, flags, style, self.anchor_body(key))
        return None

    def rebased(self, key: str, style, anchor: str | None = None):
        """The style anchored (to `anchor`, else the nearest point), the text staying where it is."""
        body = self.anchor_body(key)
        placed = self.layout_rect(key, style)
        if body is None or placed is None:
            return style
        return tl.rebase(style, placed[0], placed[1], body, anchor)

    def text_rects(self) -> dict[str, QRectF]:
        """Layout preview: where each text lies, in local mm (pin numbers: the first pin's), shown or not."""
        rects: dict[str, QRectF] = {}
        for t in self._texts():
            if t.key not in rects:
                rects[t.key] = self._visible(t.rect, t.flags, t.text, t.base_px, t.bold, t.size)
        return rects

    @staticmethod
    def _visible(rect: QRectF, flags, text: str, base_px: int, bold: bool, size: float) -> QRectF:
        """Where the text itself lies in its rect (its width and height, by its alignment)."""
        font = QFont("Arial")
        font.setPixelSize(base_px)
        font.setBold(bold)
        w = QFontMetricsF(font).horizontalAdvance(text) * size / base_px + 0.6
        box = tl.text_box(rect, flags, w)
        h = size + 0.6                              # the text's height, at the rect's text edge
        top = (box.bottom() - h if flags & Qt.AlignmentFlag.AlignBottom
               else box.center().y() - h / 2 if flags & Qt.AlignmentFlag.AlignVCenter else box.top())
        return QRectF(box.left(), top, box.width(), h)

    def visible_rect(self, key: str, style) -> QRectF | None:
        """Where a text itself lies under a given style (the first, for pin numbers)."""
        for k, rect, flags, text, px, bold, _colour in self._standard_texts():
            if k == key:
                styled, styled_flags = tl.styled_rect(rect, flags, style, self.anchor_body(key))
                return self._visible(styled, styled_flags, text, px, bold, px * style.size)
        return None

    def _paint_texts(self, painter: QPainter) -> None:
        for t in self._texts():
            if not t.shown:
                continue
            font = QFont("Arial")
            font.setBold(t.bold)
            painter.setPen(t.colour)
            if t.size == t.base_px:                   # standard size: exactly as before
                font.setPixelSize(t.base_px)
                painter.setFont(font)
                self._draw_text(painter, t.rect, t.flags, t.text)
            else:
                font.setPixelSize(_BIG_PX)
                painter.setFont(font)
                self._draw_text(painter, t.rect, t.flags, t.text, scale=t.size / _BIG_PX)

    @staticmethod
    def _emit_text(painter: QPainter, rect: QRectF, flags, text: str, scale: float | None) -> None:
        if scale is None:
            painter.drawText(rect, flags, text)
            return
        painter.save()
        painter.translate(rect.topLeft())
        painter.scale(scale, scale)
        painter.drawText(QRectF(0, 0, rect.width() / scale, rect.height() / scale), flags, text)
        painter.restore()

    def _draw_text(self, painter: QPainter, rect: QRectF, flags, text: str,
                   scale: float | None = None) -> None:
        """
        drawText that stays readable on a mirrored placement: the text is
        flipped back within its own rect, so it still sits where the
        mirrored symbol puts it but does not read backwards. scale: a
        resized text, drawn with a large font scaled down to its size.
        """
        if not (self._pl.mirror_x or self._pl.mirror_y):
            self._emit_text(painter, rect, flags, text, scale)
            return
        painter.save()
        c = rect.center()
        painter.translate(c)
        painter.scale(-1.0 if self._pl.mirror_x else 1.0, -1.0 if self._pl.mirror_y else 1.0)
        painter.translate(-c)
        if self._pl.mirror_x:   # keep left/right alignment visually where it was
            if flags & Qt.AlignmentFlag.AlignLeft:
                flags = (flags & ~Qt.AlignmentFlag.AlignLeft) | Qt.AlignmentFlag.AlignRight
            elif flags & Qt.AlignmentFlag.AlignRight:
                flags = (flags & ~Qt.AlignmentFlag.AlignRight) | Qt.AlignmentFlag.AlignLeft
        if self._pl.mirror_y:
            if flags & Qt.AlignmentFlag.AlignTop:
                flags = (flags & ~Qt.AlignmentFlag.AlignTop) | Qt.AlignmentFlag.AlignBottom
            elif flags & Qt.AlignmentFlag.AlignBottom:
                flags = (flags & ~Qt.AlignmentFlag.AlignBottom) | Qt.AlignmentFlag.AlignTop
        self._emit_text(painter, rect, flags, text, scale)
        painter.restore()

    # ── Hover ─────────────────────────────────────────────────────────────────

    _GRIP_CURSORS = {"tl": Qt.CursorShape.SizeFDiagCursor, "br": Qt.CursorShape.SizeFDiagCursor,
                     "tr": Qt.CursorShape.SizeBDiagCursor, "bl": Qt.CursorShape.SizeBDiagCursor,
                     "l": Qt.CursorShape.SizeHorCursor, "r": Qt.CursorShape.SizeHorCursor,
                     "t": Qt.CursorShape.SizeVerCursor, "b": Qt.CursorShape.SizeVerCursor}

    def _light_device_pin(self, scene_pos: QPointF | None) -> bool:
        """
        Over a part (its texts) where its device has a pin circle: light that
        pin up, as if the mouse were on the device (§144). Returns whether one is.
        """
        dev = self.device_item()
        if dev is None:
            return False
        pin = dev._pin_at(dev.mapFromScene(scene_pos)) if scene_pos is not None else None
        if pin != dev._hover_pin:
            dev._hover_pin = pin
            dev.update()
        return pin is not None

    def hoverMoveEvent(self, event) -> None:  # type: ignore[override]
        if self._light_device_pin(event.scenePos()):
            self.setCursor(Qt.CursorShape.SizeAllCursor)
            super().hoverMoveEvent(event)
            return
        grip = self._grip_at(event.pos())
        pin = self._pin_at(event.pos()) if grip is None else None
        if pin != self._hover_pin:
            self._hover_pin = pin
            self.update()
        if grip is not None:
            self.setCursor(self._GRIP_CURSORS[grip])
        elif pin is not None:
            self.setCursor(Qt.CursorShape.SizeAllCursor)
        else:
            self.unsetCursor()
        super().hoverMoveEvent(event)

    def hoverEnterEvent(self, event) -> None:  # type: ignore[override]
        self._hovered = True
        self.update()
        super().hoverEnterEvent(event)

    def hoverLeaveEvent(self, event) -> None:  # type: ignore[override]
        self._light_device_pin(None)
        self._hovered = False
        self._hover_pin = None
        self.unsetCursor()
        self.update()
        super().hoverLeaveEvent(event)

    # ── Position / size tracking ───────────────────────────────────────────────

    # ── Mating (connector ↔ counterpart) ───────────────────────────────────────

    def mating_faces(self, pos: QPointF | None = None) -> dict[str, tuple[QPointF, QPointF, str]]:
        """
        Connector only: pin number → (mating-face point in scene coordinates,
        unit direction the face points in, gender), with the item at `pos`
        (default: where it is). The face is the stub's far end: the female
        half-circle's centre / the male bar's end.
        """
        if not self.is_connector:
            return {}
        t = self.transform()
        origin = pos if pos is not None else self.pos()
        faces = {}
        for pp in self._pin_points:
            back = t.map(QPointF(self._spine_x, pp.y))
            tip = t.map(QPointF(self._spine_x + _STUB_LENGTH_MM, pp.y))
            d = tip - back
            length = math.hypot(d.x(), d.y()) or 1.0
            faces[pp.pin_number] = (origin + tip, QPointF(d.x() / length, d.y() / length),
                                    self._pin_genders.get(pp.pin_id, "unspecified"))
        return faces

    @property
    def takes_contacts(self) -> bool:
        """A test contact's tip can sit on its pins (§169: connectors; §176: devices too)."""
        return self.is_connector or (self._pl.component_type == "device" and not self.is_test_contact)

    def contact_faces(self) -> dict[str, tuple[QPointF, QPointF, str]]:
        """
        Where a test contact's tip sits on each pin, as mating_faces: a
        connector's mating faces; a device's pin points with the way a wire
        leaves them (§176 — the contact sits in line, pointing into the pin).
        """
        if self.is_connector:
            return self.mating_faces()
        if not self.takes_contacts:
            return {}
        exits = self.box_exits()
        out = {}
        for pp in self._pin_points:
            way = exits.get(pp.pin_id)
            if way is None:
                continue
            d = QPointF(float(way[1][0]), float(way[1][1]))
            length = math.hypot(d.x(), d.y()) or 1.0
            out[pp.pin_number] = (self.mapToScene(QPointF(pp.x, pp.y)), QPointF(d.x() / length, d.y() / length),
                                  "unspecified")
        return out

    def device_item(self) -> "PlacementItem | None":
        """A part's device (its parent item) on the same sheet, if drawn there."""
        scene = self.scene()
        if scene is None or self._pl.parent_instance_id is None:
            return None
        return next((it for it in scene.items() if isinstance(it, PlacementItem)
                     and it.instance_id == self._pl.parent_instance_id), None)

    def set_mated_with(self, other: "PlacementItem | None") -> None:
        """Snapped to `other` or not; the name moves to this connector's own side when mated."""
        if other is not self.mated_with:
            self.prepareGeometryChange()
            self.mated_with = other
            self.update()

    def faces_meet(self, other: "PlacementItem", mine: dict, offset: QPointF) -> bool:
        """
        Would `mine` (shifted by offset) meet other's faces pin for pin: the
        same pin numbers, facing each other, male on female? Only the drawing;
        whether the two may mate is the library's Mates with list (§137).
        """
        theirs = other.mating_faces()
        if not mine or set(mine) != set(theirs):
            return False
        for num, (tip, d, gender) in mine.items():
            o_tip, o_d, o_gender = theirs[num]
            moved = tip + offset
            if math.hypot(moved.x() - o_tip.x(), moved.y() - o_tip.y()) > _MATE_TOL_MM:
                return False
            if d.x() * o_d.x() + d.y() * o_d.y() > -0.99:          # must face each other
                return False
            if gender == o_gender and gender != "unspecified":    # male on male, female on female
                return False                                        # (a pin without a gender fits any, §173)
        return True

    def _snap_to_counterpart(self, new_pos: QPointF) -> QPointF:
        """
        While dragged: if a connector's faces are near and the library lists
        the two for each other (Mates with, §137), line up with it. One that
        would fit but is not listed does not snap: refused_by names it.
        """
        from app.database.matings import allowed
        self.set_mated_with(None)
        self.refused_by = None
        scene = self.scene()
        mine = self.mating_faces(new_pos)
        if scene is None or not mine:
            return new_pos
        ref = sorted(mine)[0]
        best: tuple[float, QPointF, PlacementItem] | None = None
        for other in scene.items():
            if other is self or not isinstance(other, PlacementItem) or not other.is_connector:
                continue
            if other.isSelected():           # moving together with this one
                continue
            theirs = other.mating_faces()
            if ref not in theirs:
                continue
            offset = theirs[ref][0] - mine[ref][0]
            dist = math.hypot(offset.x(), offset.y())
            if dist <= MATE_SNAP_RADIUS_MM and (best is None or dist < best[0]) \
                    and self.faces_meet(other, mine, offset):
                if not allowed(self._pl.component_id, other._pl.component_id):
                    self.refused_by = other
                    continue
                best = (dist, offset, other)
        if best is None:
            return new_pos
        self.refused_by = None
        self.set_mated_with(best[2])
        return new_pos + best[1]

    # ── Grid snap ──────────────────────────────────────────────────────────────

    def _grid_offset(self, pos: QPointF) -> QPointF:
        """
        Shift that puts the symbol's first pin (where wires attach) on the
        scene's snap grid with the item at `pos`; the origin if it has no pins.
        """
        g = getattr(self.scene(), "snap_grid_mm", 0) or 0
        if g <= 0:
            return QPointF(0, 0)
        # A splice snaps its dot (ports come and go); others their first pin.
        ref = (self.transform().map(QPointF(self._pin_points[0].x, self._pin_points[0].y))
               if self._pin_points and not self.is_splice else self.transform().map(QPointF(0, 0)))
        p = pos + ref
        return QPointF(round(p.x() / g) * g - p.x(), round(p.y() / g) * g - p.y())

    def snap_to_grid(self) -> None:
        """Put the first pin back on the grid (after a rotate / flip)."""
        off = self._grid_offset(self.pos())
        if abs(off.x()) > 1e-9 or abs(off.y()) > 1e-9:
            self.setPos(self.pos() + off)

    def itemChange(self, change, value):  # type: ignore[override]
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionChange:
            scene = self.scene()
            # Interactive drags only (this item, or any selected item moving
            # with it): loading and wire-follow updates keep exact positions.
            if scene is not None and scene.mouseGrabberItem() is not None and not self._resizing:
                value = value + self._grid_offset(value)
                dev = self.device_item() if self._dragging and self._pl.part_role == "builtin" else None
                if dev is not None and not dev.isSelected():
                    from app.canvas import parts_layout
                    fixed = parts_layout.drawn_pose(dev, self)
                    if fixed is not None:          # its spot on a drawn symbol is fixed (§163)
                        return fixed
                    # A built-in connector slides along its device's border, facing out (§142).
                    self.border_spot = parts_layout.spot_near(dev, self, value)
                    return parts_layout.pose(dev, self, *self.border_spot)
                if self._dragging and self.is_connector:
                    value = self._snap_to_counterpart(value)   # mating wins over the grid
                elif self._dragging and self.is_test_contact:
                    value = self._snap_contact(value)          # onto a pin, over the grid (§169)
                return value
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged:
            self._pl.x_mm = self.pos().x()
            self._pl.y_mm = self.pos().y()
        elif change == QGraphicsItem.GraphicsItemChange.ItemSelectedHasChanged:
            self.selected_changed.emit(self._pl.id, bool(value))
            if not value:
                self.unsetCursor()
        return super().itemChange(change, value)

    def mousePressEvent(self, event) -> None:  # type: ignore[override]
        dev = self.device_item()
        if dev is not None and dev._pin_at(dev.mapFromScene(event.scenePos())) is not None:
            event.ignore()               # the device's pin square under a part's texts: the device takes it (§144)
            return
        self.border_spot = None
        grip = self._grip_at(event.pos())
        pin = self._pin_at(event.pos())
        self._dragging = grip is None and pin is None
        self.press_pos = QPointF(self.pos())
        self.refused_by = None
        if pin is not None:                                 # drag a pin square along the border (§142)
            if not self.isSelected():                       # picked up without selecting first
                scene = self.scene()
                if scene is not None and not (event.modifiers() & Qt.KeyboardModifier.ShiftModifier):
                    scene.clearSelection()
                self.setSelected(True)
            self._pin_drag = (pin, dict(self._pl.pin_layout or {}))
            event.accept()
            return
        if grip is not None:
            self._resizing = True
            self._grip = grip
            self._grip_start = (QRectF(self._body_rect), self.sceneTransform())
            self._resize_start_mouse = event.scenePos()
            self._freeze_layout()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # type: ignore[override]
        if self._pin_drag is not None:
            num, before = self._pin_drag
            local = self.mapFromScene(event.scenePos())
            layout = self.pin_layout_now()
            layout[num] = list(self._pin_spot(local))
            self._pl.pin_layout = {**before, "pins": layout}
            self._compute_pin_points(self._body_rect.width(), self._body_rect.height())
            self.update()
            event.accept()
            return
        if self._resizing:
            self._resize_to(event.scenePos())
            event.accept()
            return
        super().mouseMoveEvent(event)

    def _freeze_layout(self) -> None:
        """
        At a grip's press (§142): where every pin and built-in connector is
        now. Resizing then moves only the dragged edges: what sits on the
        others keeps its place on the sheet (the drawing gets its own pin
        layout; Reset Pin Layout gives the library's again).
        """
        pins = self.pin_layout_now() if self._pin_points else {}
        spans = self._builtin_spans()
        parts = {slot: [side, off] for slot, (side, off, _half) in spans.items()}
        halves = {slot: half for slot, (_side, _off, half) in spans.items()}
        self._grip_layout = (dict(self._pl.pin_layout or {}), pins, parts, halves)

    def _builtin_spans(self) -> dict[str, tuple[str, float, float]]:
        """This device's built-in connectors on its border: slot → (side, mm of its middle, half its length)."""
        scene = self.scene()
        if scene is None or not self._resizable():
            return {}
        from app.canvas import parts_layout
        out: dict = {}
        for it in scene.items():
            if isinstance(it, PlacementItem) and it is not self \
                    and it.placement_data.parent_instance_id == self.instance_id \
                    and it.placement_data.part_role == "builtin":
                side, off = parts_layout.spot_near(self, it, it.pos(), step=0.001)
                out[it.placement_data.part_slot] = (side, off, it._body_rect.height() / 2)
        return out

    def _resize_to(self, mouse: QPointF) -> None:
        """
        Drag a grip: its edges move, the opposite ones stay put in the sheet
        (rotated too), and so do the pins and built-in connectors on the edges
        not dragged. The box cannot shrink past them.
        """
        start, scene_t = self._grip_start
        inv, _ok = scene_t.inverted()
        d = inv.map(mouse) - inv.map(self._resize_start_mouse)
        left, top, right, bottom = start.left(), start.top(), start.right(), start.bottom()
        grip = self._grip or ""
        layout, pins, parts, halves = self._grip_layout or ({}, {}, {}, {})
        spots = [(str(sp[0]), float(sp[1]), 0.0) for sp in pins.values()] + \
            [(str(sp[0]), float(sp[1]), halves.get(slot, 0.0)) for slot, sp in parts.items()]
        along_y = [(off, half) for side, off, half in spots if side in ("left", "right")]
        along_x = [(off, half) for side, off, half in spots if side in ("top", "bottom")]
        if "l" in grip:
            left = min(left + d.x(), right - _MIN_W, *(off - half for off, half in along_x))
        if "r" in grip:
            right = max(right + d.x(), left + _MIN_W, *(off + half for off, half in along_x))
        if "t" in grip:
            top = min(top + d.y(), bottom - _MIN_H, *(off - half for off, half in along_y))
        if "b" in grip:
            bottom = max(bottom + d.y(), top + _MIN_H, *(off + half for off, half in along_y))
        w = math.ceil((right - left) * 2 - 1e-6) / 2 if spots else round((right - left) * 2) / 2
        h = math.ceil((bottom - top) * 2 - 1e-6) / 2 if spots else round((bottom - top) * 2) / 2
        if "l" in grip:
            left = right - w
        if "t" in grip:
            top = bottom - h
        if spots:                                   # measured from the new top / left: the same place
            def moved(sp: list) -> list:
                side, off = str(sp[0]), float(sp[1])
                upright = side in ("left", "right")
                return [side, round(min(max(off - (top if upright else left), 0.0), h if upright else w), 3)]
            new = {k: v for k, v in layout.items() if k not in ("pins", "parts")}
            if pins:
                new["pins"] = {no: moved(sp) for no, sp in pins.items()}
            if parts or "parts" in layout:
                new["parts"] = {**(layout.get("parts") or {}), **{slot: moved(sp) for slot, sp in parts.items()}}
            self._pl.pin_layout = new
        self.prepareGeometryChange()
        self._pl.width_override_mm = w
        self._pl.height_override_mm = h
        self._body_rect = QRectF(0, 0, w, h)
        self._compute_pin_points(w, h)
        self._apply_symbol_transform()
        self.setPos(scene_t.map(QPointF(left, top)) - self.transform().map(QPointF(0, 0)))
        self.update()

    def mouseReleaseEvent(self, event) -> None:  # type: ignore[override]
        if self._pin_drag is not None:
            num, before = self._pin_drag
            self._pin_drag = None
            mine = next((pp for pp in self._pin_points if pp.pin_number == num), None)
            crowded = mine is not None and any(
                pp is not mine and abs(pp.x - mine.x) < _PIN_MIN_GAP_MM and abs(pp.y - mine.y) < _PIN_MIN_GAP_MM
                for pp in self._pin_points)
            if mine is not None and not crowded:            # nor where a built-in connector sits (§144)
                w, h = self._body_rect.width(), self._body_rect.height()
                side, off = nearest_side(mine.x, mine.y, w, h, 0.001)
                crowded = any(s == side and abs(off - mid) < half + _PIN_MIN_GAP_MM
                              for s, mid, half in self._builtin_spans().values())
            if crowded:                                      # not on top of another pin: back
                self._pl.pin_layout = before
                self._compute_pin_points(self._body_rect.width(), self._body_rect.height())
                self.update()
            elif self._pl.pin_layout != before:
                self.pin_layout_changed.emit(self._pl.id, dict(self._pl.pin_layout))
            event.accept()
            return
        if self._resizing:
            self._resizing = False
            self._grip = None
            self.resize_finished.emit(
                self._pl.id, self._body_rect.width(), self._body_rect.height()
            )
            event.accept()
            return
        super().mouseReleaseEvent(event)
        self._dragging = False
        self.move_finished.emit(self._pl.id, self._pl.x_mm, self._pl.y_mm)
