# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Claude Code rearranges a sheet (design log §169, part 1): items moved to a
place in the user's terms with their parts and mated partners; wires drawn
again keeping their IDs, nets and properties; an item's drawing taken off a
sheet and placed again; built-in connectors left out when placing; what the
sheet looks like (positions, a picture).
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
from test_ai_access import drawn  # noqa: F401  (fixture)
from test_device_parts import _items, lib, qapp  # noqa: F401  (fixtures)


def _edit(lib, title, *changes):
    return lib["win"].ai_edit(title, list(changes))


def _body(lib, desig):
    from app.windows.ai_drawing import _body as body
    return body(_items(lib)[desig])


def _wire_of(desig: str, pin: str) -> dict:
    p = next(p for p in tools.get_item(desig)["pins"] if p["pin"] == pin)
    return {"wires": p["wires"], "net": p["net"]}


def _segment_points(lib) -> list:
    from app.canvas.items.wire_item import WireItem
    return [list(w.segment.points) for w in lib["win"]._scene.items() if isinstance(w, WireItem)]


def _zone_rect(lib, zone: str):
    from app.windows.ai_layout import _zone_rect as zr
    return zr(lib["win"]._scene.frame, zone)


def test_move_to_a_zone_keeps_the_wire(drawn):
    lib = drawn
    before = _wire_of("X6", "1")
    wire = before["wires"][0]
    out = _edit(lib, "Tidy", {"op": "move_items", "items": ["X6"], "to": {"zone": "D7"}})
    text = out["changes"][0]
    assert text == f"Moved X6 to zone D7 on S; wires routed again: {wire}", text
    zone, body = _zone_rect(lib, "D7"), _body(lib, "X6")
    assert zone.contains(body.topLeft()), "the top left inside the zone"
    after = _wire_of("X6", "1")
    assert after == before, "the same wire ID and net"
    pts = _segment_points(lib)[0]
    from app.windows.ai_layout import _pin_at
    scene = lib["win"]._scene
    ends = {(_pin_at(scene, pts[0]) or (0,))[0], (_pin_at(scene, pts[-1]) or (0,))[0]}
    assert len(ends) == 2 and 0 not in ends, "pin to pin"
    assert all(abs(a.x - b.x) < 1e-6 or abs(a.y - b.y) < 1e-6 for a, b in zip(pts, pts[1:])), "right angles"
    assert undo.undo_name and undo.undo_name.startswith("Claude Code #1: Tidy")
    lib["win"].undo_steps(1)
    assert not _zone_rect(lib, "D7").contains(_body(lib, "X6").topLeft()), "undone"


def test_columns_beside_and_a_shift(drawn):
    lib = drawn
    _edit(lib, "Left", {"op": "move_items", "items": ["X5"], "to": {"columns": [1, 2], "rows": "D-F"}})
    frame = lib["win"]._scene.frame
    b = _body(lib, "X5")
    assert frame.column_of(b.left()) >= 1 and frame.column_of(b.right()) <= 2
    assert frame.row_of(b.top()) >= 4
    _edit(lib, "Beside", {"op": "move_items", "items": ["X5"], "to": {"right_of": "X6", "gap_mm": 20,
                                                                         "align": "top"}})
    x5, x6 = _body(lib, "X5"), _body(lib, "X6")
    assert abs(x5.left() - (x6.right() + 20)) < 0.6 and abs(x5.top() - x6.top()) < 0.6
    left = _body(lib, "X5").left()
    out = _edit(lib, "Shift", {"op": "move_items", "items": ["X5"], "to": {"dx_mm": 10}})
    assert abs(_body(lib, "X5").left() - left - 10) < 1e-6 and "by 10, 0 mm" in out["changes"][0]


