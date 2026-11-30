# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — Tools → Connect Claude Code… (Phase 10a, §149).

The one-time setup command for Claude Code (with the key in it), the
On / Off switch and port (per computer, not per project), a new key, and
the requests Claude Code made recently. Not modal: it stays open beside the
window while Claude Code works, and `show` is not refused because of it.
"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QApplication, QCheckBox, QDialog, QDialogButtonBox, QHBoxLayout, QLabel,
    QListWidget, QMessageBox, QPlainTextEdit, QPushButton, QSpinBox, QVBoxLayout,
)

from app.ai_access.server import AiAccessServer


class AiAccessDialog(QDialog):
    def __init__(self, server: AiAccessServer, parent=None) -> None:
        super().__init__(parent)
        self._srv = server
        self.setWindowTitle("Connect Claude Code")
        self.setMinimumWidth(620)
        lay = QVBoxLayout(self)

        intro = QLabel(
            "Claude Code can read the project open in Dendrite — including edits you have not saved — "
            "point at items, wires and nets on the canvas, and change the project: each change set is "
            "listed in the Claude Code Changes panel and undone as one step. It never saves.")
        intro.setWordWrap(True)
        lay.addWidget(intro)

        lay.addWidget(QLabel("<b>Once:</b> copy this command and paste it into a terminal."))
        self._command = QPlainTextEdit()
        self._command.setReadOnly(True)
        self._command.setFixedHeight(64)
        lay.addWidget(self._command)
        row = QHBoxLayout()
        self._copy = QPushButton("Copy Command")
        self._copy.clicked.connect(self._copy_command)
        row.addWidget(self._copy)
        hint = QLabel("It contains the key: keep it to yourself. Claude Code connects by itself from then on "
                      "(restart a Claude Code that is already running).")
        hint.setWordWrap(True)
        row.addWidget(hint, 1)
        lay.addLayout(row)

        self._enabled = QCheckBox("Let Claude Code read the open project (on this computer)")
        self._enabled.toggled.connect(self._toggle)
        lay.addWidget(self._enabled)
        self._write = QCheckBox("Let Claude Code change the project (you review and undo each change set)")
        self._write.toggled.connect(self._srv.set_write_enabled)
        lay.addWidget(self._write)
        self._lib_add = QCheckBox("Let Claude Code add new components to the library")
        self._lib_add.setToolTip("From datasheets: connectors, terminals, wires, cables, accessories, devices, "
                                 "terminal groups, Mates with")
        self._lib_add.toggled.connect(lambda on: self._srv.set_library(add=on))
        lay.addWidget(self._lib_add)
        self._lib_change = QCheckBox("…and change components that are already there")
        self._lib_change.setToolTip("A change to a component reaches every item made from it — the Changes panel "
                                    "says how many")
        self._lib_change.toggled.connect(lambda on: self._srv.set_library(change=on))
        # Indented by space beside it, not a style-sheet margin: with the Mac look a margin moved
        # only the clickable area to the right, so a click on the drawn box did nothing.
        indent = QHBoxLayout()
        indent.addSpacing(22)
        indent.addWidget(self._lib_change, 1)
        lay.addLayout(indent)
        port_row = QHBoxLayout()
        port_row.addWidget(QLabel("Port:"))
        self._port = QSpinBox()
        self._port.setRange(1024, 65535)
        self._port.editingFinished.connect(self._port_changed)
        port_row.addWidget(self._port)
        self._new_key = QPushButton("New Key…")
        self._new_key.setToolTip("Make a new key: the old command stops working, run the new one")
        self._new_key.clicked.connect(self._renew_key)
        port_row.addWidget(self._new_key)
        port_row.addStretch(1)
        lay.addLayout(port_row)
        self._state = QLabel("")
        self._state.setWordWrap(True)
        lay.addWidget(self._state)

        lay.addWidget(QLabel("Recent requests:"))
        self._log = QListWidget()
        self._log.setMinimumHeight(140)
        lay.addWidget(self._log)

        note = QLabel("What Claude Code reads from the project is sent to Anthropic, as with any work "
                      "you do in Claude Code.")
        note.setWordWrap(True)
        note.setStyleSheet("color: gray;")
        lay.addWidget(note)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.close)
        lay.addWidget(buttons)

        server.changed.connect(self._refresh)
        self._refresh()

    def _refresh(self) -> None:
        srv = self._srv
        self._command.setPlainText(srv.claude_command())
        self._enabled.blockSignals(True)
        self._enabled.setChecked(srv.enabled)
        self._enabled.blockSignals(False)
        self._write.blockSignals(True)
        self._write.setChecked(srv.write_enabled)
        self._write.setEnabled(srv.enabled)
        self._write.blockSignals(False)
        for box, on, enabled in ((self._lib_add, srv.library_add_enabled, srv.enabled and srv.write_enabled),
                                 (self._lib_change, srv.library_change_enabled,
                                  srv.enabled and srv.write_enabled and srv.library_add_enabled)):
            box.blockSignals(True)
            box.setChecked(on)
            box.setEnabled(enabled)
            box.blockSignals(False)
        if not self._port.hasFocus():
            self._port.setValue(srv.port)
        if srv.running:
            self._state.setText(f"On — Claude Code connects to {srv.url}.")
        elif srv.error:
            self._state.setText(f"Off: {srv.error}. Choose another port (then run the new command).")
        else:
            self._state.setText("Off — Claude Code cannot read projects.")
        self._log.clear()
        self._log.addItems([r.text() for r in srv.log] or ["(none yet)"])

    def _copy_command(self) -> None:
        QApplication.clipboard().setText(self._srv.claude_command())
        self._copy.setText("Copied")

    def _toggle(self, on: bool) -> None:
        self._srv.set_enabled(on)

    def _port_changed(self) -> None:
        if self._port.value() != self._srv.port:
            self._srv.set_port(self._port.value())
            self._refresh()

    def _renew_key(self) -> None:
        if QMessageBox.question(
                self, "New Key",
                "Make a new key? Claude Code cannot connect with the old one: run the new command afterwards "
                "(first `claude mcp remove dendrite`).") != QMessageBox.StandardButton.Yes:
            return
        self._srv.new_key()
        self._refresh()

    def done(self, r: int) -> None:  # noqa: D401 — Qt override
        try:
            self._srv.changed.disconnect(self._refresh)
        except (RuntimeError, TypeError):
            pass
        super().done(r)
