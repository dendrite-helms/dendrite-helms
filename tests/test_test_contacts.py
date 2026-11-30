# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Test contacts (design log §169, part 2b): a library part with one contact,
placed as a set TP1 with contacts TP1.1 … each drawn on its own; a contact's
tip snaps onto any pin of any connector and its wire joins that pin's net;
listed in a harness BOM under Test contacts, else as test material.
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
from PySide6.QtCore import QPointF

from app.ai_access import tools
from app.database import component_queries as cq
from app.database import contacts as tc
from app.database.connection import db
from app.models.component import Component, ComponentPin
from app.models.instance import InstanceData
from test_ai_access import _pin, _wire, drawn  # noqa: F401  (fixture)
from test_device_parts import _items, lib, qapp  # noqa: F401  (fixtures)


def _contact_part(name: str = "MX-064-TP") -> int:
    return cq.create_component(Component(name=name, component_type="test_contact", part_number=name,
                                         description="Molex 0.64 test pin", attributes={"designation_prefix": "TP"},
                                         pins=[ComponentPin(pin_number="1", pin_name="Contact")]))


def _place_set(lib, component_id: int, desig: str, count: int, x: float, y: float, harness=None) -> int:
    from app.windows.dialogs import instance_dialog as idl
    inst = InstanceData(component_id=component_id, designation=desig, harness_id=harness)
    with patch.object(idl.InstanceDialog, "exec", lambda self: idl.InstanceDialog.DialogCode.Accepted), \
            patch.object(idl.InstanceDialog, "build_instance", lambda self: inst), \
            patch.object(idl.InstanceDialog, "contact_count", lambda self: count):
        lib["win"]._on_component_placed(component_id, x, y)
    return db.fetchone("SELECT id FROM component_instances WHERE designation = ?", (desig,))["id"]


def _put_on(lib, contact: str, connector: str, pin: str) -> None:
    """Drag a contact so its tip meets a connector pin's face, as the user does."""
    from app.database.instance_queries import update_placement_position
    items = _items(lib)
    c, con = items[contact], items[connector]
    face, d, _g = con.mating_faces()[pin]
    way = c.contact_tip()[1]
    if way.x() * d.x() + way.y() * d.y() > -0.7:          # turn it to face the cavity
        c.rotate_clockwise()
        c.rotate_clockwise()
    tip, _w = c.contact_tip()
    c.setPos(c.pos() + (face - tip))
    update_placement_position(c.placement_id, c.placement_data.x_mm, c.placement_data.y_mm)
    from app.database.instance_queries import update_placement_transform
    pl = c.placement_data
    update_placement_transform(c.placement_id, pl.rotation, pl.mirror_x, pl.mirror_y)
    lib["win"]._sync_wires()


def test_a_set_and_its_contacts(drawn):
    lib = drawn
    part = _contact_part()
    tp1 = _place_set(lib, part, "TP1", 3, 120, 200)
    kids = tc.contacts_of(tp1)
    assert [k["designation"] for k in kids] == ["TP1.1", "TP1.2", "TP1.3"]
    items = _items(lib)
    assert all(d in items for d in ("TP1.1", "TP1.2", "TP1.3")) and "TP1" not in items, "the set has no symbol"
    ys = [items[d].pos().y() for d in ("TP1.1", "TP1.2", "TP1.3")]
    assert ys == sorted(ys) and len(set(ys)) == 3, "one under the other"
    assert items["TP1.1"].is_test_contact and len(items["TP1.1"].pin_points()) == 1


def test_a_contact_on_a_pin_joins_its_net(drawn):
    lib = drawn
    tp = _place_set(lib, _contact_part(), "TP1", 2, 120, 200)
    assert tp
    _put_on(lib, "TP1.1", "X6", "2")                 # any pin, any connector
    assert tc.where_on(db.fetchone("SELECT id FROM component_instances WHERE designation = 'TP1.1'")["id"]) == "X6:2"
    assert _items(lib)["TP1.1"].contact_on == "X6:2"
    from test_device_parts import _place
    _place(lib, lib["recep"], "X7", 300, 160)
    _wire(lib, ("X7", "1"), ("X6", "2"))              # a wire on X6:2 …
    _wire(lib, ("TP1.1", "1"), ("X5", "2"))           # … and the contact's wire
    x7_1 = next(p for p in tools.get_item("X7")["pins"] if p["pin"] == "1")
    x5_2 = next(p for p in tools.get_item("X5")["pins"] if p["pin"] == "2")
    assert x7_1["net"] and x7_1["net"] == x5_2["net"], "one net, through the contact on X6:2"
    assert [d for d, _s in tc.loose_contacts()] == ["TP1.2"]


