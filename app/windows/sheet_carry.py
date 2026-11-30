# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — carrying a selection to another logical sheet (design log §157).

Two ways in, one mechanism:
  - drag the selection onto another sheet's tab or its row in the Sheet tree
    (after a short pause that sheet comes to the front), or straight into
    another area in split view;
  - right-click → Move to Sheet ▸ (Edit → Move Selection to Sheet).
On the target sheet the items follow the cursor as outlines (SheetCarry,
CarryOutline) — red while they would collide. Dropping there (releasing the
drag, or a click after the command) moves them; a collision, a drop outside
the sheet or Esc cancels, and everything stays on its sheet.

What moves and what is bridged is database/sheet_moves.py; this module adds
what needs the drawing: the outlines, the collision check, the drop.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from PySide6.QtCore import QEvent, QObject, QPoint, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QCursor, QPainter, QPen
from PySide6.QtWidgets import QApplication, QGraphicsItem, QTabBar, QTreeWidget, QWidget

from app.database import sheet_moves as sm
from app.database.op_base import OperationRefused
from app.models.net import Point

HOVER_MS = 450            # the pause over a tab or a Sheet tree row before that sheet opens
_OK, _BAD = "#2563EB", "#DC2626"
_PORT_LEN_MM, _PORT_HALF_MM = 4.0, 1.0      # a sheet port's symbol: its lead and triangle


@dataclass
class CarryShapes:
    """What is carried, where it is on its own sheet: item bodies, sheet ports, wire lines."""
    boxes: list[tuple[QRectF, str]] = field(default_factory=list)
    ports: list[tuple[QRectF, str]] = field(default_factory=list)
    lines: list[list[Point]] = field(default_factory=list)
    anchor: QPointF = field(default_factory=QPointF)       # the point that follows the cursor

    def bounds(self) -> QRectF:
        rect = QRectF()
        for r, _n in self.boxes + self.ports:
            rect = rect.united(r)
        for line in self.lines:
            for p in line:
                rect = rect.united(QRectF(p.x - 0.01, p.y - 0.01, 0.02, 0.02))
        return rect


def _port_box(x: float, y: float, ux: float, uy: float) -> QRectF:
    """A port's symbol, lying beyond its connection point the way (ux, uy)."""
    ex, ey = x + ux * _PORT_LEN_MM, y + uy * _PORT_LEN_MM
    return QRectF(QPointF(min(x, ex), min(y, ey)), QPointF(max(x, ex), max(y, ey))).adjusted(
        -_PORT_HALF_MM * abs(uy), -_PORT_HALF_MM * abs(ux), _PORT_HALF_MM * abs(uy), _PORT_HALF_MM * abs(ux))


def _way(rotation: float) -> tuple[float, float]:
    return {0: (1.0, 0.0), 90: (0.0, 1.0), 180: (-1.0, 0.0), 270: (0.0, -1.0)}.get(round(rotation) % 360, (1.0, 0.0))


def _body(item) -> QRectF:
    """An item's drawn symbol on the sheet, without its texts."""
    return item.mapToScene(item._symbol_bounds()).boundingRect()


def selection_plan(scene) -> sm.SheetMovePlan:
    """The move plan for what is selected on a logical sheet."""
    from app.canvas.items.junction_item import JunctionItem
    from app.canvas.items.net_label_item import NetLabelItem
    from app.canvas.items.placement_item import PlacementItem
    from app.canvas.items.port_item import SheetPortItem
    from app.canvas.items.wire_item import WireItem
    sel = scene.selectedItems()
    return sm.plan_move(
        scene.sheet_id,
        placement_ids=[it.placement_id for it in sel if isinstance(it, PlacementItem)],
        segment_ids=[it.segment_id for it in sel if isinstance(it, WireItem)],
        label_ids=[it.label_data.id for it in sel if isinstance(it, NetLabelItem)],
        port_ids=[it.port_data.id for it in sel if isinstance(it, SheetPortItem)],
        junction_ids=[it.junction_id for it in sel if isinstance(it, JunctionItem)])


