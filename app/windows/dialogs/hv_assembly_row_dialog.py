# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — one row of an HV connector's Parts Assembly Table (§131).
"""

from __future__ import annotations

from dataclasses import replace

from PySide6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout, QLineEdit, QMessageBox,
    QSpinBox, QVBoxLayout, QWidget,
)

from app.database import hv_assembly as hva
from app.utils.constants import APP_NAME


class AssemblyRowDialog(QDialog):
    """Role, part number, description, quantity per connector or per used cavity, step, note."""

    def __init__(self, row: hva.AssemblyRow | None = None, title: str = "Assembly Row",
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"{APP_NAME} — {title}")
        self.setMinimumWidth(420)
        self._row = row or hva.AssemblyRow()
        form = QFormLayout()
        self._role = QComboBox()
        for key, text in hva.ROLES:
            self._role.addItem(text, key)
        self._role.setCurrentIndex(max(self._role.findData(self._row.role), 0))
        self._pn = QLineEdit(self._row.part_number)
        self._desc = QLineEdit(self._row.description)
        self._qty = QDoubleSpinBox()
        self._qty.setRange(0.001, 100000)
        self._qty.setDecimals(3)
        self._qty.setValue(self._row.quantity)
        self._per = QComboBox()
        self._per.addItem("per connector", hva.PER_CONNECTOR)
        self._per.addItem("per used cavity", hva.PER_CAVITY)
        self._per.setCurrentIndex(max(self._per.findData(self._row.per), 0))
        self._step = QSpinBox()
        self._step.setRange(1, 999)
        self._step.setValue(self._row.step)
        self._note = QLineEdit(self._row.note)
        self._note.setPlaceholderText("e.g. 2.5 Nm, crimp tool HT-500")
        form.addRow("Role:", self._role)
        form.addRow("Part number:", self._pn)
        form.addRow("Description:", self._desc)
        form.addRow("Quantity:", self._qty)
        form.addRow("", self._per)
        form.addRow("Assembly step:", self._step)
        form.addRow("Note:", self._note)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(buttons)

    def row(self) -> hva.AssemblyRow:
        return replace(self._row, role=self._role.currentData(), part_number=self._pn.text().strip(),
                       description=self._desc.text().strip(), quantity=self._qty.value(),
                       per=self._per.currentData(), step=self._step.value(), note=self._note.text().strip())

    def _accept(self) -> None:
        if not self._pn.text().strip() and not self._desc.text().strip():
            QMessageBox.warning(self, "Assembly Row", "Give the part a part number or a description.")
            return
        self.accept()
