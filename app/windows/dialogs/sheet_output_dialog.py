# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — Export PDF / Print dialog (File → Export PDF…, File → Print…;
Phase 11c, design log §162).

This sheet, the chosen sheets as one PDF (sheet ports are links, bookmarks
list the sheets), or a package: the sheets with a cover, a sheet index and
the reports. The choices can be saved in the project as a named publication
and made again from File → Export Publication. A sheet of a standard paper size
(A4–A0, US sizes) comes out at its size; any other size — or every sheet when
printing — has an Output drop-down: 1:1 at sheet size, Fit to page / paper,
1:1 tiles. Ticks: mark sheets that are not released, black and white. Pages
longer than 5.08 m: UserUnit or real size. The PDF goes to the Exports folder
next to the project.
"""

from __future__ import annotations

import datetime
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QAbstractItemView, QButtonGroup, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QFrame,
    QGroupBox, QHBoxLayout, QHeaderView, QInputDialog, QLabel, QLineEdit, QMessageBox, QPushButton, QRadioButton,
    QScrollArea, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from app.database.connection import db
from app.exports import publications as pubs
from app.exports import run
from app.exports import sheet_pages as sp
from app.exports import sheet_pdf
from app.utils.constants import APP_NAME
from app.utils.settings import app_settings

_COLUMNS = ("", "No.", "Title", "Size", "Rev.", "Output")


@dataclass
class Pick:
    """One sheet to put out, and how."""
    sheet_id: int
    mode: str
    paper: sp.Paper = "A3"


class SheetOutputDialog(QDialog):
    def __init__(self, window, printing: bool = False, current_sheet_id: int | None = None) -> None:
        super().__init__(window)
        from app.database import revisions
        from app.models.project import project
        self._window = window
        self.printing = printing
        self.written: Path | None = None
        self.setWindowTitle(f"{APP_NAME} — {'Print' if printing else 'Export PDF'}")
        self.setMinimumWidth(920)
        prefs = app_settings("SheetOutput")

        # ── Which sheets ─────────────────────────────────────────────────────
        self._sheets = list(project.get_sheets())
        self._current = current_sheet_id if any(s["id"] == current_sheet_id for s in self._sheets) else None
        which = QGroupBox("Sheets")
        wl = QVBoxLayout(which)
        modes = QHBoxLayout()
        self._this = QRadioButton("This sheet")
        self._chosen = QRadioButton("Chosen sheets — one PDF" if not printing else "Chosen sheets")
        self._package = QRadioButton("Package — with cover, sheet index and reports")
        self._package_ticked = False        # a package starts with every sheet, once
        group = QButtonGroup(self)
        for b in (self._this, self._chosen, self._package):
            group.addButton(b)
            modes.addWidget(b)
        modes.addStretch()
        wl.addLayout(modes)

        self._table = QTableWidget(len(self._sheets), len(_COLUMNS))
        self._table.setHorizontalHeaderLabels(list(_COLUMNS))
        self._table.verticalHeader().setVisible(False)
        self._table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        head = self._table.horizontalHeader()
        head.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        for col in (0, 1, 3, 4, 5):
            head.setSectionResizeMode(col, QHeaderView.ResizeMode.ResizeToContents)
        self._ticks: dict[int, QCheckBox] = {}
        self._outputs: dict[int, QComboBox] = {}
        self._ticked_by_user: set[int] = {self._current} if self._current else set()
        choices = sp.PRINT_MODES if printing else sp.MODES
        for row, s in enumerate(self._sheets):
            sid = s["id"]
            # Real check boxes, not checkable rows: the macOS style hardly draws an unticked box in a list.
            tick = QCheckBox()
            tick.toggled.connect(lambda on, i=sid: self._on_tick(i, on))
            holder = QWidget()
            hl = QHBoxLayout(holder)
            hl.setContentsMargins(6, 0, 6, 0)
            hl.addWidget(tick)
            self._table.setCellWidget(row, 0, holder)
            self._ticks[sid] = tick
            w, h = s["page_width_mm"], s["page_height_mm"]
            rev = revisions.status(sid).shown
            for col, text in ((1, s["number"]), (2, s["name"]), (3, sp.size_text(w, h)), (4, rev)):
                self._table.setItem(row, col, QTableWidgetItem(text))
            if printing or not sp.is_standard(w, h):
                combo = QComboBox()
                for key, text in choices.items():
                    combo.addItem(text, key)
                combo.setCurrentIndex(combo.findData(sp.FIT if printing else sp.SIZE))
                combo.currentIndexChanged.connect(lambda _i: self._update())
                self._table.setCellWidget(row, 5, combo)
                self._outputs[sid] = combo
            else:
                self._table.setItem(row, 5, QTableWidgetItem("At sheet size"))
        self._table.setMinimumHeight(min(320, 40 + 30 * len(self._sheets)))
        wl.addWidget(self._table)
        sel = QHBoxLayout()
        all_btn = QPushButton("All")
        all_btn.clicked.connect(lambda: self._tick_all(True))
        none_btn = QPushButton("None")
        none_btn.clicked.connect(lambda: self._tick_all(False))
        sel.addWidget(all_btn)
        sel.addWidget(none_btn)
        sel.addStretch()
        wl.addLayout(sel)
        self._sel_buttons = (all_btn, none_btn)

        # ── How ──────────────────────────────────────────────────────────────
        how = QGroupBox("Pages")
        form = QFormLayout(how)
        self._fit_paper = QComboBox()
        self._tile_paper = QComboBox()
        for combo, papers, key, default in ((self._fit_paper, sp.FIT_PAPERS, "fit_paper", "A3"),
                                            (self._tile_paper, sp.TILE_PAPERS, "tile_paper", "A4")):
            combo.addItems(papers)
            combo.setCurrentText(str(prefs.value(key, default)))
            combo.currentIndexChanged.connect(lambda _i: self._update())
        if printing:
            form.addRow(QLabel("Fit to paper and tiles use the paper chosen in the print dialog."))
        else:
            form.addRow("Fit to page on:", self._fit_paper)
            form.addRow("1:1 tiles on:", self._tile_paper)
        self._long = QComboBox()
        for key, text in sheet_pdf.LONG_PAGES.items():
            self._long.addItem(text, key)
        self._long.setCurrentIndex(max(0, self._long.findData(prefs.value("long_pages", sheet_pdf.LONG_USER_UNIT))))
        self._long_label = QLabel("Pages longer than 5.08 m:")
        if not printing:
            form.addRow(self._long_label, self._long)
        self._mark = QCheckBox("Mark sheets that are not released (red, in the margin)")
        self._mark.setChecked(bool(prefs.value("mark_unreleased", True, type=bool)))
        self._mono = QCheckBox("Black and white (all lines black)")
        self._mono.setChecked(bool(prefs.value("black_and_white", False, type=bool)))
        form.addRow(self._mark)
        form.addRow(self._mono)

        # ── A package: what goes round the sheets ────────────────────────────
        default = pubs.default_package()
        self._pack = QGroupBox("Package")
        pl = QVBoxLayout(self._pack)
        self._cover = QCheckBox("Cover page")
        self._index = QCheckBox("Sheet index")
        for box in (self._cover, self._index):
            box.setChecked(True)
            pl.addWidget(box)
        pl.addWidget(QLabel("Reports, after the sheets:"))
        self._harness_ticks: dict[int, QCheckBox] = {}
        for r in db.fetchall("SELECT id, name FROM harnesses ORDER BY order_index, name"):
            box = QCheckBox(f"Harness — {r['name']}")
            box.setChecked(r["id"] in default.report_harnesses)
            self._harness_ticks[r["id"]] = box
        self._infra = QCheckBox("Infrastructure")
        self._infra.setChecked(default.infrastructure)
        inner = QWidget()
        rows = QVBoxLayout(inner)
        rows.setContentsMargins(6, 4, 6, 4)
        rows.setSpacing(4)
        for box in (*self._harness_ticks.values(), self._infra):
            rows.addWidget(box)
        rows.addStretch()
        scroll = QScrollArea()
        scroll.setWidget(inner)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.StyledPanel)
        scroll.setMinimumHeight(min(110, 30 + 24 * (len(self._harness_ticks) + 1)))
        pl.addWidget(scroll)
        hsel = QHBoxLayout()
        for text, on in (("All Harnesses", True), ("None", False)):
            button = QPushButton(text)
            button.clicked.connect(lambda _c=False, v=on: [b.setChecked(v) for b in self._harness_ticks.values()])
            hsel.addWidget(button)
        hsel.addStretch()
        pl.addLayout(hsel)
        self._bom = QCheckBox("BOM for each harness (Components, Wire List)")
        self._bom.setChecked(run.BOM in default.workbooks)
        self._manufacturing = QCheckBox("Manufacturing for each harness")
        self._manufacturing.setChecked(run.MANUFACTURING in default.workbooks)
        self._pieces = QCheckBox("Include what each BOM line counts")
        self._pieces.setChecked(default.pieces)
        for box in (self._bom, self._manufacturing, self._pieces):
            pl.addWidget(box)
        for box in (self._cover, self._index, self._infra, self._bom, self._manufacturing,
                    *self._harness_ticks.values()):
            box.toggled.connect(lambda _on: self._update())

        # ── Publications: the choices under a name, kept in the project ──────
        self._pub = QComboBox()
        self._pub.setMinimumWidth(240)
        self._pub_save = QPushButton("Save As…")
        self._pub_delete = QPushButton("Delete")
        pub_row = QHBoxLayout()
        pub_row.addWidget(QLabel("Publication:"))
        pub_row.addWidget(self._pub, 1)
        pub_row.addWidget(self._pub_save)
        pub_row.addWidget(self._pub_delete)
        self._pub_save.setToolTip("Keep these sheets and choices in the project under a name, to make the same PDF "
                                  "again (File → Export Publication). An export, never a release.")
        self._fill_publications()
        self._pub.currentIndexChanged.connect(lambda _i: self._on_publication())
        self._pub_save.clicked.connect(self._save_publication)
        self._pub_delete.clicked.connect(self._delete_publication)

        # ── Where ────────────────────────────────────────────────────────────
        self._folder = QLineEdit(str(run.default_folder()))
        folder_row = QHBoxLayout()
        browse = QPushButton("Browse…")
        browse.clicked.connect(self._browse)
        folder_row.addWidget(QLabel("Folder:"))
        folder_row.addWidget(self._folder, 1)
        folder_row.addWidget(browse)
        self._folder.textChanged.connect(lambda _t: self._update())
        # The file's name: proposed from the choices, and the user's own once typed (hand test 11c-1 E3, §167).
        self._name = QLineEdit()
        self._name.setToolTip("Proposed from the project, the sheets and today's date. Type a name of your own; "
                              "\"Automatic\" (or emptying the box) brings the proposed name back.")
        self._own_name = False
        self._name.textEdited.connect(self._on_name_typed)
        self._auto_name = QPushButton("Automatic")
        self._auto_name.clicked.connect(lambda: self._on_name_typed(""))
        name_row = QHBoxLayout()
        name_row.addWidget(QLabel("File name:"))
        name_row.addWidget(self._name, 1)
        name_row.addWidget(self._auto_name)
        self._summary = QLabel("")
        self._summary.setWordWrap(True)

        self._buttons = QDialogButtonBox()
        self._go = self._buttons.addButton("Print…" if printing else "Export",
                                           QDialogButtonBox.ButtonRole.AcceptRole)
        self._buttons.addButton(QDialogButtonBox.StandardButton.Close)
        self._go.clicked.connect(self._run)
        self._buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        if not printing:
            layout.addLayout(pub_row)
        layout.addWidget(which)
        side = QHBoxLayout()
        side.addWidget(how, 3)
        side.addWidget(self._pack, 2)
        layout.addLayout(side)
        if not printing:
            layout.addLayout(folder_row)
            layout.addLayout(name_row)
        layout.addWidget(self._summary)
        layout.addWidget(self._buttons)

        group.buttonToggled.connect(lambda _b, on: on and self._on_which())
        (self._this if self._current else self._chosen).setChecked(True)
        self._this.setEnabled(self._current is not None)
        self._on_which()

    # ── State ────────────────────────────────────────────────────────────────

    def picks(self) -> list[Pick]:
        out = []
        for s in self._sheets:
            sid = s["id"]
            if not self._ticks[sid].isChecked():
                continue
            combo = self._outputs.get(sid)
            mode = str(combo.currentData()) if combo is not None else sp.SIZE
            paper = self._tile_paper.currentText() if mode == sp.TILES else self._fit_paper.currentText()
            out.append(Pick(sid, mode, paper))
        return out

    def publication(self) -> pubs.Publication:
        """The dialog's choices as they stand (named when a saved publication is chosen)."""
        what = pubs.THIS if self._this.isChecked() else pubs.PACKAGE if self._package.isChecked() else pubs.CHOSEN
        books = [name for name, box in ((run.BOM, self._bom), (run.MANUFACTURING, self._manufacturing))
                 if box.isChecked()]
        return pubs.Publication(
            name=str(self._pub.currentData() or ""), what=what,
            sheets=[[p.sheet_id, p.mode] for p in self.picks()],
            fit_paper=self._fit_paper.currentText(), tile_paper=self._tile_paper.currentText(),
            long_pages=str(self._long.currentData()), mark_unreleased=self._mark.isChecked(),
            black_and_white=self._mono.isChecked(), cover=self._cover.isChecked(), index=self._index.isChecked(),
            report_harnesses=[hid for hid, box in self._harness_ticks.items() if box.isChecked()],
            workbooks=books, infrastructure=self._infra.isChecked(), pieces=self._pieces.isChecked())

    def apply(self, pub: pubs.Publication) -> None:
        """Set the dialog to a publication's choices (sheets and harnesses deleted since are left out)."""
        pub = pubs.present(pub)
        modes = dict(pub.sheet_modes())
        self._ticked_by_user = set(modes)
        self._package_ticked = True
        for sid, mode in modes.items():
            combo = self._outputs.get(sid)
            if combo is not None and combo.findData(mode) >= 0:
                combo.setCurrentIndex(combo.findData(mode))
        for combo, value in ((self._fit_paper, pub.fit_paper), (self._tile_paper, pub.tile_paper)):
            if combo.findText(value) >= 0:
                combo.setCurrentText(value)
        self._long.setCurrentIndex(max(0, self._long.findData(pub.long_pages)))
        self._mark.setChecked(pub.mark_unreleased)
        self._mono.setChecked(pub.black_and_white)
        self._cover.setChecked(pub.cover)
        self._index.setChecked(pub.index)
        for hid, box in self._harness_ticks.items():
            box.setChecked(hid in pub.report_harnesses)
        self._infra.setChecked(pub.infrastructure)
        self._bom.setChecked(run.BOM in pub.workbooks)
        self._manufacturing.setChecked(run.MANUFACTURING in pub.workbooks)
        self._pieces.setChecked(pub.pieces)
        if pub.what == pubs.THIS and self._current in modes:
            self._this.setChecked(True)
        else:
            (self._package if pub.package else self._chosen).setChecked(True)
        self._on_which()

    def choose_package(self) -> None:
        self._package.setChecked(True)

    # ── Publications ─────────────────────────────────────────────────────────

    def _fill_publications(self, choose: str = "") -> None:
        self._pub.blockSignals(True)
        self._pub.clear()
        self._pub.addItem("(none — the choices below)", "")
        for pub in pubs.all_publications():
            self._pub.addItem(pub.name, pub.name)
        self._pub.setCurrentIndex(max(0, self._pub.findData(choose)))
        self._pub.blockSignals(False)
        self._pub_delete.setEnabled(bool(self._pub.currentData()))

    def _on_publication(self) -> None:
        name = str(self._pub.currentData() or "")
        self._pub_delete.setEnabled(bool(name))
        pub = pubs.get(name) if name else None
        if pub is not None:
            self.apply(pub)
        else:
            self._update()

    def save_publication(self, name: str) -> None:
        pub = self.publication()
        pub.name = name
        if pub.what == pubs.THIS:                  # "this sheet" depends on what is open: kept as that sheet
            pub.what = pubs.CHOSEN
        pubs.save(pub)
        self._fill_publications(pub.name)
        self._update()

    def _save_publication(self) -> None:
        if not self.picks():
            QMessageBox.information(self, "Save Publication", "Tick the sheets of the publication first.")
            return
        name, ok = QInputDialog.getText(self, "Save Publication", "Name (for example \"Service manual – lighting\"):",
                                        text=str(self._pub.currentData() or ""))
        name = " ".join(name.split())
        if not ok or not name:
            return
        if pubs.get(name) is not None and name != self._pub.currentData():
            reply = QMessageBox.question(self, "Save Publication", f"\"{name}\" exists already.\n\nReplace it?",
                                         QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel)
            if reply != QMessageBox.StandardButton.Yes:
                return
        try:
            self.save_publication(name)
        except ValueError as exc:
            QMessageBox.warning(self, "Save Publication", str(exc))

    def _delete_publication(self) -> None:
        name = str(self._pub.currentData() or "")
        if not name:
            return
        reply = QMessageBox.question(self, "Delete Publication",
                                     f"Delete the publication \"{name}\"?\n\nFiles already exported stay.",
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel)
        if reply == QMessageBox.StandardButton.Yes:
            pubs.delete(name)
            self._fill_publications()
            self._update()

    def options(self) -> sheet_pdf.Options:
        return sheet_pdf.Options(black_and_white=self._mono.isChecked(), long_pages=str(self._long.currentData()))

    @property
    def mark_unreleased(self) -> bool:
        return self._mark.isChecked()

    def output_mode(self, sheet_id: int) -> str:
        combo = self._outputs.get(sheet_id)
        return str(combo.currentData()) if combo is not None else sp.SIZE

    def set_output(self, sheet_id: int, mode: str) -> None:
        combo = self._outputs[sheet_id]
        combo.setCurrentIndex(combo.findData(mode))

    def tick(self, sheet_id: int, on: bool = True) -> None:
        if self._this.isChecked():
            self._chosen.setChecked(True)
        self._ticks[sheet_id].setChecked(on)

    def _on_name_typed(self, text: str) -> None:
        self._own_name = bool(text.strip())
        self._update()

    def set_file_name(self, name: str) -> None:
        """A file name of the user's own, as typed into the box ("" = the proposed one again)."""
        self._name.setText(name)
        self._on_name_typed(name)

    def file_path(self) -> Path:
        folder = Path(self._folder.text()).expanduser()
        if self._own_name:
            name = run.safe(self._name.text().strip())
            return folder / (name if name.lower().endswith(".pdf") else f"{name}.pdf")
        return folder / self.proposed_name()

    def proposed_name(self) -> str:
        from app.database.sheet_numbers import sheet_label
        from app.models.project import project
        picks = self.picks()
        date = datetime.date.today().isoformat()
        name = run.safe(project.name or "Project")
        saved = str(self._pub.currentData() or "")
        if saved or self._package.isChecked():
            stem = f"{name} – {run.safe(saved or pubs.PACKAGE_TITLE)}"
        elif len(picks) == 1:
            stem = f"{name} – {run.safe(sheet_label(picks[0].sheet_id))}"
        else:
            stem = f"{name} – {len(picks)} Sheets"
        return f"{stem} – {date}.pdf"

    def _on_which(self) -> None:
        this = self._this.isChecked()
        if self._package.isChecked() and not self._package_ticked:
            self._package_ticked = True
            self._ticked_by_user = set(self._ticks)
        self._pack.setVisible(self._package.isChecked())
        for sid, tick in self._ticks.items():
            tick.blockSignals(True)
            tick.setChecked(sid == self._current if this else sid in self._ticked_by_user)
            tick.setEnabled(not this)
            tick.blockSignals(False)
        for b in self._sel_buttons:
            b.setEnabled(not this)
        self._update()

    def _on_tick(self, sheet_id: int, on: bool) -> None:
        if on:
            self._ticked_by_user.add(sheet_id)
        else:
            self._ticked_by_user.discard(sheet_id)
        self._update()

    def _tick_all(self, on: bool) -> None:
        for tick in self._ticks.values():
            tick.setChecked(on)

    def _update(self) -> None:
        picks = self.picks()
        if not self._own_name and self._name.text() != self.proposed_name():
            self._name.setText(self.proposed_name())
        self._auto_name.setEnabled(self._own_name)
        sizes = {s["id"]: (s["page_width_mm"], s["page_height_mm"]) for s in self._sheets}
        pages = 0
        for p in picks:
            w, h = sizes[p.sheet_id]
            if self.printing and p.mode != sp.SIZE:
                pages += len(sp.plan(w, h, p.mode, "A4"))    # the printer's paper is known later
            else:
                pages += len(sp.plan(w, h, p.mode, p.paper))
        long = any(p.mode == sp.SIZE and max(sizes[p.sheet_id]) > sp.USER_UNIT_LIMIT_MM for p in picks)
        self._long.setEnabled(long)
        self._long_label.setEnabled(long)
        if not picks:
            self._summary.setText("Tick a sheet.")
        elif self.printing:
            self._summary.setText(f"{len(picks)} sheet{'s' if len(picks) != 1 else ''} will be printed"
                                  + (" (tiles: the page count follows the printer's paper)."
                                     if any(p.mode == sp.TILES for p in picks) else "."))
        else:
            extra = ""
            if self._package.isChecked():
                pub = self.publication()
                front = [w for w, on in (("cover", pub.cover), ("sheet index", pub.index)) if on]
                n = len(pub.report_harnesses) * len(pub.workbooks) + (1 if pub.infrastructure else 0)
                if n:
                    front.append(f"{n} report{'s' if n != 1 else ''}")
                extra = f" of sheets, plus {', '.join(front)}" if front else ""
            self._summary.setText(f"1 file, {pages} page{'s' if pages != 1 else ''}{extra}: "
                                  f"{self.file_path().name}")
        self._go.setEnabled(bool(picks))

    def _browse(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Export to Folder", self._folder.text())
        if folder:
            self._folder.setText(folder)

    def _remember(self) -> None:
        prefs = app_settings("SheetOutput")
        prefs.setValue("fit_paper", self._fit_paper.currentText())
        prefs.setValue("tile_paper", self._tile_paper.currentText())
        prefs.setValue("long_pages", self._long.currentData())
        prefs.setValue("mark_unreleased", self._mark.isChecked())
        prefs.setValue("black_and_white", self._mono.isChecked())
        prefs.sync()

    # ── Run ──────────────────────────────────────────────────────────────────

    def _run(self) -> None:
        picks = self.picks()
        if not picks:
            return
        self._remember()
        if self.printing:
            self._print(picks)
            return
        path = self.file_path()
        if path.exists():
            reply = QMessageBox.question(self, "Export PDF", f"{path.name} already exists.\n\nReplace it?",
                                         QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel)
            if reply != QMessageBox.StandardButton.Yes:
                return
        try:
            self.written = self._window.output_publication(self.publication(), path=path)
        except OSError as exc:
            QMessageBox.critical(self, "Export PDF", f"Could not write the PDF:\n{exc}")
            return
        self._show_done(path)
        self.accept()

    def _print(self, picks: list[Pick]) -> None:
        from PySide6.QtPrintSupport import QPrintDialog, QPrinter
        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        dlg = QPrintDialog(printer, self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        self._window.output_publication(self.publication(), printer=printer)
        self.accept()

    def _show_done(self, path: Path) -> None:
        box = QMessageBox(self)
        box.setWindowTitle("Export PDF")
        box.setText(f"Written to\n{path}")
        open_pdf = box.addButton("Open PDF", QMessageBox.ButtonRole.ActionRole)
        open_folder = box.addButton("Open Folder", QMessageBox.ButtonRole.ActionRole)
        box.addButton(QMessageBox.StandardButton.Close)
        box.exec()
        if box.clickedButton() is open_pdf:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))
        elif box.clickedButton() is open_folder:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.parent)))

