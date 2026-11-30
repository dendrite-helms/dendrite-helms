# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Phase 7a — harness accessories (design log section 94): library parts,
placing spans (one segment, or across segments and breakout points), points
and TPU splitters, applied lengths and quantities, typed distances, the
checks, and the tool on a real harness sheet.

Topology (test_harness_sheet._build_topology):
    X1 ── S1 ── BP1 ── S2 ── X2
                 │
                 S3
                 │
                 X3
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest
from PySide6.QtCore import QPointF, Qt

from app.canvas.items.accessory_items import PointAccessoryItem, SpanAccessoryItem, SplitterItem
from app.database import accessory_queries as aq
from app.database import component_queries as cq
from app.database import harness_queries as hq
from app.database import wire_type_queries as wtq
from app.database.connection import db
from app.models.accessory import default_attributes
from app.models.component import Component

from test_harness_sheet import _build_topology, win  # noqa: F401
from test_wire_pin_links import qapp  # noqa: F401


def _acc(name: str, sub: str, **attrs) -> int:
    return cq.create_component(Component(
        id=None, name=name, component_type="accessory", sub_type=sub, manufacturer="",
        part_number=name, description="", pins=[], symbols=[],
        attributes={**default_attributes(sub), **attrs}))


@pytest.fixture
def harness(win):
    t = _build_topology(win)
    for key, length in (("s1", 500), ("s2", 800), ("s3", 300)):
        hq.set_segment_length(t[key].id, length)
    t["sheet"] = win.ids["hsheet"]
    t["conduit"] = _acc("CONDUIT-T13", "conduit", inner_diameter_mm=13.0, outer_diameter_mm=16.0)
    t["tape"] = _acc("TAPE-T19", "tape", overlap_pct=50.0)
    t["clamp"] = _acc("CLAMP-T", "clamp")
    t["label"] = _acc("LABEL-T", "label")
    t["split"] = _acc("SPL-Y-16-16-16", "splitter_y")
    return t


def _span(t, seg_a, ta, seg_b, tb, comp="conduit", layers=1):
    path, start, sf, ef = aq.span_between(t["sheet"], t[seg_a].id, ta, t[seg_b].id, tb)
    return aq.create_span(t["sheet"], t[comp], path, start, sf, ef, layers)


# ── Spans ─────────────────────────────────────────────────────────────────────

def test_span_on_one_segment(harness):
    p = _span(harness, "s1", 0.2, "s1", 0.8)
    assert p.path == [harness["s1"].id] and p.start_node_id == harness["n1"].id
    assert (aq.start_mm(p), aq.end_mm(p), aq.applied_length(p)) == (100, 100, 300)
    q = _span(harness, "s1", 0.8, "s1", 0.2)          # clicked the other way round
    assert aq.applied_length(q) == 300 and q.start_node_id == harness["bp"].id
    assert aq.path_text(p) == "S1"


def test_span_across_a_breakout_point(harness):
    # from S1 (100 mm after X1) through BP1 to S2 (200 mm before X2)
    p = _span(harness, "s1", 0.2, "s2", 0.75)
    assert p.path == [harness["s1"].id, harness["s2"].id]
    assert aq.path_nodes(p.path, p.start_node_id) == [harness["n1"].id, harness["bp"].id, harness["n2"].id]
    assert aq.applied_length(p) == 500 + 800 - 100 - 200
    assert aq.path_text(p) == "S1 → BP1 → S2"
    # Started on S2 (its from-node is BP1) and ended on S1: measured from X2 and X1.
    r = _span(harness, "s2", 0.75, "s1", 0.2)
    assert r.start_node_id == harness["n2"].id
    assert (aq.start_mm(r), aq.end_mm(r), aq.applied_length(r)) == (200, 100, 1000)
    # S1 → S3: the other branch
    q = _span(harness, "s1", 0.0, "s3", 1.0)
    assert aq.applied_length(q) == 800 and aq.path_text(q) == "S1 → BP1 → S3"


