# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — Project Settings dialog (File → Project Settings…).

Project-level settings that change how the app checks the design (spec §16 /
design log Appendix C). Grid defaults live in Sheet → Grid Settings….
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFileDialog, QFormLayout, QGroupBox,
    QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton, QVBoxLayout, QWidget,
)

from app.database.connection import db
from app.utils.constants import (
    APP_NAME, DEFAULT_AMBIENT_TEMP_C, DEFAULT_JUMPER_LENGTH_MM,
    WIRE_ENFORCEMENT_OFF, WIRE_ENFORCEMENT_STRICT, WIRE_ENFORCEMENT_WARN,
)

_ENFORCEMENT = [
    (WIRE_ENFORCEMENT_OFF, "Off — wire types optional, no warnings"),
    (WIRE_ENFORCEMENT_WARN, "Warn — problems flagged, nothing blocked"),
    (WIRE_ENFORCEMENT_STRICT, "Strict — problems block changes and harness lengths"),
]


# What each setting is called in the undo history ("Project Settings — ambient temperature").
_SETTING_WORDS = {"company_name": "company", "company_logo_png": "logo", "wire_enforcement": "wire rules",
                  "ambient_temp_c": "ambient temperature", "splice_bom_threshold_mm2": "splice BOM threshold",
                  "subsegment_lengths": "sub-segment lengths", "default_jumper_length_mm": "jumper length",
                  "wire_end_allowance_mm": "wire end allowance", "bom_length_unit": "BOM length unit"}


