# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — Text Size dialog (Sheet → Text Size…).

How large the text written on a sheet is, as a percentage of the normal
size: net labels and sheet ports, and on harness sheets the segment labels
and the names of connectors, splices, breakout points and jumper loops.
A project default (100 %) applies to every sheet, and a sheet can have its
own size, e.g. 300 % on a 1:1 harness sheet so it reads at the board and
when zoomed out. Single labels and ports can have their own size too
(right-click → Text Size). Wiring tables are sized with their corner handle.
"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QCheckBox, QDialog, QDialogButtonBox, QFormLayout, QGroupBox, QLabel,
    QSpinBox, QVBoxLayout, QWidget,
)

from app.models.project import project
from app.utils.constants import APP_NAME


def percent_box(value: float) -> QSpinBox:
    box = QSpinBox()
    box.setRange(25, 1000)
    box.setSingleStep(25)
    box.setSuffix(" %")
    box.setValue(round(value * 100))
    return box


class TextSizeDialog(QDialog):
    def __init__(self, sheet_id: int, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"{APP_NAME} — Text Size")
        self.setModal(True)
        self.setMinimumWidth(400)
        self._sheet_id = sheet_id
        sheet = project.get_sheet(sheet_id) or {}
        _effective, own = project.sheet_text_scale(sheet_id)

        layout = QVBoxLayout(self)
        proj_box = QGroupBox("Project default")
        pf = QFormLayout(proj_box)
        self._project = percent_box(project.project_text_scale())
        pf.addRow("Text size:", self._project)
        layout.addWidget(proj_box)

        sheet_box = QGroupBox(f"This sheet: {sheet.get('name', '')}")
        sf = QFormLayout(sheet_box)
        self._use_default = QCheckBox("Use the project default")
        self._use_default.setChecked(own is None)
        self._sheet = percent_box(own if own else project.project_text_scale())
        self._sheet.setEnabled(own is not None)
        self._use_default.toggled.connect(lambda on: self._sheet.setEnabled(not on))
        sf.addRow(self._use_default)
        sf.addRow("Text size:", self._sheet)
        layout.addWidget(sheet_box)

        note = QLabel(
            "Applies to net labels and sheet ports; on harness sheets also to\n"
            "segment labels and connector, splice and breakout names.\n"
            "A single label or port can have its own size: right-click → Text Size\n"
            "(also for several selected at once). Wiring tables: their corner handle.")
        note.setStyleSheet("color: grey;")
        layout.addWidget(note)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok
                                   | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _accept(self) -> None:
        project.set_project_text_scale(self._project.value() / 100)
        project.set_sheet_text_scale(
            self._sheet_id, None if self._use_default.isChecked() else self._sheet.value() / 100)
        self.accept()
