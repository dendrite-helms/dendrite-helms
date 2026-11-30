# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Phase 11e part 1 (design log §163): a connector's or device's views from its
manufacturer's STEP model — six flat drawings named Top, Pin side …, turned
and mirrored; stored with a 3D display model; the harness block shows the
top view (turned along its segment, Flip); the pin side view as a second
instance beside it; the 3D Model panel; Claude Code's step_views,
import_views, copy_views and set_device_parts; library export / import;
schema 33.
"""
from __future__ import annotations

import os
import sqlite3
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest
from PySide6.QtCore import QPointF

from app.cad import step_run
from app.cad import view_geometry as vg
from app.database import harness_queries as hq
from app.database import part_views as pv
from app.database.connection import db
from app.database.undo import undo
from app.models.project import project

from test_device_parts import lib, qapp  # noqa: F401  (fixtures)
from test_harness_sheet import _build_topology, win  # noqa: F401  (fixtures)

CHOICES = {"+X": ("", 0, False), "-X": ("", 0, False), "+Y": ("top", 1, False),
           "-Y": ("bottom", 0, False), "+Z": ("pin_side", 0, False), "-Z": ("cable_side", 0, False)}


# ── A small STEP model, made here: a 40 mm long housing with a latch and two cavities ──

@pytest.fixture(scope="module")
def step_file(tmp_path_factory) -> Path:
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
    from OCP.STEPControl import STEPControl_StepModelType, STEPControl_Writer
    body = BRepPrimAPI_MakeBox(gp_Pnt(0, 0, 0), 20.0, 10.0, 40.0).Shape()
    latch = BRepPrimAPI_MakeBox(gp_Pnt(6, 10, 25), 8.0, 3.0, 12.0).Shape()
    shape = BRepAlgoAPI_Fuse(body, latch).Shape()
    for x in (6.0, 14.0):                                    # two cavities through the length
        hole = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(x, 5, -1), gp_Dir(0, 0, 1)), 2.0, 42.0).Shape()
        shape = BRepAlgoAPI_Cut(shape, hole).Shape()
    path = tmp_path_factory.mktemp("step") / "test-housing.stp"
    writer = STEPControl_Writer()
    writer.Transfer(shape, STEPControl_StepModelType.STEPControl_AsIs)
    writer.Write(str(path))
    return path


@pytest.fixture(scope="module")
def result(step_file) -> dict:
    return step_run.run(step_file)


# ── Geometry ────────────────────────────────────────────────────────────────

def test_turning_mirroring_and_the_attach_point():
    rect = [[0, 0, 40, 0, 40, 20, 0, 20, 0, 0]]
    raw = vg.RawView("+Y", rect, (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
    assert vg.bounds(vg.transform(rect, 1)) == (-20, 0, 0, 40), "turned clockwise once: tall"
    assert vg.bounds(vg.transform(rect, 0, True)) == (-40, 0, 0, 20), "mirrored: left and right swapped"
    pic = vg.picture(raw, vg.TOP, 0)
    assert (pic.w, pic.h) == (40, 20) and vg.bounds(pic.lines)[:2] == (0, 0)
    # The cable leaves along -Z: on this picture (up = +Z) that is down …
    assert vg.attach_point(pic, (0.0, 0.0, -1.0), 0, False, raw) == (20, 20, 0.0, 1.0)
    # … and after one clockwise turn, to the left: the middle of the left edge.
    turned = vg.picture(raw, vg.TOP, 1)
    assert (turned.w, turned.h) == (20, 40)
    assert vg.attach_point(turned, (0.0, 0.0, -1.0), 1, False, raw) == (0, 20, -1.0, 0.0)
    assert vg.attach_point(pic, None) == (40, 10, 1.0, 0.0), "no cable side known: the right edge"
    assert vg.decode(vg.encode(rect)) == rect
    assert vg.cleaned([[0, 0, 0.05, 0], [0, 0, 5, 0]]) == [[0, 0, 5, 0]], "dots are dropped"


def test_six_views_and_a_3d_model_from_a_step_file(step_file, result):
    assert result["file"] == step_file.name
    assert [round(v) for v in result["size"]] == [20, 13, 40]
    assert set(result["views"]) == set(vg.DIRECTION_KEYS)
    ends = pv.raw_views(result)
    for key in ("+Z", "-Z"):                     # the two ends: the outline and both cavities
        left, top, right, bottom = vg.bounds(ends[key].lines)
        assert round(right - left) == 20 and round(bottom - top) == 13
    verts, tris = pv.mesh_arrays(result)
    assert len(verts) % 3 == 0 and len(tris) % 3 == 0 and len(tris) > 100
    assert step_run.cached(step_file) is not None, "drawn once: kept for Claude Code's import"
    with pytest.raises(step_run.StepRunError, match="No file"):
        step_run.run(step_file.with_name("missing.stp"))


def test_a_file_that_is_not_step_is_refused(tmp_path):
    bad = tmp_path / "not-a-model.stp"
    bad.write_text("hello")
    with pytest.raises(step_run.StepRunError):
        step_run.run(bad)


# ── The library ─────────────────────────────────────────────────────────────

def test_views_and_model_on_a_part(lib, result):
    plug = lib["plug"]
    with pytest.raises(pv.ViewError, match="Pin side"):
        pv.import_step(plug, result, {**CHOICES, "+Z": ("", 0, False)})
    with pytest.raises(pv.ViewError, match="given twice"):
        pv.import_step(plug, result, {**CHOICES, "-Y": ("top", 0, False)})
    names = pv.import_step(plug, result, CHOICES)
    assert names and set(names) == {"top", "bottom", "pin_side", "cable_side"}
    top = pv.view(plug, vg.TOP)
    assert (round(top.w), round(top.h)) == (40, 20), "turned once: lying along its length"
    assert top.attach == (0.0, round(top.h / 2, 3), -1.0, 0.0), "the cable side (−Z) is its left edge"
    assert pv.model(plug).triangle_count > 30 and pv.model(plug).source == "test-housing.stp"
    # A device needs only its top view.
    pv.import_step(lib["dev"], result, {"+Y": ("top", 0, False)})
    assert pv.view_names(lib["dev"]) == ["top"]
    # Rename, delete, copy.
    pv.rename_view(plug, "bottom", "left")
    with pytest.raises(pv.ViewError, match="already"):
        pv.rename_view(plug, "left", "top")
    pv.delete_view(plug, "left")
    assert pv.view_names(plug) == ["top", "pin_side", "cable_side"]
    pv.copy_views(plug, lib["recep"])
    assert pv.view_names(lib["recep"]) == ["top", "pin_side", "cable_side"] and pv.has_model(lib["recep"])
    # Library files carry them; a part already there takes them only when it has none.
    portable = pv.to_portable(plug)
    pv.delete_all(lib["fit"])
    pv.from_portable(lib["fit"], portable)
    assert pv.view(lib["fit"], vg.TOP).lines == top.lines


def test_library_export_and_import_carry_views(lib, result, tmp_path):
    from app.utils import seed_importer as si
    pv.import_step(lib["plug"], result, CHOICES)
    data = si.export_seed_data()
    entry = next(c for c in data["components"] if c["name"] == "DT06-2S")
    assert {v["view"] for v in entry["views"]} == {"top", "bottom", "pin_side", "cable_side"} and entry["model"]
    project.close_project(save=False)
    project.new_project(tmp_path / "other.dhelms", "Other")
    si.import_seed_data(data)
    row = db.fetchone("SELECT id FROM components WHERE name = 'DT06-2S'")
    assert pv.view_names(row["id"]) == ["top", "pin_side", "cable_side", "bottom"] and pv.has_model(row["id"])


# ── Harness sheets ──────────────────────────────────────────────────────────

def _x1_views(win, result):
    comp = db.fetchone("SELECT component_id FROM component_instances WHERE id = ?", (win.ids["X1"],))["component_id"]
    pv.import_step(comp, result, CHOICES)
    return comp


def test_the_block_shows_the_top_view_along_its_segment(win, result):
    t = _build_topology(win)                    # X1 at (20, 50), its segment going right to BP1
    _x1_views(win, result)
    win._open_sheet(win.ids["hsheet"])
    ed = win._harness_editor
    x1, x2 = ed.nodes[t["n1"].id], ed.nodes[t["n2"].id]
    assert x1.has_view and not x2.has_view, "only a part with a top view changes"
    rect = x1._view_rect
    assert abs(rect.right()) < 1e-6 and rect.left() < -30, "the picture lies away from the segment"
    assert abs(rect.center().y()) < 1e-6, "its cable side's middle is where the segment ends"
    assert x1.boundingRect().contains(rect)
    # The far end moves below it: the picture turns, cable side down.
    bp = ed.nodes[t["bp"].id]
    bp.setPos(QPointF(20, 150))
    rect = x1._view_rect
    assert abs(rect.bottom()) < 1e-6 and rect.top() < -30
    # Flip: seen from the other face (mirrored across the segment), stored.
    before = x1._view_path.boundingRect()
    ed.flip_view(t["n1"].id)
    assert pv.flip(t["n1"].id) and x1.node.view_flip
    after = x1._view_path.boundingRect()
    assert abs(after.left() + before.right()) < 1e-6 or abs(after.center().x() + before.center().x()) < 1e-6


def test_the_pin_side_view_is_a_second_instance(win, result):
    t = _build_topology(win)
    _x1_views(win, result)
    win._open_sheet(win.ids["hsheet"])
    ed = win._harness_editor
    undo.mark()
    item = ed.show_view(t["n1"].id, vg.PIN_SIDE)
    assert item is not None and item.caption == "X1 – pin side" and item.isSelected()
    assert [d.view for d in pv.view_items(win.ids["hsheet"])] == ["pin_side"]
    assert ed.show_view(t["n1"].id, vg.PIN_SIDE) is None, "once per view"
    with pytest.raises(pv.ViewError, match="Only a connector"):
        pv.place_view_item(t["bp"].id, vg.PIN_SIDE, 0, 0)
    # The Device Tree lists it under X1.
    win._device_tree_panel.reload()
    tree = win._device_tree_panel._tree
    texts = []
    stack = [tree.topLevelItem(i) for i in range(tree.topLevelItemCount())]
    while stack:
        it = stack.pop()
        texts.append(it.text(0))
        stack += [it.child(i) for i in range(it.childCount())]
    assert any("X1" in s and "Engine Harness pin side" in s for s in texts)
    # Resized, moved and hidden; the connector stays.
    ed._on_view_item_resized(item.item_id, 2.0)
    assert pv.view_item(item.item_id).scale == 2.0
    undo.mark()
    ed.scene.clearSelection()
    ed.view_items[item.item_id].setSelected(True)
    assert ed.delete_selected()
    assert pv.view_items(win.ids["hsheet"]) == [] and t["n1"].id in ed.nodes
    undo.mark()
    win.undo_steps()
    assert len(pv.view_items(win.ids["hsheet"])) == 1, "undone: shown again"


def test_a_part_without_views_looks_as_before(win):
    t = _build_topology(win)
    win._open_sheet(win.ids["hsheet"])
    ed = win._harness_editor
    assert not any(n.has_view for n in ed.nodes.values())
    assert ed.nodes[t["n1"].id].boundingRect().width() < 30


# ── Claude Code ─────────────────────────────────────────────────────────────

def _edit(lib, title, *changes, add=True, change=False):
    return lib["win"].ai_edit(title, list(changes), library_add=add, library_change=change)


def test_claude_code_imports_and_copies_views(lib, step_file, result):
    from app.ai_access import tools
    out = _edit(lib, "Views", {"op": "import_views", "component": "DT06-2S", "step_file": str(step_file),
                               "views": [{"picture": 3, "name": "top", "turn": 90},
                                         {"picture": 5, "name": "pin side"},
                                         {"picture": 6, "name": "cable side"}]})
    assert out["changes"] == ["DT06-2S: views top, pin side, cable side and its 3D model, from test-housing.stp"]
    comp = tools.get_component("DT06-2S")
    assert [v["name"] for v in comp["views"]] == ["Top", "Pin side", "Cable side"] and comp["model_3d"] is True
    # Replacing them is changing the library: off by default.
    with pytest.raises(tools.ToolRefusal, match="changing existing components is switched off"):
        _edit(lib, "Again", {"op": "import_views", "component": "DT06-2S", "step_file": str(step_file),
                             "views": [{"picture": 3, "name": "top"}, {"picture": 5, "name": "pin side"}]})
    with pytest.raises(tools.ToolRefusal, match="Pin side"):
        _edit(lib, "Short", {"op": "import_views", "component": "DT04-2P", "step_file": str(step_file),
                             "views": [{"picture": 3, "name": "top"}]})
    with pytest.raises(tools.ToolRefusal, match="turn is 0, 90"):
        _edit(lib, "Odd", {"op": "import_views", "component": "DT04-2P", "step_file": str(step_file),
                           "views": [{"picture": 3, "name": "top", "turn": 45}]})
    out = _edit(lib, "Same housing", {"op": "copy_views", "from_component": "DT06-2S", "to_component": "MX-2S"})
    assert out["changes"] == ["MX-2S: 3 views and the 3D model copied from DT06-2S"]


def test_claude_code_sees_the_six_pictures(qapp, result):
    from app.ai_access import tools
    out = tools.step_view_pictures(result)
    assert out[0]["file"] == "test-housing.stp" and "pin side" in out[0]["pictures"]
    images = out[1:]
    assert len(images) == 6 and all(img.to_image_content().mime_type == "image/png" for img in images)


def test_claude_code_sets_a_devices_parts(lib):
    from app.ai_access import tools
    out = _edit(lib, "Pump", {
        "op": "create_component", "type": "device", "name": "EWP-50",
        "pins": [{"number": "+"}, {"number": "-"}, {"number": "S1"}, {"number": "S2"}]},
        {"op": "set_device_parts", "device": "EWP-50",
         "builtin_connectors": [{"slot": "X1", "connector": "DT04-2P"}],
         "attached_cables": [
             {"slot": "W1", "cable": "CABLE-2C", "length_mm": 500, "end": "DT06-2S", "end_slot": "X2",
              "conductors": [{"no": 1, "device_pin": "+", "end_pin": "1"}, {"no": 2, "device_pin": "-",
                                                                            "end_pin": "2"}]},
             {"slot": "W2", "cable": "CABLE-2C", "length_mm": 300, "end": "flying leads",
              "conductors": [{"no": 1, "device_pin": "S1"}, {"no": 2, "device_pin": "S2"}]}]})
    assert out["changes"][-1] == "EWP-50: parts — built-in X1; W1 500 mm to X2; W2 300 mm with flying leads"
    comp = tools.get_component("EWP-50")
    assert comp["built_in_connectors"] == [{"slot": "X1", "connector": "DT04-2P"}]
    assert [c["end_connector"] for c in comp["attached_cables"]] == ["X2 DT06-2S", "flying leads"]
    with pytest.raises(tools.ToolRefusal, match="has no pin 'Z9'"):
        _edit(lib, "Bad pin", {"op": "create_component", "type": "device", "name": "EWP-60", "pins": [{"number": "1"}]},
              {"op": "set_device_parts", "device": "EWP-60", "attached_cables": [
                  {"slot": "W1", "cable": "CABLE-2C", "length_mm": 300,
                   "conductors": [{"no": 1, "device_pin": "Z9"}]}]})
    with pytest.raises(tools.ToolRefusal, match="used twice"):
        _edit(lib, "Twice", {"op": "create_component", "type": "device", "name": "EWP-70"},
              {"op": "set_device_parts", "device": "EWP-70", "builtin_connectors": [
                  {"slot": "X1", "connector": "DT04-2P"}, {"slot": "X1", "connector": "DT06-2S"}]})


# ── The 3D Model panel ──────────────────────────────────────────────────────

def test_the_3d_model_panel(lib, result):
    from app.windows.panels.model_panel import ModelGeometry, ModelPanel
    panel = ModelPanel()
    panel.show_component(lib["plug"])
    assert panel._stack.currentIndex() == 0 and "no 3D model" in panel._empty.text()
    pv.import_step(lib["plug"], result, CHOICES)
    panel.show_component(lib["plug"], force=True)
    shown = panel._stack.currentIndex() == 1
    assert shown or "cannot be shown" in panel._empty.text(), "shown, or why not (no 3D here)"
    if shown:
        assert [panel._buttons.itemAt(i).widget().text() for i in range(panel._buttons.count())
                if panel._buttons.itemAt(i).widget() is not None][-1] == "Fit"
    model = pv.model(lib["plug"])
    radius = ModelGeometry().set_mesh(model.vertices, model.triangles)
    assert 20 < radius < 30, "centred: half the housing's diagonal"
    panel.show_instance(None)
    assert panel._stack.currentIndex() == 0


# ── Schema 33 ───────────────────────────────────────────────────────────────

def test_a_version_32_file_gets_the_views_tables(tmp_path, qapp):
    path = tmp_path / "old.dhelms"
    project.new_project(path, "Old")
    project.create_sheet("S", "logical", "A3", 420, 297)
    project.save_project()
    project.close_project(save=False)
    conn = sqlite3.connect(path)
    for table in ("component_views", "component_models", "harness_view_items"):
        conn.execute(f"DROP TABLE {table}")
    conn.execute("ALTER TABLE harness_nodes DROP COLUMN view_flip")
    conn.execute("PRAGMA user_version = 32")
    conn.execute("UPDATE project_info SET schema_version = 32")
    conn.commit()
    conn.close()
    project.open_project(path)
    try:
        assert db.fetchone("SELECT COUNT(*) AS c FROM component_views")["c"] == 0
        assert "view_flip" in {r["name"] for r in db.fetchall("PRAGMA table_info(harness_nodes)")}
        assert hq.get_nodes(1) == []
    finally:
        project.close_project(save=False)
