# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Phase 11e part 2a (design log §163): drawn symbols for devices — the symbol
model (clean, turn, mirror, fields, a part's fit, the sizes that keep pins on
the grid), the library (create, save, use, misfits, starter set, library
files), a device drawn from a symbol on a sheet (fixed pins, Size, a built-in
connector on its spot), the symbol editor, Claude Code's symbol tools and
schema 34.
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

from app.canvas.items.placement_item import PlacementItem
from app.database import component_queries as cq
from app.database import drawn_symbols as ds
from app.database.connection import db
from app.database.starter_symbols import RELAY_5, STARTER_SYMBOLS
from app.models import symbol as sm
from app.models.component import Component, ComponentPin
from app.models.project import project

from test_device_parts import _place, lib, qapp  # noqa: F401  (fixtures)

RELAY_5_NAME = "Relay 5-pin changeover (30, 85, 86, 87, 87a)"


def _relay(name: str = "RELAY-5", pins=("30", "85", "86", "87", "87a")) -> int:
    return cq.create_component(Component(name=name, component_type="device",
                                         attributes={"designation_prefix": "K"},
                                         pins=[ComponentPin(pin_number=n) for n in pins]))


def _item(lib, designation: str) -> PlacementItem:
    return next(it for it in lib["win"]._scene.items()
                if isinstance(it, PlacementItem) and it.placement_data.designation == designation)


# ── The model ───────────────────────────────────────────────────────────────

def test_a_symbols_data_is_checked():
    tidy = sm.clean({"shapes": [{"t": "line", "p": [0, 0, 10, 0]}, {"t": "rect", "p": [0, 0, 5, 5], "fill": "body"},
                                {"t": "text", "p": [1, 1], "s": " {DESIGNATION} "}],
                     "pins": [{"name": "30", "x": 0, "y": 0, "dir": "up"}]})
    assert tidy["shapes"][2] == {"t": "text", "p": [1.0, 1.0], "s": "{DESIGNATION}", "h": 2.5, "a": "left"}
    assert tidy["pins"][0]["show"] is True and tidy["spots"] == []
    for bad, word in (({"shapes": [{"t": "blob", "p": []}]}, "type"),
                      ({"shapes": [{"t": "line", "p": [0, 0, 1]}]}, "4 numbers"),
                      ({"shapes": [{"t": "circle", "p": [0, 0, 0]}]}, "radius"),
                      ({"pins": [{"name": "1", "x": 0, "y": 0, "dir": "north"}]}, "dir"),
                      ({"pins": [{"name": "1", "x": 0, "y": 0, "dir": "up"}, {"name": "1", "x": 5, "y": 0, "dir": "up"}]},
                       "twice"),
                      ({"spots": [{"slot": "X1", "x": 0, "y": 0}]}, "facing")):
        with pytest.raises(sm.SymbolError, match=word):
            sm.clean(bad)


def test_turning_mirroring_and_fields():
    pin = {"name": "30", "x": 10.0, "y": 0.0, "dir": "up", "show": True}
    assert sm.turned(pin, 0, 0) == {**pin, "x": 0.0, "y": 10.0, "dir": "right"}
    assert sm.mirrored(pin, 0)["x"] == -10.0 and sm.mirrored({**pin, "dir": "left"}, 0)["dir"] == "right"
    assert sm.turned({"t": "rect", "p": [0, 0, 10, 4]}, 0, 0)["p"] == [-4.0, 0.0, 4.0, 10.0]
    arc = sm.turned({"t": "arc", "p": [0, 0, 5, 0, 90]}, 0, 0)
    assert arc["p"][3:] == [90.0, 180.0]
    assert sm.mirrored({"t": "arc", "p": [0, 0, 5, 0, 90]}, 0)["p"][3:] == [90.0, 180.0]
    assert sm.fill_fields("{designation} / {PART_NUMBER} / {other}", {"DESIGNATION": "K1", "part_number": "4RA"}) \
        == "K1 / 4RA / {other}"
    assert sm.fields_in(RELAY_5) == {"DESIGNATION"}


