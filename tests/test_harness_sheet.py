# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Phase 6a — harness sheets: a sheet bound to one harness, connectors and
breakout points as nodes, segments with typed lengths (none until typed),
automatic routing of the harness's wires along the segments, computed wire
lengths, the 1:1 scale check, and the harness tools driven through the real
MainWindow / SheetScene headless.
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
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QInputDialog

from app.canvas.items.harness_items import (
    STYLE_NORMAL, STYLE_OFF_SCALE, STYLE_TO_SCALE, STYLE_UNSET,
    HarnessNodeItem, HarnessSegmentItem,
)
from app.canvas.sheet_scene import SceneMode
from app.database import harness_queries as hq
from app.database import instance_queries as iq
from app.database import migrations
from app.database import wire_type_queries as wtq
from app.database.connection import db
from app.database.schema import get_schema_sql
from app.models.harness import (
    ROUTE_BLOCKED, ROUTE_INCOMPLETE, ROUTE_JUMPER, ROUTE_OK, ROUTE_UNROUTED,
)
from app.models.instance import HarnessData
from app.models.project import ProjectModel, project
from app.utils.theme import tree_text

from test_wire_pin_links import _connector, _draw, _pin, _place, qapp  # noqa: F401


# ── Fixture: a logical sheet wired up, and a harness sheet for its harness ────

@pytest.fixture
def win(qapp, tmp_path):
    from app.windows.main_window import MainWindow
    project.new_project(tmp_path / "harness.dhelms", "Harness")
    logical = project.create_sheet("Logic", "logical", "A3", 420, 297)
    h = iq.create_harness(HarnessData(name="Engine Harness"))
    other = iq.create_harness(HarnessData(name="Body Harness"))
    comp4, pins4 = _connector("DT06-4S", 4)
    comp2, pins2 = _connector("DT04-2P", 2)
    x1 = _place(comp4, "X1", logical, 20.0, 40.0)
    x2 = _place(comp2, "X2", logical, 140.0, 40.0)
    x3 = _place(comp2, "X3", logical, 140.0, 120.0)
    x9 = _place(comp2, "X9", logical, 260.0, 120.0)   # in no harness yet
    for inst in (x1, x2, x3):
        i = iq.get_instance(inst)
        i.harness_id = h
        iq.update_instance(i)
    hsheet = project.create_sheet("Engine Harness", "harness", "A3", 420, 297, harness_id=h)

    w = MainWindow()
    w._on_project_opened()
    w._open_sheet(logical)
    _draw(w, _pin(w, x1, pins4[0]), _pin(w, x2, pins2[0]))     # X1:1 → X2:1
    _draw(w, _pin(w, x1, pins4[1]), _pin(w, x3, pins2[0]))     # X1:2 → X3:1
    _draw(w, _pin(w, x1, pins4[2]), _pin(w, x1, pins4[3]))     # X1:3 → X1:4 jumper
    conns = {
        (r["from_instance_id"], r["to_instance_id"]): r["id"]
        for r in db.fetchall("SELECT * FROM wire_connections")
    }
    w.ids = {"logical": logical, "hsheet": hsheet, "H": h, "Body": other,
             "X1": x1, "X2": x2, "X3": x3, "X9": x9, "conns": conns,
             "w12": conns[(x1, x2)], "w13": conns[(x1, x3)], "jumper": conns[(x1, x1)]}
    yield w
    if project.is_open:
        project.close_project()
    w.close()


def _build_topology(win):
    """
    X1 ── S1 ── BP1 ── S2 ── X2
                 │
                 S3
                 │
                 X3
    """
    s = win.ids["hsheet"]
    n1 = hq.add_connector_node(s, win.ids["X1"], 20, 50)
    n2 = hq.add_connector_node(s, win.ids["X2"], 200, 50)
    n3 = hq.add_connector_node(s, win.ids["X3"], 100, 150)
    bp = hq.add_breakout(s, 100, 50)
    s1 = hq.add_segment(n1.id, bp.id)
    s2 = hq.add_segment(bp.id, n2.id)
    s3 = hq.add_segment(bp.id, n3.id)
    return {"n1": n1, "n2": n2, "n3": n3, "bp": bp, "s1": s1, "s2": s2, "s3": s3}


# ── Query layer ───────────────────────────────────────────────────────────────

def test_segments_get_designators_and_start_without_length(win):
    t = _build_topology(win)
    assert [t[k].label for k in ("s1", "s2", "s3")] == ["S1", "S2", "S3"]
    assert t["bp"].label == "BP1"
    assert all(t[k].length_mm is None for k in ("s1", "s2", "s3"))


def test_wire_length_is_sum_of_segments_on_its_path(win):
    t = _build_topology(win)
    routes = hq.compute_routes(win.ids["H"])
    assert routes[win.ids["w12"]].status == ROUTE_INCOMPLETE
    assert "S1" in routes[win.ids["w12"]].message and "S2" in routes[win.ids["w12"]].message
    hq.set_segment_length(t["s1"].id, 450)
    hq.set_segment_length(t["s2"].id, 800)
    routes = hq.compute_routes(win.ids["H"])
    r12, r13 = routes[win.ids["w12"]], routes[win.ids["w13"]]
    assert (r12.status, r12.length_mm) == (ROUTE_OK, 1250)
    assert r12.segment_ids == [t["s1"].id, t["s2"].id]
    assert r13.status == ROUTE_INCOMPLETE and "S3" in r13.message
    hq.set_segment_length(t["s3"].id, 300.5)
    assert hq.compute_routes(win.ids["H"])[win.ids["w13"]].length_mm == 750.5
    # Through counts drive the bundle thickness: S1 carries both wires.
    through = hq.segment_wires(hq.compute_routes(win.ids["H"]))
    assert sorted(through[t["s1"].id]) == sorted([win.ids["w12"], win.ids["w13"]])
    assert through[t["s2"].id] == [win.ids["w12"]]


