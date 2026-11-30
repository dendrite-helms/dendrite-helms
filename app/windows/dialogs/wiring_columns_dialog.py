# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — Wiring Table Columns dialog (right-click a wiring table →
Columns…): which columns the table shows. At least one stays on.
"""

from __future__ import annotations

from PySide6.QtWidgets import QCheckBox, QDialog, QDialogButtonBox, QVBoxLayout, QWidget

from app.database.wiring_table_queries import COLUMNS, DEFAULT_COLUMNS
from app.utils.constants import APP_NAME


class WiringColumnsDialog(QDialog):
    def __init__(self, shown: list[str], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"{APP_NAME} — Wiring Table Columns")
        self.setModal(True)
        layout = QVBoxLayout(self)
        self._boxes: dict[str, QCheckBox] = {}
        for key, header, _default in COLUMNS:
            box = QCheckBox(header)
            box.setChecked(key in shown)
            box.toggled.connect(self._update_ok)
            layout.addWidget(box)
            self._boxes[key] = box
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok
                                   | QDialogButtonBox.StandardButton.Cancel
                                   | QDialogButtonBox.StandardButton.RestoreDefaults)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        restore = buttons.button(QDialogButtonBox.StandardButton.RestoreDefaults)
        restore.clicked.connect(self._restore)
        self._ok = buttons.button(QDialogButtonBox.StandardButton.Ok)
        layout.addWidget(buttons)
        self._update_ok()

    @property
    def columns(self) -> list[str]:
        return [k for k, box in self._boxes.items() if box.isChecked()]

    def set_columns(self, keys: list[str]) -> None:
        for key, box in self._boxes.items():
            box.setChecked(key in keys)

    def _restore(self) -> None:
        self.set_columns(DEFAULT_COLUMNS)

    def _update_ok(self) -> None:
        self._ok.setEnabled(bool(self.columns))
