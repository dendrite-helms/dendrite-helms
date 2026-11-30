# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Phase 11n part 1 (design log §176): test points on device pins (a device pin
holds wires or a test contact — on a wired pin the contact is inserted and
the wires move onto it), Claude Code turning items, labels found as the sheet
sees them when a wire is deleted (14c), the label named in an overlap
refusal (14d), NOT_IN_HARNESS without a device's own connectors (14e), and
"no harness" (12a).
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
from app.ai_access.tools import ToolRefusal
from app.database import component_queries as cq
from app.database import contacts as tc
from app.database.connection import db
from app.models.component import Component, ComponentPin
from app.models.net import Point
from test_ai_access import _pin, _wire, drawn  # noqa: F401  (fixture)
from test_device_parts import _items, _place, lib, qapp  # noqa: F401  (fixtures)
from test_test_contacts import _contact_part, _place_set


def _resistor() -> int:
    return cq.create_component(Component(name="RES-1K", component_type="device", attributes={"value": "1 kΩ"},
                                         pins=[ComponentPin(pin_number="1"), ComponentPin(pin_number="2")]))


def _iid(desig: str) -> int:
    return db.fetchone("SELECT id FROM component_instances WHERE designation = ?", (desig,))["id"]


def _wire_of(desig: str, pin: str) -> list[str]:
    return next(p for p in tools.get_item(desig)["pins"] if p["pin"] == pin).get("wires", [])


def _net_of(desig: str, pin: str) -> str:
    return next(p for p in tools.get_item(desig)["pins"] if p["pin"] == pin)["net"]


# ── Test points on device pins ──────────────────────────────────────────────

def test_claude_code_puts_a_contact_on_a_free_device_pin(drawn):
    lib = drawn
    _place(lib, _resistor(), "R1", 120, 200)
    _place_set(lib, _contact_part(), "TP1", 1, 220, 220)
    out = lib["win"].ai_edit("TP on R1", [{"op": "put_contact", "contact": "TP1.1", "pin": "R1:1"}])
    assert out["changes"][0].startswith("TP1.1 put on R1:1 on S"), out
    assert tc.where_on(_iid("TP1.1")) == "R1:1"
    assert _items(lib)["TP1.1"].contact_on == "R1:1"
    _wire(lib, ("TP1.1", "1"), ("X5", "2"))
    assert _net_of("R1", "1") and _net_of("R1", "1") == _net_of("X5", "2"), "one net, through the contact"


def test_a_contact_on_a_wired_device_pin_takes_its_wire(drawn):
    lib = drawn
    _place(lib, _resistor(), "R1", 120, 200)
    _wire(lib, ("R1", "1"), ("X5", "2"))
    (wire,) = _wire_of("R1", "1")
    net = _net_of("R1", "1")
    conn = db.fetchone("SELECT id FROM wire_connections WHERE wire_number IS NOT NULL ORDER BY id DESC LIMIT 1")["id"]
    _place_set(lib, _contact_part(), "TP1", 1, 220, 240)
    out = lib["win"].ai_edit("Insert", [{"op": "put_contact", "contact": "TP1.1", "pin": "R1:1"}])
    assert f"{wire} moved onto TP1.1" in out["changes"][0], out
    assert _wire_of("R1", "1") == [], "a device pin holds wires or a test contact, never both"
    assert _wire_of("TP1.1", "1") == [wire], "the same wire, now from the contact"
    assert db.fetchone("SELECT 1 FROM wire_connections WHERE id = ?", (conn,)), "its record (ID, type …) kept"
    assert _net_of("R1", "1") == net == _net_of("X5", "2"), "the same net"
    lib["win"].undo_steps(1)
    assert _wire_of("R1", "1") == [wire] and tc.where_on(_iid("TP1.1")) == "", "one undo step"


def test_no_new_wire_to_a_pin_with_a_test_point(drawn):
    from app.canvas.wire_links import new_wire_refusal
    lib = drawn
    _place(lib, _resistor(), "R1", 120, 200)
    _place_set(lib, _contact_part(), "TP1", 1, 220, 240)
    lib["win"].ai_edit("TP", [{"op": "put_contact", "contact": "TP1.1", "pin": "R1:1"}])
    p, q = _pin(lib, "R1", "1"), _pin(lib, "X5", "2")
    msg = new_wire_refusal(lib["win"]._scene, [Point(q.x, q.y), Point(p.x, q.y), Point(p.x, p.y)], True)
    assert msg.startswith("Not drawn there: R1:1 has a test contact (TP1.1)") and "Draw the wire to TP1.1" in msg
    r2 = _pin(lib, "R1", "2")
    assert new_wire_refusal(lib["win"]._scene, [Point(q.x, q.y), Point(r2.x, q.y), Point(r2.x, r2.y)], True) == ""