def test_unrouted_and_jumper_wires(win):
    s = win.ids["hsheet"]
    hq.add_connector_node(s, win.ids["X1"], 20, 50)
    routes = hq.compute_routes(win.ids["H"])
    assert routes[win.ids["w12"]].status == ROUTE_UNROUTED
    assert "X2 not on the harness sheet" in routes[win.ids["w12"]].message
    assert routes[win.ids["jumper"]].status == ROUTE_JUMPER
    hq.add_connector_node(s, win.ids["X2"], 200, 50)   # on the sheet, but not joined
    assert "no segments join X1 and X2" in hq.compute_routes(win.ids["H"])[win.ids["w12"]].message


def test_strict_enforcement_blocks_lengths_until_every_wire_typed(win):
    t = _build_topology(win)
    for k, v in (("s1", 100), ("s2", 200), ("s3", 300)):
        hq.set_segment_length(t[k].id, v)
    db.set_project_setting("wire_enforcement", "strict")
    route = hq.compute_routes(win.ids["H"])[win.ids["w12"]]
    assert route.status == ROUTE_BLOCKED and route.length_mm is None
    assert route.segment_ids, "the path is still known, only the length is withheld"
    from test_phase5_ui import _component
    wt = _component("WIRE-TEST", "wire", cross_section_mm2=1.0)
    for cid in win.ids["conns"].values():
        wtq.set_wire_type(cid, wt)
    assert hq.compute_routes(win.ids["H"])[win.ids["w12"]].length_mm == 300


def test_split_segment_and_dissolve_breakout(win):
    t = _build_topology(win)
    hq.set_segment_length(t["s2"].id, 800)
    bp2 = hq.split_segment(t["s2"].id, 150, 50)
    segs = {s.label: s for s in hq.get_segments(win.ids["hsheet"])}
    assert bp2.label == "BP2"
    assert segs["S2"].to_node_id == bp2.id and segs["S2"].length_mm is None
    assert segs["S4"].from_node_id == bp2.id and segs["S4"].to_node_id == t["n2"].id
    assert hq.compute_routes(win.ids["H"])[win.ids["w12"]].segment_ids == \
        [t["s1"].id, t["s2"].id, segs["S4"].id]
    hq.set_segment_length(segs["S2"].id, 300)
    hq.set_segment_length(segs["S4"].id, 500)
    hq.delete_node(bp2.id)   # two segments meet there: they merge back
    segs = {s.label: s for s in hq.get_segments(win.ids["hsheet"])}
    assert "S4" not in segs
    assert segs["S2"].to_node_id == t["n2"].id and segs["S2"].length_mm == 800


def test_one_connector_one_harness(win):
    s = win.ids["hsheet"]
    i = iq.get_instance(win.ids["X3"])
    i.harness_id = win.ids["Body"]
    iq.update_instance(i)
    with pytest.raises(hq.HarnessError, match="belongs to Body Harness"):
        hq.add_connector_node(s, win.ids["X3"], 0, 0)
    # A connector in no harness joins this one.
    assert win.ids["X9"] in [o["instance_id"] for o in hq.placeable_connectors(s)]
    hq.add_connector_node(s, win.ids["X9"], 0, 0)
    assert iq.get_instance(win.ids["X9"]).harness_id == win.ids["H"]
    with pytest.raises(hq.HarnessError, match="already on this harness sheet"):
        hq.add_connector_node(s, win.ids["X9"], 10, 0)


def test_one_harness_sheet_per_harness(win):
    with pytest.raises(sqlite3.IntegrityError):
        project.create_sheet("Second", "harness", "A3", 420, 297, harness_id=win.ids["H"])
    assert (win.ids["H"], "Engine Harness") not in hq.harnesses_without_sheet()
    assert (win.ids["Body"], "Body Harness") in hq.harnesses_without_sheet()


def test_segment_rules(win):
    t = _build_topology(win)
    with pytest.raises(hq.HarnessError, match="already joined"):
        hq.add_segment(t["n2"].id, t["bp"].id)
    with pytest.raises(hq.HarnessError, match="two different nodes"):
        hq.add_segment(t["n1"].id, t["n1"].id)
    with pytest.raises(hq.HarnessError, match="greater than 0"):
        hq.set_segment_length(t["s1"].id, 0)


def test_harness_drc(win):
    t = _build_topology(win)
    hq.set_segment_length(t["s1"].id, 100)
    hq.add_segment(t["n2"].id, t["n3"].id)   # closes a loop
    rules = [(v.rule, v.message) for v in hq.harness_drc(win.ids["hsheet"])]
    assert ("SEG_LENGTH", "Segment S2 (BP1–X2) has no length.") in rules
    assert any(r == "SEG_LOOP" for r, _ in rules)
    assert not any(r == "HARNESS_CONN" for r, _ in rules)
    hq.delete_node(t["n3"].id)
    rules = [(v.rule, v.message) for v in hq.harness_drc(win.ids["hsheet"])]
    assert ("HARNESS_CONN", "Connector X3 is in this harness but not on its sheet.") in rules
    assert any(r == "WIRE_ROUTE" and "X3 not on the harness sheet" in m for r, m in rules)


