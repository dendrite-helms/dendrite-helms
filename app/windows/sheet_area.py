# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — open sheets as tabs, in one to four areas (design log §101).

SheetView   one open sheet: its scene, canvas and (harness sheets) harness
            editor. A sheet has at most one view, so it is shown in one
            place only.
SheetPane   one area: a tab widget of views, outlined while active, with
            a hint while empty. Tabs close with ×; they move to another
            area by dragging them there or with the tab's right-click menu.
SheetArea   the areas in a layout: one, left / right, top / bottom, or
            four quadrants. Changing the layout moves the tabs of areas that
            go away into the nearest remaining one.

The main window builds the views (scenes, signals, loading) and decides what
is active; this module only arranges them.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from PySide6.QtCore import QMimeData, QPoint, Qt, Signal
from PySide6.QtGui import QColor, QDrag, QPainter
from PySide6.QtWidgets import (
    QApplication, QFrame, QMenu, QSplitter, QTabBar, QTabWidget, QVBoxLayout, QWidget,
)

MIME_SHEET_TAB = "application/x-dhelms-sheet-tab"

LAYOUT_SINGLE, LAYOUT_COLUMNS, LAYOUT_ROWS, LAYOUT_QUAD = "single", "columns", "rows", "quad"
LAYOUT_TITLES = {LAYOUT_SINGLE: "One Sheet", LAYOUT_COLUMNS: "Left | Right",
                 LAYOUT_ROWS: "Top / Bottom", LAYOUT_QUAD: "Four Quadrants"}
# The areas of each layout, by index into SheetArea.panes.
PANE_NAMES = {
    LAYOUT_SINGLE: ["Main"],
    LAYOUT_COLUMNS: ["Left", "Right"],
    LAYOUT_ROWS: ["Top", "Bottom"],
    LAYOUT_QUAD: ["Top Left", "Top Right", "Bottom Left", "Bottom Right"],
}
# Where the tabs of each area go when the layout changes: {(from, to): [pane index per old pane]}.
_REMAP = {
    (LAYOUT_QUAD, LAYOUT_COLUMNS): [0, 1, 0, 1],
    (LAYOUT_QUAD, LAYOUT_ROWS): [0, 0, 1, 1],
    (LAYOUT_ROWS, LAYOUT_QUAD): [0, 2],
    (LAYOUT_COLUMNS, LAYOUT_ROWS): [0, 1],
    (LAYOUT_ROWS, LAYOUT_COLUMNS): [0, 1],
    (LAYOUT_COLUMNS, LAYOUT_QUAD): [0, 1],
}
# Right-click "Move to …" on a tab in the one-area layout: split, this tab goes there.
SPLIT_TARGETS = {"Left": (LAYOUT_COLUMNS, 0), "Right": (LAYOUT_COLUMNS, 1),
                 "Top": (LAYOUT_ROWS, 0), "Bottom": (LAYOUT_ROWS, 1)}

_ACTIVE_BORDER = "#2F6FD0"

if TYPE_CHECKING:
    from app.canvas.sheet_canvas import SheetCanvas
    from app.canvas.sheet_scene import SheetScene


def _tab_text(name: str) -> str:
    """A tab title shows "&" as typed (Qt would take it for a shortcut marker)."""
    return name.replace("&", "&&")


class SheetView:
    """One open sheet. The main window fills scene, canvas and harness editor."""

    def __init__(self, sheet_id: int, sheet_type: str, name: str) -> None:
        self.sheet_id = sheet_id
        self.sheet_type = sheet_type
        self.name = name
        self.scene: SheetScene | None = None
        self.canvas: SheetCanvas | None = None
        self.harness_editor: Any = None
        self.built_at = -1          # db total_changes when last (re)built or known current
        self.pane: SheetPane | None = None

    @property
    def is_harness(self) -> bool:
        return self.sheet_type == "harness"