def test_dragging_snaps_a_contact_onto_a_device_pin(drawn):
    lib = drawn
    _place(lib, _resistor(), "R1", 120, 200)
    _place_set(lib, _contact_part(), "TP1", 1, 220, 240)
    items = _items(lib)
    c, r1 = items["TP1.1"], items["R1"]
    face, d, _g = r1.contact_faces()["1"]
    while c.contact_tip()[1].x() * d.x() + c.contact_tip()[1].y() * d.y() > -0.7:
        c.rotate_clockwise()
    tip, _w = c.contact_tip()
    snapped = c._snap_contact(c.pos() + (face - tip) + QPointF(1.0, -0.8))
    assert c.contact_on == "R1:1"
    got = c.contact_tip(snapped)[0]
    assert abs(got.x() - face.x()) < 1e-6 and abs(got.y() - face.y()) < 1e-6


def test_a_contact_on_a_device_with_its_own_cable_pin_is_refused(drawn):
    lib = drawn
    _place_set(lib, _contact_part(), "TP1", 1, 220, 240)
    with pytest.raises(ToolRefusal, match="the device's own cable conductor"):
        lib["win"].ai_edit("TP", [{"op": "put_contact", "contact": "TP1.1", "pin": "A1:3"}])


# ── Turning (14b) ───────────────────────────────────────────────────────────

def test_claude_code_turns_items(drawn):
    lib = drawn
    _resistor()
    out = lib["win"].ai_edit("R", [{"op": "place_item", "component": "RES-1K", "sheet": "S", "designation": "R1",
                                    "to": {"zone": "E2"}, "rotate": 90}])
    assert "turned 90°" in out["changes"][0], out
    pl = _items(lib)["R1"].placement_data
    assert pl.rotation == 90.0
    out = lib["win"].ai_edit("Turn", [{"op": "move_items", "items": ["R1"], "rotate": 180, "mirror": True}])
    assert out["changes"][0].startswith("R1 turned 180°, mirrored on S"), out
    pl = _items(lib)["R1"].placement_data
    assert (pl.rotation, pl.mirror_x) == (180.0, True)
    with pytest.raises(ToolRefusal, match="rotate: 0, 90, 180 or 270"):
        lib["win"].ai_edit("Bad", [{"op": "move_items", "items": ["R1"], "rotate": 45}])
    from app.database.op_base import OperationRefused
    from app.windows import ai_layout
    with pytest.raises(OperationRefused, match="A1-X1 is a built-in connector: it turns with its device"):
        ai_layout.turn(lib["win"], _iid("A1-X1"), 90, None)
    out = lib["win"].ai_edit("Turn A1", [{"op": "move_items", "items": ["A1-X1"], "rotate": 90}])
    assert out["changes"][0].startswith("A1 turned 90°"), "named by its built-in connector: the device turns"


# ── Labels (14c, 14d) ───────────────────────────────────────────────────────

def test_a_horizontal_label_on_a_vertical_leg_goes_with_its_wire(drawn):
    from app.database import net_queries as nq
    from app.models.net import NetLabelData
    lib = drawn
    seg = db.fetchone("SELECT id, points_json FROM wire_segments ORDER BY id LIMIT 1")
    import json
    pts = json.loads(seg["points_json"])
    leg = next(((a, b) for a, b in zip(pts, pts[1:]) if abs(a[0] - b[0]) < 1e-6 and abs(a[1] - b[1]) > 1), None)
    if leg is None:                                    # make the wire's middle leg vertical
        a, b = pts[0], pts[-1]
        mid = (a[0] + b[0]) / 2
        pts = [a, [mid, a[1]], [mid, a[1] + 20], [b[0], a[1] + 20], b]
        nq.update_wire_segment_points(seg["id"], [Point(x, y) for x, y in pts])
        leg = ([mid, a[1]], [mid, a[1] + 20])
    x, y = leg[0][0], (leg[0][1] + leg[1][1]) / 2
    lid = nq.create_net_label(NetLabelData(sheet_id=lib["sheet"], net_name="", x=x, y=y, rotation=0.0))
    assert lid in nq.labels_only_on([seg["id"]]), "horizontal label on a vertical leg: the sheet shows it there"


def test_the_overlap_refusal_names_the_label(drawn):
    from app.database import net_queries as nq
    from app.models.net import NetLabelData
    lib = drawn
    _resistor()
    nq.create_net_label(NetLabelData(sheet_id=lib["sheet"], net_name="", x=150.0, y=150.0, rotation=0.0))
    lib["win"]._open_sheet(lib["sheet"])
    with pytest.raises(ToolRefusal) as refused:
        lib["win"].ai_edit("R", [{"op": "place_item", "component": "RES-1K", "sheet": "S", "designation": "R1",
                                  "to": {"x_mm": 146, "y_mm": 146}}])
    assert "a net label on no wire (zone" in str(refused.value) and "orphaned: true" in str(refused.value)


