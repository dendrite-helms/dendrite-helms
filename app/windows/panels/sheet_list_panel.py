# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — Sheet list panel.
Shows all sheets in the project, in the user's own collapsible folders
(sheet_folder_queries). Click a sheet to open it (in a tab; open sheets are marked •, the active one
also bold). Shift/Cmd+click selects
several (without opening them); drag them, or right-click → Move to Folder,
to move them all. Drag sheets and folders to reorder them or move them into
another folder. Right-click: new folder, rename, move to folder, delete. New
sheets go into the selected folder. Each sheet shows its number before its
name (§120); right-click → Sheet Number… or Renumber Sheets….
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView, QHBoxLayout, QInputDialog,
    QMenu, QMessageBox, QPushButton,
    QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)

from app.database import sheet_folder_queries as sfq
from app.utils import theme
from app.utils.constants import SHEET_TYPE_LOGICAL

# Sheet type icons (text-based for now — Phase 9 will add real icons)
_ICON_LOGICAL = "≡"
_ICON_HARNESS = "〰"
_ICON_FOLDER = "📁"

_ROLE_SHEET = Qt.ItemDataRole.UserRole          # sheet id, on sheet rows
_ROLE_FOLDER = Qt.ItemDataRole.UserRole + 1     # folder id, on folder rows
_ROLE_NAME = Qt.ItemDataRole.UserRole + 2       # the plain name (the row text may carry an icon)
_ROLE_NUMBER = Qt.ItemDataRole.UserRole + 5     # the sheet number ('' if none)
_OPEN_MARK = "  •"                                # after the name of a sheet open in a tab


class _SheetTree(QTreeWidget):
    """A tree whose drag-and-drop moves are reported once they are done."""

    layout_changed = Signal()

    def dropEvent(self, event) -> None:  # type: ignore[override]
        super().dropEvent(event)
        self.layout_changed.emit()