def test_what_is_refused(drawn):
    lib = drawn
    x6 = _body(lib, "X6")
    with pytest.raises(ToolRefusal, match="Not moved: the place overlaps X6"):
        _edit(lib, "On top", {"op": "move_items", "items": ["X5"], "to": {"x_mm": x6.left(), "y_mm": x6.top()}})
    with pytest.raises(ToolRefusal, match="outside the sheet's frame"):
        _edit(lib, "Off", {"op": "move_items", "items": ["X5"], "to": {"dx_mm": 1000}})
    with pytest.raises(ToolRefusal, match="No column 12 on this sheet: columns 1–8"):
        _edit(lib, "Far", {"op": "move_items", "items": ["X5"], "to": {"columns": 12}})
    with pytest.raises(ToolRefusal, match="one kind of place"):
        _edit(lib, "Two", {"op": "move_items", "items": ["X5"], "to": {"zone": "B2", "dx_mm": 4}})
    with pytest.raises(ToolRefusal, match="X6 moves too"):
        _edit(lib, "Self", {"op": "move_items", "items": ["X5", "X6"], "to": {"right_of": "X6"}})


def test_a_part_moves_with_its_device(drawn):
    lib = drawn
    a1 = _body(lib, "A1")
    out = _edit(lib, "Device", {"op": "move_items", "items": ["A1-X1"], "to": {"dy_mm": 40}, "reroute": "none"})
    assert out["changes"][0].startswith("Moved A1 by 0, 40 mm"), out["changes"][0]
    assert abs(_body(lib, "A1").top() - a1.top() - 40) < 1e-6, "the device went along"


def test_reroute_keeps_names_and_leaves_a_stuck_wire(drawn, monkeypatch):
    lib = drawn
    net, wire = _wire_of("X5", "1")["net"], _wire_of("X5", "1")["wires"][0]
    _edit(lib, "Name", {"op": "rename_net", "net": net, "new_name": "TACH_12V"})
    _edit(lib, "Move", {"op": "move_items", "items": ["X6"], "to": {"dy_mm": 60}, "reroute": "none"})
    assert _wire_of("X6", "1")["net"] == "TACH_12V"
    out = _edit(lib, "Again", {"op": "reroute_wires", "sheet": "S"})
    assert out["changes"][0] == f"Re-routed on S; wires routed again: {wire}", out["changes"][0]
    assert _wire_of("X6", "1") == {"wires": [wire], "net": "TACH_12V"}
    from app.windows import ai_drawing
    monkeypatch.setattr(ai_drawing, "_route", lambda *a, **k: (None, "every route crosses Q1"))
    before = _segment_points(lib)
    out = _edit(lib, "Stuck", {"op": "reroute_wires", "wires": [wire]})
    assert f"left as they were: {wire} (no clean path: every route crosses Q1)" in out["changes"][0]
    assert _segment_points(lib) == before, "drawn as it was"
    with pytest.raises(ToolRefusal, match="one of sheet, wires or items"):
        _edit(lib, "Both", {"op": "reroute_wires", "sheet": "S", "wires": [wire]})


def test_take_off_and_place_again(drawn):
    lib = drawn
    out = _edit(lib, "Off", {"op": "remove_from_sheet", "items": ["A1-X1"], "sheet": "S"})
    assert out["changes"] == ["A1-X1 taken off S (still part of A1)"]
    assert "A1-X1" not in _items(lib)
    item = tools.get_item("A1-X1")
    assert item["part_of"]["item"] == "A1" and not any(d["sheet"] == "S" for d in item["drawn_on"])
    out = _edit(lib, "Back", {"op": "place_again", "item": "A1-X1", "sheet": "S"})
    assert out["changes"] == ["Placed A1-X1 again on S (on A1)"] and "A1-X1" in _items(lib)
    wire = _wire_of("X5", "1")["wires"][0]
    with pytest.raises(ToolRefusal, match=rf"wires end on it \({wire}\)"):
        _edit(lib, "Wired", {"op": "remove_from_sheet", "items": ["X5"], "sheet": "S"})
    with pytest.raises(ToolRefusal, match="X5 is drawn already"):
        _edit(lib, "Twice", {"op": "place_again", "item": "X5", "sheet": "S"})


def test_place_leaving_out_a_built_in_connector_and_into_a_zone(drawn):
    lib = drawn
    out = _edit(lib, "Pump", {"op": "place_item", "component": "PUMP-CTRL", "sheet": "S", "designation": "A9",
                              "to": {"zone": "E2"}, "leave_out": ["X1"]})
    assert "A9-X1 not drawn (part of A9, in the Device Tree)" in out["changes"][0], out["changes"][0]
    assert "A9" in _items(lib) and "A9-X1" not in _items(lib)
    assert db.fetchone("SELECT 1 FROM component_instances WHERE designation = 'A9-X1'"), "still its part"
    with pytest.raises(ToolRefusal, match=r"A10 has no built-in connector C2 \(it has: X1\)"):
        _edit(lib, "Bad", {"op": "place_item", "component": "PUMP-CTRL", "sheet": "S", "designation": "A10",
                           "leave_out": ["C2"]})


