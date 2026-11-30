# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Grid settings: project-default visible and snap grids, a per-sheet override,
Sheet → Grid Settings… applying them live, and tools snapping to the result.
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest
from PySide6.QtCore import QPointF

from app.canvas.sheet_scene import SceneMode
from app.database.connection import db
from app.models.project import project
from app.windows.dialogs.grid_settings_dialog import GridSettingsDialog

from test_wire_pin_links import qapp, win  # noqa: F401  (fixtures)


def test_defaults_and_fallback_chain(win):
    s = win.ids["sheet"]
    assert project.project_grid() == (2.0, 0.5)
    assert project.sheet_grid(s) == (2.0, 0.5, False)
    project.set_project_grid(5.0, 1.0)
    assert project.sheet_grid(s) == (5.0, 1.0, False), "sheets follow the project defaults"
    project.set_sheet_grid(s, 10.0, 2.5)
    assert project.sheet_grid(s) == (10.0, 2.5, True)
    project.set_sheet_grid(s, None, None)
    assert project.sheet_grid(s) == (5.0, 1.0, False)
    with pytest.raises(ValueError):
        project.set_sheet_grid(s, 10.0, None)
    with pytest.raises(ValueError):
        project.set_project_grid(0, 1.0)


def test_opened_sheet_uses_project_defaults(win):
    project.set_project_grid(4.0, 1.0)
    win._open_sheet(win.ids["sheet"])
    assert (win._scene.display_grid_mm, win._scene.snap_grid_mm) == (4.0, 1.0)


def test_dialog_sets_project_and_sheet_override_live(win, monkeypatch):
    other = project.create_sheet("Other", "logical", "A4", 210, 297)

    def answer(dlg):
        dlg._proj_display.setValue(5.0)
        dlg._proj_snap.setValue(1.0)
        assert not dlg._sheet_display.isEnabled(), "inheriting: sheet fields locked"
        assert dlg._sheet_display.value() == 5.0, "and they show the project values"
        dlg._inherit.setChecked(False)
        dlg._sheet_display.setValue(10.0)
        dlg._sheet_snap.setValue(2.5)
        dlg._accept()
        return dlg.result()
    monkeypatch.setattr(GridSettingsDialog, "exec", answer)
    win._grid_settings()
    assert (win._scene.display_grid_mm, win._scene.snap_grid_mm) == (10.0, 2.5), "applied live"
    assert project.sheet_grid(win.ids["sheet"]) == (10.0, 2.5, True)
    assert project.sheet_grid(other) == (5.0, 1.0, False)
    assert db.get_project_setting("snap_grid_mm") == "1.0"

    # Reopening the dialog shows the override; ticking "use defaults" removes it.
    def back_to_defaults(dlg):
        assert not dlg._inherit.isChecked() and dlg._sheet_snap.value() == 2.5
        dlg._inherit.setChecked(True)
        dlg._accept()
        return dlg.result()
    monkeypatch.setattr(GridSettingsDialog, "exec", back_to_defaults)
    win._grid_settings()
    assert win._scene.snap_grid_mm == 1.0
    assert project.sheet_grid(win.ids["sheet"])[2] is False


def test_wire_tool_snaps_to_new_grid(win):
    project.set_sheet_grid(win.ids["sheet"], 10.0, 5.0)
    win._apply_grid()
    scene = win._scene
    scene.set_mode(SceneMode.WIRE)
    tool = scene._wire_tool
    tool.on_mouse_press(QPointF(61.4, 148.9), scene.snap_grid_mm)   # far from any pin
    start = tool._points[0]
    assert (start.x, start.y) == (60.0, 150.0)


def test_sheet_name_with_ampersand_shown_literally(win):
    project.rename_sheet(win.ids["sheet"], "Power & Signals")
    from PySide6.QtWidgets import QGroupBox
    dlg = GridSettingsDialog(win.ids["sheet"], win)
    titles = [b.title() for b in dlg.findChildren(QGroupBox)]
    assert "This sheet — Power && Signals" in titles


# ── File → Project Settings… ──────────────────────────────────────────────────

