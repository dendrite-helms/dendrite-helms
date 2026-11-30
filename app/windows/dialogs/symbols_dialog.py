# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — Library → Symbols… and a part's symbol pins (Phase 11e part 2,
design log §163).

SymbolsDialog     the library's drawn symbols as pictures: New…, Edit…,
                  Duplicate…, Rename…, Delete, Add Starter Set. Emits
                  symbols_changed after each change (open sheets follow).
SymbolPinsDialog  which pin of a part sits on which pin of a symbol, where
                  their names differ (symbol 30 → part pin 3).
"""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QHBoxLayout, QHeaderView, QInputDialog, QLabel, QListWidget,
    QListWidgetItem, QMessageBox, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from app.canvas.symbol_drawing import symbol_image
from app.database import drawn_symbols as ds
from app.database.undo import undo
from app.models import symbol as sm
from app.utils.constants import APP_NAME


class SymbolsDialog(QDialog):
    symbols_changed = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"{APP_NAME} — Symbols")
        self.resize(820, 560)
        lay = QVBoxLayout(self)
        intro = QLabel("Drawn symbols for devices — relays, fuses, switches, pumps … A part chooses one on its "
                       "page in the Database Editor (Symbol:); many parts can share one.")
        intro.setWordWrap(True)
        lay.addWidget(intro)
        row = QHBoxLayout()
        self._buttons: dict[str, QPushButton] = {}
        for key, text, slot in (("new", "New…", self._new), ("edit", "Edit…", self._edit),
                                ("dup", "Duplicate…", self._duplicate), ("rename", "Rename…", self._rename),
                                ("delete", "Delete", self._delete)):
            b = QPushButton(text)
            b.setAutoDefault(False)
            b.clicked.connect(slot)
            self._buttons[key] = b
            row.addWidget(b)
        row.addStretch()
        starter = QPushButton("Add Starter Set")
        starter.setAutoDefault(False)
        starter.setToolTip("Relays, fuse, diode, switches, lamp, motor, ground, battery … in IEC 60617 style — "
                           "those the library does not have yet")
        starter.clicked.connect(self._add_starter)
        row.addWidget(starter)
        lay.addLayout(row)
        self.list = QListWidget()
        self.list.setViewMode(QListWidget.ViewMode.IconMode)
        self.list.setIconSize(QSize(140, 140))
        self.list.setGridSize(QSize(176, 196))
        self.list.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.list.setMovement(QListWidget.Movement.Static)
        self.list.setWordWrap(True)
        self.list.currentItemChanged.connect(lambda *_: self._update())
        self.list.itemDoubleClicked.connect(lambda _i: self._edit())
        lay.addWidget(self.list, 1)
        self._note = QLabel("")
        self._note.setStyleSheet("color: grey;")
        self._note.setWordWrap(True)
        lay.addWidget(self._note)
        close = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        close.rejected.connect(self.reject)
        lay.addWidget(close)
        self.reload()

    def reload(self, select: int | None = None) -> None:
        keep = select if select is not None else self.current_id()
        self.list.clear()
        for sym in ds.all_symbols():
            item = QListWidgetItem(QIcon(QPixmap.fromImage(symbol_image(sym.data, 140))), sym.name)
            item.setData(Qt.ItemDataRole.UserRole, sym.id)
            item.setToolTip(sym.description or sym.name)
            self.list.addItem(item)
            if sym.id == keep:
                self.list.setCurrentItem(item)
        self._update()

    def current_id(self) -> int | None:
        item = self.list.currentItem()
        return int(item.data(Qt.ItemDataRole.UserRole)) if item is not None else None

    def _update(self) -> None:
        sid = self.current_id()
        for key in ("edit", "dup", "rename", "delete"):
            self._buttons[key].setEnabled(sid is not None)
        if sid is None:
            self._note.setText("No symbols yet — Add Starter Set, or New…." if self.list.count() == 0 else "")
            return
        sym = ds.get(sid)
        used = ds.users(sid)
        pins = ", ".join(p["name"] for p in sym.data["pins"]) if sym else ""
        self._note.setText((f"Pins: {pins}.  " if pins else "No pins.  ")
                           + (f"Used by {len(used)} part{'s' if len(used) != 1 else ''}: {', '.join(used[:8])}"
                              f"{' …' if len(used) > 8 else ''}." if used else "Not used by a part yet."))

    def _fail(self, exc: Exception) -> None:
        QMessageBox.warning(self, APP_NAME, str(exc))

    def _ask_name(self, title: str, start: str = "") -> str | None:
        name, ok = QInputDialog.getText(self, APP_NAME, title, text=start)
        return name.strip() if ok and name.strip() else None

    def _new(self) -> None:
        name = self._ask_name("Name of the new symbol:")
        if name is None:
            return
        if ds.by_name(name) is not None:
            return self._fail(ds.SymbolRefused(f'There is a symbol called "{name}" already.'))
        from app.windows.symbol_editor import SymbolEditor
        editor = SymbolEditor(sm.empty(), name, parent=self)
        if editor.exec() != SymbolEditor.DialogCode.Accepted:
            return
        try:
            with undo.step("New Symbol"):
                sym = ds.create(name, editor.result_data())
        except ds.SymbolRefused as exc:
            return self._fail(exc)
        self.reload(sym.id)
        self.symbols_changed.emit()

    def _edit(self) -> None:
        sym = ds.get(self.current_id())
        if sym is None:
            return
        from app.windows.symbol_editor import SymbolEditor
        editor = SymbolEditor(sym.data, sym.name, parent=self)
        if editor.exec() != SymbolEditor.DialogCode.Accepted:
            return
        try:
            with undo.step("Edit Symbol"):
                ds.save(sym.id, editor.result_data())
        except ds.SymbolRefused as exc:
            return self._fail(exc)
        lost = ds.misfits(sym.id)
        if lost:
            QMessageBox.information(
                self, APP_NAME, f"{', '.join(lost)} no longer fit{'s' if len(lost) == 1 else ''} this symbol "
                "(a pin or built-in connector has no place on it) and "
                f"show{'s' if len(lost) == 1 else ''} the box until it does.")
        self.reload(sym.id)
        self.symbols_changed.emit()

    def _duplicate(self) -> None:
        sym = ds.get(self.current_id())
        if sym is None:
            return
        name = self._ask_name("Name of the copy:", f"{sym.name} copy")
        if name is None:
            return
        try:
            with undo.step("Duplicate Symbol"):
                new = ds.duplicate(sym.id, name)
        except ds.SymbolRefused as exc:
            return self._fail(exc)
        self.reload(new.id)
        self.symbols_changed.emit()

    def _rename(self) -> None:
        sym = ds.get(self.current_id())
        if sym is None:
            return
        name = self._ask_name("New name:", sym.name)
        if name is None or name == sym.name:
            return
        try:
            with undo.step("Rename Symbol"):
                ds.rename(sym.id, name)
        except ds.SymbolRefused as exc:
            return self._fail(exc)
        self.reload(sym.id)
        self.symbols_changed.emit()

    def _delete(self) -> None:
        sym = ds.get(self.current_id())
        if sym is None:
            return
        if QMessageBox.question(self, APP_NAME, f'Delete the symbol "{sym.name}"?') != QMessageBox.StandardButton.Yes:
            return
        try:
            with undo.step("Delete Symbol"):
                ds.delete(sym.id)
        except ds.SymbolRefused as exc:
            return self._fail(exc)
        self.reload()
        self.symbols_changed.emit()

    def _add_starter(self) -> None:
        with undo.step("Add Starter Symbols"):
            added = ds.add_starter_set()
        self.reload()
        QMessageBox.information(self, APP_NAME, f"{len(added)} symbols added: {', '.join(added)}." if added
                                else "The library has every starter symbol already.")
        if added:
            self.symbols_changed.emit()


class SymbolPinsDialog(QDialog):
    """Which part pin sits on which symbol pin. `mapping()` is {symbol pin name: part pin number}."""

    def __init__(self, part_name: str, symbol_name: str, symbol: dict, part_pins: list[str],
                 mapping: dict[str, str] | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"{APP_NAME} — Symbol Pins: {part_name}")
        self.setMinimumWidth(420)
        self._symbol, self._pins = symbol, part_pins
        lay = QVBoxLayout(self)
        note = QLabel(f'Each pin of {part_name} needs a place on "{symbol_name}". Pins with the same name are '
                      "matched by themselves; choose the others here.")
        note.setWordWrap(True)
        lay.addWidget(note)
        got = sm.pin_assignment(symbol, part_pins, mapping)           # part pin → symbol pin
        by_symbol = {s: n for n, s in got.items()}
        self.table = QTableWidget(len(symbol["pins"]), 2)
        self.table.setHorizontalHeaderLabels(["Symbol pin", f"Pin of {part_name}"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().setVisible(False)
        self._combos: list[QComboBox] = []
        for r, pin in enumerate(symbol["pins"]):
            cell = QTableWidgetItem(pin["name"])
            cell.setFlags(Qt.ItemFlag.ItemIsEnabled)
            self.table.setItem(r, 0, cell)
            combo = QComboBox()
            combo.addItem("— none —", "")
            for number in part_pins:
                combo.addItem(number, number)
            combo.setCurrentIndex(max(combo.findData(by_symbol.get(pin["name"], "")), 0))
            combo.currentIndexChanged.connect(lambda _i: self._check())
            self.table.setCellWidget(r, 1, combo)
            self._combos.append(combo)
        lay.addWidget(self.table, 1)
        self._state = QLabel("")
        self._state.setWordWrap(True)
        lay.addWidget(self._state)
        self._box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self._box.accepted.connect(self.accept)
        self._box.rejected.connect(self.reject)
        lay.addWidget(self._box)
        self._check()

    def mapping(self) -> dict[str, str]:
        """Only what differs from matching by name."""
        out = {}
        for pin, combo in zip(self._symbol["pins"], self._combos):
            number = str(combo.currentData() or "")
            if number and number.lower() != pin["name"].lower():
                out[pin["name"]] = number
        return out

    def _chosen(self) -> list[str]:
        return [str(c.currentData()) for c in self._combos if c.currentData()]

    def _check(self) -> None:
        chosen = self._chosen()
        twice = sorted({n for n in chosen if chosen.count(n) > 1})
        missing = [n for n in self._pins if n not in chosen]
        ok = not twice and not missing
        self._state.setText("<span style='color:#15803D'>Every pin has its place.</span>" if ok else
                            "<span style='color:#B91C1C'>"
                            + (f"Chosen twice: {', '.join(twice)}. " if twice else "")
                            + (f"No place yet: {', '.join(missing)}." if missing else "") + "</span>")
        self._box.button(QDialogButtonBox.StandardButton.Ok).setEnabled(ok)