def test_positions_and_a_picture(drawn):
    from app.windows import ai_layout
    lib = drawn
    iid = db.fetchone("SELECT id FROM component_instances WHERE designation = 'X5'")["id"]
    row = ai_layout.layout_of(lib["win"], {iid})[iid]["S"]
    x5 = _body(lib, "X5")
    assert row["box_mm"][:2] == [round(x5.left(), 1), round(x5.top(), 1)]
    assert row["zones"] and set(row["pins"]) == {"1", "2"}
    png, text = ai_layout.sheet_picture(lib["win"], "S", zones="B4-C6")
    assert png[:8] == b"\x89PNG\r\n\x1a\n" and text["picture"] == "S, zones B4–C6"
    png, text = ai_layout.sheet_picture(lib["win"], "S", items=["X5"])
    assert text["picture"] == "S, around X5" and text["mm_per_pixel"] > 0


def test_wires_follow_when_a_symbol_moves_the_pins(drawn):
    from app.database import instance_queries as iq
    from app.windows import ai_layout
    lib = drawn
    pl = _items(lib)["X6"].placement_data
    iq.update_placement_position(pl.id, pl.x_mm, pl.y_mm + 30)      # as if its drawing changed
    wire = _wire_of("X6", "1")["wires"][0]
    words = ai_layout.reroute_after_symbol_change(lib["win"], {lib["plug"]})
    assert words == f"; wires on its pins routed again — S; wires routed again: {wire}", words
    assert _wire_of("X6", "1")["wires"] == [wire]


def test_looking_for_free_space_leaves_the_drawing_alone(drawn):
    """PySide6 6.10: parentItem() on a top-level item hands it to Python, which then deletes it (found 2026-11-18)."""
    from app.windows import ai_drawing, ai_layout
    lib = drawn
    scene = lib["win"]._scene
    count = len(scene.items())
    ai_drawing._occupied(lib["win"], set())
    x5 = _items(lib)["X5"]
    ai_layout._move_refusal(lib["win"], [x5], 0.0, 200.0)
    import gc
    gc.collect()
    assert len(scene.items()) == count


# ── Part 2a: smaller items and mating (§169 points 4a, 6a–6d) ────────────────

def test_mate_and_unmate(drawn):
    from app.database import matings as mq
    lib = drawn
    _edit(lib, "Plug", {"op": "place_item", "component": "DT06-2S", "sheet": "S", "designation": "X30",
                        "to": {"zone": "D6"}})
    with pytest.raises(ToolRefusal, match=r"X30 does not mate with X5: DT06-2S has no Mates with list"):
        _edit(lib, "Mate", {"op": "mate_items", "connector": "X30", "onto": "X5"})
    mq.add_mate(lib["recep"], lib["plug"])
    out = _edit(lib, "Mate", {"op": "mate_items", "connector": "X30", "onto": "X5"})
    assert out["changes"][0].startswith("Mated X30 with X5 on S"), out["changes"][0]
    assert tools.get_item("X30")["mated_with"] == "X5"
    out = _edit(lib, "Again", {"op": "mate_items", "connector": "X30", "onto": "X5"})
    assert out["changes"] == ["X30 is mated with X5 already"]
    out = _edit(lib, "Off", {"op": "unmate_items", "connector": "X30"})
    assert out["changes"][0].startswith("Unmated X30 from X5 on S"), out["changes"][0]
    assert not tools.get_item("X30").get("mated_with")
    with pytest.raises(ToolRefusal, match="X30 is not mated"):
        _edit(lib, "Twice", {"op": "unmate_items", "connector": "X30"})
    with pytest.raises(ToolRefusal, match="A1 is not a connector"):
        _edit(lib, "Box", {"op": "mate_items", "connector": "X30", "onto": "A1"})