class _TabBar(QTabBar):
    """Tabs that reorder within the bar and are dragged out to another area."""

    drag_out = Signal(int)          # tab index

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._press: QPoint | None = None

    def mousePressEvent(self, event) -> None:  # type: ignore[override]
        if event.button() == Qt.MouseButton.LeftButton:
            self._press = event.position().toPoint()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # type: ignore[override]
        pos = event.position().toPoint()
        if (self._press is not None and event.buttons() & Qt.MouseButton.LeftButton
                and not self.rect().adjusted(0, -20, 0, 20).contains(pos)
                and (pos - self._press).manhattanLength() >= QApplication.startDragDistance()):
            index = self.tabAt(self._press)
            self._press = None
            if index >= 0:
                self.drag_out.emit(index)
                return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # type: ignore[override]
        self._press = None
        super().mouseReleaseEvent(event)


class _Tabs(QTabWidget):
    """A tab widget that says how to open a sheet while it has none."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setTabBar(_TabBar(self))
        self.hint = "Open a sheet from the Sheet tree"

    def paintEvent(self, event) -> None:  # type: ignore[override]
        super().paintEvent(event)
        if self.count() == 0:
            painter = QPainter(self)
            painter.setPen(QColor("#8A8F98"))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self.hint)
            painter.end()


class SheetPane(QFrame):
    """One area: tabs of open sheets."""

    view_shown = Signal(object)            # SheetView brought to the front by the user
    close_requested = Signal(object)       # SheetView
    move_requested = Signal(object, str)   # SheetView, target area name (or a split side)
    dropped = Signal(int, object)          # sheet id, this pane
    pressed = Signal(object)               # this pane (a click in it)

    def __init__(self, index: int, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.index = index
        self.setObjectName("SheetPane")
        self.setAcceptDrops(True)
        self.tabs = _Tabs(self)
        self.tabs.setTabsClosable(True)
        self.tabs.setMovable(True)
        self.tabs.setDocumentMode(True)
        self.tabs.setElideMode(Qt.TextElideMode.ElideRight)
        self.tabs.tabCloseRequested.connect(lambda i: self._emit_for(i, self.close_requested))
        self.tabs.currentChanged.connect(self._on_current_changed)
        bar = self.tabs.tabBar()
        assert isinstance(bar, _TabBar)
        bar.drag_out.connect(self._start_drag)
        bar.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        bar.customContextMenuRequested.connect(self._tab_menu)
        bar.installEventFilter(self)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(2, 2, 2, 2)
        layout.addWidget(self.tabs)
        self.views: list[SheetView] = []    # in no particular order; the tab order is the tab bar's
        self.move_targets: list[str] = []   # filled by the area: names offered on right-click
        self._quiet = False                  # programmatic tab changes: no view_shown
        self.set_active(False)

    # ── Views ─────────────────────────────────────────────────────────────────

    def add_view(self, view: SheetView, front: bool = True) -> None:
        view.pane = self
        self.views.append(view)
        self._quiet = True
        assert view.canvas is not None
        index = self.tabs.addTab(view.canvas, _tab_text(view.name))
        self.tabs.setTabToolTip(index, f"{view.name} — {'harness' if view.is_harness else 'logical'} "
                                       "sheet. Drag to another area; right-click to move or close.")
        if front:
            self.tabs.setCurrentIndex(index)
        self._quiet = False

    def remove_view(self, view: SheetView) -> None:
        index = self.tabs.indexOf(view.canvas) if view.canvas is not None else -1
        self._quiet = True
        if index >= 0:
            self.tabs.removeTab(index)          # the canvas is not deleted
        self._quiet = False
        if view in self.views:
            self.views.remove(view)
        if view.pane is self:
            view.pane = None

    def bring_to_front(self, view: SheetView) -> None:
        index = self.tabs.indexOf(view.canvas) if view.canvas is not None else -1
        if index >= 0 and index != self.tabs.currentIndex():
            self._quiet = True
            self.tabs.setCurrentIndex(index)
            self._quiet = False

    def current_view(self) -> SheetView | None:
        widget = self.tabs.currentWidget()
        return next((v for v in self.views if v.canvas is widget), None)

    def set_locked(self, view: SheetView, locked: bool) -> None:
        """A locked sheet's tab carries the lock icon and says so in its tooltip (§165)."""
        from PySide6.QtGui import QIcon

        from app.utils import theme
        index = self.tabs.indexOf(view.canvas) if view.canvas is not None else -1
        if index < 0:
            return
        self.tabs.setTabIcon(index, theme.tree_icon("locked") if locked else QIcon())
        tip = self.tabs.tabToolTip(index).split("\nLocked", 1)[0]
        self.tabs.setTabToolTip(index, tip + ("\nLocked — released; Sheet → Start Next Revision to change it."
                                              if locked else ""))

    def rename(self, view: SheetView, name: str) -> None:
        view.name = name
        index = self.tabs.indexOf(view.canvas) if view.canvas is not None else -1
        if index >= 0:
            self.tabs.setTabText(index, _tab_text(name))

    def ordered_views(self) -> list[SheetView]:
        by_canvas = {id(v.canvas): v for v in self.views}
        return [by_canvas[id(self.tabs.widget(i))] for i in range(self.tabs.count())
                if id(self.tabs.widget(i)) in by_canvas]

    def set_active(self, active: bool) -> None:
        color = _ACTIVE_BORDER if active else "transparent"
        self.setStyleSheet(f"#SheetPane {{ border: 2px solid {color}; border-radius: 3px; }}")

    def set_hint(self, text: str) -> None:
        self.tabs.hint = text
        self.tabs.update()

    # ── Interaction ───────────────────────────────────────────────────────────

    def _emit_for(self, index: int, signal) -> None:
        widget = self.tabs.widget(index)
        view = next((v for v in self.views if v.canvas is widget), None)
        if view is not None:
            signal.emit(view)

    def _on_current_changed(self, _index: int) -> None:
        if self._quiet:
            return
        view = self.current_view()
        if view is not None:
            self.view_shown.emit(view)

    def eventFilter(self, obj, event) -> bool:  # type: ignore[override]
        from PySide6.QtCore import QEvent
        if event.type() == QEvent.Type.MouseButtonPress:
            self.pressed.emit(self)               # a click on the tab bar makes this area active
        return super().eventFilter(obj, event)

    def _exec_menu(self, menu: QMenu, at) -> object:
        """Show a context menu and return the chosen action (one place, so tests can choose)."""
        return menu.exec(at)

    def _tab_menu(self, pos) -> None:
        bar = self.tabs.tabBar()
        index = bar.tabAt(pos)
        widget = self.tabs.widget(index) if index >= 0 else None
        view = next((v for v in self.views if v.canvas is widget), None)
        if view is None:
            return
        menu = QMenu(self)
        moves: dict[object, str] = {menu.addAction(f"Move to {name}"): name for name in self.move_targets}
        if moves:
            menu.addSeparator()
        close = menu.addAction("Close Sheet")
        chosen = self._exec_menu(menu, bar.mapToGlobal(pos))
        if chosen is close:
            self.close_requested.emit(view)
        elif chosen in moves:
            self.move_requested.emit(view, moves[chosen])

    def _start_drag(self, index: int) -> None:
        widget = self.tabs.widget(index)
        view = next((v for v in self.views if v.canvas is widget), None)
        if view is None:
            return
        mime = QMimeData()
        mime.setData(MIME_SHEET_TAB, str(view.sheet_id).encode())
        drag = QDrag(self)
        drag.setMimeData(mime)
        drag.exec(Qt.DropAction.MoveAction)

    def dragEnterEvent(self, event) -> None:  # type: ignore[override]
        if event.mimeData().hasFormat(MIME_SHEET_TAB):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragMoveEvent(self, event) -> None:  # type: ignore[override]
        if event.mimeData().hasFormat(MIME_SHEET_TAB):
            event.acceptProposedAction()

    def dropEvent(self, event) -> None:  # type: ignore[override]
        data = event.mimeData()
        if not data.hasFormat(MIME_SHEET_TAB):
            event.ignore()
            return
        try:
            sheet_id = int(bytes(data.data(MIME_SHEET_TAB).data()).decode())
        except ValueError:
            event.ignore()
            return
        event.acceptProposedAction()
        self.dropped.emit(sheet_id, self)