def test_a_part_fits_a_symbol_by_name_or_by_the_pin_table():
    pins = ["30", "85", "86", "87", "87a"]
    assert sm.check(RELAY_5, pins, []) == []
    assert "87a" in sm.check(RELAY_5, pins + ["15"], [])[0] or "15" in sm.check(RELAY_5, pins + ["15"], [])[0]
    numbered = ["1", "2", "3", "4", "5"]
    assert sm.check(RELAY_5, numbered, [])[0].startswith("Pins 1, 2, 3, 4, 5")
    table = {"30": "3", "85": "1", "86": "2", "87": "5", "87a": "4"}
    assert sm.check(RELAY_5, numbered, [], table) == []
    resolved = sm.resolved(RELAY_5, numbered, [], table)
    assert resolved["pins"]["3"]["name"] == "30" and resolved["w"] > 20
    assert sm.check(RELAY_5, pins, ["X1"])[0].startswith("Built-in connector X1")
    assert "DESIGNATION" in sm.check({"shapes": [], "pins": [], "spots": []}, [], [])[0]


def test_the_sizes_that_keep_pins_on_the_grid():
    assert sm.allowed_scales(RELAY_5, 0.5) == [0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 4.0]      # pins 5 mm apart
    assert sm.allowed_scales(RELAY_5, 2.5) == [0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 4.0]
    assert sm.allowed_scales(RELAY_5, 5.0) == [1.0, 2.0, 3.0, 4.0]
    for name, _text, data in STARTER_SYMBOLS:
        assert "DESIGNATION" in sm.fields_in(data), name
        assert 1.0 in sm.allowed_scales(data, 0.5) and 2.0 in sm.allowed_scales(data, 0.5), name


# ── The library ─────────────────────────────────────────────────────────────

def test_symbols_in_the_library(lib):
    added = ds.add_starter_set()
    assert len(added) == 15 and ds.add_starter_set() == []
    sym = ds.by_name(RELAY_5_NAME)
    relay = _relay()
    assert ds.for_component(relay) is None
    ds.use(relay, sym.id)
    assert ds.symbol_of(relay).id == sym.id and ds.users(sym.id) == ["RELAY-5"]
    assert ds.for_component(relay)["values"]["COMPONENT"] == "RELAY-5"
    with pytest.raises(ds.SymbolRefused, match="used by 1 part"):
        ds.delete(sym.id)
    with pytest.raises(ds.SymbolRefused, match="already"):
        ds.create("fuse", sm.empty())
    numbered = _relay("RELAY-N", ("1", "2", "3", "4", "5"))
    with pytest.raises(ds.SymbolRefused, match="no place on the symbol"):
        ds.use(numbered, sym.id)
    ds.use(numbered, sym.id, {"30": "3", "85": "1", "86": "2", "87": "5", "87a": "4"})
    assert ds.for_component(numbered)["pins"]["3"]["name"] == "30"
    with pytest.raises(ds.SymbolRefused, match="for devices"):
        ds.use(lib["plug"], sym.id)
    # A symbol changed so a part no longer fits: that part shows its box, never a pin missing.
    fewer = {**sym.data, "pins": [p for p in sym.data["pins"] if p["name"] != "87a"]}
    ds.save(sym.id, fewer)
    assert ds.misfits(sym.id) == ["RELAY-5", "RELAY-N"] and ds.for_component(relay) is None
    ds.save(sym.id, RELAY_5)
    ds.use(relay, None)
    assert ds.symbol_of(relay) is None
    # The start for Draw…: a box with the part's pins and built-in connectors — complete as it stands.
    start = ds.box_like(lib["dev"])
    needs = ds.part_needs(lib["dev"])
    assert needs.slots == ["X1"] and needs.cable_pins == {"3": "W1", "4": "W1", "1": "W2", "2": "W2"}
    assert sm.check(start, needs.pins, needs.slots) == []


def test_library_files_carry_drawn_symbols(lib, tmp_path):
    from app.utils import seed_importer as si
    ds.add_starter_set()
    relay = _relay("RELAY-N", ("1", "2", "3", "4", "5"))
    ds.use(relay, ds.by_name(RELAY_5_NAME).id, {"30": "3", "85": "1", "86": "2", "87": "5", "87a": "4"})
    data = si.export_seed_data()
    assert len(data["drawn_symbols"]) == 15
    project.close_project(save=False)
    project.new_project(tmp_path / "other.dhelms", "Other")
    si.import_seed_data(data)
    row = db.fetchone("SELECT id FROM components WHERE name = 'RELAY-N'")
    assert ds.symbol_of(row["id"]).name == RELAY_5_NAME and ds.for_component(row["id"]) is not None


