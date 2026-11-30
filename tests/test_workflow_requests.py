# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Requests of 2026-10-09 (design log sections 86–89): sheet folders in the
sheet tree, multi-selection in the Device Tree (looms, harness, delete),
the start window with recent projects, and Clear Highlight (Escape) with
panning that keeps a highlight.
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QMenu, QMessageBox

from app.database import sheet_folder_queries as sfq
from app.database import wires as wq
from app.database.connection import db
from app.models.net import Point
from app.models.project import project
from app.utils import recent_projects as rp

from test_canvas_pan import _drag, _zoomed_view
from test_device_tree_layout import _harness_item, _tree, _typed_wire, _wire_rows, win  # noqa: F401
from test_wire_pin_links import _placement_item, qapp  # noqa: F401

_SHEET = Qt.ItemDataRole.UserRole
_FOLDER = Qt.ItemDataRole.UserRole + 1


def _pick(monkeypatch, panel, text: str) -> None:
    """Make the panel's next context menu choose the action whose text starts with `text`."""
    def exec_(menu, _at):
        def find(m: QMenu):
            for act in m.actions():
                if act.menu() is not None:
                    hit = find(act.menu())
                    if hit is not None:
                        return hit
                elif act.text().startswith(text) and act.isEnabled():
                    return act
            return None
        return find(menu)
    monkeypatch.setattr(panel, "_exec_menu", exec_)


def _rows(panel):
    """(depth, text) for every row of the sheet tree, top to bottom."""
    out = []

    def rec(item, depth):
        for i in range(item.childCount()):
            child = item.child(i)
            out.append((depth, child.text(0).split("  ", 1)[-1]))
            rec(child, depth + 1)
    rec(panel._tree.invisibleRootItem(), 0)
    return out


# ── 1. Sheet folders ──────────────────────────────────────────────────────────

def test_sheet_folders_nest_order_and_survive_reload(win):
    panel = win._sheet_panel
    eng = sfq.create_folder("Engine")
    sub = sfq.create_folder("Harnesses", eng)
    panel.move_sheet(win.ids["B"], sub)
    assert _rows(panel) == [(0, "Sheet A"), (0, "Engine"), (1, "Harnesses"), (2, "Sheet B")]
    # Every list of sheets follows the tree.
    assert [s["name"] for s in project.get_sheets()] == ["Sheet A", "Sheet B"]
    panel.move_sheet(win.ids["A"], eng)
    assert _rows(panel) == [(0, "Engine"), (1, "Harnesses"), (2, "Sheet B"), (1, "Sheet A")]
    assert [s["name"] for s in project.get_sheets()] == ["Sheet B", "Sheet A"]
    # Collapsing is kept across a reload.
    folder = panel._folder_item(eng)
    folder.setExpanded(False)
    panel.load_sheets(project.get_sheets())
    assert not panel._folder_item(eng).isExpanded()
    assert panel._folder_item(sub).isExpanded()
    # Opening a sheet inside opens its folders.
    panel.select_sheet(win.ids["B"])
    assert panel._folder_item(eng).isExpanded()


def test_drag_and_drop_layout_is_stored(win):
    panel = win._sheet_panel
    fid = sfq.create_folder("Logic")
    panel.load_sheets(project.get_sheets())
    # What an internal move does: take the row and put it into the folder.
    item = panel._find(_SHEET, win.ids["A"])
    panel._tree.invisibleRootItem().removeChild(item)
    panel._folder_item(fid).addChild(item)
    panel._tree.layout_changed.emit()
    assert db.fetchone("SELECT folder_id FROM sheets WHERE id = ?", (win.ids["A"],))["folder_id"] == fid
    panel.load_sheets(project.get_sheets())
    assert _rows(panel) == [(0, "Sheet B"), (0, "Logic"), (1, "Sheet A")]
    # Sheets cannot take drops (only folders and the top level do).
    sheet_item = panel._find(_SHEET, win.ids["B"])
    assert not sheet_item.flags() & Qt.ItemFlag.ItemIsDropEnabled
    assert panel._folder_item(fid).flags() & Qt.ItemFlag.ItemIsDropEnabled


