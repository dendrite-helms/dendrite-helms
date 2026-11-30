# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — the revision dialogs (Phase 11b, design log §160).

ReleaseDialog            Sheet → Release Revision…: which sheets, their next
                         revision (proposed, editable), what changed, by whom
HistoryDialog            Sheet → Revision History…: all of a sheet's releases
RevisionSettingsDialog   Sheet → Revision Settings…: the numbering scheme
                         (stages, patterns, a live preview), what counts as a
                         change, locking released sheets
"""

from __future__ import annotations

import json

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QHeaderView,
    QLabel, QLineEdit, QListWidget, QMessageBox, QPlainTextEdit, QPushButton, QRadioButton, QSpinBox,
    QTableWidget, QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget,
)

from app.database import revision_scheme as rs
from app.database import revisions
from app.database.connection import db
from app.utils.constants import APP_NAME
from app.utils.settings import app_settings, user_name


def _sheet_names() -> dict[int, str]:
    out = {}
    for r in db.fetchall("SELECT id, name, number FROM sheets"):
        number = (r["number"] or "").strip()
        out[r["id"]] = f"{number}  {r['name']}" if number else r["name"]
    return out


_CHANGE = 3          # the Release list's column with each sheet's change text (§166)


class ReleaseDialog(QDialog):
    """Release one sheet or several: each gets its next revision; one description for all."""

    def __init__(self, active_sheet_id: int | None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"{APP_NAME} — Release Revision")
        self.setModal(True)
        self.setMinimumSize(720, 520)
        self.released: list[revisions.Release] = []
        self.write_pdf = False                   # a PDF of each released sheet was asked for
        self._scheme = revisions.scheme()
        self._candidates = revisions.releasable()
        names = _sheet_names()

        self._table = QTableWidget(len(self._candidates), 5)
        self._table.setHorizontalHeaderLabels(["Sheet", "Now", "Released as", "Change", "No. of changes"])
        self._table.verticalHeader().setVisible(False)
        self._table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        header = self._table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(_CHANGE, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        change_tip = ("What changed on this sheet — written into its revision table. Filled from the "
                      "\"Change\" box below; overtype it for a sheet with a change of its own.")
        # Real tick boxes in the first column, not a table cell's own check mark: macOS 27
        # does not draw those (hand test 11b R2 / N5). The sheet's name is the box's text,
        # so clicking the name ticks it too.
        self._ticks: list[QCheckBox] = []
        for row, st in enumerate(self._candidates):
            tick = QTableWidgetItem("")
            tick.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
            tick.setData(Qt.ItemDataRole.UserRole, st.sheet_id)
            box = QCheckBox(names.get(st.sheet_id, "?").replace("&", "&&"))   # "&": not a shortcut
            box.setChecked(st.sheet_id == active_sheet_id)
            box.toggled.connect(lambda _on, r=row: self._table.selectRow(r))
            box.toggled.connect(lambda _on: self._spread_change())
            self._ticks.append(box)
            holder = QWidget()
            line = QHBoxLayout(holder)
            line.setContentsMargins(6, 0, 4, 0)
            line.addWidget(box)
            line.addStretch()
            now = QTableWidgetItem(st.shown if st.released else "– (draft)")
            now.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
            count = QTableWidgetItem("first release" if not st.released else str(len(st.changes)))
            count.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
            self._table.setItem(row, 0, tick)
            self._table.setCellWidget(row, 0, holder)
            self._table.setItem(row, 1, now)
            self._table.setItem(row, 2, QTableWidgetItem(""))
            change = QTableWidgetItem("")
            change.setToolTip(change_tip)
            self._table.setItem(row, _CHANGE, change)
            self._table.setItem(row, 4, count)
        self._table.itemSelectionChanged.connect(self._show_changes)
        self._table.itemChanged.connect(self._on_item_changed)

        self._stage = QComboBox()
        self._stage.addItem("Each sheet's current stage", None)
        for i, stage in enumerate(self._scheme.stages):
            self._stage.addItem(stage.name, i)
        self._stage.currentIndexChanged.connect(self._fill_levels)
        self._level = QComboBox()
        self._level.currentIndexChanged.connect(self._propose)
        numbering = QHBoxLayout()
        self._stage_label = QLabel("Stage:")
        numbering.addWidget(self._stage_label)
        numbering.addWidget(self._stage)
        self._level_label = QLabel("Step:")
        numbering.addWidget(self._level_label)
        numbering.addWidget(self._level)
        numbering.addStretch()
        self._stage_label.setVisible(len(self._scheme.stages) > 1)
        self._stage.setVisible(len(self._scheme.stages) > 1)

        self._changes = QPlainTextEdit()
        self._changes.setReadOnly(True)
        self._changes.setMaximumHeight(120)
        self._changes.setPlaceholderText("Select a sheet to see what changed since its last release.")

        drafts_only = all(not st.released for st in self._candidates if st.sheet_id == active_sheet_id) \
            and any(st.sheet_id == active_sheet_id for st in self._candidates)
        self._description = QLineEdit("First release" if drafts_only else "")
        self._description.setMaxLength(revisions.MAX_DESCRIPTION)
        self._description.setPlaceholderText("What changed — written into the revision table of every ticked sheet")
        self._description.setToolTip("Goes into the Change column of every sheet above that has no text of its own.")
        self._description.textChanged.connect(self._spread_change)
        self._by = QLineEdit(user_name())
        self._by.setPlaceholderText("Your name (Edit → Preferences…)")
        form = QFormLayout()
        form.addRow("Change:", self._description)
        form.addRow("Released by:", self._by)
        self._pdf = QCheckBox("Write a PDF of each released sheet — into Exports/Released when the project is saved")
        self._pdf.setChecked(revisions.release_pdf())
        self._pdf.setToolTip("The sheet as released, one PDF per sheet: \"‹Project› – ‹number› ‹title› – Rev B.pdf\". "
                             "Whether this is ticked to begin with: Sheet → Revision Settings… → Release Outputs.")
        form.addRow("", self._pdf)

        note = QLabel("Tick the sheets to release. \"Released as\" is proposed from the project's numbering "
                      "(Sheet → Revision Settings…) and can be overtyped. \"Change\" is the text typed below; "
                      "overtype it for a sheet with a change of its own. Saving the project never releases.")
        note.setWordWrap(True)
        note.setStyleSheet("color: grey;")
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Release")
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addWidget(note)
        layout.addWidget(self._table, 1)
        layout.addLayout(numbering)
        layout.addWidget(self._changes)
        layout.addLayout(form)
        layout.addWidget(buttons)
        if not self._candidates:
            self._changes.setPlainText("Every sheet is released and unchanged — there is nothing to release.")
            buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(False)
        self._typed: set[int] = set()            # rows whose revision was typed by hand
        self._own_change: set[int] = set()       # rows whose change text was typed by hand (§166)
        self._filling = False
        self._spread_change()
        self._fill_levels()
        active_row = next((i for i, st in enumerate(self._candidates) if st.sheet_id == active_sheet_id), 0)
        if self._candidates:
            self._table.selectRow(active_row)

    def _cell(self, row: int, column: int) -> QTableWidgetItem:
        item = self._table.item(row, column)
        assert item is not None
        return item

    # ── Proposals ─────────────────────────────────────────────────────────────

    def _stage_index(self) -> int | None:
        return self._stage.currentData()

    def _fill_levels(self) -> None:
        """Major / minor: offered when the stage in use has more than one counter."""
        index = self._stage_index()
        if index is None and self._candidates:
            row = max(self._table.currentRow(), 0)
            index = revisions.position(self._candidates[row].sheet_id)[0]
        stage = self._scheme.stages[index or 0]
        names = rs.levels(stage)
        self._level.blockSignals(True)
        self._level.clear()
        for i, name in enumerate(names):
            self._level.addItem(name or "Next", i)
        self._level.setCurrentIndex(len(names) - 1)          # the smallest step
        self._level.blockSignals(False)
        many = len(names) > 1
        self._level.setVisible(many)
        self._level_label.setVisible(many)
        self._propose()

    def _propose(self) -> None:
        self._filling = True
        level = self._level.currentData() if self._level.count() > 1 else None
        for row, st in enumerate(self._candidates):
            if row in self._typed:
                continue
            try:
                text = revisions.propose(st.sheet_id, self._stage_index(), level)[0]
            except rs.SchemeError as exc:
                text = ""
                self._cell(row, 2).setToolTip(str(exc))
            self._cell(row, 2).setText(text)
        self._filling = False

    def _on_item_changed(self, item: QTableWidgetItem) -> None:
        if self._filling:
            return
        if item.column() == 2:
            self._typed.add(item.row())
        elif item.column() == _CHANGE:
            text = item.text().strip()
            if text:
                self._own_change.add(item.row())
                if len(text) > revisions.MAX_DESCRIPTION:        # as the box below: it stops there
                    self._filling = True
                    item.setText(text[:revisions.MAX_DESCRIPTION])
                    self._filling = False
            else:                                                # emptied: it follows the box again
                self._own_change.discard(item.row())
                self._spread_change()

    def _spread_change(self) -> None:
        """The box's text into every ticked row that has no change text of its own; unticked rows stay empty."""
        self._filling = True
        text = self._description.text().strip()
        for row in range(len(self._candidates)):
            if row not in self._own_change:
                self._cell(row, _CHANGE).setText(text if self._ticks[row].isChecked() else "")
        self._filling = False

    def _show_changes(self) -> None:
        row = self._table.currentRow()
        if not 0 <= row < len(self._candidates):
            return
        st = self._candidates[row]
        if not st.released:
            self._changes.setPlainText("Not released yet: this is its first release.")
        else:
            self._changes.setPlainText(f"Changed since {st.revision}:\n" + "\n".join(f"  • {c}" for c in st.changes))

    # ── For tests and the window ──────────────────────────────────────────────

    def set_checked(self, sheet_ids: list[int]) -> None:
        for row, st in enumerate(self._candidates):
            self._ticks[row].setChecked(st.sheet_id in sheet_ids)

    def checked(self) -> list[tuple[int, str]]:
        """[(sheet id, the revision in its box)] of the ticked sheets."""
        return [(st.sheet_id, self._cell(row, 2).text().strip())
                for row, st in enumerate(self._candidates)
                if self._ticks[row].isChecked()]

    def changes(self) -> dict[int, str]:
        """{sheet id: its change text} of the ticked sheets."""
        return {st.sheet_id: self._cell(row, _CHANGE).text().strip()
                for row, st in enumerate(self._candidates) if self._ticks[row].isChecked()}

    def set_change(self, sheet_id: int, text: str) -> None:
        """A sheet's own change text, as typed into its row."""
        for row, st in enumerate(self._candidates):
            if st.sheet_id == sheet_id:
                self._cell(row, _CHANGE).setText(text)

    def set_revision(self, sheet_id: int, text: str) -> None:
        for row, st in enumerate(self._candidates):
            if st.sheet_id == sheet_id:
                self._cell(row, 2).setText(text)

    def _accept(self) -> None:
        chosen = self.checked()
        if not chosen:
            QMessageBox.warning(self, "Release Revision", "Tick at least one sheet to release.")
            return
        said = self.changes()
        names = _sheet_names()
        for sheet_id, _text in chosen:
            if not said[sheet_id]:
                QMessageBox.warning(self, "Release Revision", "Say what changed: it goes into the revision table."
                                    if len(chosen) == 1 or not any(said.values()) else
                                    f"{names.get(sheet_id)}: say what changed — it goes into the revision table.")
                self._description.setFocus()
                return
        for sheet_id, text in chosen:              # check all before releasing any
            if not text:
                QMessageBox.warning(self, "Release Revision", f"{names.get(sheet_id)}: no revision to release as "
                                    "(the stage's list has run out) — type one, or extend the list.")
                return
            if text in {r.revision for r in revisions.history(sheet_id)}:
                QMessageBox.warning(self, "Release Revision", f"{names.get(sheet_id)} has been released as {text} "
                                    "before — a revision is used once per sheet.")
                return
        level = self._level.currentData() if self._level.count() > 1 else None
        try:
            for sheet_id, text in chosen:
                self.released.append(revisions.release(sheet_id, said[sheet_id], self._by.text(), text,
                                                       self._stage_index(), level))
        except (ValueError, rs.SchemeError) as exc:
            QMessageBox.warning(self, "Release Revision", str(exc))
            return
        self.write_pdf = self._pdf.isChecked()
        self.accept()

    def set_write_pdf(self, on: bool) -> None:
        self._pdf.setChecked(on)


