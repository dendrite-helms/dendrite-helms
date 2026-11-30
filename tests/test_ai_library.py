# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Claude Code adds to the library (Phase 10d, design log §155): it reads a
datasheet itself and sends components, pins, terminal groups and Mates with;
Dendrite checks and stores them in one change set. Adding and changing
existing components are allowed separately (add on, change off by default);
a change to a component in use says how far it reaches; nothing invented —
what the datasheet leaves out is listed (not_given).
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
from app.database.connection import db
from app.database.undo import undo
from app.models.component import Component
from app.utils.settings import app_settings
from test_ai_access import drawn  # noqa: F401  (fixture)
from test_device_parts import lib, qapp  # noqa: F401  (fixtures)


def _edit(lib, title, *changes, change=False, add=True):
    return lib["win"].ai_edit(title, list(changes), library_add=add, library_change=change)


def _six(name: str, gender: str) -> dict:
    return {"op": "create_component", "type": "connector", "name": name, "part_number": name, "manufacturer": "Deutsch",
            "attributes": {"gender": gender}, "pins": [{"number": str(i)} for i in range(1, 7)]}


@pytest.fixture
def terminal(drawn):
    cq.create_component(Component(name="TERM-SZ16", component_type="terminal", sub_type="signal",
                                  attributes={"min_cross_section_mm2": 0.5, "max_cross_section_mm2": 1.0}))
    return drawn


def test_a_connector_family_from_a_datasheet(terminal):
    lib = terminal
    out = _edit(lib, "DT 6-way",
                {**_six("DT04-6P", "male"), "description": "6-way receptacle", "datasheet": "/docs/DT.pdf",
                 "not_given": ["pitch", "IP rating"]},
                _six("DT06-6S", "female"),
                {"op": "add_mate", "connector_a": "DT04-6P", "connector_b": "DT06-6S"},
                {"op": "create_terminal_group", "name": "DT-6", "terminals": [
                    {"terminal": "TERM-SZ16", "min_mm2": 0.5, "max_mm2": 1.0}],
                 "seals": [{"seal": "114017", "min_diameter_mm": 1.35, "max_diameter_mm": 3.05}],
                 "cavity_plug": "114017", "connectors": ["DT04-6P", "DT06-6S"]})
    assert out["changes"] == [
        "New connector DT04-6P, 6 pins, Deutsch — not in the datasheet: pitch, IP rating",
        "New connector DT06-6S, 6 pins, Deutsch",
        "Mates with: DT04-6P ↔ DT06-6S",
        "New terminal group DT-6: 1 terminal, 1 seal, cavity plug 114017",
        "DT04-6P: terminal group DT-6 on all pins",
        "DT06-6S: terminal group DT-6 on all pins"]
    comp = tools.get_component("DT04-6P")
    assert comp["datasheet"] == "/docs/DT.pdf" and comp["mates_with"] == ["DT06-6S"]
    assert [p["pin"] for p in comp["pins"]] == ["1", "2", "3", "4", "5", "6"]
    assert all(p["gender"] == "male" and p["terminal_group"] == "DT-6" for p in comp["pins"])
    assert comp["terminal_groups"][0]["seals"] == [{"seal": "114017", "wire_diameter_mm": [1.35, 3.05]}]
    assert undo.undo_name and undo.undo_name.startswith("Claude Code #1: DT 6-way")
    lib["win"].undo_steps(1)
    assert db.fetchone("SELECT 1 FROM components WHERE name IN ('DT04-6P', 'DT06-6S')") is None
    assert db.fetchone("SELECT 1 FROM terminal_groups WHERE name = 'DT-6'") is None