def test_deleting_a_folder_keeps_its_sheets(win):
    panel = win._sheet_panel
    outer = sfq.create_folder("Outer")
    inner = sfq.create_folder("Inner", outer)
    panel.move_sheet(win.ids["A"], inner)
    panel.move_sheet(win.ids["B"], outer)
    sfq.delete_folder(outer)
    panel.load_sheets(project.get_sheets())
    assert [n for _d, n in _rows(panel)] == ["Inner", "Sheet A", "Sheet B"]
    assert db.fetchone("SELECT parent_id FROM sheet_folders WHERE id = ?", (inner,))["parent_id"] is None
    assert len(project.get_sheets()) == 2
    with pytest.raises(ValueError):
        sfq.create_folder("  ")


def test_new_sheet_goes_into_the_selected_folder(win):
    panel = win._sheet_panel
    fid = sfq.create_folder("Harness Sheets")
    panel.load_sheets(project.get_sheets())
    panel._tree.setCurrentItem(panel._folder_item(fid))
    assert panel.current_folder_id() == fid
    sid = project.create_sheet("New One", "logical", "A4", 210, 297,
                               folder_id=panel.current_folder_id())
    panel.add_sheet(project.get_sheet(sid))
    assert _rows(panel)[-1] == (1, "New One")
    panel.select_sheet(sid)
    assert panel.current_folder_id() == fid           # a sheet's folder counts too
    assert [s["name"] for s in project.get_sheets()][-1] == "New One"


def test_sheet_menu_moves_to_folder_and_makes_folders(win, monkeypatch):
    from PySide6.QtWidgets import QInputDialog
    panel = win._sheet_panel
    sfq.create_folder("Power")
    panel.load_sheets(project.get_sheets())
    item = panel._find(_SHEET, win.ids["A"])
    pos = panel._tree.visualItemRect(item).center()
    _pick(monkeypatch, panel, "Power")
    panel._context_menu(pos)
    assert _rows(panel) == [(0, "Sheet B"), (0, "Power"), (1, "Sheet A")]
    monkeypatch.setattr(QInputDialog, "getText", staticmethod(lambda *a, **k: ("Signals", True)))
    item = panel._find(_SHEET, win.ids["B"])
    _pick(monkeypatch, panel, "New Folder")
    panel._context_menu(panel._tree.visualItemRect(item).center())
    assert (1, "Sheet B") in _rows(panel) and (0, "Signals") in _rows(panel)


# ── 2. Multi-selection in the Device Tree ─────────────────────────────────────

def test_several_wires_go_into_a_loom_at_once(win, monkeypatch):
    from PySide6.QtWidgets import QInputDialog
    win._open_sheet(win.ids["A"])
    c1 = _typed_wire(win, "X1", 0, Point(80, 60))
    c2 = _typed_wire(win, "X1", 1, Point(90, 70))
    tree = _tree(win)
    rows = _wire_rows(tree)
    for r in rows:
        r.setSelected(True)
    assert len(tree._tree.selectedItems()) == 2
    monkeypatch.setattr(QInputDialog, "getText", staticmethod(lambda *a, **k: ("Bundle", True)))
    _pick(monkeypatch, tree, "New Loom")
    tree._multi_context_menu(QMenu(), tree._tree.selectedItems(), QPoint(0, 0))
    (loom_id, _name), = wq.looms_for_harness(win.ids["H"])
    assert wq.loom_memberships() == {c1: loom_id, c2: loom_id}
    # The selection survives the reload, so the next action can follow.
    assert len(tree._tree.selectedItems()) == 2
    _pick(monkeypatch, tree, "Not in a loom")
    tree._multi_context_menu(QMenu(), tree._tree.selectedItems(), QPoint(0, 0))
    assert wq.loom_memberships() == {}
    # Harness for all of them.
    _pick(monkeypatch, tree, "Body Harness")
    tree._multi_context_menu(QMenu(), tree._tree.selectedItems(), QPoint(0, 0))
    assert {r["harness_id"] for r in wq.physical_wire_rows()} == {win.ids["Body"]}


