# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — Export Reports dialog (File → Export Reports…, the Navigator's
Export… buttons; design log §105).

Tick the harnesses to export (and Infrastructure). Each harness gives a BOM
workbook (Components, Wire List) and a Manufacturing workbook (Wire List,
Connector Pin Table, Unconnected Pins, Unassigned, Connections, Design Rules,
Segments): separate files for every harness. Infrastructure: All Devices and
a worksheet per section. As Excel, CSV (one file per worksheet; European
Excel settings) or PDF, into the chosen folder (default: Exports next to the
project file).
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QButtonGroup, QCheckBox, QDialog, QDialogButtonBox, QFileDialog, QFrame, QGroupBox, QHBoxLayout, QLabel,
    QLineEdit, QMessageBox, QPushButton, QRadioButton, QScrollArea, QVBoxLayout, QWidget,
)

from app.database.connection import db
from app.exports import run
from app.utils.constants import APP_NAME


class ExportDialog(QDialog):
    def __init__(self, parent: QWidget | None = None, harness_id: int | None = None,
                 infrastructure: bool = False) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"{APP_NAME} — Export Reports")
        self.setMinimumWidth(560)
        self.written: list[Path] = []

        # ── What ──────────────────────────────────────────────────────────────
        what = QGroupBox("Export")
        wl = QVBoxLayout(what)
        # Real check boxes, not checkable list rows: the macOS style hardly draws an
        # unticked box in a list except on the current row (reported).
        self._targets: list[tuple[QCheckBox, tuple[str, int]]] = []
        inner = QWidget()
        rows = QVBoxLayout(inner)
        rows.setContentsMargins(6, 4, 6, 4)
        rows.setSpacing(4)
        for r in db.fetchall("SELECT id, name FROM harnesses ORDER BY order_index, name"):
            box = QCheckBox(f"Harness — {r['name']}")
            box.setChecked(r["id"] == harness_id)
            self._targets.append((box, ("harness", r["id"])))
        infra = QCheckBox("Infrastructure — all devices, a worksheet per section")
        infra.setChecked(infrastructure)
        self._targets.append((infra, ("infrastructure", 0)))
        for box, _what in self._targets:
            box.toggled.connect(lambda _on: self._update())
            rows.addWidget(box)
        rows.addStretch()
        scroll = QScrollArea()
        scroll.setWidget(inner)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.StyledPanel)
        scroll.setMinimumHeight(min(150, 30 + 26 * len(self._targets)))
        wl.addWidget(scroll)
        sel = QHBoxLayout()
        all_btn = QPushButton("All Harnesses")
        all_btn.clicked.connect(lambda: self._check_harnesses(True))
        none_btn = QPushButton("None")
        none_btn.clicked.connect(lambda: self._check_harnesses(False))
        sel.addWidget(all_btn)
        sel.addWidget(none_btn)
        sel.addStretch()
        wl.addLayout(sel)

        books = QGroupBox("Workbooks for each harness")
        bl = QVBoxLayout(books)
        self._bom = QCheckBox("BOM — Components, Wire List")
        self._bom.setChecked(True)
        self._manufacturing = QCheckBox("Manufacturing — Wire List, Connector Pin Table, Unconnected Pins,\n"
                                        "Unassigned, Connections, Design Rules, Segments")
        self._manufacturing.setChecked(True)
        for box in (self._bom, self._manufacturing):
            box.toggled.connect(lambda _on: self._update())
            bl.addWidget(box)

        # ── How ───────────────────────────────────────────────────────────────
        fmt = QGroupBox("Format")
        fl = QVBoxLayout(fmt)
        self._format = QButtonGroup(self)
        self._format_buttons: dict[str, QRadioButton] = {}
        for i, (key, text) in enumerate(run.FORMATS.items()):
            button = QRadioButton(text)
            button.setProperty("format", key)
            self._format.addButton(button, i)
            self._format_buttons[key] = button
            fl.addWidget(button)
        self._format_buttons[run.XLSX].setChecked(True)
        self._pieces = QCheckBox("Include what each BOM line counts (W001 950 mm, X1:1 …)")
        self._pieces.setChecked(True)
        fl.addWidget(self._pieces)
        self._format.buttonToggled.connect(self._on_format)

        folder_row = QHBoxLayout()
        self._folder = QLineEdit(str(run.default_folder()))
        browse = QPushButton("Browse…")
        browse.clicked.connect(self._browse)
        folder_row.addWidget(QLabel("Folder:"))
        folder_row.addWidget(self._folder, 1)
        folder_row.addWidget(browse)

        self._company_note = QLabel("")
        self._company_note.setStyleSheet("color: grey;")
        if not str(db.get_project_setting("company_name", "") or ""):
            self._company_note.setText("No company name or logo yet: File → Project Settings… "
                                       "(shown at the top of every export).")
        self._summary = QLabel("")

        self._buttons = QDialogButtonBox()
        self._export_btn = self._buttons.addButton("Export", QDialogButtonBox.ButtonRole.AcceptRole)
        self._buttons.addButton(QDialogButtonBox.StandardButton.Close)
        self._export_btn.clicked.connect(self._export)
        self._buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addWidget(what)
        layout.addWidget(books)
        layout.addWidget(fmt)
        layout.addLayout(folder_row)
        layout.addWidget(self._company_note)
        layout.addWidget(self._summary)
        layout.addWidget(self._buttons)
        self._update()

    # ── State ─────────────────────────────────────────────────────────────────

    def choice(self) -> run.Choice:
        harnesses, infra = [], False
        for box, (kind, ident) in self._targets:
            if not box.isChecked():
                continue
            if kind == "harness":
                harnesses.append(ident)
            else:
                infra = True
        books = {name for name, box in ((run.BOM, self._bom), (run.MANUFACTURING, self._manufacturing))
                 if box.isChecked()}
        return run.Choice(harnesses, books, infra)

    def fmt(self) -> str:
        button = self._format.checkedButton()
        return str(button.property("format")) if button is not None else run.XLSX

    def set_format(self, key: str) -> None:
        self._format_buttons[key].setChecked(True)

    def _check_harnesses(self, on: bool) -> None:
        for box, (kind, _ident) in self._targets:
            if kind == "harness":
                box.setChecked(on)

    def _on_format(self, _button, checked: bool) -> None:
        if checked:          # CSV: totals only by default (one line per part); Excel / PDF: with pieces
            self._pieces.setChecked(self.fmt() != run.CSV)
            self._update()

    def _update(self) -> None:
        choice = self.choice()
        n = len(run.planned_files(choice, self.fmt(), Path(self._folder.text()))) if self._has_work(choice) else 0
        self._summary.setText(f"{n} file{'s' if n != 1 else ''} will be written." if n else
                              "Tick a harness (with a workbook) or Infrastructure.")
        self._export_btn.setEnabled(n > 0)

    @staticmethod
    def _has_work(choice: run.Choice) -> bool:
        return bool((choice.harnesses and choice.workbooks) or choice.infrastructure)

    def _browse(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Export to Folder", self._folder.text())
        if folder:
            self._folder.setText(folder)

    # ── Export ────────────────────────────────────────────────────────────────

    def _ask_replace(self, existing: list[Path]) -> bool:
        names = "\n".join(p.name for p in existing[:6]) + ("\n…" if len(existing) > 6 else "")
        reply = QMessageBox.question(
            self, "Export Reports", f"{len(existing)} of these files already exist:\n\n{names}\n\nReplace them?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel)
        return reply == QMessageBox.StandardButton.Yes

    def _show_done(self, files: list[Path], folder: Path) -> None:
        box = QMessageBox(self)
        box.setWindowTitle("Export Reports")
        box.setText(f"{len(files)} file{'s' if len(files) != 1 else ''} written to\n{folder}")
        box.setDetailedText("\n".join(p.name for p in files))
        open_btn = box.addButton("Open Folder", QMessageBox.ButtonRole.ActionRole)
        box.addButton(QMessageBox.StandardButton.Close)
        box.exec()
        if box.clickedButton() is open_btn:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))

    def _export(self) -> None:
        choice, fmt = self.choice(), self.fmt()
        folder = Path(self._folder.text()).expanduser()
        if not self._has_work(choice):
            return
        existing = [p for p in run.planned_files(choice, fmt, folder) if p.exists()]
        if existing and not self._ask_replace(existing):
            return
        try:
            self.written = run.export(choice, fmt, folder, self._pieces.isChecked())
        except OSError as exc:
            QMessageBox.critical(self, "Export Reports", f"Could not write the files:\n{exc}")
            return
        self._show_done(self.written, folder)
        self.accept()
