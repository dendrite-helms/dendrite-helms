# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Test points as a special kind of connector (design log §176, points 13–20):
the Connector layout; a pin chosen per test point (any terminal; several at
once in Properties), drawn under it only when Show pin is ticked (off by
default), checked against its wire's size, counted as a terminal in the BOM,
listed in the Connector Pin Table; a wire to a test point holds a connector
back like a wire to a connector when moving harnesses. File version 39.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest
from PySide6.QtCore import QPointF

from app.ai_access import tools
from app.database import component_queries as cq
from app.database import contacts as tc
from app.database.connection import db
from app.models.component import Component
from test_ai_access import _pin, _wire, drawn  # noqa: F401  (fixture)
from test_device_parts import _items, _place, lib, qapp  # noqa: F401  (fixtures)
from test_test_contacts import _contact_part, _place_set


def _terminal(name: str, pn: str, lo: float, hi: float) -> int:
    return cq.create_component(Component(name=name, component_type="terminal", sub_type="signal", part_number=pn,
                                         attributes={"min_cross_section_mm2": lo, "max_cross_section_mm2": hi}))


def _iid(desig: str) -> int:
    return db.fetchone("SELECT id FROM component_instances WHERE designation = ?", (desig,))["id"]


def _texts(lib, desig: str) -> dict[str, str]:
    return {t.key: t.text for t in _items(lib)[desig]._texts()}


def test_test_points_have_a_layout_kind_of_their_own(drawn):
    from app.database import symbol_layouts as sl
    lib = drawn
    assert sl.symbol_type_of("test_contact") == "test_contact"
    assert sl.SYMBOL_TYPES["test_contact"] == ("Test contact", [("designation", "Designation"), ("name", "Pin")])
    part = _contact_part()
    _place_set(lib, part, "TP1", 1, 220, 240)
    own = next(x for x in sl.get_layouts("test_contact") if x.is_default)
    assert own.name == sl.STANDARD, "every project gets a Standard test contact layout"
    before = {t.key: t.rect for t in _items(lib)["TP1.1"]._texts()}
    connector = next(x for x in sl.get_layouts("connector") if x.is_default)
    sl.save_texts(connector.id, {"designation": sl.TextStyle(dy=-9.0, anchor="top")})
    sl.invalidate()
    lib["win"]._open_sheet(lib["sheet"])
    after = {t.key: t.rect for t in _items(lib)["TP1.1"]._texts()}
    assert after == before, "a connector layout no longer moves test point texts"
    mine = sl.create_layout("test_contact", "Test point")
    sl.set_component_layout(part, mine)               # the test contact's page offers test contact layouts
    with pytest.raises(ValueError):
        sl.set_component_layout(part, connector.id)


def test_the_second_text_is_the_chosen_pin_off_by_default(drawn):
    lib = drawn
    molex = _terminal("MX-064-F", "1-1234567-1", 0.35, 0.75)
    plain = _terminal("FASTON-6.3", "", 1.5, 2.5)
    _place_set(lib, _contact_part(), "TP1", 2, 220, 240)
    lib["win"].ai_edit("On", [{"op": "put_contact", "contact": "TP1.1", "pin": "X6:2"}])
    assert "name" not in _texts(lib, "TP1.1"), "the pin it sits on is no longer written there"
    tc.set_pin([_iid("TP1.1")], pin=molex)
    lib["win"]._open_sheet(lib["sheet"])
    assert "name" not in _texts(lib, "TP1.1"), "off by default"
    tc.set_pin([_iid("TP1.1"), _iid("TP1.2")], show=True)
    tc.set_pin([_iid("TP1.2")], pin=plain)
    lib["win"]._open_sheet(lib["sheet"])
    assert _texts(lib, "TP1.1")["name"] == "1-1234567-1", "its part number"
    assert _texts(lib, "TP1.2")["name"] == "FASTON-6.3", "no part number: its name"
    tc.set_pin([_iid("TP1.2")], pin=None)
    lib["win"]._open_sheet(lib["sheet"])
    assert "name" not in _texts(lib, "TP1.2"), "no pin chosen: nothing"
    with pytest.raises(ValueError, match="X5 is not a test contact"):
        tc.set_pin([_iid("X5")], pin=molex)