def test_other_types_and_what_is_checked(terminal):
    lib = terminal
    out = _edit(lib, "Wire and cable",
                {"op": "create_component", "type": "wire", "name": "FLRY-B 0.75 BK",
                 "attributes": {"cross_section_mm2": 0.75, "color": "BK"}},
                {"op": "create_component", "type": "multi-core cable", "name": "LIYY 3x0.5",
                 "attributes": {"conductors": [{"colour": "BN", "cross_section_mm2": 0.5},
                                               {"colour": "BU", "cross_section_mm2": 0.5},
                                               {"colour": "BK", "cross_section_mm2": 0.5}]}},
                {"op": "create_component", "type": "ring terminal", "name": "RING-M6"},
                {"op": "create_component", "type": "corrugated sleeve", "name": "NW10",
                 "attributes": {"inner_diameter_mm": 10, "sleeve_type": "split"}},
                {"op": "create_component", "type": "device", "name": "FAN-12V",
                 "pins": [{"number": "1", "name": "+12V", "type": "power"}, {"number": "2", "name": "GND",
                                                                            "type": "ground"}]})
    assert [c.split(" ")[1] for c in out["changes"]] == ["wire", "multi-core", "ring", "corrugated", "device"]
    assert cq.get_component(db.fetchone("SELECT id FROM components WHERE name = 'LIYY 3x0.5'")["id"]) \
        .attributes["conductors"][2] == {"no": 3, "colour": "BK", "cross_section_mm2": 0.5}
    for bad, why in (
            ({"op": "create_component", "type": "wire", "name": "W2", "attributes": {"colour": "BK"}},
             '"colour" is not a field of a wire. Fields: cross_section_mm2'),
            ({"op": "create_component", "type": "busbar", "name": "BB"}, 'No component type "busbar"'),
            ({"op": "create_component", "type": "connector", "name": "DT04-2P"}, "DT04-2P exists already"),
            ({"op": "create_component", "type": "device", "name": "PUMP-2", "part_number": "PN-PUMP"},
             "The part number PN-PUMP is PUMP-CTRL's already"),
            ({"op": "create_component", "type": "connector", "name": "X-3", "attributes": {"gender": "both"}},
             "gender is one of: unspecified, male, female — not .both."),
            ({"op": "create_component", "type": "connector", "name": "X-4", "pins": [{"number": "1"}, {"number": "1"}]},
             "Pin 1 is given twice"),
            ({"op": "add_mate", "connector_a": "DT04-2P", "connector_b": "FAN-12V"}, "Only connectors")):
        with pytest.raises(ToolRefusal, match=why):
            _edit(lib, "Bad", bad, change=True)


def test_adding_and_changing_are_allowed_separately(terminal):
    lib = terminal
    # changing what exists: off by default
    with pytest.raises(ToolRefusal, match="DT04-2P exists already, and changing existing components is switched off"):
        _edit(lib, "Fix", {"op": "set_component", "component": "DT04-2P", "description": "2-way receptacle"})
    with pytest.raises(ToolRefusal, match="DT04-2P and DT06-2S exist already"):
        _edit(lib, "Mate", {"op": "add_mate", "connector_a": "DT04-2P", "connector_b": "DT06-2S"})
    # what the same change set made counts as added: changed freely
    out = _edit(lib, "New", _six("DT04-6P", "male"),
                {"op": "set_component", "component": "DT04-6P", "description": "6-way"},
                {"op": "set_pins", "component": "DT04-6P", "pins": [{"number": "1", "name": "PWR"}]})
    assert out["changes"][1] == "DT04-6P: description 6-way" and out["changes"][2] == "DT04-6P: 1 pin set"
    # a new connector mating with an existing one adds
    out = _edit(lib, "New mate", {**_six("DT06-6S", "female")}, {"op": "add_mate", "connector_a": "DT06-6S",
                                                                  "connector_b": "DT04-6P"})
    assert out["changes"][1] == "Mates with: DT06-6S ↔ DT04-6P"
    # adding off: nothing new
    with pytest.raises(ToolRefusal, match="DT04-8P: adding to the library is switched off"):
        _edit(lib, "Off", _six("DT04-8P", "male"), add=False)


def test_a_change_to_a_component_in_use_says_how_far_it_reaches(terminal):
    lib = terminal
    out = _edit(lib, "Describe", {"op": "set_component", "component": "DT04-2P", "description": "2-way DT"},
                change=True)
    assert out["changes"] == ["DT04-2P: description 2-way DT — used by 1 item (X5)"]
    out = _edit(lib, "Group", {"op": "create_terminal_group", "name": "DT-2", "terminals": [
        {"terminal": "TERM-SZ16", "min_mm2": 0.5, "max_mm2": 1.0}]},
                {"op": "assign_terminal_group", "connector": "DT04-2P", "group": "DT-2", "pins": ["1"]}, change=True)
    assert out["changes"][1] == "DT04-2P: terminal group DT-2 on pins 1 — used by 1 item (X5)"
    with pytest.raises(ToolRefusal, match=r"DT04-2P is not deleted: 1 item is made from it \(X5\)"):
        _edit(lib, "Delete", {"op": "delete_component", "component": "DT04-2P"}, change=True)
    # a pin with wires is never removed
    with pytest.raises(ToolRefusal, match="Pin 1 of DT04-2P has wires on a sheet"):
        _edit(lib, "Pins", {"op": "set_pins", "component": "DT04-2P", "pins": [{"number": "2"}], "remove_others": True},
              change=True)


