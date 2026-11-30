# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Component values (design log §175): a device part has a Value and a Rating,
kept as typed; an item can have its own (empty = the part's again) and a
Show value tick. The value is drawn under the designation — on a drawn
symbol without a {VALUE} field, and in the generated box — and is a BOM
column: different values are different lines. Claude Code reads and sets
them. File version 38.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest

from app.ai_access import tools
from app.database import component_queries as cq
from app.database import drawn_symbols as ds
from app.database import item_values as iv
from app.database import report_queries as rq
from app.database.undo import undo
from app.database.connection import db
from app.models import symbol as sm
from app.models.component import Component, ComponentPin
from test_device_parts import _items, _place, lib, qapp  # noqa: F401  (fixtures)


def _resistor(name: str = "RESISTOR", value: str = "", rating: str = "", drawn: bool = True) -> int:
    attrs = {"designation_prefix": "R"}
    if value:
        attrs["value"] = value
    if rating:
        attrs["rating"] = rating
    cid = cq.create_component(Component(name=name, component_type="device", attributes=attrs,
                                        pins=[ComponentPin(pin_number="1"), ComponentPin(pin_number="2")]))
    if drawn:
        ds.add_starter_set()
        ds.use(cid, ds.by_name("Resistor").id)
    return cid


def _iid(desig: str) -> int:
    return db.fetchone("SELECT id FROM component_instances WHERE designation = ?", (desig,))["id"]


def _drawn_texts(item) -> dict[str, str]:
    """A drawn item's texts as painted: the symbol's text → what it shows."""
    values = item._field_values()
    return {s["s"]: sm.fill_fields(s["s"], values) for s in item._drawn_shown()["shapes"] if s["t"] == "text"}


# ── The value under the designation (pure) ──────────────────────────────────

def test_the_value_goes_under_the_designation():
    body = {"t": "rect", "p": [0, 0, 10, 5]}
    above = [body, {"t": "text", "p": [5, -2], "s": "{DESIGNATION}", "h": 2.5, "a": "center"}]
    out = sm.with_value(above)
    desig, value = out[1], out[2]
    assert value == {"t": "text", "p": [5.0, -2.0], "s": "{VALUE}", "h": 2.5, "a": "center"}, \
        "a designation above the drawing: the value takes its place …"
    assert desig["p"] == [5.0, pytest.approx(-5.0)], "… and the designation moves up a line"
    beside = [body, {"t": "text", "p": [12, 2.5], "s": "{DESIGNATION}", "h": 2.5}]
    out = sm.with_value(beside)
    assert out[1]["p"] == [12, 2.5] and out[2]["p"] == [12.0, pytest.approx(5.5)] and out[2]["a"] == "left"
    own = beside + [{"t": "text", "p": [0, 8], "s": "{value}", "h": 2.0}]
    assert sm.with_value(own) == own, "a symbol with its own {VALUE} field puts it there"
    assert sm.with_value([body]) == [body], "no designation: nothing added"
    assert "VALUE" in sm.FIELDS and "RATING" in sm.FIELDS, "the editor's Field tool offers them"


# ── Stored on the part, overridden on the item ──────────────────────────────

def test_part_value_item_override_and_show(lib):
    r = _resistor(value="1 kΩ", rating="1/4 W")
    _place(lib, r, "R1", 100, 100)
    v = iv.of_item(_iid("R1"))
    assert v is not None and (v.value, v.rating, v.own_value, v.show) == ("1 kΩ", "1/4 W", None, True)
    v = iv.set_item(_iid("R1"), value=" 2.2 kΩ ")
    assert (v.value, v.own_value, v.part_value) == ("2.2 kΩ", "2.2 kΩ", "1 kΩ"), "kept as typed, trimmed"
    v = iv.set_item(_iid("R1"), show=False)
    assert v.shown == "" and v.value == "2.2 kΩ", "hidden on the sheet, still its value"
    v = iv.set_item(_iid("R1"), value="", show=True)
    assert (v.value, v.own_value) == ("1 kΩ", None), "cleared: the part's again"
    with pytest.raises(iv.NotADevice, match="X1 is a connector: only devices have a value"):
        _place(lib, lib["plug"], "X1", 200, 100)
        iv.set_item(_iid("X1"), value="1 k")
    assert iv.of_item(_iid("X1")) is None


def test_the_component_dialog_keeps_value_and_rating(lib):
    from app.windows.dialogs import component_dialog as cd
    r = _resistor(value="1 kΩ", drawn=False)
    comp = cq.get_component(r)
    assert comp is not None
    comp.attributes["pin_sides"] = {"1": "left"}
    cq.update_component(comp)
    dlg = cd.ComponentDialog(component=cq.get_component(r))
    assert dlg._dev_value.text() == "1 kΩ" and dlg._dev_rating.text() == ""
    dlg._dev_value.setText("4.7 kΩ")
    dlg._dev_rating.setText("1/2 W")
    with patch.object(cd.QMessageBox, "warning"):
        dlg._accept()
    attrs = cq.get_component(r).attributes
    assert (attrs["value"], attrs["rating"], attrs["pin_sides"]) == ("4.7 kΩ", "1/2 W", {"1": "left"}), \
        "merged: the device's other attributes stay"


# ── On the sheet ────────────────────────────────────────────────────────────

def test_a_drawn_symbol_shows_the_value(lib):
    r = _resistor(value="2.2 kΩ")
    _place(lib, r, "R2", 100, 100)
    lib["win"]._open_sheet(lib["sheet"])
    r2 = _items(lib)["R2"]
    assert r2.is_drawn and _drawn_texts(r2) == {"{DESIGNATION}": "R2", "{VALUE}": "2.2 kΩ"}
    shapes = {s["s"]: s for s in r2._drawn_shown()["shapes"] if s["t"] == "text"}
    assert shapes["{DESIGNATION}"]["p"][1] < shapes["{VALUE}"]["p"][1], "the value under the designation"
    iv.set_item(_iid("R2"), show=False)
    lib["win"].refresh_current_sheet()
    r2 = _items(lib)["R2"]
    assert _drawn_texts(r2) == {"{DESIGNATION}": "R2"}, "hidden: the symbol as before"


def test_without_a_value_nothing_changes(lib):
    r = _resistor()
    _place(lib, r, "R1", 100, 100)
    _place(lib, lib["dev"], "A1", 200, 100)
    lib["win"]._open_sheet(lib["sheet"])
    items = _items(lib)
    assert _drawn_texts(items["R1"]) == {"{DESIGNATION}": "R1"}
    assert [t.key for t in items["A1"]._texts()] == ["designation", "name"], "the box as before"


def test_the_box_shows_the_value_and_its_layout_text(lib):
    from app.database import symbol_layouts as sl
    comp = cq.get_component(lib["dev"])
    assert comp is not None
    comp.attributes["value"] = "12 V"
    cq.update_component(comp)
    _place(lib, lib["dev"], "A1", 200, 100)
    lib["win"]._open_sheet(lib["sheet"])
    texts = {t.key: t for t in _items(lib)["A1"]._texts()}
    assert list(texts) == ["designation", "value", "name"] and texts["value"].text == "12 V"
    assert texts["designation"].rect.top() < texts["value"].rect.top() < texts["name"].rect.top()
    assert texts["name"].rect.bottom() <= _items(lib)["A1"]._body_rect.bottom(), "room in a tall box: inside"
    q = cq.create_component(Component(name="TRANSISTOR-NPN", component_type="device", attributes={"value": "2N3904"},
                                      pins=[ComponentPin(pin_number=n) for n in ("B", "C", "E")]))
    _place(lib, q, "Q1", 300, 100)
    lib["win"]._open_sheet(lib["sheet"])
    q1 = _items(lib)["Q1"]
    name = next(t for t in q1._texts() if t.key == "name").rect
    assert q1._body_rect.height() < 13 and name.top() >= q1._body_rect.bottom(), \
        "a small box has no room for a third line: the name goes under it, never on its border"
    assert name.width() >= 30 and q1.boundingRect().contains(name), "uncut, and repainted with the item"
    assert ("value", "Value") in sl.SYMBOL_TYPES["device"][1] and ("device", "value") in sl.ANCHORED_TEXTS


# ── Properties, Device Tree, undo ───────────────────────────────────────────

def test_properties_give_an_item_its_own_value(lib):
    win = lib["win"]
    r = _resistor(value="1 kΩ", rating="1/4 W")
    _place(lib, r, "R1", 100, 100)
    win._open_sheet(lib["sheet"])
    panel = win._props_panel
    panel.show_instance(_iid("R1"))
    assert panel._value_edit.isVisibleTo(panel) and panel._value_edit.text() == ""
    assert panel._value_edit.placeholderText() == "1 kΩ" and panel._rating_edit.placeholderText() == "1/4 W"
    undo.mark()
    steps = len(undo._undo)
    panel._value_edit.setText("2.2 kΩ")
    panel._apply_changes()
    undo.mark()
    assert len(undo._undo) == steps + 1 and undo._undo[-1].name == "Edit Properties"
    assert _drawn_texts(_items(lib)["R1"])["{VALUE}"] == "2.2 kΩ", "the sheet shows it at once"
    from app.database import instance_queries as iq
    inst = iq.get_instance(_iid("R1"))
    assert inst is not None and inst.tree_label == "R1  RESISTOR  2.2 kΩ", "the Device Tree row"
    win.undo_steps()
    assert iv.of_item(_iid("R1")).own_value is None
    panel.show_instance(_iid("R1"))
    assert panel._value_edit.text() == ""
    _place(lib, lib["plug"], "X9", 250, 100)
    panel.show_instance(_iid("X9"))
    assert not panel._value_edit.isVisibleTo(panel), "a connector has no value"


# ── BOM ─────────────────────────────────────────────────────────────────────

def test_different_values_are_different_bom_lines(lib):
    from app.exports import build
    r = _resistor(value="1 kΩ", rating="1/4 W", drawn=False)
    for desig, x in (("R1", 100), ("R2", 130), ("R3", 160)):
        _place(lib, r, desig, x, 100, section=lib["sec"])
    iv.set_item(_iid("R2"), value="2.2 kΩ")
    bom = rq.section_bom(lib["sec"])
    lines = [(ln.name, ln.value, ln.rating, ln.quantity, [p.text.split()[0] for p in ln.pieces])
             for ln in bom.in_category("Devices")]
    assert lines == [("RESISTOR", "1 kΩ", "1/4 W", 2, ["R1", "R3"]), ("RESISTOR", "2.2 kΩ", "1/4 W", 1, ["R2"])]
    table = build.components_table(bom)
    assert table.columns == ["Part number", "Name", "Value", "Rating", "Internal P/N", "Description", "Qty",
                             "Unit", "Note"] and table.numeric == {6}
    row = next(r for r in table.lines() if r.values[2] == "2.2 kΩ")
    assert row.values[6] == 1
    harness = build.components_table(rq.harness_bom(lib["har"]))
    assert "Value" not in harness.columns, "a BOM without values keeps its columns"
    out = tools.bom("section", "Engine")
    assert {(ln["value"], ln["quantity"]) for ln in out["lines"]} == {("1 kΩ", 2), ("2.2 kΩ", 1)}


def test_the_navigator_shows_the_columns_only_with_values(lib):
    from app.windows.panels.report_panels import BomPanel
    r = _resistor(value="1 kΩ", drawn=False)
    _place(lib, r, "R1", 100, 100, section=lib["sec"])
    panel = BomPanel()
    panel.reload()
    combo = panel._combo
    combo.setCurrentIndex(next(i for i in range(combo.count()) if combo.itemData(i) == ("section", lib["sec"])))
    panel.show_bom()
    assert not panel._tree.isColumnHidden(2)
    line = panel._tree.topLevelItem(0).child(0)
    assert (line.text(1), line.text(2), line.text(6)) == ("RESISTOR", "1 kΩ", "1")
    combo.setCurrentIndex(next(i for i in range(combo.count()) if combo.itemData(i) == ("harness", lib["har"])))
    panel.show_bom()
    assert panel._tree.isColumnHidden(2) and panel._tree.isColumnHidden(3)


# ── Claude Code ─────────────────────────────────────────────────────────────

def test_claude_code_reads_and_sets_values(lib):
    win = lib["win"]
    out = win.ai_edit("Resistors", [
        {"op": "create_component", "type": "device", "name": "RESISTOR-2K2",
         "attributes": {"value": "2.2 kΩ", "rating": "1/4 W"},
         "pins": [{"number": "1"}, {"number": "2"}]}], library_add=True)
    assert not out.get("refused"), out
    assert tools.get_component("RESISTOR-2K2")["value"] == "2.2 kΩ"
    _place(lib, next(c.id for c in cq.get_all_components() if c.name == "RESISTOR-2K2"), "R2", 100, 100)
    out = win.ai_edit("R2 value", [{"op": "set_item", "item": "R2", "value": "3.3 kΩ"}])
    assert out["changes"] == ["R2: value “3.3 kΩ” (its own)"], out
    item = tools.get_item("R2")
    assert item["value"].startswith("3.3 kΩ  (this item's own; the component's: 2.2 kΩ") and item["rating"] == "1/4 W"
    assert next(r for r in tools.list_items()["items"] if r["designation"] == "R2")["value"] == "3.3 kΩ"
    out = win.ai_edit("Hide", [{"op": "set_item", "item": "R2", "value": "", "show_value": False}])
    assert out["changes"] == ["R2: value “2.2 kΩ” (the component's)", "R2: value hidden on the sheet"]
    assert tools.get_item("R2")["value_shown"] is False
    _place(lib, lib["plug"], "X1", 200, 100)
    with pytest.raises(tools.ToolRefusal, match="X1 is a connector: only devices have a value"):
        win.ai_edit("Bad", [{"op": "set_item", "item": "X1", "value": "1 k"}])


# ── Released sheets, old files ──────────────────────────────────────────────

def test_a_released_sheet_sees_a_changed_value(lib):
    from app.database import revisions
    r = _resistor(drawn=False)
    _place(lib, r, "R1", 100, 100)
    snap = revisions.snapshot(lib["sheet"])
    item = next(v for k, v in snap.items() if k.startswith("item:") and v[0] == "R1")
    assert "value" not in item[1], "no value: the same as before"
    iv.set_item(_iid("R1"), value="1 kΩ")
    item = next(v for k, v in revisions.snapshot(lib["sheet"]).items() if k.startswith("item:") and v[0] == "R1")
    assert item[1]["value"] == ["items", "1 kΩ"]


def test_a_version_37_file_opens(tmp_path, qapp):
    import sqlite3

    from app.database.migrations import SCHEMA_VERSION
    from app.models.project import project
    assert SCHEMA_VERSION >= 38
    path = tmp_path / "old.dhelms"
    project.new_project(path, "Old")
    cid = cq.create_component(Component(name="RES", component_type="device", attributes={"value": "1 kΩ"},
                                        pins=[ComponentPin(pin_number="1")]))
    from app.database import instance_queries as iq
    from app.models.instance import InstanceData
    iid = iq.create_instance(InstanceData(component_id=cid, designation="R1"))
    project.save_project()
    project.close_project(save=False)
    conn = sqlite3.connect(path)
    for col in ("value", "rating", "show_value"):
        conn.execute(f"ALTER TABLE component_instances DROP COLUMN {col}")
    conn.execute("PRAGMA user_version = 37")
    conn.execute("UPDATE project_info SET schema_version = 37")
    conn.commit()
    conn.close()
    project.open_project(path)
    try:
        v = iv.of_item(iid)
        assert v is not None and (v.value, v.own_value, v.show) == ("1 kΩ", None, True), "the part's, shown"
    finally:
        project.close_project(save=False)