def test_properties_set_the_pin_for_several_at_once(drawn):
    lib = drawn
    molex = _terminal("MX-064-F", "1-1234567-1", 0.35, 0.75)
    _place_set(lib, _contact_part(), "TP1", 3, 220, 240)
    panel = lib["win"]._props_panel
    ids = [_iid("TP1.1"), _iid("TP1.2"), _iid("TP1.3")]
    panel.show_instances(ids)
    assert panel._pin_combo.isVisibleTo(panel) and panel._show_pin.isVisibleTo(panel)
    assert panel._pin_combo.currentData() is None and not panel._show_pin.isChecked(), "none, off"
    panel._pin_combo.setCurrentIndex(panel._pin_combo.findData(molex))
    panel._show_pin.setChecked(True)
    panel._apply_changes()
    assert all(tc.pin_of(i) == (molex, True) for i in ids)
    tc.set_pin([ids[2]], pin=None, show=False)
    panel.show_instances(ids)
    assert panel._pin_combo.currentData() == "keep" and panel._show_pin.checkState().name == "PartiallyChecked"
    panel._apply_changes()                                   # "— several —" and partly ticked: kept
    assert tc.pin_of(ids[0]) == (molex, True) and tc.pin_of(ids[2]) == (None, False)
    panel.show_instance(_iid("X5"))
    assert not panel._pin_combo.isVisibleTo(panel), "a connector has no Pin row"


def test_the_wire_size_check_sees_the_pin(drawn):
    from app.database import wire_type_queries as wtq
    lib = drawn
    faston = _terminal("FASTON-6.3", "", 1.5, 2.5)
    wire = cq.create_component(Component(name="FLRY-0.5", component_type="wire",
                                         attributes={"cross_section_mm2": 0.5, "temperature_rating_c": 105.0}))
    _place_set(lib, _contact_part(), "TP1", 1, 220, 240)
    _wire(lib, ("TP1.1", "1"), ("X5", "2"))
    conn = db.fetchone("SELECT id FROM wire_connections WHERE from_instance_id = ? OR to_instance_id = ?",
                       (_iid("TP1.1"), _iid("TP1.1")))["id"]
    c = wtq.set_wire_type(conn, wire)
    assert not any("TP1.1" in v for v in wtq.get_connection_violations(c)), "no pin: no warning"
    tc.set_pin([_iid("TP1.1")], pin=faston)
    found = [v for v in wtq.get_connection_violations(wtq.get_wire_connection(conn)) if "TP1.1" in v]
    assert found and "its pin FASTON-6.3 takes 1.5–2.5 mm², not 0.5 mm²" in found[0]


def test_bom_and_pin_table_count_the_pin(drawn):
    from app.database import manufacturing_queries as mq
    from app.database import report_queries as rq
    lib = drawn
    molex = _terminal("MX-064-F", "1-1234567-1", 0.35, 0.75)
    _place_set(lib, _contact_part(), "TP1", 2, 220, 240, harness=lib["har"])
    lib["win"].ai_edit("On", [{"op": "put_contact", "contact": "TP1.1", "pin": "X6:2"}])
    _wire(lib, ("TP1.1", "1"), ("X5", "2"))
    tc.set_pin([_iid("TP1.1")], pin=molex)
    bom = rq.harness_bom(lib["har"])
    term = [ln for ln in bom.lines if ln.category == "Terminals" and ln.name == "MX-064-F"]
    assert term and term[0].quantity == 1 and term[0].pieces[0].text == "TP1.1 (test contact)"
    rows = [r for r in mq.pin_table(lib["har"]) if r.connector.startswith("TP1.")]
    by = {r.connector: r for r in rows}
    assert by["TP1.1"].pin_name == "on X6:2" and by["TP1.1"].terminal == "1-1234567-1" and by["TP1.1"].wire
    assert by["TP1.2"].pin_name == "on no pin" and by["TP1.2"].note == "no wire"
    assert not any(i.item.startswith("TP1.") and "terminal" in i.kind for i in mq.unassigned(lib["har"])), \
        "a test contact without a pin is not reported"


def test_a_wire_to_a_test_point_holds_a_connector_back(drawn):
    from app.database import harness_moves as hm
    from app.database import instance_queries as iq
    from app.models.instance import HarnessData
    lib = drawn
    other = iq.create_harness(HarnessData(name="Other"))
    _place_set(lib, _contact_part(), "TP1", 1, 220, 240, harness=lib["har"])
    _wire(lib, ("TP1.1", "1"), ("X5", "2"))
    plan = hm.check_move([_iid("X5")], None, other)
    assert not plan.ok and "TP1.1 in Body" in plan.refusal_text(), "like a wire to a connector"


def test_claude_code_sets_and_reads_the_pin(drawn):
    lib = drawn
    _terminal("MX-064-F", "1-1234567-1", 0.35, 0.75)
    _place_set(lib, _contact_part(), "TP1", 1, 220, 240)
    out = lib["win"].ai_edit("Pin", [{"op": "set_item", "item": "TP1.1", "pin": "1-1234567-1", "show_pin": True}])
    assert out["changes"] == ["TP1.1: pin “1-1234567-1”", "TP1.1: pin shown on the sheet"], out
    item = tools.get_item("TP1.1")
    assert (item["pin"], item["pin_shown"], item["sits_on"]) == ("1-1234567-1", True, "no pin")
    with pytest.raises(tools.ToolRefusal, match='No terminal "NOPE"'):
        lib["win"].ai_edit("Bad", [{"op": "set_item", "item": "TP1.1", "pin": "NOPE"}])


