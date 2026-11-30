# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Phase 8c-1 — busbars and Infrastructure (design log §136): a library type
whose holes are its pins (with stud sizes), drawn as a bar with holes, in a
vehicle section (never a harness), listed under Infrastructure and in the
Infrastructure BOM, optionally in a harness BOM, and checked for current per
hole and ring terminals.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest
from PySide6.QtWidgets import QApplication

from app.database import busbars as bb
from app.database import component_queries as cq
from app.database import instance_queries as iq
from app.database import net_queries as nq
from app.database import report_queries as rq
from app.database import wire_type_queries as wtq
from app.models.component import Component, default_attributes
from app.models.instance import HarnessData, InstanceData, PlacementData, VehicleSection
from app.models.net import WireConnectionData
from app.models.project import ProjectModel


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def project(tmp_path, qapp):
    pm = ProjectModel()
    pm.new_project(tmp_path / "bb.dhelms", "Busbars")
    yield pm
    if pm.is_open:
        pm.close_project()


def _busbar(name="BB-CU-4H", holes=4, rating=100.0) -> int:
    attrs = {**default_attributes("busbar"), "num_holes": holes, "current_rating_a": rating}
    cid = cq.create_component(Component(name=name, component_type="busbar", part_number="PN-" + name,
                                        attributes=attrs))
    cq.generate_busbar_holes(cid, holes, "M8")
    return cid


def _section(name="Battery Box") -> int:
    return iq.create_vehicle_section(VehicleSection(name=name))


def _placed(cid, desig, section, sheet) -> int:
    inst = iq.create_instance(InstanceData(component_id=cid, designation=desig, vehicle_section_id=section))
    iq.create_placement(PlacementData(instance_id=inst, sheet_id=sheet, x_mm=50, y_mm=50))
    return inst


def test_holes_are_pins_with_a_stud_size(project):
    cid = _busbar(holes=3)
    pins = cq.get_pins(cid)
    assert [(p.pin_number, p.pin_name, p.stud_size) for p in pins] == [
        ("1", "Hole 1", "M8"), ("2", "Hole 2", "M8"), ("3", "Hole 3", "M8")]
    pins[1].stud_size = "M10"
    cq.save_pins(cid, pins)
    assert cq.get_pins(cid)[1].stud_size == "M10"


def test_pin_table_shows_the_stud(project):
    from PySide6.QtWidgets import QComboBox
    from app.windows.dialogs import pin_table_dialog as ptd
    cid = _busbar(holes=2)
    dlg = ptd.PinTableDialog(cid, "BB")
    assert dlg._table.horizontalHeaderItem(ptd._COL_GENDER).text() == "Stud"
    combo = dlg._table.cellWidget(0, ptd._COL_GENDER)
    assert isinstance(combo, QComboBox) and combo.currentText() == "M8"
    dlg._table.selectAll()
    dlg._bulk_gender.setCurrentText("M12")
    dlg._apply_gender_to_selected()
    dlg._save()
    assert [p.stud_size for p in cq.get_pins(cid)] == ["M12", "M12"]


def test_drawn_as_a_bar_with_holes(project):
    from app.canvas.items.placement_item import PlacementItem
    pins = cq.get_pins(_busbar(holes=4))
    item = PlacementItem(PlacementData(component_type="busbar", designation="BB1", component_name="BB"), pins=pins)
    assert item.is_busbar and item._body_rect.width() == 32.0
    assert [(p.x, p.y) for p in item.pin_points()] == [(4.0, 2.5), (12.0, 2.5), (20.0, 2.5), (28.0, 2.5)]
    assert set(item.text_rects()) == {"designation", "name"}


def test_a_busbar_is_never_in_a_harness(project):
    from app.database import harness_moves as hm
    sec = _section()
    sheet = project.create_sheet("S", "logical", "A3", 420, 297)
    inst = _placed(_busbar(), "BB1", sec, sheet)
    har = iq.create_harness(HarnessData(name="H"))
    plan = hm.check_move([inst], None, har)
    assert not plan.ok and "BB1 is a busbar" in plan.refusal_text()
    assert hm.check_move([inst], _section("Other"), None).ok


def test_boms(project):
    sec = _section()
    sheet = project.create_sheet("S", "logical", "A3", 420, 297)
    inst = _placed(_busbar(), "BB1", sec, sheet)
    infra = rq.infrastructure_bom()
    (line,) = infra.in_category("Busbars")
    assert line.part_number == "PN-BB-CU-4H" and line.quantity == 1 and "Battery Box" in line.pieces[0].text
    har = iq.create_harness(HarnessData(name="H"))
    assert not rq.harness_bom(har).in_category("Busbars")
    bb.set_bom_harness(inst, har)
    (line,) = rq.harness_bom(har).in_category("Busbars")
    assert line.pieces[0].text == "BB1 (delivered with this harness)"