def test_the_place_dialog_asks_how_many(qapp, tmp_path):
    from app.models.project import project
    from app.windows.dialogs.instance_dialog import InstanceDialog
    project.new_project(tmp_path / "p.dhelms", "P")
    try:
        part = _contact_part()
        dlg = InstanceDialog(part, "MX-064-TP", "test_contact")
        assert dlg.contact_count() == 4 and dlg._auto_desig == "TP1"
        other = cq.create_component(Component(name="DT", component_type="connector",
                                              pins=[ComponentPin(pin_number="1")]))
        assert InstanceDialog(other, "DT", "connector").contact_count() == 0
    finally:
        project.close_project(save=False)


def test_dragging_snaps_the_tip_onto_a_pin(drawn):
    lib = drawn
    _place_set(lib, _contact_part(), "TP1", 1, 120, 200)
    items = _items(lib)
    c, x5 = items["TP1.1"], items["X5"]
    face, d, _g = x5.mating_faces()["1"]
    if c.contact_tip()[1].x() * d.x() + c.contact_tip()[1].y() * d.y() > -0.7:
        c.rotate_clockwise()
        c.rotate_clockwise()
    tip, _w = c.contact_tip()
    near = c.pos() + (face - tip) + QPointF(1.2, -0.8)
    snapped = c._snap_contact(near)
    assert c.contact_on == "X5:1"
    assert abs((c.contact_tip(snapped)[0] - face).x()) < 1e-6 and abs((c.contact_tip(snapped)[0] - face).y()) < 1e-6


def test_a_version_36_file_gets_the_links_table(tmp_path, qapp):
    import sqlite3

    from app.models.project import project
    path = tmp_path / "old.dhelms"
    project.new_project(path, "Old")
    project.save_project()
    project.close_project(save=False)
    conn = sqlite3.connect(path)
    conn.execute("DROP TABLE test_contact_links")
    conn.execute("PRAGMA user_version = 36")
    conn.execute("UPDATE project_info SET schema_version = 36")
    conn.commit()
    conn.close()
    project.open_project(path)
    try:
        assert tc.sheet_links(1) == {}
        assert db.fetchone("SELECT name FROM sqlite_master WHERE name = 'test_contact_links'")
    finally:
        project.close_project(save=False)


@pytest.mark.parametrize("count", [0, 100])
def test_a_set_has_1_to_99_contacts(drawn, count):
    part = _contact_part()
    parent = InstanceData(id=999, component_id=part, designation="TP9")
    with pytest.raises(ValueError, match="1 to 99"):
        tc.make_contacts(parent, count)


# ── Claude Code, BOM, wire list, rule check ──────────────────────────────────

def test_claude_code_places_a_set_and_puts_contacts_on_pins(drawn):
    lib = drawn
    _contact_part()
    out = lib["win"].ai_edit("Bench", [
        {"op": "place_item", "component": "MX-064-TP", "sheet": "S", "designation": "TP1", "count": 2,
         "to": {"zone": "D2"}},
        {"op": "put_contact", "contact": "TP1.1", "pin": "X6:2"},
        {"op": "put_contact", "contact": "TP1.2", "pin": "A1-X1:3"}])
    assert out["changes"][0].startswith("Placed TP1 (MX-064-TP) on S: 2 contacts TP1.1–TP1.2"), out["changes"]
    assert out["changes"][1].startswith("TP1.1 put on X6:2 on S")
    assert out["changes"][2].startswith("TP1.2 put on A1-X1:3 on S"), "a built-in connector too"
    ids = {r["designation"]: r["id"] for r in db.fetchall("SELECT id, designation FROM component_instances")}
    assert tc.where_on(ids["TP1.1"]) == "X6:2" and tc.where_on(ids["TP1.2"]) == "A1-X1:3"
    # moving the connector carries the contact on it; the contact moves alone otherwise
    before = _items(lib)["TP1.1"].pos()
    lib["win"].ai_edit("Move", [{"op": "move_items", "items": ["X6"], "to": {"dy_mm": 30}}])
    assert abs(_items(lib)["TP1.1"].pos().y() - before.y() - 30) < 1e-6 and tc.where_on(ids["TP1.1"]) == "X6:2"
    lib["win"].ai_edit("Off", [{"op": "move_items", "items": ["TP1.1"], "to": {"zone": "F2"}}])
    assert tc.where_on(ids["TP1.1"]) == "" and "X6" in _items(lib)
    with pytest.raises(tools.ToolRefusal, match="X5 is not a test contact"):
        lib["win"].ai_edit("Bad", [{"op": "put_contact", "contact": "X5", "pin": "X6:1"}])
    with pytest.raises(tools.ToolRefusal, match="count is for a test contact set only"):
        lib["win"].ai_edit("Bad", [{"op": "place_item", "component": "DT04-2P", "sheet": "S", "count": 2}])


