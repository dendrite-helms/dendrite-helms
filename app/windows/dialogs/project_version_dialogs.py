# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — project versions (Phase 11c part 3, design log §162 point 8b).

ProjectVersionDialog   Project → Release Project Version…: the next version,
                       every draft and changed sheet with its next revision
                       (editable), one description, and the outputs — the
                       drawing package, a file set for each harness
ProjectHistoryDialog   Project → Project History…: the versions, and each
                       one's baseline (every sheet's revision then)
"""

from __future__ import annotations

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QBrush, QColor, QDesktopServices
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QGroupBox, QHBoxLayout, QHeaderView, QLabel,
    QLineEdit, QMessageBox, QPlainTextEdit, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from app.database import project_versions as pv
from app.database import revision_scheme as rs
from app.database import revisions
from app.database.connection import db
from app.exports import fileset
from app.exports.release_outbox import released_folder
from app.utils.constants import APP_NAME
from app.utils.settings import user_name
from app.windows.dialogs.file_set_dialog import FileSetOptions

_GREY = QBrush(QColor(120, 120, 120))


def _fixed(text: str, grey: bool = False) -> QTableWidgetItem:
    item = QTableWidgetItem(text)
    item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
    if grey:
        item.setForeground(_GREY)
    return item


class ProjectVersionDialog(QDialog):
    """Release the project as a version: what it releases, as what, and what is written."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"{APP_NAME} — Release Project Version")
        self.setModal(True)
        self.setMinimumSize(780, 720)
        self.version: pv.Version | None = None
        self.released: list[revisions.Release] = []
        self.package = False                        # outputs asked for
        self.file_sets: fileset.FileSet | None = None
        self._stage = pv.scheme()
        self._lines = pv.baseline()
        self._status = {line.sheet_id: revisions.status(line.sheet_id) for line in self._lines}
        self._typed_version = False
        self._filling = True

        self._version = QLineEdit()
        self._version.setMaxLength(rs.MAX_REVISION_LENGTH)
        self._version.setMaximumWidth(160)
        self._version.textEdited.connect(self._on_version_typed)
        self._level = QComboBox()
        names = rs.levels(self._stage)
        for i, name in enumerate(names):
            self._level.addItem(name or "Next", i)
        self._level.setCurrentIndex(len(names) - 1)
        self._level.currentIndexChanged.connect(self._propose_version)
        last = pv.current()
        top = QHBoxLayout()
        top.addWidget(QLabel("Version:"))
        top.addWidget(self._version)
        self._level_label = QLabel("Step:")
        top.addWidget(self._level_label)
        top.addWidget(self._level)
        self._level_label.setVisible(len(names) > 1)
        self._level.setVisible(len(names) > 1)
        top.addSpacing(16)
        was = QLabel(f"The last version: {last.version} of {last.date[:10]}" if last else "The project's first version")
        was.setStyleSheet("color: grey;")
        top.addWidget(was)
        top.addStretch()

        self._table = QTableWidget(len(self._lines), 4)
        self._table.setHorizontalHeaderLabels(["Sheet", "Now", "Released as", "Changes"])
        self._table.verticalHeader().setVisible(False)
        self._table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        header = self._table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        for row, line in enumerate(self._lines):
            st = self._status[line.sheet_id]
            due = not st.released or st.changed
            self._table.setItem(row, 0, _fixed(line.label, not due))
            self._table.setItem(row, 1, _fixed(st.shown if st.released else "– (draft)", not due))
            if due:
                try:
                    proposed = revisions.propose(line.sheet_id)[0]
                except rs.SchemeError as exc:
                    proposed, problem = "", str(exc)
                else:
                    problem = ""
                cell = QTableWidgetItem(proposed)
                cell.setToolTip(problem)
                self._table.setItem(row, 2, cell)
                self._table.setItem(row, 3, _fixed("first release" if not st.released else str(len(st.changes))))
            else:
                self._table.setItem(row, 2, _fixed(st.revision, True))
                self._table.setItem(row, 3, _fixed("unchanged", True))
        self._table.itemSelectionChanged.connect(self._show_changes)
        self._table.setMinimumHeight(200)
        due_count = sum(1 for st in self._status.values() if not st.released or st.changed)
        keep = len(self._lines) - due_count
        about = QLabel(f"{due_count} sheet{'s' if due_count != 1 else ''} will be released (drafts and changed "
                       f"sheets; \"Released as\" can be overtyped), {keep} unchanged "
                       f"sheet{'s' if keep != 1 else ''} keep{'s' if keep == 1 else ''} "
                       f"{'its' if keep == 1 else 'their'} revision. Together they are the version's baseline.")
        about.setWordWrap(True)
        about.setStyleSheet("color: grey;")

        self._changes = QPlainTextEdit()
        self._changes.setReadOnly(True)
        self._changes.setFixedHeight(64)
        self._changes.setPlaceholderText("Select a sheet to see what changed since its last release.")

        self._description = QLineEdit()
        self._description.setMaxLength(revisions.MAX_DESCRIPTION)
        self._description.setPlaceholderText("What this version is — also written into the released sheets' "
                                             "revision tables")
        self._by = QLineEdit(user_name())
        self._by.setPlaceholderText("Your name (Edit → Preferences…)")
        form = QFormLayout()
        form.addRow("Description:", self._description)
        form.addRow("Released by:", self._by)

        outputs = QGroupBox("Written for this version")
        ol = QVBoxLayout(outputs)
        self._package = QCheckBox("The drawing package — every sheet, with cover, sheet index, the BOM of each "
                                  "harness and Infrastructure")
        self._package.setChecked(True)
        self._file_sets = QCheckBox("A file set for each harness — its harness sheet's PDF and its reports, "
                                    "in a folder of its own")
        self._file_sets.setChecked(bool(db.fetchone("SELECT 1 FROM harnesses")))
        self._file_sets.setEnabled(bool(db.fetchone("SELECT 1 FROM harnesses")))
        self.options = FileSetOptions()
        indent = QHBoxLayout()
        indent.addSpacing(22)
        indent.addWidget(self.options, 1)
        self._file_sets.toggled.connect(self.options.setEnabled)
        self.options.setEnabled(self._file_sets.isChecked())
        self._where = QLabel()
        self._where.setWordWrap(True)
        self._where.setStyleSheet("color: grey;")
        ol.addWidget(self._package)
        ol.addWidget(self._file_sets)
        ol.addLayout(indent)
        ol.addWidget(self._where)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Release Version")
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addLayout(top)
        layout.addWidget(self._table, 1)
        layout.addWidget(about)
        layout.addWidget(self._changes)
        layout.addLayout(form)
        layout.addWidget(outputs)
        layout.addWidget(buttons)
        self._filling = False
        self._propose_version()
        first_due = next((i for i, line in enumerate(self._lines)
                          if not self._status[line.sheet_id].released or self._status[line.sheet_id].changed), 0)
        if self._lines:
            self._table.selectRow(first_due)

    # ── The version ───────────────────────────────────────────────────────────

    def _on_version_typed(self, _text: str) -> None:
        self._typed_version = True
        self._show_where()

    def _propose_version(self) -> None:
        if not self._typed_version:
            level = self._level.currentData() if self._level.count() > 1 else None
            try:
                self._version.setText(pv.propose(level)[0])
            except rs.SchemeError:
                self._version.setText("")
        self._show_where()

    def _show_where(self) -> None:
        import datetime
        version = self._version.text().strip() or "…"
        self._where.setText(f"Drawn now, as released, and written to Exports/Released/{version} – "
                            f"{datetime.date.today().isoformat()}/ when the project is saved. Closing without "
                            "saving discards the version and its files.")

    def _show_changes(self) -> None:
        row = self._table.currentRow()
        if not 0 <= row < len(self._lines):
            return
        st = self._status[self._lines[row].sheet_id]
        if not st.released:
            self._changes.setPlainText("Not released yet: this is its first release.")
        elif st.changed:
            self._changes.setPlainText(f"Changed since {st.revision}:\n" + "\n".join(f"  • {c}" for c in st.changes))
        else:
            self._changes.setPlainText(f"Unchanged since {st.revision}: it keeps its revision.")

    # ── For tests and the window ──────────────────────────────────────────────

    def set_version(self, text: str) -> None:
        self._version.setText(text)
        self._typed_version = True
        self._show_where()

    def set_description(self, text: str) -> None:
        self._description.setText(text)

    def set_revision(self, sheet_id: int, text: str) -> None:
        for row, line in enumerate(self._lines):
            if line.sheet_id == sheet_id:
                item = self._table.item(row, 2)
                assert item is not None
                item.setText(text)

    def set_outputs(self, package: bool, file_sets: bool) -> None:
        self._package.setChecked(package)
        self._file_sets.setChecked(file_sets and self._file_sets.isEnabled())

    def sheet_revisions(self) -> dict[int, str]:
        """sheet → the revision in its box, for the sheets that will be released."""
        out = {}
        for row, line in enumerate(self._lines):
            st = self._status[line.sheet_id]
            item = self._table.item(row, 2)
            if (not st.released or st.changed) and item is not None:
                out[line.sheet_id] = item.text().strip()
        return out

    def _accept(self) -> None:
        title = "Release Project Version"
        version = self._version.text().strip()
        if not version:
            QMessageBox.warning(self, title, "Type the version.")
            return
        if not self._description.text().strip():
            QMessageBox.warning(self, title, "Say what this version is: it goes into Project History and into "
                                             "the released sheets' revision tables.")
            self._description.setFocus()
            return
        typed = self.sheet_revisions()
        names = {line.sheet_id: line.label for line in self._lines}
        for sheet_id, text in typed.items():
            if not text:
                QMessageBox.warning(self, title, f"{names[sheet_id]}: no revision to release as (the stage's list "
                                                 "has run out) — type one, or extend the list.")
                return
        if self._file_sets.isChecked() and not self.options.file_set().formats \
                and not any(fileset.harness_sheet(r["id"]) for r in db.fetchall("SELECT id FROM harnesses")):
            QMessageBox.warning(self, title, "The file sets would be empty: tick a format for the reports.")
            return
        level = self._level.currentData() if self._level.count() > 1 else None
        try:
            self.version, self.released = pv.release(self._description.text(), self._by.text(), version, typed, level)
        except (ValueError, rs.SchemeError) as exc:
            QMessageBox.warning(self, title, str(exc))
            return
        self.package = self._package.isChecked()
        if self._file_sets.isChecked():
            self.file_sets = self.options.file_set()
            self.options.remember()
        self.accept()


