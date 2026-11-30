# SPDX-License-Identifier: AGPL-3.0-or-later
"""
The sheet frame with zones, and sheet numbers (design log §119, §120).
Two A4 sheets, "Sheet A" (1) and "Sheet B" (2), through the real MainWindow.
"""
import os
import sqlite3
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest
from PySide6.QtWidgets import QMessageBox

from app.database import net_queries as nq
from app.database import sheet_numbers as sn
from app.database.connection import db
from app.models.project import project
from app.utils.sheet_zones import frame_for, row_letter
from app.windows.dialogs import rename_ids_dialog as rd

from test_wire_pin_links import qapp  # noqa: F401


@pytest.fixture
def win(qapp, tmp_path):
    from app.windows.main_window import MainWindow
    project.new_project(tmp_path / "frame.dhelms", "Frame")
    a = project.create_sheet("Sheet A", "logical", "A4", 210, 297)
    b = project.create_sheet("Sheet B", "logical", "A3", 420, 297)
    w = MainWindow()
    w._on_project_opened()
    w.ids = {"A": a, "B": b}
    yield w
    if project.is_open:
        project.close_project(save=False)
    w.close()


def _tree_texts(win):
    tree = win._sheet_panel._tree
    return [tree.topLevelItem(i).text(0) for i in range(tree.topLevelItemCount())]


# ── Zones ─────────────────────────────────────────────────────────────────────

def test_zone_counts_follow_the_page_size():
    assert (frame_for(420, 297).columns, frame_for(420, 297).rows) == (8, 6), "A3 landscape"
    assert (frame_for(210, 297).columns, frame_for(210, 297).rows) == (4, 6), "A4 portrait"
    assert (frame_for(594, 841).columns, frame_for(594, 841).rows) == (12, 16), "A1 portrait"
    assert (frame_for(2000, 800).columns, frame_for(2000, 800).rows) == (40, 16), "a 2 m harness table"
    assert (frame_for(60, 40).columns, frame_for(60, 40).rows) == (2, 2), "at least 2"


def test_zone_of_a_point():
    f = frame_for(420, 297)
    assert f.inner == (10.0, 10.0, 410.0, 287.0)
    assert f.zone_of(11, 11) == "A1" and f.zone_of(409, 286) == "F8"
    assert f.zone_of(10 + 50 * 3 + 1, 10 + 46.2 * 1 + 1) == "B4"
    assert f.zone_of(2, 2) == "A1" and f.zone_of(500, 500) == "F8", "off the drawing area: the nearest"


def test_row_letters_leave_out_i_and_o():
    assert [row_letter(k) for k in (1, 8, 9, 14)] == ["A", "H", "J", "P"]
    assert row_letter(24) == "Z" and row_letter(25) == "AA"


def test_the_frame_is_drawn_with_the_sheet_label(win):
    from PySide6.QtCore import QRectF
    from PySide6.QtGui import QColor, QImage, QPainter
    win._open_sheet(win.ids["B"])
    scene = win._scene
    assert scene.sheet_label == "2  Sheet B"
    k = 4                                                   # px per mm
    img = QImage(420 * k, 297 * k, QImage.Format.Format_RGB32)
    img.fill(QColor("white"))
    p = QPainter(img)
    scene.render(p, QRectF(0, 0, 420 * k, 297 * k), QRectF(0, 0, 420, 297))
    p.end()

    def shade(x_mm, y_mm):
        return img.pixelColor(int(x_mm * k), int(y_mm * k)).lightness()
    assert shade(5.0, 150) < 200, "the frame line, 5 mm in"
    assert shade(10.0, 150) < 200, "the drawing area's edge"
    assert shade(60.0, 7.5) < 235, "the tick between columns 1 and 2"
    assert shade(100, 2.5) > 245 and shade(100, 7.5) > 245, "outside the drawing area: no grid"



# ── Sheet numbers ─────────────────────────────────────────────────────────────

def test_new_sheets_are_numbered_on(win):
    assert sn.sheet_numbers() == {win.ids["A"]: "1", win.ids["B"]: "2"}
    assert _tree_texts(win)[:2] == ["1  Sheet A", "2  Sheet B"]
    sn.set_sheet_number(win.ids["B"], "01_A2")
    assert sn.next_sheet_number() == "01_A3"
    sn.set_sheet_number(win.ids["B"], "A_01")
    assert sn.next_sheet_number() == "A_02", "leading zeros kept"
    sn.set_sheet_number(win.ids["B"], "A_09")
    assert sn.next_sheet_number() == "A_10", "the width is kept, and grows"
    sn.set_sheet_number(win.ids["B"], "A")
    assert sn.next_sheet_number() == "A2"
    sn.set_sheet_number(win.ids["A"], "A3")
    sn.set_sheet_number(win.ids["B"], "A2")
    assert sn.next_sheet_number() == "A4", "the last sheet's counted on, past numbers in use"