# ── NOT_IN_HARNESS (14e), no harness (12a) ──────────────────────────────────

def test_no_harness_warning_skips_a_devices_own_connectors(drawn):
    from app.database.net_queries import run_basic_drc
    lib = drawn
    _place(lib, lib["plug"], "X9", 330, 200)               # an ordinary connector in no harness
    found = [v.message for v in run_basic_drc(lib["sheet"]) if v.rule == "NOT_IN_HARNESS"]
    assert found and "X9" in found[0]
    assert not any(n in found[0] for n in ("A1-X1", "A1-X2", "A1-X3")), "a device's connectors belong to it"


def test_claude_code_takes_items_out_of_a_harness(drawn):
    lib = drawn
    out = lib["win"].ai_edit("Out", [{"op": "assign_items", "items": ["X5", "X6"], "harness": "none",
                                      "confirm": True}])
    assert out["changes"][0].startswith("X5, X6 → no harness"), out
    assert db.fetchone("SELECT harness_id FROM component_instances WHERE id = ?", (_iid("X5"),))["harness_id"] is None
    from PySide6.QtWidgets import QMenu
    panel = lib["win"]._device_tree_panel
    lib["win"].undo_steps(1)
    menu = QMenu()
    moves = panel._move_menu(menu, [_iid("X5")])
    assert None in moves.values(), "Move to Harness ▸ (no harness)"
    assert [a.text() for a in moves if moves[a] is None] == ["(no harness)"]


# ── Where a click hits (found in the hand test, 2026-11-23) ─────────────────

def test_a_test_contact_is_hit_only_on_its_drawing_and_texts(drawn):
    lib = drawn
    _place_set(lib, _contact_part(), "TP1", 1, 220, 240)
    c = _items(lib)["TP1.1"]
    shape = c.shape()
    body = c._body_rect
    assert shape.contains(body.center()), "the lead"
    desig = next(t for t in c._texts() if t.key == "designation")
    assert shape.contains(c._measured(desig).center()), "its designation"
    band_end = QPointF(desig.rect.left() + 0.5, desig.rect.center().y())
    assert desig.rect.contains(band_end) and not shape.contains(band_end), \
        "the empty end of the text band no longer grabs it"
    assert not shape.contains(QPointF(body.left() - 10.0, body.center().y() + 3.0))


def test_a_free_test_contact_moves_like_a_connector(drawn):
    """Found in the hand test (§176): grips covered a test contact and its wire end could be dragged along it."""
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QTransform
    from PySide6.QtTest import QTest
    lib = drawn
    _place_set(lib, _contact_part(), "TP1", 1, 220, 240)
    _wire(lib, ("TP1.1", "1"), ("X5", "2"))
    c = _items(lib)["TP1.1"]
    c.setSelected(True)
    for local in [c._body_rect.center(), c._body_rect.topLeft(), c._body_rect.bottomRight()] + \
            [QPointF(pp.x, pp.y) for pp in c.pin_points()]:
        assert c._grip_at(local) is None and c._pin_at(local) is None, "no resize grips, no pin to drag"
    assert c.box_exits(), "its wire still leaves its end outward"
    win = lib["win"]
    view = win._canvas
    view.resize(1000, 700)
    view.show()
    view.setTransform(QTransform.fromScale(6, 6))
    view.centerOn(c.sceneBoundingRect().center())
    end = c.mapToScene(QPointF(c.pin_points()[0].x, c.pin_points()[0].y))
    grab = c.mapToScene(c._body_rect.center())
    start = view.mapFromScene(grab)
    vp = view.viewport()
    QTest.mousePress(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, start)
    for k in range(1, 9):
        QTest.mouseMove(vp, view.mapFromScene(grab + QPointF(-2.0 * k, -1.5 * k)))
    QTest.mouseRelease(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                       view.mapFromScene(grab + QPointF(-16.0, -12.0)))
    c = _items(lib)["TP1.1"]
    moved = c.mapToScene(QPointF(c.pin_points()[0].x, c.pin_points()[0].y))
    assert moved.x() < end.x() - 10 and moved.y() < end.y() - 8, "moved both ways, as dragged"
    assert c._body_rect.width() == pytest.approx(6.0, abs=0.01), "not resized"
    import json
    ends = [xy for w in db.fetchall("SELECT points_json FROM wire_segments")
            for xy in (json.loads(w["points_json"])[0], json.loads(w["points_json"])[-1])]
    assert any(abs(x - moved.x()) < 0.05 and abs(y - moved.y()) < 0.05 for x, y in ends), "its wire followed"
