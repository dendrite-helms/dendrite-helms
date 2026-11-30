# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Claude Code changes the project (Phase 10b, design log §152): one `edit` is
one change set — the changes in order, all or nothing — one undo step
"Claude Code #n: <title>", listed in the Claude Code Changes panel; the
answer has the rule check's new findings. Questions the window would ask
come back as refusals that say which parameter answers them.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest

from app.ai_access import tools
from app.ai_access.tools import ToolRefusal
from app.database import component_queries as cq
from app.database import operations as ops
from app.database.connection import db
from app.database.undo import undo
from app.models.component import Component
from app.models.project import project
from app.utils.settings import app_settings
from test_ai_access import _free_port, _run, _wire, drawn  # noqa: F401  (fixtures)
from test_device_parts import _items, _place, lib, qapp  # noqa: F401  (fixtures)


def _edit(lib, title, *changes):
    return lib["win"].ai_edit(title, list(changes))


def _designations() -> set[str]:
    return {r["designation"] for r in db.fetchall("SELECT designation FROM component_instances")}


def _wire_id(lib) -> str:
    return tools.wire_list("Body")["wires"][0]["wire_id"]


def test_a_change_set_is_one_undo_step(drawn):
    lib = drawn
    win = lib["win"]
    out = _edit(lib, "Tidy up",
                {"op": "rename_item", "item": "X5", "new_designation": "X15"},
                {"op": "set_item", "item": "X15", "location_note": "Behind the dash"},
                {"op": "create_harness", "name": "Dash"},
                {"op": "rename_harness", "harness": "Dash", "new_name": "Dash Harness"},
                {"op": "create_vehicle_section", "name": "Cabin"},
                {"op": "rename_vehicle_section", "vehicle_section": "Cabin", "new_name": "Cab"})
    assert out["changes"] == ["Renamed X5 → X15", "X15: location note “Behind the dash”", "New harness Dash",
                              "Harness Dash → Dash Harness (and its sheet)", "New vehicle section Cabin",
                              "Vehicle section Cabin → Cab"]
    assert {"errors", "warnings", "new_findings", "reworded_findings"} <= out["drc"].keys()
    assert undo.undo_name == "Claude Code #1: Tidy up"
    assert undo.undo_texts()[0] == "Claude Code #1: Tidy up — Renamed X5 → X15 +5"
    assert "X15" in _designations() and tools.get_item("X15")["location"] == "Behind the dash"
    panel = win._ai_changes_panel
    assert not win._ai_changes_dock.isHidden() and len(panel.change_sets) == 1
    assert panel._tree.topLevelItem(0).text(0).startswith("#1  Tidy up") and panel._undo.isEnabled()

    win.undo_steps(1)                                   # one step takes all six back
    assert "X5" in _designations() and "X15" not in _designations()
    assert db.fetchone("SELECT 1 FROM harnesses WHERE name LIKE 'Dash%'") is None
    assert db.fetchone("SELECT 1 FROM vehicle_sections WHERE name IN ('Cabin', 'Cab')") is None
    assert "undone" in panel._tree.topLevelItem(0).text(0) and not panel._undo.isEnabled()


def test_all_or_nothing(drawn):
    lib = drawn
    undo.mark()
    project.save_project()
    steps = undo.undo_names()
    with pytest.raises(ToolRefusal, match=r"Change 2 \(rename_item\) refused: X6 is the designation of another "
                                          r"item\. Nothing was changed\."):
        _edit(lib, "Clash", {"op": "rename_item", "item": "X5", "new_designation": "X7"},
              {"op": "rename_item", "item": "X7", "new_designation": "X6"})
    assert "X5" in _designations() and "X7" not in _designations(), "the first change is taken back"
    assert undo.undo_names() == steps, "no undo step"
    assert not project.is_dirty, "and the project is as saved"
    assert not lib["win"]._ai_changes_panel.change_sets
    for bad, why in (({"op": "draw_wire"}, 'No operation "draw_wire"'),
                     ({"op": "rename_item", "item": "X5"}, r"rename_item\(item, new_designation\): missing "
                                                          "new_designation"),
                     ({"op": "set_item", "item": "X5", "colour": "red"}, "unknown colour"),
                     ({"op": "rename_item", "item": "ZZ", "new_designation": "X9"}, 'No item "ZZ"')):
        with pytest.raises(ToolRefusal, match=why):
            _edit(lib, "Bad", bad)
    with pytest.raises(ToolRefusal, match="No changes given"):
        _edit(lib, "Empty")


