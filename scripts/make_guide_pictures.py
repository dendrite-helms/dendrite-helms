# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Makes the user guide's pictures (design log §186) from a copy of the example
project (resources/examples/Trailer Lighting.dhelms) into docs/guide/images/:

    gs-library.png      the Database Editor with the starter library
    gs-logical.png      the logical sheet: the connectors, the splice and the wires
    gs-harness.png      the harness sheet: segments with lengths, SP1, wiring tables
    gs-bom.png          the Project Navigator's BOM for the harness
    ug-nets.png         the Project Navigator's Nets tab (Nets and Labels)
    ug-segments.png     its Segments tab (Harness Sheets)
    ug-main-window.png  the main window with the logical sheet open (Projects and Sheets)
    ug-new-sheet.png    the New Sheet window, a harness sheet chosen
    ug-split-view.png   Left | Right: the logical and the harness sheet, X2 found on both
    ug-release.png      the Release Revision window, both sheets ticked (Revisions)
    ug-export-pdf.png   the Export PDF window, Package chosen (Outputs)
    ug-place.png        the Place window for a DT06-2S (Drawing and Wiring)
    ug-wire-properties.png  Wire Properties of X1:7 → X4:1 (PLATE)
    ug-tool-strip.png   the Customize Tool Strip window (Preferences)
    ug-claude-changes.png  the Claude Code Changes panel after one change set (Claude Code)
    ug-terminal-group.png  a terminal group with one terminal (The Library's Try it)
    ug-pin-table.png    DT04-4P's pin table with that group on its pins

    venv/bin/python scripts/make_guide_pictures.py

Run it again whenever the program's look changes, so the guide shows what the
program shows. The example itself is made by scripts/make_example_project.py.
The pictures use fresh preferences (a temporary folder), so they show the
program as installed and never this computer's own name, recent projects or
window layout.
"""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE = ROOT / "resources" / "examples" / "Trailer Lighting.dhelms"
OUT = ROOT / "docs" / "guide" / "images"


def _sheet_picture(scene, path: Path, width: int = 1600) -> None:
    """The whole page as it prints (no grid, no selection), width px wide."""
    from PySide6.QtCore import QRectF
    from PySide6.QtGui import QColor, QImage, QPainter
    page = scene.page_rect
    height = int(width * page.height() / page.width())
    img = QImage(width, height, QImage.Format.Format_ARGB32)
    img.fill(QColor("white"))
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
    with scene.printed():
        scene.render(p, QRectF(0, 0, width, height), page)
    p.end()
    img.save(str(path))


def _main_window_pictures(app, win, sheets: dict[str, int]) -> None:
    """The User Guide's pictures of the main window and the New Sheet window."""
    from app.database.connection import db
    from app.windows.dialogs.new_sheet_dialog import NewSheetDialog
    from app.windows.sheet_area import LAYOUT_COLUMNS, LAYOUT_SINGLE
    win.resize(1500, 920)
    win.show()
    win._open_sheet(sheets["Trailer lighting"])
    app.processEvents()
    win._canvas.fit_page()
    app.processEvents()
    win.grab().save(str(OUT / "ug-main-window.png"))

    dlg = NewSheetDialog(win)
    dlg._name_edit.setText("Cab harness")
    dlg._harness_radio.setChecked(True)
    dlg._harness_combo.setCurrentIndex(dlg._harness_combo.count() - 1)        # "New harness…"
    dlg.show()
    app.processEvents()
    dlg.grab().save(str(OUT / "ug-new-sheet.png"))
    dlg.reject()

    win.set_sheet_layout(LAYOUT_COLUMNS)
    win._open_sheet(sheets["Trailer harness"])
    assert win._area is not None
    win._move_view(win._views[sheets["Trailer harness"]], win._area.panes[1])
    win._open_sheet(sheets["Trailer lighting"])
    row = db.fetchone("SELECT id FROM component_instances WHERE designation = 'X2'")
    assert row is not None, "X2 in the example"
    app.processEvents()
    for view in win._area.visible_views():
        assert view.canvas is not None
        view.canvas.fit_page()
    app.processEvents()
    win._on_canvas_ctrl_click(row["id"])          # Cmd+click X2: found on the harness sheet too
    app.processEvents()
    win.grab().save(str(OUT / "ug-split-view.png"))
    win.set_sheet_layout(LAYOUT_SINGLE)


def _wiring_pictures(app, win) -> None:
    """Drawing and Wiring: the Place window, and Wire Properties of the number plate wire."""
    from app.database.connection import db
    from app.windows.dialogs.instance_dialog import InstanceDialog
    from app.windows.dialogs.wire_properties_dialog import WirePropertiesDialog
    row = db.fetchone("SELECT id FROM components WHERE name = 'DT06-2S'")
    assert row is not None, "the starter library's DT06-2S"
    from app.windows.dialogs.sheet_output_dialog import SheetOutputDialog
    pdf = SheetOutputDialog(win, printing=False, current_sheet_id=win._current_sheet_id)
    pdf._package.setChecked(True)
    pdf._folder.setText("~/Documents/Trailer Lighting/Exports")     # not the temporary folder the copy is in
    pdf.show()
    app.processEvents()
    pdf.grab().save(str(OUT / "ug-export-pdf.png"))
    pdf.reject()
    from app.windows.tool_strip import CustomizeDialog, commands, saved_items
    strip = CustomizeDialog(win, commands(win.menuBar()), saved_items())
    strip.show()
    app.processEvents()
    strip.grab().save(str(OUT / "ug-tool-strip.png"))
    strip.reject()
    from app.windows.dialogs.revision_dialogs import ReleaseDialog
    rel = ReleaseDialog(win._current_sheet_id, win)
    for box in rel._ticks:
        box.setChecked(True)
    rel._description.setText("First issue")
    rel.show()
    app.processEvents()
    rel.grab().save(str(OUT / "ug-release.png"))
    rel.reject()
    place = InstanceDialog(row["id"], "DT06-2S", "connector", win)
    place.show()
    app.processEvents()
    place.grab().save(str(OUT / "ug-place.png"))
    place.reject()
    seg = db.fetchone(
        "SELECT ws.id FROM wire_segments ws JOIN wire_connections c ON c.id = ws.connection_id "
        "JOIN pins p ON p.id IN (c.from_pin_id, c.to_pin_id) JOIN component_instances i ON i.id = p.instance_id "
        "OR (p.instance_id IS NULL AND i.id IN (c.from_instance_id, c.to_instance_id)) "
        "WHERE i.designation = 'X4' AND p.pin_number = '1' LIMIT 1")
    assert seg is not None, "the wire on X4:1"
    props = WirePropertiesDialog(seg["id"], win)
    props.show()
    app.processEvents()
    props.grab().save(str(OUT / "ug-wire-properties.png"))
    props.reject()


def _claude_pictures(app, win) -> None:
    """Claude Code: one change set as Claude Code makes it (S4 500 mm, PLATE renamed), and the panel.
    Changes the copy, so it comes after the pictures that show S4 and PLATE."""
    result = win.ai_edit("S4 to 500 mm, PLATE renamed", [
        {"op": "set_segment_length", "harness": "Trailer", "segment": "S4", "length_mm": 500},
        {"op": "rename_net", "net": "PLATE", "new_name": "PLATE_LAMP"}])
    assert result.get("changes"), result
    dock = win._ai_changes_dock
    dock.show()
    dock.raise_()
    panel = win._ai_changes_panel
    panel.resize(520, 300)
    app.processEvents()
    panel.grab().save(str(OUT / "ug-claude-changes.png"))


def _library_pictures(app, win) -> None:
    """The Library chapter's Try it, done in the copy: a terminal, its group, the group on DT04-4P's pins.
    Last, because it changes the copy (the BOM picture is taken before it)."""
    from app.database import component_queries as cq
    from app.database.connection import db
    from app.models.component import Component, TerminalGroup, TerminalGroupEntry
    from app.windows.dialogs.pin_table_dialog import PinTableDialog
    from app.windows.dialogs.terminal_group_dialog import TerminalGroupDialog
    tid = cq.create_component(Component(component_type="terminal", sub_type="signal", name="TERM-DT-SIZE16",
                                        attributes={"min_cross_section_mm2": 0.5, "max_cross_section_mm2": 1.5}))
    group = TerminalGroup(name="DT size 16", entries=[
        TerminalGroupEntry(terminal_component_id=tid, terminal_name="TERM-DT-SIZE16",
                           min_cross_section_mm2=0.5, max_cross_section_mm2=1.5)])
    gid = cq.create_terminal_group(group)
    row = db.fetchone("SELECT id FROM components WHERE name = 'DT04-4P'")
    assert row is not None, "the starter library's DT04-4P"
    cq.set_pins_terminal_group([p.id for p in cq.get_pins(row["id"])], gid)
    saved = cq.get_terminal_group(gid)
    assert saved is not None
    dlg = TerminalGroupDialog(win, saved)
    dlg.show()
    app.processEvents()
    dlg.grab().save(str(OUT / "ug-terminal-group.png"))
    dlg.reject()
    pins = PinTableDialog(row["id"], "DT04-4P", win)
    pins.show()
    app.processEvents()
    pins.grab().save(str(OUT / "ug-pin-table.png"))
    pins.reject()


def main() -> None:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    settings = tempfile.mkdtemp(prefix="dhelms-guide-settings-")
    os.environ["DHELMS_SETTINGS_DIR"] = settings          # fresh preferences: nobody's name, no recent files
    from PySide6.QtWidgets import QApplication

    from app.models.project import project
    app = QApplication.instance() or QApplication([])
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / EXAMPLE.name
        shutil.copyfile(EXAMPLE, copy)
        project.open_project(copy)
        from app.windows.main_window import MainWindow
        win = MainWindow()
        win.resize(1500, 950)
        win._on_project_opened()
        sheets = {s["name"]: s["id"] for s in project.get_sheets()}
        win._open_sheet(sheets["Trailer lighting"])
        _sheet_picture(win._scene, OUT / "gs-logical.png")
        win._open_sheet(sheets["Trailer harness"])
        _sheet_picture(win._scene, OUT / "gs-harness.png")

        win._open_database_editor()
        app.processEvents()
        from app.windows.database_editor import DatabaseEditorWindow
        from app.windows.project_navigator import ProjectNavigatorWindow
        editor = next(w for w in QApplication.topLevelWidgets() if isinstance(w, DatabaseEditorWindow))
        editor.resize(1300, 800)
        from app.database.connection import db
        row = db.fetchone("SELECT id FROM components WHERE name = 'DT04-4P'")
        assert row is not None, "the starter library's DT04-4P"
        dt04 = row["id"]
        editor._browser.select_component(dt04)                 # a connector chosen: its page, Place on Sheet
        editor._browser._on_click(editor._browser._tree.currentItem(), 0)        # as a click does
        app.processEvents()
        editor.grab().save(str(OUT / "gs-library.png"))
        editor.close()

        win._open_project_navigator()
        app.processEvents()
        nav = next(w for w in QApplication.topLevelWidgets() if isinstance(w, ProjectNavigatorWindow))
        nav.resize(1300, 700)
        tabs = nav._tabs
        tabs.setCurrentIndex(next(i for i in range(tabs.count()) if tabs.tabText(i) == "BOM"))
        app.processEvents()
        nav.grab().save(str(OUT / "gs-bom.png"))
        tabs.setCurrentIndex(next(i for i in range(tabs.count()) if tabs.tabText(i) == "Nets"))
        app.processEvents()
        nav.grab().save(str(OUT / "ug-nets.png"))
        tabs.setCurrentIndex(next(i for i in range(tabs.count()) if tabs.tabText(i) == "Segments"))
        app.processEvents()
        nav.grab().save(str(OUT / "ug-segments.png"))
        nav.close()
        _main_window_pictures(app, win, sheets)
        _wiring_pictures(app, win)
        _claude_pictures(app, win)
        _library_pictures(app, win)
        project.close_project(save=False)
        win.close()
    shutil.rmtree(settings, ignore_errors=True)
    print(f"Wrote 17 pictures to {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