class SheetArea(QWidget):
    """The areas (panes) in one of four layouts."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.panes = [SheetPane(i) for i in range(4)]
        self.layout_name = LAYOUT_SINGLE
        self._box = QVBoxLayout(self)
        self._box.setContentsMargins(0, 0, 0, 0)
        self._root: QWidget | None = None
        self._arrange()

    # ── Layout ────────────────────────────────────────────────────────────────

    def visible_panes(self) -> list[SheetPane]:
        return self.panes[:len(PANE_NAMES[self.layout_name])]

    def pane_name(self, pane: SheetPane) -> str:
        names = PANE_NAMES[self.layout_name]
        return names[pane.index] if pane.index < len(names) else ""

    def pane_named(self, name: str) -> SheetPane | None:
        names = PANE_NAMES[self.layout_name]
        return self.panes[names.index(name)] if name in names else None

    def set_layout(self, name: str) -> None:
        """Arrange the areas; tabs of areas that go away move to the nearest remaining one."""
        if name == self.layout_name or name not in PANE_NAMES:
            return
        old = self.layout_name
        remap = _REMAP.get((old, name))
        new_count = len(PANE_NAMES[name])
        moves: list[tuple[SheetView, SheetPane]] = []
        for pane in self.visible_panes():
            target = remap[pane.index] if remap else min(pane.index, new_count - 1) if new_count > 1 else 0
            if target != pane.index:
                moves += [(v, self.panes[target]) for v in pane.ordered_views()]
        for view, target in moves:
            if view.pane is not None:
                view.pane.remove_view(view)
            target.add_view(view, front=False)
        self.layout_name = name
        self._arrange()

    def _arrange(self) -> None:
        for pane in self.panes:
            pane.setParent(None)                 # out of the old splitters before they go
        if self._root is not None:
            self._box.removeWidget(self._root)
            self._root.deleteLater()
        name = self.layout_name
        if name == LAYOUT_SINGLE:
            root: QWidget = self.panes[0]
        elif name in (LAYOUT_COLUMNS, LAYOUT_ROWS):
            split = QSplitter(Qt.Orientation.Horizontal if name == LAYOUT_COLUMNS else Qt.Orientation.Vertical)
            split.addWidget(self.panes[0])
            split.addWidget(self.panes[1])
            split.setChildrenCollapsible(False)
            root = split
        else:
            outer = QSplitter(Qt.Orientation.Vertical)
            for a, b in ((0, 1), (2, 3)):
                row = QSplitter(Qt.Orientation.Horizontal)
                row.addWidget(self.panes[a])
                row.addWidget(self.panes[b])
                row.setChildrenCollapsible(False)
                outer.addWidget(row)
            outer.setChildrenCollapsible(False)
            root = outer
        self._root = root if root is not self.panes[0] else None
        self._box.addWidget(root)
        for pane in self.visible_panes():
            pane.show()
            others = [n for n in PANE_NAMES[name] if n != self.pane_name(pane)]
            pane.move_targets = others if name != LAYOUT_SINGLE else list(SPLIT_TARGETS)
        if isinstance(root, QSplitter):
            sizes = [1000] * root.count()
            root.setSizes(sizes)
            for i in range(root.count()):
                child = root.widget(i)
                if isinstance(child, QSplitter):
                    child.setSizes([1000] * child.count())

    # ── Views ─────────────────────────────────────────────────────────────────

    def all_views(self) -> list[SheetView]:
        return [v for p in self.panes for v in p.ordered_views()]

    def visible_views(self) -> list[SheetView]:
        """The view at the front of each visible area."""
        return [v for p in self.visible_panes() if (v := p.current_view()) is not None]

    def set_hint(self, text: str) -> None:
        for pane in self.panes:
            pane.set_hint(text)
