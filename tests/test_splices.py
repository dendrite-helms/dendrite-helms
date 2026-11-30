# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Phase 6b — splices. Logical side: dynamic ports (a port per wire drawn onto
the splice, removed with the wire), all ports one net, no terminal checks on
ports, BOM classification and splice DRC. Harness side: splices on
segments, sub-segments, enforced / warned lengths, routing through splices.
Driven through the real MainWindow / SheetScene, headless.
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest
from PySide6.QtCore import QPointF

from app.canvas.items.placement_item import PlacementItem
from app.canvas.sheet_scene import SceneMode
from app.database import component_queries as cq
from app.database import instance_queries as iq
from app.database import splice_queries as spq
from app.database import wire_type_queries as wtq
from app.database.connection import db
from app.models.component import Component
from app.models.instance import HarnessData
from app.models.net import Point
from app.models.project import project

from test_wire_pin_links import _connector, _pin, _place, qapp  # noqa: F401


def _component(name, ctype, **attrs) -> int:
    return cq.create_component(Component(
        id=None, name=name, component_type=ctype, sub_type=None, manufacturer="",
        part_number=name, description="", attributes=attrs, pins=[], symbols=[]))


@pytest.fixture
def win(qapp, tmp_path):
    from app.windows.main_window import MainWindow
    project.new_project(tmp_path / "splice.dhelms", "Splice")
    logical = project.create_sheet("Logic", "logical", "A3", 420, 297)
    h = iq.create_harness(HarnessData(name="Engine Harness"))
    comp, pins = _connector("DT06-3S", 3)
    x1 = _place(comp, "X1", logical, 20.0, 40.0)
    x2 = _place(comp, "X2", logical, 200.0, 40.0)
    x3 = _place(comp, "X3", logical, 200.0, 120.0)
    sp_comp = _component("SPLICE-T", "splice", max_total_cross_section_mm2=4.0, max_port_count=3)
    sp1 = _place(sp_comp, "SP1", logical, 100.0, 80.0)
    for inst in (x1, x2, x3):
        i = iq.get_instance(inst)
        i.harness_id = h
        iq.update_instance(i)
    w = MainWindow()
    w._on_project_opened()
    w._open_sheet(logical)
    w.ids = {"logical": logical, "H": h, "pins": pins, "X1": x1, "X2": x2, "X3": x3,
             "SP1": sp1, "sp_comp": sp_comp}
    yield w
    if project.is_open:
        project.close_project()
    w.close()


def _splice_item(win) -> PlacementItem:
    return next(it for it in win._scene.items()
                if isinstance(it, PlacementItem) and it.instance_id == win.ids["SP1"])


def _draw_with_tool(win, a: Point, b: QPointF) -> None:
    """Real wire tool: click on a pin, then near the splice dot."""
    scene = win._scene
    scene.set_mode(SceneMode.WIRE)
    tool = scene._wire_tool
    tool.on_mouse_press(QPointF(a.x, a.y), scene.snap_grid_mm)
    pts = tool.on_mouse_press(b, scene.snap_grid_mm)
    assert pts, "clicking near the splice ends the wire there"
    scene.wire_drawn.emit(pts)
    scene.set_mode(SceneMode.SELECT)


def _wire_to_splice(win, inst, pin_index, approach: QPointF):
    _draw_with_tool(win, _pin(win, win.ids[inst], win.ids["pins"][pin_index]), approach)


def test_each_wire_gets_its_own_port_and_one_net(win):
    sp = _splice_item(win)
    assert sp.pin_points() == [] and len(sp.free_slots()) == 8
    _wire_to_splice(win, "X1", 0, QPointF(98.0, 80.0))     # from the left
    _wire_to_splice(win, "X2", 0, QPointF(102.0, 80.0))    # from the right
    _wire_to_splice(win, "X3", 0, QPointF(100.5, 82.0))    # from below
    ports = spq.get_ports(win.ids["SP1"])
    assert [p.pin_number for p in ports] == ["1", "2", "3"]
    assert {(p.x_offset_mm, p.y_offset_mm) for p in ports} == {(-3.0, 0.0), (3.0, 0.0), (0.0, 3.0)}
    assert len(sp.pin_points()) == 3
    conns = db.fetchall("SELECT * FROM wire_connections")
    assert len(conns) == 3 and len({c["net_id"] for c in conns}) == 1, "one net through the splice"
    assert all(c["to_instance_id"] == win.ids["SP1"] for c in conns)