def shapes_of(scene, plan: sm.SheetMovePlan, grabbed=None) -> CarryShapes:
    """The plan's items as drawn on their sheet now (its scene), with the new stubs and ports."""
    from app.canvas.items.net_label_item import NetLabelItem
    from app.canvas.items.placement_item import PlacementItem
    from app.canvas.items.port_item import SheetPortItem
    from app.canvas.items.wire_item import WireItem
    shapes = CarryShapes()
    placements, wires = set(plan.placements), set(plan.wires)
    labels, ports = set(plan.labels), set(plan.ports)
    for it in scene.items():
        if isinstance(it, PlacementItem) and it.placement_id in placements:
            shapes.boxes.append((_body(it), it.placement_data.designation or "an item"))
        elif isinstance(it, WireItem) and it.segment_id in wires:
            shapes.lines.append([Point(p.x, p.y) for p in it.segment.points])
        elif isinstance(it, SheetPortItem) and it.port_data.id in ports:
            d = it.port_data
            shapes.ports.append((_port_box(d.x, d.y, *_way(d.rotation)), f"the sheet port {d.port_name}"))
        elif isinstance(it, NetLabelItem) and it.label_data.id in labels:
            d = it.label_data
            shapes.ports.append((QRectF(d.x - 1.0, d.y - 1.0, 2.0, 2.0), "a net label"))
    for b in plan.bridges:
        stub = b.stub
        shapes.lines.append(stub)
        shapes.ports.append((_port_box(stub[1].x, stub[1].y, b.ux, b.uy), f"the new sheet port {b.port_name}"))
    if grabbed is not None and isinstance(grabbed, PlacementItem):
        shapes.anchor = _body(grabbed).center()
    elif grabbed is not None:
        shapes.anchor = QPointF(grabbed.pos())
    else:
        shapes.anchor = shapes.bounds().center()
    return shapes


def drawing_area(scene) -> QRectF:
    left, top, right, bottom = scene.frame.inner
    return QRectF(left, top, right - left, bottom - top)


def collision(scene, shapes: CarryShapes, dx: float, dy: float) -> str:
    """
    Why the carried items cannot be dropped at this offset on this sheet ("" = they can):
    an item's box on another item's box, anything outside the sheet's frame, a moved wire
    on top of a wire already there.
    """
    from app.canvas.items.placement_item import PlacementItem
    from app.canvas.items.wire_item import WireItem
    from app.utils.wire_rules import leg_overlap
    area = drawing_area(scene).adjusted(-0.01, -0.01, 0.01, 0.01)
    for rect, name in shapes.boxes + shapes.ports:
        if not area.contains(rect.translated(dx, dy)):
            return f"{name} would be outside the sheet's frame"
    for line in shapes.lines:
        if any(not area.contains(QPointF(p.x + dx, p.y + dy)) for p in line):
            return "a wire would be outside the sheet's frame"
    block = scene.title_block_rect()
    if block is not None:                     # nothing is put down on the title block (§159)
        for rect, name in shapes.boxes + shapes.ports:
            if rect.translated(dx, dy).intersects(block):
                return f"{name} would lie on the title block"
        for line in shapes.lines:
            if any(block.contains(QPointF(p.x + dx, p.y + dy)) for p in line):
                return "a wire would lie on the title block"
    there = [(_body(it), it.placement_data.designation or "an item")
             for it in scene.items() if isinstance(it, PlacementItem)]
    for rect, name in shapes.boxes + shapes.ports:
        moved = rect.translated(dx, dy)
        hit = next((d for body, d in there if moved.intersects(body)), None)
        if hit is not None:
            return f"{name} would lie on {hit}"
    existing = [it for it in scene.items() if isinstance(it, WireItem)]
    for line in shapes.lines:
        pts = [Point(p.x + dx, p.y + dy) for p in line]
        for a, b in zip(pts, pts[1:]):
            for w in existing:
                wp = w.segment.points
                if any(leg_overlap(c, d, a, b) > 0.5 for c, d in zip(wp, wp[1:])):
                    return f"a wire would lie on top of {scene.wire_name(w)}"
    return ""


