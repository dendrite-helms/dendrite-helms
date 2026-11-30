# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — New Sheet dialog.

A harness sheet shows exactly one harness, chosen here (or created here),
and is either drawn at 1:1 on a custom-size sheet or not to scale on A1–A4.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox,
    QFormLayout, QGroupBox, QHBoxLayout, QInputDialog, QLabel, QLineEdit,
    QMessageBox, QRadioButton, QVBoxLayout, QWidget,
)

from app.utils.constants import APP_NAME, SHEET_TYPE_HARNESS, SHEET_TYPE_LOGICAL
from app.utils.page_sizes import A1, A2, A3, A4, STANDARD_SIZES, PageSize, make_custom_size

# Harness sheets: A1–A4 are drawn not to scale; custom sizes (including the
# harness-table formats) are drawn at 1:1.
HARNESS_SIZES: list[PageSize] = [A4, A3, A2, A1] + [s for s in STANDARD_SIZES if s.is_custom]
_NEW_HARNESS = "new"


def _landscape(size: PageSize) -> PageSize:
    """The size turned landscape, under its own name ("A4", 297 × 210)."""
    if size.width_mm >= size.height_mm:
        return size
    return PageSize(size.name, size.height_mm, size.width_mm, size.is_custom)


class NewSheetDialog(QDialog):
    """Modal dialog to configure a new sheet."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"{APP_NAME} — New Sheet")
        self.setMinimumWidth(420)
        self.setModal(True)

        # ── Sheet name ────────────────────────────────────────────────────────
        self._name_edit = QLineEdit("Sheet 1")
        self._name_edit.selectAll()
        # ── Sheet number (§120): the next after the last sheet's, any text ────
        from app.database.sheet_numbers import MAX_LENGTH, next_sheet_number
        try:
            suggested = next_sheet_number()
        except Exception:          # no project open (tests of the plain dialog)
            suggested = "1"
        self._number_edit = QLineEdit(suggested)
        self._number_edit.setMaxLength(MAX_LENGTH)
        self._number_edit.setToolTip("Shown in the Sheet tree, the sheet frame and the zone references "
                                     "of ports (e.g. 1, A_01, 01_A1). Unique in the project.")

        # ── Sheet type ────────────────────────────────────────────────────────
        self._logical_radio  = QRadioButton("Logical")
        self._harness_radio  = QRadioButton("Harness")
        self._logical_radio.setChecked(True)
        self._harness_radio.toggled.connect(self._on_type_changed)

        type_row = QHBoxLayout()
        type_row.addWidget(self._logical_radio)
        type_row.addWidget(self._harness_radio)
        type_row.addStretch()

        # ── Harness (harness sheets only) ─────────────────────────────────────
        from app.database.harness_queries import harnesses_without_sheet
        self._harness_combo = QComboBox()
        for hid, name in harnesses_without_sheet():
            self._harness_combo.addItem(name, hid)
        self._harness_combo.addItem("New harness…", _NEW_HARNESS)
        self._harness_label = QLabel("Harness:")
        self._scale_note = QLabel()
        self._scale_note.setStyleSheet("color: grey;")
        self._created_harness_id: int | None = None

        # ── Page size ─────────────────────────────────────────────────────────
        self._size_combo = QComboBox()
        self._fill_sizes()
        self._size_combo.currentIndexChanged.connect(self._on_size_changed)

        # Custom size inputs
        self._custom_w = QDoubleSpinBox()
        self._custom_w.setRange(10, 50000)
        self._custom_w.setValue(210)
        self._custom_w.setSuffix(" mm")
        self._custom_w.setDecimals(1)

        self._custom_h = QDoubleSpinBox()
        self._custom_h.setRange(10, 50000)
        self._custom_h.setValue(297)
        self._custom_h.setSuffix(" mm")
        self._custom_h.setDecimals(1)

        self._custom_box = QGroupBox("Custom dimensions")
        custom_form = QFormLayout(self._custom_box)
        custom_form.addRow("Width:", self._custom_w)
        custom_form.addRow("Height:", self._custom_h)
        self._swap_note = QLabel()
        self._swap_note.setStyleSheet("color: grey;")
        custom_form.addRow("", self._swap_note)
        self._custom_w.valueChanged.connect(self._on_custom_changed)
        self._custom_h.valueChanged.connect(self._on_custom_changed)
        self._custom_w.setValue(297)
        self._custom_h.setValue(210)
        self._custom_box.setVisible(False)

        # ── Form layout ───────────────────────────────────────────────────────
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        form.addRow("Sheet name:", self._name_edit)
        form.addRow("Sheet number:", self._number_edit)
        form.addRow("Sheet type:", type_row)
        form.addRow(self._harness_label, self._harness_combo)
        form.addRow("Page size:", self._size_combo)
        form.addRow("", self._scale_note)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok |
            QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(self._custom_box)
        layout.addWidget(buttons)
        self._on_type_changed()

    # ── Properties ────────────────────────────────────────────────────────────

    @property
    def sheet_name(self) -> str:
        return self._name_edit.text().strip() or "Sheet"

    @property
    def sheet_number(self) -> str:
        return self._number_edit.text().strip()

    @property
    def sheet_type(self) -> str:
        return SHEET_TYPE_LOGICAL if self._logical_radio.isChecked() else SHEET_TYPE_HARNESS

    @property
    def harness_id(self) -> int | None:
        """The harness a harness sheet shows (None for a logical sheet)."""
        if self.sheet_type != SHEET_TYPE_HARNESS:
            return None
        data = self._harness_combo.currentData()
        return self._created_harness_id if data == _NEW_HARNESS else data

    @property
    def true_scale(self) -> bool:
        """Harness sheets on custom sizes are drawn at 1:1."""
        return self.sheet_type == SHEET_TYPE_HARNESS and self.page_size.is_custom

    @property
    def page_size(self) -> PageSize:
        data = self._size_combo.currentData()
        if data is None:
            w, h = self._custom_w.value(), self._custom_h.value()
            return make_custom_size("Custom", max(w, h), min(w, h))    # taller than wide: swapped (§156)
        return data

    # ── Slots ─────────────────────────────────────────────────────────────────

    def _fill_sizes(self) -> None:
        harness = self._harness_radio.isChecked()
        self._size_combo.blockSignals(True)
        self._size_combo.clear()
        for s in (HARNESS_SIZES if harness else STANDARD_SIZES):
            s = _landscape(s)                       # every new sheet is landscape (§156)
            suffix = ("  — 1:1" if s.is_custom else "  — not to scale") if harness else ""
            self._size_combo.addItem(str(s) + suffix, s)
        self._size_combo.addItem("Custom…  — 1:1" if harness else "Custom…", None)
        self._size_combo.blockSignals(False)

    def _on_custom_changed(self, *_args) -> None:
        w, h = self._custom_w.value(), self._custom_h.value()
        self._swap_note.setText(f"Sheets are landscape: created as {h:g} × {w:g} mm." if h > w else "")

    def _on_type_changed(self, *_args) -> None:
        harness = self._harness_radio.isChecked()
        self._harness_label.setVisible(harness)
        self._harness_combo.setVisible(harness)
        self._fill_sizes()
        self._on_size_changed(0)

    def _on_size_changed(self, _index: int) -> None:
        is_custom = self._size_combo.currentData() is None
        self._custom_box.setVisible(is_custom)
        if self._harness_radio.isChecked():
            self._scale_note.setText(
                "Drawn at 1:1 — the drawing can be checked against typed lengths."
                if self.page_size.is_custom else
                "Not to scale — segment lengths are typed.")
            self._scale_note.setVisible(True)
        else:
            self._scale_note.setVisible(False)
        self.adjustSize()

    def _accept(self) -> None:
        """A harness sheet needs a harness; "New harness…" creates one now. The number must be free."""
        if self.sheet_number:
            from app.database.sheet_numbers import sheet_with_number
            other = sheet_with_number(self.sheet_number, set())
            if other is not None:
                QMessageBox.warning(self, "New Sheet", f"Sheet '{other}' already has the number "
                                    f"{self.sheet_number}.")
                self._number_edit.setFocus()
                return
        if (self.sheet_type == SHEET_TYPE_HARNESS
                and self._harness_combo.currentData() == _NEW_HARNESS
                and self._created_harness_id is None):
            name, ok = QInputDialog.getText(self, "New Harness", "Harness name:")
            if not ok or not name.strip():
                return
            from app.database.instance_queries import create_harness
            from app.models.instance import HarnessData
            try:
                self._created_harness_id = create_harness(HarnessData(name=name.strip()))
            except Exception as exc:
                QMessageBox.warning(self, "New Harness", str(exc))
                return
        self.accept()
