# SPDX-License-Identifier: AGPL-3.0-or-later
"""
The Data menu and the Database Editor's Symbol Layouts tab (design log §174),
through the real MainWindow.
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest

from app.database import symbol_layouts as sl
from app.database.undo import undo
from app.models.project import project

from test_wire_pin_links import qapp  # noqa: F401


@pytest.fixture
def win(qapp, tmp_path):
    from app.windows.main_window import MainWindow
    project.new_project(tmp_path / "data.dhelms", "Data")
    w = MainWindow()
    w._on_project_opened()
    yield w
    editor = getattr(w, "_db_editor", None)
    if editor is not None:
        editor.close()
    if project.is_open:
        project.close_project(save=False)
    w.close()


def _menu(win, title):
    from PySide6.QtWidgets import QMenu
    return next(m for m in win.menuBar().findChildren(QMenu) if m.title().replace("&", "") == title)


def _text(layout_id, key):
    layout = sl.get_layout(layout_id)
    assert layout is not None
    return layout.text(key)


def test_the_data_menu_holds_both_windows(win):
    titles = [a.text().replace("&", "") for a in win.menuBar().actions()]
    assert titles[-2:] == ["Data", "Help"], "the last menu before Help (§183)"
    acts = {a.text(): a for a in _menu(win, "Data").actions()}
    assert set(acts) == {"Database Editor", "Project Navigator"}
    assert acts["Database Editor"].shortcut().toString() == "Ctrl+D"
    assert acts["Project Navigator"].shortcut().toString() == "Ctrl+Shift+P"
    view = [a.text() for a in _menu(win, "View").actions()]
    assert not any("Database Editor" in t or "Project Navigator" in t for t in view), "moved out of View"
    acts["Database Editor"].trigger()
    assert win._db_editor.isVisible()
    acts["Project Navigator"].trigger()
    assert win._navigator.isVisible()
    win._navigator.close()


def test_symbol_layouts_is_a_tab_with_the_library_buttons_beside(win):
    win._open_database_editor()
    editor = win._db_editor
    tabs = editor._tabs
    assert [tabs.tabText(i) for i in range(tabs.count())] == [
        "Components", "Terminal Groups", "Module Library", "Symbol Layouts"]
    assert list(editor._corner_buttons) == ["New Device…", "Symbols…", "Import…", "Export…"]
    assert tabs.cornerWidget() is not None
    assert not editor._layouts.loaded, "read when first shown"
    editor._symbol_layouts()                          # Library → Symbol Layouts…
    assert tabs.currentWidget() is editor._layouts and editor._layouts.loaded
    assert editor._layouts._tree.topLevelItemCount() == len(sl.SYMBOL_TYPES)


def test_each_change_in_the_tab_is_its_own_undo_step(win):
    win._open_database_editor()
    editor = win._db_editor
    editor._symbol_layouts()
    panel = editor._layouts
    standard = next(x for x in sl.get_layouts("connector") if x.is_default)
    panel.select_layout(standard.id)
    undo.mark()
    before = len(undo._undo)
    panel.move_text("designation", 2.0, -1.5)
    undo.mark()                                       # (the window closes a step once its event is over)
    panel.select_text("name")
    panel._size.setValue(150)
    undo.mark()
    assert len(undo._undo) == before + 2 and undo._undo[-1].name == "Symbol Layout"
    assert _text(standard.id, "name").size == 1.5
    win.undo_steps()
    assert panel._layout is not None
    assert _text(standard.id, "name").is_standard
    assert panel._layout.text("name").is_standard and panel._size.value() == 100, "the tab read it again"
    assert _text(standard.id, "designation").anchor == "top", "the first change stays"


def test_two_texts_chosen_move_together_as_one_step(win):
    """Reported: once the designation and the part number line up, they should move as one (§174)."""
    win._open_database_editor()
    editor = win._db_editor
    editor._symbol_layouts()
    panel = editor._layouts
    standard = next(x for x in sl.get_layouts("connector") if x.is_default)
    panel.select_layout(standard.id)
    item = panel._item
    before = {k: item.text_rects()[k] for k in ("designation", "name")}
    handles = {h.key: h for h in panel._scene.items() if hasattr(h, "key")}
    handles["designation"].setSelected(True)            # as by a box drawn round both
    handles["name"].setSelected(True)
    assert panel._chosen == {"designation", "name"}
    undo.mark()
    steps = len(undo._undo)
    panel.move_texts({"designation": (3.0, -2.0), "name": (3.0, -2.0)})   # both handles dragged
    undo.mark()
    assert len(undo._undo) == steps + 1, "one undo step for both"
    after = {k: panel._item.text_rects()[k] for k in ("designation", "name")}
    for k in before:
        assert (after[k].left() - before[k].left(), after[k].top() - before[k].top()) == pytest.approx((3.0, -2.0))
    assert {h.key for h in panel._scene.selectedItems() if hasattr(h, "key")} == {"designation", "name"}, \
        "still both chosen after the move"
    panel.nudge(0.5, 0.0)                                # an arrow key
    moved = {k: panel._item.text_rects()[k] for k in ("designation", "name")}
    assert all(moved[k].left() - after[k].left() == pytest.approx(0.5) for k in moved)
    win.undo_steps()
    win.undo_steps()
    back = {k: panel._item.text_rects()[k] for k in ("designation", "name")}
    assert all(back[k].topLeft() == before[k].topLeft() for k in back), "undo puts both back"


def test_the_library_buttons_are_drawn_as_tabs_and_click(win, monkeypatch):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QFileDialog, QTabBar
    win._open_database_editor()
    editor = win._db_editor
    bar = editor._corner
    assert isinstance(bar, QTabBar), "drawn by the style as the tabs beside them"
    assert [bar.tabText(i) for i in range(bar.count())] == ["New Device…", "Symbols…", "Import…", "Export…"]
    asked = []
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a, **k: (asked.append(a[1]), ("", ""))[1])
    QTest.mouseClick(bar, Qt.MouseButton.LeftButton, pos=bar.tabRect(2).center())
    assert asked == ["Import Component Library"], "Import… asks for the file"
    assert editor._tabs.currentIndex() == 0, "the page shown does not change"


def test_the_editor_comes_back_after_its_own_windows_close(win, monkeypatch):
    """Hand-test request (2026-11-24): after Edit… (or any window it opens) the editor is in front again."""
    from PySide6.QtWidgets import QApplication, QDialog
    win._open_database_editor()
    editor = win._db_editor
    came: list[int] = []
    monkeypatch.setattr(editor, "come_back", lambda: came.append(1))
    own = QDialog(editor._detail)                  # as Edit… / Pin Table / Parts are parented
    own.show()
    own.hide()
    QApplication.processEvents()
    assert came == [1], "a window of its own closed: the editor comes back"
    other = QDialog(win)                           # one of the main window's
    other.show()
    other.hide()
    QApplication.processEvents()
    assert came == [1], "not for the main window's own windows"
    editor.close()
    assert not getattr(editor, "_watching", True), "closed: it stops watching"


def test_the_library_list_starts_collapsed(win):
    """User request (2026-11-24): the type groups start collapsed; a group opened stays open; a search opens matches."""
    from app.database import component_queries as cq
    from app.models.component import Component, ComponentPin
    cq.create_component(Component(name="DT04-2P", component_type="connector", pins=[ComponentPin(pin_number="1")]))
    cq.create_component(Component(name="PUMP", component_type="device", pins=[ComponentPin(pin_number="1")]))
    win._open_database_editor()
    browser = win._db_editor._browser
    browser.reload()
    groups = browser._group_items
    assert groups and not any(item.isExpanded() for item in groups.values()), "all collapsed"
    connectors = browser._category_items[("connector", None)]
    connectors.setExpanded(True)                     # the user opens Connectors
    browser.reload()
    assert browser._category_items[("connector", None)].isExpanded(), "it stays open"
    assert not browser._category_items[("device", None)].isExpanded()
    browser._search.setText("PUMP")
    browser._apply_filter("PUMP")
    assert browser._category_items[("device", None)].isExpanded(), "a search opens the group with matches"
    browser._search.setText("")
    browser._apply_filter("")
    assert not browser._category_items[("device", None)].isExpanded(), "cleared: as the user had it"
    assert browser._category_items[("connector", None)].isExpanded()