class CarryOutline(QGraphicsItem):
    """The carried items as outlines on the target sheet: blue, red while they would collide."""

    def __init__(self, shapes: CarryShapes) -> None:
        super().__init__()
        self.shapes = shapes
        self.bad = False
        self._bounds = shapes.bounds().adjusted(-1.0, -1.0, 1.0, 1.0)
        self.setZValue(1000)
        self.setAcceptedMouseButtons(Qt.MouseButton.NoButton)

    def boundingRect(self) -> QRectF:
        return self._bounds

    def set_bad(self, bad: bool) -> None:
        if bad != self.bad:
            self.bad = bad
            self.update()

    def paint(self, painter: QPainter, _option, _widget=None) -> None:
        color = QColor(_BAD if self.bad else _OK)
        pen = QPen(color, 0)
        pen.setStyle(Qt.PenStyle.DashLine)
        painter.setPen(pen)
        fill = QColor(color)
        fill.setAlpha(28)
        painter.setBrush(fill)
        for rect, _name in self.shapes.boxes:
            painter.drawRect(rect)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        for rect, _name in self.shapes.ports:
            painter.drawRect(rect)
        solid = QPen(color, 0)
        painter.setPen(solid)
        for line in self.shapes.lines:
            for a, b in zip(line, line[1:]):
                painter.drawLine(QPointF(a.x, a.y), QPointF(b.x, b.y))


def move_now(win, plan: sm.SheetMovePlan, target_sheet_id: int, dx: float, dy: float) -> str:
    """
    The move itself, as one undo step: the database changes, both sheets
    redrawn (nets and pin links are derived there), the moved items selected
    on their new sheet. Returns the line that says what was done.
    """
    from app.canvas.items.net_label_item import NetLabelItem
    from app.canvas.items.placement_item import PlacementItem
    from app.canvas.items.port_item import SheetPortItem
    from app.canvas.items.wire_item import WireItem
    from app.database.undo import undo
    from app.database import revisions
    locked = revisions.lock_refusal(plan.sheet_id) or revisions.lock_refusal(target_sheet_id)
    if locked:
        raise OperationRefused(locked)
    undo.mark()                                    # what the user did before is its own step
    with undo.step("Move to Sheet"):
        text = sm.apply_move(plan, target_sheet_id, dx, dy)
        undo.describe(text[len("Moved "):].rstrip("."))
        # Both sheets are drawn again from the project — the old one with its wire ends on
        # their new ports — whichever is active and whether or not they are side by side
        # (a view counted as up to date would keep its old drawing: reported 2026-11-12).
        from app.models.project import project
        for sheet_id in (plan.sheet_id, target_sheet_id):
            view, sheet = win._views.get(sheet_id), project.get_sheet(sheet_id)
            if view is not None and sheet is not None:
                win._build_view(view, sheet)
            else:
                win._open_sheet(sheet_id)
        target_view = win._views.get(target_sheet_id)
        if target_view is not None:
            win._sync_views()
            win._activate(target_view)
    scene = win._scene
    if scene is not None and win._current_sheet_id == target_sheet_id:
        scene.clearSelection()
        placements, wires = set(plan.placements), set(plan.wires)
        annotations = set(plan.labels) | set(plan.ports)
        for it in scene.items():
            if ((isinstance(it, PlacementItem) and it.placement_id in placements)
                    or (isinstance(it, WireItem) and it.segment_id in wires)
                    or (isinstance(it, NetLabelItem) and it.label_data.id in annotations)
                    or (isinstance(it, SheetPortItem) and it.port_data.id in annotations)):
                it.setSelected(True)
    undo.mark()
    return text


