# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Claude Code places and draws (Phase 10c, design log §153): new items go into
free space beside what they connect to, never on top of anything; wires are
routed with right angles under the wire rules, or refused; pins on two
sheets are joined by a pair of sheet ports; new logical sheets. All inside
one change set (§152).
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
from app.database.connection import db
from app.database.undo import undo
from app.models.project import project
from test_ai_access import drawn  # noqa: F401  (fixture)
from test_device_parts import _items, lib, qapp  # noqa: F401  (fixtures)


def _edit(lib, title, *changes):
    return lib["win"].ai_edit(title, list(changes))


def _body(lib, desig):
    from app.windows.ai_drawing import _body as body
    return body(_items(lib)[desig])


def _wired(a: str, b: str) -> bool:
    pins = tools.get_net(next(p["net"] for p in tools.get_item(a.split(":")[0])["pins"]
                              if p["pin"] == a.split(":")[1]))["pins"]
    return a in pins and b in pins


def test_placed_beside_what_it_connects_to_never_on_top(drawn):
    lib = drawn
    out = _edit(lib, "Spare plug", {"op": "place_item", "component": "DT04-2P", "sheet": "S", "near": ["X6"]})
    desig = out["changes"][0].split()[1]                  # the next free one
    assert out["changes"] == [f"Placed {desig} (DT04-2P) on S beside X6"] and desig not in ("X5", "X6")
    new, x6 = _items(lib)[desig], _items(lib)["X6"]
    assert new.sceneBoundingRect().left() > x6.sceneBoundingRect().right(), "to the right of X6"
    others = [it for d, it in _items(lib).items() if d != desig]
    assert not any(new.sceneBoundingRect().intersects(o.sceneBoundingRect()) for o in others)
    from app.windows.ai_drawing import _drawing_area
    assert _drawing_area(lib["win"]._scene).contains(new.sceneBoundingRect()), "inside the frame"
    lib["win"].undo_steps(1)
    assert desig not in _items(lib)


def test_designations_and_what_cannot_be_placed(drawn):
    lib = drawn
    out = _edit(lib, "Named", {"op": "place_item", "component": "DT04-2P", "sheet": "S", "designation": "X100"})
    assert out["changes"][0].startswith("Placed X100 (DT04-2P) on S")
    with pytest.raises(ToolRefusal, match="X100 is the designation of another item"):
        _edit(lib, "Again", {"op": "place_item", "component": "DT04-2P", "sheet": "S", "designation": "x100"})
    with pytest.raises(ToolRefusal, match='No placeable component "FLRY"'):
        _edit(lib, "Wire", {"op": "place_item", "component": "FLRY", "sheet": "S"})
    hs = project.create_sheet("Body Harness", "harness", "A3", 420, 297, harness_id=lib["har"])
    assert hs
    with pytest.raises(ToolRefusal, match='"Body Harness" is a harness sheet'):
        _edit(lib, "Harness", {"op": "place_item", "component": "DT04-2P", "sheet": "Body Harness"})
    other = project.create_sheet("Other", "logical", "A3", 420, 297)
    assert other
    with pytest.raises(ToolRefusal, match=r"X5 is not on Other \(it is on S\)"):
        _edit(lib, "Far", {"op": "place_item", "component": "DT04-2P", "sheet": "Other", "near": ["X5"]})


def test_a_device_assembly_with_its_parts_and_a_cable_assembly(drawn):
    lib = drawn
    out = _edit(lib, "Kit", {"op": "place_item", "component": "PUMP-KIT", "sheet": "S", "near": ["X6"]},
                {"op": "place_item", "component": "CA-DT-1500", "sheet": "S", "near": ["X5"]})
    assert [c.split(" (")[0] for c in out["changes"]] == ["Placed A2", "Placed W3"] or len(out["changes"]) == 2
    a2 = tools.get_item(out["changes"][0].split()[1])
    assert a2["device_assembly"] == "PUMP-KIT" and any(p["role"] == "fitted" for p in a2["parts"])
    from app.windows.ai_drawing import _drawing_area
    area = _drawing_area(lib["win"]._scene)
    for it in _items(lib).values():
        assert area.contains(it.sceneBoundingRect()) or it.sceneBoundingRect().intersects(area), \
            f"{it.placement_data.designation} is on the page"