# ── Canvas and tools ──────────────────────────────────────────────────────────

def _key(scene, key):
    scene.keyPressEvent(QKeyEvent(QKeyEvent.Type.KeyPress, key, Qt.KeyboardModifier.NoModifier))


def _real_click(win, pt: QPointF, double: bool = False) -> None:
    """A real mouse click on the canvas viewport at scene point pt."""
    from PySide6.QtTest import QTest
    view = win._canvas
    view.resize(1200, 900)
    view.show()
    from PySide6.QtGui import QTransform
    view.setTransform(QTransform.fromScale(10, 10))   # 0.1 mm per pixel
    view.centerOn(pt)
    fn = QTest.mouseDClick if double else QTest.mouseClick
    fn(view.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
       view.mapFromScene(pt))


def _segments(win) -> list[HarnessSegmentItem]:
    return [it for it in win._scene.items() if isinstance(it, HarnessSegmentItem)]


def _nodes(win) -> list[HarnessNodeItem]:
    return [it for it in win._scene.items() if isinstance(it, HarnessNodeItem)]


def test_harness_sheet_blocks_logical_tools(win):
    win._open_sheet(win.ids["hsheet"])
    scene = win._scene
    assert scene.is_harness
    for key in (Qt.Key.Key_W, Qt.Key.Key_L, Qt.Key.Key_T):
        _key(scene, key)
        assert scene.mode == SceneMode.SELECT
    _key(scene, Qt.Key.Key_S)
    assert scene.mode == SceneMode.SEGMENT
    _key(scene, Qt.Key.Key_Escape)
    assert scene.mode == SceneMode.SELECT
    assert not any(a.isEnabled() for a in win._logical_draw_acts)
    assert all(a.isEnabled() for a in win._harness_draw_acts)
    win._open_sheet(win.ids["logical"])
    assert all(a.isEnabled() for a in win._logical_draw_acts)
    assert not any(a.isEnabled() for a in win._harness_draw_acts)


def test_draw_segments_with_the_tool(win):
    s = win.ids["hsheet"]
    hq.add_connector_node(s, win.ids["X1"], 20, 50)
    hq.add_connector_node(s, win.ids["X2"], 200, 50)
    win._open_sheet(s)
    ed, scene = win._harness_editor, win._scene
    scene.set_mode(SceneMode.SEGMENT)
    _real_click(win, QPointF(21, 51))       # near X1: uses it
    _real_click(win, QPointF(100.2, 49.9))  # empty: new breakout, snapped
    _real_click(win, QPointF(200, 50))      # X2
    segs = hq.get_segments(s)
    assert [x.label for x in segs] == ["S1", "S2"]
    bp = next(n for n in hq.get_nodes(s) if n.node_type == "breakout")
    assert (bp.x, bp.y) == (100.0, 50.0)
    assert len(_segments(win)) == 2 and len(_nodes(win)) == 3
    assert all(it.style == STYLE_UNSET for it in _segments(win))

    # Escape ends the chain but stays in the tool; a second Escape leaves it.
    _key(scene, Qt.Key.Key_Escape)
    assert scene.mode == SceneMode.SEGMENT and ed._seg_start is None
    # A branch from the middle of S2 splits it with a new breakout point.
    hq.add_connector_node(s, win.ids["X3"], 150, 150)
    ed.load()
    ed.on_click(SceneMode.SEGMENT, QPointF(150, 50.5))
    ed.on_click(SceneMode.SEGMENT, QPointF(150, 150))
    _key(scene, Qt.Key.Key_Escape)
    _key(scene, Qt.Key.Key_Escape)
    assert scene.mode == SceneMode.SELECT
    labels = sorted(x.label for x in hq.get_segments(s))
    assert labels == ["S1", "S2", "S3", "S4"]
    route = hq.compute_routes(win.ids["H"])[win.ids["w13"]]
    assert len(route.segment_ids) == 3   # X1 → BP1 → BP2 → X3


def _answer_length_dialog(monkeypatch, text, move_end="default"):
    """Answer the Segment Length dialog through its own OK handler."""
    from app.windows.dialogs.segment_length_dialog import SegmentLengthDialog
    seen = []

    def fake_exec(dlg):
        seen.append(dlg)
        dlg._length.setText(text)
        if move_end != "default":
            dlg.set_move_end(move_end)
        dlg._accept()
        return dlg.result()
    monkeypatch.setattr(SegmentLengthDialog, "exec", fake_exec)
    return seen


def test_typing_lengths_and_bundle_weight(win, monkeypatch):
    t = _build_topology(win)
    win._open_sheet(win.ids["hsheet"])
    ed = win._harness_editor
    item = ed.segments[t["s1"].id]
    assert item.wire_count == 2 and item.pen_width() > ed.segments[t["s3"].id].pen_width()
    _answer_length_dialog(monkeypatch, "450")
    _real_click(win, QPointF(60, 50), double=True)   # middle of S1
    assert hq.get_segment(t["s1"].id).length_mm == 450
    assert item.style == STYLE_NORMAL and "450 mm" in item.label_text()
    assert "2 wires routed through" in item.toolTip()
    # Empty input clears it again.
    _answer_length_dialog(monkeypatch, "")
    ed.edit_segment_length(t["s1"].id)
    assert hq.get_segment(t["s1"].id).length_mm is None and item.style == STYLE_UNSET