def test_several_components_deleted_at_once(win, monkeypatch):
    win._open_sheet(win.ids["A"])
    tree = _tree(win)
    rows = [r for r in tree._rows_of_type("instance") if r.data(0, Qt.ItemDataRole.UserRole + 1)
            in (win.ids["X1"], win.ids["X3"])]
    assert len(rows) == 2
    for r in rows:
        r.setSelected(True)
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes))
    _pick(monkeypatch, tree, "Delete 2 items")
    tree._multi_context_menu(QMenu(), tree._tree.selectedItems(), QPoint(0, 0))
    left = {r["id"] for r in db.fetchall("SELECT id FROM component_instances")}
    assert win.ids["X1"] not in left and win.ids["X3"] not in left and win.ids["X2"] in left
    # The open sheet no longer shows them.
    from app.canvas.items.placement_item import PlacementItem
    assert not [it for it in win._scene.items() if isinstance(it, PlacementItem)]


def test_mixed_selection_offers_nothing_to_break(win, monkeypatch):
    win._open_sheet(win.ids["A"])
    _typed_wire(win, "X1", 0, Point(80, 60))
    tree = _tree(win)
    _wire_rows(tree)[0].setSelected(True)
    tree._rows_of_type("instance")[0].setSelected(True)
    seen = []
    monkeypatch.setattr(tree, "_exec_menu", lambda m, _at: seen.extend(a.text() for a in m.actions()))
    tree._multi_context_menu(QMenu(), tree._tree.selectedItems(), QPoint(0, 0))
    assert seen == ["Select only wires, only items or only accessories, to act on several"]


# ── 3. Start window and recent projects ───────────────────────────────────────

def test_recent_projects_list(tmp_path):
    for p in rp.recent_projects():
        rp.remove_recent(p)
    files = [tmp_path / f"p{i}.dhelms" for i in range(12)]
    for f in files:
        f.write_text("x")
        rp.add_recent(f)
    got = rp.recent_projects()
    assert len(got) == rp.MAX_RECENT and got[0] == files[-1].resolve()
    rp.add_recent(files[5])                          # opened again: back on top, once
    assert rp.recent_projects()[0] == files[5].resolve()
    assert rp.recent_projects().count(files[5].resolve()) == 1
    rp.remove_recent(files[5].resolve())
    assert files[5].resolve() not in rp.recent_projects()


def test_opening_a_project_lists_it_and_start_window_reopens_it(win, monkeypatch, tmp_path):
    from app.windows.dialogs import start_dialog as sd
    path = project.path
    assert path is not None and rp.recent_projects()[0] == Path(path).resolve()
    project.save_project()
    project.close_project(save=False)
    missing = tmp_path / "gone.dhelms"
    rp.add_recent(missing)
    rp.add_recent(Path(path))
    dlg = sd.StartDialog()
    texts = [dlg._list.item(i).text() for i in range(dlg._list.count())]
    assert texts[0].startswith(Path(path).stem) and any("not found" in t for t in texts)
    dlg._list.setCurrentRow(next(i for i, t in enumerate(texts) if "not found" in t))
    assert not dlg._open_btn.isEnabled()              # a missing file cannot be opened
    dlg._list.setCurrentRow(0)
    assert dlg._open_btn.isEnabled()
    # Choosing it in the start window opens it.
    monkeypatch.setattr(sd.StartDialog, "exec", lambda self: (self._list.setCurrentRow(0),
                                                             self._open_selected(), 1)[-1])
    win.show_start_dialog(force=True)
    assert project.is_open and project.path == path
    # Switched off: not shown at startup, still from File → Start Window….
    rp.set_show_at_startup(False)
    shown = []
    monkeypatch.setattr(sd.StartDialog, "exec", lambda self: shown.append(1) or 0)
    win.show_start_dialog()
    assert shown == []
    win.show_start_dialog(force=True)
    assert shown == [1]
    rp.set_show_at_startup(True)


def test_open_recent_of_a_missing_file_drops_it(win, monkeypatch, tmp_path):
    missing = tmp_path / "nowhere.dhelms"
    rp.add_recent(missing)
    monkeypatch.setattr(QMessageBox, "warning", staticmethod(lambda *a, **k: None))
    win.open_recent(missing.resolve())
    assert missing.resolve() not in rp.recent_projects()
    assert project.is_open                            # the open project was not closed


# ── 4. Clear Highlight; panning keeps a highlight ─────────────────────────────