def _three_wires(win):
    _wire_to_splice(win, "X1", 0, QPointF(98.0, 80.0))
    _wire_to_splice(win, "X2", 0, QPointF(102.0, 80.0))
    _wire_to_splice(win, "X3", 0, QPointF(100.5, 82.0))
    return {r["from_instance_id"]: r["id"] for r in db.fetchall("SELECT * FROM wire_connections")}


def test_deleting_a_wire_removes_its_port(win):
    conns = _three_wires(win)
    seg = db.fetchone("SELECT id FROM wire_segments WHERE connection_id = ?", (conns[win.ids["X2"]],))["id"]
    win._delete_annotations([seg], [], [])
    assert [p.pin_number for p in spq.get_ports(win.ids["SP1"])] == ["1", "3"]
    assert len(_splice_item(win).pin_points()) == 2
    # The next wire takes the free number and a free slot.
    _wire_to_splice(win, "X2", 1, QPointF(102.0, 79.0))
    assert [p.pin_number for p in spq.get_ports(win.ids["SP1"])] == ["1", "2", "3"]


def test_ports_follow_the_splice_and_reload(win):
    _three_wires(win)
    sp = _splice_item(win)
    sp.setPos(QPointF(110.0, 90.0))
    win._on_placement_moved(sp.placement_id, 110.0, 90.0)
    ends = {(round(s.segment.points[-1].x, 3), round(s.segment.points[-1].y, 3))
            for s in win._scene.items() if hasattr(s, "segment_id")}
    assert {(107.0, 90.0), (113.0, 90.0), (110.0, 93.0)} <= ends
    win._open_sheet(win.ids["logical"])                 # reload from the database
    assert len(_splice_item(win).pin_points()) == 3
    assert len(spq.get_ports(win.ids["SP1"])) == 3, "reload keeps every port"


def test_no_terminal_warning_at_a_splice_port(win):
    conns = _three_wires(win)
    wt = _component("WIRE-1.0", "wire", cross_section_mm2=1.0)
    conn = wtq.set_wire_type(conns[win.ids["X1"]], wt)
    msgs = wtq.get_connection_violations(conn)
    assert not any("to pin" in m for m in msgs), msgs   # the splice end
    assert any("from pin has no Terminal Group" in m for m in msgs)   # the connector end still checked


def test_bom_classification_and_rating(win):
    conns = _three_wires(win)
    info = spq.splice_info(win.ids["SP1"])
    assert info.ports == 3 and info.classification == spq.CLASS_UNKNOWN and info.untyped == 3
    from app.database.net_queries import run_basic_drc
    assert "SPLICE_BOM" in {v.rule for v in run_basic_drc(win.ids["logical"])}
    small = _component("WIRE-1.5", "wire", cross_section_mm2=1.5)
    for cid in conns.values():
        wtq.set_wire_type(cid, small)
    info = spq.splice_info(win.ids["SP1"])
    assert (info.total_mm2, info.classification) == (4.5, spq.CLASS_CONSUMABLE)
    assert info.text == "4.5 mm² — Consumable"
    assert info.over_rating, "rated 4.0 mm²"
    db.set_project_setting("splice_bom_threshold_mm2", 4.0)
    assert spq.splice_info(win.ids["SP1"]).classification == spq.CLASS_BOM   # 4.5 > 4.0
    db.set_project_setting("splice_bom_threshold_mm2", 4.5)
    assert spq.splice_info(win.ids["SP1"]).classification == spq.CLASS_CONSUMABLE  # not strictly greater
    rules = {v.rule: v.severity for v in run_basic_drc(win.ids["logical"])}
    assert rules.get("SPLICE_RATING") == "error" and "SPLICE_BOM" not in rules
    _wire_to_splice(win, "X1", 1, QPointF(100.0, 77.5))     # a 4th wire (from above, clear of W001): rated for 3
    assert run_basic_drc(win.ids["logical"]) and any(
        v.rule == "SPLICE_PORTS" for v in run_basic_drc(win.ids["logical"]))


# ── Harness side: splices on segments ─────────────────────────────────────────

from app.database import harness_queries as hq  # noqa: E402