def test_clicks_next_to_a_node_are_at_the_node(harness):
    p = _span(harness, "s1", 0.01, "s1", 0.99)
    assert (aq.start_mm(p), aq.end_mm(p)) == (0, 0)


def test_span_across_a_splice_covers_the_whole_segment(win, harness):
    """A splice does not cut a span: it follows the top-level segment S1."""
    from test_splices import _component
    sp = _component("SPLICE-T", "splice")
    from app.database import instance_queries as iq
    from app.models.instance import InstanceData
    inst = iq.create_instance(InstanceData(component_id=sp, designation="SP9", harness_id=win.ids["H"]))
    hq.add_splice(harness["sheet"], inst, harness["s1"].id, distance_mm=200)
    p = _span(harness, "s1", 0.1, "s1", 0.9)
    assert aq.applied_length(p) == 400


def test_tape_quantity_counts_overlap_and_layers(harness):
    p = _span(harness, "s1", 0.0, "s1", 0.4, comp="tape", layers=2)
    assert aq.applied_length(p) == 200
    assert aq.quantity(p) == (200 * 1.5 * 2, "mm")
    c = _span(harness, "s2", 0.0, "s2", 0.5)
    assert aq.quantity(c) == (400, "mm")


def test_unknown_length_until_typed(harness):
    hq.set_segment_length(harness["s3"].id, None)
    p = _span(harness, "s3", 0.1, "s3", 0.6)
    assert p.start_offset_mm is None and aq.applied_length(p) is None
    hq.set_segment_length(harness["s3"].id, 200)          # the clicked points follow the length
    assert aq.applied_length(p) == pytest.approx(100)


def test_typed_distances(harness):
    p = _span(harness, "s1", 0.2, "s2", 0.75)
    aq.update_span(p.id, 50, 150)
    p = aq.get_placement(p.id)
    assert aq.applied_length(p) == 1300 - 50 - 150
    with pytest.raises(aq.AccessoryError, match="negative"):
        aq.update_span(p.id, -1, None)
    with pytest.raises(aq.AccessoryError, match="longer than its segment"):
        aq.update_span(p.id, 600, None)
    q = _span(harness, "s1", 0.4, "s1", 0.6)
    with pytest.raises(aq.AccessoryError, match="past the end"):
        aq.update_span(q.id, 400, 200)


def test_span_refused_without_a_connection(harness):
    lone_a = hq.add_breakout(harness["sheet"], 300, 200)
    lone_b = hq.add_breakout(harness["sheet"], 350, 200)
    lone = hq.add_segment(lone_a.id, lone_b.id)
    with pytest.raises(aq.AccessoryError, match="not joined"):
        aq.span_between(harness["sheet"], harness["s1"].id, 0.5, lone.id, 0.5)
    with pytest.raises(aq.AccessoryError, match="same point"):
        _span(harness, "s1", 0.5, "s1", 0.5)


# ── Points and splitters ──────────────────────────────────────────────────────

def test_point_accessories(harness):
    node_id, frac = aq.nearer_node(harness["s2"].id, 0.75)       # nearer X2
    assert node_id == harness["n2"].id and frac == pytest.approx(0.25)
    p = aq.create_point(harness["sheet"], harness["clamp"], harness["s2"].id, node_id, frac)
    assert aq.point_mm(p) == 200
    # Measured from the other end: the same point.
    aq.update_point(p.id, 600, from_node_id=harness["bp"].id)
    p = aq.get_placement(p.id)
    assert (p.node_id, aq.point_mm(p)) == (harness["bp"].id, 600)
    lbl = aq.create_point(harness["sheet"], harness["label"], harness["s3"].id, harness["n3"].id, 0.1, "X3 FEED")
    assert lbl.text == "X3 FEED" and aq.quantity(lbl) == (1.0, "pc")
    with pytest.raises(aq.AccessoryError, match="within the segment"):
        aq.update_point(p.id, 900)