class ProjectSettingsDialog(QDialog):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"{APP_NAME} — Project Settings")
        self.setModal(True)
        self.setMinimumWidth(460)
        self.changed = False
        self.renamed = False
        self.changed_words: list[str] = []      # what was changed, for the undo history ("customer")

        # ── The project's name: the window title, and on every export ────────
        from app.models.project import project
        name_form = QFormLayout()
        self._name = QLineEdit(project.name)
        self._name.setToolTip("Shown in the window title and on exports (file names, headers). "
                              "The project file keeps its own file name.")
        name_form.addRow("Project name:", self._name)

        # ── Company, shown on the exports (per project) ──────────────────────
        from app.exports.logo import decode
        company = QGroupBox("Company (shown on exported BOMs and reports)")
        cform = QFormLayout(company)
        self._company = QLineEdit(str(db.get_project_setting("company_name", "") or ""))
        self._company.setPlaceholderText("e.g. Dendrite Engineering GmbH")
        cform.addRow("Company name:", self._company)
        self._logo_png: bytes | None = decode(str(db.get_project_setting("company_logo_png", "") or ""))
        self._logo_preview = QLabel()
        self._logo_preview.setMinimumSize(160, 44)
        self._logo_preview.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        choose = QPushButton("Choose Logo…")
        choose.clicked.connect(self._choose_logo)
        self._remove_logo = QPushButton("Remove")
        self._remove_logo.clicked.connect(self._clear_logo)
        logo_row = QHBoxLayout()
        logo_row.addWidget(self._logo_preview, 1)
        logo_row.addWidget(choose)
        logo_row.addWidget(self._remove_logo)
        cform.addRow("Logo:", logo_row)
        self._show_logo()

        # ── The title block's project fields (§159; also in Sheet → Title Block…) ──
        from app.database import title_block as tb
        fields = tb.project_fields()
        block = QGroupBox("Title block (shown on every sheet)")
        bform = QFormLayout(block)
        self._block_edits: dict[str, QLineEdit] = {}
        for field, text in (("project_number", "Project number:"), ("customer", "Customer:"),
                            ("vehicle_type", "Vehicle type:"), ("standard", "Standard:")):
            box = QLineEdit(fields[field])
            box.setMaxLength(tb.MAX_LENGTH)
            self._block_edits[field] = box
            bform.addRow(text, box)
        self._block_box = block

        form = QFormLayout()
        self._enforcement = QComboBox()
        for key, text in _ENFORCEMENT:
            self._enforcement.addItem(text, key)
        current = (db.get_project_setting("wire_enforcement", WIRE_ENFORCEMENT_WARN) or "").lower()
        self._enforcement.setCurrentIndex(max(self._enforcement.findData(current), 0))
        form.addRow("Wire type enforcement:", self._enforcement)

        self._ambient = QDoubleSpinBox()
        self._ambient.setRange(-60.0, 200.0)
        self._ambient.setDecimals(1)
        self._ambient.setSuffix(" °C")
        try:
            self._ambient.setValue(float(db.get_project_setting("ambient_temp_c", DEFAULT_AMBIENT_TEMP_C)))
        except (TypeError, ValueError):
            self._ambient.setValue(DEFAULT_AMBIENT_TEMP_C)
        form.addRow("Ambient temperature:", self._ambient)

        self._threshold = QDoubleSpinBox()
        self._threshold.setRange(0.0, 1000.0)
        self._threshold.setDecimals(2)
        self._threshold.setSuffix(" mm²")
        try:
            self._threshold.setValue(float(db.get_project_setting("splice_bom_threshold_mm2", 10.0)))
        except (TypeError, ValueError):
            self._threshold.setValue(10.0)
        form.addRow("Splice BOM threshold:", self._threshold)

        self._subseg = QComboBox()
        self._subseg.addItem("Enforce — sub-segments always add up to the split segment", "enforce")
        self._subseg.addItem("Warn — sub-segments typed freely, DRC warns on a mismatch", "warn")
        mode = (db.get_project_setting("subsegment_lengths", "enforce") or "").lower()
        self._subseg.setCurrentIndex(max(self._subseg.findData(mode), 0))
        form.addRow("Sub-segment lengths:", self._subseg)

        self._jumper = QDoubleSpinBox()
        self._jumper.setRange(1.0, 100000.0)
        self._jumper.setDecimals(1)
        self._jumper.setSuffix(" mm")
        try:
            self._jumper.setValue(float(db.get_project_setting("default_jumper_length_mm",
                                                               DEFAULT_JUMPER_LENGTH_MM)))
        except (TypeError, ValueError):
            self._jumper.setValue(DEFAULT_JUMPER_LENGTH_MM)
        form.addRow("Default jumper length:", self._jumper)

        self._allowance = QDoubleSpinBox()
        self._allowance.setRange(0.0, 1000.0)
        self._allowance.setDecimals(1)
        self._allowance.setSuffix(" mm")
        try:
            self._allowance.setValue(float(db.get_project_setting("wire_end_allowance_mm", 0) or 0))
        except (TypeError, ValueError):
            self._allowance.setValue(0.0)
        form.addRow("Wire end allowance:", self._allowance)

        self._unit = QComboBox()
        for key, text in (("mm", "mm"), ("cm", "cm"), ("m", "m")):
            self._unit.addItem(text, key)
        unit = (db.get_project_setting("bom_length_unit", "mm") or "mm").lower()
        self._unit.setCurrentIndex(max(self._unit.findData(unit), 0))
        form.addRow("BOM length unit:", self._unit)

        # Fixed lines, no word wrap: wrapped labels do not size dialogs reliably.
        note = QLabel(
            "Enforcement decides how wire problems (no wire type, terminal out of\n"
            "range, over capacity) are treated in Wire Properties, the Wire Type\n"
            "tool, the Net List and DRC. In Strict, harness wire lengths are only\n"
            "calculated once every wire of the harness has a wire type.\n"
            "\n"
            "Ambient temperature is used to derate wire current capacity.\n"
            "\n"
            "A splice whose wires total MORE than the BOM threshold is a BOM item;\n"
            "at or below it, a consumable.\n"
            "Sub-segment lengths: how the sub-segments of a segment split by splices\n"
            "behave when one of them is changed.\n"
            "\n"
            "A jumper (both ends on one connector) gets the default jumper length,\n"
            "flagged \"Default — verify\" until its own length is typed.\n"
            "\n"
            "Wire end allowance: extra length per wire end (stripping, crimping,\n"
            "service loop), added to the wire lengths in the BOM only.")
        note.setStyleSheet("color: grey;")

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok
                                   | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(name_form)
        layout.addWidget(company)
        layout.addWidget(self._block_box)
        layout.addLayout(form)
        layout.addWidget(note)
        layout.addWidget(buttons)
        self._opened_with = self._setting_values()   # what the boxes showed: only real changes are named

    def _setting_values(self) -> dict[str, str]:
        from app.exports.logo import encode
        return {"company_name": self._company.text().strip(),
                "company_logo_png": encode(self._logo_png) if self._logo_png else "",
                "wire_enforcement": self._enforcement.currentData(),
                "ambient_temp_c": f"{self._ambient.value():g}",
                "splice_bom_threshold_mm2": f"{self._threshold.value():g}",
                "subsegment_lengths": self._subseg.currentData(),
                "default_jumper_length_mm": f"{self._jumper.value():g}",
                "wire_end_allowance_mm": f"{self._allowance.value():g}",
                "bom_length_unit": self._unit.currentData()}

    def _show_logo(self) -> None:
        pix = QPixmap()
        if self._logo_png and pix.loadFromData(self._logo_png):
            self._logo_preview.setPixmap(pix.scaledToHeight(40, Qt.TransformationMode.SmoothTransformation))
        else:
            self._logo_preview.setPixmap(QPixmap())
            self._logo_preview.setText("No logo")
        self._remove_logo.setEnabled(self._logo_png is not None)

    def _choose_logo(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Company Logo", "", "Images (*.png *.jpg *.jpeg *.svg)")
        if path:
            self.set_logo_file(Path(path))

    def set_logo_file(self, path: Path) -> bool:
        """Use this image file as the logo (stored in the project as PNG)."""
        from app.exports.logo import logo_png_from_file
        try:
            self._logo_png = logo_png_from_file(path)
        except ValueError as exc:
            QMessageBox.warning(self, "Company Logo", str(exc))
            return False
        self._show_logo()
        return True

    def _clear_logo(self) -> None:
        self._logo_png = None
        self._show_logo()

    def _accept(self) -> None:
        from app.models.project import project
        name = self._name.text().strip()
        if not name:
            QMessageBox.warning(self, "Project name", "The project needs a name.")
            return
        if name != project.name:
            project.name = name
            self.renamed = self.changed = True
            self.changed_words.append("name")
        new = self._setting_values()
        for key, value in new.items():
            if str(db.get_project_setting(key, "")) != value:
                db.set_project_setting(key, value)
                self.changed = True
                if value != self._opened_with[key]:      # (not a default written down for the first time)
                    self.changed_words.append(_SETTING_WORDS[key])
        from app.database import title_block as tb
        fields = tb.set_project_fields(**{f: e.text() for f, e in self._block_edits.items()})
        if fields:
            self.changed = True
            self.changed_words += [tb.FIELD_WORDS[f] for f in fields]
        self.accept()