def test_questions_come_back_as_parameters(drawn):
    lib = drawn
    # a net name another net has: joining only with join: true
    net = tools.get_item("X5")["pins"][0]["net"]
    _place(lib, lib["recep"], "X8", 200, 160, harness=lib["har"])
    _place(lib, lib["plug"], "X9", 300, 160, harness=lib["har"])
    _wire(lib, ("X8", "1"), ("X9", "1"))
    other = tools.get_item("X8")["pins"][0]["net"]
    with pytest.raises(ToolRefusal, match=f"{other} is the name of another net .*send join: true"):
        _edit(lib, "Join", {"op": "rename_net", "net": net, "new_name": other})
    out = _edit(lib, "Join", {"op": "rename_net", "net": net, "new_name": other, "join": True})
    assert out["changes"] == [f"Net {net} → {other} (joined)"]
    assert set(tools.get_net(other)["pins"]) == {"X5:1", "X6:1", "X8:1", "X9:1"}

    # moving items whose wires go along: only with confirm: true
    _edit(lib, "New harness", {"op": "create_harness", "name": "Dash"})
    with pytest.raises(ToolRefusal, match="takes wires along .*send confirm: true"):
        _edit(lib, "Move", {"op": "assign_items", "items": ["X8", "X9"], "harness": "Dash"})
    out = _edit(lib, "Move", {"op": "assign_items", "items": ["X8", "X9"], "harness": "Dash", "confirm": True})
    assert out["changes"][0].startswith("X8, X9 → Dash, with 1 wire")
    assert tools.get_item("X8")["harness"] == "Dash"
    with pytest.raises(ToolRefusal, match="either harness or vehicle_section"):
        _edit(lib, "Move", {"op": "assign_items", "items": ["X8"]})


def test_wires(drawn):
    lib = drawn
    cq.create_component(Component(name="FLRY-0.75", component_type="wire", part_number="FLRY-B 0.75"))
    wid = _wire_id(lib)
    out = _edit(lib, "Wire", {"op": "set_wire", "wire": wid, "wire_type": "flry-0.75", "expected_current_a": 2.5,
                              "new_wire_id": "PWR1"})
    assert out["changes"] == [f"{wid} → PWR1: wire type FLRY-0.75, current 2.5 A, wire ID PWR1"]
    row = tools.wire_list("Body")["wires"][0]
    assert row["wire_id"] == "PWR1" and row["wire_type"] == "FLRY-0.75" and row["current_a"] == 2.5
    out = _edit(lib, "Harness", {"op": "set_wire", "wire": "PWR1", "harness": "none"})
    assert out["changes"] == ["PWR1: harness none"] and not tools.wire_list("Body")["wires"]
    _edit(lib, "Harness", {"op": "set_wire", "wire": "PWR1", "harness": "automatic"})
    with pytest.raises(ToolRefusal, match="Only a jumper's length is typed"):
        _edit(lib, "Jumper", {"op": "set_wire", "wire": "PWR1", "jumper_length_mm": 120})
    with pytest.raises(ToolRefusal, match='No wire "W999"'):
        _edit(lib, "Nope", {"op": "set_wire", "wire": "W999", "expected_current_a": 1})
    out = _edit(lib, "Delete", {"op": "delete_wire", "wire": "PWR1"})
    assert out["changes"] == ["Deleted wire PWR1"] and not tools.wire_list()["wires"]
    assert "X5" in _designations(), "only the wire"


def test_deleting_items_and_what_is_refused(drawn):
    lib = drawn
    with pytest.raises(ToolRefusal, match="A1-X1 is part of A1: delete A1 instead"):
        _edit(lib, "Part", {"op": "delete_item", "item": "A1-X1"})
    with pytest.raises(ToolRefusal, match="A1-X3 is part of A1: rename A1 instead"):
        _edit(lib, "Part", {"op": "rename_item", "item": "A1-X3", "new_designation": "X33"})
    lead = db.fetchone("SELECT ws.id FROM wire_segments ws JOIN wire_connections wc ON wc.id = ws.connection_id "
                       "WHERE wc.owner_instance_id = ? AND wc.extension = 0", (lib["a1"],))
    assert lead is not None
    out = _edit(lib, "Rename", {"op": "rename_item", "item": "A1", "new_designation": "A7"})
    assert out["changes"] == ["Renamed A1 → A7"] and {"A7-X1", "A7-X3"} <= _designations()
    out = _edit(lib, "Delete", {"op": "delete_item", "item": "X6"})
    assert out["changes"] == ["Deleted X6 (DT06-2S)"] and "X6" not in _designations()
    assert "X6" not in _items(lib), "gone from the sheet too"
    lib["win"].undo_steps(1)
    assert "X6" in _designations() and "X6" in _items(lib)


def test_segment_lengths(drawn):
    from app.database import harness_queries as hq
    lib = drawn
    x5 = db.fetchone("SELECT id FROM component_instances WHERE designation = 'X5'")["id"]
    x6 = db.fetchone("SELECT id FROM component_instances WHERE designation = 'X6'")["id"]
    hs = project.create_sheet("Body Harness", "harness", "A3", 420, 297, harness_id=lib["har"])
    a = hq.add_connector_node(hs, x5, 50, 100)
    b = hq.add_connector_node(hs, x6, 250, 100)
    seg = hq.add_segment(a.id, b.id)
    out = _edit(lib, "Length", {"op": "set_segment_length", "harness": "Body", "segment": seg.label, "length_mm": 650})
    assert out["changes"] == [f"Body {seg.label}: 650 mm"] and hq.get_segment(seg.id).length_mm == 650
    with pytest.raises(ToolRefusal, match=f'No segment "S99" on Body\'s sheet. Segments: {seg.label}'):
        _edit(lib, "Length", {"op": "set_segment_length", "harness": "Body", "segment": "S99", "length_mm": 1})
    with pytest.raises(ToolRefusal, match="greater than 0 mm"):
        _edit(lib, "Length", {"op": "set_segment_length", "harness": "Body", "segment": seg.label, "length_mm": -5})
    with pytest.raises(ToolRefusal, match="one piece: nothing to separate"):
        _edit(lib, "Cut", {"op": "separate_from_net", "wire": _wire_id(lib)})