def test_splitter_only_on_a_three_way_breakout(harness):
    s = aq.create_splitter(harness["sheet"], harness["split"], harness["bp"].id)
    assert s.short_label == "Y"
    with pytest.raises(aq.AccessoryError, match="already has"):
        aq.create_splitter(harness["sheet"], harness["split"], harness["bp"].id)
    with pytest.raises(aq.AccessoryError, match="breakout point"):
        aq.create_splitter(harness["sheet"], harness["split"], harness["n1"].id)
    two_way = hq.split_segment(harness["s2"].id, 150, 50)           # a breakout with 2 branches
    with pytest.raises(aq.AccessoryError, match="has 2 branches"):
        aq.create_splitter(harness["sheet"], harness["split"], two_way.id)
    with pytest.raises(aq.AccessoryError, match="not a splitter"):
        aq.create_splitter(harness["sheet"], harness["clamp"], harness["bp"].id)
    with pytest.raises(aq.AccessoryError, match="not a point"):
        aq.create_point(harness["sheet"], harness["conduit"], harness["s1"].id, harness["n1"].id, 0.5)


# ── Checks ────────────────────────────────────────────────────────────────────

def _rules(harness):
    from app.database.net_queries import run_basic_drc
    return [v for v in run_basic_drc(harness["sheet"]) if v.rule.startswith("ACC")]


def test_conduit_size_and_missing_wire_diameters(win, harness):
    _span(harness, "s1", 0.1, "s1", 0.9)
    found = _rules(harness)
    assert [v.rule for v in found] == ["ACC_WIRE_OD"], "the fixture's wires have no type"
    assert "no wire type" in found[0].message
    small = cq.create_component(Component(
        id=None, name="WIRE-T-OD", component_type="wire", sub_type=None, manufacturer="",
        part_number="", description="", pins=[], symbols=[],
        attributes={"cross_section_mm2": 1.0, "outer_diameter_mm": 2.0}))
    for cid in win.ids["conns"].values():
        wtq.set_wire_type(cid, small)
    assert _rules(harness) == [], "two 2 mm wires fit 13 mm"
    big = cq.create_component(Component(
        id=None, name="WIRE-T-FAT", component_type="wire", sub_type=None, manufacturer="",
        part_number="", description="", pins=[], symbols=[],
        attributes={"cross_section_mm2": 50.0, "outer_diameter_mm": 12.0}))
    for cid in win.ids["conns"].values():
        wtq.set_wire_type(cid, big)
    (v,) = _rules(harness)
    assert v.rule == "ACC_CONDUIT_SIZE" and "larger than its inner diameter (13 mm)" in v.message


def test_splitter_ports_against_conduits(harness):
    aq.create_splitter(harness["sheet"], harness["split"], harness["bp"].id)
    _span(harness, "s1", 0.1, "s1", 0.99)                 # ends at BP1: OD 16 fits a 16 port
    assert not [v for v in _rules(harness) if v.rule == "ACC_SPLITTER_PORT"]
    thin = _acc("CONDUIT-T10", "conduit", inner_diameter_mm=10.0, outer_diameter_mm=13.0)
    path, start, sf, ef = aq.span_between(harness["sheet"], harness["s3"].id, 0.0, harness["s3"].id, 0.9)
    aq.create_span(harness["sheet"], thin, path, start, sf, ef)
    (v,) = [v for v in _rules(harness) if v.rule == "ACC_SPLITTER_PORT"]
    assert "outer diameter 13 mm" in v.message and "16, 16" in v.message


def test_length_and_broken_path_warnings(harness):
    hq.set_segment_length(harness["s3"].id, None)
    _span(harness, "s3", 0.2, "s3", 0.8)
    assert any(v.rule == "ACC_LENGTH" and "S3" in v.message for v in _rules(harness))
    p = _span(harness, "s1", 0.2, "s2", 0.8)
    db.execute("DELETE FROM harness_segments WHERE id = ?", (harness["s2"].id,))
    db.commit()
    assert aq.path_nodes(p.path, p.start_node_id) is None
    assert any(v.rule == "ACC_PATH" for v in _rules(harness))


