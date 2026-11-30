# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — PlaceTool.
Handles the PLACE tool mode: follow cursor with a ghost, click to commit.
Activated when SceneMode.PLACE is set with a component_id pre-loaded.

Workflow:
  1. User picks a component in the component browser and clicks "Place on Sheet"
  2. MainWindow calls scene.start_place(component_id)
  3. Ghost rectangle follows cursor until left-click
  4. On click: InstanceDialog shown for designation / section / harness
  5. On accept: InstanceData + PlacementData created and PlacementItem added
  6. Escape cancels
"""

from __future__ import annotations

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QPen, QBrush
from PySide6.QtWidgets import QGraphicsRectItem, QGraphicsScene


class PlaceTool:
    """Stateful placement tool owned by SheetScene."""

    def __init__(self, scene: QGraphicsScene) -> None:
        self._scene        = scene
        self._active       = False
        self._component_id = 0
        self._ghost: QGraphicsRectItem | None = None
        self._ghost_w      = 12.0
        self._ghost_h      = 8.0

    # ── State ─────────────────────────────────────────────────────────────────

    @property
    def is_active(self) -> bool:
        return self._active

    def activate(self, component_id: int,
                 sym_width: float = 12.0, sym_height: float = 8.0) -> None:
        self._active       = True
        self._component_id = component_id
        self._ghost_w      = max(sym_width,  12.0)
        self._ghost_h      = max(sym_height,  8.0)
        self._show_ghost(QPointF(0, 0))

    def deactivate(self) -> None:
        self._active       = False
        self._component_id = 0
        self._remove_ghost()

    # ── Event handlers (called by SheetScene) ─────────────────────────────────

    def on_mouse_move(self, scene_pos: QPointF, snap_grid: float) -> None:
        if not self._active:
            return
        sx = round(scene_pos.x() / snap_grid) * snap_grid
        sy = round(scene_pos.y() / snap_grid) * snap_grid
        self._show_ghost(QPointF(sx, sy))

    def on_mouse_press(self, scene_pos: QPointF, snap_grid: float) -> tuple[int, float, float] | None:
        """
        Returns (component_id, x_mm, y_mm) on left click, or None on cancel.
        Deactivates the tool on click — caller handles dialog + DB write.
        """
        if not self._active:
            return None
        sx = round(scene_pos.x() / snap_grid) * snap_grid
        sy = round(scene_pos.y() / snap_grid) * snap_grid
        cid = self._component_id
        self.deactivate()
        return (cid, sx, sy)

    def on_key_press(self, key: int) -> bool:
        if key == Qt.Key.Key_Escape:
            self.deactivate()
            return True
        return False

    # ── Ghost ─────────────────────────────────────────────────────────────────

    def _show_ghost(self, pos: QPointF) -> None:
        if self._ghost is None:
            pen = QPen(QColor("#0055FF"), 0.3)
            pen.setStyle(Qt.PenStyle.DashLine)
            pen.setCosmetic(False)
            self._ghost = QGraphicsRectItem(0, 0, self._ghost_w, self._ghost_h)
            self._ghost.setPen(pen)
            self._ghost.setBrush(QBrush(QColor(0, 85, 255, 40)))
            self._ghost.setZValue(100)
            self._scene.addItem(self._ghost)
        self._ghost.setPos(pos)

    def _remove_ghost(self) -> None:
        if self._ghost and self._ghost.scene():
            self._scene.removeItem(self._ghost)
        self._ghost = None
