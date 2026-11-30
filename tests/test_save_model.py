# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Saving: a project is edited in a working copy, so its .dhelms file only
changes on Save. Don't Save on close discards the edits, Cancel keeps the
project (and the app) open, and a project without changes closes silently.
"""
import os
import sqlite3
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import QMessageBox

from app.database.connection import db
from app.models.project import project

from test_wire_pin_links import qapp  # noqa: F401


def _sheets_on_disk(path: Path) -> list[str]:
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        return [r[0] for r in conn.execute("SELECT name FROM sheets ORDER BY id")]
    finally:
        conn.close()


@pytest.fixture
def path(tmp_path):
    p = tmp_path / "save.dhelms"
    project.new_project(p, "Save")
    project.create_sheet("First", "logical", "A4", 210, 297)
    project.close_project()          # saved: the file has "First"
    yield p
    if project.is_open:
        project.close_project(save=False)


def test_file_changes_only_on_save(path):
    project.open_project(path)
    assert db.path != path and project.path == path, "edits go to a working copy"
    assert not project.is_dirty
    project.create_sheet("Second", "logical", "A4", 210, 297)
    assert project.is_dirty
    assert _sheets_on_disk(path) == ["First"], "the file is untouched until Save"
    project.save_project()
    assert not project.is_dirty
    assert _sheets_on_disk(path) == ["First", "Second"]
    assert path.with_suffix(".json").exists(), "the snapshot sits next to the real file"


def test_close_without_saving_discards(path):
    project.open_project(path)
    project.create_sheet("Second", "logical", "A4", 210, 297)
    work_dir = db.path.parent
    project.close_project(save=False)
    assert _sheets_on_disk(path) == ["First"]
    assert not work_dir.exists(), "the working copy is removed"
    project.open_project(path)
    assert [s["name"] for s in project.get_sheets()] == ["First"]


@pytest.fixture
def win(qapp, path):
    from app.windows.main_window import MainWindow
    project.open_project(path)
    w = MainWindow()
    w._on_project_opened()
    w._open_sheet(project.get_sheets()[0]["id"])     # no sheet opens by itself (section 101)
    project.mark_saved()
    yield w
    if project.is_open:
        project.close_project(save=False)
    w.close()


def _answer(monkeypatch, button):
    asked = []

    def fake_exec(box):
        asked.append(box.text())
        return button
    monkeypatch.setattr(QMessageBox, "exec", fake_exec)
    return asked


def test_cancel_keeps_project_and_app_open(win, monkeypatch, path):
    project.create_sheet("Second", "logical", "A4", 210, 297)
    asked = _answer(monkeypatch, QMessageBox.StandardButton.Cancel)
    event = QCloseEvent()
    win.closeEvent(event)
    assert asked and not event.isAccepted(), "quitting is cancelled"
    assert project.is_open and project.is_dirty
    assert _sheets_on_disk(path) == ["First"]


def test_dont_save_discards(win, monkeypatch, path):
    project.create_sheet("Second", "logical", "A4", 210, 297)
    _answer(monkeypatch, QMessageBox.StandardButton.Discard)
    event = QCloseEvent()
    win.closeEvent(event)
    assert event.isAccepted() and not project.is_open
    assert _sheets_on_disk(path) == ["First"], "Don't Save leaves the file as last saved"


def test_save_on_close_writes(win, monkeypatch, path):
    project.create_sheet("Second", "logical", "A4", 210, 297)
    _answer(monkeypatch, QMessageBox.StandardButton.Save)
    win._close_project()
    assert not project.is_open
    assert _sheets_on_disk(path) == ["First", "Second"]


def test_no_question_without_changes(win, monkeypatch):
    asked = _answer(monkeypatch, QMessageBox.StandardButton.Cancel)
    win._close_project()
    assert asked == [] and not project.is_open, "nothing to save: closes without asking"


def test_title_marks_unsaved_changes(win):
    win._refresh_modified()
    assert not win.isWindowModified(), "opening (with its automatic upkeep) is not a change"
    project.create_sheet("Second", "logical", "A4", 210, 297)
    win._refresh_modified()
    assert win.isWindowModified() and "[*]" in win.windowTitle()
    win._save_project()
    assert not win.isWindowModified()


def _flush_deletes():
    """Let Qt destroy widgets scheduled for deletion, as its event loop does in the app."""
    from PySide6.QtCore import QCoreApplication, QEvent
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    QCoreApplication.processEvents()


def test_dont_save_after_deleting_a_wire_closes_cleanly(win, monkeypatch, path):
    """Reported: delete a wire, Don't Save → 'Could not save: Internal C++ object
    (QLabel) already deleted'. The welcome screen had been destroyed by Qt when
    the first sheet replaced it."""
    from test_wire_pin_links import _wires
    from app.models.net import Point
    _flush_deletes()                                  # as in the running app
    win._scene.wire_drawn.emit([Point(20, 20), Point(60, 20)])
    project.mark_saved()
    (wire,) = _wires(win)
    win._delete_annotations([wire.segment_id], [], [])
    assert project.is_dirty
    errors = []
    monkeypatch.setattr(QMessageBox, "critical", staticmethod(lambda *a: errors.append(a[2])))
    _answer(monkeypatch, QMessageBox.StandardButton.Discard)
    event = QCloseEvent()
    win.closeEvent(event)
    assert errors == [], errors
    assert event.isAccepted() and not project.is_open
    assert win.centralWidget() is not None and "Welcome" in win.centralWidget().text()


def test_deleting_the_last_sheet_shows_the_welcome_screen(win):
    _flush_deletes()
    (sheet,) = project.get_sheets()
    win._delete_sheet(sheet["id"])
    from app.windows.sheet_area import SheetArea      # section 101: the project stays open, no tabs
    assert isinstance(win.centralWidget(), SheetArea) and win._area.all_views() == []
    assert win._scene is None and win._current_sheet_id is None
    _flush_deletes()
    win._close_project_silent(save=False)              # shown again: no stale widget
    assert "Welcome" in win.centralWidget().text()