# ── On a sheet ──────────────────────────────────────────────────────────────

def test_a_device_drawn_from_a_symbol(lib):
    ds.add_starter_set()
    relay = _relay()
    ds.use(relay, ds.by_name(RELAY_5_NAME).id)
    _place(lib, relay, "K1", 100, 100)
    win = lib["win"]
    win._open_sheet(lib["sheet"])
    k1 = _item(lib, "K1")
    assert k1.is_drawn and not k1._resizable() and k1._grip_rects() and k1._grip_at(QPointF(0, 0)) is None
    pins = {pp.pin_number: (pp.x, pp.y) for pp in k1.pin_points()}
    assert pins["86"] == (6.5, 0.0) and pins["30"] == (21.5, 20.0), "fixed where they were drawn"
    assert k1._pin_at(QPointF(6.5, 0.0)) is None, "a drawn symbol's pins cannot be dragged"
    assert k1.boundingRect().contains(k1._body_rect)
    exits = k1.box_exits()
    by_number = {pp.pin_number: exits[pp.pin_id][1] for pp in k1.pin_points()}
    assert by_number["86"] == (0, -1) and by_number["30"] == (0, 1), "wires leave the way the pin was drawn"
    # Size: only steps that keep the pins on the wire grid; the first pin stays where it is.
    assert k1.allowed_scales() == [0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 4.0]
    first = k1.mapToScene(QPointF(k1.pin_points()[0].x, k1.pin_points()[0].y))
    win._set_symbol_scale(k1.placement_id, 2.0)
    k1 = _item(lib, "K1")
    assert k1.symbol_scale == 2.0 and k1._body_rect.width() == pytest.approx(53.0)
    now = k1.mapToScene(QPointF(k1.pin_points()[0].x, k1.pin_points()[0].y))
    assert (now - first).manhattanLength() < 1e-6
    win._open_sheet(lib["sheet"])
    assert _item(lib, "K1").symbol_scale == 2.0, "stored with the drawing"
    # Back to the box: the part's choice.
    ds.use(relay, None)
    win.refresh_current_sheet()
    assert not _item(lib, "K1").is_drawn


def test_a_built_in_connector_sits_on_its_spot(lib):
    start = ds.box_like(lib["dev"])
    start["spots"][0].update({"x": 15.0, "y": 0.0, "facing": "up"})     # on the top edge, facing up
    sym = ds.create("Pump", start)
    ds.use(lib["dev"], sym.id)
    _place(lib, lib["dev"], "A2", 100, 120)
    win = lib["win"]
    win._open_sheet(lib["sheet"])
    a2 = _item(lib, "A2")
    x1 = _item(lib, "A2-X1")
    assert a2.is_drawn
    spot = a2.mapToScene(a2.drawn_spot("X1")[0])
    from app.canvas.parts_layout import _spine_middle
    spine = x1.mapToScene(_spine_middle(x1))
    assert (spine - spot).manhattanLength() < 1e-6
    assert x1.placement_data.rotation == 270.0, "turned to face up"


# ── The editor ──────────────────────────────────────────────────────────────

