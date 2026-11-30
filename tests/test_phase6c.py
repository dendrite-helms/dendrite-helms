# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Phase 6c — jumper wires (default length flagged "verify", typed length,
loop symbol on the harness sheet) and connector wiring tables (rows worked
out live from the connections, place / move / resize / columns / remove).
Uses the Phase 6a fixture: X1:3 → X1:4 is a jumper.
"""
import os
import re
import sqlite3
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest
from PySide6.QtCore import QPointF
from PySide6.QtWidgets import QInputDialog

from app.canvas.items.harness_items import SEGMENT_UNSET, JumperLoopItem
from app.canvas.items.wiring_table_item import WiringTableItem
from app.database import component_queries as cq
from app.database import harness_queries as hq
from app.database import migrations
from app.database import wire_type_queries as wtq
from app.database import wiring_table_queries as wtab
from app.database.connection import db
from app.database.net_queries import run_basic_drc
from app.database.schema import get_schema_sql
from app.models.harness import (
    LENGTH_DEFAULT, LENGTH_MANUAL, LENGTH_SEGMENTS, ROUTE_BLOCKED, ROUTE_JUMPER, ROUTE_OK,
)
from app.models.project import ProjectModel

from test_harness_sheet import _build_topology, win  # noqa: F401
from test_wire_pin_links import _draw, _pin, qapp  # noqa: F401


def _jumper_route(win):
    return hq.compute_routes(win.ids["H"])[win.ids["jumper"]]


def _pins_of(inst_id: int) -> list[int]:
    row = db.fetchone("SELECT component_id FROM component_instances WHERE id = ?", (inst_id,))
    return [p.id for p in cq.get_pins(row["component_id"])]


def _wire_type(name: str, xs: float, colour: str) -> int:
    from app.models.component import Component
    return cq.create_component(Component(
        id=None, name=name, component_type="wire", sub_type=None, manufacturer="",
        part_number=name, description="", pins=[], symbols=[],
        attributes={"cross_section_mm2": xs, "color": colour}))


# ── Jumper lengths ────────────────────────────────────────────────────────────

def test_jumper_gets_the_default_length_flagged_verify(win):
    r = _jumper_route(win)
    assert (r.status, r.length_mm, r.length_source) == (ROUTE_JUMPER, 200, LENGTH_DEFAULT)
    assert r.needs_verify and r.is_jumper and r.jumper_instance_id == win.ids["X1"]
    assert r.text == "200 mm  (verify)" and "verify" in r.message
    # The default follows the project setting until a length is typed.
    db.set_project_setting("default_jumper_length_mm", "150")
    assert _jumper_route(win).length_mm == 150
    # Ordinary wires are not jumpers.
    assert not hq.compute_routes(win.ids["H"])[win.ids["w12"]].is_jumper


def test_typed_jumper_length_clears_the_flag_and_reset_restores_it(win):
    hq.set_jumper_length(win.ids["jumper"], 180)
    r = _jumper_route(win)
    assert (r.length_mm, r.length_source, r.needs_verify, r.text) == (180, LENGTH_MANUAL, False, "180 mm")
    db.set_project_setting("default_jumper_length_mm", "300")
    assert _jumper_route(win).length_mm == 180          # typed: the default no longer applies
    hq.set_jumper_length(win.ids["jumper"], None)
    assert (_jumper_route(win).length_mm, _jumper_route(win).needs_verify) == (300, True)


def test_jumper_length_rules(win):
    with pytest.raises(hq.HarnessError, match="Only a jumper"):
        hq.set_jumper_length(win.ids["w12"], 100)
    with pytest.raises(hq.HarnessError, match="greater than 0"):
        hq.set_jumper_length(win.ids["jumper"], 0)


def test_jumper_length_without_harness_sheet_and_under_strict(win):
    db.execute("UPDATE sheets SET harness_id = NULL WHERE id = ?", (win.ids["hsheet"],))
    db.commit()
    assert _jumper_route(win).length_mm == 200          # no sheet needed: no segments involved
    db.set_project_setting("wire_enforcement", "strict")   # the fixture's wires have no type
    r = _jumper_route(win)
    assert r.status == ROUTE_BLOCKED and r.length_mm is None and r.is_jumper


def test_segment_lengths_say_where_they_come_from(win):
    t = _build_topology(win)
    hq.set_segment_length(t["s1"].id, 450)
    hq.set_segment_length(t["s2"].id, 800)
    r = hq.compute_routes(win.ids["H"])[win.ids["w12"]]
    assert (r.status, r.length_source, r.needs_verify) == (ROUTE_OK, LENGTH_SEGMENTS, False)


def test_drc_flags_default_jumper_until_typed(win):
    _build_topology(win)
    found = [v for v in run_basic_drc(win.ids["hsheet"]) if v.rule == "JUMPER_LENGTH"]
    assert len(found) == 1 and "W00" in found[0].message and "200 mm" in found[0].message
    hq.set_jumper_length(win.ids["jumper"], 200)        # confirming the default counts
    assert not [v for v in run_basic_drc(win.ids["hsheet"]) if v.rule == "JUMPER_LENGTH"]


def test_jumper_loop_on_the_harness_sheet(win, monkeypatch):
    t = _build_topology(win)
    win._open_sheet(win.ids["hsheet"])
    ed = win._harness_editor
    (loop,) = ed.jumper_loops
    assert isinstance(loop, JumperLoopItem)
    assert loop.parentItem() is ed.nodes[t["n1"].id]     # on X1, moves with it
    assert loop.label_text() == "200 mm" and loop.colour() == SEGMENT_UNSET
    assert "Default — verify" in loop.toolTip() and "X1:3 → X1:4" in loop.toolTip()
    # Double-click it and type a length.
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: ("175", True))
    assert ed.on_double_click(loop)
    (loop,) = ed.jumper_loops                            # rebuilt by the refresh
    assert loop.label_text() == "175 mm" and loop.colour() != SEGMENT_UNSET
    assert "typed" in loop.toolTip()
    # Empty: back to the default.
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: ("", True))
    ed.edit_jumper_length(ed.jumper_loops[0])
    assert ed.jumper_loops[0].route.needs_verify
    # Reloading the sheet (e.g. after a node is deleted) keeps one loop.
    ed.load()
    assert len(ed.jumper_loops) == 1


def test_wire_properties_types_a_jumper_length(win):
    from app.windows.dialogs.wire_properties_dialog import WirePropertiesDialog
    seg = db.fetchone("SELECT id FROM wire_segments WHERE connection_id = ?", (win.ids["jumper"],))
    dlg = WirePropertiesDialog(seg["id"], win)
    assert dlg._jumper_edit is not None and dlg._jumper_edit.text() == ""
    assert "verify" in dlg._jumper_note.text()
    dlg._jumper_edit.setText("x")
    assert dlg._jumper_value() == (False, None)
    dlg._jumper_edit.setText("160")
    dlg._save()
    assert _jumper_route(win).length_mm == 160
    # An ordinary wire has no length field: its length comes from segments.
    seg = db.fetchone("SELECT id FROM wire_segments WHERE connection_id = ?", (win.ids["w12"],))
    assert WirePropertiesDialog(seg["id"], win)._jumper_edit is None


def test_project_settings_default_jumper_length(win):
    from app.windows.dialogs.project_settings_dialog import ProjectSettingsDialog
    dlg = ProjectSettingsDialog(win)
    assert dlg._jumper.value() == 200
    dlg._jumper.setValue(250)
    dlg._accept()
    assert dlg.changed and db.get_project_setting("default_jumper_length_mm") == "250"
    assert _jumper_route(win).length_mm == 250


# ── Wiring table rows ─────────────────────────────────────────────────────────

def test_wiring_rows_list_every_cavity_with_its_wire(win):
    t = _build_topology(win)
    hq.set_segment_length(t["s1"].id, 450)
    hq.set_segment_length(t["s2"].id, 800)
    rows = wtab.wiring_rows(win.ids["X1"])
    assert [r.cavity for r in rows] == ["1", "2", "3", "4"]
    assert all(r.used for r in rows)
    one = rows[0].cells
    assert (one["target_device"], one["target_pin"], one["length"]) == ("X2", "1", "1250")
    assert rows[1].cells["length"] == "—"               # S3 has no length yet
    # The jumper shows on both its cavities, pointing at the other one.
    assert (rows[2].cells["target_device"], rows[2].cells["target_pin"]) == ("X1", "4")
    assert (rows[3].cells["target_pin"], rows[3].cells["length"]) == ("3", "200  (verify)")
    assert rows[3].verify
    # X2 has a free cavity: listed, empty.
    x2 = wtab.wiring_rows(win.ids["X2"])
    assert [(r.cavity, r.used) for r in x2] == [("1", True), ("2", False)]
    assert x2[1].cells.get("net", "") == ""


def test_wiring_rows_follow_wire_type_terminal_and_net(win):
    wt = _wire_type("WIRE-T-0.75-GN", 0.75, "GN")
    wtq.set_wire_type(win.ids["w12"], wt)
    (row,) = [r for r in wtab.wiring_rows(win.ids["X2"]) if r.used]
    assert (row.cells["colour"], row.cells["cross_section"]) == ("GN", "0.75")
    assert row.cells["net"] == db.fetchone(
        "SELECT n.name FROM nets n JOIN wire_connections wc ON wc.net_id = n.id WHERE wc.id = ?",
        (win.ids["w12"],))["name"]
    assert row.cells["wire"].startswith("W")


def test_cavity_with_two_wires_gets_a_line_each(win):
    win._open_sheet(win.ids["logical"])
    x2_pins, x3_pins = _pins_of(win.ids["X2"]), _pins_of(win.ids["X3"])
    _draw(win, _pin(win, win.ids["X2"], x2_pins[0]), _pin(win, win.ids["X3"], x3_pins[1]))
    rows = [r for r in wtab.wiring_rows(win.ids["X2"]) if r.cavity == "1"]
    assert len(rows) == 2 and [r.first for r in rows] == [True, False]
    assert rows[1].cells["cavity"] == ""                 # the cavity is named once
    assert sorted(r.cells["target_device"] for r in rows) == ["X1", "X3"]


def test_hv_cavities_are_highlighted(win):
    row = db.fetchone("SELECT component_id FROM component_instances WHERE id = ?", (win.ids["X2"],))
    assert not any(r.hv for r in wtab.wiring_rows(win.ids["X2"]))
    db.execute("UPDATE components SET sub_type = 'hv_connector' WHERE id = ?", (row["component_id"],))
    db.commit()
    assert all(r.hv for r in wtab.wiring_rows(win.ids["X2"]))
    # An HV wire type marks its cavities on an LV connector too.
    hv = _wire_type("WIRE-T-16mm²-OG-XLPE-HV", 16.0, "OG")
    wtq.set_wire_type(win.ids["w13"], hv)
    x1 = wtab.wiring_rows(win.ids["X1"])                 # X1:2 → X3:1 is the HV wire
    assert [r.hv for r in x1] == [False, True, False, False]


# ── Wiring tables: storage ────────────────────────────────────────────────────

def test_wiring_table_storage_rules(win):
    t = _build_topology(win)
    table = wtab.place_table(t["n1"].id, 50, 10)
    assert table.columns == wtab.DEFAULT_COLUMNS and table.scale == 1.0
    assert "wire" not in table.columns                    # optional, off by default
    with pytest.raises(wtab.WiringTableError, match="already has"):
        wtab.place_table(t["n1"].id, 0, 0)
    with pytest.raises(wtab.WiringTableError, match="for connectors"):
        wtab.place_table(t["bp"].id, 0, 0)
    wtab.set_columns(table.id, ["net", "cavity", "bogus"])
    assert wtab.get_table(table.id).columns == ["cavity", "net"]   # table order, unknown dropped
    with pytest.raises(wtab.WiringTableError):
        wtab.set_columns(table.id, [])
    wtab.set_columns(table.id, list(wtab.DEFAULT_COLUMNS))
    assert db.fetchone("SELECT columns FROM wiring_tables WHERE id = ?", (table.id,))["columns"] is None
    wtab.set_scale(table.id, 3.5)
    assert wtab.get_table(table.id).scale == 3.5
    with pytest.raises(wtab.WiringTableError):
        wtab.set_scale(table.id, 0)
    # The table goes with its connector when that leaves the sheet.
    hq.delete_node(t["n1"].id)
    assert wtab.get_table(table.id) is None


# ── Wiring tables: on the harness sheet ───────────────────────────────────────

def test_place_move_resize_and_remove_a_table(win):
    t = _build_topology(win)
    win._open_sheet(win.ids["hsheet"])
    ed = win._harness_editor
    item = ed.place_table(t["n1"].id)
    assert isinstance(item, WiringTableItem) and item.isSelected()
    assert [r.cavity for r in item.rows] == ["1", "2", "3", "4"]
    assert item.cell_text(0, "target_device") == "X2"
    assert not item.leader.line().isNull()                # tied to X1
    assert item.leader.line().p2() == ed.nodes[t["n1"].id].pos()
    # Moving the connector drags the leader's end along.
    node = ed.nodes[t["n1"].id]
    node.setPos(QPointF(30, 60))
    assert item.leader.line().p2() == QPointF(30, 60)
    # Move and resize are stored.
    item.setPos(QPointF(80, 20))
    item.moved.emit(item.table_id, item.table.x, item.table.y)
    item.resize_to(QPointF(80 + item.table_rect().width() * 2, 0))
    assert item.scale() == pytest.approx(2.0)
    item.resized.emit(item.table_id, item.scale())
    stored = wtab.get_table(item.table_id)
    assert (stored.x, stored.y, stored.scale) == (80, 20, 2.0)
    # Columns, then a reload keeps everything.
    ed.set_table_columns(item.table_id, ["cavity", "wire", "net"])
    assert item.columns == ["cavity", "wire", "net"]
    ed.load()
    (item,) = ed.tables.values()
    assert (item.scale(), item.pos(), item.columns) == (2.0, QPointF(80, 20), ["cavity", "wire", "net"])
    # Delete removes the table, not the connector.
    win._scene.clearSelection()
    item.setSelected(True)
    assert ed.delete_selected()
    assert not ed.tables and t["n1"].id in ed.nodes


def test_table_is_live(win):
    t = _build_topology(win)
    wtab.place_table(t["n1"].id, 50, 10)
    win._open_sheet(win.ids["hsheet"])
    ed = win._harness_editor
    (item,) = ed.tables.values()
    assert item.cell_text(0, "length") == "—"
    ed.apply_length(t["s1"].id, 450)
    ed.apply_length(t["s2"].id, 800)
    assert item.cell_text(0, "length") == "1250"
    hq.set_jumper_length(win.ids["jumper"], 120)
    ed.refresh()
    assert item.cell_text(2, "length") == "120" and not item.rows[2].verify


def test_columns_dialog(win):
    from app.windows.dialogs.wiring_columns_dialog import WiringColumnsDialog
    dlg = WiringColumnsDialog(["cavity", "net"], win)
    assert dlg.columns == ["cavity", "net"]
    dlg.set_columns([])
    assert not dlg._ok.isEnabled()
    dlg._restore()
    assert dlg.columns == wtab.DEFAULT_COLUMNS and dlg._ok.isEnabled()


# ── Migration ─────────────────────────────────────────────────────────────────

def test_migrations_10_and_11_add_jumper_length_and_view_toggles(tmp_path):
    path = tmp_path / "v9.dhelms"
    sql = get_schema_sql()
    sql = re.sub(r"    wire_number           INTEGER,\n.*?    owner_instance_id     INTEGER[^\n]*\n",
                 "    wire_number           INTEGER\n", sql, flags=re.S)        # also §141's column after it
    sql = re.sub(r"CREATE TABLE IF NOT EXISTS wiring_tables \(.*?\);\n", "", sql, flags=re.S)
    sql = re.sub(r",\n    -- Harness sheets: show jumper loops.*?    text_scale      REAL\n",
                 "\n", sql, flags=re.S)
    assert "show_jumper_loops" not in sql
    assert "wiring_tables" not in sql
    conn = sqlite3.connect(str(path))
    conn.executescript(sql)
    conn.executescript("PRAGMA user_version = 9;")
    conn.commit()
    assert "length_mm" not in [r[1] for r in conn.execute("PRAGMA table_info(wire_connections)")]
    conn.close()
    pm = ProjectModel()
    pm.open_project(path)
    try:
        assert migrations.get_version(db.conn) == migrations.SCHEMA_VERSION
        assert "length_mm" in [r[1] for r in db.conn.execute("PRAGMA table_info(wire_connections)")]
        assert db.fetchone("SELECT 1 FROM sqlite_master WHERE name = 'wiring_tables'")
        cols = [r[1] for r in db.conn.execute("PRAGMA table_info(sheets)")]
        assert "show_jumper_loops" in cols and "show_table_leaders" in cols   # migration 11
    finally:
        pm.close_project(save=False)


# ── View toggles (per sheet) ──────────────────────────────────────────────────

def test_jumper_loops_and_leader_lines_can_be_hidden_per_sheet(win):
    t = _build_topology(win)
    wtab.place_table(t["n1"].id, 50, 10)
    win._open_sheet(win.ids["hsheet"])
    ed = win._harness_editor
    assert win._jumper_loops_act.isEnabled() and win._jumper_loops_act.isChecked()
    assert win._table_leaders_act.isChecked()
    assert len(ed.jumper_loops) == 1
    (table,) = ed.tables.values()
    assert table.leader.isVisible()
    # Separate toggles: loops off, leaders stay.
    win._jumper_loops_act.setChecked(False)
    assert ed.jumper_loops == [] and table.leader.isVisible()
    ed.refresh()                                      # a later refresh keeps them hidden
    assert ed.jumper_loops == []
    win._table_leaders_act.setChecked(False)
    assert not table.leader.isVisible()
    assert table.isVisible()                          # only the line goes, not the table
    # Remembered per sheet, also after reopening it.
    win._open_sheet(win.ids["logical"])
    assert not win._jumper_loops_act.isEnabled()      # logical sheet: nothing to toggle
    win._open_sheet(win.ids["hsheet"])
    ed = win._harness_editor
    assert not win._jumper_loops_act.isChecked() and not win._table_leaders_act.isChecked()
    assert ed.jumper_loops == [] and not next(iter(ed.tables.values())).leader.isVisible()
    win._jumper_loops_act.setChecked(True)
    win._table_leaders_act.setChecked(True)
    assert len(ed.jumper_loops) == 1 and next(iter(ed.tables.values())).leader.isVisible()