def test_renumber_wires(drawn):
    lib = drawn
    old = _wire_of("X5", "1")["wires"][0]
    out = _edit(lib, "Numbers", {"op": "renumber_wires", "harness": "Body", "start": 7})
    assert out["changes"] == ["Renumbered 1 wire of harness Body: W007"], out["changes"]
    assert _wire_of("X5", "1")["wires"] == ["W007"] and old != "W007"
    out = _edit(lib, "Named", {"op": "renumber_wires", "wires": ["W007"], "prefix": "T", "digits": 2, "start": 1})
    assert out["changes"] == ["Renumbered 1 wire of the wires named: T01"]
    with pytest.raises(ToolRefusal, match="one of harness, sheet or wires"):
        _edit(lib, "Both", {"op": "renumber_wires", "harness": "Body", "sheet": "S"})


def test_delete_only_an_empty_sheet(drawn):
    lib = drawn
    _edit(lib, "New", {"op": "create_sheet", "name": "Spare"})
    out = _edit(lib, "Gone", {"op": "delete_sheet", "sheet": "Spare"})
    assert out["changes"] == ["Deleted the empty sheet Spare"]
    assert db.fetchone("SELECT 1 FROM sheets WHERE name = 'Spare'") is None
    with pytest.raises(ToolRefusal, match=r"S is not deleted — on it: A1, .*; \d+ wires"):
        _edit(lib, "Full", {"op": "delete_sheet", "sheet": "S"})
    lib["win"].undo_steps(1)
    assert db.fetchone("SELECT 1 FROM sheets WHERE name = 'Spare'"), "undone: the sheet is back"


def test_what_blocks_a_route_is_named():
    from app.windows.ai_drawing import _blockers
    assert _blockers([(40.0, {"Q1"}), (45.0, {"Q1", "W004"}), (90.0, {"R2"})]) == \
        "the shortest routes are blocked by Q1, R2 and W004"
    assert _blockers([(10.0, set())]) == ""


def test_a_big_device_without_a_symbol_says_why(drawn, monkeypatch):
    from app.windows import ai_drawing
    lib = drawn
    monkeypatch.setattr(ai_drawing, "_free_spot", lambda *a, **k: None)
    with pytest.raises(ToolRefusal, match=r"is drawn as a box .* 4 pins and no drawn symbol.*a drawn symbol .*"
                                          r"leaving out built-in connectors \(leave_out\)"):
        _edit(lib, "Big", {"op": "place_item", "component": "PUMP-CTRL", "sheet": "S"})


def test_connect_to_a_splice(drawn):
    """§169 item 8 (found in use): connect could not reach a splice — it has no pins until a wire makes a port."""
    from app.database import component_queries as cq
    from app.models.component import Component
    lib = drawn
    cq.create_component(Component(name="SPLICE-T", component_type="splice", attributes={"max_port_count": 4}))
    out = _edit(lib, "Splice", {"op": "place_item", "component": "SPLICE-T", "sheet": "S", "designation": "S1",
                                "to": {"zone": "D5"}},
                {"op": "connect", "from_pin": "X5:2", "to_pin": "S1"},
                {"op": "connect", "from_pin": "X6:2", "to_pin": "S1:1"},
                {"op": "place_item", "component": "DT04-2P", "sheet": "S", "designation": "X40",
                 "to": {"zone": "D7"}},
                {"op": "connect", "from_pin": "S1:any", "to_pin": "X40:1"})
    wires = [c for c in out["changes"] if c.startswith("Wire")]
    assert len(wires) == 3 and all(c.endswith("on S") for c in wires), out["changes"]
    nets = {_wire_of(d, p)["net"] for d, p in (("X5", "2"), ("X6", "2"), ("X40", "1"))}
    assert len(nets) == 1 and nets != {""}, "one net through the splice"
    ports = db.fetchall("SELECT pin_number FROM pins WHERE instance_id = "
                        "(SELECT id FROM component_instances WHERE designation = 'S1')")
    assert len(ports) == 3, "a port per wire"
    before = {_wire_of(d, p)["wires"][0] for d, p in (("X5", "2"), ("X6", "2"))}
    _edit(lib, "Again", {"op": "reroute_wires", "items": ["S1"]})
    assert {_wire_of(d, p)["wires"][0] for d, p in (("X5", "2"), ("X6", "2"))} == before, "IDs kept"
    assert len({_wire_of(d, p)["net"] for d, p in (("X5", "2"), ("X6", "2"), ("X40", "1"))}) == 1