def test_checks(project):
    sec = _section()
    sheet = project.create_sheet("S", "logical", "A3", 420, 297)
    cid = _busbar(rating=100.0)
    inst = _placed(cid, "BB1", sec, sheet)
    hole = cq.get_pins(cid)[0]
    ring = cq.create_component(Component(name="RING-M8", component_type="terminal", sub_type="ring", attributes={}))
    net = nq.get_or_create_net("B+", sheet)
    for amps, terminal in ((60.0, ring), (50.0, None)):
        wtq.create_wire_connection(WireConnectionData(
            net_id=net, sheet_id=sheet, to_instance_id=inst, to_pin_id=hole.id, expected_current_a=amps,
            to_terminal_id=terminal, to_terminal_source="manual" if terminal else "none"))
    found = [(v.rule, v.message) for v in nq.run_basic_drc(sheet) if v.rule.startswith("BUSBAR")]
    assert ("BUSBAR_CURRENT", "Busbar BB1 hole 1: 110 A in its wires, more than the 100 A it is rated for "
            "(BB-CU-4H).") in found
    assert sum(r == "BUSBAR_TERMINAL" for r, _m in found) == 1, "only the wire without a ring terminal"


def test_device_tree_infrastructure(project):
    from app.windows.panels.device_tree_panel import DeviceTreePanel
    sec = _section()
    sheet = project.create_sheet("S", "logical", "A3", 420, 297)
    _placed(_busbar(), "BB1", sec, sheet)
    tree = DeviceTreePanel()
    tree.reload()
    texts = [tree._tree.topLevelItem(i).text(0) for i in range(tree._tree.topLevelItemCount())]
    assert any("Infrastructure" in t for t in texts)
    infra = next(tree._tree.topLevelItem(i) for i in range(tree._tree.topLevelItemCount())
                 if "Infrastructure" in tree._tree.topLevelItem(i).text(0))
    group = infra.child(0)
    assert "Battery Box (1)" in group.text(0) and "BB1" in group.child(0).text(0)
    section_row = next(tree._tree.topLevelItem(i) for i in range(tree._tree.topLevelItemCount())
                       if tree._tree.topLevelItem(i).text(0).endswith("Battery Box"))
    assert section_row.childCount() == 0, "not listed twice"


def test_properties_for_a_busbar(project):
    from app.windows.panels.properties_panel import PropertiesPanel
    sec = _section()
    sheet = project.create_sheet("S", "logical", "A3", 420, 297)
    inst = _placed(_busbar(), "BB1", sec, sheet)
    har = iq.create_harness(HarnessData(name="H"))
    panel = PropertiesPanel()
    panel.show_instance(inst)
    items = [panel._assign_combo.itemData(i) for i in range(panel._assign_combo.count())]
    assert ("harness", har) not in items and ("section", sec) in items
    assert not panel._bom_combo.isHidden()
    panel._bom_combo.setCurrentIndex(panel._bom_combo.findData(har))
    panel._apply_changes()
    assert bb.bom_harness(inst) == har


def test_studs_travel_with_the_library(project, tmp_path):
    from app.utils import seed_importer as si
    cid = _busbar(holes=2)
    pins = cq.get_pins(cid)
    pins[0].stud_size = "M6"
    cq.save_pins(cid, pins)
    data = si.export_seed_data()
    entry = next(c for c in data["components"] if c["name"] == "BB-CU-4H")
    assert [p.get("stud_size") for p in entry["pins"]] == ["M6", "M8"]
    project.close_project()
    other = ProjectModel()
    other.new_project(tmp_path / "o.dhelms", "O")
    si.import_seed_data(data)
    new = next(c.id for c in cq.get_all_components() if c.name == "BB-CU-4H")
    assert [p.stud_size for p in cq.get_pins(new)] == ["M6", "M8"]
    other.close_project()


# ── §137: hole position and purpose, calculated rating, ring size ─────────────

def test_hole_position_and_purpose(project, tmp_path):
    from app.windows.dialogs import pin_table_dialog as ptd
    from PySide6.QtWidgets import QTableWidgetItem
    cid = _busbar(holes=3)
    dlg = ptd.PinTableDialog(cid, "BB")
    headers = [dlg._table.horizontalHeaderItem(c).text() for c in range(dlg._table.columnCount())]
    assert headers[ptd._COL_POS:] == ["Position from end (mm)", "Purpose"]
    for row, (pos, purpose) in enumerate((("20", "Main +"), ("100", ""), ("300", "Fuse feed"))):
        dlg._table.setItem(row, ptd._COL_POS, QTableWidgetItem(pos))
        dlg._table.setItem(row, ptd._COL_PURPOSE, QTableWidgetItem(purpose))
    dlg._save()
    pins = cq.get_pins(cid)
    assert [(p.position_mm, p.purpose) for p in pins] == [(20.0, "Main +"), (100.0, ""), (300.0, "Fuse feed")]

    bad = ptd.PinTableDialog(cid, "BB")
    bad._table.setItem(0, ptd._COL_POS, QTableWidgetItem("abc"))
    from unittest.mock import patch
    with patch.object(ptd.QMessageBox, "warning") as warned:
        bad._save()
    assert warned.called and cq.get_pins(cid)[0].position_mm == 20.0

    # drawn where they are, scaled to the bar; positions missing → evenly
    from app.canvas.items.placement_item import PlacementItem, busbar_hole_xs
    item = PlacementItem(PlacementData(component_type="busbar", designation="BB1", component_name="BB"), pins=pins)
    assert [p.x for p in item.pin_points()] == [4.0, 8.5, 20.0]   # 4 + 80/280 × 16, to 0.5 mm
    assert busbar_hole_xs([10.0, None, 30.0]) == [4.0, 12.0, 20.0]
    assert busbar_hole_xs([0.0, 1.0, 400.0]) == [4.0, 12.0, 20.0], "too close to tell apart: evenly"

    data = __import__("app.utils.seed_importer", fromlist=["x"]).export_seed_data()
    entry = next(c for c in data["components"] if c["name"] == "BB-CU-4H")
    assert entry["pins"][2]["position_mm"] == 300.0 and entry["pins"][2]["purpose"] == "Fuse feed"