class HistoryDialog(QDialog):
    def __init__(self, sheet_id: int, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        name = _sheet_names().get(sheet_id, "")
        self.setWindowTitle(f"{APP_NAME} — Revision History — {name}")
        self.setMinimumSize(640, 320)
        rows = revisions.history(sheet_id)
        self.table = QTableWidget(len(rows), 5)
        self.table.setHorizontalHeaderLabels(["Rev.", "Date", "Change", "Released by", "Stage"])
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        for i, r in enumerate(rows):
            for col, text in enumerate((r.revision, r.date, r.description, r.released_by, r.stage)):
                self.table.setItem(i, col, QTableWidgetItem(text))
        now = revisions.status(sheet_id)
        state = QLabel(now.text + (":\n" + "\n".join(f"  • {c}" for c in now.changes[:12])
                                   + ("\n  …" if len(now.changes) > 12 else "") if now.changed else "."))
        state.setWordWrap(True)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addWidget(self.table, 1)
        layout.addWidget(state)
        layout.addWidget(buttons)


_LEGEND = ("{L}  A, B, C … without I O Q S X Z, then AA      {LL}  A … Z, all letters\n"
           "{N}  1, 2, 3 …      {NN}  01, 02 …      {NNN}  001, 002 …\n"
           "Other text stays as written: P{N} → P1, P2 …   Rev {NN} → Rev 01 …\n"
           "Two counters, e.g. {L}.{N} → A.1, A.2 …: a release is a minor change (A.3) or a major one (B.1).")


def default_scheme_for_new_projects() -> rs.Scheme | None:
    """The scheme this computer's user chose for new projects (Revision Settings), if any."""
    raw = str(app_settings("Revisions").value("default_scheme", "") or "")
    if not raw:
        return None
    try:
        return rs.Scheme.from_dict(json.loads(raw))
    except (TypeError, ValueError):
        return None


class RevisionSettingsDialog(QDialog):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"{APP_NAME} — Revision Settings")
        self.setModal(True)
        self.setMinimumSize(640, 560)
        self.changed = False
        self._stages = [rs.Stage(s.name, s.pattern, list(s.starts), list(s.values))
                        for s in revisions.scheme().stages]
        self._loading = False

        # ── Numbering ─────────────────────────────────────────────────────────
        numbering = QWidget()
        self._list = QListWidget()
        self._list.setMaximumWidth(190)
        self._list.currentRowChanged.connect(self._load_stage)
        add = QPushButton("Add Stage")
        add.clicked.connect(self._add_stage)
        self._remove = QPushButton("Remove")
        self._remove.clicked.connect(self._remove_stage)
        up = QPushButton("Up")
        up.clicked.connect(lambda: self._move_stage(-1))
        down = QPushButton("Down")
        down.clicked.connect(lambda: self._move_stage(1))
        side = QVBoxLayout()
        side.addWidget(QLabel("Stages, in order:"))
        side.addWidget(self._list, 1)
        row = QHBoxLayout()
        row.addWidget(add)
        row.addWidget(self._remove)
        side.addLayout(row)
        row = QHBoxLayout()
        row.addWidget(up)
        row.addWidget(down)
        side.addLayout(row)

        self._name = QLineEdit()
        self._name.textEdited.connect(self._store_stage)
        self._by_pattern = QRadioButton("A pattern")
        self._by_list = QRadioButton("A list typed by hand")
        self._by_pattern.toggled.connect(self._store_stage)
        self._pattern = QLineEdit()
        self._pattern.textEdited.connect(self._store_stage)
        self._starts = [QSpinBox() for _ in range(3)]
        starts_row = QHBoxLayout()
        self._start_labels = []
        for i, box in enumerate(self._starts):
            box.setRange(0, 9999)
            box.setValue(1)
            box.valueChanged.connect(self._store_stage)
            label = QLabel(f"Counter {i + 1} starts at:")
            self._start_labels.append(label)
            starts_row.addWidget(label)
            starts_row.addWidget(box)
        starts_row.addStretch()
        self._values = QPlainTextEdit()
        self._values.setPlaceholderText("A, B, C, D, E, F, G, H, J, K  — commas or one per line")
        self._values.setMaximumHeight(70)
        self._values.textChanged.connect(self._store_stage)
        legend = QLabel(_LEGEND)
        legend.setStyleSheet("color: grey;")
        self._preview = QLabel()
        self._preview.setWordWrap(True)
        self._preview.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        detail = QFormLayout()
        detail.addRow("Stage name:", self._name)
        kind = QHBoxLayout()
        kind.addWidget(self._by_pattern)
        kind.addWidget(self._by_list)
        kind.addStretch()
        detail.addRow("Revisions from:", kind)
        detail.addRow("Pattern:", self._pattern)
        detail.addRow("", starts_row)
        detail.addRow("List:", self._values)
        detail.addRow("", legend)
        detail.addRow("The first 25:", self._preview)
        top = QHBoxLayout()
        top.addLayout(side)
        top.addLayout(detail, 1)
        self._for_new = QCheckBox("Use this numbering for new projects on this computer")
        self._for_new.setChecked(False)
        reset = QPushButton("Back to the Default (A, B, C …)")
        reset.clicked.connect(self._reset)
        bottom = QHBoxLayout()
        bottom.addWidget(self._for_new)
        bottom.addStretch()
        bottom.addWidget(reset)
        nl = QVBoxLayout(numbering)
        nl.addLayout(top, 1)
        nl.addWidget(QLabel("A sheet moves to the next stage when you choose that stage in Release Revision. "
                            "Changing the numbering affects future releases only."))
        nl.addLayout(bottom)

        # ── What counts ───────────────────────────────────────────────────────
        counting = QWidget()
        cl = QVBoxLayout(counting)
        cl.addWidget(QLabel("A released sheet is \"changed\" when what it shows differs from its last release.\n"
                            "Always counted: items, wires, labels, ports and segments added, moved or deleted."))
        self._counts: dict[str, QCheckBox] = {}
        now = revisions.count_settings()
        for key, (text, _default) in revisions.COUNTS.items():
            box = QCheckBox(text)
            box.setChecked(now[key])
            self._counts[key] = box
            cl.addWidget(box)
        hint = QLabel("A change of these ticks takes effect at once: every released sheet is compared again.")
        hint.setStyleSheet("color: grey;")
        cl.addWidget(hint)
        cl.addStretch()

        # ── Locking ───────────────────────────────────────────────────────────
        locking = QWidget()
        ll = QVBoxLayout(locking)
        self._lock = QCheckBox("Lock released sheets")
        self._lock.setChecked(revisions.locking())
        ll.addWidget(self._lock)
        text = QLabel("Off: a released sheet can always be edited; it then shows that it has changed (\"B ●\").\n\n"
                      "On: nothing can be changed on a released sheet's drawing until Sheet → Start Next Revision. "
                      "You can still select, look and navigate. Changes made elsewhere that show on the sheet "
                      "(an item renamed in the Device Tree, a library change) are not stopped: they mark it changed.")
        text.setWordWrap(True)
        ll.addWidget(text)
        ll.addStretch()

        # ── Title block layout (§161) ─────────────────────────────────────────
        from app.database import title_block as tb
        layout_tab = QWidget()
        lt = QVBoxLayout(layout_tab)
        lt.addWidget(QLabel("How the title block and the revision table are arranged — on every sheet of the "
                            "project that shows a title block:"))
        self._layouts: dict[str, QRadioButton] = {}
        for key, text in tb.layout_choices().items():           # with the project's company frames (§164)
            button = QRadioButton(text)
            button.setChecked(key == tb.layout_choice())
            self._layouts[key] = button
            lt.addWidget(button)
        about = QLabel("Standard: 180 × 40 mm in the bottom right corner (ISO 7200); the revision table above it "
                       "(24 mm, always there) shows the last three releases.\n\n"
                       "Bottom strip: 20 mm high along the bottom of the drawing area, the logo in the middle, "
                       "the last three releases in its left half. Up to A0's width (1189 mm); on wider sheets "
                       "(harness tables) it is that long, at the bottom right. A sheet too narrow for it (an old "
                       "A4 portrait sheet) keeps the standard layout.")
        about.setWordWrap(True)
        about.setStyleSheet("color: grey;")
        lt.addWidget(about)
        lt.addStretch()

        # ── Release outputs and project versions (§162 point 8) ───────────────
        from app.database import project_versions as pv
        outputs = QWidget()
        ol = QVBoxLayout(outputs)
        self._release_pdf = QCheckBox("Write a PDF when releasing a single sheet")
        self._release_pdf.setChecked(revisions.release_pdf())
        ol.addWidget(self._release_pdf)
        text = QLabel("Off: Release Revision writes no file (sheets are released often during the day). On: each "
                      "released sheet is also written as \"Exports/Released/‹Project› – ‹number› ‹title› – "
                      "Rev B.pdf\". Either way the Release dialog has the tick for that release.\n\n"
                      "A release's files are drawn at the moment of release and written when the project is "
                      "saved; closing without saving discards them with the release.")
        text.setWordWrap(True)
        text.setStyleSheet("color: grey;")
        ol.addWidget(text)
        ol.addSpacing(12)
        ol.addWidget(QLabel("Project versions (Project → Release Project Version…) are numbered by a pattern of "
                            "their own:"))
        version_stage = pv.scheme()
        self._version_pattern = QLineEdit(version_stage.pattern)
        self._version_pattern.textEdited.connect(self._show_versions)
        self._version_starts = [QSpinBox() for _ in range(3)]
        self._version_start_labels = []
        version_starts = QHBoxLayout()
        for i, box in enumerate(self._version_starts):
            box.setRange(0, 9999)
            box.setValue(version_stage.start(i))
            box.valueChanged.connect(self._show_versions)
            label = QLabel(f"Counter {i + 1} starts at:")
            self._version_start_labels.append(label)
            version_starts.addWidget(label)
            version_starts.addWidget(box)
        version_starts.addStretch()
        self._version_preview = QLabel()
        self._version_preview.setWordWrap(True)
        vf = QFormLayout()
        vf.addRow("Pattern:", self._version_pattern)
        vf.addRow("", version_starts)
        vf.addRow("The first 25:", self._version_preview)
        ol.addLayout(vf)
        hint = QLabel("V{N} gives V1, V2, V3 …;  {N}.{N} gives 1.1, 1.2 … with a major / minor step at release. "
                      "The counters are those of the Numbering tab. A change affects future versions only.")
        hint.setWordWrap(True)
        hint.setStyleSheet("color: grey;")
        ol.addWidget(hint)
        ol.addStretch()
        self._show_versions()

        tabs = QTabWidget()
        tabs.addTab(numbering, "Numbering")
        tabs.addTab(counting, "What Counts as a Change")
        tabs.addTab(locking, "Locking")
        tabs.addTab(layout_tab, "Title Block Layout")
        tabs.addTab(outputs, "Release Outputs")
        self.tabs = tabs
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addWidget(tabs)
        layout.addWidget(buttons)
        self._fill_list(0)

    # ── Stages ────────────────────────────────────────────────────────────────

    def _fill_list(self, select: int) -> None:
        self._loading = True
        self._list.clear()
        for stage in self._stages:
            self._list.addItem(stage.name)
        self._loading = False
        self._remove.setEnabled(len(self._stages) > 1)
        self._list.setCurrentRow(max(0, min(select, len(self._stages) - 1)))

    def _load_stage(self, row: int) -> None:
        if self._loading or not 0 <= row < len(self._stages):
            return
        stage = self._stages[row]
        self._loading = True
        self._name.setText(stage.name)
        self._by_list.setChecked(stage.is_list)
        self._by_pattern.setChecked(not stage.is_list)
        self._pattern.setText(stage.pattern)
        for i, box in enumerate(self._starts):
            box.setValue(stage.start(i))
        self._values.setPlainText(", ".join(stage.values))
        self._loading = False
        self._show_stage()

    def _store_stage(self, *_args) -> None:
        row = self._list.currentRow()
        if self._loading or not 0 <= row < len(self._stages):
            return
        stage = self._stages[row]
        stage.name = self._name.text().strip()
        stage.pattern = self._pattern.text()
        stage.starts = [box.value() for box in self._starts]
        stage.values = rs.parse_list(self._values.toPlainText()) if self._by_list.isChecked() else []
        self._list.item(row).setText(stage.name or "(no name)")
        self._show_stage()

    def _show_stage(self) -> None:
        row = self._list.currentRow()
        if not 0 <= row < len(self._stages):
            return
        stage = self._stages[row]
        by_list = self._by_list.isChecked()
        self._pattern.setEnabled(not by_list)
        self._values.setEnabled(by_list)
        counters = len(stage.counters())
        for i, (label, box) in enumerate(zip(self._start_labels, self._starts)):
            label.setVisible(not by_list and i < counters)
            box.setVisible(not by_list and i < counters)
        try:
            rs.check_stage(stage)
            self._preview.setText(", ".join(rs.preview(stage)) or "(empty)")
            self._preview.setStyleSheet("")
        except rs.SchemeError as exc:
            self._preview.setText(str(exc))
            self._preview.setStyleSheet("color: #B91C1C;")

    def _version_stage(self) -> rs.Stage:
        from app.database import project_versions as pv
        return pv.check_pattern(self._version_pattern.text(), [box.value() for box in self._version_starts])

    def _show_versions(self, *_args) -> None:
        counters = len(rs.Stage("v", self._version_pattern.text()).counters())
        for i, (label, box) in enumerate(zip(self._version_start_labels, self._version_starts)):
            label.setVisible(i < counters)
            box.setVisible(i < counters)
        try:
            self._version_preview.setText(", ".join(rs.preview(self._version_stage())))
            self._version_preview.setStyleSheet("")
        except rs.SchemeError as exc:
            self._version_preview.setText(str(exc))
            self._version_preview.setStyleSheet("color: #B91C1C;")

    def set_version_pattern(self, pattern: str) -> None:
        self._version_pattern.setText(pattern)
        self._show_versions()

    def set_release_pdf(self, on: bool) -> None:
        self._release_pdf.setChecked(on)

    def _add_stage(self) -> None:
        names = {s.name for s in self._stages}
        n = len(self._stages) + 1
        while f"Stage {n}" in names:
            n += 1
        self._stages.append(rs.Stage(f"Stage {n}", "{L}"))
        self._fill_list(len(self._stages) - 1)

    def _remove_stage(self) -> None:
        row = self._list.currentRow()
        if len(self._stages) > 1 and 0 <= row < len(self._stages):
            del self._stages[row]
            self._fill_list(row)

    def _move_stage(self, by: int) -> None:
        row = self._list.currentRow()
        other = row + by
        if 0 <= row < len(self._stages) and 0 <= other < len(self._stages):
            self._stages[row], self._stages[other] = self._stages[other], self._stages[row]
            self._fill_list(other)

    def _reset(self) -> None:
        self._stages = [rs.Stage()]
        self._fill_list(0)

    def scheme(self) -> rs.Scheme:
        return rs.Scheme([rs.Stage(s.name, s.pattern, list(s.starts), list(s.values)) for s in self._stages])

    def _accept(self) -> None:
        new = self.scheme()
        try:
            rs.check(new)
        except rs.SchemeError as exc:
            self.tabs.setCurrentIndex(0)
            QMessageBox.warning(self, "Revision Numbering", str(exc))
            return
        from app.database import project_versions as pv
        try:
            versions = self._version_stage()
        except rs.SchemeError as exc:
            self.tabs.setCurrentIndex(self.tabs.count() - 1)
            QMessageBox.warning(self, "Project Version Numbering", str(exc))
            return
        now = pv.scheme()
        counters = len(versions.counters())
        if (versions.pattern, versions.starts[:counters]) != (now.pattern, [now.start(i) for i in range(counters)]):
            pv.set_scheme(versions.pattern, versions.starts[:counters])
            self.changed = True
        if self._release_pdf.isChecked() != revisions.release_pdf():
            revisions.set_release_pdf(self._release_pdf.isChecked())
            self.changed = True
        if new.to_dict() != revisions.scheme().to_dict():
            revisions.set_scheme(new)
            self.changed = True
        counts = {key: box.isChecked() for key, box in self._counts.items()}
        if counts != revisions.count_settings():
            revisions.set_count_settings(counts)
            self.changed = True
        if self._lock.isChecked() != revisions.locking():
            revisions.set_locking(self._lock.isChecked())
            self.changed = True
        from app.database import title_block as tb
        chosen = next(key for key, button in self._layouts.items() if button.isChecked())
        if chosen != tb.layout_choice():
            tb.set_layout(chosen)
            self.changed = True
        if self._for_new.isChecked():
            settings = app_settings("Revisions")
            settings.setValue("default_scheme", json.dumps(new.to_dict()))
            settings.sync()
        self.accept()