def test_a_number_is_unique_and_can_be_cleared(win):
    with pytest.raises(ValueError, match="Sheet 'Sheet A' already has the number 1"):
        sn.set_sheet_number(win.ids["B"], "1")
    sn.set_sheet_number(win.ids["A"], "a_01")
    with pytest.raises(ValueError, match="already has"):
        sn.set_sheet_number(win.ids["B"], "A_01")          # the same, read on a drawing
    with pytest.raises(ValueError, match="at most 20"):
        sn.set_sheet_number(win.ids["B"], "X" * 21)
    sn.set_sheet_number(win.ids["A"], "")
    assert sn.sheet_label(win.ids["A"]) == "Sheet A", "no number: the name alone"


def test_sheet_number_from_the_sheet_tree(win, monkeypatch):
    panel = win._sheet_panel
    win._open_sheet(win.ids["A"])
    answers = iter([("2", True), ("01_A1", True)])            # 2 is Sheet B's: asked again
    warned = []
    monkeypatch.setattr(panel, "_ask_text", lambda *a: next(answers))
    monkeypatch.setattr(QMessageBox, "warning", staticmethod(lambda *a, **k: warned.append(a[2])))
    assert panel.set_number(win.ids["A"])
    assert warned and "already has the number 2" in warned[0]
    assert _tree_texts(win)[0].startswith("01_A1  Sheet A")
    assert win._scene.sheet_label == "01_A1  Sheet A", "the open sheet's frame follows"


def test_renumber_sheets(win, monkeypatch):
    c = project.create_sheet("Sheet C", "logical", "A4", 210, 297)
    items = rd.sheet_items()
    assert [it.text for it in items] == ["Sheet A", "Sheet B", "Sheet C"], "the Sheet tree's order"
    dlg = rd.RenameIdsDialog(rd.SHEETS, items, "Renumber Sheets", win, chosen=True)
    assert dlg._prefix.text() == "" and dlg._digits.value() == 1
    dlg._prefix.setText("01_A")
    dlg.move_row(2, 0)                                         # drag Sheet C first
    preview = [(dlg._tree.topLevelItem(i).text(0), dlg._tree.topLevelItem(i).text(2)) for i in range(3)]
    assert preview == [("Sheet C", "01_A1"), ("Sheet A", "01_A2"), ("Sheet B", "01_A3")]
    dlg._accept()
    assert sn.sheet_numbers() == {win.ids["A"]: "01_A2", win.ids["B"]: "01_A3", c: "01_A1"}
    # Only some sheets: a number kept by a sheet left out is a clash, shown red.
    dlg = rd.RenameIdsDialog(rd.SHEETS, rd.sheet_items([win.ids["A"], win.ids["B"]]), "Renumber", win,
                             chosen=True)
    dlg._prefix.setText("01_A")
    dlg._start.setValue(1)
    assert not dlg._ok.isEnabled() and "another sheet already has" in dlg._note.text()
    dlg._start.setValue(2)
    assert dlg._ok.isEnabled(), "01_A2, 01_A3: their own numbers, swapped is fine"


def test_renumber_from_the_sheet_tree(win, monkeypatch):
    panel = win._sheet_panel

    def run(dialog):
        dialog._prefix.setText("S-")
        dialog._digits.setValue(2)
        dialog._accept()
        return bool(dialog.renamed)
    monkeypatch.setattr(panel, "_exec_renumber", run)
    changed = []
    panel.sheet_numbers_changed.connect(lambda: changed.append(1))
    assert panel.renumber()
    assert _tree_texts(win)[:2] == ["S-01  Sheet A", "S-02  Sheet B"] and changed


def test_new_sheet_dialog_suggests_and_checks_the_number(win, monkeypatch):
    from app.windows.dialogs.new_sheet_dialog import NewSheetDialog
    warned = []
    monkeypatch.setattr(QMessageBox, "warning", staticmethod(lambda *a, **k: warned.append(a[2])))
    dlg = NewSheetDialog(win)
    assert dlg._number_edit.text() == "3"
    dlg._number_edit.setText("2")
    dlg._accept()
    assert warned and "Sheet 'Sheet B' already has the number 2" in warned[0]
    assert dlg.result() == 0, "not accepted"
    dlg._number_edit.setText("A_03")
    dlg._accept()
    assert dlg.result() == 1 and dlg.sheet_number == "A_03"


def test_duplicate_numbers_are_a_design_rule(win):
    db.execute("UPDATE sheets SET number = '1' WHERE id = ?", (win.ids["B"],))   # e.g. merged files
    db.commit()
    for key in ("A", "B"):
        (v,) = [v for v in nq.run_basic_drc(win.ids[key]) if v.rule == "SHEET_NUMBER_DUPLICATE"]
        assert "Sheet number 1 is also used by" in v.message


def test_migration_19_numbers_existing_sheets_in_tree_order(tmp_path):
    from app.database import migrations
    conn = sqlite3.connect(tmp_path / "old.db")
    conn.execute("CREATE TABLE sheets (id INTEGER PRIMARY KEY, name TEXT, order_index INTEGER)")
    conn.executemany("INSERT INTO sheets (id, name, order_index) VALUES (?, ?, ?)",
                     [(1, "Lighting", 2), (2, "Power", 0), (3, "HV", 1)])
    migrations._migrate_to_19(conn)
    rows = dict(conn.execute("SELECT name, number FROM sheets").fetchall())
    assert rows == {"Power": "1", "HV": "2", "Lighting": "3"}