def test_delete_a_wire_then_connect_in_one_change_set(drawn):
    """§169 item 9a (found in use): the open sheet still had the deleted wire — "No wire_segment with id …"."""
    lib = drawn
    wire = _wire_of("X5", "1")["wires"][0]
    out = _edit(lib, "Redo", {"op": "delete_wire", "wire": wire},
                {"op": "connect", "from_pin": "X5:2", "to_pin": "X6:2"})
    assert out["changes"][1].startswith("Wire W") and _wire_of("X5", "1")["wires"] == []


def test_close_and_in_line_goes_straight(drawn):
    """§169 item 9b (found in use): a splice ~10 mm from a pin, in line with it, got a small loop."""
    from app.database import component_queries as cq
    from app.models.component import Component
    from app.windows.ai_drawing import _exit
    lib = drawn
    cq.create_component(Component(name="SPLICE-T", component_type="splice", attributes={"max_port_count": 4}))
    _edit(lib, "Splice", {"op": "place_item", "component": "SPLICE-T", "sheet": "S", "designation": "S1",
                          "to": {"zone": "D5"}})
    scene = lib["win"]._scene
    pin = next(h for h in scene.pin_hits() if h.pin_number == "2" and _items(lib)["X5"].instance_id == h.instance_id)
    way = _exit(lib["win"], pin)
    dot = _items(lib)["S1"].pos()
    target = (pin.x + way[0] * 13.0, pin.y + way[1] * 13.0)     # its left port then sits 10 mm from the pin
    _edit(lib, "Close", {"op": "move_items", "items": ["S1"], "to": {"dx_mm": target[0] - dot.x(),
                                                                         "dy_mm": target[1] - dot.y()}})
    _edit(lib, "Wire", {"op": "connect", "from_pin": "X5:2", "to_pin": "S1"})
    from app.canvas.items.wire_item import WireItem
    seg = next(w for w in lib["win"]._scene.items() if isinstance(w, WireItem)
               and any(abs(p.x - pin.x) < 1e-6 and abs(p.y - pin.y) < 1e-6 for p in w.segment.points))
    pts = seg.segment.points
    assert len(pts) == 2 and abs(pts[0].y - pts[1].y) < 1e-6, f"straight, not a loop: {pts}"


def test_a_splice_port_turns_with_its_wire(drawn):
    """§169 item 9c (found in use): a re-routed wire kept leaving the splice from where it was first drawn."""
    from app.database import component_queries as cq
    from app.models.component import Component
    lib = drawn
    cq.create_component(Component(name="SPLICE-T", component_type="splice", attributes={"max_port_count": 4}))
    _edit(lib, "Splice", {"op": "place_item", "component": "SPLICE-T", "sheet": "S", "designation": "S1",
                          "to": {"zone": "D4"}},
          {"op": "connect", "from_pin": "X5:2", "to_pin": "S1"})

    def port() -> tuple[float, float]:
        r = db.fetchone("SELECT x_offset_mm, y_offset_mm FROM pins WHERE instance_id = "
                        "(SELECT id FROM component_instances WHERE designation = 'S1')")
        return (round(r["x_offset_mm"], 3), round(r["y_offset_mm"], 3))
    first = port()
    x5 = _body(lib, "X5")
    dot = _items(lib)["S1"].pos()
    _edit(lib, "Below", {"op": "move_items", "items": ["S1"],
                         "to": {"dx_mm": x5.left() - 40 - dot.x(), "dy_mm": x5.center().y() + 2 - dot.y()}})
    assert port() != first and port() == (3.0, 0.0), f"now facing X5 on its right: {first} → {port()}"
    assert _wire_of("X5", "2")["wires"], "the same wire"