def _harness(win, with_lengths=True):
    """
    Logical: X1:1, X2:1, X3:1 each wired to SP1.
    Harness: X1 —S1 600— BP1 —S2 400— X2,  BP1 —S3 300— X3.
    """
    conns = _three_wires(win)
    hs = project.create_sheet("Engine Harness", "harness", "A3", 420, 297, harness_id=win.ids["H"])
    n1 = hq.add_connector_node(hs, win.ids["X1"], 20, 50)
    n2 = hq.add_connector_node(hs, win.ids["X2"], 220, 50)
    n3 = hq.add_connector_node(hs, win.ids["X3"], 140, 150)
    bp = hq.add_breakout(hs, 140, 50)
    s1, s2, s3 = hq.add_segment(n1.id, bp.id), hq.add_segment(bp.id, n2.id), hq.add_segment(bp.id, n3.id)
    if with_lengths:
        for seg, v in ((s1, 600), (s2, 400), (s3, 300)):
            hq.set_segment_length(seg.id, v)
    return {"hs": hs, "n1": n1, "n2": n2, "n3": n3, "bp": bp, "s1": s1, "s2": s2, "s3": s3,
            "conns": conns}


def _segs(hs) -> dict[str, float | None]:
    return {s.label: s.length_mm for s in hq.get_segments(hs)}


def _leaf_labels(hs) -> list[str]:
    return sorted(s.label for s in hq.get_leaf_segments(hs))


def test_splice_splits_segment_and_wires_route_through_it(win):
    t = _harness(win)
    sp = hq.add_splice(t["hs"], win.ids["SP1"], t["s1"].id, distance_mm=250)
    assert sp.node_type == "splice" and abs(sp.position - 250 / 600) < 1e-9
    assert (sp.x, sp.y) == pytest.approx((20 + 120 * 250 / 600, 50))
    assert _segs(t["hs"]) == {"S1": 600, "S2": 400, "S3": 300, "S1a": 250, "S1b": 350}
    assert _leaf_labels(t["hs"]) == ["S1a", "S1b", "S2", "S3"]
    assert iq.get_instance(win.ids["SP1"]).harness_id == win.ids["H"], "joins the harness"
    routes = hq.compute_routes(win.ids["H"])
    c = t["conns"]
    assert routes[c[win.ids["X1"]]].length_mm == 250            # X1 → SP1: S1a
    assert routes[c[win.ids["X2"]]].length_mm == 350 + 400      # X2 → SP1: S2 + S1b
    assert routes[c[win.ids["X3"]]].length_mm == 350 + 300      # X3 → SP1: S3 + S1b


def test_enforced_lengths_keep_parts_adding_up(win):
    t = _harness(win)
    hq.add_splice(t["hs"], win.ids["SP1"], t["s1"].id, distance_mm=250)
    ids = {s.label: s.id for s in hq.get_segments(t["hs"])}
    hq.set_segment_length(ids["S1a"], 300)
    assert _segs(t["hs"])["S1b"] == 300
    hq.set_segment_length(ids["S1b"], 500)
    assert _segs(t["hs"])["S1a"] == 100
    with pytest.raises(hq.HarnessError, match="at most 600"):
        hq.set_segment_length(ids["S1a"], 600)
    assert _segs(t["hs"])["S1a"] == 100, "refused as a whole"
    # The whole segment: the splice keeps its distance from X1.
    hq.set_segment_length(ids["S1"], 800)
    assert (_segs(t["hs"])["S1a"], _segs(t["hs"])["S1b"]) == (100, 700)
    node = next(n for n in hq.get_nodes(t["hs"]) if n.node_type == "splice")
    assert node.position == pytest.approx(100 / 800)


