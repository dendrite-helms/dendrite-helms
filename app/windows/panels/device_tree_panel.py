# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — Device Tree Panel.
Left dock in the main window: hierarchical tree of
  Vehicle Sections → Devices
  Harnesses → Connectors / Splices, then the wires in that harness
  Wires not in a harness → wires with a type whose harness is undecided
  Unassigned → anything not yet filed

Wires appear once they have a wire type. A wire is in the harness of the
connectors at its ends, unless a harness was chosen for it by hand.

Supports:
  - Ctrl+click cross-navigation from canvas → tree highlight
  - Double-click an instance → its main (logical) placement; a child row
    (harness sheet node, further placement) → that placement's sheet
  - Right-click → place on current sheet, show all placements, delete instance
  - Wires: double-click → show it; right-click → properties, harness, loom
  - Several rows selected (Shift/Cmd+click): right-click a wire → harness or
    loom for all; a component → delete all (also the Delete key)
  - Accessories (under each harness): double-click → shown on the harness
    sheet; right-click → properties, delete
  - New section / harness via toolbar buttons
"""

from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView, QHBoxLayout, QMenu,
    QMessageBox, QPushButton, QTreeWidget, QTreeWidgetItem,
    QVBoxLayout, QWidget,
)

from app.utils import theme
from app.database.instance_queries import (
    delete_instance, get_all_instances,
    get_all_harnesses, get_all_vehicle_sections,
    get_instances_for_harness, get_instances_for_section,
    get_child_placements, get_instances_unassigned, placement_sheet_ids,
)
from app.database.harness_queries import all_wire_routes
from app.database.wires import looms_for_harness, physical_wire_rows
from app.models.instance import (
    STATE_NORMAL, STATE_ORPHANED, STATE_UNPLACED,
    HarnessData, InstanceData, VehicleSection,
)

# Role keys for tree items
_ROLE_TYPE       = Qt.ItemDataRole.UserRole          # "section"|"harness"|"instance"|"unassigned"
_ROLE_ID         = Qt.ItemDataRole.UserRole + 1      # numeric id
_ROLE_WIRE       = Qt.ItemDataRole.UserRole + 2      # (segment_id, sheet_id, connection_id)
_ROLE_CONFLICT   = Qt.ItemDataRole.UserRole + 3      # wire ends in different harnesses

# State colours
# Normal instances use the theme's own text colour (None): a fixed black is
# unreadable on the dark tree background of macOS dark mode. The state colours
# below are mid-tones that read on light and dark backgrounds alike.
_COLOR_NORMAL   = None
_COLOR_UNPLACED = QColor("#888888")
_COLOR_AMBER    = QColor("#CC6600")   # needs attention: the Unassigned group, a splice of unknown BOM class
_COLOR_ORPHANED = _COLOR_UNPLACED     # on no sheet, like unplaced; italics tell them apart (glossary D17)
_COLOR_CONFLICT = QColor("#C8007E")   # same magenta as the wire on the canvas
_COLOR_HV       = QColor("#F07800")   # HV cables (and, 8b, HV connectors): orange, no symbol
# Ctrl+click highlight: background and text set together, so it reads in any theme.
_NAV_HIGHLIGHT_BG = QColor("#FFE680")
_NAV_HIGHLIGHT_FG = QColor("#000000")
_ROLE_STATE_FG    = Qt.ItemDataRole.UserRole + 4    # foreground to restore after a highlight
_ROLE_PLACEMENT   = Qt.ItemDataRole.UserRole + 5    # child row: (kind, id, sheet_id)
_ROLE_WIRE_PARTS  = Qt.ItemDataRole.UserRole + 6    # wire row: all its connection ids (ports)
_ROLE_SHEET       = Qt.ItemDataRole.UserRole + 7    # accessory row: its harness sheet
# Where dragged wires may be dropped (design log §110): a loom row → (loom id,
# harness id); the harness's Wires group → (None, harness id), out of their loom.
_ROLE_DROP        = Qt.ItemDataRole.UserRole + 8
_COLOR_SPLICE_OVER = QColor("#D03030")   # splice over its cross-section / port rating
_COLOR_ON_SHEET = QColor("#2E9E44")   # connector is on its harness sheet
_COLOR_OFF_SHEET = QColor("#2F6FD0")  # connector not on its harness sheet yet


class _Tree(QTreeWidget):
    """
    The Device Tree's tree: wire rows can be dragged onto a loom of their
    harness, or onto its Wires group to leave their loom — also between the
    wires already in it. While dragging, a line shows where the wires go and
    the loom (or Wires group) they join is highlighted, as in the Sheet tree.
    Nothing else moves.
    """

    wires_dropped = Signal(list, object, object)   # [connection ids of each wire], loom id or None, harness id
    items_dropped = Signal(list, int)              # instance ids dropped on a harness (§134)

    def __init__(self) -> None:
        super().__init__()
        self.setDragEnabled(True)
        self.setAcceptDrops(True)
        self.setDragDropMode(QAbstractItemView.DragDropMode.DragDrop)
        self.setDefaultDropAction(Qt.DropAction.MoveAction)
        self._dragging: list[tuple[list[int], int | None]] = []   # (parts, harness) per wire
        self._dragging_items: list[int] = []      # instance ids dragged (to a harness, §134)
        # While dragging over a valid place: (the container row's rect, line y, line x from).
        self.indicator: tuple[QRect, int, int] | None = None

    def dragged_wires(self) -> list[tuple[list[int], int | None]]:
        """The selected wire rows (not a cable's conductors): their parts and harness."""
        from app.database.wires import group_harness, physical_wire_of
        out = []
        for item in self.selectedItems():
            if item.data(0, _ROLE_TYPE) != "wire":
                return []                    # something else is selected: no drag of wires
            parent = item.parent()
            if parent is not None and parent.data(0, _ROLE_TYPE) == "cable":
                return []                    # a cable's conductors stay with their cable
            parts = item.data(0, _ROLE_WIRE_PARTS) or [item.data(0, _ROLE_WIRE)[2]]
            out.append((list(parts), group_harness(physical_wire_of(parts[0]))))
        return out

    @staticmethod
    def container_of(item: QTreeWidgetItem | None) -> QTreeWidgetItem | None:
        """The loom row / Wires group a drop on this row goes to: itself, or a wire row's parent."""
        if item is None:
            return None
        if item.data(0, _ROLE_DROP):
            return item
        parent = item.parent()
        if item.data(0, _ROLE_TYPE) == "wire" and parent is not None and parent.data(0, _ROLE_DROP):
            return parent
        return None

    def dragged_items(self) -> list[int]:
        """The selected item rows (an item's own row or one of its instance rows), if only those."""
        ids = []
        for item in self.selectedItems():
            if item.data(0, _ROLE_TYPE) not in ("instance", "placement"):
                return []
            ids.append(item.data(0, _ROLE_ID))
        return list(dict.fromkeys(ids))

    @staticmethod
    def harness_row_of(item: QTreeWidgetItem | None) -> QTreeWidgetItem | None:
        """The harness row a row is under (or is)."""
        while item is not None and item.data(0, _ROLE_TYPE) != "harness":
            item = item.parent()
        return item

    def drop_target(self, item: QTreeWidgetItem | None):
        """(loom id or None) if the dragged wires may go to this row, else False."""
        if self._dragging_items:
            row = self.harness_row_of(item)
            return row.data(0, _ROLE_ID) if row is not None else False
        item = self.container_of(item)
        target = item.data(0, _ROLE_DROP) if item is not None else None
        if not target or not self._dragging:
            return False
        loom_id, harness_id = target
        if any(h not in (harness_id, None) for _parts, h in self._dragging):
            return False      # a wire of another harness stays there (its connectors are)
        return loom_id

    def indicator_at(self, pos: QPoint) -> tuple[QRect, int, int] | None:
        """Where the dragged wires would go: the container's rect and a line between rows."""
        item = self.itemAt(pos)
        if self.drop_target(item) is False:
            return None
        if self._dragging_items:                          # onto a harness: its row lights up
            row = self.harness_row_of(item)
            assert row is not None
            rect = self.visualItemRect(row)
            return rect, rect.bottom(), rect.left()
        container = self.container_of(item)
        assert item is not None and container is not None
        rect = self.visualItemRect(item)
        if item is container:
            y = rect.bottom()                      # first in it, just below its row
        else:
            y = rect.top() if pos.y() < rect.center().y() else rect.bottom()
        return self.visualItemRect(container), y, rect.left()

    def _set_indicator(self, indicator: tuple[QRect, int, int] | None) -> None:
        if indicator != self.indicator:
            self.indicator = indicator
            self.viewport().update()

    def paintEvent(self, event) -> None:  # type: ignore[override]
        super().paintEvent(event)
        if self.indicator is None:
            return
        from PySide6.QtGui import QPainter, QPen
        rect, y, x = self.indicator
        color = QColor(theme.PAL.select)
        painter = QPainter(self.viewport())
        fill = QColor(color)
        fill.setAlpha(40)
        painter.fillRect(rect.adjusted(0, 0, 0, -1), fill)      # the loom the wires join
        painter.setPen(QPen(color, 2))
        painter.drawLine(x, y, self.viewport().width() - 4, y)  # where they go
        painter.end()

    def startDrag(self, supported_actions) -> None:  # type: ignore[override]
        self._dragging = self.dragged_wires()
        self._dragging_items = [] if self._dragging else self.dragged_items()
        if self._dragging or self._dragging_items:
            super().startDrag(supported_actions)
        self._dragging, self._dragging_items = [], []
        self._set_indicator(None)

    def dragEnterEvent(self, event) -> None:  # type: ignore[override]
        if event.source() is self and (self._dragging or self._dragging_items):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragMoveEvent(self, event) -> None:  # type: ignore[override]
        indicator = self.indicator_at(event.position().toPoint())
        self._set_indicator(indicator)
        if indicator is None:
            event.ignore()
        else:
            event.acceptProposedAction()

    def dragLeaveEvent(self, event) -> None:  # type: ignore[override]
        self._set_indicator(None)
        event.accept()

    def dropEvent(self, event) -> None:  # type: ignore[override]
        target = self.drop_target(self.itemAt(event.position().toPoint()))
        self._set_indicator(None)
        event.setDropAction(Qt.DropAction.IgnoreAction)     # the rows are rebuilt, not moved
        event.accept()
        if target is not False and self._dragging_items:
            self.items_dropped.emit(list(self._dragging_items), target)
            return
        if target is not False:
            container = self.container_of(self.itemAt(event.position().toPoint()))
            harness_id = container.data(0, _ROLE_DROP)[1] if container is not None else None
            self.wires_dropped.emit([parts for parts, _h in self._dragging], target, harness_id)


class DeviceTreePanel(QWidget):
    """
    Full device tree. Emits signals for cross-navigation.
    """

    # canvas should navigate to sheet and center this instance's main placement
    navigate_to_instance = Signal(int)   # instance_id
    # instance selected in tree (for properties panel)
    instance_selected    = Signal(int)   # instance_id
    instances_selected   = Signal(list)  # several instance ids: one "Assigned to" for all (§134)
    move_requested       = Signal(list, object)   # instance ids, harness id: Move to Harness / a drop
    harness_rename_requested = Signal(int)
    item_rename_requested = Signal(int)      # instance id (Rename…, §165)
    harness_delete_requested = Signal(int)
    move_everything_requested = Signal(int, int)  # from harness id, to harness id
    # drop another placement of this existing instance on the current sheet
    place_instance_requested = Signal(int)   # instance_id
    # a child row (one placement of an instance) double-clicked
    navigate_to_placement = Signal(str, int, int)   # 'placement'|'node', id, sheet_id
    # instances deleted from the tree: the open sheet must drop their placements
    instances_deleted = Signal(list)   # instance ids
    # accessories (harness sheets): show one, edit one, or several were deleted
    accessory_activated = Signal(int, int)     # sheet id, accessory placement id
    accessory_edit_requested = Signal(int, int)
    accessories_deleted = Signal(list)         # placement ids
    # open Wire Properties for a wire listed in the tree
    wire_activated = Signal(int, int)        # segment_id, sheet_id (Wire Properties)
    wires_changed = Signal()                 # a wire renamed or moved into / out of a loom
    # wire double-clicked: show it on the active sheet if it is there
    wire_double_clicked = Signal(int, int, int)   # segment_id, sheet_id, connection_id

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._suppress_nav = False
        self._build_ui()

    # ── UI ────────────────────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(2, 2, 2, 2)

        # Toolbar
        toolbar = QHBoxLayout()
        sec_btn = QPushButton(theme.plus("Section"))
        self._sec_btn = sec_btn
        sec_btn.setToolTip("New Vehicle Section")
        sec_btn.clicked.connect(self._new_section)
        har_btn = QPushButton(theme.plus("Harness"))
        self._har_btn = har_btn
        har_btn.setToolTip("New Harness")
        har_btn.clicked.connect(self._new_harness)
        toolbar.addWidget(sec_btn)
        toolbar.addWidget(har_btn)
        toolbar.addStretch()
        layout.addLayout(toolbar)

        # Tree
        self._tree = _Tree()
        self._tree.wires_dropped.connect(self._on_wires_dropped)
        self._tree.items_dropped.connect(lambda ids, hid: self.move_requested.emit(ids, hid))
        self._tree.setHeaderHidden(True)
        # Several rows at once (Shift / Cmd+click): put wires in a loom, delete components.
        self._tree.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        from PySide6.QtGui import QKeySequence, QShortcut
        for key in (QKeySequence.StandardKey.Delete, QKeySequence(Qt.Key.Key_Backspace)):
            sc = QShortcut(key, self._tree)
            sc.setContext(Qt.ShortcutContext.WidgetShortcut)
            sc.activated.connect(self._delete_selected_instances)
        self._tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._tree.customContextMenuRequested.connect(self._context_menu)
        self._tree.itemClicked.connect(self._on_click)
        # Spec §26: the cross-navigation highlight lasts until the engineer
        # clicks elsewhere — any click in the tree ends it.
        self._tree.itemPressed.connect(lambda *_: self.clear_highlight())
        self._tree.itemDoubleClicked.connect(self._on_double_click)
        layout.addWidget(self._tree)

    # ── Public API ────────────────────────────────────────────────────────────

    def apply_style(self) -> None:
        """View → Appearance changed: captions, row icons and texts."""
        self._sec_btn.setText(theme.plus("Section"))
        self._har_btn.setText(theme.plus("Harness"))
        if self._tree.topLevelItemCount():
            self.reload()

    def reload(self) -> None:
        """
        Rebuild the full tree from the database, keeping what the user had
        expanded, the scroll position and the selection. On first load (empty
        tree) only the top level shows: nested entries start collapsed.
        """
        first_load = self._tree.topLevelItemCount() == 0
        expanded = set() if first_load else self._expanded_keys()
        current = None if first_load else (
            self._item_key(self._tree.currentItem()) if self._tree.currentItem() else None)
        selected = set() if first_load else {self._item_key(i) for i in self._tree.selectedItems()}
        scroll = self._tree.verticalScrollBar().value()
        self._tree.clear()

        sections  = get_all_vehicle_sections()
        harnesses = get_all_harnesses()
        known = {h.id for h in harnesses}
        self._routes = all_wire_routes()
        self._on_harness_sheet = {
            r["instance_id"]: r["harness_id"] for r in _db().fetchall(
                "SELECT instance_id, harness_id FROM harness_nodes WHERE instance_id IS NOT NULL")
        }
        self._harness_has_sheet = {
            r["harness_id"] for r in _db().fetchall(
                "SELECT harness_id FROM sheets WHERE harness_id IS NOT NULL")
        }
        self._children = get_child_placements()
        # Parts (§141) are listed under their item, nowhere else; pre-wired conductors not as wires.
        self._parts: dict[int, list[InstanceData]] = {}
        for i in get_all_instances():
            if i.parent_instance_id is not None:
                self._parts.setdefault(i.parent_instance_id, []).append(i)
        owner_of = {r["id"]: r["owner_instance_id"] for r in _db().fetchall(
            "SELECT id, owner_instance_id FROM wire_connections WHERE owner_instance_id IS NOT NULL")}
        # Pre-wired conductors go under their item's cable (§142), not with the wires.
        self._owned_rows: dict[int, list[dict]] = {}
        from app.database import cable_queries as _cabq
        owned_cables = {r["id"]: r["owner_instance_id"] for r in _db().fetchall(
            "SELECT id, owner_instance_id FROM cables WHERE owner_instance_id IS NOT NULL")}
        self._owned_cables: dict[int, list] = {}
        for c in _cabq.get_cables():
            if c.id in owned_cables:
                self._owned_cables.setdefault(owned_cables[c.id], []).append(c)
        wires_by_harness: dict[int | None, list[dict]] = {}
        for w in physical_wire_rows():
            owners = [owner_of[c] for c in w["connection_ids"] if c in owner_of]
            if owners:
                self._owned_rows.setdefault(owners[0], []).append(w)
                continue
            key = w["harness_id"] if w["harness_id"] in known else None
            wires_by_harness.setdefault(key, []).append(w)

        # ── Vehicle sections with their device instances ───────────────────
        # (busbars are listed under Infrastructure instead, §136)
        busbars: dict[int, list] = {}
        for sec in sections:
            sec_item = self._make_section_item(sec)
            self._tree.addTopLevelItem(sec_item)
            for inst in get_instances_for_section(sec.id):
                if inst.parent_instance_id is not None:
                    continue
                if inst.component_type == "busbar":
                    busbars.setdefault(sec.id, []).append(inst)
                else:
                    sec_item.addChild(self._make_instance_item(inst))

        # ── Infrastructure: busbars, by the vehicle section they are in ────
        infra_root = None
        if busbars:
            infra_root = QTreeWidgetItem([theme.tree_text("▬", "Infrastructure")])
            infra_root.setIcon(0, theme.tree_icon("section"))
            infra_root.setData(0, _ROLE_TYPE, "infrastructure")
            infra_root.setFlags(infra_root.flags() & ~Qt.ItemFlag.ItemIsSelectable)
            infra_root.setToolTip(0, "Fixed vehicle infrastructure: the busbars, by vehicle section. "
                                     "Listed in the Infrastructure BOM.")
            _bold(infra_root)
            for sec in sections:
                if sec.id not in busbars:
                    continue
                group = QTreeWidgetItem([theme.tree_text("🏗", f"{sec.name} ({len(busbars[sec.id])})")])
                group.setIcon(0, theme.tree_icon("section"))
                group.setData(0, _ROLE_TYPE, "infra_section")
                group.setData(0, _ROLE_ID, sec.id)
                group.setFlags(group.flags() & ~Qt.ItemFlag.ItemIsSelectable)
                for inst in busbars[sec.id]:
                    group.addChild(self._make_instance_item(inst))
                infra_root.addChild(group)
            self._tree.addTopLevelItem(infra_root)

        # ── Harnesses with their connector/splice instances ────────────────
        har_root = QTreeWidgetItem([theme.tree_text("🔌", "Harnesses")])
        har_root.setIcon(0, theme.tree_icon("harness"))
        har_root.setData(0, _ROLE_TYPE, "harness_root")
        har_root.setFlags(har_root.flags() & ~Qt.ItemFlag.ItemIsSelectable)
        _bold(har_root)
        for har in harnesses:
            har_item = self._make_harness_item(har)
            har_root.addChild(har_item)
            self._fill_harness(har_item, har.id, wires_by_harness.get(har.id, []))
        self._tree.addTopLevelItem(har_root)

        # ── Wires not in any harness ──────────────────────────────────────
        loose = wires_by_harness.get(None, [])
        if loose:
            loose_root = QTreeWidgetItem([theme.tree_text("〰", f"Wires not in a harness ({len(loose)})")])
            loose_root.setIcon(0, theme.tree_icon("wires"))
            loose_root.setData(0, _ROLE_TYPE, "loose_wires")
            loose_root.setFlags(loose_root.flags() & ~Qt.ItemFlag.ItemIsSelectable)
            _bold(loose_root)
            for w in loose:
                loose_root.addChild(self._make_wire_item(w))
            self._tree.addTopLevelItem(loose_root)

        # ── Unassigned ────────────────────────────────────────────────────
        unassigned = [i for i in get_instances_unassigned() if i.parent_instance_id is None]
        if unassigned:
            ua_root = self._make_unassigned_root()
            for inst in unassigned:
                ua_root.addChild(self._make_instance_item(inst))
            self._tree.addTopLevelItem(ua_root)

        # Expanding only works once items are in the tree.
        if first_load:
            har_root.setExpanded(True)          # harness names visible, their contents collapsed
            if infra_root is not None:
                infra_root.setExpanded(True)
        else:
            self._restore_layout(expanded, current, scroll, selected)

    # ── Keeping the user's layout across reloads ──────────────────────────────

    def _item_key(self, item: QTreeWidgetItem | None) -> tuple:
        """A stable identity for a row: its kind and id (and its parents'), ignoring counts."""
        import re
        key: list = []
        while item is not None:
            kind = item.data(0, _ROLE_TYPE)
            if kind == "wire":
                ident = (item.data(0, _ROLE_WIRE) or (0, 0, 0))[2]
            elif kind == "placement":
                ident = item.data(0, _ROLE_PLACEMENT)
            else:
                ident = item.data(0, _ROLE_ID)
            ident = tuple(ident) if isinstance(ident, list) else ident
            if kind in ("wire", "instance", "placement", "accessory") and not key:
                # Listed once in the tree: identified by itself, wherever it now
                # sits (e.g. a wire just moved into a loom).
                return ((kind, ident),)
            label = re.sub(r"\s*\(\d+\)\s*$", "", item.text(0)) if kind in (None, "group", "loose_wires") else ""
            key.append((kind, ident, label))
            item = item.parent()
        return tuple(key)

    def _all_rows(self) -> list[QTreeWidgetItem]:
        rows: list[QTreeWidgetItem] = []

        def recurse(item: QTreeWidgetItem) -> None:
            rows.append(item)
            for i in range(item.childCount()):
                child = item.child(i)
                if child is not None:
                    recurse(child)
        for i in range(self._tree.topLevelItemCount()):
            top = self._tree.topLevelItem(i)
            if top is not None:
                recurse(top)
        return rows

    def _expanded_keys(self) -> set[tuple]:
        return {self._item_key(r) for r in self._all_rows() if r.isExpanded()}

    def _restore_layout(self, expanded: set[tuple], current: tuple | None, scroll: int,
                        selected: set[tuple] | None = None) -> None:
        from PySide6.QtCore import QTimer
        also: list[QTreeWidgetItem] = []
        for row in self._all_rows():
            key = self._item_key(row)
            if key in expanded:
                row.setExpanded(True)
            if current is not None and key == current:
                parent = row.parent()
                while parent is not None:       # e.g. the loom a wire was just moved into
                    parent.setExpanded(True)
                    parent = parent.parent()
                self._tree.setCurrentItem(row)
            elif selected and key in selected:
                also.append(row)
        for row in also:                        # the rest of a multi-selection
            parent = row.parent()
            while parent is not None:
                parent.setExpanded(True)
                parent = parent.parent()
            row.setSelected(True)
        bar = self._tree.verticalScrollBar()
        bar.setValue(scroll)
        QTimer.singleShot(0, lambda: bar.setValue(scroll))   # once the view has laid out

    def _rows_of_type(self, kind: str) -> list[QTreeWidgetItem]:
        found: list[QTreeWidgetItem] = []

        def recurse(item: QTreeWidgetItem) -> None:
            if item.data(0, _ROLE_TYPE) == kind:
                found.append(item)
            for i in range(item.childCount()):
                recurse(item.child(i))
        for i in range(self._tree.topLevelItemCount()):
            top = self._tree.topLevelItem(i)
            if top is not None:
                recurse(top)
        return found

    def highlight_instance(self, instance_id: int, sheet_id: int | None = None) -> None:
        """
        Ctrl+click cross-navigation: scroll tree to instance and highlight it.
        With sheet_id, the placement on that sheet is highlighted when it is
        a child row (a harness sheet node, or a further logical placement).
        """
        item = self._find_instance_item(instance_id)
        if item is not None and sheet_id is not None:
            child = next((item.child(i) for i in range(item.childCount())
                          if item.child(i).data(0, _ROLE_TYPE) == "placement"
                          and item.child(i).data(0, _ROLE_PLACEMENT)[2] == sheet_id), None)
            if child is not None and not self._main_on_sheet(instance_id, sheet_id):
                item = child
        self._highlight([item] if item else [])

    @staticmethod
    def _main_on_sheet(instance_id: int, sheet_id: int) -> bool:
        """Is the instance row's own (main) placement on this sheet?"""
        from app.database.instance_queries import get_placements_for_instance
        placements = get_placements_for_instance(instance_id)
        main = next((p for p in placements if p.is_main), placements[0] if placements else None)
        return main is not None and main.sheet_id == sheet_id

    def highlight_wires(self, connection_ids: list[int]) -> int:
        """
        Ctrl+click on a harness segment: highlight the wires routed through it.
        Returns how many were found (wires without a wire type are not listed).
        """
        wanted = set(connection_ids)
        found: list[QTreeWidgetItem] = []

        def recurse(item: QTreeWidgetItem) -> None:
            if item.data(0, _ROLE_TYPE) == "wire" and set(item.data(0, _ROLE_WIRE_PARTS) or []) & wanted:
                found.append(item)
            for i in range(item.childCount()):
                recurse(item.child(i))
        for i in range(self._tree.topLevelItemCount()):
            top = self._tree.topLevelItem(i)
            if top is not None:
                recurse(top)
        self._highlight(found)
        return len(found)

    def _highlight(self, items: list[QTreeWidgetItem]) -> None:
        """Cross-navigation highlight on these items (and only these)."""
        self._clear_nav_highlight()
        self._tree.clearSelection()
        for item in items:
            parent = item.parent()
            while parent is not None:
                parent.setExpanded(True)
                parent = parent.parent()
            item.setData(0, _ROLE_STATE_FG, item.data(0, Qt.ItemDataRole.ForegroundRole))
            item.setBackground(0, _NAV_HIGHLIGHT_BG)
            item.setForeground(0, _NAV_HIGHLIGHT_FG)
        if items:
            self._tree.scrollToItem(items[0])
            if len(items) == 1:
                self._tree.setCurrentItem(items[0])

    def add_instance_to_tree(self, inst: InstanceData) -> None:
        """Add a single newly created instance without full reload."""
        item = self._make_instance_item(inst)
        parent = self._find_parent_for(inst)
        if parent is None:
            parent = self._find_unassigned_root()
            if parent is None:
                parent = self._make_unassigned_root()
                self._tree.addTopLevelItem(parent)
        parent.addChild(item)
        parent.setExpanded(True)

    # ── Item factories ────────────────────────────────────────────────────────

    def _make_section_item(self, sec: VehicleSection) -> QTreeWidgetItem:
        item = QTreeWidgetItem([theme.tree_text("🏗", sec.name)])
        item.setIcon(0, theme.tree_icon("section"))
        item.setData(0, _ROLE_TYPE, "section")
        item.setData(0, _ROLE_ID,   sec.id)
        _bold(item)
        return item

    def _make_unassigned_root(self) -> QTreeWidgetItem:
        item = QTreeWidgetItem([theme.tree_text("⚠", "Unassigned")])
        item.setIcon(0, theme.tree_icon("unassigned"))
        item.setData(0, _ROLE_TYPE, "unassigned")
        item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsSelectable)
        _bold(item)
        item.setForeground(0, _COLOR_AMBER)
        return item

    def _make_harness_item(self, har: HarnessData) -> QTreeWidgetItem:
        item = QTreeWidgetItem([theme.tree_text("🔌", har.name)])
        item.setIcon(0, theme.tree_icon("harness"))
        item.setData(0, _ROLE_TYPE, "harness")
        item.setData(0, _ROLE_ID,   har.id)
        item.setData(0, _ROLE_DROP, (None, har.id))      # wires dropped here join the harness
        _bold(item)
        return item

    def _make_instance_item(self, inst: InstanceData) -> QTreeWidgetItem:
        label = theme.tree_text(inst.icon_char, inst.tree_label)
        splice = None
        if inst.component_type == "splice":
            from app.database.splice_queries import splice_info
            splice = splice_info(inst.id)
            label += f"   [{splice.text}]"
        item = QTreeWidgetItem([label])
        # An HV connector: its icon orange (no ⚡; §107, §131); classic style has no icons, so its name.
        hv_ink = _COLOR_HV if (inst.component_type == "connector" and inst.sub_type == "hv_connector") else None
        item.setIcon(0, theme.tree_icon(theme.component_icon_kind(inst.component_type), ink=hv_ink))
        item.setData(0, _ROLE_TYPE, "instance")
        item.setData(0, _ROLE_ID,   inst.id)
        item.setToolTip(0, f"{inst.component_name}  [{inst.component_type}]\n"
                           f"State: {inst.state}\nLocation: {inst.location_description or '—'}")

        # State colour
        col = {
            STATE_NORMAL:   _COLOR_NORMAL,
            STATE_UNPLACED: _COLOR_UNPLACED,
            STATE_ORPHANED: _COLOR_ORPHANED,
        }.get(inst.state, _COLOR_NORMAL)
        if splice is not None and splice.wire_ids:
            # BOM class undeterminable (wire without type): amber; over rating: red.
            if splice.over_rating or splice.too_many_ports:
                col = _COLOR_SPLICE_OVER
            elif splice.classification == "unknown":
                col = _COLOR_AMBER
            item.setToolTip(0, item.toolTip(0) + f"\nPorts: {splice.ports}" + (
                f"\nExceeds its rating ({splice.max_total_mm2:g} mm² / {splice.max_ports} wires)."
                if splice.over_rating or splice.too_many_ports else ""))
        if col is None and hv_ink is not None and not theme.refined():
            col = _COLOR_HV
        if col is not None:
            item.setForeground(0, col)
        if inst.state == STATE_ORPHANED:
            font = item.font(0)
            font.setItalic(True)
            item.setFont(0, font)
            item.setToolTip(0, item.toolTip(0) + "\nOrphaned: all its instances were deleted — "
                                                  "place it again or delete the item.")
        # Harness sheet indicator (connectors of a harness that has a sheet):
        # green = on it, blue = placed logically but not on the harness sheet yet.
        if (inst.component_type in ("connector", "splice") and inst.harness_id is not None
                and inst.harness_id in getattr(self, "_harness_has_sheet", set())):
            on_sheet = getattr(self, "_on_harness_sheet", {}).get(inst.id) == inst.harness_id
            dot = _COLOR_ON_SHEET if on_sheet else _COLOR_OFF_SHEET
            item.setIcon(0, theme.tree_icon(theme.component_icon_kind(inst.component_type), badge=dot, ink=hv_ink)
                         if theme.refined() else _dot_icon(dot))
            item.setToolTip(0, item.toolTip(0) + (
                "\nOn the harness sheet." if on_sheet else "\nNot on the harness sheet yet."))
        # Its parts (§141): built-in connectors, cable end connectors, fitted ones, a cable assembly's ends.
        roles = {"builtin": "built-in", "cable_end": "cable end", "fitted": "fitted", "assembly_end": "",
                 "joint": "joint"}
        for part in sorted(getattr(self, "_parts", {}).get(inst.id, []), key=lambda p: p.part_slot):
            row = self._make_instance_item(part)
            what = roles.get(part.part_role, "")
            if part.part_role == "assembly_end":
                what = "End A" if part.part_slot == "X1" else "End B"
            if what:
                row.setText(0, row.text(0) + f"   ({what})")
            item.addChild(row)
        self._add_owned_cables(item, inst)
        if inst.component_type == "device":
            from app.models import device_parts as dp
            parts = dp.device_parts(inst.attributes)
            if not parts.empty:
                item.setToolTip(0, item.toolTip(0) + f"\nConfiguration {dp.configuration_text(parts)}")
            if inst.assembly_component_id:
                from app.database.component_queries import get_component
                asm = get_component(inst.assembly_component_id)
                if asm is not None:
                    item.setText(0, item.text(0) + f"   [{asm.name}]")
                    item.setToolTip(0, item.toolTip(0) + f"\nPlaced as the device assembly {asm.name}.")
        # Further placements (other logical sheets, harness sheets) as children.
        for child in getattr(self, "_children", {}).get(inst.id, []):
            where = "harness sheet" if child["kind"] == "node" else "logical sheet"
            # The row stands for the parent connector there: "X30  (HV Harness)" (design log §114).
            row = QTreeWidgetItem([theme.tree_text("↳", f"{inst.designation}  ({child['sheet_name']})")])
            row.setIcon(0, theme.tree_icon("harness_sheet" if child["kind"] == "node" else "sheet"))
            row.setData(0, _ROLE_TYPE, "placement")
            row.setData(0, _ROLE_ID, inst.id)
            row.setData(0, _ROLE_PLACEMENT, (child["kind"], child["id"], child["sheet_id"]))
            row.setToolTip(0, f"{inst.designation} placed on {child['sheet_name']} ({where}).\n"
                              "Double-click to show it there.")
            item.addChild(row)
        # Its other views on harness sheets — the pin side view … (§163).
        from app.cad.view_geometry import NAMES
        from app.database import part_views as pv
        for data, harness in pv.view_items_of_instance(inst.id):
            what = NAMES.get(data.view, data.view).lower()
            row = QTreeWidgetItem([theme.tree_text("↳", f"{inst.designation}  ({harness} {what})")])
            row.setIcon(0, theme.tree_icon("harness_sheet"))
            row.setData(0, _ROLE_TYPE, "placement")
            row.setData(0, _ROLE_ID, inst.id)
            row.setData(0, _ROLE_PLACEMENT, ("view", data.id, data.sheet_id))
            row.setToolTip(0, f"{inst.designation}'s {what} view on the harness sheet of {harness} — a picture "
                              "of it, not part of the routing.\nDouble-click to show it there.")
            item.addChild(row)
        return item

    def _add_owned_cables(self, item: QTreeWidgetItem, inst: InstanceData) -> None:
        """
        A device's attached cables / a cable assembly's cable (§142): a row each,
        "A10-W1  CABLE-2C-0.5mm²  500 mm", with its conductors under it.
        """
        from app.database import cable_queries as cabq
        from app.models import device_parts as dp
        lengths: dict[str, float] = {}
        if inst.component_type == "device":
            lengths = {c.slot: c.length_mm for c in dp.device_parts(inst.attributes).cables}
        elif inst.component_type == "cable_assembly":
            lengths = {"": dp.cable_assembly(inst.attributes).length_mm}
        rows = getattr(self, "_owned_rows", {}).get(inst.id, [])
        for cable in sorted(getattr(self, "_owned_cables", {}).get(inst.id, []), key=lambda c: c.label):
            slot = cable.label.rsplit("-", 1)[-1] if inst.component_type == "device" else ""
            length = lengths.get(slot)
            text = f"{cable.label}  {cable.type_name}" + (f"  {length:g} mm" if length else "")
            row = QTreeWidgetItem([theme.tree_text("📡", text)])
            row.setIcon(0, theme.tree_icon("wires"))
            row.setData(0, _ROLE_TYPE, "cable")
            row.setData(0, _ROLE_ID, cable.id)
            row.setFlags(row.flags() & ~Qt.ItemFlag.ItemIsSelectable)
            row.setToolTip(0, f"{cable.label}: {'the attached cable' if slot else 'the cable'} of "
                              f"{inst.designation}, pre-wired (part of its part number).")
            if cable.hv:
                row.setForeground(0, _COLOR_HV)
            item.addChild(row)
            mine = []
            for w in rows:
                no = next((n for n, ids in cable.assigned.items() if set(ids) & set(w["connection_ids"])), None)
                if no is not None:
                    mine.append((no, w))
            for no, w in sorted(mine, key=lambda r: r[0]):
                wire = self._make_wire_item(w)
                wire.setText(0, f"{cabq.conductor_label(cable, no)} · " + wire.text(0))
                row.addChild(wire)
            # Extensions of its flying leads (§145): drawn by the user, the device's wires.
            nets = {r["id"]: r["net_id"] for r in _db().fetchall(
                "SELECT id, net_id FROM wire_connections WHERE owner_instance_id = ?", (inst.id,))}
            ext_ids = {r["id"] for r in _db().fetchall(
                "SELECT id FROM wire_connections WHERE owner_instance_id = ? AND extension = 1", (inst.id,))}
            for no, ids in sorted(cable.assigned.items()):
                lead_nets = {nets.get(c) for c in ids}
                for w in rows:
                    ext = set(w["connection_ids"]) & ext_ids
                    if ext and {nets.get(c) for c in ext} & lead_nets:
                        wire = self._make_wire_item(w)
                        wire.setText(0, f"{cabq.conductor_label(cable, no)} + extension · " + wire.text(0))
                        wire.setToolTip(0, "An extension of this lead, drawn on the sheet: part of "
                                           f"{inst.designation}, not in a harness or the Wire List. "
                                           "Its length is typed in Wire Properties.")
                        row.addChild(wire)

    def _fill_harness(self, har_item: QTreeWidgetItem, harness_id: int, wires: list[dict]) -> None:
        """
        Spec §27 layout: Connectors / Splices / Wires (looms first, then
        standalone wires) / Multi-Core Cables (each with its conductors);
        anything else filed under the harness in "Other". Cable assemblies
        come with Phase 8c.
        """
        from app.database import cable_queries as cabq
        in_cable = cabq.conductor_map()
        conductors = [w for w in wires if any(cid in in_cable for cid in w["connection_ids"])]
        wires = [w for w in wires if w not in conductors]
        instances = [i for i in get_instances_for_harness(harness_id) if i.parent_instance_id is None]
        connectors = [i for i in instances if i.component_type == "connector"]
        splices = [i for i in instances if i.component_type == "splice"]
        assemblies = [i for i in instances if i.component_type == "cable_assembly"]     # §141
        others = [i for i in instances if i.component_type not in ("connector", "splice", "cable_assembly")]
        for emoji, title, kind, items in (("🔌", "Connectors", "connector", connectors),
                                          ("◆", "Splices", "splice", splices),
                                          ("🔗", "Cable Assemblies", "wires", assemblies),
                                          ("▪", "Other", "device", others)):
            if items:
                group = self._make_group_item(theme.tree_text(emoji, f"{title} ({len(items)})"), harness_id)
                group.setIcon(0, theme.tree_icon(kind))
                har_item.addChild(group)
                for inst in items:
                    group.addChild(self._make_instance_item(inst))
        looms = looms_for_harness(harness_id)
        if wires or looms:
            wires_item = self._make_group_item(theme.tree_text("〰", f"Wires ({len(wires)})"), harness_id)
            wires_item.setIcon(0, theme.tree_icon("wires"))
            wires_item.setData(0, _ROLE_DROP, (None, harness_id))
            har_item.addChild(wires_item)
            for loom_id, name in looms:
                in_loom = [w for w in wires if w["loom_id"] == loom_id]
                loom_item = QTreeWidgetItem([theme.tree_text("🔗", f"{name}  ({len(in_loom)})")])
                loom_item.setIcon(0, theme.tree_icon("loom"))
                loom_item.setData(0, _ROLE_TYPE, "loom")
                loom_item.setData(0, _ROLE_ID, loom_id)
                loom_item.setData(0, _ROLE_DROP, (loom_id, harness_id))
                loom_item.setToolTip(0, "Wire loom: wires that travel together (no BOM entry).\n"
                                        "Drag wires of this harness onto it to add them · "
                                        "Right-click: rename or delete")
                wires_item.addChild(loom_item)
                for w in in_loom:
                    loom_item.addChild(self._make_wire_item(w))
            for w in wires:
                if w["loom_id"] is None:
                    wires_item.addChild(self._make_wire_item(w))
        cables = [c for c in cabq.cables_for_harness(harness_id) if not cabq.owner_of(c.id)]
        if cables:
            group = self._make_group_item(theme.tree_text("📡", f"Multi-Core Cables ({len(cables)})"), harness_id)
            group.setIcon(0, theme.tree_icon("wires"))
            har_item.addChild(group)
            routes = getattr(self, "_routes", {})
            for cable in cables:
                length, _unknown = cabq.cable_length(cable, routes)
                used = len(cable.assigned)
                text = (f"{cable.label}  {cable.type_name}  ({used}/{len(cable.conductors)} conductors)"
                        + (f"   {length:g} mm" if length is not None else ""))
                item = QTreeWidgetItem([theme.tree_text("📡", text)])
                item.setIcon(0, theme.tree_icon("wires"))
                item.setData(0, _ROLE_TYPE, "cable")
                item.setData(0, _ROLE_ID, cable.id)
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsSelectable)
                item.setToolTip(0, f"Cable {cable.label} ({cable.type_name})"
                                   + (", HV" if cable.hv else "") + f": {used} of {len(cable.conductors)} "
                                   "conductors used. Its length is its longest conductor's.")
                if cable.hv:
                    item.setForeground(0, _COLOR_HV)
                group.addChild(item)
                rows = []
                for w in conductors:
                    found = next((in_cable[c] for c in w["connection_ids"] if c in in_cable), None)
                    if found is not None and found[0] == cable.id:
                        rows.append((found[1], w))
                for no, w in sorted(rows, key=lambda r: r[0]):
                    row = self._make_wire_item(w)
                    row.setText(0, f"{cabq.conductor_label(cable, no)} · " + row.text(0))
                    item.addChild(row)
        from app.database.accessory_queries import get_placements_for_harness
        accessories = get_placements_for_harness(harness_id)
        if accessories:
            acc_item = self._make_group_item(theme.tree_text("▭", f"Accessories ({len(accessories)})"),
                                             harness_id)
            acc_item.setIcon(0, theme.tree_icon("accessory"))
            har_item.addChild(acc_item)
            for p in accessories:
                acc_item.addChild(self._make_accessory_item(p))

    def _make_group_item(self, text: str, harness_id: int) -> QTreeWidgetItem:
        item = QTreeWidgetItem([text])
        item.setData(0, _ROLE_TYPE, "group")
        item.setData(0, _ROLE_ID, harness_id)
        item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsSelectable)
        return item

    def _make_accessory_item(self, p) -> QTreeWidgetItem:
        """One placed accessory: type and size, part, where it runs, length."""
        from app.database.accessory_queries import tree_text
        item = QTreeWidgetItem([theme.tree_text("▭", tree_text(p))])
        item.setIcon(0, theme.tree_icon("accessory"))
        item.setData(0, _ROLE_TYPE, "accessory")
        item.setData(0, _ROLE_ID, p.id)
        item.setData(0, _ROLE_SHEET, p.sheet_id)
        item.setToolTip(0, f"{p.component_name}" + (f"  ({p.part_number})" if p.part_number else "")
                           + "\nDouble-click: show it on the harness sheet · Right-click: properties, delete")
        return item

    def highlight_accessory(self, placement_id: int) -> None:
        """Ctrl/Cmd+click on an accessory on the sheet: its row."""
        item = self._search_tree(_ROLE_TYPE, "accessory", _ROLE_ID, placement_id)
        self._highlight([item] if item else [])

    def _make_wire_item(self, w: dict) -> QTreeWidgetItem:
        """Spec §27 wire entry: ID, net, cross-section, colour, length (then from → to)."""
        xs = f"{w['cross_section']:g} mm²" if w.get("cross_section") is not None else ""
        spec = "  ".join(t for t in (xs, w.get("colour", "")) if t) or w["wire_type"]
        route = getattr(self, "_routes", {}).get(w["connection"].id)
        length = route.text if route is not None and route.text else ""
        parts = [w["label"], w["net_name"] or "—", spec, length,
                 f"{w['from_label']} → {w['to_label']}"]
        label = theme.tree_text("〰", "   ".join(p for p in parts if p))
        item = QTreeWidgetItem([label])
        item.setIcon(0, theme.tree_icon("wire"))
        item.setData(0, _ROLE_TYPE, "wire")
        item.setData(0, _ROLE_WIRE, (w["segment_id"] or 0, w["sheet_id"], w["connection"].id))
        item.setData(0, _ROLE_WIRE_PARTS, list(w["connection_ids"]))
        tip = (f"{w['label']}  {w['wire_type']}\n"
               + ("Continues on another sheet through a sheet port.\n"
                  if len(w["connection_ids"]) > 1 else "")
               + "Double-click: show it · Right-click: properties, harness, loom")
        item.setData(0, _ROLE_CONFLICT, bool(w["conflict"]))
        if w["conflict"]:
            item.setForeground(0, _COLOR_CONFLICT)
            tip = (f"Its ends are in different harnesses ({', '.join(w['conflict'])}). "
                   f"One wire belongs to one harness — connect it within one harness.\n") + tip
        elif w["connection"].harness_source == "manual":
            tip = "Harness chosen by hand.\n" + tip
        item.setToolTip(0, tip)
        return item

    def _find_parent_for(self, inst: InstanceData) -> QTreeWidgetItem | None:
        """Find the tree parent item for a new instance."""
        if inst.harness_id:
            return self._find_harness_item(inst.harness_id)
        if inst.vehicle_section_id:
            return self._find_section_item(inst.vehicle_section_id)
        return None

    def _find_instance_item(self, instance_id: int) -> QTreeWidgetItem | None:
        return self._search_tree(_ROLE_TYPE, "instance", _ROLE_ID, instance_id)

    def _find_section_item(self, section_id: int) -> QTreeWidgetItem | None:
        return self._search_tree(_ROLE_TYPE, "section", _ROLE_ID, section_id)

    def _find_harness_item(self, harness_id: int) -> QTreeWidgetItem | None:
        return self._search_tree(_ROLE_TYPE, "harness", _ROLE_ID, harness_id)

    def _find_unassigned_root(self) -> QTreeWidgetItem | None:
        for i in range(self._tree.topLevelItemCount()):
            item = self._tree.topLevelItem(i)
            if item is not None and item.data(0, _ROLE_TYPE) == "unassigned":
                return item
        return None

    def _search_tree(self, type_role, type_val, id_role, id_val) -> QTreeWidgetItem | None:
        def recurse(item: QTreeWidgetItem) -> QTreeWidgetItem | None:
            if (item.data(0, type_role) == type_val and
                    item.data(0, id_role) == id_val):
                return item
            for i in range(item.childCount()):
                r = recurse(item.child(i))
                if r:
                    return r
            return None
        for i in range(self._tree.topLevelItemCount()):
            top = self._tree.topLevelItem(i)
            r = recurse(top) if top is not None else None
            if r:
                return r
        return None

    def clear_highlight(self) -> None:
        """End a Ctrl/Cmd+click highlight (clicked elsewhere)."""
        self._clear_nav_highlight()

    def clear_all(self) -> None:
        """View → Clear Highlight: no yellow highlight and no selected rows."""
        self._clear_nav_highlight()
        self._tree.clearSelection()

    def _clear_nav_highlight(self) -> None:
        """Remove cross-navigation background highlight from all items."""
        def recurse(item: QTreeWidgetItem) -> None:
            if item.data(0, Qt.ItemDataRole.BackgroundRole) is not None:
                item.setData(0, Qt.ItemDataRole.BackgroundRole, None)
                # back to the state colour, or the theme's text colour
                item.setData(0, Qt.ItemDataRole.ForegroundRole, item.data(0, _ROLE_STATE_FG))
            for i in range(item.childCount()):
                recurse(item.child(i))
        for i in range(self._tree.topLevelItemCount()):
            top = self._tree.topLevelItem(i)
            if top is not None:
                recurse(top)

    # ── User interactions ─────────────────────────────────────────────────────

    def _on_click(self, item: QTreeWidgetItem, _col: int) -> None:
        if item.data(0, _ROLE_TYPE) in ("instance", "placement"):
            chosen = list(dict.fromkeys(r.data(0, _ROLE_ID) for r in self._tree.selectedItems()
                                        if r.data(0, _ROLE_TYPE) in ("instance", "placement")))
            if len(chosen) > 1:
                self.instances_selected.emit(chosen)
                return
            iid = item.data(0, _ROLE_ID)
            self.instance_selected.emit(iid)

    def _on_double_click(self, item: QTreeWidgetItem, _col: int) -> None:
        if item.data(0, _ROLE_TYPE) == "wire":
            seg, sheet, conn = item.data(0, _ROLE_WIRE)
            if seg:
                self.wire_double_clicked.emit(seg, sheet, conn)
            return
        if item.data(0, _ROLE_TYPE) == "accessory":
            self.accessory_activated.emit(item.data(0, _ROLE_SHEET), item.data(0, _ROLE_ID))
            return
        if item.data(0, _ROLE_TYPE) == "instance":
            iid = item.data(0, _ROLE_ID)
            self.navigate_to_instance.emit(iid)
        elif item.data(0, _ROLE_TYPE) == "placement":
            self.navigate_to_placement.emit(*item.data(0, _ROLE_PLACEMENT))

    def _exec_menu(self, menu: QMenu, at) -> object:
        """Show a context menu and return the chosen action (one place, so tests can choose)."""
        return menu.exec(at)

    def _context_menu(self, pos) -> None:
        item = self._tree.itemAt(pos)
        if not item:
            return
        item_type = item.data(0, _ROLE_TYPE)
        item_id   = item.data(0, _ROLE_ID)

        menu = QMenu(self)

        selection = self._tree.selectedItems()
        if item in selection and len(selection) > 1:
            self._multi_context_menu(menu, selection, pos)
            return

        if item_type == "wire":
            self._wire_context_menu(menu, item, pos)
            return

        if item_type == "accessory":
            props = menu.addAction("Accessory Properties…")
            show = menu.addAction("Show on Harness Sheet")
            menu.addSeparator()
            delete = menu.addAction("Delete Accessory")
            action = self._exec_menu(menu, self._tree.viewport().mapToGlobal(pos))
            if action is props:
                self.accessory_edit_requested.emit(item.data(0, _ROLE_SHEET), item_id)
            elif action is show:
                self.accessory_activated.emit(item.data(0, _ROLE_SHEET), item_id)
            elif action is delete:
                self._delete_accessories([item_id])
            return

        if item_type == "harness":
            rename_har = menu.addAction("Rename Harness…")
            others = [h for h in get_all_harnesses() if h.id != item_id]
            everything = menu.addMenu("Move Everything to Harness")
            everything.setEnabled(bool(others))
            targets: dict[object, int] = {everything.addAction(h.name): h.id for h in others}
            delete_har = menu.addAction("Delete Harness")
            menu.addSeparator()
            new_loom = menu.addAction("New Wire Loom…")
            rename_wires = menu.addAction("Rename Wires…")
            from app.database import cable_queries as cabq
            rename_cables = menu.addAction("Rename Cables…")
            rename_cables.setEnabled(bool(cabq.cables_for_harness(item_id)))
            action = self._exec_menu(menu, self._tree.viewport().mapToGlobal(pos))
            if action is rename_har:
                self.harness_rename_requested.emit(item_id)
            elif action in targets:
                self.move_everything_requested.emit(item_id, targets[action])
            elif action is delete_har:
                self.harness_delete_requested.emit(item_id)
            elif action is new_loom:
                self._new_loom(item_id)
            elif action is rename_wires:
                self.rename_wires(harness_id=item_id)
            elif action is rename_cables:
                self.rename_cables(harness_id=item_id)
            return

        if item_type == "group":
            new_loom = menu.addAction("New Wire Loom…")
            menu.addSeparator()
            rename_wires = menu.addAction("Rename Wires…")
            rename_wires.setToolTip("Rename / renumber the harness's wires (not cable conductors)")
            from app.database import cable_queries as cabq
            rename_cables = menu.addAction("Rename Cables…")
            rename_cables.setEnabled(bool(cabq.cables_for_harness(item_id)))
            action = self._exec_menu(menu, self._tree.viewport().mapToGlobal(pos))
            if action is new_loom:
                self._new_loom(item_id)
            elif action is rename_wires:
                self.rename_wires(harness_id=item_id)
            elif action is rename_cables:
                self.rename_cables(harness_id=item_id)
            return

        if item_type == "cable":
            rename = menu.addAction("Rename Cable…")
            if self._exec_menu(menu, self._tree.viewport().mapToGlobal(pos)) is rename:
                self.rename_cables(cable_ids=[item_id])
            return

        if item_type == "loom":
            from PySide6.QtWidgets import QInputDialog

            from app.database import wires as wq
            rename = menu.addAction("Rename Loom…")
            delete = menu.addAction("Delete Loom (its wires stay, standalone)")
            action = self._exec_menu(menu, self._tree.viewport().mapToGlobal(pos))
            if action is rename:
                name, ok = QInputDialog.getText(self, "Rename Loom", "Loom name:")
                if ok and name.strip():
                    wq.rename_loom(item_id, name)
                    self.reload()
            elif action is delete:
                wq.delete_loom(item_id)
                self.reload()
            return

        if item_type == "instance":
            rename_act = menu.addAction("Rename…")
            place_act = menu.addAction("Place on current sheet")
            placements_act = menu.addAction("Show all instances…")
            moves = self._move_menu(menu, [item_id])
            menu.addSeparator()
            delete_act = menu.addAction("Delete item…")
            action = self._exec_menu(menu, self._tree.viewport().mapToGlobal(pos))
            if action in moves:
                self.move_requested.emit([item_id], moves[action])
            elif action == rename_act:
                self.item_rename_requested.emit(item_id)
            elif action == place_act:
                self.place_instance_requested.emit(item_id)
            elif action == placements_act:
                self._show_placements_popup(item_id)
            elif action == delete_act:
                self._tree.clearSelection()
                item.setSelected(True)
                self._delete_selected_instances()


    def _wire_context_menu(self, menu: QMenu, item: QTreeWidgetItem, pos) -> None:
        from app.database.wire_type_queries import get_wire_connection, set_wire_harness
        seg, sheet, conn_id = item.data(0, _ROLE_WIRE)
        conn = get_wire_connection(conn_id)
        if conn is None:
            return
        props = menu.addAction("Wire Properties…")
        props.setEnabled(bool(seg))
        rename = menu.addAction("Rename Wire…")
        har_menu = menu.addMenu("Harness")
        if item.data(0, _ROLE_CONFLICT):
            har_menu.setEnabled(False)
            har_menu.setTitle("Harness (ends in different harnesses)")
        choices = {}
        auto = har_menu.addAction("Automatic (from its connectors)")
        choices[auto] = "auto"
        har_menu.addSeparator()
        for har in get_all_harnesses():
            choices[har_menu.addAction(har.name)] = har.id
        har_menu.addSeparator()
        choices[har_menu.addAction("Not in a harness")] = None
        for act, val in choices.items():
            act.setCheckable(True)
            current = "auto" if conn.harness_source == "auto" else conn.harness_id
            act.setChecked(val == current)
        parts = item.data(0, _ROLE_WIRE_PARTS) or [conn_id]
        loom_choices = self._loom_menu(menu, parts)
        action = self._exec_menu(menu, self._tree.viewport().mapToGlobal(pos))
        if action is props:
            self.wire_activated.emit(seg, sheet)
        elif action is rename:
            self.rename_wire(conn_id)
        elif action in choices:
            for part in parts:                  # all parts of a port-joined wire
                set_wire_harness(part, choices[action])
            self.reload()
        elif action in loom_choices:
            self._assign_loom(parts, loom_choices[action])

    def _multi_context_menu(self, menu: QMenu, rows: list[QTreeWidgetItem], pos) -> None:
        """Several rows selected: harness / loom for wires, delete for components."""
        at = self._tree.viewport().mapToGlobal(pos)
        kinds = {r.data(0, _ROLE_TYPE) for r in rows}
        if kinds == {"wire"}:
            from app.database import wires as wq
            from app.database.wire_type_queries import set_wire_harness
            groups = [r.data(0, _ROLE_WIRE_PARTS) or [r.data(0, _ROLE_WIRE)[2]] for r in rows]
            n = len(groups)
            head = menu.addAction(f"{n} wires selected")
            head.setEnabled(False)
            har_menu = menu.addMenu(f"Harness (all {n})")
            choices: dict = {har_menu.addAction("Automatic (from their connectors)"): "auto"}
            har_menu.addSeparator()
            for har in get_all_harnesses():
                choices[har_menu.addAction(har.name)] = har.id
            har_menu.addSeparator()
            choices[har_menu.addAction("Not in a harness")] = None
            harnesses = {wq.group_harness(wq.physical_wire_of(g[0])) for g in groups}
            loom_choices: dict = {}
            if len(harnesses) == 1 and None not in harnesses:
                loom_choices = self._loom_menu(menu, groups[0], title=f"Loom (all {n})",
                                               mark_current=False)
            else:
                sub = menu.addMenu("Loom")
                sub.setEnabled(False)
                sub.setTitle("Loom (the wires must all be in one harness)")
            menu.addSeparator()
            rename = menu.addAction(f"Rename {n} Wires…")
            action = self._exec_menu(menu, at)
            if action in choices:
                for g in groups:
                    for part in g:
                        set_wire_harness(part, choices[action])
                self.reload()
            elif action in loom_choices:
                self._assign_loom([p for g in groups for p in g], loom_choices[action], groups=groups)
            elif action is rename:
                self.rename_wires(connection_ids=[g[0] for g in groups])
            return
        if kinds == {"accessory"}:
            delete = menu.addAction(f"Delete {len(rows)} Accessories")
            if self._exec_menu(menu, at) is delete:
                self._delete_accessories([r.data(0, _ROLE_ID) for r in rows])
            return
        if kinds == {"instance"}:
            ids = [r.data(0, _ROLE_ID) for r in rows]
            moves = self._move_menu(menu, ids)
            menu.addSeparator()
            delete = menu.addAction(f"Delete {len(rows)} items…")
            chosen = self._exec_menu(menu, at)
            if chosen in moves:
                self.move_requested.emit(ids, moves[chosen])
            elif chosen is delete:
                self._delete_selected_instances()
            return
        note = menu.addAction("Select only wires, only items or only accessories, to act on several")
        note.setEnabled(False)
        self._exec_menu(menu, at)

    def _move_menu(self, menu: QMenu, instance_ids: list[int]) -> dict:
        """A 'Move to Harness' submenu (§134): {action: harness id}, without a harness all the items are in."""
        from app.database.connection import db
        marks = ",".join("?" * len(instance_ids))
        here = {r["harness_id"] for r in db.fetchall(
            f"SELECT harness_id FROM component_instances WHERE id IN ({marks})", tuple(instance_ids))}
        sub = menu.addMenu("Move to Harness")
        out: dict = {sub.addAction(h.name): h.id for h in get_all_harnesses() if here != {h.id}}
        if here - {None}:                  # some are in a harness: they can be taken out (§176, 12a)
            if out:
                sub.addSeparator()
            out[sub.addAction("(no harness)")] = None
        sub.setEnabled(bool(out))
        return out

    def _delete_accessories(self, ids: list[int]) -> None:
        from app.database.accessory_queries import delete_placement
        for pid in ids:
            delete_placement(pid)
        self.reload()
        self.accessories_deleted.emit(ids)

    def _delete_selected_instances(self) -> None:
        """Delete every selected component instance (with all its placements), after asking."""
        rows = [r for r in self._tree.selectedItems() if r.data(0, _ROLE_TYPE) == "instance"]
        if not rows:
            acc = [r.data(0, _ROLE_ID) for r in self._tree.selectedItems()
                   if r.data(0, _ROLE_TYPE) == "accessory"]
            if acc:
                self._delete_accessories(acc)
            return
        ids = [r.data(0, _ROLE_ID) for r in rows]
        names = [_row_name(r) for r in rows]
        listed = ", ".join(names[:8]) + (f" and {len(names) - 8} more" if len(names) > 8 else "")
        what = "this item and ALL its" if len(ids) == 1 else f"these {len(ids)} items and ALL their"
        reply = QMessageBox.question(
            self, "Delete Items",
            f"Delete {what} instances?\n{listed}\n\nEdit → Undo brings {'it' if len(ids) == 1 else 'them'} back.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        for iid in ids:
            delete_instance(iid)
        self.reload()
        self.instances_deleted.emit(ids)

    def rename_wire(self, connection_id: int, name: str | None = None) -> bool:
        """Give a wire its own ID (empty: back to W001 …); `name` given skips the dialog."""
        from PySide6.QtWidgets import QInputDialog, QMessageBox
        from app.database.wires import automatic_label, ensure_wire_numbers, set_wire_name, wire_label
        number = ensure_wire_numbers().get(connection_id)
        if name is None:
            name, ok = QInputDialog.getText(
                self, "Rename Wire", f"Wire ID (empty: {automatic_label(number)}):", text=wire_label(number))
            if not ok:
                return False
        try:
            set_wire_name(connection_id, name)
        except ValueError as exc:
            QMessageBox.warning(self, "Rename Wire", str(exc))
            return False
        self.reload()
        self.wires_changed.emit()
        return True

    def _exec_rename(self, dialog) -> bool:
        """Show the Rename dialog (one place, so tests can drive it)."""
        return bool(dialog.exec())

    def rename_wires(self, harness_id: int | None = None, connection_ids: list[int] | None = None) -> bool:
        """Rename / renumber wires: a harness's (not its cable conductors), or the selected ones."""
        from app.windows.dialogs.rename_ids_dialog import WIRES, RenameIdsDialog, wire_items
        items = wire_items(harness_id, connection_ids)
        if not items:
            return False
        if connection_ids is not None:
            title = f"Rename {len(items)} Wire{'s' if len(items) != 1 else ''}"
        else:
            har = next((h for h in get_all_harnesses() if h.id == harness_id), None)
            title = f"Rename Wires — {har.name if har else 'harness'}"
        dialog = RenameIdsDialog(WIRES, items, title, self, chosen=connection_ids is not None)
        if not self._exec_rename(dialog):
            return False
        self.reload()
        self.wires_changed.emit()
        return True

    def rename_cables(self, harness_id: int | None = None, cable_ids: list[int] | None = None) -> bool:
        from app.windows.dialogs.rename_ids_dialog import CABLES, RenameIdsDialog, cable_items
        items = cable_items(harness_id, cable_ids)
        if not items:
            return False
        har = next((h for h in get_all_harnesses() if h.id == harness_id), None) if harness_id else None
        title = f"Rename Cables — {har.name}" if har else "Rename Cable"
        if not self._exec_rename(RenameIdsDialog(CABLES, items, title, self, chosen=cable_ids is not None)):
            return False
        self.reload()
        self.wires_changed.emit()
        return True

    def _on_wires_dropped(self, groups: list, loom_id, harness_id=None) -> None:
        """
        Wire rows dropped on a loom, on a harness's Wires group (out of their
        loom) or on a harness. A wire in no harness joins that harness — unless
        its ends are on connectors of two different harnesses (one wire, one
        harness): those are listed with the reason, and stay.
        """
        from app.database import wires as wq
        from app.database import wire_type_queries as wtq
        refused: list[str] = []
        for parts in groups:
            group = wq.physical_wire_of(parts[0]) or [wtq.get_wire_connection(p) for p in parts]
            group = [c for c in group if c is not None]
            if harness_id is not None and wq.group_harness(group) != harness_id:
                found = {h for c in group for h in wtq.auto_harness(c)[1]}
                if len(found) > 1 or (found and harness_id not in found):
                    refused.append(self._why_not_in(group, found))
                    continue
                for c in group:
                    wtq.set_wire_harness(c.id, harness_id)
            wq.set_wire_loom([c.id for c in group] or parts, loom_id)
        self.reload()
        self.wires_changed.emit()
        if refused:
            self._tell("Wire not moved", "\n\n".join(refused))

    def _tell(self, title: str, text: str) -> None:
        """An information box (one place, so tests can read it)."""
        from PySide6.QtWidgets import QMessageBox
        QMessageBox.information(self, title, text)

    @staticmethod
    def _why_not_in(group: list, found: set) -> str:
        from app.database import wires as wq
        from app.database.connection import db
        number = wq.ensure_wire_numbers().get(group[0].id)
        names = {r["id"]: r["name"] for r in db.fetchall("SELECT id, name FROM harnesses")}
        ends = []
        for inst, _pin in wq.pin_ends(group):
            row = db.fetchone("SELECT designation, harness_id FROM component_instances WHERE id = ?", (inst,))
            if row and row["harness_id"] is not None:
                ends.append(f"{row['designation']} ({names.get(row['harness_id'], '?')})")
        parts = " — it continues through a sheet port" if len(group) > 1 else ""
        if len(found) == 1:
            home = names.get(next(iter(found)), "?")
            return (f"{wq.wire_label(number)}: its connector{'s are' if len(ends) > 1 else ' is'} in {home} — "
                    f"a wire is in the harness of its connectors. Drop it on {home}, or change the "
                    "connector's harness (Properties → Assigned to).")
        return (f"{wq.wire_label(number)}: its ends are on connectors of different harnesses: "
                f"{', '.join(ends) or ', '.join(names.get(h, '?') for h in found)}{parts}. "
                "One wire belongs to one harness. Put both connectors in the same harness "
                "(Properties → Assigned to), or join the harnesses through a pair of inline connectors.")

    def _assign_loom(self, parts: list[int], choice, groups: list[list[int]] | None = None) -> None:
        from app.database import wires as wq
        if choice == "new":
            hid = wq.group_harness(wq.physical_wire_of(parts[0]))
            if hid is None:
                return
            choice = self._new_loom(hid, reload=False)
            if choice is None:
                return
        for g in groups or [parts]:       # one physical wire at a time
            wq.set_wire_loom(g, choice)
        self.reload()

    def _loom_menu(self, menu: QMenu, parts: list[int], title: str = "Loom",
                   mark_current: bool = True) -> dict:
        """'Loom ▸' for a wire in a harness: its harness's looms, none, or a new one."""
        from app.database.wires import group_harness, loom_memberships, physical_wire_of
        hid = group_harness(physical_wire_of(parts[0])) if parts else None
        sub = menu.addMenu(title)
        if hid is None:
            sub.setEnabled(False)
            sub.setTitle("Loom (the wire is in no harness)")
            return {}
        members = loom_memberships()
        current = next((members[p] for p in parts if p in members), None)
        choices: dict = {}
        for loom_id, name in looms_for_harness(hid):
            act = sub.addAction(name)
            act.setCheckable(mark_current)
            act.setChecked(mark_current and loom_id == current)
            choices[act] = loom_id
        sub.addSeparator()
        none = sub.addAction("Not in a loom (standalone)")
        none.setCheckable(mark_current)
        none.setChecked(mark_current and current is None)
        choices[none] = None
        choices[sub.addAction("New Loom…")] = "new"
        return choices

    def _new_loom(self, harness_id: int, reload: bool = True) -> int | None:
        from PySide6.QtWidgets import QInputDialog

        from app.database.wires import create_loom
        name, ok = QInputDialog.getText(self, "New Wire Loom",
                                        "Loom name (wires that travel together):")
        if not ok or not name.strip():
            return None
        loom_id = create_loom(harness_id, name)
        if reload:
            self.reload()
        return loom_id

    def _show_placements_popup(self, instance_id: int) -> None:
        sheet_ids = placement_sheet_ids(instance_id)
        from app.models.project import project
        sheets = {s["id"]: s["name"] for s in project.get_sheets()}

        if not sheet_ids:
            QMessageBox.information(self, "Instances", "No instances on any sheet.")
            return

        lines = [sheets.get(sid, f"Sheet {sid}") for sid in sheet_ids]
        QMessageBox.information(
            self, "Instances",
            "This item is placed on:\n\n" + "\n".join(f"• {l}" for l in lines)
        )

    # ── Toolbar buttons ───────────────────────────────────────────────────────

    def _new_section(self) -> None:
        from app.windows.dialogs.section_harness_dialog import VehicleSectionDialog
        dlg = VehicleSectionDialog(self)
        if dlg.exec() == VehicleSectionDialog.DialogCode.Accepted:
            sec = dlg.create_and_get()
            if sec:
                item = self._make_section_item(sec)
                # Insert before the Harnesses root
                self._tree.insertTopLevelItem(
                    max(0, self._tree.topLevelItemCount() - 2), item
                )

    def _new_harness(self) -> None:
        from app.windows.dialogs.section_harness_dialog import HarnessDialog
        dlg = HarnessDialog(self)
        if dlg.exec() == HarnessDialog.DialogCode.Accepted:
            har = dlg.create_and_get()
            if har:
                self.reload()  # simplest — harness root needs update


# ── Helper ────────────────────────────────────────────────────────────────────

def _row_name(item: QTreeWidgetItem) -> str:
    """The designation at the start of an instance row (after a classic emoji)."""
    text = item.text(0)
    if not theme.refined():
        text = text.split("  ", 1)[-1]
    return text.split("  ", 1)[0].strip()


def _db():
    from app.database.connection import db
    return db


def _dot_icon(color: QColor):
    from PySide6.QtGui import QIcon, QPainter, QPixmap
    pm = QPixmap(10, 10)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setBrush(color)
    p.setPen(Qt.PenStyle.NoPen)
    p.drawEllipse(1, 1, 8, 8)
    p.end()
    return QIcon(pm)


def _bold(item: QTreeWidgetItem) -> None:
    font = item.font(0)
    font.setBold(True)
    item.setFont(0, font)
