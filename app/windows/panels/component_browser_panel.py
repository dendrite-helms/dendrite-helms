# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — Component Browser Panel.
Left-side tree in the Database Editor, organized by component type.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView, QLineEdit,
    QMenu, QMessageBox, QPushButton, QTreeWidget,
    QTreeWidgetItem, QVBoxLayout, QWidget,
)

from app.utils import theme
from app.database.component_queries import delete_refusal, delete_component, get_all_components
from app.models.component import (
    BROWSER_TYPES, CTYPE_TERMINAL, LIBRARY_TYPES, Component,
    label_for,
)



class ComponentBrowserPanel(QWidget):
    """
    Left panel of the Database Editor.
    Organises components by type in a collapsible tree.
    Double-click or single-click → emits component_selected.
    """

    component_selected   = Signal(int)   # component_id
    component_add        = Signal(str, object)  # component_type, sub_type | None
    component_deleted    = Signal(int)
    place_requested      = Signal(int)   # component_id — user clicked Place on Sheet

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumWidth(220)
        self._category_items: dict[tuple, QTreeWidgetItem] = {}
        self._group_items: dict[tuple, QTreeWidgetItem] = {}
        self._opened: set[tuple] = set()      # the groups the user opened (collapsed by default)
        self._building = False
        self._build_ui()

    # ── UI ────────────────────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(2, 2, 2, 2)

        # Search
        self._search = QLineEdit()
        self._search.setPlaceholderText("Search components…")
        self._search.textChanged.connect(self._filter)
        layout.addWidget(self._search)

        # Tree
        self._tree = QTreeWidget()
        self._tree.setHeaderHidden(True)
        self._tree.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self._tree.itemClicked.connect(self._on_click)
        self._tree.itemDoubleClicked.connect(self._on_double_click)
        self._tree.itemExpanded.connect(lambda it: self._remember(it, True))
        self._tree.itemCollapsed.connect(lambda it: self._remember(it, False))
        self._tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._tree.customContextMenuRequested.connect(self._context_menu)
        layout.addWidget(self._tree)

        # Bottom buttons
        add_btn = QPushButton(theme.plus("New Component…"))
        add_btn.clicked.connect(lambda: self.component_add.emit("", None))
        layout.addWidget(add_btn)

        self._place_btn = QPushButton("▼ Place on Sheet")
        self._place_btn.setToolTip("Place selected component on the active sheet  (keyboard: I)")
        self._place_btn.clicked.connect(self._place_selected)
        self._place_btn.setEnabled(False)
        layout.addWidget(self._place_btn)

        self._build_categories()

    def _build_categories(self) -> None:
        """Create category header rows for every Phase 2 type."""
        self._tree.clear()
        self._category_items.clear()

        # Group terminals under one parent
        terminal_parent = QTreeWidgetItem([theme.tree_text("⊕", "Terminals")])
        terminal_parent.setIcon(0, theme.tree_icon("terminal"))
        terminal_parent.setFlags(terminal_parent.flags() & ~Qt.ItemFlag.ItemIsSelectable)
        font = terminal_parent.font(0)
        font.setBold(True)
        terminal_parent.setFont(0, font)

        # Harness accessories under one parent too
        accessory_parent = QTreeWidgetItem([theme.tree_text("▭", "Harness Accessories")])
        accessory_parent.setIcon(0, theme.tree_icon("accessory"))
        accessory_parent.setFlags(accessory_parent.flags() & ~Qt.ItemFlag.ItemIsSelectable)
        accessory_parent.setFont(0, font)

        for ct in BROWSER_TYPES:
            ctype = ct["type"]
            sub   = ct["sub_type"]
            label = theme.tree_text(ct['icon'], ct['label'])

            if ctype == CTYPE_TERMINAL:
                item = QTreeWidgetItem(terminal_parent, [label])
                item.setIcon(0, theme.tree_icon("terminal"))
            elif ctype == "accessory":
                item = QTreeWidgetItem(accessory_parent, [label])
                item.setIcon(0, theme.tree_icon("accessory"))
            else:
                item = QTreeWidgetItem(self._tree, [label])
                item.setIcon(0, theme.tree_icon(theme.component_icon_kind(ct["type"])))

            item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsSelectable)
            font = item.font(0)
            font.setBold(True)
            item.setFont(0, font)
            item.setData(0, Qt.ItemDataRole.UserRole, ("_cat", ctype, sub))

            self._category_items[(ctype, sub)] = item

        self._tree.addTopLevelItem(terminal_parent)
        self._tree.addTopLevelItem(accessory_parent)
        # Collapsed by default (user, 2026-11-24); the groups the user opened open again.
        self._group_items = {("_group", "terminals"): terminal_parent, ("_group", "accessories"): accessory_parent,
                             **self._category_items}
        for key, item in self._group_items.items():
            item.setExpanded(key in self._opened)

    # ── Public API ────────────────────────────────────────────────────────────

    def reload(self) -> None:
        """Reload all components from the database (groups collapsed, but those the user opened)."""
        self._building = True
        self._build_categories()
        components = get_all_components()
        for comp in components:
            self._add_component_item(comp)
        for key, item in self._group_items.items():
            item.setExpanded(key in self._opened)
        self._building = False
        self._apply_filter(self._search.text())

    def _remember(self, item, opened: bool) -> None:
        """A group opened or closed by the user (not by a search or a rebuild): kept for the next rebuild."""
        if getattr(self, "_building", False) or self._search.text().strip():
            return
        key = next((k for k, v in getattr(self, "_group_items", {}).items() if v is item), None)
        if key is not None:
            (self._opened.add if opened else self._opened.discard)(key)

    def add_component(self, comp: Component) -> None:
        """Add a single newly created component to the correct category."""
        self._add_component_item(comp)
        cat = self._category_items.get((comp.component_type, comp.sub_type))
        if cat:
            self._open_to(cat)

    def _open_to(self, cat) -> None:
        """Open a group (and the Terminals / Accessories group above it) so its row is seen."""
        parent = cat.parent()
        if parent is not None:
            parent.setExpanded(True)
        cat.setExpanded(True)

    def refresh_component(self, comp: Component) -> None:
        """Update the display name of an existing component in the tree."""
        for cat in self._category_items.values():
            for i in range(cat.childCount()):
                child = cat.child(i)
                if child and child.data(0, Qt.ItemDataRole.UserRole) == comp.id:
                    child.setText(0, comp.display_name)
                    return

    def remove_component(self, component_id: int) -> None:
        """Remove a component row from the tree."""
        for cat in self._category_items.values():
            for i in range(cat.childCount()):
                child = cat.child(i)
                if child and child.data(0, Qt.ItemDataRole.UserRole) == component_id:
                    cat.removeChild(child)
                    return

    def select_component(self, component_id: int) -> None:
        for cat in self._category_items.values():
            for i in range(cat.childCount()):
                child = cat.child(i)
                if child and child.data(0, Qt.ItemDataRole.UserRole) == component_id:
                    self._open_to(cat)
                    self._tree.setCurrentItem(child)
                    return

    # ── Private ───────────────────────────────────────────────────────────────

    def _add_component_item(self, comp: Component) -> QTreeWidgetItem | None:
        cat = self._category_items.get((comp.component_type, comp.sub_type))
        if cat is None:
            return None
        text = comp.display_name + (f"  · {comp.internal_part_number}" if comp.internal_part_number else "")
        item = QTreeWidgetItem(cat, [text])
        item.setData(0, Qt.ItemDataRole.UserRole, comp.id)
        item.setToolTip(
            0,
            f"Type:  {comp.label}\n"
            f"P/N:   {comp.part_number or '—'}\n"
            f"Internal P/N:   {comp.internal_part_number or '—'}\n"
            f"Mfr:   {comp.manufacturer or '—'}\n"
            f"{comp.description or ''}"
        )
        return item

    def _on_click(self, item: QTreeWidgetItem, _col: int) -> None:
        cid = item.data(0, Qt.ItemDataRole.UserRole)
        if isinstance(cid, int):
            self.component_selected.emit(cid)
            self._place_btn.setEnabled(True)
        else:
            self._place_btn.setEnabled(False)

    def _on_double_click(self, item: QTreeWidgetItem, _col: int) -> None:
        self._on_click(item, 0)

    def _context_menu(self, pos) -> None:
        item = self._tree.itemAt(pos)
        if not item:
            return
        cid = item.data(0, Qt.ItemDataRole.UserRole)

        menu = QMenu(self)

        # Category items have tuple data — offer "add to this category"
        if isinstance(cid, tuple) and cid[0] == "_cat":
            _, ctype, sub = cid
            if any(ct["type"] == ctype and ct["sub_type"] == sub
                   for ct in LIBRARY_TYPES):
                add_act = menu.addAction(f"New {label_for(ctype, sub)}…")
                action = menu.exec(self._tree.viewport().mapToGlobal(pos))
                if action == add_act:
                    self.component_add.emit(ctype, sub)
            return

        if not isinstance(cid, int):
            return

        edit_act   = menu.addAction("Edit…")
        pins_act   = menu.addAction("Edit Pin Table…")
        menu.addSeparator()
        delete_act = menu.addAction("Delete…")

        action = menu.exec(self._tree.viewport().mapToGlobal(pos))
        if action == edit_act:
            self.component_selected.emit(cid)
        elif action == pins_act:
            self.component_selected.emit(cid)
        elif action == delete_act:
            refusal = delete_refusal(cid)         # said first, not after "are you sure?" (§144)
            if refusal:
                QMessageBox.warning(self, "Delete Component", f"'{item.text(0)}' cannot be deleted: {refusal}")
                return
            reply = QMessageBox.question(
                self, "Delete Component",
                f"Delete '{item.text(0)}'?\n\nEdit → Undo brings it back.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
            )
            if reply == QMessageBox.StandardButton.Yes:
                delete_component(cid)
                idx = item.parent().indexOfChild(item)
                item.parent().takeChild(idx)
                self.component_deleted.emit(cid)

    def _place_selected(self) -> None:
        selected = self._tree.selectedItems()
        if not selected:
            return
        cid = selected[0].data(0, Qt.ItemDataRole.UserRole)
        if isinstance(cid, int):
            self.place_requested.emit(cid)

    def _filter(self, text: str) -> None:
        self._apply_filter(text)

    def _apply_filter(self, text: str) -> None:
        text = text.lower().strip()
        for cat in self._category_items.values():
            visible_children = 0
            for i in range(cat.childCount()):
                child = cat.child(i)
                if not child:
                    continue
                match = not text or text in child.text(0).lower() or text in child.toolTip(0).lower()
                child.setHidden(not match)
                if match:
                    visible_children += 1
            cat.setHidden(visible_children == 0 and bool(text))
            if text and visible_children:              # a search opens the groups that have matches
                self._open_to(cat)
        if not text:                                   # cleared: back to the groups the user had open
            for key, item in getattr(self, "_group_items", {}).items():
                item.setExpanded(key in self._opened)