def test_nested_splices_and_labels(win):
    t = _harness(win)
    sp_comp = win.ids["sp_comp"]
    sp2 = _place(sp_comp, "SP2", win.ids["logical"], 300.0, 200.0)
    hq.add_splice(t["hs"], win.ids["SP1"], t["s1"].id, distance_mm=300)      # S1a 300, S1b 300
    s1b = next(s for s in hq.get_segments(t["hs"]) if s.label == "S1b")
    hq.add_splice(t["hs"], sp2, s1b.id, distance_mm=100)                      # S1b-1 100, S1b-2 200
    assert _leaf_labels(t["hs"]) == ["S1a", "S1b-1", "S1b-2", "S2", "S3"]
    ids = {s.label: s.id for s in hq.get_segments(t["hs"])}
    # Lengthening S1a moves SP1 towards BP1: S1b shrinks, and the part of it
    # next to SP1 (S1b-1) takes the change — SP2 stays where it is.
    hq.set_segment_length(ids["S1a"], 350)
    segs = _segs(t["hs"])
    assert (segs["S1b"], segs["S1b-1"], segs["S1b-2"]) == (250, 50, 200)
    with pytest.raises(hq.HarnessError):
        hq.set_segment_length(ids["S1a"], 450)   # S1b-1 would be -50
    # Removing SP1 merges S1a + S1b-1; SP2 stays, parts relabelled.
    sp1_node = next(n for n in hq.get_nodes(t["hs"]) if n.instance_id == win.ids["SP1"])
    hq.delete_node(sp1_node.id)
    assert _segs(t["hs"]) == {"S1": 600, "S2": 400, "S3": 300, "S1a": 400, "S1b": 200}
    sp2_node = next(n for n in hq.get_nodes(t["hs"]) if n.instance_id == sp2)
    assert sp2_node.position == pytest.approx(400 / 600)
    hq.delete_node(sp2_node.id)
    assert _segs(t["hs"]) == {"S1": 600, "S2": 400, "S3": 300}
    assert iq.get_instance(win.ids["SP1"]).harness_id == win.ids["H"], "stays in the harness"


def test_warn_mode_types_freely_and_drc_warns(win):
    t = _harness(win)
    hq.add_splice(t["hs"], win.ids["SP1"], t["s1"].id, distance_mm=250)
    db.set_project_setting("subsegment_lengths", "warn")
    ids = {s.label: s.id for s in hq.get_segments(t["hs"])}
    hq.set_segment_length(ids["S1a"], 100)
    assert _segs(t["hs"])["S1b"] == 350
    msgs = [v.message for v in hq.harness_drc(t["hs"]) if v.rule == "SUBSEG_SUM"]
    assert msgs == ["S1a + S1b = 450 mm, but S1 is 600 mm."]
    # Back to enforce: nothing changes silently, DRC still warns until edited.
    db.set_project_setting("subsegment_lengths", "enforce")
    assert any(v.rule == "SUBSEG_SUM" for v in hq.harness_drc(t["hs"]))
    hq.set_segment_length(ids["S1a"], 100)
    assert _segs(t["hs"])["S1b"] == 500
    assert not any(v.rule == "SUBSEG_SUM" for v in hq.harness_drc(t["hs"]))


def test_unset_parent_gets_the_sum(win):
    t = _harness(win, with_lengths=False)
    hq.add_splice(t["hs"], win.ids["SP1"], t["s1"].id, fraction=0.25)
    sp = next(n for n in hq.get_nodes(t["hs"]) if n.node_type == "splice")
    assert sp.position == pytest.approx(0.25) and (sp.x, sp.y) == pytest.approx((50, 50))
    ids = {s.label: s.id for s in hq.get_segments(t["hs"])}
    hq.set_segment_length(ids["S1a"], 200)
    assert _segs(t["hs"])["S1"] is None
    hq.set_segment_length(ids["S1b"], 300)
    assert _segs(t["hs"])["S1"] == 500
    assert hq.get_node(sp.id).position == pytest.approx(200 / 500)
    with pytest.raises(hq.HarnessError, match="no length yet"):
        hq.add_splice(t["hs"], _place(win.ids["sp_comp"], "SP3", win.ids["logical"], 10, 10),
                      t["s2"].id, distance_mm=50)


def test_splice_rules_on_the_harness_sheet(win):
    t = _harness(win)
    hq.add_splice(t["hs"], win.ids["SP1"], t["s1"].id, distance_mm=250)
    ids = {s.label: s.id for s in hq.get_segments(t["hs"])}
    with pytest.raises(hq.HarnessError, match="split by a splice"):
        hq.split_segment(ids["S1a"], 30, 50)
    with pytest.raises(hq.HarnessError, match="remove its splice"):
        hq.delete_segment(ids["S1b"])
    sp_node = next(n for n in hq.get_nodes(t["hs"]) if n.node_type == "splice")
    with pytest.raises(hq.HarnessError, match="does not branch"):
        hq.add_segment(sp_node.id, t["n3"].id)
    # Removing X1 takes S1 with its parts and SP1 off the sheet.
    hq.delete_node(t["n1"].id)
    assert _leaf_labels(t["hs"]) == ["S2", "S3"]
    assert not any(n.node_type == "splice" for n in hq.get_nodes(t["hs"]))
    rules = {v.rule for v in hq.harness_drc(t["hs"])}
    assert {"HARNESS_SPLICE", "HARNESS_CONN"} <= rules


