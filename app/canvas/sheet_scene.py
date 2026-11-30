# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — SheetScene.
QGraphicsScene subclass that draws the page background, grid,
and manages tool modes (select, wire drawing, label, port placement).
Scene coordinates are in millimetres: 1 scene unit = 1 mm.
"""

from __future__ import annotations

import math
from contextlib import contextmanager
from enum import Enum, auto
from typing import Callable, TYPE_CHECKING, NamedTuple

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPen, QBrush, QPainter, QPainterPath
from PySide6.QtWidgets import QGraphicsItem, QGraphicsScene

from app.utils.constants import (
    CANVAS_PADDING_MM,
    COLOR_PAGE_BG,
    DEFAULT_DISPLAY_GRID_MM,
    DEFAULT_SNAP_GRID_MM,
)


if TYPE_CHECKING:
    from app.canvas.harness_editor import HarnessEditor

PIN_SNAP_RADIUS_MM = 2.0   # a wire end this close to a pin snaps onto it
SPLICE_ATTACH_RADIUS_MM = 3.5   # this close to a splice dot: attach to a free port slot
WIRE_END_SNAP_RADIUS_MM = 2.0   # this close to a loose wire end: snap onto it (if enabled)
WIRE_BODY_SNAP_RADIUS_MM = 1.0  # this close to a wire's middle: snap onto it for a T-junction


class PinHit(NamedTuple):
    """A component pin located in scene coordinates (mm)."""
    instance_id: int
    pin_id: int
    pin_number: str
    x: float
    y: float


def _angle_for(mods) -> str | None:
    """Wire leg mode for held modifiers: Shift = to a grid point, Shift+Option = 5° steps."""
    from app.canvas.tools.wire_tool import ANGLE_GRID, ANGLE_STEP
    if not mods & Qt.KeyboardModifier.ShiftModifier:
        return None
    return ANGLE_STEP if mods & Qt.KeyboardModifier.AltModifier else ANGLE_GRID


def _shift(event) -> str | None:
    """The angled-leg mode of a mouse event (None: orthogonal)."""
    return _angle_for(event.modifiers())


_MOD_OF_KEY = {Qt.Key.Key_Shift: Qt.KeyboardModifier.ShiftModifier,
               Qt.Key.Key_Alt: Qt.KeyboardModifier.AltModifier}


class SceneMode(Enum):
    SELECT = auto()
    WIRE   = auto()
    LABEL  = auto()
    PORT   = auto()
    PLACE  = auto()   # component placement
    WIRE_TYPE = auto()   # click wires to give them the chosen wire type
    # Harness sheets
    SEGMENT   = auto()   # click node to node (empty canvas adds a breakout point)
    BREAKOUT  = auto()   # click to place a breakout point (on a segment: splits it)
    NODE_PLACE = auto()  # click to drop the chosen connector
    SPLICE    = auto()   # click a segment to put the chosen splice on it
    ACCESSORY = auto()   # click to place the chosen accessory (spans: start, then end)
    KNIFE     = auto()   # logical sheets: drag a line; every wire it crosses is split there (§134)
    MARKUP    = auto()   # both sheet types: draw a markup (markups.kind: line, arrow, rect, ellipse, text; §182)


HARNESS_MODES = (SceneMode.SEGMENT, SceneMode.BREAKOUT, SceneMode.NODE_PLACE, SceneMode.SPLICE,
                 SceneMode.ACCESSORY)


# Single-key tool shortcuts, active in Select mode (the Draw menu shows them).
_TOOL_KEYS = {
    Qt.Key.Key_W: "wire",
    Qt.Key.Key_L: "label",
    Qt.Key.Key_P: "port",
    Qt.Key.Key_T: "wire_type",
    Qt.Key.Key_I: "place",
    Qt.Key.Key_K: "knife",
}

# Harness sheets have their own tools; the logical ones (wire, label, port,
# wire type) are not offered there, since a harness sheet never creates
# electrical connections.
_HARNESS_TOOL_KEYS = {
    Qt.Key.Key_S: "segment",
    Qt.Key.Key_B: "breakout",
    Qt.Key.Key_X: "splice",
    Qt.Key.Key_A: "accessory",
    Qt.Key.Key_I: "place_connector",
    Qt.Key.Key_P: "place_connector",
}


class SheetScene(QGraphicsScene):
    """
    Graphics scene for a single sheet.
    Handles background rendering and tool-mode routing.
    """

    wire_drawn        = Signal(list)          # list[Point] — finished wire
    label_placed      = Signal(float, float)  # x_mm, y_mm
    port_placed       = Signal(float, float)  # x_mm, y_mm
    mode_changed      = Signal(object)        # SceneMode
    component_placed  = Signal(int, float, float)  # component_id, x_mm, y_mm
    placement_transformed = Signal(int, float, bool, bool)  # placement_id, rotation, mirror_x, mirror_y
    placements_delete_requested = Signal(list)  # list[int] placement ids
    unmate_requested = Signal(int)              # placement id: Unmate (§137)
    pin_layout_reset_requested = Signal(int)    # placement id: Reset Pin Layout (§142)
    symbol_scale_requested = Signal(int, float)  # placement id, scale: a drawn symbol's Size (§163)
    assembly_save_requested = Signal(int)       # device item id: Save as Device Assembly… (§145)
    # wire segment ids, net label ids, sheet port ids
    annotations_delete_requested = Signal(list, list, list)
    wire_legs_delete_requested = Signal(list)   # [(wire segment id, leg index)]
    wire_split_requested = Signal(int, float, float)   # wire segment id, x, y: Split Wire Here (§134)
    knife_cut = Signal(float, float, float, float)     # the knife line drawn: Split Wires Along a Line
    net_cut_requested = Signal(int, int)        # wire segment id, leg index: Cut Net Here (§126)
    net_separate_requested = Signal(int)        # wire segment id: Separate from Net (§126)
    junctions_delete_requested = Signal(list)   # junction ids
    splice_at_junction_requested = Signal(int)  # junction id: Replace with Splice
    port_goto_requested = Signal(int, int)      # sheet id, port id: jump to a matching port
    port_edit_requested = Signal(int)           # port id
    port_disconnect_requested = Signal(int)     # port id: rename it alone, leaving its matching ports
    wire_properties_requested = Signal(int)     # wire segment id
    cable_assign_requested = Signal(list, float, float)   # wire segment ids, where (the marker goes there)
    cable_remove_requested = Signal(list)                 # wire segment ids: out of their cables
    wire_type_clicked = Signal(int, float, float)   # segment id, point on the wire
    tool_requested    = Signal(str)   # "wire_type" / "place": tools needing a choice first
    status_message    = Signal(str)   # a short note for the status bar
    # a moved selection / dragged wire leg (move_session.MoveResult): store it
    selection_moved   = Signal(object)
    move_to_sheet_requested = Signal(int)   # target sheet id: Move to Sheet ▸ (§157)
    title_block_requested = Signal()        # the title block double-clicked: edit its fields (§159)
    start_next_revision_requested = Signal()   # a locked sheet's right-click menu (§160)
    # a wire's loose end dragged (move_session.EndDrag): the wire, its points before, its points now
    wire_end_moved    = Signal(object, list, list)

    def __init__(
        self,
        page_width_mm: float,
        page_height_mm: float,
        display_grid_mm: float = DEFAULT_DISPLAY_GRID_MM,
        snap_grid_mm: float = DEFAULT_SNAP_GRID_MM,
        sheet_id: int = 0,
        parent=None,
    ) -> None:
        super().__init__(parent)

        self.page_width_mm   = page_width_mm
        self.page_height_mm  = page_height_mm
        self.display_grid_mm = display_grid_mm
        self.snap_grid_mm    = snap_grid_mm
        self.wire_snap_grid_mm = snap_grid_mm   # wire points (Grid Settings → wire snap grid)
        self.sheet_id        = sheet_id
        self.show_grid       = True
        self.printing        = False   # drawn for paper (§162): no page border, no canvas colour
        self._mode           = SceneMode.SELECT
        self._wire_tool      = None
        self._place_tool     = None
        # Set by HarnessEditor on harness sheets; handles the harness tools.
        self.harness_editor: HarnessEditor | None = None
        # Size of text written on the sheet (Sheet → Text Size…): items scale
        # themselves by it when added (apply_text_scale), a label / port by
        # its own size if it has one.
        self.text_scale = 1.0
        # Moving on logical sheets (move_session): a live drag of the selection,
        # a dragged wire leg, the Shift+drag selection box, click-again cycling.
        self._move_session = None
        # Asked when a dragged connector snapped onto a new counterpart, before
        # the move is reported (main window: "connect?", §137); False puts it back.
        self.mating_check: Callable[[object], bool] | None = None
        self._leg_drag = None
        self._end_drag = None                 # a wire's loose end being dragged (§145)
        self._knife: tuple | None = None   # (line item, origin) while the knife is dragged (§134)
        self._band_origin: QPointF | None = None
        self._band_item = None
        self._last_wire_click: tuple[float, float] | None = None
        # Wire tool snaps to loose ends of existing wires (View → Snap to Wire Ends)
        # and onto their middles for a T-junction (View → Snap to Wire Middles).
        self.snap_wire_ends  = True
        self.snap_wire_middles = True
        # The frame's sheet label, bottom right ("01_A1  Power & Signals", §120).
        self.sheet_label = ""
        # The title block (§159): its cells (database/title_block.cells) while it is
        # shown on this sheet, the logo, and whether the frame with its zones is drawn.
        self.title_block: list | None = None
        self.title_block_logo = None          # a QImage, or None
        self.title_block_layout = "standard"  # or "strip" (§161), "company" (§164)
        # The company frame as this sheet shows it (§164): {"block": drawing | None, "border": drawing | None,
        # "values": {field: text}}; None with the built-in layouts.
        self.company_frame: dict | None = None
        self.show_frame = True
        # Revisions (§160): the releases the table above the title block shows, and — while
        # the sheet is released and locked — why nothing on it can be changed.
        self.revision_rows: list = []
        self.lock_reason = ""
        # Markups (§182): shapes and text drawn on the sheet, on both sheet types.
        from app.canvas.markups import MarkupLayer
        self.markups = MarkupLayer(self)

        pad = CANVAS_PADDING_MM
        self.setSceneRect(
            -pad, -pad,
            page_width_mm + 2 * pad,
            page_height_mm + 2 * pad,
        )

        self._page_color   = QColor(COLOR_PAGE_BG)
        self.apply_style()

        self.setBackgroundBrush(QBrush(self._bg_color))

    # ── Public API ────────────────────────────────────────────────────────────

    def set_page_size(self, width_mm: float, height_mm: float) -> None:
        self.page_width_mm  = width_mm
        self.page_height_mm = height_mm
        pad = CANVAS_PADDING_MM
        self.setSceneRect(-pad, -pad, width_mm + 2 * pad, height_mm + 2 * pad)
        self.update()

    def set_display_grid(self, mm: float) -> None:
        self.display_grid_mm = max(0.1, mm)
        self.update()

    def set_snap_grid(self, mm: float) -> None:
        self.snap_grid_mm = max(0.01, mm)

    def set_show_grid(self, visible: bool) -> None:
        self.show_grid = visible
        self.update()

    @property
    def is_harness(self) -> bool:
        return self.harness_editor is not None

    @property
    def page_rect(self) -> QRectF:
        return QRectF(0, 0, self.page_width_mm, self.page_height_mm)

    @property
    def frame(self):
        """The sheet frame and its zones (utils.sheet_zones)."""
        from app.database import company_frames as cf
        return cf.frame_of(self.page_width_mm, self.page_height_mm)       # a company border's zones (§164)

    def title_block_rect(self) -> QRectF | None:
        """Where the title block lies, while it is shown: nothing is placed there."""
        if self.company_frame is not None and self.company_frame.get("block") is not None:
            from app.database import company_frames as cf
            rect = cf.block_rect(self.page_width_mm, self.page_height_mm)
            return QRectF(QPointF(rect[0], rect[1]), QPointF(rect[2], rect[3])) if rect else None
        if not self.title_block:
            return None
        from app.database.revisions import ROW_MM
        from app.database.title_block import block_rect
        left, top, right, bottom = block_rect(self.page_width_mm, self.page_height_mm, self.title_block_layout)
        if self.title_block_layout == "standard":       # the revision table on it, always (§161)
            from app.database.revisions import TABLE_ROWS
            top -= (TABLE_ROWS + 1) * ROW_MM
        return QRectF(QPointF(left, top), QPointF(right, bottom))

    def set_revisions(self, rows: list, lock_reason: str = "") -> None:
        self.revision_rows, self.lock_reason = list(rows), lock_reason
        self.update()

    def _refuse_locked(self) -> bool:
        """The sheet is released and locked: say so (and nothing is changed)."""
        if not self.lock_reason:
            return False
        self.status_message.emit(self.lock_reason)
        return True

    def set_title_block(self, cells: list | None, logo=None, show_frame: bool = True,
                        layout: str = "standard", company: dict | None = None) -> None:
        self.title_block, self.title_block_logo, self.show_frame = cells, logo, show_frame
        self.title_block_layout = layout
        self.company_frame = company
        self.update()

    def set_sheet_label(self, text: str) -> None:
        self.sheet_label = text
        self.update()

    def busy(self) -> bool:
        """
        The user is in the middle of something here: a drag, a selection box,
        the knife, or a wire being drawn (its first point placed). The AI's
        show waits for that to end (§149).
        """
        from PySide6.QtWidgets import QApplication
        if QApplication.mouseButtons() != Qt.MouseButton.NoButton:
            return True
        if any(x is not None for x in (self._move_session, self._leg_drag, self._end_drag, self._knife,
                                       self._band_origin)):
            return True
        if self.markups.drawing or self.markups.editing:
            return True
        tool = self._wire_tool
        return bool(self._mode == SceneMode.WIRE and tool is not None and getattr(tool, "_points", None))

    # ── Tool modes ────────────────────────────────────────────────────────────

    @property
    def mode(self) -> SceneMode:
        return self._mode

    def set_mode(self, mode: SceneMode) -> None:
        if self._mode == mode:
            return
        if mode != SceneMode.SELECT and self._refuse_locked():      # no tools on a locked sheet (§160)
            return
        if self._mode == SceneMode.WIRE and self._wire_tool:
            self._wire_tool.deactivate()
        if self._mode == SceneMode.PLACE and self._place_tool:
            self._place_tool.deactivate()
        if self._mode in HARNESS_MODES and self.harness_editor:
            self.harness_editor.on_mode_left(self._mode)
        if self._mode == SceneMode.MARKUP:
            self.markups.cancel()
        self._mode = mode
        if mode == SceneMode.WIRE:
            self._wire_tool = self._get_wire_tool()
            self._wire_tool.activate()
        self.mode_changed.emit(mode)

    def start_wire_type(self, wire_type_id: int, name: str) -> None:
        """Enter Wire Type mode: each clicked wire gets this wire type."""
        if self._refuse_locked():
            return
        self.wire_type_id = wire_type_id
        self.wire_type_name = name
        if self._mode == SceneMode.WIRE and self._wire_tool:
            self._wire_tool.deactivate()
        self._mode = SceneMode.WIRE_TYPE
        self.mode_changed.emit(SceneMode.WIRE_TYPE)

    def start_place(self, component_id: int,
                    sym_width: float = 12.0, sym_height: float = 8.0) -> None:
        """Activate placement mode for a given component."""
        if self._refuse_locked():
            return
        if self._place_tool is None:
            from app.canvas.tools.place_tool import PlaceTool
            self._place_tool = PlaceTool(self)
        self._place_tool.activate(component_id, sym_width, sym_height)
        self._mode = SceneMode.PLACE
        self.mode_changed.emit(SceneMode.PLACE)

    def _get_wire_tool(self):
        if self._wire_tool is None:
            from app.canvas.tools.wire_tool import WireTool
            self._wire_tool = WireTool(self)
        return self._wire_tool

    # ── Mouse event routing ───────────────────────────────────────────────────

    def mousePressEvent(self, event) -> None:
        if self.markups.editing:                    # typing a text: a click elsewhere finishes it (§182)
            if self.markups.editor is not None and self.markups.editor.contains(
                    self.markups.editor.mapFromScene(event.scenePos())):
                super().mousePressEvent(event)
            else:
                self.markups.finish_text()
                event.accept()
            return
        if self.lock_reason and event.button() == Qt.MouseButton.LeftButton:
            self._locked_press(event)
            return
        if event.button() == Qt.MouseButton.LeftButton and self._mode == SceneMode.MARKUP:
            self.markups.press(event.scenePos())
            event.accept()
            return
        if event.button() == Qt.MouseButton.LeftButton:
            if self._mode in HARNESS_MODES and self.harness_editor:
                self.harness_editor.on_click(self._mode, event.scenePos())
                event.accept()
                return
            if self._mode == SceneMode.WIRE and self._wire_tool:
                pts = self._wire_tool.on_mouse_press(event.scenePos(), self.wire_snap_grid_mm,
                                                     angle=_shift(event))
                if pts:
                    self.wire_drawn.emit(pts)   # ended on a pin; tool stays active
                event.accept()
                return
            elif self._mode == SceneMode.LABEL:
                self.label_placed.emit(event.scenePos().x(), event.scenePos().y())
                event.accept()
                return
            elif self._mode == SceneMode.KNIFE:
                self._start_knife(event.scenePos())
                event.accept()
                return
            elif self._mode == SceneMode.PORT:
                self.port_placed.emit(event.scenePos().x(), event.scenePos().y())
                event.accept()
                return
            elif self._mode == SceneMode.WIRE_TYPE:
                self._click_wire_type(event.scenePos())
                event.accept()
                return
            elif self._mode == SceneMode.PLACE and self._place_tool:
                result = self._place_tool.on_mouse_press(event.scenePos(), self.snap_grid_mm)
                if result:
                    cid, x, y = result
                    self.component_placed.emit(cid, x, y)
                self.set_mode(SceneMode.SELECT)
                event.accept()
                return
            if self._mode == SceneMode.SELECT and self.harness_editor is None:
                if self._select_press(event):
                    return
            if (self._mode == SceneMode.SELECT and self.harness_editor is not None
                    and event.modifiers() & Qt.KeyboardModifier.ShiftModifier):
                # Harness sheets as logical ones: Shift+click adds / removes, Shift+drag a box (§178 follow-up).
                pos = event.scenePos()
                top = next((it for it in self.items(pos)
                            if it.flags() & QGraphicsItem.GraphicsItemFlag.ItemIsSelectable), None)
                if top is None:
                    self._band_origin = QPointF(pos)
                else:
                    top.setSelected(not top.isSelected())
                event.accept()
                return
        super().mousePressEvent(event)
        if (self._mode == SceneMode.SELECT and self.harness_editor is None
                and event.button() == Qt.MouseButton.LeftButton):
            self._maybe_start_move()

    def _locked_press(self, event) -> None:
        """A released, locked sheet (§160): a click selects — to look, to show — and nothing can be dragged."""
        pos = event.scenePos()
        top = next((it for it in self.items(pos)
                    if it.flags() & QGraphicsItem.GraphicsItemFlag.ItemIsSelectable), None)
        if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
            if top is not None:
                top.setSelected(not top.isSelected())
        else:
            self.clearSelection()
            if top is not None:
                top.setSelected(True)
        event.accept()

    # ── Selecting and moving on logical sheets (move_session) ─────────────────

    def _select_press(self, event) -> bool:
        """Shift+click / Shift+drag box; press on a selected leg (drag it, or click again to cycle)."""
        from app.canvas.items.wire_item import WireItem
        pos = event.scenePos()
        if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
            top = next((it for it in self.items(pos)
                        if it.flags() & QGraphicsItem.GraphicsItemFlag.ItemIsSelectable), None)
            if top is None:
                self._band_origin = QPointF(pos)
                return True
            on = not top.isSelected()
            top.setSelected(on)
            if isinstance(top, WireItem):
                top.selected_leg = None      # a wire in a multi-selection is the whole wire
                top.update()
            event.accept()
            return True
        top = self._topmost(pos)
        from app.canvas.move_session import EndDrag
        grabbed = EndDrag.grab(self, pos)
        if grabbed is not None:                # a selected wire's loose end: drag it (onto a pin, §145)
            self._end_drag = EndDrag(self, grabbed[0], grabbed[1], pos)
            event.accept()
            return True
        if (isinstance(top, WireItem) and top.isSelected() and top.selected_leg is not None
                and top.leg_at(top.mapFromScene(pos)) == top.selected_leg):    # pre-wired too: only its route
            from app.canvas.move_session import LegDrag
            self._leg_drag = LegDrag(self, top, top.selected_leg, pos)
            event.accept()
            return True
        return False

    def _maybe_start_move(self) -> None:
        from app.canvas.items.net_label_item import NetLabelItem
        from app.canvas.items.placement_item import PlacementItem
        from app.canvas.items.port_item import SheetPortItem
        from app.canvas.items.markup_item import MarkupItem
        grabber = self.mouseGrabberItem()
        if (isinstance(grabber, MarkupItem) and grabber.isSelected()      # a markup dragged with items (§182)
                and any(isinstance(it, (PlacementItem, NetLabelItem, SheetPortItem)) for it in self.selectedItems())):
            from app.canvas.move_session import MoveSession
            self._move_session = MoveSession(self, grabber)
            return
        if (isinstance(grabber, (PlacementItem, NetLabelItem, SheetPortItem)) and grabber.isSelected()
                and not getattr(grabber, "_resizing", False)
                and getattr(grabber, "_pin_drag", None) is None):   # a pin square dragged: not a move (§144)
            from app.canvas.move_session import MoveSession
            self._move_session = MoveSession(self, grabber)

    def set_port_shows(self, port, shows: str) -> None:
        """A port's far side: the matching ports' zones or its name (§121), stored."""
        self.set_ports_shows([port], shows)

    def set_ports_shows(self, ports: list, shows: str) -> int:
        """The same for several ports at once (the selected ones, §122). Returns how many changed."""
        from app.database.net_queries import update_sheet_port
        from app.models.net import PORT_SHOWS_ZONE
        changed = 0
        for port in ports:
            if port.port_data.shows != shows:
                port.port_data.shows = shows
                update_sheet_port(port.port_data)
                port.refresh()
                changed += 1
        if len(ports) > 1:
            what = "the zones of their matching ports" if shows == PORT_SHOWS_ZONE else "their port names"
            self.status_message.emit(f"{changed} of {len(ports)} ports now show {what}.")
        return changed

    def wires_at(self, pos: QPointF) -> list:
        """Every wire under pos, in a stable order (by id)."""
        from app.canvas.items.wire_item import WireItem
        return sorted((it for it in self.items(pos) if isinstance(it, WireItem)), key=lambda w: w.segment_id)

    def wire_name(self, wire) -> str:
        from app.database.wires import ensure_wire_numbers, qualified_label
        return qualified_label(ensure_wire_numbers().get(wire.segment.connection_id or 0)) or "Wire"

    def _cycle_wires(self, pos: QPointF) -> bool:
        """Click again where wires lie on top of each other: the next one is selected."""
        here = self.wires_at(pos)
        last = self._last_wire_click
        self._last_wire_click = (pos.x(), pos.y())
        if len(here) < 2 or last is None or math.hypot(last[0] - pos.x(), last[1] - pos.y()) > 1.0:
            return False
        current = next((i for i, w in enumerate(here) if w.isSelected()), -1)
        nxt = here[(current + 1) % len(here)]
        self.clearSelection()
        nxt.setSelected(True)
        nxt.selected_leg = nxt.leg_at(nxt.mapFromScene(pos))
        nxt.update()
        self.status_message.emit(
            f"{self.wire_name(nxt)}, leg {(nxt.selected_leg or 0) + 1} "
            f"({here.index(nxt) + 1} of {len(here)} here) — click again for the next.")
        return True

    def nudge_selection(self, dx: float, dy: float) -> bool:
        """Arrow keys: move the selection one step; wires follow as when dragging."""
        from app.canvas.items.net_label_item import NetLabelItem
        from app.canvas.items.placement_item import PlacementItem
        from app.canvas.items.port_item import SheetPortItem
        from app.canvas.items.wire_item import WireItem
        from app.canvas.move_session import MoveSession
        movers = [it for it in self.selectedItems()
                  if isinstance(it, (PlacementItem, NetLabelItem, SheetPortItem))]
        wires = [it for it in self.selectedItems() if isinstance(it, WireItem)]
        marked = self.markups.nudge(dx, dy)                # markups move along (§182)
        if not movers and not wires:
            return marked
        session = MoveSession(self, None)
        for it in movers:
            it.setPos(it.pos() + QPointF(dx, dy))
        session.update(QPointF(dx, dy))
        result = session.finish()
        if not result.empty:
            self.selection_moved.emit(result)
        for it in movers:          # stored like a drag of each item
            if isinstance(it, PlacementItem):
                it.move_finished.emit(it.placement_id, it.placement_data.x_mm, it.placement_data.y_mm)
            elif isinstance(it, NetLabelItem):
                it.move_finished.emit(it.label_data.id, it.label_data.x, it.label_data.y)
            else:
                it.move_finished.emit(it.port_data.id, it.port_data.x, it.port_data.y)
        return True

    def mouseReleaseEvent(self, event) -> None:
        if self.markups.drawing and event.button() == Qt.MouseButton.LeftButton:
            self.markups.release(event.scenePos(), bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier))
            event.accept()
            return
        if self._knife is not None and event.button() == Qt.MouseButton.LeftButton:
            self._finish_knife(event.scenePos())
            event.accept()
            return
        if self._end_drag is not None and event.button() == Qt.MouseButton.LeftButton:
            end, self._end_drag = self._end_drag, None
            if end.result_points is not None:
                self.wire_end_moved.emit(end.wire, end.points, end.result_points)
            event.accept()
            return
        if self._leg_drag is not None and event.button() == Qt.MouseButton.LeftButton:
            drag, self._leg_drag = self._leg_drag, None
            result = drag.finish()
            if not result.empty:
                self.selection_moved.emit(result)
            else:
                self._cycle_wires(event.scenePos())   # clicked again on the same spot
            event.accept()
            return
        if self._band_origin is not None and event.button() == Qt.MouseButton.LeftButton:
            self._finish_band(event.scenePos())
            event.accept()
            return
        if self._move_session is not None and event.button() == Qt.MouseButton.LeftButton:
            session, self._move_session = self._move_session, None
            session.update()
            grabbed = session.grabbed
            if (self.mating_check is not None and grabbed is not None
                    and getattr(grabbed, "mated_with", None) is not None and not self.mating_check(grabbed)):
                session.cancel()                    # "connect?" answered Don't Mate (§137)
                grabbed.set_mated_with(None)
            else:
                result = session.finish()
                if not result.empty:
                    self.selection_moved.emit(result)   # wires stored before the items report their moves
        super().mouseReleaseEvent(event)
        if self._mode == SceneMode.SELECT and event.button() == Qt.MouseButton.LeftButton:
            self.markups.store_moved()                  # markups dragged, alone or with items (§182)
        if (self._mode == SceneMode.SELECT and self.harness_editor is None
                and event.button() == Qt.MouseButton.LeftButton):
            from app.canvas.items.wire_item import WireItem
            top = self._topmost(event.scenePos())
            if isinstance(top, WireItem):
                self._last_wire_click = (event.scenePos().x(), event.scenePos().y())

    def _finish_band(self, end: QPointF) -> None:
        from app.canvas.items.net_label_item import NetLabelItem
        from app.canvas.items.placement_item import PlacementItem
        from app.canvas.items.port_item import SheetPortItem
        from app.canvas.items.markup_item import MarkupItem
        from app.canvas.items.wire_item import WireItem
        origin, self._band_origin = self._band_origin, None
        if self._band_item is not None:
            self.removeItem(self._band_item)
            self._band_item = None
        if origin is None:
            return
        rect = QRectF(origin, end).normalized()
        if rect.width() < 0.2 and rect.height() < 0.2:
            return
        n = 0
        harness = self.harness_editor is not None       # a harness sheet: everything selectable inside the box
        for it in self.items(rect, Qt.ItemSelectionMode.ContainsItemShape):
            wanted = (bool(it.flags() & QGraphicsItem.GraphicsItemFlag.ItemIsSelectable) if harness
                      else isinstance(it, (PlacementItem, WireItem, NetLabelItem, SheetPortItem, MarkupItem)))
            if wanted and not it.isSelected():
                it.setSelected(True)
                if isinstance(it, WireItem):
                    it.selected_leg = None
                    it.update()
                n += 1
        self.status_message.emit(f"{n} item{'s' if n != 1 else ''} added to the selection "
                                 f"({len(self.selectedItems())} selected).")

    def helpEvent(self, event) -> None:  # type: ignore[override]
        """Where wires lie on top of each other, the tooltip names all of them."""
        here = self.wires_at(event.scenePos()) if self._mode == SceneMode.SELECT else []
        if len(here) >= 2:
            from PySide6.QtWidgets import QToolTip
            QToolTip.showText(event.screenPos(),
                              "Here: " + ", ".join(self.wire_name(w) for w in here)
                              + " — click, then click again to pick the next one")
            event.accept()
            return
        super().helpEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:
        if self.lock_reason:
            self._refuse_locked()
            event.accept()
            return
        if event.button() == Qt.MouseButton.LeftButton:
            if self._mode == SceneMode.WIRE and self._wire_tool:
                pts = self._wire_tool.on_mouse_double_click(
                    event.scenePos(), self.wire_snap_grid_mm, angle=_shift(event)
                )
                if pts:
                    self.wire_drawn.emit(pts)
                if not self._wire_tool.is_active:      # a refused finish keeps drawing
                    self.set_mode(SceneMode.SELECT)
                event.accept()
                return
            if self._mode == SceneMode.SELECT:
                from app.canvas.items.markup_item import MarkupItem
                top = self._topmost(event.scenePos())
                if isinstance(top, MarkupItem):             # a text: type in it; a shape: nothing more (§182)
                    if top.is_text:
                        self.markups.edit_text(top)
                    event.accept()
                    return
            if self._mode == SceneMode.SELECT and self.harness_editor:
                if self.harness_editor.on_double_click(self._topmost(event.scenePos())):
                    event.accept()
                    return
            block = self.title_block_rect()
            if (self._mode == SceneMode.SELECT and block is not None and block.contains(event.scenePos())
                    and not self.items(event.scenePos())):
                self.title_block_requested.emit()
                event.accept()
                return
            if self._mode == SceneMode.SELECT:
                wire = self._wire_at(event.scenePos())
                if wire is not None:
                    # Select the whole wire (a single click picks one leg), so
                    # Delete removes all of it. Wire Properties: right-click.
                    self.clearSelection()
                    wire.setSelected(True)
                    wire.selected_leg = None
                    wire.update()
                    event.accept()
                    return
        super().mouseDoubleClickEvent(event)

    @staticmethod
    def _size_menu(menu, item) -> dict:
        """A drawn symbol's Size ▸ (§163): only the sizes that keep its pins on the wire grid. action → scale."""
        if not getattr(item, "is_drawn", False):
            return {}
        sub = menu.addMenu("Size")
        sub.setToolTipsVisible(True)
        now = item.symbol_scale
        out = {}
        for scale in item.allowed_scales():
            act = sub.addAction(f"{scale * 100:g} %")
            act.setCheckable(True)
            act.setChecked(abs(scale - now) < 1e-9)
            out[act] = scale
        sub.setToolTip("The sizes at which every pin stays on the sheet's wire grid")
        menu.addSeparator()
        return out

    def contextMenuEvent(self, event) -> None:  # type: ignore[override]
        if self.lock_reason:                        # released and locked (§160): one way on
            from PySide6.QtWidgets import QMenu
            menu = QMenu()
            info = menu.addAction(self.lock_reason.split(":")[0])
            info.setEnabled(False)
            start = menu.addAction("Start Next Revision")
            start.setToolTip("Unlock this sheet for changes; it keeps its revision until it is released again")
            if menu.exec(event.screenPos()) is start:
                self.start_next_revision_requested.emit()
            event.accept()
            return
        from app.canvas.items.junction_item import JunctionItem
        top = self._topmost(event.scenePos()) if self._mode == SceneMode.SELECT else None
        from app.canvas.items.markup_item import MarkupItem
        if isinstance(top, MarkupItem):                 # §182
            self.markups.menu(top, event.screenPos())
            event.accept()
            return
        from app.canvas.items.port_item import SheetPortItem
        if isinstance(top, SheetPortItem):
            from PySide6.QtWidgets import QMenu

            from app.database.net_queries import matching_ports
            menu = QMenu()
            jumps = {}
            matches = matching_ports(top.port_data)
            for other, sheet_name in matches:
                jumps[menu.addAction(f"Go to Matching Port on \"{sheet_name}\"")] = other
            if not matches:
                menu.addAction("No matching port on another sheet").setEnabled(False)
            menu.addSeparator()
            edit_act = menu.addAction("Edit Port…")
            disconnect = menu.addAction("Rename and Disconnect…")
            disconnect.setEnabled(bool(matches))
            disconnect.setToolTip("Rename only this port: it no longer matches the ports on the other "
                                  "sheets (Edit Port renames them with it)")
            # Zones or names: this port, or all selected ports (right-click on one of them).
            from app.models.net import PORT_SHOWS_NAME, PORT_SHOWS_ZONE
            group = ([it for it in self.selectedItems() if isinstance(it, SheetPortItem)]
                     if top.isSelected() else []) or [top]
            shows_acts: dict = {}
            if len(group) == 1:
                showing_zone = top.port_data.shows == PORT_SHOWS_ZONE
                act = menu.addAction("Show Port Name" if showing_zone else "Show Zones of Matching Ports")
                shows_acts[act] = PORT_SHOWS_NAME if showing_zone else PORT_SHOWS_ZONE
            else:
                for mode, text in ((PORT_SHOWS_ZONE, "Show Zones of Matching Ports"),
                                   (PORT_SHOWS_NAME, "Show Port Names")):
                    act = menu.addAction(f"{text} ({len(group)} Ports)")
                    act.setEnabled(any(p.port_data.shows != mode for p in group))
                    shows_acts[act] = mode
            rotate = menu.addAction("Rotate\tR")
            targets = self._text_targets(top)
            sizes = self.text_size_menu(menu, targets)
            moves = self.move_to_sheet_menu(menu)
            menu.addSeparator()
            delete = menu.addAction("Delete Port")
            chosen = menu.exec(event.screenPos())
            if self.choose_move_to_sheet(moves, chosen, top):
                pass
            elif chosen in sizes:
                self.choose_text_scale(targets, sizes[chosen])
            elif chosen in jumps:
                self.port_goto_requested.emit(jumps[chosen].sheet_id, jumps[chosen].id)
            elif chosen is edit_act:
                self.port_edit_requested.emit(top.port_data.id)
            elif chosen is disconnect:
                self.port_disconnect_requested.emit(top.port_data.id)
            elif chosen in shows_acts:
                self.set_ports_shows(group, shows_acts[chosen])
            elif chosen is rotate:
                top.rotate_clockwise()
            elif chosen is delete:
                self.annotations_delete_requested.emit([], [], [top.port_data.id])
            event.accept()
            return
        from app.canvas.items.net_label_item import NetLabelItem
        if isinstance(top, NetLabelItem):
            from PySide6.QtWidgets import QMenu
            menu = QMenu()
            rename = menu.addAction("Rename Net…")
            rotate = menu.addAction("Rotate (horizontal / vertical)\tR")
            targets = self._text_targets(top)
            labels = [it for it in targets if isinstance(it, NetLabelItem)]
            sizes = self.text_size_menu(menu, targets)
            info = self.wire_info_menu(menu, labels)
            align = None
            if len(labels) > 1:
                align = menu.addAction(f"Align {len(labels)} Labels to This One")
            moves = self.move_to_sheet_menu(menu)
            menu.addSeparator()
            delete = menu.addAction("Delete Label")
            chosen = menu.exec(event.screenPos())
            if self.choose_move_to_sheet(moves, chosen, top):
                pass
            elif chosen in sizes:
                self.choose_text_scale(targets, sizes[chosen])
            elif chosen in info:
                self.set_labels_show_info(labels, info[chosen])
            elif align is not None and chosen is align:
                self.align_labels(labels, top)
            elif chosen is rotate:
                for it in labels:
                    it.rotate()
            elif chosen is rename:
                top._request_rename()
            elif chosen is delete:
                self.annotations_delete_requested.emit([], [top.label_data.id], [])
            event.accept()
            return
        from app.canvas.items.placement_item import PlacementItem
        fitted = ([it for it in self.items() if isinstance(it, PlacementItem)
                   and it.placement_data.parent_instance_id == top.instance_id
                   and it.placement_data.part_role == "fitted"]
                  if isinstance(top, PlacementItem) and top.placement_data.component_type == "device" else [])
        own_layout = isinstance(top, PlacementItem) and top._resizable() \
            and bool((top.placement_data.pin_layout or {}).get("pins"))
        if isinstance(top, PlacementItem) and not self.harness_editor and (own_layout or fitted):
            from PySide6.QtWidgets import QMenu

            from app.database.instance_queries import get_instance
            menu = QMenu()
            reset = save = None
            if own_layout:
                reset = menu.addAction("Reset Pin Layout")
                reset.setToolTip("Put the pins back where the library has them, for this drawing")
            if fitted:
                inst = get_instance(top.instance_id)
                save = menu.addAction("Save as Device Assembly…")
                if inst is not None and inst.assembly_component_id:
                    save.setEnabled(False)
                    save.setText("Save as Device Assembly… (it is one already)")
                else:
                    save.setToolTip("Store this device with the connectors fitted to its leads as a "
                                    "device assembly in the library")
            sizes = self._size_menu(menu, top)
            menu.addSeparator()
            moves = self.move_to_sheet_menu(menu)
            chosen = menu.exec(event.screenPos())
            if self.choose_move_to_sheet(moves, chosen, top):
                pass
            elif chosen in sizes:
                self.symbol_scale_requested.emit(top.placement_id, sizes[chosen])
            elif chosen is not None and chosen is reset:
                self.pin_layout_reset_requested.emit(top.placement_id)
            elif chosen is not None and chosen is save:
                self.assembly_save_requested.emit(top.instance_id)
            event.accept()
            return
        if isinstance(top, PlacementItem) and top.is_connector and top.mated_with is not None \
                and not self.harness_editor:
            from PySide6.QtWidgets import QMenu
            menu = QMenu()
            unmate = menu.addAction(f"Unmate from {top.mated_with.placement_data.designation}")
            unmate.setToolTip("Move this connector 10 mm straight back from its counterpart")
            moves = self.move_to_sheet_menu(menu)
            chosen = menu.exec(event.screenPos())
            if self.choose_move_to_sheet(moves, chosen, top):
                pass
            elif chosen is unmate:
                self.unmate_requested.emit(top.placement_id)
            event.accept()
            return
        if isinstance(top, PlacementItem) and not self.harness_editor and self._mode == SceneMode.SELECT:
            from PySide6.QtWidgets import QMenu
            menu = QMenu()
            sizes = self._size_menu(menu, top)
            moves = self.move_to_sheet_menu(menu)
            chosen = menu.exec(event.screenPos())
            if chosen in sizes:
                self.symbol_scale_requested.emit(top.placement_id, sizes[chosen])
            else:
                self.choose_move_to_sheet(moves, chosen, top)
            event.accept()
            return
        if isinstance(top, JunctionItem):
            from PySide6.QtWidgets import QMenu
            menu = QMenu()
            to_splice = menu.addAction("Replace with Splice…")
            delete = menu.addAction("Delete Junction")
            chosen = menu.exec(event.screenPos())
            if chosen is to_splice:
                self.splice_at_junction_requested.emit(top.junction_id)
            elif chosen is delete:
                self.junctions_delete_requested.emit([top.junction_id])
            event.accept()
            return
        if self._mode == SceneMode.SELECT and self.harness_editor:
            if self.harness_editor.on_context_menu(self._topmost(event.scenePos()),
                                                   event.screenPos()):
                event.accept()
                return
        wire = self._wire_at(event.scenePos()) if self._mode == SceneMode.SELECT else None
        if wire is None:
            super().contextMenuEvent(event)
            return
        from PySide6.QtWidgets import QMenu
        if not wire.isSelected():
            self.clearSelection()
            wire.setSelected(True)
        if wire.segment.locked:                     # pre-wired (§141): look, rename its net — no more
            from app.database.net_queries import locked_wire_owner
            menu = QMenu()
            props = menu.addAction("Wire Properties…")
            owner = locked_wire_owner(wire.segment_id)
            info = menu.addAction(f"Pre-wired: part of {owner} — drag its legs to tidy it; "
                                  f"move or delete {owner} to change it")
            info.setEnabled(False)
            if menu.exec(event.screenPos()) is props:
                self.wire_properties_requested.emit(wire.segment_id)
            event.accept()
            return
        leg = wire.leg_at(wire.mapFromScene(event.scenePos()))
        wire.selected_leg = leg
        wire.update()
        from app.canvas.items.wire_item import WireItem
        chosen_wires = [it for it in self.selectedItems() if isinstance(it, WireItem)] or [wire]
        menu = QMenu()
        props = menu.addAction("Wire Properties…")
        separate = menu.addAction("Separate from Net")
        separate.setVisible(self._net_in_pieces(wire))
        menu.addSeparator()
        n = len(chosen_wires)
        to_cable = menu.addAction(f"Assign {n} Wires to Cable…" if n > 1 else "Assign to Cable…")
        in_cable = [w for w in chosen_wires if w.cable]
        from_cable = menu.addAction(f"Remove from Cable {in_cable[0].cable.split()[0]}"
                                    if len(in_cable) == 1 else f"Remove {len(in_cable)} Wires from Their Cables")
        from_cable.setVisible(bool(in_cable))
        menu.addSeparator()
        delete_leg = menu.addAction("Delete This Leg")
        delete_leg.setEnabled(wire.leg_count > 1 and leg is not None)
        cut_net = menu.addAction("Cut Net Here")
        cut_net.setEnabled(wire.leg_count > 1 and leg is not None)
        split_here = menu.addAction("Split Wire Here")
        split_here.setToolTip("A small gap here: two wires, the same net and properties")
        moves = self.move_to_sheet_menu(menu)
        delete = menu.addAction("Delete Wire")
        chosen = menu.exec(event.screenPos())
        at = event.scenePos()
        if self.choose_move_to_sheet(moves, chosen):
            pass
        elif chosen is to_cable:
            self.cable_assign_requested.emit([w.segment_id for w in chosen_wires], at.x(), at.y())
        elif chosen is from_cable:
            self.cable_remove_requested.emit([w.segment_id for w in in_cable])
        elif chosen is props:
            self.wire_properties_requested.emit(wire.segment_id)
        elif chosen is delete_leg:
            self.wire_legs_delete_requested.emit([(wire.segment_id, leg)])
        elif chosen is cut_net:
            self.net_cut_requested.emit(wire.segment_id, leg)
        elif chosen is split_here:
            self.wire_split_requested.emit(wire.segment_id, at.x(), at.y())
        elif chosen is separate:
            self.net_separate_requested.emit(wire.segment_id)
        elif chosen is delete:
            self.annotations_delete_requested.emit([wire.segment_id], [], [])
        event.accept()

    def move_to_sheet_menu(self, menu, top=None) -> dict:
        """
        Add "Move to Sheet ▸" (the other logical sheets) to a right-click menu
        on a logical sheet (§157). Returns {action: sheet id}; choose_move_to_sheet
        acts on the chosen one.
        """
        if self.harness_editor is not None or not self.sheet_id:
            return {}
        from app.database.connection import db
        sub = menu.addMenu("Move to Sheet")
        sub.setToolTip("Move the selection to another logical sheet; wires to items that stay "
                       "continue through sheet ports")
        acts: dict = {}
        for r in db.fetchall("SELECT id, name, number FROM sheets WHERE sheet_type != 'harness' AND id != ? "
                             "ORDER BY order_index, id", (self.sheet_id,)):
            number = (r["number"] or "").strip()
            acts[sub.addAction(f"{number}  {r['name']}" if number else r["name"])] = r["id"]
        if not acts:
            sub.addAction("No other logical sheet — add one first").setEnabled(False)
        return acts

    def choose_move_to_sheet(self, moves: dict, chosen, top=None) -> bool:
        """The chosen entry of move_to_sheet_menu: the item under the pointer joins (or is) the selection."""
        if chosen is None or chosen not in moves:
            return False
        if top is not None and not top.isSelected():
            self.clearSelection()
            top.setSelected(True)
        self.move_to_sheet_requested.emit(moves[chosen])
        return True

    @staticmethod
    def _net_in_pieces(wire) -> bool:
        """The wire's net lies in pieces joined only by their name (Separate from Net, §126)."""
        if not wire.segment.connection_id or not wire.segment.net_id:
            return False
        from app.database.net_queries import net_pieces
        return len(net_pieces(wire.segment.net_id)) > 1

    def _topmost(self, pos: QPointF):
        items = self.items(pos)   # topmost first
        return items[0] if items else None

    def _wire_at(self, pos: QPointF):
        """
        The wire under pos, but only if it is the topmost item there: a net
        label, port or component lying on top of a wire gets the click.
        """
        from app.canvas.items.wire_item import WireItem
        items = self.items(pos)   # topmost first
        if items and isinstance(items[0], WireItem):
            return items[0]
        return None

    def mouseMoveEvent(self, event) -> None:
        if self.markups.drawing:
            self.markups.drag(event.scenePos(), bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier))
            event.accept()
            return
        if self._knife is not None:
            line, origin = self._knife
            line.setLine(origin.x(), origin.y(), event.scenePos().x(), event.scenePos().y())
            event.accept()
            return
        if self._end_drag is not None:
            self._end_drag.update(event.scenePos())
            event.accept()
            return
        if self._leg_drag is not None:
            self._leg_drag.update(event.scenePos())
            event.accept()
            return
        if self._band_origin is not None:
            from PySide6.QtWidgets import QGraphicsRectItem
            if self._band_item is None:
                self._band_item = QGraphicsRectItem()
                pen = QPen(QColor("#2563EB"), 0)
                pen.setStyle(Qt.PenStyle.DashLine)
                self._band_item.setPen(pen)
                self._band_item.setBrush(QColor(37, 99, 235, 25))
                self._band_item.setZValue(100)
                self.addItem(self._band_item)
            self._band_item.setRect(QRectF(self._band_origin, event.scenePos()).normalized())
            event.accept()
            return
        if self._mode == SceneMode.WIRE and self._wire_tool:
            self._wire_tool.on_mouse_move(event.scenePos(), self.wire_snap_grid_mm, angle=_shift(event))
        elif self._mode == SceneMode.PLACE and self._place_tool:
            self._place_tool.on_mouse_move(event.scenePos(), self.snap_grid_mm)
        elif self._mode in HARNESS_MODES and self.harness_editor:
            self.harness_editor.on_move(self._mode, event.scenePos())
        super().mouseMoveEvent(event)
        if self._move_session is not None:
            self._move_session.update()      # wires follow live

    # ── Split Wires Along a Line (the knife, §134) ────────────────────────────

    def _start_knife(self, pos: QPointF) -> None:
        from PySide6.QtWidgets import QGraphicsLineItem
        line = QGraphicsLineItem(pos.x(), pos.y(), pos.x(), pos.y())
        pen = QPen(QColor("#D03030"), 0)
        pen.setStyle(Qt.PenStyle.DashLine)
        line.setPen(pen)
        line.setZValue(100)
        self.addItem(line)
        self._knife = (line, pos)

    def _finish_knife(self, pos: QPointF) -> None:
        assert self._knife is not None
        line, origin = self._knife
        self._knife = None
        self.removeItem(line)
        if (pos - origin).manhattanLength() > 0.5:
            self.knife_cut.emit(origin.x(), origin.y(), pos.x(), pos.y())

    def _click_wire_type(self, pos: QPointF) -> None:
        """Find the wire clicked (or the nearest within the label snap radius)."""
        from app.canvas.wire_links import snap_to_wire, wire_under_label
        on_wire = snap_to_wire(self, pos.x(), pos.y())
        if on_wire is None:
            return
        wire = wire_under_label(self, on_wire.x, on_wire.y)
        if wire is not None:
            self.wire_type_clicked.emit(wire.segment_id, on_wire.x, on_wire.y)

    def keyPressEvent(self, event) -> None:
        key = event.key()
        if self.markups.editing:                    # typing a text markup: the keys are its (§182)
            if key == Qt.Key.Key_Escape:
                self.markups.finish_text()
                event.accept()
                return
            super().keyPressEvent(event)
            return
        if self.lock_reason:                        # no tool keys, Delete, arrows … on a locked sheet
            if event.text().strip() or key in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace, Qt.Key.Key_Left,
                                                 Qt.Key.Key_Right, Qt.Key.Key_Up, Qt.Key.Key_Down):
                self._refuse_locked()
            event.accept()
            return
        if (self._mode == SceneMode.SELECT and key == Qt.Key.Key_R and event.modifiers() in (
                Qt.KeyboardModifier.NoModifier, Qt.KeyboardModifier.KeypadModifier)
                and self.markups.turn_selected()):       # R turns selected texts (§182) …
            from app.canvas.items.markup_item import MarkupItem
            if all(isinstance(it, MarkupItem) for it in self.selectedItems()):
                event.accept()                          # … and the selected items too, if any
                return
        if self.harness_editor and self._harness_key(event):
            event.accept()
            return
        if key == Qt.Key.Key_Escape and self._mode in (
                SceneMode.LABEL, SceneMode.PORT, SceneMode.WIRE_TYPE, SceneMode.KNIFE, SceneMode.MARKUP):
            self.set_mode(SceneMode.SELECT)
            event.accept()
            return
        if (self._mode == SceneMode.SELECT and key in _TOOL_KEYS
                and event.modifiers() in (Qt.KeyboardModifier.NoModifier,
                                          Qt.KeyboardModifier.KeypadModifier)):
            tool = _TOOL_KEYS[key]
            if tool in ("wire_type", "place"):
                self.tool_requested.emit(tool)
            else:
                self.set_mode({"wire": SceneMode.WIRE, "label": SceneMode.LABEL,
                               "port": SceneMode.PORT, "knife": SceneMode.KNIFE}[tool])
            event.accept()
            return
        if self._mode == SceneMode.WIRE and self._wire_tool and key in _MOD_OF_KEY:
            # hold Shift (grid point) / Shift+Option (5° steps): angled leg
            self._wire_tool.set_angle_mode(_angle_for(event.modifiers() | _MOD_OF_KEY[key]))
            event.accept()
            return
        if self._mode == SceneMode.WIRE and self._wire_tool:
            if self._wire_tool.on_key_press(event.key()):
                if not self._wire_tool.is_active:
                    self.set_mode(SceneMode.SELECT)
                event.accept()
                return
        elif self._mode == SceneMode.PLACE and self._place_tool:
            if self._place_tool.on_key_press(event.key()):
                self.set_mode(SceneMode.SELECT)
                event.accept()
                return
        elif self._mode == SceneMode.SELECT and self._handle_transform_key(event.key()):
            event.accept()
            return
        elif (self._mode == SceneMode.SELECT and self.harness_editor is None
              and key in (Qt.Key.Key_Left, Qt.Key.Key_Right, Qt.Key.Key_Up, Qt.Key.Key_Down)):
            step = self.snap_grid_mm or 0.5
            dx = {Qt.Key.Key_Left: -step, Qt.Key.Key_Right: step}.get(key, 0.0)
            dy = {Qt.Key.Key_Up: -step, Qt.Key.Key_Down: step}.get(key, 0.0)
            if self.nudge_selection(dx, dy):
                event.accept()
                return
        elif self._mode == SceneMode.SELECT and self._handle_delete_key(event.key()):
            event.accept()
            return
        super().keyPressEvent(event)

    def keyReleaseEvent(self, event) -> None:
        if event.key() in _MOD_OF_KEY and self._mode == SceneMode.WIRE and self._wire_tool:
            # Some platforms still report the released key as held: drop it.
            self._wire_tool.set_angle_mode(_angle_for(event.modifiers() & ~_MOD_OF_KEY[event.key()]))
            event.accept()
            return
        super().keyReleaseEvent(event)

    def _harness_key(self, event) -> bool:
        """Harness sheet keys: S / B / I (or P) / X / A tools, Escape; logical tools blocked."""
        ed = self.harness_editor
        if ed is None:
            return False
        key = event.key()
        if key == Qt.Key.Key_Escape and self._mode in HARNESS_MODES:
            if not ed.on_escape(self._mode):
                self.set_mode(SceneMode.SELECT)
            return True
        plain = event.modifiers() in (Qt.KeyboardModifier.NoModifier,
                                      Qt.KeyboardModifier.KeypadModifier)
        if self._mode != SceneMode.SELECT or not plain:
            return False
        if key in _HARNESS_TOOL_KEYS:
            tool = _HARNESS_TOOL_KEYS[key]
            if tool == "place_connector":
                ed.start_place_connector()
            elif tool == "splice":
                ed.start_place_splice()
            elif tool == "accessory":
                ed.start_place_accessory()
            else:
                self.set_mode(SceneMode.SEGMENT if tool == "segment" else SceneMode.BREAKOUT)
            return True
        return key in _TOOL_KEYS   # W / L / T: not available on a harness sheet

    # ── Pins ──────────────────────────────────────────────────────────────────

    def pin_hits(self) -> list[PinHit]:
        """Every pin of every placement on this sheet, in scene coordinates."""
        from app.canvas.items.placement_item import PlacementItem
        hits: list[PinHit] = []
        for item in self.items():
            if not isinstance(item, PlacementItem):
                continue
            for pp in item.pin_points():
                sp = item.mapToScene(QPointF(pp.x, pp.y))
                hits.append(PinHit(item.instance_id, pp.pin_id, pp.pin_number,
                                   round(sp.x(), 6), round(sp.y(), 6)))
        return hits

    def find_pin(self, x: float, y: float, radius: float = PIN_SNAP_RADIUS_MM) -> PinHit | None:
        """The pin nearest (x, y) within radius, or None."""
        best: PinHit | None = None
        best_d = radius
        for hit in self.pin_hits():
            d = math.hypot(hit.x - x, hit.y - y)
            if d <= best_d:
                best, best_d = hit, d
        return best

    def splice_slot_hits(self) -> list[PinHit]:
        """Free attach points of every splice on the sheet (pin_id 0: no port yet)."""
        from app.canvas.items.placement_item import PlacementItem
        hits: list[PinHit] = []
        for item in self.items():
            if isinstance(item, PlacementItem) and item.is_splice:
                for x, y in item.free_slots():
                    sp = item.mapToScene(QPointF(x, y))
                    hits.append(PinHit(item.instance_id, 0, "+", round(sp.x(), 6), round(sp.y(), 6)))
        return hits

    def find_port_anchor(self, x: float, y: float, radius: float = PIN_SNAP_RADIUS_MM):
        """The connection point of a sheet port near (x, y), or None."""
        from app.canvas.items.port_item import SheetPortItem
        from app.models.net import Point
        best, best_d = None, radius
        for item in self.items():
            if isinstance(item, SheetPortItem):
                d = math.hypot(item.port_data.x - x, item.port_data.y - y)
                if d <= best_d:
                    best, best_d = Point(item.port_data.x, item.port_data.y), d
        return best

    def find_wire_end(self, x: float, y: float,
                      radius: float = WIRE_END_SNAP_RADIUS_MM):
        """The nearest end of an existing wire that is not on a pin (a loose end), or None."""
        from app.canvas.items.wire_item import WireItem
        from app.models.net import Point
        pins = [(h.x, h.y) for h in self.pin_hits()]
        best, best_d = None, radius
        for item in self.items():
            if not isinstance(item, WireItem) or not item.segment.points:
                continue
            for pt in (item.segment.points[0], item.segment.points[-1]):
                if any(math.hypot(pt.x - px, pt.y - py) <= 0.01 for px, py in pins):
                    continue   # on a pin: that is pin snapping
                d = math.hypot(pt.x - x, pt.y - y)
                if d <= best_d:
                    best, best_d = Point(pt.x, pt.y), d
        return best

    def find_wire_body(self, x: float, y: float, radius: float = WIRE_BODY_SNAP_RADIUS_MM):
        """The nearest point on the middle of any wire within radius (for a T-junction), or None."""
        from app.canvas.items.wire_item import WireItem
        from app.models.net import Point
        best, best_d = None, radius
        for item in self.items():
            if not isinstance(item, WireItem):
                continue
            pts = item.segment.points
            for a, b in zip(pts, pts[1:]):
                dx, dy = b.x - a.x, b.y - a.y
                length2 = dx * dx + dy * dy
                if length2 == 0:
                    continue
                t = max(0.0, min(1.0, ((x - a.x) * dx + (y - a.y) * dy) / length2))
                px, py = a.x + t * dx, a.y + t * dy
                d = math.hypot(px - x, py - y)
                if d <= best_d:
                    best, best_d = Point(round(px, 6), round(py, 6)), d
        return best

    def find_attach(self, x: float, y: float) -> PinHit | None:
        """
        Where a wire end at (x, y) attaches: near a splice dot, its nearest
        free port slot (each wire gets a port of its own; an existing port is
        used only when all slots are taken); otherwise the nearest pin.
        """
        from app.canvas.items.placement_item import PlacementItem
        best: tuple[float, PinHit] | None = None
        for item in self.items():
            if not (isinstance(item, PlacementItem) and item.is_splice):
                continue
            centre = item.mapToScene(QPointF(0, 0))
            if math.hypot(centre.x() - x, centre.y() - y) > SPLICE_ATTACH_RADIUS_MM:
                continue
            for x0, y0 in item.free_slots():
                sp = item.mapToScene(QPointF(x0, y0))
                d = math.hypot(sp.x() - x, sp.y() - y)
                if best is None or d < best[0]:
                    best = (d, PinHit(item.instance_id, 0, "+", round(sp.x(), 6), round(sp.y(), 6)))
        if best is not None:
            return best[1]
        return self.find_pin(x, y)

    def selected_placement_ids(self) -> list[int]:
        from app.canvas.items.placement_item import PlacementItem
        return [it.placement_id for it in self.selectedItems() if isinstance(it, PlacementItem)]

    def selected_annotation_ids(self) -> tuple[list[int], list[int], list[int]]:
        """Selected (wire segment ids, net label ids, sheet port ids)."""
        from app.canvas.items.net_label_item import NetLabelItem
        from app.canvas.items.port_item import SheetPortItem
        from app.canvas.items.wire_item import WireItem
        wires, labels, ports = [], [], []
        for it in self.selectedItems():
            if isinstance(it, WireItem):
                wires.append(it.segment_id)
            elif isinstance(it, NetLabelItem):
                labels.append(it.label_data.id)
            elif isinstance(it, SheetPortItem):
                ports.append(it.port_data.id)
        return wires, labels, ports

    def delete_selected(self) -> bool:
        """
        Delete everything selected. For placements only the graphical
        placement goes — the master instance stays in the Device Tree
        (orphaned if that was its last placement). Returns False if nothing
        deletable was selected.
        """
        marked = self.markups.delete_selected()            # §182
        if self.harness_editor:
            return self.harness_editor.delete_selected() or bool(marked)
        from app.canvas.items.wire_item import WireItem
        placements = self.selected_placement_ids()
        wires, labels, ports = self.selected_annotation_ids()
        # A wire selected by clicking one of its legs loses only that leg.
        legs = [(it.segment_id, it.selected_leg) for it in self.selectedItems()
                if isinstance(it, WireItem) and it.selected_leg is not None and it.leg_count > 1]
        wires = [w for w in wires if w not in {seg for seg, _ in legs}]
        # Pre-wired conductors (§141) go only with their item.
        locked = {it.segment_id for it in self.selectedItems() if isinstance(it, WireItem) and it.segment.locked}
        if locked:
            legs = [(s, leg) for s, leg in legs if s not in locked]
            wires = [w for w in wires if w not in locked]
            from app.canvas.items.junction_item import JunctionItem as _Junction
            if not (placements or legs or wires or labels or ports
                    or any(isinstance(it, _Junction) for it in self.selectedItems())):
                self.status_message.emit("A pre-wired conductor goes only with its device or cable assembly: "
                                         "delete that item (or its instance) instead.")
                return True
        from app.canvas.items.junction_item import JunctionItem
        junctions = [it.junction_id for it in self.selectedItems() if isinstance(it, JunctionItem)]
        if junctions:
            self.junctions_delete_requested.emit(junctions)
        if placements:
            self.placements_delete_requested.emit(placements)
        if legs:
            self.wire_legs_delete_requested.emit(legs)
        if wires or labels or ports:
            self.annotations_delete_requested.emit(wires, labels, ports)
        return bool(placements or legs or wires or labels or ports or junctions or marked)

    def _handle_delete_key(self, key: int) -> bool:
        """Delete / Backspace removes the selection from this sheet."""
        if key not in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
            return False
        return self.delete_selected()

    def _handle_transform_key(self, key: int) -> bool:
        """
        Y = flip on the Y axis (mirror left/right), X = flip on the X axis
        (mirror top/bottom), R = rotate clockwise. Applies to every selected
        PlacementItem — device, connector, splice, all symbol types alike.
        """
        if key not in (Qt.Key.Key_Y, Qt.Key.Key_X, Qt.Key.Key_R):
            return False
        if self.harness_editor is not None:      # a harness sheet: top views and test points (§177)
            return self.harness_editor.turn_selected(key)

        from app.canvas.items.placement_item import PlacementItem
        from app.canvas.items.port_item import SheetPortItem
        from app.canvas.items.net_label_item import NetLabelItem
        ports = [it for it in self.selectedItems() if isinstance(it, SheetPortItem)]
        for port in ports:              # sheet ports rotate and flip like components
            if key == Qt.Key.Key_R:
                port.rotate_clockwise()
            else:
                port.flip("y" if key == Qt.Key.Key_Y else "x")
        labels = [it for it in self.selectedItems() if isinstance(it, NetLabelItem)]
        if key == Qt.Key.Key_R:         # net labels: horizontal ↔ vertical
            for label in labels:
                label.rotate()
            ports = ports + labels
        selected = [it for it in self.selectedItems() if isinstance(it, PlacementItem)]
        if not selected:
            return bool(ports)
            return False

        for item in selected:
            if key == Qt.Key.Key_Y:
                item.flip_y_axis()
            elif key == Qt.Key.Key_X:
                item.flip_x_axis()
            else:
                item.rotate_clockwise()
            item.snap_to_grid()   # rotating about the centre can take pins off the grid
            pl = item.placement_data
            self.placement_transformed.emit(item.placement_id, pl.rotation, pl.mirror_x, pl.mirror_y)
        return True

    # ── Background drawing ────────────────────────────────────────────────────

    # ── Text size of single labels / ports ────────────────────────────────────

    _TEXT_SIZES = (0.75, 1.0, 1.25, 1.5, 2.0, 3.0)

    def _text_targets(self, clicked) -> list:
        """The clicked label / port, or every selected one if it is part of the selection."""
        from app.canvas.items.net_label_item import NetLabelItem
        from app.canvas.items.port_item import SheetPortItem
        if clicked.isSelected():
            chosen = [it for it in self.selectedItems() if isinstance(it, (NetLabelItem, SheetPortItem))]
            if chosen:
                return chosen
        return [clicked]

    def text_size_menu(self, menu, targets: list) -> dict:
        """'Text Size ▸' for labels / ports: the sheet's size, fixed sizes, Custom…"""
        n = len(targets)
        sub = menu.addMenu("Text Size" if n == 1 else f"Text Size ({n} selected)")
        own = {it.text_scale for it in targets}
        current = own.pop() if len(own) == 1 else "mixed"
        choices: dict = {}
        sheet = sub.addAction(f"Sheet Size ({self.text_scale * 100:g} %)")
        sheet.setCheckable(True)
        sheet.setChecked(current is None)
        choices[sheet] = None
        sub.addSeparator()
        for k in self._TEXT_SIZES:
            act = sub.addAction(f"{k * 100:g} %")
            act.setCheckable(True)
            act.setChecked(current == k)
            choices[act] = k
        choices[sub.addAction("Custom…")] = "custom"
        return choices

    def choose_text_scale(self, targets: list, choice) -> None:
        """Give labels / ports their own text size (None: back to the sheet's) and store it."""
        from app.canvas.items.net_label_item import NetLabelItem
        from app.database.net_queries import set_annotation_text_scale
        if choice == "custom":
            from PySide6.QtWidgets import QInputDialog
            start = round((targets[0].text_scale or self.text_scale) * 100)
            value, ok = QInputDialog.getInt(None, "Text Size", "Text size in %:",  # type: ignore[arg-type]
                                            start, 25, 1000, 25)
            if not ok:
                return
            choice = value / 100
        ids = [it.label_data.id if isinstance(it, NetLabelItem) else it.port_data.id for it in targets]
        set_annotation_text_scale(ids, choice)
        for it in targets:
            it.set_own_text_scale(choice)
        self.relayout_labels()
        self.update()

    def wire_refusal(self, points: list, finished: bool) -> str:
        """Why a wire being drawn may not go there (on top of another wire), or ""."""
        from app.canvas.wire_links import new_wire_refusal
        return new_wire_refusal(self, points, finished)

    # ── Net label wire info, alignment and columns ────────────────────────────

    def relayout_labels(self) -> None:
        """Line up the wire info of labels stacked in columns (label_columns)."""
        from app.canvas.label_columns import relayout
        relayout(self)

    def wire_info_menu(self, menu, labels: list) -> dict:
        """'Wire Info ▸ Show / Hide' for net labels (the ID and type beside the name)."""
        if not labels:
            return {}
        sub = menu.addMenu("Wire Info" if len(labels) == 1 else f"Wire Info ({len(labels)} labels)")
        states = {it.show_info for it in labels}
        choices: dict = {}
        for text, value in (("Show", True), ("Hide", False)):
            act = sub.addAction(text)
            act.setCheckable(True)
            act.setChecked(states == {value})
            choices[act] = value
        return choices

    def set_labels_show_info(self, labels: list, on: bool) -> None:
        from app.database.net_queries import update_net_label
        for it in labels:
            it.set_show_info(on)
            update_net_label(it.label_data)
        self.relayout_labels()

    def align_labels(self, labels: list, reference) -> tuple[int, int]:
        """
        Line labels up with `reference`: horizontal ones to its x, vertical
        ones to its y, each sliding along its own wire. A label that would
        leave its wire, or has the other orientation, stays. Returns (moved,
        skipped); the moves are saved through each label's move_finished.
        """
        from app.canvas.wire_links import wire_under_label
        moved = skipped = 0
        rx, ry = reference.pos().x(), reference.pos().y()
        for it in labels:
            if it is reference:
                continue
            if it.is_vertical != reference.is_vertical:
                skipped += 1
                continue
            x, y = (it.pos().x(), ry) if it.is_vertical else (rx, it.pos().y())
            here = wire_under_label(self, it.pos().x(), it.pos().y(), not it.is_vertical)
            there = wire_under_label(self, x, y, not it.is_vertical)
            if here is None or there is not here:
                skipped += 1
                continue
            it.setPos(QPointF(x, y))
            it.move_finished.emit(it.label_data.id, x, y)
            moved += 1
        self.relayout_labels()
        msg = f"{moved} label{'s' if moved != 1 else ''} aligned."
        if skipped:
            msg += (f" {skipped} not moved: the point is not on {'its' if skipped == 1 else 'their'} "
                    "wire, or the label runs the other way.")
        self.status_message.emit(msg)
        return moved, skipped

    def set_text_scale(self, scale: float) -> None:
        """The sheet's text size changed: every item that writes text rescales."""
        self.text_scale = scale
        for item in self.items():
            fn = getattr(item, "apply_text_scale", None)
            if fn is not None:
                fn()
        self.relayout_labels()
        self.update()

    def apply_style(self) -> None:
        """Canvas background, page border and grid from the current appearance style."""
        from app.utils.theme import PAL
        self._bg_color     = QColor(PAL.canvas_bg)
        self._border_color = QColor(PAL.page_border)
        self._minor_pen    = QPen(QColor(PAL.grid_minor), 0)
        self._major_pen    = QPen(QColor(PAL.grid_major), 0)
        self.setBackgroundBrush(self._bg_color)
        self.update()

    @contextmanager
    def printed(self):
        """
        The scene as it goes on paper (§162): no grid, selection, hover, page
        border, rubber band or canvas colour round the page; all put back after.
        Its signals are blocked meanwhile, so the window sees no selection change.
        """
        blocked = self.blockSignals(True)
        selected = self.selectedItems()
        hovered = [it for it in self.items() if getattr(it, "_hovered", False)]
        band = self._band_item if self._band_item is not None and self._band_item.isVisible() else None
        before = (self.show_grid, self.printing, self.backgroundBrush())
        try:
            for it in selected:
                it.setSelected(False)
            for it in hovered:
                it._hovered = False  # type: ignore[attr-defined]
            if band is not None:
                band.setVisible(False)
            self.show_grid, self.printing = False, True
            self.setBackgroundBrush(QBrush(QColor("white")))
            yield self
        finally:
            self.show_grid, self.printing = before[0], before[1]
            self.setBackgroundBrush(before[2])
            if band is not None:
                band.setVisible(True)
            for it in hovered:
                it._hovered = True  # type: ignore[attr-defined]
            for it in selected:
                it.setSelected(True)
            self.blockSignals(blocked)
            self.update()

    def drawBackground(self, painter: QPainter, rect: QRectF) -> None:  # type: ignore[override]
        super().drawBackground(painter, rect)
        painter.save()

        page = self.page_rect
        painter.fillRect(page, self._page_color)

        if self.show_grid and self.display_grid_mm > 0:
            self._draw_grid(painter, rect, page)

        if not self.printing:
            border_pen = QPen(self._border_color, 0.3)
            border_pen.setCosmetic(False)
            painter.setPen(border_pen)
            painter.drawRect(page)
        self._draw_frame(painter)
        if self.title_block or (self.company_frame is not None and self.company_frame.get("block") is not None):
            self._draw_title_block(painter)

        painter.restore()

    def _draw_title_block(self, painter: QPainter) -> None:
        """The title block (§159): its boxes, each with a small caption and its value; the logo."""
        from app.utils import theme
        whole = self.title_block_rect()
        if whole is not None and self.company_frame is not None and self.company_frame.get("block") is not None:
            painter.fillRect(whole, self._page_color)      # the grid stops under it
            self._draw_company(painter, self.company_frame["block"], whole.topLeft())
            return
        if whole is None or not self.title_block:
            return
        from app.database.title_block import HEIGHT_MM, STRIP_HEIGHT_MM
        painter.fillRect(whole, self._page_color)          # the grid stops under it
        tall = STRIP_HEIGHT_MM if self.title_block_layout == "strip" else HEIGHT_MM
        block = QRectF(whole.left(), whole.bottom() - tall, whole.width(), tall)
        if self.title_block_layout == "standard":
            self._draw_revision_table(painter, QRectF(whole.left(), whole.top(), whole.width(),
                                                      whole.height() - HEIGHT_MM))
        line = QPen(theme.PAL.subtext, 0.35)
        line.setCosmetic(False)
        thin = QPen(theme.PAL.subtext, 0.2)
        thin.setCosmetic(False)
        plain, bold = theme.mm_font(), theme.mm_font(bold=True)
        left_mid = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        pad = 1.0
        for cell in self.title_block:
            rect = QRectF(block.left() + cell.x, block.top() + cell.y, cell.w, cell.h)
            painter.setPen(thin)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRect(rect)
            inner = rect.adjusted(pad, 0, -pad, 0)
            if cell.style == "logo":
                logo = self.title_block_logo
                if logo is not None and not logo.isNull():
                    room = rect.adjusted(1.5, 1.5, -1.5, -1.5)
                    k = min(room.width() / logo.width(), room.height() / logo.height())
                    w, h = logo.width() * k, logo.height() * k
                    painter.drawImage(QRectF(room.center().x() - w / 2, room.center().y() - h / 2, w, h), logo)
                continue
            if cell.style == "name":                       # a row's name: Drawn, Checked …
                painter.setPen(theme.PAL.subtext)
                theme.draw_text_mm(painter, inner, left_mid, cell.value, plain, cell.caption_mm + 0.4)
                continue
            top = 0.0
            if cell.caption:
                painter.setPen(theme.PAL.subtext)
                theme.draw_text_mm(painter, QRectF(inner.left(), rect.top() + 0.3, inner.width(),
                                                   cell.caption_mm + 1.0),
                                   Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop, cell.caption,
                                   plain, cell.caption_mm)
                top = cell.caption_mm + 0.6
            if not cell.value:
                continue
            size = cell.value_mm
            font = bold if (cell.style == "title" or cell.key in ("sheet", "revision")
                            or cell.key.startswith("rev_revision")) else plain
            room = QRectF(inner.left(), rect.top() + top, inner.width(), rect.height() - top)
            wide = theme.text_width_mm(font, size, cell.value)
            if wide > room.width() > 0:                    # a long text is drawn smaller, never cut
                size = max(1.2, size * room.width() / wide)
            painter.setPen(theme.PAL.text)
            theme.draw_text_mm(painter, room, left_mid, cell.value, font, size)
        painter.setPen(line)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(block)

    def _draw_company(self, painter: QPainter, drawing: dict, origin: QPointF) -> None:
        """A company frame's drawing (§164) at origin: its lines, its fields filled, the logo in its place."""
        from app.canvas import symbol_drawing as sd
        from app.utils import theme
        values = (self.company_frame or {}).get("values") or {}
        painter.save()
        painter.translate(origin)
        for shape in drawing.get("shapes", []):
            sd.paint_shape(painter, shape, theme.PAL.subtext, self._page_color, values, text_colour=theme.PAL.text)
            if shape.get("logo"):
                logo = self.title_block_logo
                if logo is not None and not logo.isNull():
                    x, y, w, h = shape["p"]
                    room = QRectF(x, y, w, h).adjusted(1.5, 1.5, -1.5, -1.5)
                    k = min(room.width() / logo.width(), room.height() / logo.height())
                    lw, lh = logo.width() * k, logo.height() * k
                    painter.drawImage(QRectF(room.center().x() - lw / 2, room.center().y() - lh / 2, lw, lh), logo)
        painter.restore()

    def _draw_revision_table(self, painter: QPainter, rect: QRectF) -> None:
        """The revision table above the title block (§160): the last releases, the newest at the bottom."""
        from app.database.revisions import ROW_MM
        from app.database.title_block import CAPTION_MM, VALUE_MM
        from app.utils import theme
        columns = (("Rev.", 18.0, "revision"), ("Date", 26.0, "date"), ("Change", 96.0, "description"),
                   ("Released by", 40.0, "released_by"))
        thin = QPen(theme.PAL.subtext, 0.2)
        thin.setCosmetic(False)
        plain, bold = theme.mm_font(), theme.mm_font(bold=True)
        left_mid = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        from app.database.revisions import TABLE_ROWS
        rows = list(self.revision_rows)[-TABLE_ROWS:]
        for i, row in enumerate([None, *rows, *([False] * (TABLE_ROWS - len(rows)))]):   # empty rows: False
            x = rect.left()
            y = rect.top() + i * ROW_MM
            for title, width, key in columns:
                cell = QRectF(x, y, width, ROW_MM)
                painter.setPen(thin)
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawRect(cell)
                inner = cell.adjusted(1.0, 0, -1.0, 0)
                if row is None:
                    painter.setPen(theme.PAL.subtext)
                    theme.draw_text_mm(painter, inner, left_mid, title, plain, CAPTION_MM + 0.4)
                elif row is not False:
                    text = str(getattr(row, key, "") or "")
                    font = bold if key == "revision" else plain
                    size = VALUE_MM - 0.4
                    wide = theme.text_width_mm(font, size, text)
                    if wide > inner.width() > 0:
                        size = max(1.2, size * inner.width() / wide)
                    painter.setPen(theme.PAL.text)
                    theme.draw_text_mm(painter, inner, left_mid, text, font, size)
                x += width
        line = QPen(theme.PAL.subtext, 0.35)
        line.setCosmetic(False)
        painter.setPen(line)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(rect)

    def _draw_frame(self, painter: QPainter) -> None:
        """
        The frame (design log §120): its line, the zone strip (columns
        numbered along the top, rows lettered left and right) and the sheet
        number and name in the bottom strip, right.
        """
        from app.utils import theme
        from app.utils.sheet_zones import STRIP_MM, row_letter
        f = self.frame
        ol, ot, orr, ob = f.outer
        il, it, ir, ib = f.inner
        outer, inner = QRectF(QPointF(ol, ot), QPointF(orr, ob)), QRectF(QPointF(il, it), QPointF(ir, ib))
        margin = QPainterPath()
        margin.addRect(self.page_rect)
        margin.addRect(inner)                      # odd-even fill: all but the drawing area
        painter.fillPath(margin, self._page_color)  # the grid stops at the drawing area
        if not self.show_frame:                    # switched off for this sheet (§159): zones still count
            return
        if self.company_frame is not None and self.company_frame.get("border") is not None:
            self._draw_company(painter, self.company_frame["border"], QPointF(0, 0))   # the company's own (§164)
            return
        line = QPen(theme.PAL.subtext, 0.35)
        line.setCosmetic(False)
        painter.setPen(line)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(outer)
        painter.drawRect(inner)
        thin = QPen(theme.PAL.subtext, 0.2)
        thin.setCosmetic(False)
        font = theme.mm_font()
        size = 2.5
        centre = Qt.AlignmentFlag.AlignCenter
        zw, zh = f.zone_width, f.zone_height
        for c in range(f.columns):
            x = il + c * zw
            if c:
                painter.setPen(thin)
                painter.drawLine(QPointF(x, ot), QPointF(x, it))
                painter.drawLine(QPointF(x, ib), QPointF(x, ob))
            painter.setPen(theme.PAL.subtext)
            theme.draw_text_mm(painter, QRectF(x, ot, zw, STRIP_MM), centre, str(c + 1), font, size)
        for r in range(f.rows):
            y = it + r * zh
            if r:
                painter.setPen(thin)
                painter.drawLine(QPointF(ol, y), QPointF(il, y))
                painter.drawLine(QPointF(ir, y), QPointF(orr, y))
            painter.setPen(theme.PAL.subtext)
            letter = row_letter(r + 1)
            theme.draw_text_mm(painter, QRectF(ol, y, STRIP_MM, zh), centre, letter, font, size)
            theme.draw_text_mm(painter, QRectF(ir, y, STRIP_MM, zh), centre, letter, font, size)
        if self.sheet_label and not self.title_block:      # the title block says it instead
            painter.setPen(theme.PAL.text)
            theme.draw_text_mm(painter, QRectF(il, ib, ir - il - 2.0, STRIP_MM),
                               Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                               self.sheet_label, theme.mm_font(bold=True), size)

    def _draw_grid(self, painter: QPainter, visible: QRectF, page: QRectF) -> None:
        g = self.display_grid_mm
        clip = visible.intersected(page)
        if clip.isEmpty():
            return

        major_every = 10
        left   = clip.left()
        right  = clip.right()
        top    = clip.top()
        bottom = clip.bottom()

        painter.setClipRect(clip)

        x = math.floor(left / g) * g
        while x <= right + g * 0.001:
            col_index = round(x / g)
            pen = self._major_pen if col_index % major_every == 0 else self._minor_pen
            painter.setPen(pen)
            xr = int(x * 1000) / 1000
            painter.drawLine(QPointF(xr, top), QPointF(xr, bottom))
            x += g

        y = math.floor(top / g) * g
        while y <= bottom + g * 0.001:
            row_index = round(y / g)
            pen = self._major_pen if row_index % major_every == 0 else self._minor_pen
            painter.setPen(pen)
            yr = int(y * 1000) / 1000
            painter.drawLine(QPointF(left, yr), QPointF(right, yr))
            y += g

        painter.setClipping(False)
