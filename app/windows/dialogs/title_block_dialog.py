# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — the Title Block dialog (Phase 11a, design log §159) and
Preferences (this computer's user name, written into "Drawn by" on new sheets).

Double-click the title block, or Sheet → Title Block…: the sheet's fields
(title, drawn / checked / approved by with their dates, whether the title
block and the frame are shown) and the project's (company, logo, project
number, customer, vehicle type, standard), which every sheet shows.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QCheckBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QGroupBox, QHBoxLayout, QLabel,
    QLineEdit, QMessageBox, QPushButton, QVBoxLayout, QWidget,
)

from app.database import title_block as tb
from app.database.connection import db
from app.utils.constants import APP_NAME
from app.utils.settings import set_user_name, user_name


class TitleBlockDialog(QDialog):
    def __init__(self, sheet_id: int, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        from app.exports.logo import decode
        self.sheet_id = sheet_id
        self.changed = False
        row = db.fetchone("SELECT name FROM sheets WHERE id = ?", (sheet_id,))
        name = row["name"] if row else ""
        self.setWindowTitle(f"{APP_NAME} — Title Block")
        self.setModal(True)
        self.setMinimumWidth(520)

        # ── This sheet ────────────────────────────────────────────────────────
        sheet_values = tb.sheet_fields(sheet_id)
        shown = tb.values(sheet_id)
        block_on, frame_on = tb.shown(sheet_id)
        sheet_box = QGroupBox(f"This sheet — {name}")
        form = QFormLayout(sheet_box)
        self._edits: dict[str, QLineEdit] = {}

        def edit(field: str, placeholder: str = "") -> QLineEdit:
            box = QLineEdit(sheet_values[field])
            box.setMaxLength(tb.MAX_LENGTH)
            box.setPlaceholderText(placeholder)
            self._edits[field] = box
            return box

        title_edit = edit("title", f"{name}  (the sheet's name)")
        title_edit.setToolTip(f"At most {tb.MAX_LENGTH} characters. A long title is drawn smaller to fit its box.")
        form.addRow("Title:", title_edit)
        limit = QLabel(f"At most {tb.MAX_LENGTH} characters — a long title is drawn smaller to fit its box.")
        limit.setStyleSheet("color: grey;")
        form.addRow("", limit)
        mine = user_name()
        for who, date, text in (("drawn_by", "drawn_date", "Drawn by:"), ("checked_by", "checked_date", "Checked by:"),
                                ("approved_by", "approved_date", "Approved by:")):
            line = QHBoxLayout()
            line.addWidget(edit(who, mine if who == "drawn_by" and not sheet_values[who] else ""), 3)
            line.addWidget(QLabel("Date:"))
            line.addWidget(edit(date, shown.get("drawn_date", "") if date == "drawn_date" else "e.g. 2026-11-12"), 2)
            form.addRow(text, line)
        self._show_block = QCheckBox("Show the title block on this sheet")
        self._show_block.setChecked(block_on)
        self._show_block.setToolTip("Sheets made before title blocks existed start without one. "
                                    "Nothing can be placed where the title block is.")
        self._show_frame = QCheckBox("Show the frame and its zones")
        self._show_frame.setChecked(frame_on)
        self._show_frame.setToolTip("Off for draft work. Zone references on sheet ports keep working.")
        form.addRow("", self._show_block)
        form.addRow("", self._show_frame)

        # ── The project ──────────────────────────────────────────────────────
        project_values = tb.project_fields()
        project_box = QGroupBox("Project — shown on every sheet")
        pform = QFormLayout(project_box)
        self._project_edits: dict[str, QLineEdit] = {}
        for field, text in (("company", "Company:"), ("project_number", "Project number:"),
                            ("customer", "Customer:"), ("vehicle_type", "Vehicle type:"),
                            ("standard", "Standard:")):
            box = QLineEdit(project_values[field])
            box.setMaxLength(tb.MAX_LENGTH)
            self._project_edits[field] = box
            pform.addRow(text, box)
        self._logo_png: bytes | None = decode(str(db.get_project_setting("company_logo_png", "") or ""))
        self._logo_was = self._logo_png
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
        pform.addRow("Logo:", logo_row)
        self._show_logo()
        from PySide6.QtWidgets import QComboBox
        self._layout = QComboBox()
        for key, text in tb.layout_choices().items():           # with the project's company frames (§164)
            self._layout.addItem(text, key)
        self._layout.setCurrentIndex(max(0, self._layout.findData(tb.layout_choice())))
        self._layout.setToolTip("For every sheet of the project (also in Sheet → Revision Settings…). "
                                "Company frames are made in Project → Company Frames….")
        pform.addRow("Layout:", self._layout)
        note = QLabel("The project's name is set in File → Project Settings…; the sheet's number in the "
                      "Sheet tree; the revision with Release Revision (Phase 11b).")
        note.setWordWrap(True)
        note.setStyleSheet("color: grey;")

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)
        # ── Custom fields, for a company frame (§164) ────────────────────────
        self._custom_box = QGroupBox("Custom fields — shown where a company frame has them")
        self._custom_form = QFormLayout(self._custom_box)
        self._custom_edits: dict[str, QLineEdit] = {}
        self._fill_custom()

        layout = QVBoxLayout(self)
        layout.addWidget(sheet_box)
        layout.addWidget(project_box)
        layout.addWidget(self._custom_box)
        layout.addWidget(note)
        layout.addWidget(buttons)

    # ── Custom fields ─────────────────────────────────────────────────────────

    def _fill_custom(self) -> None:
        from app.database import company_frames as cf
        typed = {k: e.text() for k, e in self._custom_edits.items()}
        while self._custom_form.rowCount():
            self._custom_form.removeRow(0)
        self._custom_edits = {}
        values = cf.custom_values(self.sheet_id)
        for f in cf.custom_fields():
            box = QLineEdit(typed.get(f.key, values.get(f.key, "")))
            box.setMaxLength(120)
            box.setToolTip(f"{{{f.key}}} in a company frame — "
                           + ("this sheet's own value" if f.per_sheet else "the same on every sheet"))
            self._custom_edits[f.key] = box
            self._custom_form.addRow(f"{f.label}" + (" (this sheet):" if f.per_sheet else ":"), box)
        define = QPushButton("Define Fields…")
        define.setAutoDefault(False)
        define.setToolTip("The project's own fields, e.g. a drawing number per sheet or a department")
        define.clicked.connect(self._define_custom)
        self._custom_form.addRow("" if self._custom_edits else "None yet:", define)

    def _define_custom(self) -> None:
        dlg = CustomFieldsDialog(self)
        if dlg.exec() == CustomFieldsDialog.DialogCode.Accepted:
            self._custom_changed = True
            self._fill_custom()

    # ── Logo ──────────────────────────────────────────────────────────────────

    def _show_logo(self) -> None:
        if self._logo_png:
            pixmap = QPixmap()
            pixmap.loadFromData(self._logo_png)
            self._logo_preview.setPixmap(pixmap.scaledToHeight(40, Qt.TransformationMode.SmoothTransformation))
        else:
            self._logo_preview.setPixmap(QPixmap())
            self._logo_preview.setText("(none)")
        self._remove_logo.setEnabled(bool(self._logo_png))

    def _choose_logo(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Choose Logo", "", "Images (*.png *.jpg *.jpeg *.svg)")
        if path:
            self.set_logo_file(Path(path))

    def set_logo_file(self, path: Path) -> bool:
        from app.exports.logo import logo_png_from_file
        try:
            self._logo_png = logo_png_from_file(path)
        except ValueError as exc:
            QMessageBox.warning(self, "Logo", str(exc))
            return False
        self._show_logo()
        return True

    def _clear_logo(self) -> None:
        self._logo_png = None
        self._show_logo()

    # ── OK ────────────────────────────────────────────────────────────────────

    def _accept(self) -> None:
        from app.exports.logo import encode
        try:
            changed = tb.set_sheet_fields(self.sheet_id, **{f: e.text() for f, e in self._edits.items()})
            changed += tb.set_project_fields(**{f: e.text() for f, e in self._project_edits.items()})
        except ValueError as exc:
            QMessageBox.warning(self, "Title Block", str(exc))
            return
        if self._logo_png != self._logo_was:
            db.set_project_setting("company_logo_png", encode(self._logo_png) if self._logo_png else "")
            changed.append("logo")
        if self._layout.currentData() != tb.layout_choice():
            tb.set_layout(self._layout.currentData())
            changed.append("layout")
        from app.database import company_frames as cf
        if cf.set_custom_values({k: e.text() for k, e in self._custom_edits.items()}, self.sheet_id) \
                or getattr(self, "_custom_changed", False):
            changed.append("custom fields")
        block_on, frame_on = tb.shown(self.sheet_id)
        if (self._show_block.isChecked(), self._show_frame.isChecked()) != (block_on, frame_on):
            tb.set_shown(self.sheet_id, self._show_block.isChecked(), self._show_frame.isChecked())
            changed.append("shown")
        self.changed = bool(changed)
        self.accept()


class CustomFieldsDialog(QDialog):
    """The project's custom title block fields (§164): a name ({DRAWING_NO}), a label, per sheet or not."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        from PySide6.QtWidgets import QHeaderView, QTableWidget

        from app.database import company_frames as cf
        self.setWindowTitle(f"{APP_NAME} — Custom Fields")
        self.setMinimumSize(520, 320)
        lay = QVBoxLayout(self)
        note = QLabel("Fields of your own for a company frame. Type the name in braces in the frame — {DRAWING_NO} — "
                      "or place it with the Field tool; fill the values in Sheet → Title Block…. "
                      "\"A value per sheet\": each sheet has its own (a drawing number); otherwise one value "
                      "for the whole project (a department).")
        note.setWordWrap(True)
        lay.addWidget(note)
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["Name", "Label", "A value per sheet"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        lay.addWidget(self.table, 1)
        row = QHBoxLayout()
        add, remove = QPushButton("Add"), QPushButton("Remove")
        for b in (add, remove):
            b.setAutoDefault(False)
            row.addWidget(b)
        add.clicked.connect(lambda: self.add_row("", "", False))
        remove.clicked.connect(lambda: self.table.removeRow(self.table.currentRow()) if self.table.currentRow() >= 0
                               else None)
        row.addStretch()
        lay.addLayout(row)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)
        lay.addWidget(buttons)
        for f in cf.custom_fields():
            self.add_row(f.key, f.label, f.per_sheet)

    def add_row(self, key: str, label: str, per_sheet: bool) -> None:
        from PySide6.QtWidgets import QTableWidgetItem
        r = self.table.rowCount()
        self.table.insertRow(r)
        self.table.setItem(r, 0, QTableWidgetItem(key))
        self.table.setItem(r, 1, QTableWidgetItem(label))
        tick = QCheckBox()
        tick.setChecked(per_sheet)
        self.table.setCellWidget(r, 2, tick)

    def fields(self) -> list:
        from app.database import company_frames as cf
        out = []
        for r in range(self.table.rowCount()):
            k, t = self.table.item(r, 0), self.table.item(r, 1)
            key = k.text().strip() if k is not None else ""
            label = t.text().strip() if t is not None else ""
            tick = self.table.cellWidget(r, 2)
            if key or label:
                out.append(cf.CustomField(key or label, label, isinstance(tick, QCheckBox) and tick.isChecked()))
        return out

    def _accept(self) -> None:
        from app.database import company_frames as cf
        try:
            cf.set_custom_fields(self.fields())
        except cf.FrameRefused as exc:
            QMessageBox.warning(self, "Custom Fields", str(exc))
            return
        self.accept()


class PreferencesDialog(QDialog):
    """Preferences of this computer's user (not stored in a project)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"{APP_NAME} — Preferences")
        self.setModal(True)
        self.setMinimumWidth(420)
        self._name = QLineEdit(user_name())
        self._name.setMaxLength(tb.MAX_LENGTH)
        self._name.setPlaceholderText("e.g. J. Smith")
        self._name.setToolTip('Written into "Drawn by" in the title block of every sheet you create.')
        form = QFormLayout()
        form.addRow("Your name:", self._name)
        note = QLabel('Written into "Drawn by" on the sheets you create. Kept on this computer, not in the project.')
        note.setWordWrap(True)
        note.setStyleSheet("color: grey;")
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(note)
        layout.addWidget(buttons)

    def _accept(self) -> None:
        set_user_name(self._name.text())
        self.accept()
