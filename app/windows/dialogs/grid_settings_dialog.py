# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — Grid Settings dialog (Sheet → Grid Settings…).

The visible grid (lines drawn on the page), the snap grid (where placed
components and harness nodes land) and the wire snap grid (where wire
corner points land; "same as snap grid" by default) are set as project
defaults, and any sheet can override them, e.g. a coarser grid on a 1:1
harness sheet. Pins and loose wire ends still take priority over the grids.
"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QCheckBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout,
    QGroupBox, QHBoxLayout, QLabel, QVBoxLayout, QWidget,
)

from app.models.project import project
from app.utils.constants import APP_NAME


def _spin(value: float) -> QDoubleSpinBox:
    box = QDoubleSpinBox()
    box.setRange(0.05, 1000.0)
    box.setDecimals(2)
    box.setSingleStep(0.5)
    box.setSuffix(" mm")
    box.setValue(value)
    return box


def _row(spin: QDoubleSpinBox, same: QCheckBox) -> QWidget:
    w = QWidget()
    h = QHBoxLayout(w)
    h.setContentsMargins(0, 0, 0, 0)
    h.addWidget(spin)
    h.addWidget(same)
    return w


class GridSettingsDialog(QDialog):
    def __init__(self, sheet_id: int, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"{APP_NAME} — Grid Settings")
        self.setModal(True)
        self.setMinimumWidth(380)
        self._sheet_id = sheet_id
        sheet = project.get_sheet(sheet_id) or {}

        proj_display, proj_snap = project.project_grid()
        proj_wire = project.project_wire_grid()
        display, snap, own = project.sheet_grid(sheet_id)
        _eff_wire, sheet_wire = project.sheet_wire_grid(sheet_id)

        layout = QVBoxLayout(self)

        proj_box = QGroupBox("Project defaults")
        pf = QFormLayout(proj_box)
        self._proj_display = _spin(proj_display)
        self._proj_snap = _spin(proj_snap)
        pf.addRow("Visible grid:", self._proj_display)
        pf.addRow("Snap grid:", self._proj_snap)
        self._proj_wire, self._proj_wire_same = _spin(proj_wire or proj_snap), QCheckBox("same as snap grid")
        self._proj_wire_same.setChecked(proj_wire is None)
        pf.addRow("Wire snap grid:", _row(self._proj_wire, self._proj_wire_same))
        layout.addWidget(proj_box)

        # "&" in a group box title marks a shortcut key; "&&" shows a literal "&".
        sheet_box = QGroupBox(f"This sheet — {sheet.get('name', '').replace('&', '&&')}")
        sf = QFormLayout(sheet_box)
        self._inherit = QCheckBox("Use the project defaults")
        self._inherit.setChecked(not own)
        self._sheet_display = _spin(display)
        self._sheet_snap = _spin(snap)
        sf.addRow(self._inherit)
        sf.addRow("Visible grid:", self._sheet_display)
        sf.addRow("Snap grid:", self._sheet_snap)
        self._sheet_wire, self._sheet_wire_same = _spin(sheet_wire or snap), QCheckBox("same as snap grid")
        self._sheet_wire_same.setChecked(sheet_wire is None)
        sf.addRow("Wire snap grid:", _row(self._sheet_wire, self._sheet_wire_same))
        layout.addWidget(sheet_box)

        note = QLabel("The visible grid draws a darker line every 10th line.\n"
                      "Components snap to the snap grid, wire corners to the wire\n"
                      "snap grid. Wires still snap to pins and loose wire ends first.")
        note.setWordWrap(True)
        note.setStyleSheet("color: grey;")
        layout.addWidget(note)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok
                                   | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        for box in (self._inherit, self._proj_wire_same, self._sheet_wire_same):
            box.toggled.connect(self._sync)
        for spin in (self._proj_display, self._proj_snap, self._sheet_snap):
            spin.valueChanged.connect(self._sync)
        self._sync()

    def _sync(self, *_args) -> None:
        """Sheet fields follow the project values while inheriting them."""
        inherit = self._inherit.isChecked()
        self._sheet_display.setEnabled(not inherit)
        self._sheet_snap.setEnabled(not inherit)
        self._sheet_wire_same.setEnabled(not inherit)
        self._proj_wire.setEnabled(not self._proj_wire_same.isChecked())
        if self._proj_wire_same.isChecked():
            self._proj_wire.setValue(self._proj_snap.value())
        if inherit:
            self._sheet_display.setValue(self._proj_display.value())
            self._sheet_snap.setValue(self._proj_snap.value())
            self._sheet_wire_same.setChecked(self._proj_wire_same.isChecked())
            self._sheet_wire.setValue(self._proj_wire.value())
        self._sheet_wire.setEnabled(not inherit and not self._sheet_wire_same.isChecked())
        if not inherit and self._sheet_wire_same.isChecked():
            self._sheet_wire.setValue(self._sheet_snap.value())

    def _accept(self) -> None:
        project.set_project_grid(
            self._proj_display.value(), self._proj_snap.value(),
            None if self._proj_wire_same.isChecked() else self._proj_wire.value())
        if self._inherit.isChecked():
            project.set_sheet_grid(self._sheet_id, None, None)
        else:
            project.set_sheet_grid(
                self._sheet_id, self._sheet_display.value(), self._sheet_snap.value(),
                None if self._sheet_wire_same.isChecked() else self._sheet_wire.value())
        self.accept()
