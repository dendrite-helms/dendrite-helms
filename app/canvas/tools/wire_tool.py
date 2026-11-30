# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — WireTool.
Orthogonal wire drawing state machine for the logical canvas.

Usage:
  Activate:        W key (from SheetScene)
  Place point:     Left-click (the wire drawn so far stays shown dotted)
  Finish wire:     Double-click  OR  click on a component pin (the tool then
                   stays active for the next wire)
  Cancel:          Escape

Points snap to a component pin within PIN_SNAP_RADIUS_MM (green circle),
else — when the scene's snap_wire_ends option is on (View → Snap to Wire
Ends) — to the loose end of an existing wire within WIRE_END_SNAP_RADIUS_MM
(orange square), else to the grid. Clicking a pin or a wire end finishes the
wire there; on a wire end the two wires are joined when it is saved.
  Toggle H/V mode: Tab while drawing
  Angled leg:      hold Shift — the next leg is one straight line to the
                   nearest wire-grid point, at any angle (e.g. the diagonal
                   of a 2×4 mm rectangle).
                   Shift + Option (Alt) — the angle in ANGLE_STEP_DEG (5°)
                   steps instead, ending where it crosses a wire-grid line.
                   A readout shows angle and length. A pin or loose wire end
                   within reach still wins (exact attach).

Routing modes:
  H_THEN_V  — horizontal segment first, then vertical
  V_THEN_H  — vertical first, then horizontal