def test_label_wires(drawn):
    """§169 item 10 (asked in use: "Add labels to all wires"): one show-only label per wire, none twice."""
    from app.canvas.items.net_label_item import NetLabelItem
    from app.canvas.wire_links import wire_under_label
    lib = drawn
    wire = _wire_of("X5", "1")["wires"][0]
    net = _wire_of("X5", "1")["net"]
    out = _edit(lib, "Labels", {"op": "label_wires", "sheet": "S"})
    assert out["changes"][0].startswith("Labelled ") and wire in out["changes"][0], out["changes"]
    scene = lib["win"]._scene
    labels = [it for it in scene.items() if isinstance(it, NetLabelItem)]
    assert labels and all(it.label_data.net_name == "" for it in labels), "show-only: no net renamed"
    on = {wire_under_label(scene, it.pos().x(), it.pos().y(), horizontal=not it.is_vertical).segment_id
          for it in labels}
    assert len(on) == len(labels), "one label per wire, each on its wire"
    assert _wire_of("X5", "1")["net"] == net
    again = _edit(lib, "Again", {"op": "label_wires", "wires": [wire], "info": False})
    assert again["changes"][0] == "Labelled 0 wires on S (1 had a label already)"


# ── Labels: free spots, columns, move, align, delete (§173) ─────────────────

def _labels_now(lib) -> list:
    from app.canvas.items.net_label_item import NetLabelItem
    return [it for it in lib["win"]._scene.items() if isinstance(it, NetLabelItem)]


def _label_on(lib, wire_id: str):
    from app.canvas.wire_links import wire_under_label
    scene = lib["win"]._scene
    for lab in _labels_now(lib):
        w = wire_under_label(scene, lab.pos().x(), lab.pos().y(), horizontal=not lab.is_vertical)
        if w is not None and scene.wire_name(w) == wire_id:
            return lab
    return None


def _two_wires(lib) -> tuple[str, str]:
    _edit(lib, "Second", {"op": "connect", "from_pin": "X5:2", "to_pin": "X6:2"})
    return _wire_of("X5", "1")["wires"][0], _wire_of("X5", "2")["wires"][0]


def test_labels_go_on_free_spots_and_line_up(drawn):
    """§173 points 3 and 5: clear of the items and their names, and in one column on wires side by side."""
    from app.canvas.items.placement_item import PlacementItem
    lib = drawn
    w1, w2 = _two_wires(lib)
    out = _edit(lib, "Labels", {"op": "label_wires", "wires": [w1, w2]})
    assert out["changes"][0].startswith("Labelled 2 wires on S"), out["changes"]
    a, b = _label_on(lib, w1), _label_on(lib, w2)
    assert a is not None and b is not None, "each on its own wire"
    assert not a.is_vertical and not b.is_vertical, "lying, on the long horizontal legs"
    from app.windows.ai_labels import _item_boxes, _text_box
    boxes = [r for it in lib["win"]._scene.items() if isinstance(it, PlacementItem) for r in _item_boxes(it)]
    for lab in (a, b):
        r = _text_box(lab).adjusted(0.2, 0.2, -0.2, -0.2)
        assert not any(r.intersects(box) for box in boxes), "clear of X5, X6, their names and pin numbers"
    assert not _text_box(a).adjusted(0.2, 0.2, -0.2, -0.2).intersects(_text_box(b))
    assert abs(a.pos().x() - b.pos().x()) < 1e-6, "one column"
    assert a.info_column is not None and a.info_column == b.info_column, "the wire info in one column (§93)"


