# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Sheet tabs and split view (design log section 101): sheets open as tabs in
one to four areas, the Sheet tree marks the open ones, the other visible
sheets redraw after a change, and a found item is shown in every visible
area (or only on its target sheet). Fixture as in test_harness_sheet: a
logical sheet (open) and the Engine Harness sheet.
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from PySide6.QtCore import QMimeData, QPoint, QPointF, Qt
from PySide6.QtGui import QDropEvent, QMouseEvent
from PySide6.QtWidgets import QApplication

from app.canvas.items.placement_item import PlacementItem
from app.database import harness_queries as hq
from app.models.project import project
from app.windows.sheet_area import MIME_SHEET_TAB, SheetArea

from test_harness_sheet import _build_topology, win  # noqa: F401
from test_wire_pin_links import qapp  # noqa: F401


def _tabs(pane):
    return [v.name for v in pane.ordered_views()]


def _choose(monkeypatch, pane, text):
    monkeypatch.setattr(pane, "_exec_menu", lambda menu, _at: next(
        a for a in menu.actions() if a.text() == text))


def _tab_menu(pane, view):
    bar = pane.tabs.tabBar()
    pane._tab_menu(bar.tabRect(pane.tabs.indexOf(view.canvas)).center())


def _click(view):
    vp = view.canvas.viewport()
    press = QMouseEvent(QMouseEvent.Type.MouseButtonPress, QPointF(5, 5), QPointF(vp.mapToGlobal(QPoint(5, 5))),
                        Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    QApplication.sendEvent(vp, press)


def _split(win, monkeypatch):
    """Logical sheet on the left, Engine Harness on the right."""
    t = _build_topology(win)
    win._open_sheet(win.ids["hsheet"])
    pane = win._area.panes[0]
    _choose(monkeypatch, pane, "Move to Right")
    _tab_menu(pane, win._views[win.ids["hsheet"]])
    return t


# ── Opening, tabs, the Sheet tree ─────────────────────────────────────────────

def test_a_project_opens_with_no_sheet(win):
    project_path = project.path
    win._close_project_silent(save=True)
    win._open_project_file(project_path)
    assert isinstance(win.centralWidget(), SheetArea)
    assert win._views == {} and win._scene is None and win._current_sheet_id is None
    assert not any(a.isEnabled() for a in win._logical_draw_acts + win._harness_draw_acts)
    assert win._sheet_panel.open_sheet_ids() == set()
    win._on_sheet_chosen(win.ids["logical"])
    assert win._current_sheet_id == win.ids["logical"]


def test_sheets_open_as_tabs_and_are_marked_in_the_sheet_tree(win):
    pane = win._area.panes[0]
    win._open_sheet(win.ids["hsheet"])
    assert _tabs(pane) == ["Logic", "Engine Harness"] and win._current_sheet_id == win.ids["hsheet"]
    assert win._sheet_panel.open_sheet_ids() == {win.ids["logical"], win.ids["hsheet"]}
    item = win._sheet_panel._find(Qt.ItemDataRole.UserRole, win.ids["hsheet"])
    other = win._sheet_panel._find(Qt.ItemDataRole.UserRole, win.ids["logical"])
    assert item.text(0).endswith("•") and item.font(0).bold()
    assert other.text(0).endswith("•") and not other.font(0).bold()
    win._on_sheet_chosen(win.ids["logical"])                 # the open tab, not a new one
    assert _tabs(pane) == ["Logic", "Engine Harness"] and pane.current_view().name == "Logic"


def test_each_tab_keeps_its_zoom(win):
    logical = win._views[win.ids["logical"]]
    logical.canvas.scale(2.0, 2.0)
    zoom = logical.canvas.current_scale()
    win._open_sheet(win.ids["hsheet"])
    win._on_sheet_chosen(win.ids["logical"])
    assert win._canvas is logical.canvas and win._canvas.current_scale() == zoom


def test_closing_tabs(win):
    pane = win._area.panes[0]
    win._open_sheet(win.ids["hsheet"])
    win._close_active_sheet()                                # Cmd+W
    assert _tabs(pane) == ["Logic"] and win._current_sheet_id == win.ids["logical"]
    assert win._sheet_panel.open_sheet_ids() == {win.ids["logical"]}
    win._close_view(win._views[win.ids["logical"]])          # the tab's ×
    assert win._views == {} and win._scene is None
    assert not any(a.isEnabled() for a in win._logical_draw_acts)
    assert project.get_sheet(win.ids["logical"]) is not None, "only the view is closed"


def test_deleting_or_renaming_an_open_sheet(win):
    win._open_sheet(win.ids["hsheet"])
    win._rename_sheet(win.ids["hsheet"], "Engine & Main")
    pane = win._area.panes[0]
    assert _tabs(pane) == ["Logic", "Engine & Main"]
    assert pane.tabs.tabText(1) == "Engine && Main", "shown with its &"
    win._delete_sheet(win.ids["hsheet"])
    assert _tabs(pane) == ["Logic"] and win._current_sheet_id == win.ids["logical"]


# ── Areas ─────────────────────────────────────────────────────────────────────

def test_move_to_right_splits_and_the_click_makes_an_area_active(win, monkeypatch):
    _split(win, monkeypatch)
    left, right = win._area.panes[0], win._area.panes[1]
    assert win._area.layout_name == "columns"
    assert _tabs(left) == ["Logic"] and _tabs(right) == ["Engine Harness"]
    assert win._current_sheet_id == win.ids["hsheet"] and win._layout_acts["columns"].isChecked()
    assert len(win._area.visible_views()) == 2
    _click(win._views[win.ids["logical"]])
    assert win._current_sheet_id == win.ids["logical"]
    assert win._harness_editor is None and win._logical_draw_acts[0].isEnabled()


def test_move_to_left_keeps_the_tab_first_and_moves_the_others(win, monkeypatch):
    win._open_sheet(win.ids["hsheet"])
    pane = win._area.panes[0]
    _choose(monkeypatch, pane, "Move to Left")
    _tab_menu(pane, win._views[win.ids["hsheet"]])
    assert _tabs(win._area.panes[0]) == ["Engine Harness"] and _tabs(win._area.panes[1]) == ["Logic"]


def test_drop_a_tab_on_another_area(win):
    win._open_sheet(win.ids["hsheet"])
    win.set_sheet_layout("rows")
    top, bottom = win._area.panes[0], win._area.panes[1]
    mime = QMimeData()
    mime.setData(MIME_SHEET_TAB, str(win.ids["hsheet"]).encode())
    event = QDropEvent(QPointF(10, 10), Qt.DropAction.MoveAction, mime,
                       Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    bottom.dropEvent(event)
    assert _tabs(top) == ["Logic"] and _tabs(bottom) == ["Engine Harness"]
    assert win._current_sheet_id == win.ids["hsheet"]


def test_layouts_move_tabs_of_areas_that_go_away(win, monkeypatch):
    win._open_sheet(win.ids["hsheet"])
    win.set_sheet_layout("quad")
    win._move_view(win._views[win.ids["hsheet"]], win._area.panes[3])   # bottom right
    assert win._area.pane_name(win._views[win.ids["hsheet"]].pane) == "Bottom Right"
    win.set_sheet_layout("columns")
    assert _tabs(win._area.panes[1]) == ["Engine Harness"], "bottom right → right"
    win.set_sheet_layout("single")
    assert sorted(_tabs(win._area.panes[0])) == ["Engine Harness", "Logic"]
    assert len(win._area.visible_panes()) == 1


# ── Keeping the other sheets current ──────────────────────────────────────────

def test_the_other_visible_sheet_redraws_after_a_change(win, monkeypatch):
    t = _split(win, monkeypatch)
    hview = win._views[win.ids["hsheet"]]
    _click(win._views[win.ids["logical"]])                   # work on the logical sheet
    editor = hview.harness_editor
    hq.set_segment_length(t["s1"].id, 640)                   # a change the harness sheet shows
    win._sync_views()                                        # (every 500 ms in the app)
    assert hview.harness_editor is not editor, "rebuilt"
    assert hview.harness_editor.segments[t["s1"].id].segment.length_mm == 640
    editor = hview.harness_editor
    win._sync_views()
    assert hview.harness_editor is editor, "not again without a change"


def test_a_hidden_tab_redraws_when_shown(win):
    t = _build_topology(win)
    win._open_sheet(win.ids["hsheet"])
    hview = win._views[win.ids["hsheet"]]
    win._on_sheet_chosen(win.ids["logical"])                 # the harness tab is hidden now
    editor = hview.harness_editor
    hq.set_segment_length(t["s2"].id, 410)
    win._sync_views()
    assert hview.harness_editor is editor, "hidden: left alone"
    win._area.panes[0].tabs.setCurrentIndex(1)               # the user clicks its tab
    assert win._current_sheet_id == win.ids["hsheet"]
    assert win._harness_editor.segments[t["s2"].id].segment.length_mm == 410
    win._on_sheet_chosen(win.ids["logical"])                 # hidden again; changed again
    hq.set_segment_length(t["s2"].id, 420)
    win._on_sheet_chosen(win.ids["hsheet"])                  # back from the Sheet tree
    assert win._harness_editor.segments[t["s2"].id].segment.length_mm == 420


# ── Found items in every visible area ─────────────────────────────────────────

def test_found_item_is_shown_in_every_visible_area(win, monkeypatch):
    _split(win, monkeypatch)
    hview = win._views[win.ids["hsheet"]]
    win._navigate_to_instance(win.ids["X2"])                 # Device Tree: X2's own row
    assert win._current_sheet_id == win.ids["logical"]
    assert [it.instance_id for it in win._scene.selectedItems() if isinstance(it, PlacementItem)] == \
        [win.ids["X2"]]
    selected = [it.instance_id for it in hview.harness_editor.nodes.values() if it.isSelected()]
    assert selected == [win.ids["X2"]], "also on the harness sheet on the right"
    win._clear_highlight()                                   # Escape: every area
    assert not hview.scene.selectedItems() and not win._scene.selectedItems()


def test_target_sheet_only(win, monkeypatch):
    _split(win, monkeypatch)
    hview = win._views[win.ids["hsheet"]]
    win._found_target_act.setChecked(True)
    win._navigate_to_instance(win.ids["X2"])
    assert not hview.scene.selectedItems()
    assert not win._found_all_act.isChecked()


def test_cmd_click_shows_it_on_the_other_sheet_and_hidden_tabs_stay(win, monkeypatch):
    _split(win, monkeypatch)
    hview = win._views[win.ids["hsheet"]]
    _click(win._views[win.ids["logical"]])
    win._on_canvas_ctrl_click(win.ids["X3"])
    assert [it.instance_id for it in hview.harness_editor.nodes.values() if it.isSelected()] == [win.ids["X3"]]
    # Hidden behind another tab on the right: not touched.
    other = project.create_sheet("Second", "logical", "A4", 210, 297)
    win._sheet_panel.add_sheet(project.get_sheet(other))
    win._move_view(win._views[win.ids["hsheet"]], win._area.panes[1])
    win._open_sheet(other)
    win._move_view(win._views[other], win._area.panes[1])    # in front of the harness tab
    _click(win._views[win.ids["logical"]])
    hview.scene.clearSelection()
    win._on_canvas_ctrl_click(win.ids["X2"])
    assert not hview.scene.selectedItems()


def test_navigation_prefers_the_sheet_in_view(win, monkeypatch):
    """A Navigator row shown on a logical sheet: the one already visible is used."""
    _split(win, monkeypatch)
    _click(win._views[win.ids["hsheet"]])
    win.show_report_items(None, [("instance", win.ids["X1"])], "logical")
    assert win._current_sheet_id == win.ids["logical"]
    assert win._area.panes[0].current_view().sheet_id == win.ids["logical"], "no new tab"


def test_the_minimap_shrinks_in_a_small_area(win):
    from app.canvas.sheet_canvas import SheetCanvas
    canvas = SheetCanvas(win._scene)          # on its own: a tab sets the size of its canvas
    canvas.resize(1100, 900)
    canvas._update_overlays()
    assert canvas._minimap.width() == 180, "a large view: as before"
    canvas.resize(450, 400)
    canvas._update_overlays()
    assert 90 <= canvas._minimap.width() < 180
    canvas.deleteLater()


def test_dragging_a_tab_out_of_its_bar_starts_a_move(win, monkeypatch):
    win._open_sheet(win.ids["hsheet"])
    pane = win._area.panes[0]
    started = []
    monkeypatch.setattr(pane, "_start_drag", lambda index: started.append(index))
    bar = pane.tabs.tabBar()
    bar.drag_out.disconnect()
    bar.drag_out.connect(pane._start_drag)
    at = bar.tabRect(1).center()

    def send(kind, pos, buttons):
        ev = QMouseEvent(kind, QPointF(pos), QPointF(bar.mapToGlobal(pos)), Qt.MouseButton.LeftButton,
                         buttons, Qt.KeyboardModifier.NoModifier)
        QApplication.sendEvent(bar, ev)
    send(QMouseEvent.Type.MouseButtonPress, at, Qt.MouseButton.LeftButton)
    send(QMouseEvent.Type.MouseMove, at + QPoint(3, 2), Qt.MouseButton.LeftButton)   # along the bar: a reorder
    assert started == []
    send(QMouseEvent.Type.MouseMove, at + QPoint(0, 200), Qt.MouseButton.LeftButton)  # down out of it
    assert started == [1]