def test_project_settings_enforcement_and_ambient(win, monkeypatch):
    from app.database import wire_type_queries as wtq
    from app.windows.dialogs.project_settings_dialog import ProjectSettingsDialog
    from PySide6.QtGui import QAction
    assert win._settings_act.isEnabled()
    assert win._settings_act.menuRole() == QAction.MenuRole.NoRole, "stays in the File menu"

    def answer(dlg):
        assert dlg._enforcement.currentData() == "warn"
        dlg._enforcement.setCurrentIndex(dlg._enforcement.findData("strict"))
        dlg._ambient.setValue(60)
        dlg._accept()
        return dlg.result()
    monkeypatch.setattr(ProjectSettingsDialog, "exec", answer)
    win._project_settings()
    assert wtq.get_wire_enforcement_mode() == "strict"
    assert wtq.get_ambient_temp_c() == 60.0
    assert "saved" in win.statusBar().currentMessage()

    def cancel_unchanged(dlg):
        assert dlg._enforcement.currentData() == "strict" and dlg._ambient.value() == 60
        dlg._accept()
        return dlg.result()
    monkeypatch.setattr(ProjectSettingsDialog, "exec", cancel_unchanged)
    win.statusBar().clearMessage()
    win._project_settings()
    assert win.statusBar().currentMessage() == "", "nothing changed, nothing refreshed"


# ── Separate snap grid for wires ──────────────────────────────────────────────

def test_wire_grid_fallback_chain(win):
    s = win.ids["sheet"]
    assert project.sheet_wire_grid(s) == (0.5, None), "default: same as the snap grid"
    project.set_project_grid(2.0, 0.5, wire_mm=0.25)
    assert project.project_wire_grid() == 0.25 and project.sheet_wire_grid(s) == (0.25, None)
    project.set_sheet_grid(s, 10.0, 2.0)                  # own grid, wires same as its snap
    assert project.sheet_wire_grid(s) == (2.0, None)
    project.set_sheet_grid(s, 10.0, 2.0, wire_mm=1.0)
    assert project.sheet_wire_grid(s) == (1.0, 1.0)
    project.set_sheet_grid(s, None, None)                 # back to the project's
    assert project.sheet_wire_grid(s) == (0.25, None)
    project.set_project_grid(2.0, 0.5)                    # wires: same as snap again
    assert project.sheet_wire_grid(s) == (0.5, None)


def test_dialog_sets_wire_grid_and_wire_tool_uses_it(win, monkeypatch):
    def answer(dlg):
        assert dlg._proj_wire_same.isChecked() and not dlg._proj_wire.isEnabled()
        assert not dlg._sheet_wire_same.isEnabled(), "inheriting: sheet wire grid locked"
        dlg._proj_wire_same.setChecked(False)
        dlg._proj_wire.setValue(5.0)
        dlg._accept()
        return dlg.result()
    monkeypatch.setattr(GridSettingsDialog, "exec", answer)
    win._grid_settings()
    scene = win._scene
    assert (scene.snap_grid_mm, scene.wire_snap_grid_mm) == (0.5, 5.0)
    assert "wires 5 mm" in win.statusBar().currentMessage()

    # A real click in the wire tool lands on the 5 mm wire grid.
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QTransform
    from PySide6.QtTest import QTest
    view = win._canvas
    view.resize(900, 700)
    view.show()
    view.setTransform(QTransform.fromScale(6, 6))
    view.centerOn(QPointF(60, 150))
    scene.set_mode(SceneMode.WIRE)
    QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                     view.mapFromScene(QPointF(61.6, 148.2)))
    start = scene._wire_tool._points[0]
    assert (start.x, start.y) == (60.0, 150.0)
    scene.set_mode(SceneMode.SELECT)

    # Reopen: the sheet override can have its own wire grid.
    def own(dlg):
        assert not dlg._proj_wire_same.isChecked() and dlg._proj_wire.value() == 5.0
        dlg._inherit.setChecked(False)
        assert dlg._sheet_wire_same.isEnabled()
        dlg._sheet_wire_same.setChecked(False)
        dlg._sheet_wire.setValue(1.0)
        dlg._accept()
        return dlg.result()
    monkeypatch.setattr(GridSettingsDialog, "exec", own)
    win._grid_settings()
    assert scene.wire_snap_grid_mm == 1.0
    win._open_sheet(win.ids["sheet"])
    assert win._scene.wire_snap_grid_mm == 1.0, "kept when the sheet is reopened"