def test_relabel_and_move_label(drawn):
    from app.database import net_queries as nq
    from app.models.net import NetLabelData
    lib = drawn
    w1, w2 = _two_wires(lib)
    win = lib["win"]
    end = _wire_of("X5", "1")
    pts = next(w.segment.points for w in _wire_items(lib) if lib["win"]._scene.wire_name(w) == w1)
    nq.create_net_label(NetLabelData(sheet_id=win._current_sheet_id, net_name="", x=pts[-1].x - 1.0,
                                     y=pts[-1].y, rotation=0.0))         # by hand, against X6's pins
    win._open_sheet(win._current_sheet_id)
    win._sync_wires()
    by_hand = _label_on(lib, w1)
    x_before = by_hand.pos().x()
    plain = _edit(lib, "Labels", {"op": "label_wires", "wires": [w1, w2]})
    assert "(1 had a label already)" in plain["changes"][0]
    assert abs(_label_on(lib, w1).pos().x() - x_before) < 1e-6, "a label put by hand is not moved"
    moved = _edit(lib, "Again", {"op": "label_wires", "wires": [w1, w2], "relabel": True})
    assert "moved 1 label already there" in moved["changes"][0], moved["changes"]
    assert _label_on(lib, w1).pos().x() < x_before - 5, "moved off X6's pins"
    assert _wire_of("X5", "1") == end, "the wire and net are unchanged"

    put = _edit(lib, "Move", {"op": "move_label", "wire": w1, "leg": 1, "at": 0.5})
    assert put["changes"][0].startswith(f"Moved {w1}'s label to leg 1 on S"), put["changes"]
    lab = _label_on(lib, w1)
    assert lab is not None and abs(lab.pos().y() - pts[0].y) < 1e-6, "still on its wire"
    with pytest.raises(ToolRefusal, match="has 1 label on S"):
        _refused(lib, {"op": "move_label", "wire": w1, "label": 2})
    with pytest.raises(ToolRefusal, match="leg 1 to"):
        _refused(lib, {"op": "move_label", "wire": w1, "leg": 9})


def _refused(lib, change):
    return _edit(lib, "No", change)          # a refusal comes back as ToolRefusal


def _wire_items(lib) -> list:
    from app.canvas.items.wire_item import WireItem
    return [w for w in lib["win"]._scene.items() if isinstance(w, WireItem)]


def test_delete_wire_takes_its_label_and_delete_labels(drawn):
    """§173 points 1 and 2 (E30: W005 and W010 deleted, their labels left showing "?")."""
    from app.database import net_queries as nq
    from app.models.net import NetLabelData
    lib = drawn
    win = lib["win"]
    w1, w2 = _two_wires(lib)
    _edit(lib, "Labels", {"op": "label_wires", "wires": [w1, w2]})
    out = _edit(lib, "Gone", {"op": "delete_wire", "wire": w2})
    assert out["changes"][0] == f"Deleted wire {w2} and its label", out["changes"]
    assert _label_on(lib, w2) is None and _label_on(lib, w1) is not None
    n = len(_labels_now(lib))
    lib["win"].undo_steps(1)
    assert len(_labels_now(lib)) == n + 1 and _label_on(lib, w2) is not None, "undo brings both back"

    nq.create_net_label(NetLabelData(sheet_id=win._current_sheet_id, net_name="", x=20.0, y=250.0))
    win._open_sheet(win._current_sheet_id)
    gone = _edit(lib, "Tidy", {"op": "delete_labels", "sheet": "S", "orphaned": True})
    assert gone["changes"][0] == "Deleted 1 label on S (on no wire)", gone["changes"]
    assert len(_labels_now(lib)) == n + 1
    named = _edit(lib, "Off", {"op": "delete_labels", "sheet": "S", "wires": [w1]})
    assert named["changes"][0] == f"Deleted 1 label on S (on {w1})"
    assert _label_on(lib, w1) is None and _label_on(lib, w2) is not None
    assert _wire_of("X5", "1")["wires"] == [w1], "the wire stays"


def test_align_labels(drawn):
    from app.database import net_queries as nq
    from app.models.net import NetLabelData
    lib = drawn
    win = lib["win"]
    w1, w2 = _two_wires(lib)
    from app.windows.ai_labels import _legs
    pts = {lib["win"]._scene.wire_name(w): list(w.segment.points) for w in _wire_items(lib)}
    for wid, at in ((w1, 0.3), (w2, 0.6)):
        a, b, _v, _s = max((lg for lg in _legs(pts[wid]) if not lg[2]), key=lambda lg: abs(lg[1].x - lg[0].x))
        nq.create_net_label(NetLabelData(sheet_id=win._current_sheet_id, net_name="",
                                         x=round(a.x + (b.x - a.x) * at), y=a.y))
    win._open_sheet(win._current_sheet_id)
    win._sync_wires()
    ref_x = _label_on(lib, w1).pos().x()
    out = _edit(lib, "Line", {"op": "align_labels", "wires": [w2], "to": w1})
    assert out["changes"][0].startswith("Lined up 1 label on S"), out["changes"]
    assert abs(_label_on(lib, w2).pos().x() - ref_x) < 1e-6