# ── Harness side through the window ───────────────────────────────────────────

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QKeyEvent, QTransform  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QInputDialog  # noqa: E402

from app.canvas.items.harness_items import HarnessNodeItem, HarnessSegmentItem  # noqa: E402


def _click(win, pt: QPointF, double=False):
    view = win._canvas
    view.resize(1000, 800)
    view.show()
    view.setTransform(QTransform.fromScale(8, 8))
    view.centerOn(pt)
    (QTest.mouseDClick if double else QTest.mouseClick)(
        view.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, view.mapFromScene(pt))


def _key(win, key):
    win._scene.keyPressEvent(QKeyEvent(QKeyEvent.Type.KeyPress, key, Qt.KeyboardModifier.NoModifier))


def _pick_first(monkeypatch):
    monkeypatch.setattr(QInputDialog, "getItem", staticmethod(lambda _p, _t, _l, items, *a: (items[0], True)))


def _answer_position(monkeypatch, distance, from_end=True):
    from app.windows.dialogs.segment_length_dialog import SplicePositionDialog

    def fake(dlg):
        dlg._distance.setValue(distance)
        dlg.set_from_end(from_end)
        dlg._accept()
        return dlg.result()
    monkeypatch.setattr(SplicePositionDialog, "exec", fake)


def test_place_splice_with_the_tool(win, monkeypatch):
    t = _harness(win)                                   # S1: X1 (20,50) → BP1 (140,50), 600 mm
    win._open_sheet(t["hs"])
    _pick_first(monkeypatch)
    _answer_position(monkeypatch, 200, from_end=False)  # 200 mm from BP1
    _key(win, Qt.Key.Key_X)
    assert win._scene.mode == SceneMode.SPLICE
    _click(win, QPointF(60, 50))                        # on S1
    assert win._scene.mode == SceneMode.SELECT
    assert _segs(t["hs"])["S1a"] == 400 and _segs(t["hs"])["S1b"] == 200
    ed = win._harness_editor
    drawn = sorted(it.segment.label for it in ed.segments.values())
    assert drawn == ["S1a", "S1b", "S2", "S3"], "the split S1 is drawn as its parts"
    sp = ed.node_for_instance(win.ids["SP1"])
    assert sp.is_splice and not (sp.flags() & sp.GraphicsItemFlag.ItemIsMovable)
    assert sp.pos().x() == pytest.approx(20 + 120 * 400 / 600)
    assert "3 ports" in sp.toolTip()


def test_splice_follows_when_segment_end_moves(win, monkeypatch):
    t = _harness(win)
    hq.add_splice(t["hs"], win.ids["SP1"], t["s1"].id, distance_mm=300)   # halfway
    win._open_sheet(t["hs"])
    ed = win._harness_editor
    x1 = ed.nodes[t["n1"].id]
    x1.setPos(QPointF(20, 90))                         # drag X1 down
    sp = ed.node_for_instance(win.ids["SP1"])
    assert (sp.pos().x(), sp.pos().y()) == pytest.approx((80, 70)), "stays halfway along S1"
    s1a = next(it for it in ed.segments.values() if it.segment.label == "S1a")
    assert s1a.line.p2() == sp.pos()
    x1.move_finished.emit(t["n1"].id, 20.0, 90.0)
    stored = hq.get_node(sp.node_id)
    assert (stored.x, stored.y) == pytest.approx((80, 70))


def test_sub_segment_length_through_the_dialog(win, monkeypatch):
    from app.windows.dialogs.segment_length_dialog import SegmentLengthDialog
    t = _harness(win)
    hq.add_splice(t["hs"], win.ids["SP1"], t["s1"].id, distance_mm=250)
    win._open_sheet(t["hs"])
    seen = []

    def fake(dlg):
        seen.append(dlg)
        dlg._length.setText("100")
        dlg._accept()
        return dlg.result()
    monkeypatch.setattr(SegmentLengthDialog, "exec", fake)
    _click(win, QPointF(45, 50), double=True)          # on S1a (X1..SP1 = 20..70)
    assert _segs(t["hs"])["S1a"] == 100 and _segs(t["hs"])["S1b"] == 500
    texts = [w.text() for w in seen[0].findChildren(type(seen[0]._error))]
    assert any("Sub-segment of S1 (600 mm): the other sub-segment is adjusted" in tx for tx in texts)
    sp = win._harness_editor.node_for_instance(win.ids["SP1"])
    assert sp.pos().x() == pytest.approx(20 + 120 * 100 / 600), "the splice moved with the length"


