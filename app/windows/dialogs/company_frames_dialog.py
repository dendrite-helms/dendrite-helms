# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — Project → Company Frames… (Phase 11d part 1, design log §164).

The project's company frames: New… (starting from the standard title block),
Duplicate…, Rename…, Delete, Import… / Export… (a .dhframe file, to pass a
frame to a colleague). For the chosen one: Edit Title Block… (the editor in
frame mode), its borders per paper size — Add Border… (starting from
Dendrite's own frame), Edit Border…, Zones…, Remove Border — Use for This
Project, and Default for New Projects (Preferences on this computer).
Emits frames_changed after every change: the open sheets follow.
"""

from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QDoubleSpinBox, QFileDialog, QFormLayout, QHBoxLayout, QInputDialog, QLabel,
    QListWidget, QListWidgetItem, QMessageBox, QPushButton, QSpinBox, QVBoxLayout, QWidget,
)

from app.canvas.symbol_drawing import symbol_image
from app.database import company_frames as cf
from app.database.undo import undo
from app.utils.constants import APP_NAME

FILE_FILTER = "Dendrite company frames (*.dhframe)"


class ZonesDialog(QDialog):
    """A border's zones: how many columns and rows, and where its drawing area is (page mm)."""

    def __init__(self, paper: str, width: float, height: float, columns: int, rows: int,
                 area: tuple[float, float, float, float], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"{APP_NAME} — Zones of the {paper} Border")
        lay = QVBoxLayout(self)
        note = QLabel("Sheet port references (\"3.F8\") and \"nothing under the title block\" follow these. "
                      "Count the zones the border shows — columns are numbered 1, 2 … from the left, rows "
                      "lettered A, B … from the top — and give its drawing area: the room inside the border, "
                      f"in mm from the page's top left corner (the page is {width:g} × {height:g} mm).")
        note.setWordWrap(True)
        lay.addWidget(note)
        form = QFormLayout()
        self.columns, self.rows = QSpinBox(), QSpinBox()
        for box, value in ((self.columns, columns), (self.rows, rows)):
            box.setRange(1, 200)
            box.setValue(value)
        form.addRow("Columns:", self.columns)
        form.addRow("Rows:", self.rows)
        self.edges: list[QDoubleSpinBox] = []
        for label, value, top in (("Drawing area — left:", area[0], width), ("top:", area[1], height),
                                  ("right:", area[2], width), ("bottom:", area[3], height)):
            box = QDoubleSpinBox()
            box.setRange(0, top)
            box.setDecimals(1)
            box.setSuffix(" mm")
            box.setValue(value)
            self.edges.append(box)
            form.addRow(label, box)
        lay.addLayout(form)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        lay.addWidget(buttons)

    def area(self) -> tuple[float, float, float, float]:
        return (self.edges[0].value(), self.edges[1].value(), self.edges[2].value(), self.edges[3].value())


class CompanyFramesDialog(QDialog):
    frames_changed = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"{APP_NAME} — Company Frames")
        self.resize(860, 560)
        lay = QVBoxLayout(self)
        intro = QLabel("A company frame is your own title block — and, per paper size, your own border with its "
                       "zones — drawn in the editor. The project uses one for every sheet that shows a title "
                       "block (also under Sheet → Title Block… → Layout).")
        intro.setWordWrap(True)
        lay.addWidget(intro)
        body = QHBoxLayout()

        left = QVBoxLayout()
        self.frames = QListWidget()
        self.frames.setFixedWidth(250)
        self.frames.currentItemChanged.connect(lambda *_: self._show())
        left.addWidget(self.frames, 1)
        self._buttons: dict[str, QPushButton] = {}

        def button(row: QHBoxLayout | QVBoxLayout, key: str, text: str, slot, tip: str = "") -> None:
            b = QPushButton(text)
            b.setAutoDefault(False)
            b.setToolTip(tip)
            b.clicked.connect(slot)
            self._buttons[key] = b
            row.addWidget(b)

        r1, r2 = QHBoxLayout(), QHBoxLayout()
        button(r1, "new", "New…", self._new, "A new frame; its title block starts as the standard one")
        button(r1, "dup", "Duplicate…", self._duplicate)
        button(r1, "rename", "Rename…", self._rename)
        button(r2, "delete", "Delete", self._delete)
        button(r2, "import", "Import…", self._import, "A frame from a .dhframe file")
        button(r2, "export", "Export…", self._export, "Write the frame to a .dhframe file, for a colleague")
        left.addLayout(r1)
        left.addLayout(r2)
        body.addLayout(left)

        right = QVBoxLayout()
        self.picture = QLabel()
        self.picture.setFixedHeight(190)
        self.picture.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.picture.setStyleSheet("background: white; border: 1px solid palette(mid);")
        right.addWidget(self.picture)
        row = QHBoxLayout()
        button(row, "block", "Edit Title Block…", self._edit_block)
        self.block_note = QLabel("")
        self.block_note.setStyleSheet("color: grey;")
        row.addWidget(self.block_note, 1)
        right.addLayout(row)
        right.addWidget(QLabel("<b>Borders</b> — a sheet of a size without one keeps Dendrite's border:"))
        self.borders = QListWidget()
        self.borders.setIconSize(QSize(72, 48))
        self.borders.currentItemChanged.connect(lambda *_: self._update())
        right.addWidget(self.borders, 1)
        row = QHBoxLayout()
        button(row, "add", "Add Border…", self._add_border, "For a paper size, starting from Dendrite's own frame")
        button(row, "edit", "Edit Border…", self._edit_border)
        button(row, "zones", "Zones…", self._zones)
        button(row, "remove", "Remove Border", self._remove_border)
        row.addStretch()
        right.addLayout(row)
        body.addLayout(right, 1)
        lay.addLayout(body, 1)

        row = QHBoxLayout()
        button(row, "use", "Use for This Project", self._use)
        button(row, "default", "Default for New Projects", self._default,
               "New projects on this computer start with a copy of this frame")
        self.state = QLabel("")
        self.state.setWordWrap(True)
        row.addWidget(self.state, 1)
        close = QPushButton("Close")
        close.setAutoDefault(False)
        close.clicked.connect(self.reject)
        row.addWidget(close)
        lay.addLayout(row)
        self.reload()

    # ── State ───────────────────────────────────────────────────────────────

    def reload(self, select: int | None = None) -> None:
        keep = select if select is not None else self.current_id()
        used = cf.chosen()
        self.frames.blockSignals(True)
        self.frames.clear()
        for frame in cf.all_frames():
            item = QListWidgetItem(("✓  " if used is not None and used.id == frame.id else "     ") + frame.name)
            item.setData(Qt.ItemDataRole.UserRole, frame.id)
            self.frames.addItem(item)
            if frame.id == keep:
                self.frames.setCurrentItem(item)
        self.frames.blockSignals(False)
        if self.frames.currentItem() is None and self.frames.count():
            self.frames.setCurrentRow(0)
        self._show()

    def current_id(self) -> int | None:
        item = self.frames.currentItem()
        return int(item.data(Qt.ItemDataRole.UserRole)) if item is not None else None

    def current(self) -> cf.CompanyFrame | None:
        return cf.get(self.current_id())

    def current_size(self) -> tuple[float, float] | None:
        item = self.borders.currentItem()
        return tuple(item.data(Qt.ItemDataRole.UserRole)) if item is not None else None   # type: ignore[return-value]

    def _show(self) -> None:
        frame = self.current()
        self.borders.clear()
        if frame is None:
            self.picture.setPixmap(QPixmap())
            self.picture.setText("No company frame yet — New… starts one from the standard title block.")
            self.block_note.setText("")
        else:
            w, h = cf.block_size(frame)
            self.picture.setPixmap(QPixmap.fromImage(symbol_image(frame.block, 560)).scaledToHeight(
                186, Qt.TransformationMode.SmoothTransformation))
            odd = cf.unknown_fields(frame.block)
            self.block_note.setText(f"Title block {w:g} × {h:g} mm"
                                    + (f" — not filled: {', '.join('{' + f + '}' for f in odd)}" if odd else ""))
            for key in sorted(frame.borders, key=lambda k: cf.key_size(k)[0] * cf.key_size(k)[1]):
                border = frame.borders[key]
                pw, ph = cf.key_size(key)
                item = QListWidgetItem(QIcon(QPixmap.fromImage(symbol_image(border.drawing, 144))),
                                       f"{cf.size_label(pw, ph)} — {border.columns} × {border.rows} zones")
                item.setData(Qt.ItemDataRole.UserRole, (pw, ph))
                self.borders.addItem(item)
        self._update()

    def _update(self) -> None:
        frame = self.current()
        used = cf.chosen()
        for key in ("dup", "rename", "delete", "export", "block", "add", "use", "default"):
            self._buttons[key].setEnabled(frame is not None)
        for key in ("edit", "zones", "remove"):
            self._buttons[key].setEnabled(frame is not None and self.current_size() is not None)
        mine = frame is not None and used is not None and used.id == frame.id
        self._buttons["use"].setText("Stop Using (Standard Title Block)" if mine else "Use for This Project")
        default = cf.default_name()
        self.state.setText(("This project uses “" + used.name + "”. " if used is not None
                            else "This project uses a built-in layout. ")
                           + (f"New projects start with “{default}”." if default else ""))

    def _fail(self, exc: Exception) -> None:
        QMessageBox.warning(self, APP_NAME, str(exc))

    def _done(self, select: int | None = None) -> None:
        self.reload(select)
        self.frames_changed.emit()

    def _ask_name(self, title: str, start: str = "") -> str | None:
        name, ok = QInputDialog.getText(self, APP_NAME, title, text=start)
        return name.strip() if ok and name.strip() else None

    # ── Frames ──────────────────────────────────────────────────────────────

    def _new(self) -> None:
        name = self._ask_name("Name of the company frame (e.g. your company's name):")
        if name is None:
            return
        try:
            with undo.step("New Company Frame"):
                frame = cf.create(name)
        except cf.FrameRefused as exc:
            return self._fail(exc)
        self._done(frame.id)

    def _duplicate(self) -> None:
        frame = self.current()
        name = self._ask_name("Name of the copy:", f"{frame.name} copy") if frame else None
        if frame is None or name is None:
            return
        try:
            with undo.step("Duplicate Company Frame"):
                new = cf.duplicate(frame.id, name)
        except cf.FrameRefused as exc:
            return self._fail(exc)
        self._done(new.id)

    def _rename(self) -> None:
        frame = self.current()
        name = self._ask_name("New name:", frame.name) if frame else None
        if frame is None or name is None or name == frame.name:
            return
        try:
            with undo.step("Rename Company Frame"):
                cf.rename(frame.id, name)
        except cf.FrameRefused as exc:
            return self._fail(exc)
        self._done(frame.id)

    def _delete(self) -> None:
        frame = self.current()
        if frame is None:
            return
        used = cf.chosen()
        extra = "\n\nThe project uses it: its sheets go back to the standard title block." \
            if used is not None and used.id == frame.id else ""
        if QMessageBox.question(self, APP_NAME, f"Delete the company frame “{frame.name}”?{extra}"
                                ) != QMessageBox.StandardButton.Yes:
            return
        with undo.step("Delete Company Frame"):
            cf.delete(frame.id)
        self._done()

    def _export(self) -> None:
        frame = self.current()
        if frame is None:
            return
        path, _ = QFileDialog.getSaveFileName(self, "Export Company Frame", f"{frame.name}.dhframe", FILE_FILTER)
        if not path:
            return
        Path(path).write_text(json.dumps(cf.to_portable(frame), indent=1))
        self.state.setText(f"Written: {path}")

    def _import(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Import Company Frame", "", FILE_FILTER)
        if path:
            self.import_file(path)

    def import_file(self, path: str) -> None:
        try:
            entry = json.loads(Path(path).read_text())
            if not isinstance(entry, dict) or not isinstance(entry.get("block"), dict):
                raise ValueError("no title block in it")
            with undo.step("Import Company Frame"):
                frame = cf.from_portable(entry)
        except (OSError, ValueError, cf.FrameRefused) as exc:
            return self._fail(ValueError(f"{Path(path).name} is not a company frame file ({exc})."))
        self._done(frame.id)

    # ── The title block and the borders ─────────────────────────────────────

    def _editor(self, drawing: dict, title: str) -> dict | None:
        from app.windows.symbol_editor import SymbolEditor
        editor = SymbolEditor(drawing, title, parent=self, frame=True)
        return editor.result_data() if editor.exec() == SymbolEditor.DialogCode.Accepted else None

    def _edit_block(self) -> None:
        frame = self.current()
        if frame is None:
            return
        drawing = self._editor(frame.block, f"{frame.name} — Title Block")
        if drawing is None:
            return
        try:
            with undo.step("Edit Title Block Drawing"):
                cf.save_block(frame.id, drawing)
        except cf.FrameRefused as exc:
            return self._fail(exc)
        self._done(frame.id)

    def _add_border(self) -> None:
        frame = self.current()
        if frame is None:
            return
        sizes = [(w, h) for w, h in cf.border_sizes() if cf.border_for(frame, w, h) is None]
        if not sizes:
            QMessageBox.information(self, APP_NAME, "The frame has a border for every page size already.")
            return
        labels = [cf.size_label(w, h) for w, h in sizes]
        name, ok = QInputDialog.getItem(
            self, APP_NAME, "A border for the page size — the standard papers, and every size a sheet of this "
            "project has (a border fits exactly one size):", labels, 0, False)
        if not ok:
            return
        w, h = sizes[labels.index(name)]
        drawing = self._editor(cf.standard_border(w, h), f"{frame.name} — {name} Border")
        if drawing is None:
            return
        columns, rows, area = cf.standard_zones(w, h)
        zones = ZonesDialog(name, w, h, columns, rows, area, self)
        if zones.exec() != ZonesDialog.DialogCode.Accepted:
            return
        self._store_border(frame, w, h, drawing, zones.columns.value(), zones.rows.value(), zones.area())

    def _store_border(self, frame, w: float, h: float, drawing: dict, columns: int, rows: int, area) -> None:
        try:
            with undo.step("Company Frame Border"):
                cf.set_border(frame.id, w, h, drawing, columns, rows, area)
        except cf.FrameRefused as exc:
            return self._fail(exc)
        self._done(frame.id)

    def _edit_border(self) -> None:
        frame, size = self.current(), self.current_size()
        border = cf.border_for(frame, *size) if frame is not None and size is not None else None
        if frame is None or size is None or border is None:
            return
        drawing = self._editor(border.drawing, f"{frame.name} — {cf.size_label(*size)} Border")
        if drawing is not None:
            self._store_border(frame, size[0], size[1], drawing, border.columns, border.rows, border.area)

    def _zones(self) -> None:
        frame, size = self.current(), self.current_size()
        border = cf.border_for(frame, *size) if frame is not None and size is not None else None
        if frame is None or size is None or border is None:
            return
        zones = ZonesDialog(cf.size_label(*size), size[0], size[1], border.columns, border.rows, border.area, self)
        if zones.exec() == ZonesDialog.DialogCode.Accepted:
            self._store_border(frame, size[0], size[1], border.drawing, zones.columns.value(), zones.rows.value(),
                               zones.area())

    def _remove_border(self) -> None:
        frame, size = self.current(), self.current_size()
        if frame is None or size is None:
            return
        with undo.step("Remove Border"):
            cf.remove_border(frame.id, *size)
        self._done(frame.id)

    # ── Using it ────────────────────────────────────────────────────────────

    def _use(self) -> None:
        frame = self.current()
        if frame is None:
            return
        used = cf.chosen()
        with undo.step("Title Block Layout"):
            cf.use(None if used is not None and used.id == frame.id else frame.id)
        self._done(frame.id)

    def _default(self) -> None:
        frame = self.current()
        if frame is None:
            return
        if cf.default_name() == frame.name:
            cf.set_default(None)
        else:
            cf.set_default(frame.id)
        self._update()