def test_a_version_38_file_opens(tmp_path, qapp):
    import sqlite3

    from app.database.migrations import SCHEMA_VERSION
    from app.models.project import project
    assert SCHEMA_VERSION >= 39
    path = tmp_path / "old.dhelms"
    project.new_project(path, "Old")
    project.save_project()
    project.close_project(save=False)
    conn = sqlite3.connect(path)
    for col in ("pin_terminal_id", "show_pin"):
        conn.execute(f"ALTER TABLE component_instances DROP COLUMN {col}")
    conn.execute("PRAGMA user_version = 38")
    conn.execute("UPDATE project_info SET schema_version = 38")
    conn.commit()
    conn.close()
    project.open_project(path)
    try:
        cols = [r[1] for r in db.fetchall("PRAGMA table_info(component_instances)")]
        assert "pin_terminal_id" in cols and "show_pin" in cols
    finally:
        project.close_project(save=False)


def test_on_a_harness_sheet_a_test_point_turns_with_its_segment(drawn):
    """§176: its lead points away from its segment, the diamond (wire end) at the node."""
    from app.database import harness_queries as hq
    from app.models.project import project
    lib = drawn
    _place_set(lib, _contact_part(), "TP1", 1, 220, 240, harness=lib["har"])
    hs = project.create_sheet("Body Harness", "harness", "A3", 420, 297, harness_id=lib["har"])
    node = hq.add_connector_node(hs, _iid("TP1.1"), 200, 100)
    left = hq.add_breakout(hs, 150, 100)
    hq.add_segment(left.id, node.id)
    lib["win"]._open_sheet(hs)
    editor = lib["win"]._harness_editor
    item = editor.nodes[node.id]
    assert item.is_test_contact
    way = item._contact_way()
    assert (round(way.x(), 6), round(way.y(), 6)) == (1.0, 0.0), "segment to the left: the lead points right"
    hq.move_node(left.id, 200, 50)                            # the segment now comes from above
    lib["win"]._open_sheet(hs)
    way = lib["win"]._harness_editor.nodes[node.id]._contact_way()
    assert (round(way.x(), 6), round(way.y(), 6)) == (0.0, 1.0), "from above: the lead points down"
    item = lib["win"]._harness_editor.nodes[node.id]
    lead = item._contact_lead_rect()
    assert lead.contains(QPointF(0.0, 0.0)) and lead.bottom() > 6.0, "diamond at the node, lead below it"
    desig = item._contact_desig_rect()
    assert desig.left() >= lead.right() - 1e-6, "an upright lead: its designation beside it, clear of the segment"
    assert not desig.contains(QPointF(0.0, -2.0)), "not on the segment coming from above"


def test_a_set_on_a_harness_sheet_stands_for_its_test_points(drawn):
    """§176 (B): TP1 placed once routes TP1.1 / TP1.2's wires and lists them in its table."""
    from app.database import harness_queries as hq
    from app.database import wiring_table_queries as wtab
    from app.models.project import project
    lib = drawn
    _place_set(lib, _contact_part(), "TP1", 2, 220, 240, harness=lib["har"])
    _wire(lib, ("TP1.1", "1"), ("X5", "2"))
    hs = project.create_sheet("Body Harness", "harness", "A3", 420, 297, harness_id=lib["har"])
    assert "TP1" in [r["designation"] for r in hq.placeable_connectors(hs)], "the set is offered"
    tp = hq.add_connector_node(hs, _iid("TP1"), 100, 100)
    x5 = hq.add_connector_node(hs, _iid("X5"), 200, 100)
    seg = hq.add_segment(tp.id, x5.id)
    routes = hq.compute_routes(lib["har"])
    conn = db.fetchone("SELECT id FROM wire_connections WHERE from_instance_id = ? OR to_instance_id = ?",
                       (_iid("TP1.1"), _iid("TP1.1")))["id"]
    assert routes[conn].segment_ids == [seg.id], "TP1.1's wire runs through the set's segment"
    rows = wtab.wiring_rows(_iid("TP1"), routes)
    assert [r.cavity for r in rows] == ["TP1.1", "TP1.2"], "the set's table lists its test points"
    assert rows[0].used and rows[0].pin_name == "on no pin" and not rows[1].used
    assert (rows[0].cells["cavity"], rows[0].cells["pin_name"]) == ("TP1.1", "on no pin"), "as the table draws it"
    lib["win"]._open_sheet(hs)
    assert not lib["win"]._harness_editor.nodes[tp.id].is_test_contact, "a set is drawn as a box"
    own = hq.add_connector_node(hs, _iid("TP1.1"), 150, 150)    # placed on its own: it takes its wire
    hq.add_segment(own.id, x5.id)
    routes = hq.compute_routes(lib["har"])
    assert routes[conn].segment_ids != [seg.id]
    assert [r.cavity for r in wtab.wiring_rows(_iid("TP1"), routes)] == ["TP1.2"]
