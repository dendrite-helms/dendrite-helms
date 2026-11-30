# SPDX-License-Identifier: AGPL-3.0-or-later
"""
§178: the tool strip — the standard five groups, the open sheet's drawing
tools, a pressed tool button, a text button for a command without an icon,
Customize (kept per user), Remove from Tool Strip, View → Show Tool Strip.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from PySide6.QtWidgets import QToolButton

from app.canvas.sheet_scene import SceneMode
from app.windows import tool_strip as ts
from test_device_parts import lib, qapp  # noqa: F401  (fixtures)


def _shown(strip) -> list[str]:
    return [a.text() for a in strip.actions() if not a.isSeparator() and a.isVisible()]


def test_the_standard_strip_and_the_sheets_tools(lib):
    win = lib["win"]
    strip = win._tool_strip
    names = _shown(strip)
    assert names[:3] == ["New Project…", "Open Project…", "Save"]
    assert names[3].startswith("Undo") and names[4].startswith("Redo"), "Undo names its step, as in the menu"
    assert names[-4:] == ["Run Design Rule Check", "Export PDF…", "Database Editor", "Project Navigator"]
    assert "Wire" in names and "Harness Segment" not in names, "a logical sheet's tools"
    assert all(not a.icon().isNull() for a in strip.actions() if not a.isSeparator()), "every standard one drawn"
    wire = next(a for a in strip.actions() if a.text() == "Wire")
    assert wire.toolTip() == "Wire (W)"
    win._set_scene_mode(SceneMode.WIRE)
    assert wire.isChecked(), "pressed while the tool is on"
    win._set_scene_mode(SceneMode.SELECT)
    assert not wire.isChecked()
    from app.models.project import project
    hs = project.create_sheet("Body Harness", "harness", "A3", 420, 297, harness_id=lib["har"])
    win._open_sheet(hs)
    names = _shown(strip)
    assert "Harness Segment" in names and "Wire" not in names, "a harness sheet's tools"


def test_customize_remove_and_hide(lib):
    win = lib["win"]
    strip = win._tool_strip
    items = ts.saved_items()
    ts.save_items(items + [ts.SEPARATOR, "Sheet/Release Revision…", "File/Project Settings…"])
    strip.rebuild()
    assert "Project Settings…" in _shown(strip)
    settings = next(a for a in strip.actions() if a.text() == "Project Settings…")
    button = strip.widgetForAction(settings)
    assert isinstance(button, QToolButton) and button.toolButtonStyle().name == "ToolButtonTextOnly", \
        "no drawn icon: its short name"
    dlg = ts.CustomizeDialog(win, ts.commands(win.menuBar()), ts.saved_items())
    assert dlg.items() == ts.saved_items()
    dlg._fill(ts.STANDARD)
    assert dlg.items() == ts.STANDARD, "Reset to Standard"
    ts.save_items([i for i in ts.saved_items() if i != "File/Project Settings…"])
    strip.rebuild()
    assert "Project Settings…" not in _shown(strip)
    win._strip_act.setChecked(False)
    assert not strip.isVisible() or not strip.isVisibleTo(win)
    from app.utils.settings import app_settings
    assert app_settings("ToolStrip").value("shown") in (False, "false")
    win._strip_act.setChecked(True)