def test_scale_check_on_true_scale_sheet(win, tmp_path):
    db.execute("UPDATE sheets SET true_scale = 1, page_width_mm = 2000, page_height_mm = 800 "
               "WHERE id = ?", (win.ids["hsheet"],))
    db.commit()
    t = _build_topology(win)                    # S1 is drawn 80 mm long, S2 100 mm
    hq.set_segment_length(t["s1"].id, 80)
    hq.set_segment_length(t["s2"].id, 450)
    win._open_sheet(win.ids["hsheet"])
    ed = win._harness_editor
    assert win._scale_check_act.isEnabled() and not win._scale_check_act.isChecked()
    assert ed.segments[t["s1"].id].style == STYLE_NORMAL
    win._scale_check_act.setChecked(True)
    assert ed.segments[t["s1"].id].style == STYLE_TO_SCALE
    assert ed.segments[t["s2"].id].style == STYLE_OFF_SCALE
    assert ed.segments[t["s3"].id].style == STYLE_UNSET
    # Remembered per sheet.
    win._open_sheet(win.ids["logical"])
    assert not win._scale_check_act.isEnabled()
    win._open_sheet(win.ids["hsheet"])
    assert win._scale_check_act.isChecked()
    # Moving X2 to 450 mm from the breakout makes S2 to scale (snapped to grid).
    node = ed.nodes[t["n2"].id]
    node.setPos(QPointF(550, 50))
    node.move_finished.emit(t["n2"].id, node.node.x, node.node.y)
    assert hq.get_node(t["n2"].id).x == 550
    assert ed.segments[t["s2"].id].style == STYLE_TO_SCALE


def test_place_connector_and_delete(win):
    s = win.ids["hsheet"]
    win._open_sheet(s)
    scene = win._scene
    # From the Device Tree's "Place on current sheet".
    win._start_place_instance(win.ids["X2"])
    assert scene.mode == SceneMode.NODE_PLACE
    _real_click(win, QPointF(60.3, 70.2))
    assert scene.mode == SceneMode.SELECT
    (node,) = _nodes(win)
    assert node.node.designation == "X2" and (node.pos().x(), node.pos().y()) == (60.5, 70.0)
    node.setSelected(True)
    _key(scene, Qt.Key.Key_Delete)
    assert hq.get_nodes(s) == [] and _nodes(win) == []
    assert iq.get_instance(win.ids["X2"]).harness_id == win.ids["H"], "stays in the harness"