def test_the_symbol_editor(lib):
    from app.windows import symbol_editor as se
    needs = ds.part_needs(_relay())
    ed = se.SymbolEditor(sm.empty(), "Test", needs, "RELAY-5")
    assert len(ed.problems()) == 2 and ed.checklist.count() == 6
    ed.scene.add_elem({"t": "rect", "p": [0, 0, 10, 5]})
    for i, n in enumerate(needs.pins):
        ed.scene.add_elem({"name": n, "x": 5.0 * i, "y": 10.0, "dir": "down", "show": True})
    ed.scene.add_elem({"t": "text", "p": [0, -3], "s": "{DESIGNATION}", "h": 2.5, "a": "left"})
    ed._snapshot()
    assert ed.problems() == [] and "Complete" in ed._summary.text()
    # Drawing with the tools: a line by two clicks, snapped to the drawing grid.
    ed.set_tool(se.LINE)
    ed.scene._clicks = [QPointF(0, 20)]
    ed.scene._finish(ed.scene._shape_from([QPointF(0, 20), ed.scene._at(QPointF(10.2, 20.1))]))
    assert ed.data()["shapes"][-1] == {"t": "line", "p": [0.0, 20.0, 10.0, 20.0]}
    # Turn the whole drawing: pins stay on the pin grid and turn their direction.
    ed.set_tool(se.SELECT)
    for it in ed.scene.elems():
        it.setSelected(True)
    ed.turn_selection()
    turned = ed.data()
    assert all(p["dir"] == "left" for p in turned["pins"])
    assert all(abs(p["x"] / 2.5 - round(p["x"] / 2.5)) < 1e-9 and abs(p["y"] / 2.5 - round(p["y"] / 2.5)) < 1e-9
               for p in turned["pins"])
    ed.undo()
    assert all(p["dir"] == "down" for p in ed.data()["pins"])
    ed.redo()
    # Delete a pin: the checklist says so, and Save would ask.
    ed.scene.clearSelection()
    next(it for it in ed.scene.elems() if it.kind == "pin" and it.elem["name"] == "87a").setSelected(True)
    ed.delete_selection()
    assert ed.problems() == ["Pin 87a has no place on the symbol."] and "Not complete" in ed._summary.text()
    ed.undo()
    ed._save()
    assert ed.result() == se.SymbolEditor.DialogCode.Accepted
    assert sm.check(ed.result_data(), needs.pins, needs.slots) == []


def test_symbols_dialog_and_the_parts_page(lib):
    from app.windows.dialogs.symbols_dialog import SymbolPinsDialog, SymbolsDialog
    ds.add_starter_set()
    dlg = SymbolsDialog()
    assert dlg.list.count() == 15
    numbered = ["1", "2", "3", "4", "5"]
    pins = SymbolPinsDialog("RELAY-N", "Relay", RELAY_5, numbered)
    assert "No place yet" in pins._state.text()
    for combo, number in zip(pins._combos, numbered):
        combo.setCurrentIndex(combo.findData(number))
    assert "Every pin" in pins._state.text() and len(pins.mapping()) == 5
    # The Database Editor's page: a device shows the Symbol row, a connector does not.
    from app.windows.panels.component_detail_panel import ComponentDetailPanel
    panel = ComponentDetailPanel()
    relay = _relay()
    panel.show_component(relay)
    assert not panel._symbol_row.isHidden() and panel._symbol_combo.count() == 16
    panel.show_component(lib["plug"])
    assert panel._symbol_row.isHidden()


# ── Claude Code ─────────────────────────────────────────────────────────────

def _edit(lib, title, *changes, add=True, change=False):
    return lib["win"].ai_edit(title, list(changes), library_add=add, library_change=change)


def test_claude_code_draws_and_uses_a_symbol(lib):
    from app.ai_access import tools
    fuse = {"op": "create_symbol", "name": "Fuse 2", "shapes": [
        {"t": "rect", "p": [5, 0, 10, 5]}, {"t": "line", "p": [0, 2.5, 20, 2.5]},
        {"t": "text", "p": [10, -2], "s": "{DESIGNATION}", "a": "center"}],
        "pins": [{"name": "1", "x": 0, "y": 2.5, "dir": "left"}, {"name": "2", "x": 20, "y": 2.5, "dir": "right"}]}
    out = _edit(lib, "A fuse",
                {"op": "create_component", "type": "device", "name": "FUSE-10A", "pins": [{"number": "1"},
                                                                                           {"number": "2"}]},
                fuse, {"op": "use_symbol", "device": "FUSE-10A", "symbol": "Fuse 2"})
    assert out["changes"][1] == 'New symbol "Fuse 2": 3 shapes, 2 pins, 20 × 7 mm'
    assert out["changes"][2] == 'FUSE-10A: drawn with the symbol "Fuse 2"'
    assert tools.get_component("FUSE-10A")["symbol"] == "Fuse 2"
    listed = tools.get_symbol()
    assert listed[0]["symbols"][0]["used_by"] == ["FUSE-10A"]
    one = tools.get_symbol("fuse 2")
    assert one[0]["fields"] == ["DESIGNATION"] and one[1].to_image_content().mime_type == "image/png"
    with pytest.raises(tools.ToolRefusal, match="no place on the symbol"):
        _edit(lib, "Wrong", {"op": "use_symbol", "device": "PUMP-CTRL", "symbol": "Fuse 2"})
    with pytest.raises(tools.ToolRefusal, match="radius"):
        _edit(lib, "Bad", {"op": "create_symbol", "name": "Bad", "shapes": [{"t": "circle", "p": [0, 0, -1]}]})
    with pytest.raises(tools.ToolRefusal, match="switched off"):
        _edit(lib, "Redraw", {"op": "set_symbol", "symbol": "Fuse 2", "shapes": fuse["shapes"], "pins": fuse["pins"]})
    out = _edit(lib, "Redraw", {"op": "set_symbol", "symbol": "Fuse 2", "shapes": fuse["shapes"],
                                "pins": fuse["pins"][:1]}, change=True)
    assert "no longer fits FUSE-10A" in out["changes"][0]
    out = _edit(lib, "Box", {"op": "use_symbol", "device": "FUSE-10A", "symbol": "box"}, change=True)
    assert out["changes"] == ["FUSE-10A: drawn as the box again"]