def test_bom_test_material_wire_list_and_rule_check(drawn):
    from app.database import report_queries as rq
    from app.database.net_queries import run_basic_drc
    lib = drawn
    _contact_part()
    lib["win"].ai_edit("Bench", [
        {"op": "place_item", "component": "MX-064-TP", "sheet": "S", "designation": "TP1", "count": 2},
        {"op": "put_contact", "contact": "TP1.1", "pin": "X6:2"}])
    _wire(lib, ("TP1.1", "1"), ("X5", "2"))
    material = rq.test_material_bom()
    assert [(ln.name, ln.quantity) for ln in material.lines] == [("MX-064-TP", 2.0)]
    assert [p.text for p in material.lines[0].pieces] == ["TP1.1 → X6:2", "TP1.2"]
    rows = [w for w in rq.wire_list() if "TP1.1" in (w.from_end + w.to_end)]
    assert rows and "TP1.1 (on X6:2)" in (rows[0].from_end, rows[0].to_end)
    rules = [v.rule for v in run_basic_drc(lib["sheet"])]
    assert rules.count("TEST_CONTACT_LOOSE") == 1, "TP1.2 is on no pin"
    # in a harness: in its BOM, no longer test material
    # A test contact counts as a connector when moving to a harness (§176): its wire goes along, asked first.
    lib["win"].ai_edit("Harness", [{"op": "assign_items", "items": ["TP1"], "harness": "Body", "confirm": True}])
    bom = rq.harness_bom(lib["har"])
    line = next(ln for ln in bom.lines if ln.category == "Test contacts")
    assert line.quantity == 2 and not rq.test_material_bom().lines


def test_on_a_harness_sheet(drawn):
    from app.canvas.items.harness_items import HarnessNodeItem
    from app.database import harness_queries as hq
    from app.models.project import project
    lib = drawn
    _contact_part()
    lib["win"].ai_edit("Bench", [
        {"op": "place_item", "component": "MX-064-TP", "sheet": "S", "designation": "TP1", "count": 1,
         "harness": "Body"},
        {"op": "put_contact", "contact": "TP1.1", "pin": "X6:2"}])
    hs = project.create_sheet("Body Harness", "harness", "A3", 420, 297, harness_id=lib["har"])
    offered = [r["designation"] for r in hq.placeable_connectors(hs)]
    assert "TP1.1" in offered and "TP1" in offered, "the contacts and the set (§176: a set stands for them)"
    node = hq.add_connector_node(hs, db.fetchone("SELECT id FROM component_instances WHERE designation = 'TP1.1'")["id"],
                                 100, 100)
    item = HarnessNodeItem(node)
    assert item.is_test_contact and item._sub_text() == "→ X6:2"


def test_drawn_with_a_connector_pin_end(drawn):
    """§171: a female / male test contact draws a connector's pin end; unspecified keeps the arrow tip."""
    from unittest.mock import patch

    from app.windows.dialogs import component_dialog as cd
    lib = drawn
    female = cq.create_component(Component(name="TP-F", component_type="test_contact",
                                           attributes={"gender": "female"}, pins=[ComponentPin(pin_number="1")]))
    clip = _contact_part("CLIP")
    _place_set(lib, female, "TP5", 1, 120, 200)
    _place_set(lib, clip, "TP6", 1, 150, 200)
    items = _items(lib)
    assert items["TP5.1"].contact_gender() == "female" and items["TP6.1"].contact_gender() == "unspecified"
    dlg = cd.ComponentDialog(component=cq.get_component(clip))
    dlg._tc_gender.setCurrentIndex(dlg._tc_gender.findData("male"))
    with patch.object(cd.QMessageBox, "warning"), patch.object(cd.QMessageBox, "critical"):
        dlg._accept()
    assert cq.get_component(clip).attributes["gender"] == "male"


def test_new_test_contact_parts_and_sets_use_tc(qapp, tmp_path):
    """§180: the letters are TC for new parts (TP kept where a part stores it)."""
    from app.database import instance_queries as iq
    from app.models.project import project
    project.new_project(tmp_path / "tc.dhelms", "TC")
    try:
        plain = cq.create_component(Component(name="PIN-NEW", component_type="test_contact",
                                              pins=[ComponentPin(pin_number="1")]))
        assert iq.auto_designate(plain).startswith("TC"), "the default letters"
        old = _contact_part("PIN-OLD")                   # a part that stores "TP" keeps it
        assert iq.auto_designate(old).startswith("TP")
        from app.database.library_operations import _fields
        assert ("designation_prefix", "text", "TC") in _fields("test_contact", None)
    finally:
        project.close_project(save=False)
