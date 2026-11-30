# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — Section and Harness dialogs.
Quick dialogs for creating vehicle sections and harnesses.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QFormLayout,
    QLineEdit, QVBoxLayout, QWidget,
)

from app.database.instance_queries import create_harness, create_vehicle_section
from app.models.instance import HarnessData, VehicleSection
from app.utils.constants import APP_NAME


class VehicleSectionDialog(QDialog):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"{APP_NAME} — New Vehicle Section")
        self.setMinimumWidth(300)
        self.setModal(True)

        self._name_edit = QLineEdit()
        self._name_edit.setPlaceholderText("e.g. Engine Bay, Dashboard, Rear")

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        form.addRow("Name *:", self._name_edit)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok |
            QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(buttons)

    def _accept(self) -> None:
        if not self._name_edit.text().strip():
            self._name_edit.setFocus()
            return
        self.accept()

    def create_and_get(self) -> VehicleSection | None:
        s = VehicleSection(name=self._name_edit.text().strip())
        create_vehicle_section(s)
        return s


class HarnessDialog(QDialog):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"{APP_NAME} — New Harness")
        self.setMinimumWidth(300)
        self.setModal(True)

        self._name_edit = QLineEdit()
        self._name_edit.setPlaceholderText("e.g. Engine Harness, Body Harness")
        self._desc_edit = QLineEdit()
        self._desc_edit.setPlaceholderText("Optional description")

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        form.addRow("Name *:",       self._name_edit)
        form.addRow("Description:",  self._desc_edit)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok |
            QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(buttons)

    def _accept(self) -> None:
        if not self._name_edit.text().strip():
            self._name_edit.setFocus()
            return
        self.accept()

    def create_and_get(self) -> HarnessData | None:
        h = HarnessData(
            name=self._name_edit.text().strip(),
            description=self._desc_edit.text().strip(),
        )
        create_harness(h)
        return h
