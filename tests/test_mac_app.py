# SPDX-License-Identifier: AGPL-3.0-or-later
"""
The installed Mac app (§168): Dendrite starts itself again for its helpers,
and a project double-clicked in Finder opens.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import pytest
from PySide6.QtCore import QEvent, QTimer
from PySide6.QtGui import QFileOpenEvent

from app.models.project import project
from app.utils import installed
from test_ai_access import drawn  # noqa: F401  (fixture)
from test_device_parts import lib, qapp  # noqa: F401  (fixtures)

ROOT = Path(__file__).resolve().parent.parent
STEP_SAMPLE = ROOT / "STEP samples" / "c-dt04-4p-a-3d.stp"


def test_from_the_source_folder_the_helpers_are_python():
    assert not installed.is_installed()
    assert installed.program_command("--new-window", "a.dhelms") == [
        sys.executable, str(ROOT / "app" / "main.py"), "--new-window", "a.dhelms"]
    assert installed.step_worker_command("m.stp", "out.json") == [
        sys.executable, "-m", "app.cad.step_worker", "m.stp", "out.json"]


def test_installed_the_app_starts_itself_again(monkeypatch):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    assert installed.is_installed()
    assert installed.program_command("--new-window", "a.dhelms") == [sys.executable, "--new-window", "a.dhelms"]
    assert installed.step_worker_command("m.stp", "o.json") == [sys.executable, "--step-worker", "m.stp", "o.json"]
    from app.cad import step_run
    cmd, _cwd = step_run.command("m.stp", "o.json")
    assert cmd[1] == "--step-worker"
    assert installed.save_folder() != ROOT / "seeds", "a save box never starts inside the app"


@pytest.mark.skipif(not STEP_SAMPLE.exists(), reason="no STEP sample")
def test_main_py_is_also_the_step_reader(tmp_path):
    out = tmp_path / "views.json"
    run = subprocess.run([sys.executable, str(ROOT / "app" / "main.py"), "--step-worker", str(STEP_SAMPLE), str(out)],
                         capture_output=True, text=True, timeout=300, check=False)
    assert run.returncode == 0, run.stderr
    assert "progress 8 8 Done" in run.stdout
    assert set(json.loads(out.read_text())["views"]) >= {"+X", "-X"}


def test_finder_files_wait_until_the_window_is_ready(qapp, tmp_path):
    import app.main as main_mod
    finder = main_mod.FinderFiles()
    a = tmp_path / "a.dhelms"
    assert finder.eventFilter(qapp, QFileOpenEvent(str(a)))
    assert finder.waiting == [a]
    assert not finder.eventFilter(qapp, QFileOpenEvent(str(tmp_path / "notes.txt"))), "only projects"

    class Window:
        opened: list[Path] = []

        def open_from_finder(self, path: Path) -> None:
            self.opened.append(path)

    finder.window = Window()  # type: ignore[assignment]
    b = tmp_path / "b.dhelms"
    assert finder.eventFilter(qapp, QFileOpenEvent(str(b)))
    assert Window.opened == [b]
    assert not finder.eventFilter(qapp, QEvent(QEvent.Type.Show))


def test_a_finder_file_opens_in_a_new_window_when_a_project_is_open(drawn, tmp_path):
    win = drawn["win"]
    other = tmp_path / "other.dhelms"
    with patch.object(win, "open_in_new_window") as new, patch.object(win, "open_at_start") as here:
        win.open_from_finder(other)
        new.assert_called_once_with(other)
        here.assert_not_called()
        new.reset_mock()
        win.open_from_finder(project.path)
        new.assert_not_called()                 # its own project: the window comes to the front


def test_a_finder_file_opens_here_when_no_project_is_open(drawn, tmp_path):
    win = drawn["win"]
    project.close_project()
    target = tmp_path / "p.dhelms"
    with patch.object(win, "open_in_new_window") as new, patch.object(win, "open_at_start") as here:
        win.open_from_finder(target)
        here.assert_called_once_with(target)
        new.assert_not_called()


def test_a_finder_file_closes_the_start_window(drawn, tmp_path, qapp):
    from app.windows.dialogs import start_dialog as sd
    win = drawn["win"]
    project.close_project()
    target = tmp_path / "p.dhelms"
    results = []
    with patch.object(win, "open_at_start") as here, patch.object(sd, "show_at_startup", lambda: True, create=True):
        def finder_message() -> None:
            win.open_from_finder(target)

        dlg = sd.StartDialog(win)
        QTimer.singleShot(50, finder_message)
        results.append(dlg.exec())
        qapp.processEvents()
        assert results == [sd.StartDialog.DialogCode.Rejected]
        here.assert_called_once_with(target)