def test_component_placement_refused_on_harness_sheet(win, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    shown = []
    monkeypatch.setattr(QMessageBox, "information", staticmethod(lambda *a: shown.append(a[2])))
    win._open_sheet(win.ids["hsheet"])
    comp = iq.get_instance(win.ids["X1"]).component_id
    win.start_place_component(comp)
    assert shown and "logical sheet" in shown[0]
    assert win._scene.mode == SceneMode.SELECT


def test_lengths_in_net_list_and_wire_properties(win):
    t = _build_topology(win)
    for k, v in (("s1", 450), ("s2", 800)):
        hq.set_segment_length(t[k].id, v)
    from app.windows.panels.net_list_panel import NetListPanel, _C_LENGTH
    panel = NetListPanel()
    panel.reload()
    lengths = {}
    for i in range(panel._tree.topLevelItemCount()):
        net = panel._tree.topLevelItem(i)
        for j in range(net.childCount()):
            child = net.child(j)
            lengths[(child.text(2), child.text(3))] = child.text(_C_LENGTH)
    assert lengths[("X1:1", "X2:1")] == "1250 mm"
    assert lengths[("X1:2", "X3:1")] == "length incomplete"
    assert lengths[("X1:3", "X1:4")] == "200 mm  (verify)"   # Phase 6c default

    from app.windows.dialogs.wire_properties_dialog import WirePropertiesDialog
    seg = db.fetchone("SELECT id FROM wire_segments WHERE connection_id = ?", (win.ids["w12"],))["id"]
    dlg = WirePropertiesDialog(seg, win)
    assert dlg._length_text() == "1250 mm  (S1 + S2)"


def test_drc_on_harness_sheet(win):
    _build_topology(win)
    from app.database.net_queries import run_basic_drc
    rules = {v.rule for v in run_basic_drc(win.ids["hsheet"])}
    assert rules == {"SEG_LENGTH", "JUMPER_LENGTH"}   # the X1:3–X1:4 jumper is on its default


def test_new_sheet_dialog_harness_options(win):
    from app.windows.dialogs.new_sheet_dialog import NewSheetDialog
    from app.utils.constants import SHEET_TYPE_HARNESS
    dlg = NewSheetDialog(win)
    assert dlg.harness_id is None and not dlg.true_scale
    dlg._harness_radio.setChecked(True)
    assert dlg.sheet_type == SHEET_TYPE_HARNESS
    sizes = [dlg._size_combo.itemData(i) for i in range(dlg._size_combo.count())]
    names = [s.name for s in sizes if s is not None]
    assert names[:4] == ["A4", "A3", "A2", "A1"] and "A0" not in names
    assert not dlg.true_scale                          # A4: not to scale
    # Only harnesses without a sheet are offered (Engine Harness has one).
    offered = [dlg._harness_combo.itemText(i) for i in range(dlg._harness_combo.count())]
    assert offered == ["Body Harness", "New harness…"]
    assert dlg.harness_id == win.ids["Body"]
    dlg._size_combo.setCurrentIndex(dlg._size_combo.count() - 1)   # Custom…
    assert dlg.true_scale


# ── Migration ─────────────────────────────────────────────────────────────────

def test_migration_5_adds_harness_sheet_columns(tmp_path):
    path = tmp_path / "v4.dhelms"
    sql = get_schema_sql()
    sql = re.sub(r",\n    -- Harness sheets only:.*?    text_scale      REAL\n", "\n",
                 sql, flags=re.S)
    sql = re.sub(r"-- One harness sheet per harness\.\nCREATE UNIQUE INDEX.*?;\n", "", sql, flags=re.S)
    sql = sql.replace("    label           TEXT,   -- designator: S1, S2…\n", "")
    assert "true_scale" not in sql
    conn = sqlite3.connect(str(path))
    conn.executescript(sql)
    conn.executescript("INSERT INTO sheets (id, name, sheet_type) VALUES (1, 'H', 'harness');"
                       "PRAGMA user_version = 4;")
    conn.commit()
    conn.close()
    pm = ProjectModel()
    pm.open_project(path)
    try:
        assert migrations.get_version(db.conn) == migrations.SCHEMA_VERSION
        sheet = pm.get_sheet(1)
        assert sheet["harness_id"] is None and sheet["true_scale"] == 0 and sheet["scale_check"] == 0
        cols = [r[1] for r in db.conn.execute("PRAGMA table_info(harness_segments)")]
        assert "label" in cols
    finally:
        pm.close_project(save=False)   # also removes the working copy


def test_device_reference_endpoint(win):
    """A wire from a device (in a vehicle section) routes once the device is on as a reference."""
    from test_phase5_ui import _component
    from app.models.instance import VehicleSection
    sec = iq.create_vehicle_section(VehicleSection(name="Engine Bay"))
    ecu = _component("ECU-T", "device")
    from app.database import component_queries as cq
    from app.models.component import ComponentPin
    pin = cq.create_pin(ComponentPin(component_id=ecu, pin_number="1"))
    a1 = _place(ecu, "A1", win.ids["logical"], 60.0, 200.0)
    inst = iq.get_instance(a1)
    inst.vehicle_section_id = sec
    iq.update_instance(inst)
    win._open_sheet(win.ids["logical"])
    x2_pin2 = cq.get_pins(iq.get_instance(win.ids["X2"]).component_id)[1].id
    _draw(win, _pin(win, a1, pin), _pin(win, win.ids["X2"], x2_pin2))
    conn_id = db.fetchone("SELECT id FROM wire_connections WHERE from_instance_id = ?", (a1,))["id"]

    t = _build_topology(win)
    hq.set_segment_length(t["s2"].id, 800)
    s = win.ids["hsheet"]
    assert "A1 not on the harness sheet" in hq.compute_routes(win.ids["H"])[conn_id].message
    assert [o["designation"] for o in hq.placeable_references(s)] == ["A1"]
    with pytest.raises(hq.HarnessError, match="not a connector"):
        hq.add_connector_node(s, a1, 0, 0)
    ref = hq.add_endpoint_node(s, a1, 100, 0)
    seg = hq.add_segment(ref.id, t["bp"].id)
    hq.set_segment_length(seg.id, 200)
    route = hq.compute_routes(win.ids["H"])[conn_id]
    assert (route.status, route.length_mm) == (ROUTE_OK, 1000)
    inst = iq.get_instance(a1)
    assert inst.vehicle_section_id == sec and inst.harness_id is None, "stays in its section"
    assert hq.placeable_references(s) == []
    win._open_sheet(s)
    item = win._harness_editor.nodes[ref.id]
    assert item.is_reference and item.is_box and not item.is_connector


def test_tree_and_mode_badge_readable_in_any_theme(win):
    """Never one colour forced and the other left to the theme (dark mode)."""
    from PySide6.QtCore import Qt as _Qt
    tree = win._device_tree_panel
    tree.reload()
    item = tree._find_instance_item(win.ids["X1"])
    assert item.data(0, _Qt.ItemDataRole.ForegroundRole) is None   # theme text colour
    tree.highlight_instance(win.ids["X1"])
    assert item.background(0).color().name() == "#ffe680"
    assert item.foreground(0).color().name() == "#000000"
    tree.highlight_instance(win.ids["X2"])     # moves the highlight
    assert item.data(0, _Qt.ItemDataRole.BackgroundRole) is None
    assert item.data(0, _Qt.ItemDataRole.ForegroundRole) is None
    css = win._status_mode.styleSheet()
    assert "color:" in css and "background:" in css


# ── Navigation between the Device Tree and the active sheet ───────────────────

def _tree_double_click(win, item):
    # QTest.mouseDClick does not produce itemDoubleClicked on item views, so
    # the tree's own signal is emitted; the panel's real handler runs.
    win._device_tree_panel._tree.itemDoubleClicked.emit(item, 0)


def _typed(win):
    from test_phase5_ui import _component
    wt = _component("WIRE-NAV", "wire", cross_section_mm2=1.0)
    for cid in win.ids["conns"].values():
        wtq.set_wire_type(cid, wt)


def test_tree_double_click_instance_goes_to_its_main_placement(win):
    """
    Section 85: the instance row always jumps to its main (logical)
    placement, even from a harness sheet that shows it; its child row jumps
    to the harness sheet.
    """
    t = _build_topology(win)
    win._open_sheet(win.ids["hsheet"])
    tree = win._device_tree_panel
    tree.reload()
    _tree_double_click(win, tree._find_instance_item(win.ids["X2"]))
    assert win._current_sheet_id == win.ids["logical"], "jumps to the logical sheet"
    assert [it.instance_id for it in win._scene.selectedItems()] == [win.ids["X2"]]
    # Its child row: back to the harness sheet, the node selected.
    item = tree._find_instance_item(win.ids["X2"])
    (child,) = [item.child(i) for i in range(item.childCount())]
    _tree_double_click(win, child)
    assert win._current_sheet_id == win.ids["hsheet"]
    assert [it.node_id for it in win._scene.selectedItems()] == [t["n2"].id]
    # A connector only on the logical sheet (X9): there too.
    _tree_double_click(win, tree._find_instance_item(win.ids["X9"]))
    assert win._current_sheet_id == win.ids["logical"]
    assert [it.instance_id for it in win._scene.selectedItems()] == [win.ids["X9"]]


def test_tree_double_click_instance_only_on_a_harness_sheet(win):
    """No logical placement left (deleted), only its node: the instance row goes to the node."""
    t = _build_topology(win)
    db.execute("DELETE FROM placements WHERE instance_id = ?", (win.ids["X3"],))
    db.commit()
    tree = win._device_tree_panel
    tree.reload()
    _tree_double_click(win, tree._find_instance_item(win.ids["X3"]))
    assert win._current_sheet_id == win.ids["hsheet"]
    assert [it.node_id for it in win._scene.selectedItems()] == [t["n3"].id]


def test_tree_double_click_wire_selects_its_segments(win, monkeypatch):
    from app.windows.dialogs.wire_properties_dialog import WirePropertiesDialog
    opened = []
    monkeypatch.setattr(WirePropertiesDialog, "exec", lambda self: opened.append(1) or 0)
    _typed(win)
    t = _build_topology(win)
    win._open_sheet(win.ids["hsheet"])
    tree = win._device_tree_panel
    tree.reload()
    tree.highlight_wires([win.ids["w12"]])
    item = tree._tree.currentItem() or next(
        i for i in tree._tree.findItems("X1:1", Qt.MatchFlag.MatchContains | Qt.MatchFlag.MatchRecursive))
    _tree_double_click(win, item)
    assert win._current_sheet_id == win.ids["hsheet"] and not opened
    assert sorted(it.segment_id for it in win._scene.selectedItems()) == sorted([t["s1"].id, t["s2"].id])
    assert "S1 + S2" in win.statusBar().currentMessage()
    # On the logical sheet, double-click selects the whole wire there (no dialog).
    win._open_sheet(win.ids["logical"])
    tree.reload()
    _tree_double_click(win, next(i for i in tree._tree.findItems(
        "X1:1", Qt.MatchFlag.MatchContains | Qt.MatchFlag.MatchRecursive)))
    assert opened == []
    (sel,) = win._scene.selectedItems()
    assert sel.segment.connection_id == win.ids["w12"] and sel.selected_leg is None


def test_ctrl_click_segment_highlights_its_wires_in_tree(win):
    _typed(win)
    t = _build_topology(win)
    win._open_sheet(win.ids["hsheet"])
    tree = win._device_tree_panel
    tree.reload()
    from PySide6.QtTest import QTest
    from PySide6.QtGui import QTransform
    view = win._canvas
    view.resize(1200, 900)
    view.show()
    view.setTransform(QTransform.fromScale(10, 10))
    pt = QPointF(60, 50)                      # middle of S1: both wires
    view.centerOn(pt)
    QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton,
                     Qt.KeyboardModifier.ControlModifier, view.mapFromScene(pt))
    lit = []

    def walk(item):
        if item.background(0).color().name() == "#ffe680":
            lit.append(item.data(0, Qt.ItemDataRole.UserRole + 2)[2])
        for i in range(item.childCount()):
            walk(item.child(i))
    for i in range(tree._tree.topLevelItemCount()):
        walk(tree._tree.topLevelItem(i))
    assert sorted(lit) == sorted([win.ids["w12"], win.ids["w13"]])
    assert "S1: 2 wires routed through" in win.statusBar().currentMessage()
    # S3 carries only the X1 → X3 wire.
    win._on_canvas_ctrl_click_segment(t["s3"].id)
    assert tree.highlight_wires(win._harness_editor.wires_through(t["s3"].id)) == 1