# ── Schema 34 ───────────────────────────────────────────────────────────────

def test_a_version_33_file_gets_drawn_symbols(tmp_path, qapp):
    path = tmp_path / "old.dhelms"
    project.new_project(path, "Old")
    project.create_sheet("S", "logical", "A3", 420, 297)
    project.save_project()
    project.close_project(save=False)
    conn = sqlite3.connect(path)
    conn.execute("DROP TABLE drawn_symbols")
    conn.execute("ALTER TABLE components DROP COLUMN drawn_symbol_id")
    conn.execute("PRAGMA user_version = 33")
    conn.execute("UPDATE project_info SET schema_version = 33")
    conn.commit()
    conn.close()
    project.open_project(path)
    try:
        assert ds.all_symbols() == [] and len(ds.add_starter_set()) == 15
        assert "drawn_symbol_id" in {r["name"] for r in db.fetchall("PRAGMA table_info(components)")}
    finally:
        project.close_project(save=False)


# ── Part 2b: correcting views, DXF import, the New Device flow, pictures ────

def _dxf(tmp_path) -> Path:
    from ezdxf.filemanagement import new
    doc = new("R2010")
    doc.header["$INSUNITS"] = 4
    msp = doc.modelspace()
    msp.add_line((10, 10), (30, 10))
    msp.add_circle((20, 20), 5)
    msp.add_arc((20, 20), 8, 0, 90)                      # counter-clockwise, y up
    msp.add_lwpolyline([(10, 10), (10, 30), (30, 30)], close=True)
    msp.add_text("DT04", dxfattribs={"height": 2.5}).set_placement((12, 12))
    block = doc.blocks.new("B")
    block.add_line((0, 0), (5, 0))
    msp.add_blockref("B", (10, 35))
    msp.add_hatch()
    path = tmp_path / "part.dxf"
    doc.saveas(path)
    return path


def test_a_dxf_drawing_becomes_shapes(tmp_path):
    from app.cad import dxf_import
    found = dxf_import.read(_dxf(tmp_path))
    kinds = sorted(s["t"] for s in found.shapes)
    assert kinds == ["arc", "circle", "line", "line", "polyline", "text"]
    assert found.skipped == {"HATCH": 1} and found.skipped_text() == "1 hatches"
    left, top, right, bottom = sm.bounds({"shapes": found.shapes})
    assert (left, top) == (0.0, 0.0), "moved to start at (0, 0), y down"
    arc = next(s for s in found.shapes if s["t"] == "arc")
    assert arc["p"][3:] == [270.0, 0.0], "0…90° counter-clockwise, y up = 270…360° clockwise, y down"
    assert next(s for s in found.shapes if s["t"] == "polyline").get("closed") is True
    bad = tmp_path / "bad.dxf"
    bad.write_text("not a drawing")
    with pytest.raises(dxf_import.DxfError):
        dxf_import.read(bad)