def status_text(text: str, plan: sm.SheetMovePlan) -> str:
    return "  ".join([text, *plan.notes, *plan.stays])


class SheetCarry(QObject):
    """
    The selection on its way to another sheet: its outlines follow the
    cursor there until it is dropped or cancelled. `drag`: the mouse button
    is still down (released = dropped); else a click drops.
    """

    def __init__(self, win, plan: sm.SheetMovePlan, shapes: CarryShapes, target_sheet_id: int, drag: bool) -> None:
        super().__init__(win)
        self.win, self.plan, self.shapes, self.target, self.drag = win, plan, shapes, target_sheet_id, drag
        self.outline = CarryOutline(shapes)
        self.dx = self.dy = 0.0
        self.why = ""
        self.over = False                 # the cursor is over the target sheet's drawing
        self.active = False

    # ── Start / end ───────────────────────────────────────────────────────────

    def start(self) -> bool:
        from app.database import revisions
        why = (sm.target_refusal(self.plan, self.target) or revisions.lock_refusal(self.plan.sheet_id)
               or revisions.lock_refusal(self.target))
        if why:
            self.win.statusBar().showMessage(f"Not moved: {why}", 8000)
            return False
        self.win._open_sheet(self.target)
        scene = self._scene()
        if scene is None:
            return False
        scene.clearSelection()
        scene.addItem(self.outline)
        self.active = True
        self.win._carry = self
        app = QApplication.instance()
        if app is not None:
            app.installEventFilter(self)
        n = self.plan.count
        how = "release to drop" if self.drag else "click to drop"
        self.win.statusBar().showMessage(
            f"Moving {n} item{'s' if n != 1 else ''} to {self._name()} — {how}, Esc cancels.", 0)
        canvas = self._canvas()
        if canvas is not None:
            canvas.viewport().setCursor(Qt.CursorShape.DragMoveCursor)
            local = canvas.viewport().mapFromGlobal(QCursor.pos())
            inside = canvas.viewport().rect().contains(local)
            self.move_to(canvas.mapToScene(local if inside else canvas.viewport().rect().center()))
            self.over = inside or not self.drag
        return True

    def _name(self) -> str:
        view = self.win._views.get(self.target)
        return view.name if view is not None else "the sheet"

    def _scene(self):
        view = self.win._views.get(self.target)
        return view.scene if view is not None else None

    def _canvas(self):
        view = self.win._views.get(self.target)
        return view.canvas if view is not None else None

    def _end(self) -> None:
        self.active = False
        app = QApplication.instance()
        if app is not None:
            app.removeEventFilter(self)
        if self.outline.scene() is not None:
            self.outline.scene().removeItem(self.outline)
        canvas = self._canvas()
        if canvas is not None:
            canvas.viewport().unsetCursor()
        if getattr(self.win, "_carry", None) is self:
            self.win._carry = None

    def cancel(self, why: str = "Move cancelled — everything stays on its sheet.") -> None:
        if not self.active:
            return
        self._end()
        self.win.statusBar().showMessage(why, 8000)

    # ── Following the cursor ──────────────────────────────────────────────────

    def move_to(self, scene_pos: QPointF) -> None:
        """The carried items with their anchor at this point of the target sheet (in grid steps)."""
        scene = self._scene()
        if scene is None:
            return
        if self.outline.scene() is not scene:          # the sheet was redrawn meanwhile
            scene.addItem(self.outline)
        grid = scene.snap_grid_mm or 0.5
        self.dx = round((scene_pos.x() - self.shapes.anchor.x()) / grid) * grid
        self.dy = round((scene_pos.y() - self.shapes.anchor.y()) / grid) * grid
        self.outline.setPos(self.dx, self.dy)
        self.why = collision(scene, self.shapes, self.dx, self.dy)
        self.outline.set_bad(bool(self.why))

    def _follow(self, global_pos: QPoint) -> None:
        canvas = self._canvas()
        if canvas is None:
            self.cancel()
            return
        local = canvas.viewport().mapFromGlobal(global_pos)
        self.over = canvas.viewport().rect().contains(local)
        self.move_to(canvas.mapToScene(local))

    def drop(self) -> bool:
        """Put the items down where the outlines are; a collision cancels the move (§157)."""
        if not self.active:
            return False
        if self.why:
            self.cancel(f"Not moved: {self.why} — everything stays on its sheet.")
            return False
        self._end()
        try:
            text = move_now(self.win, self.plan, self.target, self.dx, self.dy)
        except OperationRefused as exc:
            self.win.statusBar().showMessage(f"Not moved: {exc}", 8000)
            return False
        self.win.statusBar().showMessage(status_text(text, self.plan), 10000)
        return True

    # ── Events, wherever they go while the items are carried ──────────────────

    def eventFilter(self, obj, event) -> bool:  # type: ignore[override]
        if not self.active or not isinstance(obj, QWidget):
            return False
        kind = event.type()
        if kind == QEvent.Type.MouseMove:
            self._follow(event.globalPosition().toPoint())
            return self.drag                           # a drag's moves belong to the carry alone
        if self.drag and kind == QEvent.Type.MouseButtonRelease and event.button() == Qt.MouseButton.LeftButton:
            self._follow(event.globalPosition().toPoint())
            if self.over:
                self.drop()
            else:
                self.cancel("Not moved: dropped outside the sheet — everything stays on its sheet.")
            return True
        if not self.drag and kind == QEvent.Type.MouseButtonPress:
            if event.button() == Qt.MouseButton.RightButton:
                self.cancel()
                return True
            if event.button() != Qt.MouseButton.LeftButton:
                return False                           # the middle button still pans
            self._follow(event.globalPosition().toPoint())
            if self.over:
                self.drop()
                return True
            self.cancel()                              # a click somewhere else: that click happens as usual
            return False
        # Esc arrives as a shortcut first (the Select tool's): the carry takes it.
        if kind in (QEvent.Type.KeyPress, QEvent.Type.ShortcutOverride) and event.key() == Qt.Key.Key_Escape:
            self.cancel()
            event.accept()
            return True
        return False


