# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — the History panel (design log §147).

The steps of the undo history, the latest on top, each with what it changed
("Move — A10"). Steps that were undone stay on top in grey and can be
redone. Clicking a row makes that the state of the project: everything
above it is undone (or, for a grey row, it and everything below it redone).
The last row, "Project opened", undoes everything.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QListWidget, QListWidgetItem, QVBoxLayout, QWidget

from app.database.undo import undo

_MOVE = Qt.ItemDataRole.UserRole          # (steps to undo, steps to redo) to get to this row


class HistoryPanel(QWidget):
    move_requested = Signal(int, int)     # undo count, redo count (one of them 0)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        self._list = QListWidget()
        self._list.setToolTip("Click a step to go back (or forward) to the project as it was after it.")
        self._list.itemClicked.connect(self._on_clicked)
        layout.addWidget(self._list)
        self.reload()

    def reload(self) -> None:
        """Called whenever the history changes."""
        self._list.clear()
        if not undo.installed:
            return
        redo = undo.redo_texts()                      # the next one to redo first
        for i, text in reversed(list(enumerate(redo))):
            item = QListWidgetItem(text)
            item.setForeground(QColor("grey"))
            font = item.font()
            font.setItalic(True)
            item.setFont(font)
            item.setData(_MOVE, (0, i + 1))
            item.setToolTip("Undone — click to redo up to here")
            self._list.addItem(item)
        done = undo.undo_texts()
        for i, text in enumerate(done):
            item = QListWidgetItem(text)
            item.setData(_MOVE, (i, 0))
            self._list.addItem(item)
        start = QListWidgetItem("Project opened")
        start.setData(_MOVE, (len(done), 0))
        self._list.addItem(start)
        current = self._list.item(len(redo))          # the state the project is in now
        font = current.font()
        font.setBold(True)
        current.setFont(font)
        self._list.setCurrentItem(current)

    def texts(self) -> list[str]:
        return [self._list.item(i).text() for i in range(self._list.count())]

    def _on_clicked(self, item: QListWidgetItem) -> None:
        back, forward = item.data(_MOVE)
        if back or forward:
            self.move_requested.emit(back, forward)
        else:
            self.reload()                             # the current row stays the marked one