# ── Length → drawing on 1:1 sheets ────────────────────────────────────────────

def _true_scale(win):
    db.execute("UPDATE sheets SET true_scale = 1, page_width_mm = 2000, page_height_mm = 800 "
               "WHERE id = ?", (win.ids["hsheet"],))
    db.commit()


def _xy(node_id):
    n = hq.get_node(node_id)
    return (round(n.x, 6), round(n.y, 6))


def test_segment_sides(win):
    t = _build_topology(win)
    a, b, bridge = hq.segment_sides(t["s3"].id)          # BP1 – X3
    assert bridge and a == {t["n1"].id, t["bp"].id, t["n2"].id} and b == {t["n3"].id}
    loop = hq.add_segment(t["n2"].id, t["n3"].id)
    a, b, bridge = hq.segment_sides(loop.id)
    assert not bridge and a == {t["n2"].id} and b == {t["n3"].id}


def test_branch_end_moves_and_rest_stays(win, monkeypatch):
    _true_scale(win)
    t = _build_topology(win)                              # S3: BP1 (100,50) → X3 (100,150)
    win._open_sheet(win.ids["hsheet"])
    before = {k: _xy(t[k].id) for k in ("n1", "n2", "bp")}
    seen = _answer_length_dialog(monkeypatch, "250")
    win._harness_editor.edit_segment_length(t["s3"].id)
    assert seen[0]._chosen_end() == "to", "default: the branch end (X3), fewer nodes beyond"
    assert _xy(t["n3"].id) == (100.0, 300.0), "X3 pushed out along the segment"
    assert {k: _xy(t[k].id) for k in ("n1", "n2", "bp")} == before, "the rest of the harness stays"
    item = win._harness_editor.segments[t["s3"].id]
    assert item.line.length() == 250