def test_connect_routes_a_wire(drawn):
    lib = drawn
    out = _edit(lib, "Spare", {"op": "place_item", "component": "DT06-2S", "sheet": "S", "near": ["X5"],
                               "designation": "X20"},
                {"op": "connect", "from_pin": "X5:2", "to_pin": "X20:2"})
    assert out["changes"][1].startswith("Wire W") and out["changes"][1].endswith("X5:2 → X20:2 on S")
    assert _wired("X5:2", "X20:2")
    assert undo.undo_name and undo.undo_name.startswith("Claude Code #1: Spare")
    # connected already: nothing new
    out = _edit(lib, "Again", {"op": "connect", "from_pin": "X5:2", "to_pin": "X20:2"})
    assert out["changes"] == ["nothing changed"]
    with pytest.raises(ToolRefusal, match='"X5": a pin is written item:pin'):
        _edit(lib, "Bad", {"op": "connect", "from_pin": "X5", "to_pin": "X20:1"})
    with pytest.raises(ToolRefusal, match="X5 has no pin 9"):
        _edit(lib, "Bad", {"op": "connect", "from_pin": "X5:9", "to_pin": "X20:1"})


def test_no_clean_path_is_refused(drawn, monkeypatch):
    from app.canvas import wire_links
    lib = drawn
    monkeypatch.setattr(wire_links, "new_wire_refusal", lambda *a, **k: "Not drawn there: it would lie on top of W001")
    with pytest.raises(ToolRefusal, match=r"No clean path from X5:2 to X6:2 on S: Not drawn there: it would lie on "
                                          r"top of W001\. Move an item to make room \(move_items\), or connect "
                                          r"through sheet ports\."):
        _edit(lib, "Blocked", {"op": "connect", "from_pin": "X5:2", "to_pin": "X6:2"})
    assert tools.get_item("X5")["pins"][1]["wires"] == [], "nothing drawn"


def test_across_sheets_through_a_pair_of_ports(drawn):
    from app.database import net_queries as nq
    lib = drawn
    out = _edit(lib, "Sheet", {"op": "create_sheet", "name": "Power"},
                {"op": "place_item", "component": "DT06-2S", "sheet": "Power", "designation": "X30"},
                {"op": "connect_across_sheets", "from_pin": "X5:2", "to_pin": "X30:1"})
    assert out["changes"][0] == "New sheet Power (A3 (Landscape))" or out["changes"][0].startswith("New sheet Power")
    assert out["changes"][2] == "X5:2 (S) → X30:1 (Power) through the sheet ports X5.2-X30.1"
    ports = [pt for s in project.get_sheets() for pt in nq.get_sheet_ports_for_sheet(s["id"])
             if pt.port_name == "X5.2-X30.1"]
    assert len(ports) == 2 and {p.sheet_id for p in ports} == {lib["sheet"], next(
        s["id"] for s in project.get_sheets() if s["name"] == "Power")}
    assert _wired("X5:2", "X30:1"), "one net through the ports"
    with pytest.raises(ToolRefusal, match="on one sheet .* use connect"):
        _edit(lib, "Same", {"op": "connect_across_sheets", "from_pin": "X5:1", "to_pin": "X6:2"})
    with pytest.raises(ToolRefusal, match="not on one sheet .* use connect_across_sheets"):
        _edit(lib, "Far", {"op": "connect", "from_pin": "X5:1", "to_pin": "X30:2"})
    with pytest.raises(ToolRefusal, match="A sheet named 'Power' exists already"):
        _edit(lib, "Dup", {"op": "create_sheet", "name": "power"})