def test_new_findings_not_reworded_ones(drawn):
    lib = drawn
    _place(lib, lib["recep"], "X9", 200, 220)              # in no harness: NOT_IN_HARNESS names it
    out = _edit(lib, "Rename", {"op": "rename_item", "item": "X9", "new_designation": "X19"})
    assert out["drc"]["new_findings"] == [] and out["drc"]["reworded_findings"] == 1
    out = _edit(lib, "Out of the harness", {"op": "set_wire", "wire": _wire_id(lib), "harness": "none"})
    assert out["drc"]["new_findings"] or out["drc"]["reworded_findings"]


def test_busy_and_the_properties_panel_follow_the_same_rules(drawn):
    from unittest.mock import patch

    from PySide6.QtWidgets import QMessageBox
    lib = drawn
    win = lib["win"]
    win._scene._move_session = object()
    with pytest.raises(ToolRefusal, match="busy on the canvas"):
        _edit(lib, "Busy", {"op": "create_harness", "name": "Dash"})
    win._scene._move_session = None
    # the Properties panel refuses a designation another item has — the rule rename_item checks
    x5 = db.fetchone("SELECT id FROM component_instances WHERE designation = 'X5'")["id"]
    panel = win._props_panel
    panel.show_instance(x5)
    panel._desig_edit.setText("x6")
    with patch.object(QMessageBox, "warning") as told:
        panel._apply_changes()
    assert "X6 is the designation of another item" in told.call_args[0][2]
    assert "X5" in _designations() and panel._desig_edit.text() == "X5"
    with pytest.raises(ops.OperationRefused, match="no spaces"):
        ops.check_designation(x5, "X 5")


def test_undo_back_to_here(drawn):
    from unittest.mock import patch

    from PySide6.QtWidgets import QMessageBox
    lib = drawn
    win = lib["win"]
    _edit(lib, "One", {"op": "create_harness", "name": "H1"})
    _edit(lib, "Two", {"op": "create_harness", "name": "H2"})
    panel = win._ai_changes_panel
    panel._tree.setCurrentItem(panel._tree.topLevelItem(1))        # #1, older
    assert not panel._undo.isEnabled() and panel._back.isEnabled() and panel.steps_back(panel.change_sets[0]) == 2
    with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes) as asked:
        panel._back.click()
    assert "also undoes the 1 step made after it" in asked.call_args[0][2]
    assert db.fetchone("SELECT 1 FROM harnesses WHERE name IN ('H1', 'H2')") is None
    assert [cs.state() for cs in panel.change_sets] == ["undone", "undone"]


def test_edit_through_the_server_and_the_switch(drawn):
    import httpx2
    from mcp.client.session import ClientSession
    from mcp.client.streamable_http import streamable_http_client
    win = drawn["win"]
    s = app_settings("AIAccess")
    s.setValue("port", _free_port())
    s.setValue("enabled", True)
    s.setValue("write_enabled", True)
    s.sync()
    win.start_ai_access()
    srv = win._ai_server
    try:
        async def session(changes):
            async with httpx2.AsyncClient(headers={"Authorization": f"Bearer {srv.key}"}, timeout=20) as hc:
                async with streamable_http_client(srv.url, http_client=hc) as st:
                    async with ClientSession(st[0], st[1]) as sess:
                        await sess.initialize()
                        listed = {t.name: t for t in (await sess.list_tools()).tools}
                        res = await sess.call_tool("edit", {"title": "Via MCP", "changes": changes})
                        return listed, res
        listed, res = _run(lambda: session([{"op": "rename_item", "item": "X6", "new_designation": "X16"}]))
        assert "edit" in listed and "rename_item(item, new_designation)" in (listed["edit"].description or "")
        assert listed["edit"].annotations is not None and listed["edit"].annotations.destructive_hint
        assert not res.is_error and "Renamed X6 → X16" in res.content[0].text
        assert "X16" in _designations() and srv.log[0].tool == "edit"

        srv.set_write_enabled(False)
        _listed, res = _run(lambda: session([{"op": "rename_item", "item": "X16", "new_designation": "X26"}]))
        assert res.is_error and "Changing the project is switched off" in res.content[0].text
        assert "X16" in _designations()
    finally:
        srv.set_write_enabled(True)
        srv.stop()
