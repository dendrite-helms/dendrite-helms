# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — Terminal Group Panel.
Third tab of the Database Editor — lists and manages terminal groups.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView, QHBoxLayout, QLabel, QListWidget,
    QListWidgetItem, QMenu, QMessageBox, QPushButton,
    QScrollArea, QVBoxLayout, QWidget, QFormLayout, QGroupBox,
)

from app.utils import theme
from app.database.component_queries import (
    delete_terminal_group, get_all_terminal_groups,
)
from app.models.component import TerminalGroup


class TerminalGroupPanel(QWidget):
    """
    Tab panel for creating, viewing, and editing terminal groups.
    Left: list of all groups.  Right: detail of selected group.
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._build_ui()
        self.reload()

    # ── UI ────────────────────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        layout = QHBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)

        # ── Left: list ────────────────────────────────────────────────────────
        left = QVBoxLayout()

        add_btn = QPushButton(theme.plus("New Terminal Group…"))
        add_btn.clicked.connect(self._new_group)
        left.addWidget(add_btn)

        self._list = QListWidget()
        self._list.setAlternatingRowColors(True)
        self._list.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self._list.currentItemChanged.connect(self._on_selection)
        self._list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._list.customContextMenuRequested.connect(self._context_menu)
        left.addWidget(self._list)

        left_widget = QWidget()
        left_widget.setLayout(left)
        left_widget.setMaximumWidth(280)
        layout.addWidget(left_widget)

        # ── Right: detail ─────────────────────────────────────────────────────
        self._detail_stack_outer = QWidget()
        right = QVBoxLayout(self._detail_stack_outer)

        self._detail_empty = QLabel(
            "Select a terminal group to view its details."
        )
        self._detail_empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._detail_empty.setStyleSheet("color: grey; font-style: italic;")

        self._detail_content = self._build_detail_widget()
        self._detail_content.setVisible(False)

        right.addWidget(self._detail_empty)
        right.addWidget(self._detail_content)

        layout.addWidget(self._detail_stack_outer, 1)

    def _build_detail_widget(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(0, 0, 0, 0)

        # Header
        hdr = QHBoxLayout()
        self._detail_name  = QLabel()
        self._detail_name.setStyleSheet("font-size: 14px; font-weight: bold;")
        edit_btn = QPushButton("Edit…")
        edit_btn.clicked.connect(self._edit_current)
        hdr.addWidget(self._detail_name, 1)
        hdr.addWidget(edit_btn)
        layout.addLayout(hdr)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        inner = QWidget()
        inner_layout = QVBoxLayout(inner)

        # Basic info
        info_box = QGroupBox("Group Information")
        self._info_form = QFormLayout(info_box)
        self._info_form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        inner_layout.addWidget(info_box)

        # Entries
        entry_box = QGroupBox("Terminal Entries")
        entry_layout = QVBoxLayout(entry_box)
        self._entry_label = QLabel()
        self._entry_label.setWordWrap(True)
        self._entry_label.setStyleSheet("font-family: monospace;")
        entry_layout.addWidget(self._entry_label)
        inner_layout.addWidget(entry_box)

        # Seals
        seal_box = QGroupBox("Seals")
        seal_layout = QVBoxLayout(seal_box)
        self._seal_label = QLabel()
        self._seal_label.setWordWrap(True)
        self._seal_label.setStyleSheet("font-family: monospace;")
        seal_layout.addWidget(self._seal_label)
        inner_layout.addWidget(seal_box)

        inner_layout.addStretch()
        scroll.setWidget(inner)
        layout.addWidget(scroll)
        return w

    # ── Load / Refresh ────────────────────────────────────────────────────────

    def reload(self) -> None:
        self._list.clear()
        groups = get_all_terminal_groups()
        for g in groups:
            self._add_list_item(g)
        self._show_empty()

    def _add_list_item(self, g: TerminalGroup) -> QListWidgetItem:
        item = QListWidgetItem(g.name)
        item.setData(Qt.ItemDataRole.UserRole, g.id)
        item.setToolTip(g.description or g.name)
        self._list.addItem(item)
        return item

    # ── Selection ─────────────────────────────────────────────────────────────

    def _on_selection(self, item: QListWidgetItem | None, _prev=None) -> None:
        if not item:
            self._show_empty()
            return
        gid = item.data(Qt.ItemDataRole.UserRole)
        self._show_group(gid)

    def _show_group(self, group_id: int) -> None:
        from app.database.component_queries import get_terminal_group
        g = get_terminal_group(group_id)
        if not g:
            self._show_empty()
            return

        self._detail_name.setText(g.name)

        # Info form
        form = self._info_form
        while form.rowCount():
            form.removeRow(0)
        def row(lbl: str, val: str) -> None:
            if val:
                form.addRow(f"<b>{lbl}:</b>", QLabel(val))
        row("Description",    g.description)
        row("Family ref",     g.connector_family_ref)
        row("Cavity plug P/N", g.cavity_plug_part_num)

        # Entries
        if g.entries:
            lines = []
            for e in g.entries:
                lines.append(
                    f"  {e.terminal_name or f'ID {e.terminal_component_id}'}  "
                    f"{e.min_cross_section_mm2}–{e.max_cross_section_mm2} mm²"
                )
            self._entry_label.setText("\n".join(lines))
        else:
            self._entry_label.setText("  No entries defined.")

        # Seals
        if g.seals:
            lines = []
            for s in g.seals:
                lines.append(
                    f"  ⌀ {s.min_wire_diameter_mm}–{s.max_wire_diameter_mm} mm  →  {s.seal_part_number}"
                )
            self._seal_label.setText("\n".join(lines))
        else:
            self._seal_label.setText("  No seals defined.")

        self._detail_empty.setVisible(False)
        self._detail_content.setVisible(True)

    def _show_empty(self) -> None:
        self._detail_empty.setVisible(True)
        self._detail_content.setVisible(False)

    # ── Actions ───────────────────────────────────────────────────────────────

    def _new_group(self) -> None:
        from app.windows.dialogs.terminal_group_dialog import TerminalGroupDialog
        dlg = TerminalGroupDialog(self)
        if dlg.exec() == TerminalGroupDialog.DialogCode.Accepted:
            self._add_list_item(dlg.group)
            # Select the new group
            for i in range(self._list.count()):
                item = self._list.item(i)
                if item and item.data(Qt.ItemDataRole.UserRole) == dlg.group.id:
                    self._list.setCurrentItem(item)
                    break
            self._show_group(dlg.group.id)

    def _edit_current(self) -> None:
        item = self._list.currentItem()
        if not item:
            return
        gid = item.data(Qt.ItemDataRole.UserRole)
        from app.database.component_queries import get_terminal_group
        from app.windows.dialogs.terminal_group_dialog import TerminalGroupDialog
        g = get_terminal_group(gid)
        if not g:
            return
        dlg = TerminalGroupDialog(self, group=g)
        if dlg.exec() == TerminalGroupDialog.DialogCode.Accepted:
            item.setText(dlg.group.name)
            self._show_group(dlg.group.id)

    def _context_menu(self, pos) -> None:
        item = self._list.itemAt(pos)
        if not item:
            return
        gid = item.data(Qt.ItemDataRole.UserRole)
        menu = QMenu(self)
        edit_act   = menu.addAction("Edit…")
        menu.addSeparator()
        delete_act = menu.addAction("Delete…")

        action = menu.exec(self._list.viewport().mapToGlobal(pos))
        if action == edit_act:
            self._list.setCurrentItem(item)
            self._edit_current()
        elif action == delete_act:
            reply = QMessageBox.question(
                self, "Delete Terminal Group",
                f"Delete '{item.text()}'?\n\nEdit → Undo brings it back.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
            )
            if reply == QMessageBox.StandardButton.Yes:
                delete_terminal_group(gid)
                row = self._list.row(item)
                self._list.takeItem(row)
                self._show_empty()