def test_no_free_space_is_refused(drawn, monkeypatch):
    from app.windows import ai_drawing
    lib = drawn
    monkeypatch.setattr(ai_drawing, "_free_spot", lambda *a, **k: None)
    before = {r["designation"] for r in db.fetchall("SELECT designation FROM component_instances")}
    with pytest.raises(ToolRefusal, match=r"No free space on S for X\d+ \(DT04-2P, .* mm\) — it fits with making "
                                          r"room \(move_items\), or another sheet\."):
        _edit(lib, "Full", {"op": "place_item", "component": "DT04-2P", "sheet": "S"})
    assert {r["designation"] for r in db.fetchall("SELECT designation FROM component_instances")} == before, \
        "nothing kept"


def test_double_click_in_the_panel_shows_it(drawn):
    lib = drawn
    win = lib["win"]
    _edit(lib, "Spare", {"op": "place_item", "component": "DT04-2P", "sheet": "S", "designation": "X40"})
    other = project.create_sheet("Other", "logical", "A3", 420, 297)
    win._open_sheet(other)
    panel = win._ai_changes_panel
    line = panel._tree.topLevelItem(0).child(0)
    assert line.text(0).startswith("Placed X40")
    panel._double_clicked(line, 0)
    assert win._current_sheet_id == lib["sheet"]
    assert [i.placement_data.designation for i in win._scene.selectedItems() if hasattr(i, "placement_data")] == ["X40"]


def test_the_edit_tool_lists_the_drawing_operations(drawn):
    from app.ai_access.server import AiAccessServer
    import asyncio
    srv = AiAccessServer(drawn["win"])
    tools_listed = asyncio.run(srv.mcp_server().list_tools())
    edit = next(t for t in tools_listed if t.name == "edit")
    for sig in ("place_item(component, sheet, designation?, near?, harness?, vehicle_section?, to?, leave_out?, "
                "count?, rotate?, mirror?)",
                "connect(from_pin, to_pin)", "connect_across_sheets(from_pin, to_pin, port_name?)",
                "create_sheet(name, page_size?)", "move_items(items, to?, reroute?, rotate?, mirror?)",
                "reroute_wires(sheet?, wires?, items?)", "remove_from_sheet(items, sheet)",
                "place_again(item, sheet, to?, near?, rotate?, mirror?)", "mate_items(connector, onto, join?)",
                "unmate_items(connector)", "put_contact(contact, pin)", "delete_sheet(sheet)",
                "renumber_wires(harness?, sheet?, wires?, start?, prefix?, digits?, order?)",
                "label_wires(sheet?, wires?, nets?, info?, relabel?)",
                "move_label(wire, sheet?, label?, leg?, at?)", "align_labels(wires, sheet?, to?)",
                "delete_labels(sheet, orphaned?, wires?, nets?)"):
        assert sig in (edit.description or "")


def test_dollar_n_is_the_item_placed_earlier_in_the_change_set(drawn):
    # Claude Code does not know the next free designation before the set runs: "$1:2" is pin 2 of
    # the item change 1 placed (it tried "$1" by itself in the check with Claude Code, §153).
    lib = drawn
    out = _edit(lib, "Spare", {"op": "place_item", "component": "DT06-2S", "sheet": "S", "near": ["X5"]},
                {"op": "connect", "from_pin": "X5:2", "to_pin": "$1:2"})
    desig = out["changes"][0].split()[1]
    assert out["changes"][1].endswith(f"X5:2 → {desig}:2 on S") and _wired("X5:2", f"{desig}:2")
    with pytest.raises(ToolRefusal, match=r"\$2:1: \$2 stands for the item placed by change 2 of this change set, "
                                          r"and that change placed none \(yet\)\."):
        _edit(lib, "Ahead", {"op": "connect", "from_pin": "$2:1", "to_pin": "X5:1"},
              {"op": "place_item", "component": "DT06-2S", "sheet": "S"})
    with pytest.raises(ToolRefusal, match=r"\$1 stands for the item placed by change 1 .* placed none\."):
        _edit(lib, "Not placed", {"op": "create_harness", "name": "H9"}, {"op": "connect", "from_pin": "$1:1",
                                                                          "to_pin": "X5:1"})