# ── On the sheet ──────────────────────────────────────────────────────────────

def test_place_with_the_tool_and_edit(win, harness, monkeypatch):
    from PySide6.QtWidgets import QInputDialog
    from app.canvas.sheet_scene import SceneMode
    win._open_sheet(harness["sheet"])
    ed = win._harness_editor
    layer = ed.accessories
    # Span: click on S1 (x 40), then on S2 (x 150): across BP1.
    ed.start_place_accessory(harness["conduit"])
    assert win._scene.mode == SceneMode.ACCESSORY
    ed.on_click(SceneMode.ACCESSORY, QPointF(40, 50))
    assert layer._first is not None and layer._marker is not None
    ed.on_click(SceneMode.ACCESSORY, QPointF(150, 50.5))
    assert win._scene.mode == SceneMode.SELECT
    (span,) = [it for it in layer.items.values() if isinstance(it, SpanAccessoryItem)]
    p = span.placement
    assert p.path == [harness["s1"].id, harness["s2"].id]
    assert aq.applied_length(p) == pytest.approx((500 - 500 * 20 / 80) + 800 * 50 / 100)
    assert "Conduit Ø13" in span.label and "mm" in span.label
    # Escape after a first click drops it; a second Escape leaves the tool.
    ed.start_place_accessory(harness["conduit"])
    ed.on_click(SceneMode.ACCESSORY, QPointF(40, 50))
    assert ed.on_escape(SceneMode.ACCESSORY) and layer._first is None
    assert not ed.on_escape(SceneMode.ACCESSORY)
    win._scene.set_mode(SceneMode.SELECT)
    # Point: a label asks its text.
    monkeypatch.setattr(QInputDialog, "getText", staticmethod(lambda *a, **k: ("X3 FEED", True)))
    ed.start_place_accessory(harness["label"])
    ed.on_click(SceneMode.ACCESSORY, QPointF(100, 130))
    (lbl,) = [it for it in layer.items.values() if isinstance(it, PointAccessoryItem)]
    assert lbl.placement.text == "X3 FEED"
    # Splitter: click BP1.
    ed.start_place_accessory(harness["split"])
    ed.on_click(SceneMode.ACCESSORY, QPointF(100, 50))
    assert any(isinstance(it, SplitterItem) for it in layer.items.values())
    # A node move: the band follows.
    before = span.points[0]
    node = ed.nodes[harness["n1"].id]
    node.setPos(QPointF(20, 70))
    (span,) = [it for it in layer.items.values() if isinstance(it, SpanAccessoryItem)]
    assert span.points[0] != before
    # Double-click → properties (typed distances), Delete removes.
    from app.windows.dialogs.accessory_dialog import AccessoryDialog
    def accept(self):
        self._start.setValue(25.0)
        self._accept()
        return 1
    monkeypatch.setattr(AccessoryDialog, "exec", accept)
    assert ed.on_double_click(span)
    assert aq.start_mm(aq.get_placement(span.placement_id)) == 25.0
    win._scene.clearSelection()
    for it in layer.items.values():
        it.setSelected(True)
    assert ed.delete_selected()
    assert aq.get_placements(harness["sheet"]) == []


def test_accessory_types_in_the_database_editor(win):
    from app.windows.dialogs.component_dialog import ComponentDialog
    dlg = ComponentDialog(win)
    i = next(i for i in range(dlg._type_combo.count())
             if dlg._type_combo.itemData(i) == ("accessory", "tape"))
    dlg._type_combo.setCurrentIndex(i)
    assert set(dlg._acc_fields) == {"width_mm", "thickness_mm", "overlap_pct", "tape_type"}
    dlg._name_edit.setText("TAPE-NEW-25")
    dlg._acc_fields["width_mm"].setValue(25.0)
    dlg._accept()
    comp = next(c for c in cq.get_all_components() if c.name == "TAPE-NEW-25")
    assert comp.component_type == "accessory" and comp.sub_type == "tape"
    assert comp.attributes["width_mm"] == 25.0 and comp.attributes["overlap_pct"] == 50.0
    edit = ComponentDialog(win, comp)
    assert edit._acc_fields["width_mm"].value() == 25.0


