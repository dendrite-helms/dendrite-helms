# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — SheetCanvas.
QGraphicsView subclass with zoom, pan, rulers, minimap overlay,
and keyboard shortcuts.
"""

from __future__ import annotations

import math

from PySide6.QtCore import (
    QPoint, QPointF, QRectF, Qt, Signal,
)
from PySide6.QtGui import (
    QColor, QFont, QKeyEvent, QMouseEvent, QPainter,
    QPen, QTransform, QWheelEvent,
)
from PySide6.QtWidgets import QApplication, QGraphicsView, QWidget

from app.canvas.crosshair import Crosshair
from app.canvas.sheet_scene import SheetScene
from app.utils.constants import (
    COLOR_MINIMAP_VIEWPORT,
    COLOR_RULER_BG,
    COLOR_RULER_TEXT,
    COLOR_RULER_TICK,
    MINIMAP_SIZE_PX,
    RULER_SIZE_PX,
    ZOOM_FACTOR,
    ZOOM_MAX,
    ZOOM_MIN,
)


# ── Ruler widget ──────────────────────────────────────────────────────────────

class _Ruler(QWidget):
    """Thin ruler drawn along the top or left edge of the canvas."""

    HORIZONTAL = 0
    VERTICAL   = 1

    def __init__(self, orientation: int, canvas: "SheetCanvas") -> None:
        super().__init__(canvas)
        self._orientation = orientation
        self._canvas = canvas
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._bg    = QColor(COLOR_RULER_BG)
        self._text  = QColor(COLOR_RULER_TEXT)
        self._tick  = QColor(COLOR_RULER_TICK)
        self._font  = QFont("Arial", 7)

    def paintEvent(self, _event) -> None:  # type: ignore[override]
        painter = QPainter(self)
        painter.setFont(self._font)

        w, h = self.width(), self.height()
        painter.fillRect(0, 0, w, h, self._bg)

        # Border line facing the canvas
        painter.setPen(QPen(self._tick, 1))
        if self._orientation == self.HORIZONTAL:
            painter.drawLine(0, h - 1, w, h - 1)
        else:
            painter.drawLine(w - 1, 0, w - 1, h)

        scene = self._canvas.scene()
        if not scene:
            return

        transform = self._canvas.transform()
        scale = transform.m11()  # pixels per mm

        # Choose tick spacing based on zoom
        tick_mm = self._nice_tick_spacing(scale)

        # Map view to scene to find first/last mm values
        if self._orientation == self.HORIZONTAL:
            scene_left  = self._canvas.mapToScene(QPoint(0, 0)).x()
            scene_right = self._canvas.mapToScene(QPoint(w, 0)).x()
            first = math.floor(scene_left / tick_mm) * tick_mm
            pos = first
            while pos <= scene_right:
                vx = self._canvas.mapFromScene(QPointF(pos, 0)).x()
                self._draw_tick(painter, vx, pos, tick_mm, scale, True)
                pos += tick_mm
        else:
            scene_top    = self._canvas.mapToScene(QPoint(0, 0)).y()
            scene_bottom = self._canvas.mapToScene(QPoint(0, h)).y()
            first = math.floor(scene_top / tick_mm) * tick_mm
            pos = first
            while pos <= scene_bottom:
                vy = self._canvas.mapFromScene(QPointF(0, pos)).y()
                self._draw_tick(painter, vy, pos, tick_mm, scale, False)
                pos += tick_mm

        painter.end()

    def _draw_tick(
        self,
        painter: QPainter,
        pixel_pos: float,
        scene_pos: float,
        tick_mm: float,
        scale: float,
        horizontal: bool,
    ) -> None:
        size = RULER_SIZE_PX
        is_major = abs(round(scene_pos / tick_mm) % 5) == 0

        tick_len = size - 4 if is_major else size // 3
        painter.setPen(QPen(self._tick, 1))

        if horizontal:
            x = int(pixel_pos)
            painter.drawLine(x, size - tick_len, x, size - 1)
            if is_major and scale * tick_mm > 20:
                painter.setPen(self._text)
                lbl = self._format_label(scene_pos)
                painter.drawText(x + 2, size - tick_len - 1, lbl)
        else:
            y = int(pixel_pos)
            painter.drawLine(size - tick_len, y, size - 1, y)
            if is_major and scale * tick_mm > 20:
                painter.save()
                painter.translate(size - tick_len - 1, y - 2)
                painter.rotate(-90)
                painter.setPen(self._text)
                lbl = self._format_label(scene_pos)
                painter.drawText(0, 0, lbl)
                painter.restore()

    @staticmethod
    def _format_label(mm: float) -> str:
        if abs(mm) >= 1000:
            return f"{mm/1000:.1f}m"
        return f"{int(mm)}"

    @staticmethod
    def _nice_tick_spacing(scale: float) -> float:
        """Return a human-friendly tick spacing in mm given pixels-per-mm."""
        candidates = [0.5, 1, 2, 5, 10, 20, 50, 100, 200, 500, 1000]
        min_px = 8
        for c in candidates:
            if c * scale >= min_px:
                return c
        return 1000.0


# ── Minimap ───────────────────────────────────────────────────────────────────

class _Minimap(QWidget):
    """Small overview of the full scene with viewport indicator."""

    def __init__(self, canvas: "SheetCanvas") -> None:
        super().__init__(canvas)
        self._canvas = canvas
        self.setFixedSize(MINIMAP_SIZE_PX, MINIMAP_SIZE_PX)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setStyleSheet("background: transparent;")

    def paintEvent(self, _event) -> None:  # type: ignore[override]
        scene = self._canvas.scene()
        if not scene:
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        sr = scene.sceneRect()
        w, h = self.width(), self.height()

        # Scale so the full scene fits in the minimap
        sx = w / sr.width()   if sr.width()  > 0 else 1.0
        sy = h / sr.height()  if sr.height() > 0 else 1.0
        s  = min(sx, sy) * 0.9
        ox = (w - sr.width()  * s) / 2
        oy = (h - sr.height() * s) / 2

        # Background
        painter.fillRect(0, 0, w, h, QColor(50, 50, 50, 180))

        # Page rect
        pr = getattr(scene, "page_rect", None)
        if pr is not None:
            mx = ox + (pr.x() - sr.x()) * s
            my = oy + (pr.y() - sr.y()) * s
            mw = pr.width()  * s
            mh = pr.height() * s
            painter.fillRect(QRectF(mx, my, mw, mh), QColor(255, 255, 255, 200))

        # Viewport rectangle
        vp = self._canvas.viewport()
        tl = self._canvas.mapToScene(QPoint(0, 0))
        br = self._canvas.mapToScene(QPoint(vp.width(), vp.height()))
        vr = QRectF(tl, br)

        vx = ox + (vr.x() - sr.x()) * s
        vy = oy + (vr.y() - sr.y()) * s
        vw = vr.width()  * s
        vh = vr.height() * s

        vp_color = QColor(COLOR_MINIMAP_VIEWPORT)
        vp_color.setAlpha(60)
        painter.fillRect(QRectF(vx, vy, vw, vh), vp_color)
        painter.setPen(QPen(QColor(COLOR_MINIMAP_VIEWPORT), 1.5))
        painter.drawRect(QRectF(vx, vy, vw, vh))

        painter.end()


# ── Main canvas view ──────────────────────────────────────────────────────────

class SheetCanvas(QGraphicsView):
    """
    The main drawing area. Scene coordinates are in mm.
    Features:
      - Scroll-wheel zoom (Ctrl not required — direct scroll zooms)
      - Middle-mouse pan
      - Left-drag on empty canvas, a wire or a segment pans (Select mode);
        left-drag on a movable item still moves it, and a plain click still
        selects / clears the selection; a pan leaves the selection as it is
      - Space + drag pan
      - F key — fit page to window
      - G key — toggle grid
    """

    zoom_changed          = Signal(float)        # emits current scale (px/mm)
    cursor_moved          = Signal(float, float)  # emits scene x, y in mm
    ctrl_click_instance   = Signal(int)           # emits instance_id on Ctrl+click
    ctrl_click_segment    = Signal(int)           # harness segment id on Ctrl+click
    ctrl_click_wire       = Signal(int)           # wire (wire_segments id) on Ctrl+click
    ctrl_click_accessory  = Signal(int)           # accessory placement id on Ctrl+click
    plain_left_click      = Signal()              # any other left click (ends a tree highlight)
    crosshair_key         = Signal()              # C: View → Crosshair on / off (§187)

    def __init__(self, scene: SheetScene, parent: QWidget | None = None) -> None:
        super().__init__(scene, parent)
        self._scene = scene

        # View settings
        self.setRenderHints(
            QPainter.RenderHint.Antialiasing |
            QPainter.RenderHint.SmoothPixmapTransform
        )
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter)
        self.setDragMode(QGraphicsView.DragMode.NoDrag)
        self.setViewportUpdateMode(
            QGraphicsView.ViewportUpdateMode.BoundingRectViewportUpdate
        )
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)

        # Pan state
        self._panning       = False
        self._pan_last      = QPoint()
        self._space_panning = False
        # Left button pressed on empty canvas: becomes a pan once it moves
        # past the drag threshold (until then it is an ordinary click).
        self._left_pan_origin: QPoint | None = None
        self._left_panning  = False
        self._deferred_press: QMouseEvent | None = None

        # Overlay widgets
        self._h_ruler = _Ruler(_Ruler.HORIZONTAL, self)
        self._v_ruler = _Ruler(_Ruler.VERTICAL,   self)
        self._minimap = _Minimap(self)

        self.crosshair = Crosshair(self)           # View → Crosshair (§187)

        # Initial fit
        self.fit_page()

    # ── Public API ────────────────────────────────────────────────────────────

    @property
    def sheet_scene(self) -> SheetScene:
        return self._scene

    def set_sheet_scene(self, scene: SheetScene) -> None:
        """Show a rebuilt scene of the same sheet; zoom (and the caller's centre) are kept."""
        self._deferred_press = None
        self._scene = scene
        self.setScene(scene)
        self.viewport().update()

    def fit_page(self) -> None:
        """Zoom and center so the full page is visible."""
        self.fitInView(
            self._scene.page_rect.adjusted(-5, -5, 5, 5),
            Qt.AspectRatioMode.KeepAspectRatio,
        )
        self._clamp_zoom()
        self._update_overlays()

    def current_scale(self) -> float:
        """Pixels per mm at current zoom."""
        return self.transform().m11()

    # ── Resize ────────────────────────────────────────────────────────────────

    def resizeEvent(self, event) -> None:  # type: ignore[override]
        super().resizeEvent(event)
        self._update_overlays()

    def _update_overlays(self) -> None:
        w, h = self.width(), self.height()
        r = RULER_SIZE_PX
        # Full size in a large view; smaller in a small one (a sheet area of a
        # split view), so it does not cover the drawing.
        mm = max(90, min(MINIMAP_SIZE_PX, int(min(w, h) * 0.22)))
        if self._minimap.width() != mm:
            self._minimap.setFixedSize(mm, mm)

        # Top ruler
        self._h_ruler.setGeometry(r, 0, w - r, r)
        self._h_ruler.update()

        # Left ruler
        self._v_ruler.setGeometry(0, r, r, h - r)
        self._v_ruler.update()

        # Minimap — bottom-right corner
        self._minimap.move(w - mm - 4, h - mm - 4)
        self._minimap.update()

    # ── Zoom ──────────────────────────────────────────────────────────────────

    @staticmethod
    def is_touchpad(event: QWheelEvent) -> bool:
        """
        A trackpad (or another touch surface) rather than a mouse wheel: Qt
        names the device, and touch scrolling comes in phases (begin, update,
        end, momentum) where a wheel has none.
        """
        from PySide6.QtGui import QInputDevice
        device = event.device()
        if device is not None and device.type() == QInputDevice.DeviceType.TouchPad:
            return True
        return event.phase() != Qt.ScrollPhase.NoScrollPhase

    def wheelEvent(self, event: QWheelEvent) -> None:  # type: ignore[override]
        """
        Trackpad: two-finger scrolling moves the sheet (up / down, left / right),
        Shift + scrolling zooms. Mouse wheel: zooms (as before; Shift too).
        """
        touch = self.is_touchpad(event)
        shift = bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier)
        if touch and not shift:
            self._scroll_by(event)
            event.accept()
            return
        # Zoom. With Shift held macOS may turn vertical scrolling into horizontal.
        delta = event.angleDelta().y() or event.angleDelta().x()
        if delta == 0:
            super().wheelEvent(event)
            return
        if touch:      # many small steps: zoom in proportion, smoothly
            self._apply_zoom(ZOOM_FACTOR ** (delta / 120.0))
        else:          # a wheel notch is one zoom step
            self._apply_zoom(ZOOM_FACTOR if delta > 0 else 1.0 / ZOOM_FACTOR)
        event.accept()

    def _scroll_by(self, event: QWheelEvent) -> None:
        """Move the view like a document: the system's scroll direction (natural or not) is kept."""
        delta = event.pixelDelta()
        if delta.isNull():                       # no pixel deltas: 1/8 degree steps
            angle = event.angleDelta()
            delta = QPoint(round(angle.x() / 8 * 3), round(angle.y() / 8 * 3))
        h, v = self.horizontalScrollBar(), self.verticalScrollBar()
        h.setValue(h.value() - delta.x())
        v.setValue(v.value() - delta.y())

    def _apply_zoom(self, factor: float) -> None:
        new_scale = self.current_scale() * factor
        new_scale = max(ZOOM_MIN, min(ZOOM_MAX, new_scale))
        actual_factor = new_scale / self.current_scale()
        self.scale(actual_factor, actual_factor)
        self._clamp_zoom()
        self._update_overlays()
        self.zoom_changed.emit(self.current_scale())

    def _clamp_zoom(self) -> None:
        s = self.current_scale()
        if s < ZOOM_MIN or s > ZOOM_MAX:
            target = max(ZOOM_MIN, min(ZOOM_MAX, s))
            self.setTransform(QTransform.fromScale(target, target))

    # ── Pan (middle mouse) ────────────────────────────────────────────────────

    def mousePressEvent(self, event: QMouseEvent) -> None:  # type: ignore[override]
        if event.button() == Qt.MouseButton.MiddleButton:
            self._panning  = True
            self._pan_last = event.pos()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            event.accept()
            return
        # Ctrl+click cross-navigation: emit instance_id if over a PlacementItem
        if (event.button() == Qt.MouseButton.LeftButton and
                event.modifiers() & Qt.KeyboardModifier.ControlModifier):
            scene_pos = self.mapToScene(event.pos())
            items = self.scene().items(scene_pos)
            for item in items:
                from app.canvas.items.harness_items import HarnessSegmentItem
                from app.canvas.items.wire_item import WireItem
                if isinstance(item, WireItem):
                    self.ctrl_click_wire.emit(item.segment_id)
                    event.accept()
                    return
                from app.canvas.items.accessory_items import (
                    PointAccessoryItem, SpanAccessoryItem, SplitterItem,
                )
                if isinstance(item, (SpanAccessoryItem, PointAccessoryItem, SplitterItem)):
                    self.ctrl_click_accessory.emit(item.placement_id)
                    event.accept()
                    return
                if isinstance(item, HarnessSegmentItem):
                    self.ctrl_click_segment.emit(item.segment_id)
                    event.accept()
                    return
                # Placements, and connectors on harness sheets
                instance_id = getattr(item, "instance_id", None)
                if isinstance(instance_id, int):
                    self.ctrl_click_instance.emit(instance_id)
                    event.accept()
                    return
        if self._starts_left_pan(event):
            # Held back until release: a drag pans and leaves the selection (and
            # a Device Tree highlight) alone; a plain click then happens as usual.
            self._left_pan_origin = event.pos()
            self._pan_last = event.pos()
            self._deferred_press = event.clone()
            event.accept()
            return
        if event.button() == Qt.MouseButton.LeftButton:
            self.plain_left_click.emit()
        super().mousePressEvent(event)

    def _starts_left_pan(self, event: QMouseEvent) -> bool:
        """
        Left press, no modifiers, Select mode, and nothing movable under the
        cursor: empty canvas, or a wire / segment (which cannot be dragged;
        a click on one still selects it).
        """
        from PySide6.QtWidgets import QGraphicsItem
        from app.canvas.sheet_scene import SceneMode
        if (event.button() != Qt.MouseButton.LeftButton
                or event.modifiers() != Qt.KeyboardModifier.NoModifier
                or self._scene.mode != SceneMode.SELECT):
            return False
        item = self.itemAt(event.pos())
        from app.canvas.items.wire_item import WireItem
        from app.canvas.move_session import EndDrag
        if self._scene.harness_editor is None and EndDrag.grab(self._scene, self.mapToScene(event.pos())):
            return False     # a selected wire's loose end: the press drags it (§145)
        if (isinstance(item, WireItem) and item.isSelected() and item.selected_leg is not None
                and self._scene.harness_editor is None
                and item.leg_at(item.mapFromScene(self.mapToScene(event.pos()))) == item.selected_leg):
            return False     # select first, then drag: the press drags that leg
        return item is None or not (item.flags() & QGraphicsItem.GraphicsItemFlag.ItemIsMovable)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # type: ignore[override]
        # Emit cursor position in mm
        sp = self.mapToScene(event.pos())
        self.cursor_moved.emit(sp.x(), sp.y())
        self.crosshair.move(event.pos())

        if self._left_pan_origin is not None and not self._left_panning:
            moved = (event.pos() - self._left_pan_origin).manhattanLength()
            if moved >= QApplication.startDragDistance():
                self._left_panning = True
                self.setCursor(Qt.CursorShape.ClosedHandCursor)

        if self._panning or self._space_panning or self._left_panning:
            delta = event.pos() - self._pan_last
            self._pan_last = event.pos()
            self.horizontalScrollBar().setValue(
                self.horizontalScrollBar().value() - delta.x()
            )
            self.verticalScrollBar().setValue(
                self.verticalScrollBar().value() - delta.y()
            )
            self._update_overlays()
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # type: ignore[override]
        if event.button() == Qt.MouseButton.LeftButton and self._left_pan_origin is not None:
            was_panning = self._left_panning
            press, self._deferred_press = self._deferred_press, None
            self._left_pan_origin = None
            self._left_panning = False
            if was_panning:
                self.setCursor(Qt.CursorShape.ArrowCursor)
                event.accept()
                return
            # Not dragged: the held-back press is a plain click after all
            # (selects a wire, or clears the selection on empty canvas).
            self.plain_left_click.emit()
            if press is not None:
                super().mousePressEvent(press)
        if event.button() == Qt.MouseButton.MiddleButton:
            self._panning = False
            self.setCursor(Qt.CursorShape.ArrowCursor)
            event.accept()
            return
        super().mouseReleaseEvent(event)

    # ── Pan (space bar) ───────────────────────────────────────────────────────

    def event(self, event) -> bool:  # type: ignore[override]
        # Escape belongs to a drawing tool while one is active (it ends the
        # tool); in Select mode it is View → Clear Highlight (a window shortcut).
        from PySide6.QtCore import QEvent
        from app.canvas.sheet_scene import SceneMode
        if (event.type() == QEvent.Type.ShortcutOverride
                and event.key() == Qt.Key.Key_Escape
                and self._scene.mode != SceneMode.SELECT):
            event.accept()
            return True
        return super().event(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:  # type: ignore[override]
        if self._scene.markups.editing:         # typing a text markup: F, G, C and Space are its letters (§187)
            super().keyPressEvent(event)
            return
        if event.key() == Qt.Key.Key_Space and not event.isAutoRepeat():
            self._space_panning = True
            self._pan_last = self.mapFromGlobal(self.cursor().pos())
            self.setCursor(Qt.CursorShape.OpenHandCursor)
            event.accept()
            return
        if event.key() == Qt.Key.Key_F:
            self.fit_page()
            event.accept()
            return
        if event.key() == Qt.Key.Key_G:
            self._scene.set_show_grid(not self._scene.show_grid)
            event.accept()
            return
        if event.key() == Qt.Key.Key_C and event.modifiers() == Qt.KeyboardModifier.NoModifier:
            if not event.isAutoRepeat():
                self.crosshair_key.emit()
            event.accept()
            return
        super().keyPressEvent(event)

    def keyReleaseEvent(self, event: QKeyEvent) -> None:  # type: ignore[override]
        if event.key() == Qt.Key.Key_Space and self._space_panning and not event.isAutoRepeat():
            self._space_panning = False
            self.setCursor(Qt.CursorShape.ArrowCursor)
            event.accept()
            return
        super().keyReleaseEvent(event)

    # ── Scroll event → update overlays ───────────────────────────────────────

    def scrollContentsBy(self, dx: int, dy: int) -> None:  # type: ignore[override]
        super().scrollContentsBy(dx, dy)
        if self.crosshair.on:
            self.viewport().update()       # the lines stay with the pointer, not with the sheet
        self._update_overlays()

    # ── Crosshair (§187) ──────────────────────────────────────────────────────

    def drawForeground(self, painter: QPainter, rect: QRectF) -> None:  # type: ignore[override]
        super().drawForeground(painter, rect)
        self.crosshair.paint(painter)

    def viewportEvent(self, event) -> bool:  # type: ignore[override]
        from PySide6.QtCore import QEvent
        if event.type() == QEvent.Type.Leave:
            self.crosshair.move(None)
        return super().viewportEvent(event)
