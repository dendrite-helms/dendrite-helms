# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Wire and cable IDs unique per harness; the Rename / Renumber dialog
(design log §111). Fixture as test_harness_sheet: X1, X2, X3 in Engine
Harness; W001 X1:1 → X2:1, W002 X1:2 → X3:1, W003 the jumper X1:3 → X1:4.
"""
import os
import sqlite3
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest

from app.database import cable_queries as cabq
from app.database import net_queries as nq
from app.database import wire_type_queries as wtq
from app.database import wires as wq
from app.windows.dialogs import rename_ids_dialog as rd

from test_cables import _cable_type
from test_harness_sheet import win  # noqa: F401
from test_reports import h  # noqa: F401
from test_wire_pin_links import qapp  # noqa: F401


@pytest.fixture
def typed(win, h):
    for key in ("w12", "w13", "jumper"):
        wtq.set_wire_type(win.ids[key], h["W10"])
    return h


def _label(win, key):
    return wq.wire_label(wq.ensure_wire_numbers()[win.ids[key]])


# ── Unique per harness ────────────────────────────────────────────────────────

def test_same_id_in_different_harnesses(win, typed):
    wtq.set_wire_harness(win.ids["w13"], win.ids["Body"])       # W002 now in Body Harness
    assert wq.set_wire_name(win.ids["w13"], "W001") == "W001", "W001 is Engine's: fine in Body"
    with pytest.raises(ValueError, match="in Engine Harness is already called W001"):
        wq.set_wire_name(win.ids["jumper"], "W001")
    number = wq.ensure_wire_numbers()[win.ids["w12"]]
    assert wq.qualified_label(number) == "W001 (Engine Harness)", "named with its harness where shared"
    assert wq.qualified_label(wq.ensure_wire_numbers()[win.ids["jumper"]]) == "W003", "not where unique"


def test_wire_id_duplicate_rule(win, typed):
    wtq.set_wire_harness(win.ids["w13"], win.ids["Body"])
    wq.set_wire_name(win.ids["w13"], "W001")
    assert not [v for v in nq.run_basic_drc(win.ids["logical"]) if v.rule == "WIRE_ID_DUPLICATE"]
    wtq.set_wire_harness(win.ids["w13"], "auto")                 # back to Engine: it keeps W001
    (v,) = [v for v in nq.run_basic_drc(win.ids["logical"]) if v.rule == "WIRE_ID_DUPLICATE"]
    assert "2 wires in Engine Harness are called W001" in v.message
    assert _label(win, "w13") == "W001", "not renamed behind the user's back"


def test_bulk_rename_can_swap(win, typed):
    wq.rename_wires([(win.ids["w12"], "W002"), (win.ids["w13"], "W001")])
    assert (_label(win, "w12"), _label(win, "w13")) == ("W002", "W001")


def test_cables_unique_per_harness(win, typed):
    t = _cable_type()
    a, b = cabq.create_cable(t), cabq.create_cable(t)
    cabq.assign(a, [(win.ids["w12"], 1)])
    cabq.assign(b, [(win.ids["w13"], 1)])
    with pytest.raises(cabq.CableError, match="in Engine Harness is already called C001"):
        cabq.rename_cables([(b, "C001")])
    wtq.set_wire_harness(win.ids["w13"], win.ids["Body"])
    cabq.rename_cables([(b, "C001")])
    assert {c.label for c in cabq.get_cables()} == {"C001"}, "each harness has its C001"
    wtq.set_wire_harness(win.ids["w13"], "auto")
    assert any(v.rule == "CABLE_ID_DUPLICATE" for v in nq.run_basic_drc(win.ids["logical"]))


# ── The dialog ────────────────────────────────────────────────────────────────

def _dialog(win, items, kind=rd.WIRES):
    return rd.RenameIdsDialog(kind, items, "Rename", win)


def _preview(dlg):
    return [(dlg._tree.topLevelItem(i).text(1), dlg._tree.topLevelItem(i).text(2))
            for i in range(dlg._tree.topLevelItemCount())]


def test_renumber_closes_gaps_in_the_current_order(win, typed):
    wq.set_wire_name(win.ids["w13"], "W011")
    wq.set_wire_name(win.ids["w13"], "")                         # back to automatic …
    wq.rename_wires([(win.ids["jumper"], "W011")])               # … the jumper is "W011" now
    dlg = _dialog(win, rd.wire_items(win.ids["H"]))
    dlg._own.setChecked(True)                                    # W011 is an ID of its own
    assert _preview(dlg) == [("W001", "W001"), ("W002", "W002"), ("W011", "W003")]
    dlg._accept()
    assert _label(win, "jumper") == "W003"


def test_orders_start_with_and_dragging(win, typed):
    dlg = _dialog(win, rd.wire_items(win.ids["H"]))
    dlg.set_order(rd.ORDER_CURRENT, "X3")                        # X3's wire first
    assert [old for old, _new in _preview(dlg)] == ["W002", "W001", "W003"]
    dlg.set_order(rd.ORDER_CONNECTOR)
    assert [old for old, _new in _preview(dlg)] == ["W001", "W002", "W003"], "X1:1, X1:2, X1:3"
    dlg.move_row(0, 2)                                           # drag the first row to the end
    assert _preview(dlg) == [("W002", "W001"), ("W003", "W002"), ("W001", "W003")]
    assert rd.natural("X10") > rd.natural("X2")


def test_pattern_own_ids_and_conductors(win, typed):
    wq.set_wire_name(win.ids["jumper"], "ENG-9")
    cable = cabq.create_cable(_cable_type())
    cabq.assign(cable, [(win.ids["w12"], 1)])
    dlg = _dialog(win, rd.wire_items(win.ids["H"]))
    assert [old for old, _n in _preview(dlg)] == ["W002"], "own IDs and cable conductors left out"
    dlg._conductors.setChecked(True)
    dlg._own.setChecked(True)
    dlg._prefix.setText("ENG-")
    dlg._start.setValue(100)
    dlg._step.setValue(10)
    assert [new for _o, new in _preview(dlg)] == ["ENG-100", "ENG-110", "ENG-120"]


def test_a_clash_is_red_and_blocks(win, typed):
    wq.set_wire_name(win.ids["w12"], "W005")
    wq.set_wire_name(win.ids["jumper"], "W001")                  # an own ID, left out by default …
    dlg = _dialog(win, rd.wire_items(win.ids["H"]))
    assert dlg._start.value() == 6, "… so the sequence starts after the kept W005"
    dlg._start.setValue(1)
    assert not dlg._ok.isEnabled() and "already used" in dlg._note.text(), "W001 would clash"
    dlg._start.setValue(2)
    assert dlg._ok.isEnabled()


def test_device_tree_menus_open_it(win, typed, monkeypatch):
    panel = win._device_tree_panel
    seen = []

    prefixes = iter(["E", "S", "E"])

    def run(dialog):
        seen.append((dialog.kind, len(dialog.items())))
        dialog._prefix.setText(next(prefixes))
        dialog._start.setValue(1)
        dialog._accept()
        return bool(dialog.renamed)
    monkeypatch.setattr(panel, "_exec_rename", run)
    changed = []
    panel.wires_changed.connect(lambda: changed.append(1))
    assert panel.rename_wires(harness_id=win.ids["H"])
    assert _label(win, "w12") == "E001" and changed
    assert panel.rename_wires(connection_ids=[win.ids["w13"]])
    assert seen[-1] == (rd.WIRES, 1), "a selected wire is renamed even with an ID of its own"
    assert _label(win, "w13") == "S001"
    cabq.assign(cabq.create_cable(_cable_type()), [(win.ids["jumper"], 1)])
    assert panel.rename_cables(harness_id=win.ids["H"])
    assert cabq.get_cables()[0].label == "E001"


def test_migration_17_drops_project_wide_uniqueness(tmp_path):
    from app.database import migrations
    conn = sqlite3.connect(tmp_path / "old.db")
    conn.execute("CREATE TABLE wire_names (wire_number INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE)")
    conn.execute("CREATE TABLE cables (id INTEGER PRIMARY KEY, cable_number INTEGER, component_id INTEGER)")
    conn.execute("INSERT INTO wire_names VALUES (1, 'W020')")
    migrations._migrate_to_17(conn)
    conn.execute("INSERT INTO wire_names VALUES (2, 'W020')")       # the same ID: fine now
    assert [r[0] for r in conn.execute("SELECT name FROM wire_names")] == ["W020", "W020"]
    assert "name" in [r[1] for r in conn.execute("PRAGMA table_info(cables)")]
