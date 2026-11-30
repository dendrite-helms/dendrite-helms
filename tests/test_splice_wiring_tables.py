# SPDX-License-Identifier: AGPL-3.0-or-later
"""
§181 — wiring tables for splices, and Claude Code placing wiring tables.
A splice's table is the connector's, a line per port by port number (the
port number in the Cavity column, Pin Name and Terminal empty); it is placed
and handled as a connector's. Claude Code's place_wiring_table /
remove_wiring_table work for connectors and splices on their harness sheet.
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest
from PySide6.QtCore import QPointF

from app.ai_access.tools import ToolRefusal
from app.database import harness_queries as hq
from app.database import wiring_table_queries as wtab
from app.database.connection import db

from test_splices import _harness, win  # noqa: F401
from test_wire_pin_links import qapp  # noqa: F401


def _spliced(win):
    t = _harness(win)
    t["sp"] = hq.add_splice(t["hs"], win.ids["SP1"], t["s1"].id, distance_mm=250)
    return t


def test_splice_rows_a_line_per_port(win):
    _spliced(win)
    rows = wtab.wiring_rows(win.ids["SP1"])
    assert [r.cells["cavity"] for r in rows] == ["1", "2", "3"]           # by port number
    assert all(r.used and r.cells["pin_name"] == "" and r.cells["terminal"] == "" for r in rows)
    assert [r.cells["target_device"] for r in rows] == ["X1", "X2", "X3"]
    assert [r.cells["target_pin"] for r in rows] == ["1", "1", "1"]
    assert [r.cells["length"] for r in rows] == ["250", "750", "650"]    # S1a; S2 + S1b; S3 + S1b
    assert len({r.cells["net"] for r in rows}) == 1


def test_a_splice_takes_one_table_a_breakout_none(win):
    t = _spliced(win)
    table = wtab.place_table(t["sp"].id, 80, 10)
    assert table.node_id == t["sp"].id and table.columns == wtab.DEFAULT_COLUMNS
    with pytest.raises(wtab.WiringTableError, match="This splice already has a wiring table"):
        wtab.place_table(t["sp"].id, 0, 0)
    with pytest.raises(wtab.WiringTableError, match="for connectors and splices"):
        wtab.place_table(t["bp"].id, 0, 0)
    hq.remove_splice(t["sp"].id)                        # off its segment: the table goes with it
    assert wtab.get_tables(t["hs"]) == []


def test_placed_from_the_editor_and_its_leader_follows(win):
    t = _spliced(win)
    win._open_sheet(t["hs"])
    ed = win._harness_editor
    item = ed.place_table(t["sp"].id)
    assert item is not None and item.isSelected()
    assert [item.cell_text(i, "cavity") for i in range(3)] == ["1", "2", "3"]
    assert item.cell_text(0, "target_device") == "X1"
    before = item.leader.line()
    ed.nodes[t["n1"].id].setPos(QPointF(20, 90))         # X1 moves: SP1 slides along S1, the leader with it
    ed._on_node_moved(t["n1"].id)
    assert item.leader.line() != before
    ed.load()                                            # still there, still the splice's
    assert [tb.table.node_id for tb in ed.tables.values()] == [t["sp"].id]


def test_claude_code_places_and_removes_tables(win):
    t = _spliced(win)
    out = win.ai_edit("Tables", [{"op": "place_wiring_table", "item": "SP1"},
                                 {"op": "place_wiring_table", "item": "X2", "x_mm": 250, "y_mm": 0}])
    assert out["changes"] == ["Wiring table for SP1 on Engine Harness's sheet",
                              "Wiring table for X2 on Engine Harness's sheet"]
    by_node = {tb.node_id: tb for tb in wtab.get_tables(t["hs"])}
    sp = hq.get_node(t["sp"].id)
    assert (by_node[sp.id].x, by_node[sp.id].y) == (round((sp.x + 12) * 2) / 2, round((sp.y - 40) * 2) / 2)
    assert (by_node[t["n2"].id].x, by_node[t["n2"].id].y) == (250, 0)
    with pytest.raises(ToolRefusal, match="SP1: This splice already has a wiring table"):
        win.ai_edit("Again", [{"op": "place_wiring_table", "item": "SP1"}])
    with pytest.raises(ToolRefusal, match="Give both x_mm and y_mm"):
        win.ai_edit("Half", [{"op": "place_wiring_table", "item": "X1", "x_mm": 5}])
    out = win.ai_edit("Off", [{"op": "remove_wiring_table", "item": "SP1"}])
    assert out["changes"] == ["Wiring table for SP1 removed from Engine Harness's sheet"]
    with pytest.raises(ToolRefusal, match="SP1 has no wiring table"):
        win.ai_edit("Off", [{"op": "remove_wiring_table", "item": "SP1"}])
    assert [tb.node_id for tb in wtab.get_tables(t["hs"])] == [t["n2"].id]


def test_claude_code_refuses_items_off_the_harness_sheet(win):
    t = _spliced(win)
    hq.delete_node(t["n3"].id)
    with pytest.raises(ToolRefusal, match="X3 is not on a harness sheet"):
        win.ai_edit("Table", [{"op": "place_wiring_table", "item": "X3"}])
    assert db.fetchone("SELECT COUNT(*) AS n FROM wiring_tables")["n"] == 0