def test_importing_a_dxf_into_the_editor(lib, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    from app.windows import symbol_editor as se
    monkeypatch.setattr(QMessageBox, "information", lambda *a, **k: None)
    ed = se.SymbolEditor(sm.empty(), "From DXF")
    ed.import_dxf(str(_dxf(tmp_path)))
    assert len(ed.data()["shapes"]) == 6 and len(ed.selected()) == 6
    ed.undo()
    assert ed.data()["shapes"] == []


def test_correcting_a_view_in_the_editor(lib):
    from app.cad import view_geometry as vg
    from app.canvas.symbol_drawing import flattened
    from app.database import part_views as pv
    from app.windows import symbol_editor as se
    plug = lib["plug"]
    pv._insert_view(plug, vg.Picture("top", [[0, 0, 40, 0, 40, 20, 0, 20, 0, 0], [5, 5, 6, 5]], 40, 20,
                                     (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), (40.0, 10.0, 1.0, 0.0)))
    drawing = pv.view_as_drawing(pv.view(plug, "top"))
    assert [p["name"] for p in drawing["pins"]] == ["segment"] and drawing["pins"][0]["dir"] == "right"
    ed = se.SymbolEditor(drawing, "DT06-2S — Top", view=True)
    assert ed._buttons[se.PIN].isHidden() and ed._buttons[se.TEXT].isHidden() and not ed._buttons[se.LINE].isHidden()
    # Delete the stray short line; the segment point cannot be deleted; move it to the left edge, facing left.
    for it in ed.scene.elems():
        it.setSelected(it.kind == "pin" or it.elem["p"] == [5.0, 5.0, 6.0, 5.0])
    ed.delete_selection()
    data = ed.data()
    assert len(data["shapes"]) == 1 and len(data["pins"]) == 1
    seg = next(it for it in ed.scene.elems() if it.kind == "pin")
    seg.elem = {**seg.elem, "x": 0.0, "y": 10.0, "dir": "left"}
    ed.scene.add_elem({"t": "circle", "p": [20, 10, 3]})
    ed._snapshot()
    ed._save()
    out = ed.result_data()
    pin = out["pins"][0]
    pv.save_view_drawing(plug, "top", flattened(out["shapes"]), (pin["x"], pin["y"], pin["dir"]))
    stored = pv.view(plug, "top")
    assert stored.attach == (0.0, 10.0, -1.0, 0.0) and (stored.w, stored.h) == (40.0, 20.0)
    assert len(stored.lines) == 2 and len(stored.lines[1]) > 20, "the circle is stored as a fine polyline"
    with pytest.raises(pv.ViewError, match="at least one line"):
        pv.save_view_drawing(plug, "top", [])


def test_the_new_device_flow(lib, monkeypatch):
    from app.windows.database_editor import DatabaseEditorWindow
    from app.windows.dialogs import new_device_dialog as nd
    from app.windows.dialogs.component_dialog import ComponentDialog
    editor = DatabaseEditorWindow(lib["win"])
    dlg = nd.NewDeviceDialog(editor)
    assert not dlg.next.isEnabled() and not dlg.finish.isEnabled()
    dlg.steps.setCurrentRow(3)
    assert dlg.steps.currentRow() == 0, "nothing follows before the device exists"

    def fake_exec(self):                       # the General dialog: type a name, OK
        self._name_edit.setText("EWP-50")
        self._accept()
        return ComponentDialog.DialogCode.Accepted
    monkeypatch.setattr(ComponentDialog, "exec", fake_exec)
    dlg._general()
    assert dlg.component_id is not None and cq.get_component(dlg.component_id).component_type == "device"
    assert dlg.next.isEnabled() and dlg.finish.isEnabled() and "EWP-50" in dlg._summaries[0].text()
    cq.create_pin(ComponentPin(component_id=dlg.component_id, pin_number="+"))
    dlg.steps.setCurrentRow(1)
    assert "1 pin: +" in dlg._summaries[1].text()
    dlg.steps.setCurrentRow(5)
    assert "generated box" in dlg._summaries[5].text() and not dlg.next.isEnabled()
    ds.add_starter_set()
    dlg._refresh()
    assert dlg.symbol_combo.count() == 16


def test_pictures_in_the_changes_panel(lib):
    from app.windows.panels.ai_changes_panel import change_icon
    ds.add_starter_set()
    assert change_icon(("symbol", "Fuse")) is not None and change_icon(("symbol", "No such")) is None
    assert change_icon(("views", "DT06-2S")) is None and change_icon(None) is None
    out = lib["win"].ai_edit("Sym", [{"op": "create_symbol", "name": "S1", "shapes": [
        {"t": "text", "p": [0, 0], "s": "{DESIGNATION}"}]}], library_add=True, library_change=False)
    assert out["changes"][0].startswith('New symbol "S1"')
    cs = lib["win"]._ai_changes_panel.change_sets[-1]
    assert cs.changes[0].picture == ("symbol", "S1")