class ProjectHistoryDialog(QDialog):
    """The project's versions, the newest first, and the baseline of the selected one."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"{APP_NAME} — Project History")
        self.setModal(True)
        self.setMinimumSize(720, 560)
        self._versions = list(reversed(pv.history()))

        self._table = QTableWidget(len(self._versions), 5)
        self._table.setHorizontalHeaderLabels(["Version", "Date", "Released by", "Description", "Sheets released"])
        self._table.verticalHeader().setVisible(False)
        self._table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self._table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        for row, v in enumerate(self._versions):
            done = sum(1 for b in v.baseline if b.released)
            for col, text in enumerate((v.version, v.date[:10], v.released_by, v.description,
                                        f"{done} of {len(v.baseline)}")):
                self._table.setItem(row, col, _fixed(text))
        self._table.itemSelectionChanged.connect(self._show)

        self._caption = QLabel("")
        self._baseline = QTableWidget(0, 4)
        self._baseline.setHorizontalHeaderLabels(["No.", "Sheet", "Rev.", "In this version"])
        self._baseline.verticalHeader().setVisible(False)
        self._baseline.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        self._baseline.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)

        self._folder_btn = QPushButton("Open Folder")
        self._folder_btn.setToolTip("This version's files in Exports/Released")
        self._folder_btn.clicked.connect(self._open_folder)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.addButton(self._folder_btn, QDialogButtonBox.ButtonRole.ActionRole)
        buttons.rejected.connect(self.reject)
        buttons.accepted.connect(self.accept)

        layout = QVBoxLayout(self)
        if not self._versions:
            none = QLabel("No project version has been released yet: Project → Release Project Version…")
            none.setStyleSheet("color: grey;")
            layout.addWidget(none)
        layout.addWidget(self._table, 2)
        layout.addWidget(self._caption)
        layout.addWidget(self._baseline, 3)
        layout.addWidget(buttons)
        if self._versions:
            self._table.selectRow(0)
        self._show()

    def selected(self) -> pv.Version | None:
        row = self._table.currentRow()
        return self._versions[row] if 0 <= row < len(self._versions) else None

    def baseline_rows(self) -> list[list[str]]:
        """What the baseline table shows (for tests)."""
        out = []
        for row in range(self._baseline.rowCount()):
            cells = [self._baseline.item(row, col) for col in range(self._baseline.columnCount())]
            out.append([c.text() if c is not None else "" for c in cells])
        return out

    def _show(self) -> None:
        v = self.selected()
        self._baseline.setRowCount(len(v.baseline) if v else 0)
        folder = released_folder() / v.folder_name if v else None
        self._folder_btn.setEnabled(folder is not None and folder.is_dir())
        if v is None:
            self._caption.setText("")
            return
        self._caption.setText(f"The baseline of {v.version} — every sheet's revision then:")
        for row, b in enumerate(v.baseline):
            self._baseline.setItem(row, 0, _fixed(b.number))
            self._baseline.setItem(row, 1, _fixed(b.name))
            self._baseline.setItem(row, 2, _fixed(b.revision or revisions.DRAFT_MARK))
            self._baseline.setItem(row, 3, _fixed("released" if b.released else "unchanged", not b.released))

    def _open_folder(self) -> None:
        v = self.selected()
        if v is not None:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(released_folder() / v.folder_name)))