def test_migration_14_table(win):
    assert db.fetchone("SELECT 1 FROM sqlite_master WHERE name = 'accessory_placements'")


# ── In the Device Tree ────────────────────────────────────────────────────────

def _acc_rows(win):
    tree = win._device_tree_panel
    tree.reload()
    return tree, tree._rows_of_type("accessory")


def test_accessories_listed_under_their_harness(win, harness):
    _span(harness, "s1", 0.2, "s2", 0.75)
    _span(harness, "s1", 0.0, "s1", 0.4, comp="tape", layers=2)
    aq.create_point(harness["sheet"], harness["label"], harness["s3"].id, harness["n3"].id, 0.1, "X3 FEED")
    tree, rows = _acc_rows(win)
    from app.utils.theme import tree_text
    har = next(r for r in tree._rows_of_type("harness") if "Engine Harness" in r.text(0))
    groups = [har.child(i).text(0) for i in range(har.childCount())]
    assert groups[-1] == tree_text("▭", "Accessories (3)")
    texts = [r.text(0) for r in rows]
    assert "Conduit Ø13" in texts[0] and "S1 → BP1 → S2" in texts[0] and "1000 mm" in texts[0]
    assert "Tape 19 ×2" in texts[1] and "200 mm (tape 600 mm)" in texts[1]
    assert "“X3 FEED”" in texts[2] and "S3 (30 mm from X3)" in texts[2]


def test_tree_shows_edits_and_deletes_accessories(win, harness, monkeypatch):
    p = _span(harness, "s1", 0.2, "s1", 0.8)
    q = aq.create_point(harness["sheet"], harness["clamp"], harness["s1"].id, harness["n1"].id, 0.5)
    # Double-click: its harness sheet opens with it selected.
    win._open_sheet(win.ids["logical"])
    tree, rows = _acc_rows(win)
    row = next(r for r in rows if r.data(0, Qt.ItemDataRole.UserRole + 1) == p.id)
    tree._tree.itemDoubleClicked.emit(row, 0)
    assert win._current_sheet_id == harness["sheet"]
    assert [it.placement_id for it in win._scene.selectedItems()] == [p.id]
    # Cmd+click on the sheet: its row is highlighted.
    tree.highlight_accessory(q.id)
    lit = tree._search_tree(Qt.ItemDataRole.UserRole, "accessory", Qt.ItemDataRole.UserRole + 1, q.id)
    assert lit.data(0, Qt.ItemDataRole.BackgroundRole) is not None
    # Properties from the tree.
    from app.windows.dialogs.accessory_dialog import AccessoryDialog
    opened = []
    monkeypatch.setattr(AccessoryDialog, "exec", lambda self: opened.append(self._p.id) or 0)
    tree.accessory_edit_requested.emit(harness["sheet"], p.id)
    assert opened == [p.id]
    # Delete both from the tree: gone from the sheet too.
    tree, rows = _acc_rows(win)
    for r in rows:
        r.setSelected(True)
    tree._delete_selected_instances()        # the Delete key
    assert aq.get_placements(harness["sheet"]) == []
    assert win._harness_editor.accessories.items == {}
    assert tree._rows_of_type("accessory") == []


def test_tree_follows_placing_on_the_sheet(win, harness):
    from app.canvas.sheet_scene import SceneMode
    win._open_sheet(harness["sheet"])
    ed = win._harness_editor
    ed.start_place_accessory(harness["clamp"])
    ed.on_click(SceneMode.ACCESSORY, QPointF(50, 50))
    rows = win._device_tree_panel._rows_of_type("accessory")
    assert len(rows) == 1 and "Clamp" in rows[0].text(0)