class SheetListPanel(QWidget):
    """Left-side panel listing all project sheets, in folders."""

    sheet_selected      = Signal(int)   # sheet_id
    sheet_add_requested = Signal()
    sheet_renamed       = Signal(int, str)
    sheet_deleted       = Signal(int)
    sheet_numbers_changed = Signal()     # a number set or sheets renumbered
    landscape_requested = Signal(int)    # sheet id: Make Landscape (§156)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumWidth(180)
        self._collapsed: set[int] = set()   # folder ids the user closed (kept across reloads)
        self._open: set[int] = set()        # sheets open in tabs
        self._locked: set[int] = set()                 # released and locked sheets: the icon shows a lock (§165)
        self._marks: dict[int, tuple[str, str]] = {}   # sheet id → (mark after its name, tooltip): revisions (§160)
        self._active: int | None = None     # the active one

        # ── Toolbar ───────────────────────────────────────────────────────────
        self._add_btn = QPushButton(theme.plus("New Sheet"))
        self._add_btn.setToolTip("New sheet, in the selected folder")
        self._add_btn.clicked.connect(self.sheet_add_requested)
        self._add_btn.setEnabled(False)
        self._folder_btn = QPushButton(theme.plus("Folder"))
        self._folder_btn.setToolTip("New folder, in the selected folder")
        self._folder_btn.clicked.connect(lambda: self.new_folder(self.current_folder_id()))
        self._folder_btn.setEnabled(False)

        # ── Tree ──────────────────────────────────────────────────────────────
        self._tree = _SheetTree()
        self._tree.setHeaderHidden(True)
        # Several sheets at once (Shift / Cmd+click), to drag or move them into a folder.
        self._tree.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self._tree.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self._tree.setDefaultDropAction(Qt.DropAction.MoveAction)
        self._tree.layout_changed.connect(self._save_layout)
        self._tree.itemClicked.connect(self._on_item_clicked)
        self._tree.itemExpanded.connect(self._on_expanded)
        self._tree.itemCollapsed.connect(self._on_collapsed)
        self._tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._tree.customContextMenuRequested.connect(self._context_menu)

        buttons = QHBoxLayout()
        buttons.setSpacing(2)
        buttons.addWidget(self._add_btn, 1)
        buttons.addWidget(self._folder_btn)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(2, 2, 2, 2)
        layout.setSpacing(2)
        layout.addLayout(buttons)
        layout.addWidget(self._tree)

    # ── Public API ────────────────────────────────────────────────────────────

    def apply_style(self) -> None:
        """View → Appearance changed: captions and rows."""
        self._add_btn.setText(theme.plus("New Sheet"))
        self._folder_btn.setText(theme.plus("Folder"))
        from app.models.project import project
        if project.is_open:
            self._reload()

    def set_project_open(self, open: bool) -> None:
        self._add_btn.setEnabled(open)
        self._folder_btn.setEnabled(open)

    def load_sheets(self, sheets: list[dict]) -> None:
        """Populate the tree: folders (nested) and sheets, in their stored order."""
        current = self.current_sheet_id()
        self._tree.clear()
        folders = sfq.get_folders()
        folder_items: dict[int, QTreeWidgetItem] = {}
        entries: list[tuple[int, int, QTreeWidgetItem, int | None]] = []   # (order, kind, item, parent)
        for f in folders:
            item = self._make_folder_item(f["id"], f["name"])
            folder_items[f["id"]] = item
            entries.append((f["order_index"], 0, item, f["parent_id"]))
        for s in sheets:
            entries.append((s["order_index"], 1, self._make_sheet_item(s), s.get("folder_id")))
        for _order, _kind, item, parent in sorted(entries, key=lambda e: (e[0], e[1])):
            host = folder_items.get(parent) if parent is not None else None
            (host or self._tree.invisibleRootItem()).addChild(item)
        for fid, item in folder_items.items():
            item.setExpanded(fid not in self._collapsed)
        if current is not None:                  # keep it current, without reopening folders
            item = self._find(_ROLE_SHEET, current)
            if item is not None:
                self._tree.setCurrentItem(item)

    def add_sheet(self, sheet: dict) -> None:
        """Append a new sheet to its folder (or the top level), last."""
        item = self._make_sheet_item(sheet)
        host = self._folder_item(sheet["folder_id"]) if sheet.get("folder_id") else None
        (host or self._tree.invisibleRootItem()).addChild(item)
        if host is not None:
            host.setExpanded(True)
        self._save_layout()

    def select_sheet(self, sheet_id: int) -> None:
        item = self._find(_ROLE_SHEET, sheet_id)
        if item is not None:
            parent = item.parent()
            while parent is not None:
                parent.setExpanded(True)
                parent = parent.parent()
            self._tree.setCurrentItem(item)

    def set_locked(self, sheet_ids: set[int]) -> None:
        """Locked sheets (released, locking on) show a lock in their icon; classic rows say "(locked)"."""
        if set(sheet_ids) == self._locked:
            return
        self._locked = set(sheet_ids)
        for item in self._walk():
            if item.data(0, _ROLE_SHEET) is not None:
                self._show_open_state(item)

    def locked_sheet_ids(self) -> set[int]:
        return set(self._locked)

    def set_revision_marks(self, marks: dict[int, tuple[str, str]]) -> None:
        """Released sheets that have changed carry a dot; every sheet's tooltip says its revision state."""
        if marks == self._marks:
            return
        self._marks = dict(marks)
        for item in self._walk():
            if item.data(0, _ROLE_SHEET) is not None:
                self._show_open_state(item)

    def set_open_sheets(self, open_ids: set[int], active_id: int | None) -> None:
        """Mark the sheets open in tabs (•) and the active one (bold as well)."""
        self._open, self._active = set(open_ids), active_id
        for item in self._walk():
            if item.data(0, _ROLE_SHEET) is not None:
                self._show_open_state(item)

    def open_sheet_ids(self) -> set[int]:
        return set(self._open)

    def _show_open_state(self, item: QTreeWidgetItem) -> None:
        sheet_id = item.data(0, _ROLE_SHEET)
        is_open = sheet_id in self._open
        number = item.data(0, _ROLE_NUMBER) or ""
        name = item.data(0, _ROLE_NAME) or ""
        text = theme.tree_text(item.data(0, _ROLE_NAME + 1), f"{number}  {name}" if number else name)
        mark, state = self._marks.get(sheet_id, ("", ""))
        locked = sheet_id in self._locked
        kind = "sheet" if item.data(0, _ROLE_NAME + 1) == _ICON_LOGICAL else "harness_sheet"
        item.setIcon(0, theme.tree_icon("locked" if locked else kind))
        if locked and not theme.refined():         # classic rows have no drawn icon
            text += "  (locked)"
        item.setText(0, text + mark + (_OPEN_MARK if is_open else ""))
        font = item.font(0)
        font.setBold(is_open and sheet_id == self._active)
        item.setFont(0, font)
        tip = item.data(0, _ROLE_NAME + 2) or ""
        if state:                                  # in place of the row's own "Revision: …" line
            tip = "\n".join(line for line in tip.split("\n") if not line.startswith("Revision:")) + f"\n{state}"
        item.setToolTip(0, tip + ("\nOpen in a tab" + (" (active)" if sheet_id == self._active else "")
                                  if is_open else ""))

    def current_sheet_id(self) -> int | None:
        item = self._tree.currentItem()
        return item.data(0, _ROLE_SHEET) if item is not None else None

    def current_folder_id(self) -> int | None:
        """The selected folder, or the folder of the selected sheet (None: top level)."""
        item = self._tree.currentItem()
        while item is not None:
            fid = item.data(0, _ROLE_FOLDER)
            if fid is not None:
                return fid
            item = item.parent()
        return None

    def clear(self) -> None:
        self._tree.clear()
        self._collapsed.clear()
        self._open, self._active = set(), None

    def new_folder(self, parent_id: int | None = None) -> int | None:
        name, ok = QInputDialog.getText(self, "New Folder", "Folder name:")
        if not ok or not name.strip():
            return None
        fid = sfq.create_folder(name, parent_id)
        self._reload()
        item = self._folder_item(fid)
        if item is not None:
            self._tree.setCurrentItem(item)
        return fid

    # ── Private ───────────────────────────────────────────────────────────────

    def _reload(self) -> None:
        from app.models.project import project
        self.load_sheets(project.get_sheets())

    def _make_sheet_item(self, sheet: dict) -> QTreeWidgetItem:
        logical = sheet["sheet_type"] == SHEET_TYPE_LOGICAL
        item = QTreeWidgetItem([theme.tree_text(_ICON_LOGICAL if logical else _ICON_HARNESS, sheet["name"])])
        item.setIcon(0, theme.tree_icon("sheet" if logical else "harness_sheet"))
        item.setData(0, _ROLE_SHEET, sheet["id"])
        item.setData(0, _ROLE_NAME, sheet["name"])
        item.setData(0, _ROLE_NUMBER, (sheet.get("number") or "").strip())
        item.setData(0, _ROLE_NAME + 1, _ICON_LOGICAL if logical else _ICON_HARNESS)
        # A sheet cannot hold anything: drops go above or below it.
        item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsDropEnabled)
        tip = (f"Number: {(sheet.get('number') or '').strip() or '(none)'}\n"
               f"Type: {sheet['sheet_type'].capitalize()}\n"
               f"Page: {sheet['page_size_name']} "
               f"({sheet['page_width_mm']:.0f} × {sheet['page_height_mm']:.0f} mm)\n"
               f"Revision: {(sheet.get('revision') or '').strip() or 'draft, not released yet'}")
        item.setData(0, _ROLE_NAME + 2, tip)
        item.setToolTip(0, tip)
        self._show_open_state(item)
        return item

    def _make_folder_item(self, folder_id: int, name: str) -> QTreeWidgetItem:
        item = QTreeWidgetItem([theme.tree_text(_ICON_FOLDER, name)])
        item.setIcon(0, theme.tree_icon("folder"))
        item.setData(0, _ROLE_FOLDER, folder_id)
        item.setData(0, _ROLE_NAME, name)
        item.setToolTip(0, "Folder — drag sheets in or out. Right-click: rename, delete")
        font = item.font(0)
        font.setBold(True)
        item.setFont(0, font)
        return item

    def _walk(self):
        """Every item, top to bottom (depth first)."""
        def rec(parent: QTreeWidgetItem):
            for i in range(parent.childCount()):
                child = parent.child(i)
                yield child
                yield from rec(child)
        yield from rec(self._tree.invisibleRootItem())

    def _find(self, role, value) -> QTreeWidgetItem | None:
        return next((it for it in self._walk() if it.data(0, role) == value), None)

    def _folder_item(self, folder_id: int) -> QTreeWidgetItem | None:
        return self._find(_ROLE_FOLDER, folder_id)

    def _save_layout(self) -> None:
        entries: list[tuple[str, int, int | None]] = []
        for item in self._walk():
            parent = item.parent()
            parent_id = parent.data(0, _ROLE_FOLDER) if parent is not None else None
            if item.data(0, _ROLE_FOLDER) is not None:
                entries.append(("folder", item.data(0, _ROLE_FOLDER), parent_id))
            elif item.data(0, _ROLE_SHEET) is not None:
                entries.append(("sheet", item.data(0, _ROLE_SHEET), parent_id))
        sfq.save_layout(entries)

    def _on_expanded(self, item: QTreeWidgetItem) -> None:
        self._collapsed.discard(item.data(0, _ROLE_FOLDER))

    def _on_collapsed(self, item: QTreeWidgetItem) -> None:
        fid = item.data(0, _ROLE_FOLDER)
        if fid is not None:
            self._collapsed.add(fid)

    def _on_item_clicked(self, item: QTreeWidgetItem, _col: int) -> None:
        from PySide6.QtWidgets import QApplication
        mods = QApplication.keyboardModifiers()
        selecting = Qt.KeyboardModifier.ShiftModifier | Qt.KeyboardModifier.ControlModifier
        if mods & selecting:                     # building a multi-selection: don't open
            return
        sheet_id = item.data(0, _ROLE_SHEET)
        if sheet_id is not None:
            self.sheet_selected.emit(sheet_id)

    def selected_sheet_ids(self) -> list[int]:
        """Selected sheets, in the tree's top-to-bottom order."""
        chosen = {id(it) for it in self._tree.selectedItems()}
        return [it.data(0, _ROLE_SHEET) for it in self._walk()
                if id(it) in chosen and it.data(0, _ROLE_SHEET) is not None]

    def _exec_menu(self, menu: QMenu, at) -> object:
        """Show a context menu and return the chosen action (one place, so tests can choose)."""
        return menu.exec(at)

    def _context_menu(self, pos) -> None:
        item = self._tree.itemAt(pos)
        menu = QMenu(self)
        at = self._tree.viewport().mapToGlobal(pos)
        if item is None:
            new_folder = menu.addAction("New Folder…")
            if self._exec_menu(menu, at) is new_folder:
                self.new_folder(None)
            return
        folder_id = item.data(0, _ROLE_FOLDER)
        if folder_id is not None:
            new_sheet = menu.addAction("New Sheet in This Folder…")
            sub = menu.addAction("New Folder Inside…")
            menu.addSeparator()
            rename = menu.addAction("Rename Folder…")
            delete = menu.addAction("Delete Folder (its sheets stay)")
            action = self._exec_menu(menu, at)
            if action is new_sheet:
                self._tree.setCurrentItem(item)
                self.sheet_add_requested.emit()
            elif action is sub:
                self.new_folder(folder_id)
            elif action is rename:
                self._rename_folder(item, folder_id)
            elif action is delete:
                sfq.delete_folder(folder_id)
                self._collapsed.discard(folder_id)
                self._reload()
            return

        sheet_id = item.data(0, _ROLE_SHEET)
        # Right-clicking one of several selected sheets acts on all of them.
        selected = self.selected_sheet_ids() if item.isSelected() else []
        moving = selected if len(selected) > 1 else [sheet_id]
        rename_act = menu.addAction("Rename…")
        rename_act.setEnabled(len(moving) == 1)
        number_act = menu.addAction("Sheet Number…")
        number_act.setEnabled(len(moving) == 1)
        renumber_act = menu.addAction(f"Renumber {len(moving)} Sheets…" if len(moving) > 1
                                      else "Renumber Sheets…")
        move_menu = menu.addMenu("Move to Folder" if len(moving) == 1
                                 else f"Move {len(moving)} Sheets to Folder")
        targets: dict = {}
        homes = {self._folder_of(sid) for sid in moving}
        here = homes.pop() if len(homes) == 1 else -1   # -1: they are in different places
        top = move_menu.addAction("(top level)")
        top.setEnabled(here is not None)
        targets[top] = None
        folders = sfq.get_folders()
        if folders:
            move_menu.addSeparator()
        for f in folders:
            act = move_menu.addAction(self._folder_path(f["id"], folders))
            act.setEnabled(f["id"] != here)
            targets[act] = f["id"]
        new_in = move_menu.addAction("New Folder…")
        from app.database.connection import db
        size = db.fetchone("SELECT page_width_mm, page_height_mm FROM sheets WHERE id = ?", (sheet_id,))
        landscape_act = None
        if len(moving) == 1 and size is not None and size["page_height_mm"] > size["page_width_mm"]:
            landscape_act = menu.addAction("Make Landscape")
            landscape_act.setToolTip("Turn this portrait sheet — only while nothing is drawn on it")
        menu.addSeparator()
        delete_act = menu.addAction("Delete Sheet…")
        delete_act.setEnabled(len(moving) == 1)

        action = self._exec_menu(menu, at)
        if action == rename_act:
            self._rename(item, sheet_id)
        elif action == number_act:
            self.set_number(sheet_id)
        elif action == renumber_act:
            self.renumber(moving if len(moving) > 1 else None)
        elif action == delete_act:
            self._delete(item, sheet_id)
        elif landscape_act is not None and action is landscape_act:
            self.landscape_requested.emit(sheet_id)
        elif action is new_in:
            fid = self.new_folder(here if here != -1 else None)
            if fid is not None:
                self.move_sheets(moving, fid)
        elif action in targets:
            self.move_sheets(moving, targets[action])

    def _folder_of(self, sheet_id: int) -> int | None:
        item = self._find(_ROLE_SHEET, sheet_id)
        parent = item.parent() if item is not None else None
        return parent.data(0, _ROLE_FOLDER) if parent is not None else None

    def move_sheet(self, sheet_id: int, folder_id: int | None) -> None:
        self.move_sheets([sheet_id], folder_id)

    def move_sheets(self, sheet_ids: list[int], folder_id: int | None) -> None:
        """Move sheets into a folder (None: top level), last, keeping their order; they stay selected."""
        for sid in sheet_ids:
            sfq.move_sheet(sid, folder_id)
        self._reload()
        self._save_layout()
        if folder_id is not None:
            host = self._folder_item(folder_id)
            if host is not None:
                host.setExpanded(True)
        for sid in sheet_ids:
            item = self._find(_ROLE_SHEET, sid)
            if item is not None:
                item.setSelected(True)

    @staticmethod
    def _folder_path(folder_id: int, folders: list[dict]) -> str:
        """'Engine / Harnesses' for a nested folder."""
        by_id = {f["id"]: f for f in folders}
        parts, fid, seen = [], folder_id, set()
        while fid is not None and fid in by_id and fid not in seen:
            seen.add(fid)
            parts.append(by_id[fid]["name"])
            fid = by_id[fid]["parent_id"]
        return " / ".join(reversed(parts))

    def _rename_folder(self, item: QTreeWidgetItem, folder_id: int) -> None:
        current = item.data(0, _ROLE_NAME) or ""
        name, ok = QInputDialog.getText(self, "Rename Folder", "Folder name:", text=current)
        if ok and name.strip():
            sfq.rename_folder(folder_id, name)
            item.setData(0, _ROLE_NAME, name.strip())
            item.setText(0, theme.tree_text(_ICON_FOLDER, name.strip()))

    # ── Sheet numbers (§120) ──────────────────────────────────────────────────

    def set_number(self, sheet_id: int) -> bool:
        """Right-click → Sheet Number…: any text, unique in the project; empty clears it."""
        from app.database.sheet_numbers import MAX_LENGTH, set_sheet_number, sheet_numbers
        item = self._find(_ROLE_SHEET, sheet_id)
        name = item.data(0, _ROLE_NAME) if item is not None else ""
        current = sheet_numbers().get(sheet_id, "")
        while True:
            number, ok = self._ask_text("Sheet Number",
                                        f"Number of sheet '{name}' (e.g. 1, A_01, 01_A1; "
                                        f"at most {MAX_LENGTH} characters):", current)
            if not ok:
                return False
            try:
                set_sheet_number(sheet_id, number)
            except ValueError as exc:
                QMessageBox.warning(self, "Sheet Number", str(exc))
                current = number
                continue
            break
        self._reload()
        self.sheet_numbers_changed.emit()
        return True

    def _ask_text(self, title: str, label: str, text: str) -> tuple[str, bool]:
        """One place for the text prompt, so tests can answer it."""
        return QInputDialog.getText(self, title, label, text=text)

    def renumber(self, sheet_ids: list[int] | None = None) -> bool:
        """Renumber Sheets…: all sheets, or the selected ones, in the Sheet tree's order."""
        from app.windows.dialogs.rename_ids_dialog import SHEETS, RenameIdsDialog, sheet_items
        items = sheet_items(sheet_ids)
        if not items:
            return False
        title = f"Renumber {len(items)} Sheets" if sheet_ids else "Renumber Sheets"
        dlg = RenameIdsDialog(SHEETS, items, title, self, chosen=True)
        if not self._exec_renumber(dlg):
            return False
        self._reload()
        self.sheet_numbers_changed.emit()
        return True

    def _exec_renumber(self, dialog) -> bool:
        """Show the dialog; True if sheets were renumbered (one place, so tests can drive it)."""
        return bool(dialog.exec()) and bool(dialog.renamed)

    def _rename(self, item: QTreeWidgetItem, sheet_id: int) -> None:
        current = item.data(0, _ROLE_NAME) or ""
        name, ok = QInputDialog.getText(
            self, "Rename Sheet", "New name:", text=current
        )
        if ok and name.strip():
            self.sheet_renamed.emit(sheet_id, name.strip())
            item.setData(0, _ROLE_NAME, name.strip())
            self._show_open_state(item)

    def _delete(self, item: QTreeWidgetItem, sheet_id: int) -> None:
        reply = QMessageBox.question(
            self,
            "Delete Sheet",
            f"Delete sheet '{item.data(0, _ROLE_NAME)}'?\n\nEdit → Undo brings it back.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
        )
        if reply == QMessageBox.StandardButton.Yes:
            (item.parent() or self._tree.invisibleRootItem()).removeChild(item)
            self.sheet_deleted.emit(sheet_id)