def test_other_end_moves_its_whole_side(win, monkeypatch):
    _true_scale(win)
    t = _build_topology(win)                              # S1: X1 (20,50) → BP1 (100,50), drawn 80
    win._open_sheet(win.ids["hsheet"])
    seen = _answer_length_dialog(monkeypatch, "150", move_end="to")
    win._harness_editor.edit_segment_length(t["s1"].id)
    assert seen[0]._radios["from"].text() == "Move X1"
    assert seen[0]._radios["to"].text() == "Move BP1 and the 2 nodes beyond it"
    assert _xy(t["n1"].id) == (20.0, 50.0)
    assert _xy(t["bp"].id) == (170.0, 50.0)
    assert _xy(t["n2"].id) == (270.0, 50.0) and _xy(t["n3"].id) == (170.0, 150.0)
    # The branch kept its shape: S2 and S3 drawn lengths unchanged.
    nodes = {n.id: n for n in hq.get_nodes(win.ids["hsheet"])}
    assert hq.drawn_length(hq.get_segment(t["s2"].id), nodes) == 100
    assert hq.drawn_length(hq.get_segment(t["s3"].id), nodes) == 100


def test_keep_drawing_and_not_to_scale_sheets(win, monkeypatch):
    t = _build_topology(win)                              # A3: not to scale
    win._open_sheet(win.ids["hsheet"])
    seen = _answer_length_dialog(monkeypatch, "900")
    win._harness_editor.edit_segment_length(t["s3"].id)
    assert seen[0]._radios == {}, "no drawing choice on a not-to-scale sheet"
    assert hq.get_segment(t["s3"].id).length_mm == 900 and _xy(t["n3"].id) == (100.0, 150.0)
    _true_scale(win)
    win._open_sheet(win.ids["hsheet"])
    _answer_length_dialog(monkeypatch, "400", move_end=None)
    win._harness_editor.edit_segment_length(t["s3"].id)
    assert hq.get_segment(t["s3"].id).length_mm == 400 and _xy(t["n3"].id) == (100.0, 150.0)



# ── Device Tree: later placements as children of the main instance ────────────

def _children(tree, inst_id):
    item = tree._find_instance_item(inst_id)
    return item, [item.child(i) for i in range(item.childCount())
                  if item.child(i).data(0, Qt.ItemDataRole.UserRole) == "placement"]


def _lit(tree):
    out = []

    def walk(item):
        if item.background(0).color().name() == "#ffe680":
            out.append(item)
        for i in range(item.childCount()):
            walk(item.child(i))
    for i in range(tree._tree.topLevelItemCount()):
        walk(tree._tree.topLevelItem(i))
    return out


def test_harness_placement_listed_under_main_instance(win):
    t = _build_topology(win)
    tree = win._device_tree_panel
    tree.reload()
    item, kids = _children(tree, win.ids["X1"])
    assert len(kids) == 1
    assert kids[0].text(0) == tree_text("↳", "X1  (Engine Harness)"), "the connector, its sheet in brackets"
    assert not item.isExpanded(), "nested entries start collapsed (section 81)"
    _, none = _children(tree, win.ids["X9"])
    assert none == [], "only on a logical sheet: no child rows"

    # Double-click the child: opens the harness sheet with that node selected.
    tree._tree.itemDoubleClicked.emit(kids[0], 0)
    assert win._current_sheet_id == win.ids["hsheet"]
    assert [it.node_id for it in win._scene.selectedItems()] == [t["n1"].id]


def test_ctrl_click_highlights_the_matching_row(win):
    _build_topology(win)
    win._open_sheet(win.ids["hsheet"])
    tree = win._device_tree_panel
    tree.reload()
    win._on_canvas_ctrl_click(win.ids["X1"])          # on the harness sheet
    (lit,) = _lit(tree)
    assert lit.data(0, Qt.ItemDataRole.UserRole) == "placement"
    win._open_sheet(win.ids["logical"])
    win._on_canvas_ctrl_click(win.ids["X1"])          # its main placement
    (lit,) = _lit(tree)
    assert lit.data(0, Qt.ItemDataRole.UserRole) == "instance"


def test_second_logical_placement_listed_too(win):
    from app.models.instance import PlacementData
    other = project.create_sheet("Second", "logical", "A4", 210, 297)
    iq.create_placement(PlacementData(instance_id=win.ids["X2"], sheet_id=other,
                                      x_mm=50, y_mm=50, is_main=False))
    tree = win._device_tree_panel
    tree.reload()
    _, kids = _children(tree, win.ids["X2"])
    assert [k.text(0) for k in kids] == [tree_text("↳", "X2  (Second)")]
    tree._tree.itemDoubleClicked.emit(kids[0], 0)
    assert win._current_sheet_id == other
    assert [it.instance_id for it in win._scene.selectedItems()] == [win.ids["X2"]]