def test_calculated_rating():
    calc = bb.calculated_rating
    base = {"cross_section_mm2": 100.0, "max_temperature_c": 115.0, "material": "Cu"}
    assert calc(base, 85.0) == 274, "30 K rise: the table's value"
    assert calc({**base, "max_temperature_c": 105.0}, 85.0) == round(274 * (20 / 30) ** 0.61)
    assert calc({**base, "mounting": "enclosed", "enclosed_factor": 0.8}, 85.0) == round(274 * 0.8)
    assert calc({**base, "material": "Al"}, 85.0) == round(274 * 0.78)
    assert calc({**base, "material": "Cu, tinned"}, 85.0) == 274
    assert calc({**base, "cross_section_mm2": 125.0}, 85.0) == 327
    assert calc({**base, "max_temperature_c": 80.0}, 85.0) == 0, "ambient above the bar's limit"
    assert bb.rating_of({**base, "current_rating_a": 250.0}, 85.0) == (250.0, False), "the datasheet first"
    assert bb.rating_of({**base, "current_rating_a": 0}, 85.0) == (274, True)
    assert bb.calculated_text({**base, "mounting": "enclosed", "enclosed_factor": 0.8}, 85.0) == \
        "Calculated: 219 A (enclosed, 85 °C)"


def test_checks_use_the_calculated_rating_and_ring_size(project):
    sec = _section()
    sheet = project.create_sheet("S", "logical", "A3", 420, 297)
    cid = _busbar(rating=0.0)                       # 100 mm², 105 °C, open air at 85 °C: 214 A
    inst = _placed(cid, "BB1", sec, sheet)
    holes = cq.get_pins(cid)
    holes[1].stud_size = "M10"
    holes[2].stud_size = "M6"
    cq.save_pins(cid, holes)
    ring = cq.create_component(Component(name="RING-M8", component_type="terminal", sub_type="ring",
                                         attributes={"inner_diameter_mm": 8.4}))
    net = nq.get_or_create_net("B+", sheet)
    for hole, amps in ((holes[0], 220.0), (holes[1], 10.0), (holes[2], 10.0)):
        wtq.create_wire_connection(WireConnectionData(
            net_id=net, sheet_id=sheet, to_instance_id=inst, to_pin_id=hole.id, expected_current_a=amps,
            to_terminal_id=ring, to_terminal_source="manual"))
    found = [(v.rule, v.message) for v in nq.run_basic_drc(sheet) if v.rule.startswith("BUSBAR")]
    assert ("BUSBAR_CURRENT", "Busbar BB1 hole 1: 220 A in its wires, more than the 214 A it is rated for "
            "(BB-CU-4H, calculated).") in found
    sizes = sorted(m for r, m in found if r == "BUSBAR_RING_SIZE")
    assert len(sizes) == 2
    assert "hole 2: its ring terminal RING-M8 (8.4 mm) is too small for the M10 stud." in sizes[0]
    assert "hole 3: its ring terminal RING-M8 (8.4 mm) is too large for the M6 stud." in sizes[1]


def test_busbar_page_calculates(project):
    from app.windows.dialogs.component_dialog import ComponentDialog
    cid = _busbar(rating=0.0)
    dlg = ComponentDialog(component=cq.get_component(cid))
    assert dlg._bb_calc.text() == "Calculated: 214 A (open air, 85 °C)"
    assert not dlg._bb_factor.isEnabled()
    dlg._bb_mounting.setCurrentIndex(dlg._bb_mounting.findData("enclosed"))
    assert dlg._bb_factor.isEnabled() and dlg._bb_calc.text() == "Calculated: 171 A (enclosed, 85 °C)"
    dlg._accept()
    attrs = cq.get_component(cid).attributes
    assert attrs["mounting"] == "enclosed" and attrs["enclosed_factor"] == 0.8 and attrs["max_temperature_c"] == 105