def test_delete_key_on_splice_merges_back(win):
    t = _harness(win)
    hq.add_splice(t["hs"], win.ids["SP1"], t["s1"].id, distance_mm=250)
    win._open_sheet(t["hs"])
    sp = win._harness_editor.node_for_instance(win.ids["SP1"])
    sp.setSelected(True)
    _key(win, Qt.Key.Key_Delete)
    assert sorted(it.segment.label for it in win._harness_editor.segments.values()) == ["S1", "S2", "S3"]
    # A sub-segment cannot be deleted on its own.
    hq.add_splice(t["hs"], win.ids["SP1"], t["s1"].id, distance_mm=250)
    win._harness_editor.load()
    s1a = next(it for it in win._harness_editor.segments.values() if it.segment.label == "S1a")
    s1a.setSelected(True)
    _key(win, Qt.Key.Key_Delete)
    assert "remove its splice" in win.statusBar().currentMessage()
    assert "S1a" in _segs(t["hs"])


def test_device_tree_shows_splice_bom_class(win):
    conns = _three_wires(win)
    tree = win._device_tree_panel
    tree.reload()
    item = tree._find_instance_item(win.ids["SP1"])
    assert "[3 wires without type — BOM class unknown]" in item.text(0)
    wt = _component("WIRE-1.0B", "wire", cross_section_mm2=1.0)
    for cid in conns.values():
        wtq.set_wire_type(cid, wt)
    tree.reload()
    assert tree._find_instance_item(win.ids["SP1"]).text(0).endswith("[3 mm² — Consumable]")


def test_project_settings_threshold_and_subsegment_mode(win, monkeypatch):
    from app.windows.dialogs.project_settings_dialog import ProjectSettingsDialog

    def answer(dlg):
        assert dlg._threshold.value() == 10.0 and dlg._subseg.currentData() == "enforce"
        dlg._threshold.setValue(6.0)
        dlg._subseg.setCurrentIndex(dlg._subseg.findData("warn"))
        dlg._accept()
        return dlg.result()
    monkeypatch.setattr(ProjectSettingsDialog, "exec", answer)
    win._project_settings()
    assert spq.bom_threshold_mm2() == 6.0 and hq.subsegment_mode() == "warn"


def test_wire_passing_a_splice_runs_through_its_parts(win):
    """A wire X1 → X2 that does not end at SP1 still runs along S1a + S1b, not the hidden S1."""
    from test_wire_pin_links import _draw
    t = _harness(win)
    _draw(win, _pin(win, win.ids["X1"], win.ids["pins"][2]), _pin(win, win.ids["X2"], win.ids["pins"][2]))
    conn = db.fetchone("SELECT id FROM wire_connections WHERE from_instance_id = ? AND to_instance_id = ?",
                       (win.ids["X1"], win.ids["X2"]))["id"]
    hq.add_splice(t["hs"], win.ids["SP1"], t["s1"].id, distance_mm=250)
    route = hq.compute_routes(win.ids["H"])[conn]
    labels = [hq.get_segment(s).label for s in route.segment_ids]
    assert labels == ["S1a", "S1b", "S2"] and route.length_mm == 1000
    # So S1a carries it too: X1→SP1 and X1→X2.
    through = hq.segment_wires(hq.compute_routes(win.ids["H"]))
    s1a = next(s.id for s in hq.get_segments(t["hs"]) if s.label == "S1a")
    assert len(through[s1a]) == 2


def test_deleting_the_splice_placement_frees_its_ports(win):
    _three_wires(win)
    sp = _splice_item(win)
    win._delete_placements([sp.placement_id])
    assert spq.get_ports(win.ids["SP1"]) == [], "its wires came loose, so its ports went"
    assert all(r["to_instance_id"] is None for r in db.fetchall("SELECT * FROM wire_connections"))