def test_set_pins_changes_only_what_is_sent(terminal):
    """Found in use (2026-11-18): sending only genders wiped every pin name, and the other way round."""
    lib = terminal
    _edit(lib, "New", {"op": "create_component", "type": "device", "name": "CLUSTER", "pins": [
        {"number": "7", "name": "KL1 engine speed", "type": "signal"},
        {"number": "2", "name": "Ground", "type": "ground"}]})

    def pin(number: str) -> dict:
        return next(p for p in tools.get_component("CLUSTER")["pins"] if p["pin"] == number)

    _edit(lib, "Genders", {"op": "set_pins", "component": "CLUSTER", "pins": [
        {"number": "7", "gender": "male"}, {"number": "2", "gender": "male"}]}, change=True)
    assert pin("7")["name"] == "KL1 engine speed" and pin("7")["gender"] == "male"
    assert pin("2")["type"] == "ground", "the type was not sent: it stays"
    _edit(lib, "Names", {"op": "set_pins", "component": "CLUSTER", "pins": [{"number": "7", "name": "Tach in"}]},
          change=True)
    assert pin("7")["name"] == "Tach in" and pin("7")["gender"] == "male", "the gender stays"
    _edit(lib, "Reset", {"op": "set_pins", "component": "CLUSTER", "pins": [{"number": "7", "name": None}]},
          change=True)
    assert pin("7")["name"] == "Pin 7", "null resets a field"


def test_the_database_editor_shares_the_delete_check(terminal):
    from app.database.component_queries import delete_refusal
    assert delete_refusal(terminal["recep"]).startswith("1 item is made from it (X5)")


def test_the_switches_in_the_connect_window(drawn):
    from app.windows.dialogs.ai_access_dialog import AiAccessDialog
    win = drawn["win"]
    s = app_settings("AIAccess")
    for k in ("library_add_enabled", "library_change_enabled", "enabled", "write_enabled"):
        s.remove(k)
    s.setValue("enabled", False)
    s.sync()
    srv = win._ai_access()
    assert srv.library_add_enabled and not srv.library_change_enabled, "add on, change off by default"
    dlg = AiAccessDialog(srv)
    dlg._enabled.setChecked(True)
    try:
        assert dlg._lib_add.isChecked() and not dlg._lib_change.isChecked() and dlg._lib_change.isEnabled()
        # The box itself can be clicked, not only its words (a style-sheet margin moved the
        # clickable area off the drawn box on the Mac; found in use 2026-11-18).
        from PySide6.QtCore import QPoint
        from PySide6.QtWidgets import QCheckBox
        for box in dlg.findChildren(QCheckBox):
            assert not box.styleSheet(), box.text()
            assert box.hitButton(QPoint(4, box.height() // 2)), box.text()
        dlg._lib_change.setChecked(True)
        assert srv.library_change_enabled
        dlg._lib_add.setChecked(False)
        assert not srv.library_change_enabled and not dlg._lib_change.isEnabled(), "changing needs adding"
    finally:
        dlg._enabled.setChecked(False)
        dlg.close()
        s.remove("library_add_enabled")
        s.remove("library_change_enabled")
        s.sync()


def test_the_datasheet_link_in_the_database_editor(terminal):
    from app.windows.panels.component_detail_panel import ComponentDetailPanel
    _edit(terminal, "DS", {**_six("DT04-6P", "male"), "datasheet": "https://example.com/dt.pdf"})
    panel = ComponentDetailPanel()
    panel.show_component(db.fetchone("SELECT id FROM components WHERE name = 'DT04-6P'")["id"])
    form = panel._info_form
    texts = [form.itemAt(i).widget().text() for i in range(form.count()) if form.itemAt(i).widget() is not None]
    assert any('href="https://example.com/dt.pdf"' in t for t in texts)


def test_the_edit_tool_lists_the_library_operations(drawn):
    import asyncio

    from app.ai_access.server import AiAccessServer
    edit = next(t for t in asyncio.run(AiAccessServer(drawn["win"]).mcp_server().list_tools()) if t.name == "edit")
    for text in ("create_component(type, name, part_number?", "create_terminal_group(name, terminals",
                 "add_mate(connector_a, connector_b)", "Never invent a value or a part number"):
        assert text in (edit.description or "")
