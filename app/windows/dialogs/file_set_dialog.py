# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — harness file sets (Phase 11c part 3, design log §162 point 8c).

FileSetOptions   what a file set holds: the report formats, Manufacturing,
                 how a harness sheet of no standard size comes out, joined
                 into one PDF or not — shared with Release Project Version
FileSetDialog    File → Export Harness File Sets…: the ticked harnesses, each
                 into a folder "‹Project› – ‹Harness›" in Exports
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFrame, QGroupBox, QHBoxLayout, QLabel,
    QLineEdit, QMessageBox, QPushButton, QScrollArea, QVBoxLayout, QWidget,
)

from app.database.connection import db
from app.exports import fileset, run
from app.exports import sheet_pages as sp
from app.utils.constants import APP_NAME
from app.utils.settings import app_settings

_MODES = ((sp.SIZE, "1:1 at sheet size"), (sp.FIT, "Fit to page (A3)"), (sp.TILES, "1:1 tiles (A4)"))


class FileSetOptions(QWidget):
    """The ticks of a file set; remembered on this computer (preferences FileSets)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        prefs = app_settings("FileSets")
        formats = str(prefs.value("formats", f"{run.PDF},{run.XLSX}") or "").split(",")
        self._formats: dict[str, QCheckBox] = {}
        row = QHBoxLayout()
        row.addWidget(QLabel("Reports as:"))
        for key, text in ((run.PDF, "PDF"), (run.XLSX, "Excel"), (run.CSV, "CSV")):
            box = QCheckBox(text)
            box.setChecked(key in formats)
            box.toggled.connect(self._changed)
            self._formats[key] = box
            row.addWidget(box)
        row.addStretch()
        self._manufacturing = QCheckBox("Manufacturing workbook as well (the BOM with its Wire List is always in)")
        self._manufacturing.setChecked(bool(prefs.value("manufacturing", True, type=bool)))
        self._manufacturing.toggled.connect(self._changed)
        self._join = QCheckBox("Join the PDF reports onto the drawing — one PDF per harness")
        self._join.setChecked(bool(prefs.value("join", False, type=bool)))
        self._join.toggled.connect(self._changed)
        self._mode = QComboBox()
        for key, text in _MODES:
            self._mode.addItem(text, key)
        self._mode.setCurrentIndex(max(0, self._mode.findData(str(prefs.value("sheet_mode", sp.SIZE)))))
        self._mode.currentIndexChanged.connect(self._changed)
        mode_row = QHBoxLayout()
        mode_row.addWidget(QLabel("A harness sheet of no standard size:"))
        mode_row.addWidget(self._mode)
        mode_row.addStretch()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(row)
        layout.addWidget(self._manufacturing)
        layout.addWidget(self._join)
        layout.addLayout(mode_row)
        self.on_change = lambda: None
        self._changed()

    def _changed(self, *_args) -> None:
        self._join.setEnabled(self._formats[run.PDF].isChecked())
        if hasattr(self, "on_change"):
            self.on_change()

    def file_set(self) -> fileset.FileSet:
        formats = [key for key, box in self._formats.items() if box.isChecked()]
        return fileset.FileSet(formats=formats, manufacturing=self._manufacturing.isChecked(),
                               join=self._join.isChecked() and run.PDF in formats,
                               sheet_mode=str(self._mode.currentData()))

    def set_file_set(self, fs: fileset.FileSet) -> None:
        for key, box in self._formats.items():
            box.setChecked(key in fs.formats)
        self._manufacturing.setChecked(fs.manufacturing)
        self._join.setChecked(fs.join)
        self._mode.setCurrentIndex(max(0, self._mode.findData(fs.sheet_mode)))

    def remember(self) -> None:
        fs = self.file_set()
        prefs = app_settings("FileSets")
        prefs.setValue("formats", ",".join(fs.formats))
        prefs.setValue("manufacturing", fs.manufacturing)
        prefs.setValue("join", self._join.isChecked())
        prefs.setValue("sheet_mode", fs.sheet_mode)
        prefs.sync()


class FileSetDialog(QDialog):
    def __init__(self, window, harness_id: int | None = None) -> None:
        super().__init__(window)
        self._window = window
        self.setWindowTitle(f"{APP_NAME} — Export Harness File Sets")
        self.setMinimumWidth(600)
        self.written: list[Path] = []

        what = QGroupBox("A file set for each of")
        wl = QVBoxLayout(what)
        self._harnesses: list[tuple[QCheckBox, int]] = []
        inner = QWidget()
        rows = QVBoxLayout(inner)
        rows.setContentsMargins(6, 4, 6, 4)
        rows.setSpacing(4)
        for r in db.fetchall("SELECT id, name FROM harnesses ORDER BY order_index, name"):
            has_sheet = fileset.harness_sheet(r["id"]) is not None
            box = QCheckBox(f"Harness — {r['name']}" + ("" if has_sheet else "   (no harness sheet: reports only)"))
            box.setChecked(harness_id is None or r["id"] == harness_id)
            box.toggled.connect(lambda _on: self._update())
            self._harnesses.append((box, r["id"]))
            rows.addWidget(box)
        rows.addStretch()
        scroll = QScrollArea()
        scroll.setWidget(inner)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.StyledPanel)
        scroll.setMinimumHeight(min(170, 30 + 26 * max(1, len(self._harnesses))))
        wl.addWidget(scroll)
        sel = QHBoxLayout()
        all_btn = QPushButton("All Harnesses")
        all_btn.clicked.connect(lambda: self.check_all(True))
        none_btn = QPushButton("None")
        none_btn.clicked.connect(lambda: self.check_all(False))
        sel.addWidget(all_btn)
        sel.addWidget(none_btn)
        sel.addStretch()
        wl.addLayout(sel)

        holds = QGroupBox("Each file set holds the harness sheet's PDF and")
        hl = QVBoxLayout(holds)
        self.options = FileSetOptions()
        hl.addWidget(self.options)

        folder_row = QHBoxLayout()
        self._folder = QLineEdit(str(run.default_folder()))
        self._folder.textChanged.connect(lambda _t: self._update())
        browse = QPushButton("Browse…")
        browse.clicked.connect(self._browse)
        folder_row.addWidget(QLabel("Folder:"))
        folder_row.addWidget(self._folder, 1)
        folder_row.addWidget(browse)
        self._summary = QLabel("")
        self._summary.setWordWrap(True)

        buttons = QDialogButtonBox()
        self._export_btn = buttons.addButton("Export", QDialogButtonBox.ButtonRole.AcceptRole)
        buttons.addButton(QDialogButtonBox.StandardButton.Close)
        self._export_btn.clicked.connect(self._export)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addWidget(what)
        layout.addWidget(holds)
        layout.addLayout(folder_row)
        layout.addWidget(self._summary)
        layout.addWidget(buttons)
        self.options.on_change = self._update
        self._update()

    # ── State ─────────────────────────────────────────────────────────────────

    def harness_ids(self) -> list[int]:
        return [hid for box, hid in self._harnesses if box.isChecked()]

    def check_all(self, on: bool) -> None:
        for box, _hid in self._harnesses:
            box.setChecked(on)

    def set_checked(self, harness_ids: list[int]) -> None:
        for box, hid in self._harnesses:
            box.setChecked(hid in harness_ids)

    def set_folder(self, folder: Path) -> None:
        self._folder.setText(str(folder))

    def folder(self) -> Path:
        return Path(self._folder.text()).expanduser()

    def planned(self) -> dict[int, list[str]]:
        """harness → the names of the files its set will hold."""
        fs = self.options.file_set()
        return {hid: fileset.planned(hid, fs, fileset.harness_sheet(hid) is not None)
                for hid in self.harness_ids()}

    def _update(self) -> None:
        plan = self.planned()
        files = sum(len(names) for names in plan.values())
        ok = bool(plan) and files > 0
        if not plan:
            self._summary.setText("Tick a harness.")
        elif not files:
            self._summary.setText("Nothing to write: tick a format (these harnesses have no harness sheet).")
        else:
            first = fileset.folder_name(next(iter(plan)))
            more = f" and {len(plan) - 1} more" if len(plan) > 1 else ""
            self._summary.setText(f"{len(plan)} folder{'s' if len(plan) != 1 else ''}, {files} "
                                  f"file{'s' if files != 1 else ''}:  {first}/{more}")
        self._export_btn.setEnabled(ok)

    def _browse(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Export to Folder", self._folder.text())
        if folder:
            self._folder.setText(folder)

    # ── Export ────────────────────────────────────────────────────────────────

    def run(self, ask: bool = True) -> list[Path]:
        folder = self.folder()
        plan = self.planned()
        existing = [folder / fileset.folder_name(hid) / name for hid, names in plan.items() for name in names
                    if (folder / fileset.folder_name(hid) / name).exists()]
        if ask and existing:
            names = "\n".join(p.name for p in existing[:6]) + ("\n…" if len(existing) > 6 else "")
            reply = QMessageBox.question(
                self, "Export Harness File Sets",
                f"{len(existing)} of these files already exist:\n\n{names}\n\nReplace them?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel)
            if reply != QMessageBox.StandardButton.Yes:
                return []
        try:
            self.written = self._window.export_file_sets(list(plan), self.options.file_set(), folder)
        except OSError as exc:
            QMessageBox.critical(self, "Export Harness File Sets", f"Could not write the files:\n{exc}")
            return []
        self.options.remember()
        return self.written

    def _export(self) -> None:
        files = self.run()
        if not files:
            return
        folder = self.folder()
        box = QMessageBox(self)
        box.setWindowTitle("Export Harness File Sets")
        box.setText(f"{len(files)} file{'s' if len(files) != 1 else ''} written to\n{folder}")
        box.setDetailedText("\n".join(str(p.relative_to(folder)) for p in files))
        open_btn = box.addButton("Open Folder", QMessageBox.ButtonRole.ActionRole)
        box.addButton(QMessageBox.StandardButton.Close)
        box.exec()
        if box.clickedButton() is open_btn:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))
