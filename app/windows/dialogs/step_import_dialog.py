# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — Import Views from STEP (Phase 11e, design log §163).

The STEP worker draws the model flat from six directions (in its own
process; a progress bar meanwhile). The user names each picture — Top, Pin
side, Cable side, Bottom, Side (left / right) or Not needed — and turns it
in 90° steps or mirrors it. A connector needs Top and Pin side, a device
Top. `choices()` is what `part_views.import_step` takes.
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

from PySide6.QtCore import QProcess, QRectF, QSize, Qt
from PySide6.QtGui import QPainter, QPalette
from PySide6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QMessageBox, QProgressBar,
    QPushButton, QStackedWidget, QVBoxLayout, QWidget,
)

from app.cad import step_run
from app.cad import view_geometry as vg
from app.canvas.view_drawing import paint_view, view_path
from app.database import part_views as pv
from app.utils.constants import APP_NAME

NOT_NEEDED = ""


class ViewThumb(QWidget):
    """One picture, drawn fitted, in the window's text colour."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumSize(QSize(170, 150))
        self._lines: vg.Lines = []
        self._path = None
        self._w = self._h = 0.0

    def set_lines(self, lines: vg.Lines) -> None:
        left, top, right, bottom = vg.bounds(lines)
        self._lines = vg.shifted(lines, -left, -top)
        self._path = view_path(self._lines)
        self._w, self._h = right - left, bottom - top
        self.update()

    def paintEvent(self, _event) -> None:  # type: ignore[override]
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self._path is not None:
            paint_view(p, self._path, self._w, self._h, QRectF(self.rect()),
                       self.palette().color(QPalette.ColorRole.WindowText), 1.0, 8)
        p.end()


class _Card(QFrame):
    """A picture with its name drop-down, turn and mirror buttons."""

    def __init__(self, number: int, key: str, raw: vg.RawView, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.key, self.raw = key, raw
        self.turn, self.mirror = 0, False
        self.setFrameShape(QFrame.Shape.StyledPanel)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 6, 6, 6)
        head = QLabel(f"Picture {number}")
        head.setStyleSheet("color: grey;")
        lay.addWidget(head)
        self.thumb = ViewThumb()
        lay.addWidget(self.thumb, 1)
        self.name = QComboBox()
        self.name.addItem("Not needed", NOT_NEEDED)
        for key_name in vg.ORDER:
            self.name.addItem(vg.NAMES[key_name], key_name)
        lay.addWidget(self.name)
        row = QHBoxLayout()
        for text, tip, slot in (("↺", "Turn 90° to the left", lambda: self._turn(-1)),
                                ("↻", "Turn 90° to the right", lambda: self._turn(1)),
                                ("⇋", "Mirror (left ↔ right)", self._mirror)):
            b = QPushButton(text)
            b.setToolTip(tip)
            b.setFixedWidth(36)
            b.clicked.connect(slot)
            row.addWidget(b)
        row.addStretch()
        lay.addLayout(row)
        self._redraw()

    def _turn(self, step: int) -> None:
        self.turn = (self.turn + step) % 4
        self._redraw()

    def _mirror(self) -> None:
        self.mirror = not self.mirror
        self._redraw()

    def _redraw(self) -> None:
        self.thumb.set_lines(vg.transform(self.raw.lines, self.turn, self.mirror))

    def choice(self) -> tuple[str, int, bool]:
        return (str(self.name.currentData() or ""), self.turn, self.mirror)


class StepImportDialog(QDialog):
    """Draw a STEP file's six pictures and let the user name them. Accepted: result() and choices()."""

    def __init__(self, component_name: str, component_type: str, step_path: str | Path,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._path = Path(step_path)
        self._type = component_type
        self._result: dict | None = None
        self._cards: list[_Card] = []
        self._tmp = tempfile.TemporaryDirectory()
        self._out = Path(self._tmp.name) / "result.json"
        self._process: QProcess | None = None
        self.setWindowTitle(f"{APP_NAME} — Import Views from STEP — {component_name}")
        self.setMinimumSize(780, 560)
        self.setModal(True)

        lay = QVBoxLayout(self)
        need = " and ".join(vg.NAMES[n] for n in pv.required(component_type))
        self._intro = QLabel(f"<b>{self._path.name}</b> — the model drawn from six directions. "
                             f"Name each picture you want to keep ({need} required), "
                             "turn or mirror it so it looks right; the rest stay “Not needed”.")
        self._intro.setWordWrap(True)
        lay.addWidget(self._intro)

        self._stack = QStackedWidget()
        busy = QWidget()
        bl = QVBoxLayout(busy)
        bl.addStretch()
        self._status = QLabel("Reading the model…")
        self._status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        bl.addWidget(self._status)
        self._bar = QProgressBar()
        self._bar.setRange(0, 8)
        bl.addWidget(self._bar)
        bl.addStretch()
        self._stack.addWidget(busy)
        self._grid_host = QWidget()
        self._grid = QGridLayout(self._grid_host)
        self._stack.addWidget(self._grid_host)
        lay.addWidget(self._stack, 1)

        self._size = QLabel("")
        self._size.setStyleSheet("color: grey;")
        lay.addWidget(self._size)
        self._buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self._buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Import")
        self._buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(False)
        self._buttons.accepted.connect(self._accept)
        self._buttons.rejected.connect(self.reject)
        lay.addWidget(self._buttons)

        hit = step_run.cached(self._path)
        if hit is not None:
            self._show(hit)
        else:
            self._start()

    # ── The worker ──────────────────────────────────────────────────────────

    def _start(self) -> None:
        cmd, cwd = step_run.command(self._path, self._out)
        proc = QProcess(self)
        proc.setWorkingDirectory(str(cwd))
        proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        proc.readyReadStandardOutput.connect(self._on_output)
        proc.finished.connect(self._on_finished)
        self._process = proc
        proc.start(cmd[0], cmd[1:])

    def _on_output(self) -> None:
        if self._process is None:
            return
        text = bytes(self._process.readAllStandardOutput().data()).decode(errors="replace")
        for line in text.splitlines():
            parts = line.split(" ", 3)
            if len(parts) == 4 and parts[0] == "progress":
                self._bar.setRange(0, int(parts[2]))
                self._bar.setValue(int(parts[1]))
                self._status.setText(parts[3] + "…")

    def _on_finished(self, *_args) -> None:
        result: dict = {}
        if self._out.is_file():
            try:
                result = json.loads(self._out.read_text())
            except ValueError:
                result = {}
        if not result:
            result = {"error": f"{self._path.name}: the model could not be read."}
        if result.get("error"):
            QMessageBox.warning(self, APP_NAME, str(result["error"]))
            self.reject()
            return
        step_run.remember(self._path, result)
        result["file"] = self._path.name
        self._show(result)

    def _show(self, result: dict) -> None:
        self._result = result
        raws = pv.raw_views(result)
        for i, key in enumerate(vg.DIRECTION_KEYS):
            raw = raws.get(key)
            if raw is None:
                continue
            card = _Card(i + 1, key, raw)
            self._cards.append(card)
            self._grid.addWidget(card, i // 3, i % 3)
        size = result.get("size") or []
        if len(size) == 3:
            self._size.setText(f"Model size: {size[0]:.1f} × {size[1]:.1f} × {size[2]:.1f} mm — "
                               "the views are stored at real size; hidden lines are left out.")
        self._stack.setCurrentIndex(1)
        self._buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(True)

    # ── Answer ──────────────────────────────────────────────────────────────

    def choices(self) -> dict[str, tuple[str, int, bool]]:
        return {c.key: c.choice() for c in self._cards}

    def result_data(self) -> dict:
        return self._result or {}

    def _accept(self) -> None:
        try:
            pv.check_choices(self._type, self.choices())
        except pv.ViewError as exc:
            QMessageBox.warning(self, APP_NAME, str(exc))
            return
        self.accept()

    def done(self, r: int) -> None:  # type: ignore[override]
        if self._process is not None and self._process.state() != QProcess.ProcessState.NotRunning:
            self._process.kill()
            self._process.waitForFinished(2000)
        super().done(r)