def test_pan_keeps_highlight_and_clear_highlight_ends_it(win):
    win._open_sheet(win.ids["A"])
    tree = win._device_tree_panel
    tree.reload()
    x1 = _placement_item(win, win.ids["X1"])
    x1.setSelected(True)
    tree.highlight_instance(win.ids["X1"])
    lit = tree._find_instance_item(win.ids["X1"])
    assert lit.data(0, Qt.ItemDataRole.BackgroundRole) is not None
    view = _zoomed_view(win, QPointF(150, 250))
    _drag(view, QPoint(400, 300), QPoint(-120, -80))
    assert x1.isSelected(), "the pan kept the selection"
    assert lit.data(0, Qt.ItemDataRole.BackgroundRole) is not None, "and the tree highlight"
    win._clear_highlight_act.trigger()                 # View → Clear Highlight (Escape)
    assert not x1.isSelected()
    assert lit.data(0, Qt.ItemDataRole.BackgroundRole) is None
    assert tree._tree.selectedItems() == []
    assert win._clear_highlight_act.shortcut().toString() == "Esc"


def test_escape_stays_with_a_drawing_tool(win):
    from app.canvas.sheet_scene import SceneMode
    win._open_sheet(win.ids["A"])
    canvas = win._canvas
    override = QKeyEvent(QEvent.Type.ShortcutOverride, Qt.Key.Key_Escape, Qt.KeyboardModifier.NoModifier)
    win._scene.set_mode(SceneMode.WIRE)
    canvas.event(override)
    assert override.isAccepted(), "the wire tool gets Escape, not Clear Highlight"
    win._scene.set_mode(SceneMode.SELECT)
    override = QKeyEvent(QEvent.Type.ShortcutOverride, Qt.Key.Key_Escape, Qt.KeyboardModifier.NoModifier)
    override.ignore()
    canvas.event(override)
    assert not override.isAccepted(), "in Select mode Escape is Clear Highlight"


def test_several_sheets_move_into_a_folder_at_once(win, monkeypatch):
    panel = win._sheet_panel
    c = project.create_sheet("Sheet C", "logical", "A4", 210, 297)
    sfq.create_folder("Group")
    panel.load_sheets(project.get_sheets())
    for sid in (win.ids["A"], c):                     # Shift/Cmd+click A and C, not B
        panel._find(_SHEET, sid).setSelected(True)
    assert panel.selected_sheet_ids() == [win.ids["A"], c]
    item = panel._find(_SHEET, c)
    seen = []

    _pick(monkeypatch, panel, "Group")
    pick = panel._exec_menu

    def choose(menu, at):
        seen.extend(a.text() for a in menu.actions())
        return pick(menu, at)
    monkeypatch.setattr(panel, "_exec_menu", choose)
    panel._context_menu(panel._tree.visualItemRect(item).center())
    assert "Move 2 Sheets to Folder" in seen
    assert _rows(panel) == [(0, "Sheet B"), (0, "Group"), (1, "Sheet A"), (1, "Sheet C")]
    assert panel.selected_sheet_ids() == [win.ids["A"], c], "they stay selected"
    # Dragging several: the tree moves them all; the layout is stored the same way.
    for sid in (win.ids["A"], c):
        it = panel._find(_SHEET, sid)
        it.parent().removeChild(it)
        panel._tree.invisibleRootItem().addChild(it)
    panel._tree.layout_changed.emit()
    assert {r["folder_id"] for r in db.fetchall("SELECT folder_id FROM sheets")} == {None}


def test_modifier_click_selects_without_opening(win, monkeypatch):
    from PySide6.QtWidgets import QApplication
    panel = win._sheet_panel
    opened = []
    panel.sheet_selected.connect(opened.append)
    item = panel._find(_SHEET, win.ids["B"])
    monkeypatch.setattr(QApplication, "keyboardModifiers",
                        staticmethod(lambda: Qt.KeyboardModifier.ControlModifier))
    panel._on_item_clicked(item, 0)
    assert opened == []
    monkeypatch.setattr(QApplication, "keyboardModifiers",
                        staticmethod(lambda: Qt.KeyboardModifier.NoModifier))
    panel._on_item_clicked(item, 0)
    assert opened == [win.ids["B"]]