def test_wire_properties_from_tree_stays_on_harness_sheet(win, monkeypatch):
    """Device Tree → right-click a wire → Wire Properties… on a harness sheet: stay there."""
    from app.windows.dialogs.wire_properties_dialog import WirePropertiesDialog
    opened = []
    monkeypatch.setattr(WirePropertiesDialog, "exec", lambda self: opened.append(self._segment_id) or 0)
    _typed(win)
    t = _build_topology(win)
    win._open_sheet(win.ids["hsheet"])
    seg = db.fetchone("SELECT id FROM wire_segments WHERE connection_id = ?", (win.ids["w12"],))["id"]
    win._device_tree_panel.wire_activated.emit(seg, win.ids["logical"])   # the menu's signal
    assert opened == [seg]
    assert win._current_sheet_id == win.ids["hsheet"], "stays on the harness sheet"
    assert sorted(it.segment_id for it in win._scene.selectedItems()) == sorted([t["s1"].id, t["s2"].id])
    # On another logical sheet it still goes to the wire's sheet.
    other = project.create_sheet("Other", "logical", "A4", 210, 297)
    win._open_sheet(other)
    win._device_tree_panel.wire_activated.emit(seg, win.ids["logical"])
    assert win._current_sheet_id == win.ids["logical"]



def test_tree_highlight_ends_on_click_elsewhere(win):
    """Spec §26: the Ctrl/Cmd+click highlight lasts until a click elsewhere."""
    from PySide6.QtTest import QTest
    _typed(win)
    t = _build_topology(win)
    win._open_sheet(win.ids["hsheet"])
    tree = win._device_tree_panel
    tree.reload()
    win._on_canvas_ctrl_click_segment(t["s1"].id)
    assert len(_lit(tree)) == 2
    # A click on another item in the tree ends it.
    other = tree._find_instance_item(win.ids["X3"])
    tree._tree.itemPressed.emit(other, 0)
    assert _lit(tree) == []
    # So does a plain click on the sheet.
    win._on_canvas_ctrl_click_segment(t["s1"].id)
    assert len(_lit(tree)) == 2
    view = win._canvas
    view.resize(800, 600)
    view.show()
    QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                     view.mapFromScene(QPointF(300, 250)))
    assert _lit(tree) == []
    # The highlighted rows got their normal colours back.
    assert all(i.data(0, Qt.ItemDataRole.BackgroundRole) is None for i in tree._rows_of_type("wire"))


def test_a_sheet_named_after_another_harness_explains_the_refusal(win):
    """Reported: a sheet named "Test Harness" drew Body Harness, and X14 of Test Harness was refused
    with only "A connector can only be in one harness"."""
    test = iq.create_harness(HarnessData(name="Test Harness"))
    body_sheet = project.create_sheet("Test Harness", "harness", "A3", 420, 297, harness_id=win.ids["Body"])
    i = iq.get_instance(win.ids["X9"])
    i.harness_id = test
    iq.update_instance(i)
    with pytest.raises(hq.HarnessError) as exc:
        hq.add_connector_node(body_sheet, win.ids["X9"], 0, 0)
    msg = str(exc.value)
    assert "belongs to Test Harness, but this sheet ('Test Harness') shows Body Harness" in msg
    assert "make a harness sheet for Test Harness" in msg and "Assign Harness" in msg
    # Nothing drawn on it yet: it can show Test Harness instead.
    hq.set_sheet_harness(body_sheet, test)
    hq.add_connector_node(body_sheet, win.ids["X9"], 0, 0)
    assert hq.sheet_harness_id(body_sheet) == test


def test_assign_harness_refused_once_something_is_drawn(win):
    test = iq.create_harness(HarnessData(name="Test Harness"))
    hq.add_connector_node(win.ids["hsheet"], win.ids["X1"], 0, 0)
    assert not hq.sheet_is_empty(win.ids["hsheet"])
    with pytest.raises(hq.HarnessError, match="something is drawn on it"):
        hq.set_sheet_harness(win.ids["hsheet"], test)


def test_assign_harness_menu_for_an_empty_bound_sheet(win, monkeypatch):
    from PySide6.QtWidgets import QInputDialog
    test = iq.create_harness(HarnessData(name="Test Harness"))
    empty = project.create_sheet("Spare", "harness", "A3", 420, 297, harness_id=win.ids["Body"])
    win._open_sheet(empty)
    assert win._assign_harness_act.isEnabled()
    asked = []
    monkeypatch.setattr(QInputDialog, "getItem",
                        staticmethod(lambda _p, _t, label, items, *a: asked.append((label, items)) or ("Test Harness", True)))
    win._assign_harness()
    assert asked[0][0].startswith("This sheet shows Body Harness; nothing is drawn on it yet.")
    assert hq.sheet_harness_id(empty) == test
    win._open_sheet(win.ids["hsheet"])
    hq.add_connector_node(win.ids["hsheet"], win.ids["X1"], 0, 0)
    win._open_sheet(win.ids["hsheet"])
    assert not win._assign_harness_act.isEnabled(), "something is drawn on it"