"""

from __future__ import annotations

import math
from enum import Enum, auto

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QPen
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QGraphicsEllipseItem, QGraphicsItem, QGraphicsLineItem, QGraphicsRectItem, QGraphicsSimpleTextItem,
)

from typing import TYPE_CHECKING

from app.models.net import Point, WireSegmentData

if TYPE_CHECKING:
    from app.canvas.sheet_scene import SheetScene
from app.utils.wire_geometry import angle_snap

ANGLE_GRID = "grid"   # Shift: straight to the nearest grid point, any angle
ANGLE_STEP = "step"   # Shift + Option: angle in 5° steps

_SNAP_RADIUS_MM  = 2.0    # mm — snap to existing wire endpoint
_PREVIEW_COLOR   = QColor("#0055FF")
_PREVIEW_WIDTH   = 0.3    # mm
_PIN_MARK_COLOR  = QColor("#00A040")
_PIN_MARK_RADIUS = 1.0    # mm
_END_MARK_COLOR  = QColor("#E07000")   # loose wire end
_END_MARK_HALF   = 0.9    # mm


class _RoutingMode(Enum):
    H_THEN_V = auto()
    V_THEN_H = auto()


class WireTool:
    """
    Stateful wire drawing tool.
    Owned by SheetScene; SheetScene delegates mouse/key events to it
    when active.
    """

    def __init__(self, scene: SheetScene) -> None:
        self._scene         = scene
        self._active        = False
        self._points: list[Point] = []       # confirmed points
        self._mode          = _RoutingMode.H_THEN_V

        # Preview lines (temporary graphics items)
        self._preview_items: list[QGraphicsItem] = []
        self._angle_mode: str | None = None  # ANGLE_GRID (Shift) / ANGLE_STEP (Shift+Option)
        self._last_cursor: QPointF | None = None
        self._last_grid     = 0.5

    # ── State ─────────────────────────────────────────────────────────────────

    @property
    def is_active(self) -> bool:
        return self._active

    def activate(self) -> None:
        self._active = True
        self._points = []
        self._clear_preview()

    def deactivate(self) -> None:
        self._active = False
        self._points = []
        self._clear_preview()

    # ── Public interface called by SheetScene ─────────────────────────────────

    def _leg_to(self, cursor: QPointF, grid: float,
                angle: str | None) -> tuple[list[Point], bool, tuple[float, float] | None]:
        """
        Points the next leg adds from the last confirmed point to the cursor:
        ([corner?, end], ended on a pin, (angle°, length) for an angled leg).
        """
        sx, sy, kind = self._snap(cursor.x(), cursor.y(), grid)
        on_pin = kind is not None   # a pin or a wire end: the wire attaches there
        end = Point(sx, sy)
        if not self._points:
            return [end], on_pin, None
        start = self._points[-1]
        if angle == ANGLE_STEP and not on_pin:
            end, deg, length = angle_snap(start, Point(cursor.x(), cursor.y()), grid)
            return [end], False, (deg, length)
        if angle and not on_pin:   # ANGLE_GRID: end is the grid point itself (end above)
            import math
            dx, dy = end.x - start.x, end.y - start.y
            deg = math.degrees(math.atan2(-dy, dx)) % 360.0
            return [end], False, (deg, math.hypot(dx, dy))
        if angle:   # angled straight to a pin: exact attach, whatever the angle
            return [end], True, None
        corner = self._corner_point(start, end)
        return ([corner, end] if corner else [end]), on_pin, None

    def on_mouse_press(self, scene_pos: QPointF, snap_grid: float,
                       angle: str | None = None) -> list[Point] | None:
        """
        Called on left mouse-button press while tool is active (angle:
        ANGLE_GRID with Shift held, ANGLE_STEP with Shift + Option). Returns the finished point list when the click ends the wire
        on a component pin (the tool is then ready for the next wire), else None.
        """
        self._angle_mode = angle
        new_pts, on_pin, _info = self._leg_to(scene_pos, snap_grid, angle)
        pt = new_pts[-1]
        sx, sy = pt.x, pt.y

        if not self._points:
            # First click — start the wire (not at a device's own connector, §146)
            if self._refused([pt], finished=False):
                return None
            self._points.append(pt)
        else:
            # A leg on top of another wire against the rule (utils/wire_rules) is refused.
            if self._refused(self._points + new_pts, finished=on_pin):
                return None
            # Subsequent click — add the leg (with its corner, unless angled)
            self._points.extend(new_pts)
            if on_pin:
                result = self._deduplicated()
                self.activate()
                if len(result) >= 2:
                    return result
                return None

        self._update_preview(QPointF(sx, sy), snap_grid)
        return None

    def on_mouse_double_click(self, scene_pos: QPointF, snap_grid: float,
                              angle: str | None = None) -> list[Point] | None:
        """
        Called on double-click — finish the wire.
        Returns the completed point list, or None if too short.
        The caller is responsible for persisting the segment.
        """
        if not self._points or len(self._points) < 1:
            self.deactivate()
            return None

        new_pts, _on_pin, _info = self._leg_to(scene_pos, snap_grid, angle)
        if self._refused(self._points + new_pts, finished=True):
            return None          # still drawing: route it elsewhere, or Escape
        self._points.extend(new_pts)

        # Need at least two distinct points
        result = self._deduplicated()
        self.deactivate()

        if len(result) < 2:
            return None
        return result

    def _refused(self, points: list[Point], finished: bool) -> bool:
        """Ask the scene whether the wire may go there; say why not in the status bar."""
        check = getattr(self._scene, "wire_refusal", None)
        msg = check(points, finished) if check is not None else ""
        if msg:
            self._scene.status_message.emit(msg)
            return True
        return False

    def on_mouse_move(self, scene_pos: QPointF, snap_grid: float, angle: str | None = None) -> None:
        """Called on mouse move — updates rubber-band preview and pin marker."""
        if not self._active:
            return
        self._angle_mode = angle
        self._update_preview(scene_pos, snap_grid)

    def set_angle_mode(self, mode: str | None) -> None:
        """Shift / Option pressed or released: redraw the leg to the cursor straight away."""
        if mode == self._angle_mode:
            return
        self._angle_mode = mode
        if self._active and self._last_cursor is not None:
            self._update_preview(self._last_cursor, self._last_grid)

    def on_key_press(self, key: int) -> bool:
        """
        Returns True if the event was consumed.
        Escape → cancel.  Tab → toggle H/V mode. (Shift is held for an
        angled leg, see set_angle_mode.)
        """
        if key == Qt.Key.Key_Escape:
            self.deactivate()
            return True
        if key == Qt.Key.Key_Tab:
            self._toggle_mode()
            return True
        return False

    # ── Routing helpers ───────────────────────────────────────────────────────

    def _snap(self, x: float, y: float, grid: float) -> tuple[float, float, str | None]:
        """
        Snap to a nearby component pin, else (if enabled) a loose wire end,
        else the grid. Returns (x, y, kind) with kind 'pin', 'wire_end' or None.
        """
        # find_attach: pins, plus free port slots around splices
        find = getattr(self._scene, "find_attach", None) or getattr(self._scene, "find_pin", None)
        hit = find(x, y) if find else None
        if hit is not None:
            return hit.x, hit.y, "pin"
        port = self._scene.find_port_anchor(x, y)
        if port is not None:   # a sheet port's connection point: the wire ends there
            return port.x, port.y, "port"
        if getattr(self._scene, "snap_wire_ends", False):
            end = self._scene.find_wire_end(x, y)
            if end is not None:
                return end.x, end.y, "wire_end"
        if getattr(self._scene, "snap_wire_middles", False):
            body = self._scene.find_wire_body(x, y)
            if body is not None:   # onto the middle of a wire: a T-junction
                return body.x, body.y, "wire_body"
        gx = round(x / grid) * grid
        gy = round(y / grid) * grid
        return gx, gy, None

    def _corner_point(self, start: Point, end: Point) -> Point | None:
        """Return the intermediate corner point for orthogonal routing."""
        if math.isclose(start.x, end.x, abs_tol=0.001) or \
           math.isclose(start.y, end.y, abs_tol=0.001):
            # Already axis-aligned — no corner needed
            return None
        if self._mode == _RoutingMode.H_THEN_V:
            return Point(end.x, start.y)
        else:
            return Point(start.x, end.y)

    def _toggle_mode(self) -> None:
        if self._mode == _RoutingMode.H_THEN_V:
            self._mode = _RoutingMode.V_THEN_H
        else:
            self._mode = _RoutingMode.H_THEN_V

    def _deduplicated(self) -> list[Point]:
        """Remove consecutive duplicate points."""
        if not self._points:
            return []
        result = [self._points[0]]
        for pt in self._points[1:]:
            prev = result[-1]
            if not (math.isclose(pt.x, prev.x, abs_tol=0.001) and
                    math.isclose(pt.y, prev.y, abs_tol=0.001)):
                result.append(pt)
        return result

    # ── Preview graphics ──────────────────────────────────────────────────────

    def _clear_preview(self) -> None:
        for item in self._preview_items:
            if item.scene():
                self._scene.removeItem(item)
        self._preview_items.clear()

    def _update_preview(self, cursor: QPointF, snap_grid: float) -> None:
        self._clear_preview()
        self._last_cursor, self._last_grid = QPointF(cursor), snap_grid
        sx, sy, kind = self._snap(cursor.x(), cursor.y(), snap_grid)
        if kind == "wire_body":
            r = _END_MARK_HALF
            mark = QGraphicsEllipseItem(sx - r, sy - r, 2 * r, 2 * r)
            body_pen = QPen(_END_MARK_COLOR, 0.3)
            body_pen.setCosmetic(False)
            mark.setPen(body_pen)
            mark.setZValue(101)
            self._scene.addItem(mark)
            self._preview_items.append(mark)
        if kind == "wire_end":
            h = _END_MARK_HALF
            mark = QGraphicsRectItem(sx - h, sy - h, 2 * h, 2 * h)
            end_pen = QPen(_END_MARK_COLOR, 0.3)
            end_pen.setCosmetic(False)
            mark.setPen(end_pen)
            mark.setZValue(101)
            self._scene.addItem(mark)
            self._preview_items.append(mark)
        if kind in ("pin", "port"):
            r = _PIN_MARK_RADIUS
            mark = QGraphicsEllipseItem(sx - r, sy - r, 2 * r, 2 * r)
            mark_pen = QPen(_PIN_MARK_COLOR, 0.3)
            mark_pen.setCosmetic(False)
            mark.setPen(mark_pen)
            mark.setZValue(101)
            self._scene.addItem(mark)
            self._preview_items.append(mark)
        if not self._points:
            return

        start = self._points[-1]

        pen = QPen(_PREVIEW_COLOR, _PREVIEW_WIDTH)
        pen.setStyle(Qt.PenStyle.DashLine)
        pen.setCosmetic(False)

        # The legs already clicked stay drawn, so the whole wire so far is
        # visible while it is continued; then the leg from the last click to
        # the cursor.
        segments_to_draw: list[tuple[Point, Point]] = list(zip(self._points, self._points[1:]))
        leg, _on_pin, info = self._leg_to(cursor, snap_grid, self._angle_mode)
        segments_to_draw.extend(zip([start] + leg, leg))
        if info is not None:   # angled leg: show its angle and length by the cursor
            deg, length = info
            shown = f"{deg:.0f}°" if self._angle_mode == ANGLE_STEP else f"{deg:.1f}°"
            text = QGraphicsSimpleTextItem(f"{shown}  ·  {length:.1f} mm")
            font = QFont("Arial")
            font.setPixelSize(3)   # scene mm
            text.setFont(font)
            text.setBrush(_PREVIEW_COLOR)
            text.setPos(cursor.x() + 2.0, cursor.y() - 5.0)
            text.setZValue(101)
            self._scene.addItem(text)
            self._preview_items.append(text)

        for a, b in segments_to_draw:
            line = QGraphicsLineItem(a.x, a.y, b.x, b.y)
            line.setPen(pen)
            line.setZValue(100)   # always on top
            self._scene.addItem(line)
            self._preview_items.append(line)

    def build_segment_data(
        self, points: list[Point], sheet_id: int
    ) -> WireSegmentData:
        """Wrap a finished point list in a WireSegmentData ready for DB insertion."""
        return WireSegmentData(
            sheet_id=sheet_id,
            points=points,
        )
