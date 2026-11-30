# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — New Project dialog.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QFileDialog, QFormLayout,
    QHBoxLayout, QLineEdit, QPushButton, QVBoxLayout, QWidget,
)

from app.utils.constants import APP_NAME, PROJECT_EXTENSION, PROJECT_FILTER


class NewProjectDialog(QDialog):
    """Modal dialog to collect name and save location for a new project."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"{APP_NAME} — New Project")
        self.setMinimumWidth(480)
        self.setModal(True)

        self._path: Path | None = None

        # ── Widgets ──────────────────────────────────────────────────────────
        self._name_edit = QLineEdit("New Project")
        self._name_edit.selectAll()

        self._path_edit = QLineEdit()
        self._path_edit.setReadOnly(True)
        self._path_edit.setPlaceholderText("Choose save location…")

        browse_btn = QPushButton("Browse…")
        browse_btn.clicked.connect(self._browse)

        path_row = QHBoxLayout()
        path_row.addWidget(self._path_edit)
        path_row.addWidget(browse_btn)

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        form.addRow("Project name:", self._name_edit)
        form.addRow("Save location:", path_row)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok |
            QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)
        self._ok_btn = buttons.button(QDialogButtonBox.StandardButton.Ok)
        self._ok_btn.setEnabled(False)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(buttons)

    # ── Properties ────────────────────────────────────────────────────────────

    @property
    def project_name(self) -> str:
        return self._name_edit.text().strip()

    @property
    def project_path(self) -> Path | None:
        return self._path

    # ── Slots ─────────────────────────────────────────────────────────────────

    def _browse(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Save New Project",
            self._name_edit.text().strip() or "New Project",
            PROJECT_FILTER,
        )
        if path:
            if not path.endswith(PROJECT_EXTENSION):
                path += PROJECT_EXTENSION
            self._path = Path(path)
            self._path_edit.setText(str(self._path))
            self._ok_btn.setEnabled(bool(self.project_name))

    def _accept(self) -> None:
        if not self.project_name:
            self._name_edit.setFocus()
            return
        if self._path is None:
            self._browse()
            return
        self.accept()