# ── Where a drag is heading ─────────────────────────────────────────────────

def sheet_under(win, global_pos: QPoint) -> tuple[int, bool] | None:
    """
    The sheet a dragged selection is held over: (sheet id, at once?) — a
    sheet's tab or its row in the Sheet tree (after a pause), or another
    area's drawing in split view (at once).
    """
    widget = QApplication.widgetAt(global_pos)
    w = widget
    while w is not None:
        if isinstance(w, QTabBar):
            pane = w.parent()
            while pane is not None and not hasattr(pane, "ordered_views"):
                pane = pane.parent()
            if pane is None:
                return None
            index = w.tabAt(w.mapFromGlobal(global_pos))
            tabs = getattr(pane, "tabs", None)
            canvas = tabs.widget(index) if tabs is not None and index >= 0 else None
            view = next((v for v in pane.views if v.canvas is canvas), None)   # type: ignore[attr-defined]
            return (view.sheet_id, False) if view is not None else None
        if isinstance(w, QTreeWidget) and getattr(win, "_sheet_panel", None) is not None \
                and w is getattr(win._sheet_panel, "_tree", None):
            item = w.itemAt(w.viewport().mapFromGlobal(global_pos))
            sheet_id = item.data(0, Qt.ItemDataRole.UserRole) if item is not None else None
            return (int(sheet_id), False) if sheet_id is not None else None
        sheet_id = w.property("sheet_id")
        if sheet_id is not None:
            return (int(sheet_id), True)
        w = w.parentWidget()
    return None
