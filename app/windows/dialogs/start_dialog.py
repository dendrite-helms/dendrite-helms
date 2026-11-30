# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — start dialog: shown when the app starts (unless switched
off), listing recently opened projects. Open one (double-click), open
another file, start a new project, or continue without one.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QDialog, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
    QPushButton, QVBoxLayout, QWidget,
)

from app.utils import recent_projects as rp
from app.utils.constants import APP_FULL_TITLE, APP_NAME

# What the user chose (StartDialog.choice)
OPEN, OPEN_OTHER, NEW, NONE = "open", "open_other", "new", "none"


class StartDialog(QDialog):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(APP_NAME)
        self.setModal(True)
        self.setMinimumSize(560, 380)
        self.choice = NONE
        self.path: Path | None = None

        title = QLabel(f"<b>{APP_FULL_TITLE}</b>")
        self._list = QListWidget()
        self._list.itemDoubleClicked.connect(lambda *_: self._open_selected())
        self._list.currentItemChanged.connect(lambda *_: self._update_buttons())

        self._open_btn = QPushButton("Open")
        self._open_btn.setDefault(True)
        self._open_btn.clicked.connect(self._open_selected)
        self._remove_btn = QPushButton("Remove from List")
        self._remove_btn.clicked.connect(self._remove_selected)
        other = QPushButton("Open Other…")
        other.clicked.connect(lambda: self._finish(OPEN_OTHER))
        new = QPushButton("New Project…")
        new.clicked.connect(lambda: self._finish(NEW))
        skip = QPushButton("Continue without a Project")
        skip.clicked.connect(lambda: self._finish(NONE))

        self._show_box = QCheckBox("Show this window when Dendrite starts")
        self._show_box.setChecked(rp.show_at_startup())
        self._show_box.toggled.connect(rp.set_show_at_startup)

        row = QHBoxLayout()
        row.addWidget(self._open_btn)
        row.addWidget(self._remove_btn)
        row.addStretch()
        row.addWidget(other)
        row.addWidget(new)
        bottom = QHBoxLayout()
        bottom.addWidget(self._show_box)
        bottom.addStretch()
        bottom.addWidget(skip)

        layout = QVBoxLayout(self)
        layout.addWidget(title)
        layout.addWidget(QLabel("Recent projects:"))
        layout.addWidget(self._list, 1)
        layout.addLayout(row)
        layout.addLayout(bottom)
        self._fill()

    def _fill(self) -> None:
        self._list.clear()
        for path in rp.recent_projects():
            exists = path.exists()
            when = (datetime.fromtimestamp(path.stat().st_mtime).strftime("%Y-%m-%d %H:%M")
                    if exists else "not found")
            item = QListWidgetItem(f"{path.stem}\n    {path.parent}    ({when})")
            item.setData(Qt.ItemDataRole.UserRole, str(path))
            item.setToolTip(str(path))
            if not exists:
                item.setForeground(Qt.GlobalColor.gray)
            self._list.addItem(item)
        if self._list.count():
            self._list.setCurrentRow(0)
        else:
            empty = QListWidgetItem("No recent projects yet.")
            empty.setFlags(Qt.ItemFlag.NoItemFlags)
            self._list.addItem(empty)
        self._update_buttons()

    def _selected(self) -> Path | None:
        item = self._list.currentItem()
        value = item.data(Qt.ItemDataRole.UserRole) if item is not None else None
        return Path(value) if value else None

    def _update_buttons(self) -> None:
        path = self._selected()
        self._open_btn.setEnabled(path is not None and path.exists())
        self._remove_btn.setEnabled(path is not None)

    def _open_selected(self) -> None:
        path = self._selected()
        if path is not None and path.exists():
            self.path = path
            self._finish(OPEN)

    def _remove_selected(self) -> None:
        path = self._selected()
        if path is not None:
            rp.remove_recent(path)
            self._fill()

    def _finish(self, choice: str) -> None:
        self.choice = choice
        self.accept()
