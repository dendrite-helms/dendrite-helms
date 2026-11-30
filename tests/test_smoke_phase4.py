# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Smoke test for the assembled Phase 1-4 tree: exercises the full write/read
round trip through project, component, instance, placement, and net layers
against a fresh SQLite-backed project.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest

from app.models.project import ProjectModel
from app.models.component import Component, ComponentPin
from app.models.instance import VehicleSection, HarnessData, InstanceData, PlacementData
from app.models.net import WireSegmentData, Point
from app.database import component_queries as cq
from app.database import instance_queries as iq
from app.database import net_queries as nq


@pytest.fixture
def project(tmp_path):
    pm = ProjectModel()
    pm.new_project(tmp_path / "smoke.dhelms", "Smoke Test")
    yield pm
    pm.close_project()


def test_project_and_sheet(project):
    assert project.is_open
    sheet_id = project.create_sheet("Sheet 1", "logical", "A4", 210, 297)
    sheets = project.get_sheets()
    assert len(sheets) == 1
    assert sheets[0]["id"] == sheet_id


def test_component_with_pins(project):
    comp = Component(
        id=None, name="Deutsch DT04-2P", component_type="connector",
        sub_type=None, manufacturer="Deutsch", part_number="DT04-2P",
        description="2-way plug", attributes={"cavities": 2}, pins=[], symbols=[],
    )
    comp_id = cq.create_component(comp)
    assert comp_id > 0

    for num, name in [("1", "A"), ("2", "B")]:
        pin = ComponentPin(
            id=None, component_id=comp_id, pin_number=num, pin_name=name,
            gender="female", pin_type=None, x_offset_mm=0.0, y_offset_mm=0.0,
        )
        cq.create_pin(pin)

    pins = cq.get_pins(comp_id)
    assert len(pins) == 2

    all_comps = cq.get_all_components()
    assert any(c.id == comp_id for c in all_comps)


def test_instance_placement_and_designation(project):
    sheet_id = project.create_sheet("Sheet 1", "logical", "A4", 210, 297)

    comp = Component(
        id=None, name="Deutsch DT04-2P", component_type="connector",
        sub_type=None, manufacturer="Deutsch", part_number="DT04-2P",
        description="2-way plug", attributes={"cavities": 2}, pins=[], symbols=[],
    )
    comp_id = cq.create_component(comp)

    section = VehicleSection(id=None, name="Engine Bay", description=None, sort_order=0)
    iq.create_vehicle_section(section)

    harness = HarnessData(id=None, name="Engine Harness", description=None, sort_order=0)
    harness_id = iq.create_harness(harness)

    designation = iq.auto_designate(comp_id)
    assert designation

    inst = InstanceData(
        id=None, component_id=comp_id, component_name=comp.name,
        component_type=comp.component_type, sub_type=comp.sub_type,
        # A connector terminating a harness belongs to the harness only —
        # section and harness assignment are mutually exclusive.
        designation=designation, vehicle_section_id=None,
        harness_id=harness_id, location_description=None,
        state="unplaced", attributes={},
    )
    inst_id = iq.create_instance(inst)
    assert inst_id > 0

    placement = PlacementData(
        id=None, instance_id=inst_id, sheet_id=sheet_id, slot_index=0,
        x_mm=10.0, y_mm=20.0, rotation=0, is_main=True,
        component_name=comp.name, component_type=comp.component_type,
        sub_type=comp.sub_type, designation=designation,
        symbol_width_mm=12.0, symbol_height_mm=8.0, dxf_data=None, pin_coverage=None,
    )
    placement_id = iq.create_placement(placement)
    assert placement_id > 0

    placements = iq.get_placements_for_sheet(sheet_id)
    assert len(placements) == 1
    assert placements[0].designation == designation

    # Regression: main_window._load_sheet_items() looks up pins via
    # pl.component_id after reloading a sheet's placements from the DB.
    assert placements[0].component_id == comp_id
    reloaded_pins = cq.get_pins(placements[0].component_id)
    assert len(reloaded_pins) == 0  # this component was created with no pins

    all_instances = iq.get_all_instances()
    assert any(i.id == inst_id for i in all_instances)

    used = iq.all_used_designations()
    assert designation in used


def test_placement_transform_persists_and_survives_move(project):
    sheet_id = project.create_sheet("Sheet 1", "logical", "A4", 210, 297)

    comp = Component(
        id=None, name="Test Connector", component_type="connector",
        sub_type=None, manufacturer="", part_number="", description="",
        attributes={}, pins=[], symbols=[],
    )
    comp_id = cq.create_component(comp)
    designation = iq.auto_designate(comp_id)
    inst = InstanceData(
        id=None, component_id=comp_id, component_name=comp.name,
        component_type=comp.component_type, sub_type=comp.sub_type,
        designation=designation, vehicle_section_id=None, harness_id=None,
        location_description=None, state="unplaced", attributes={},
    )
    inst_id = iq.create_instance(inst)

    placement = PlacementData(
        id=None, instance_id=inst_id, sheet_id=sheet_id, x_mm=5.0, y_mm=5.0,
        component_name=comp.name, component_type=comp.component_type,
        designation=designation,
    )
    placement_id = iq.create_placement(placement)

    iq.update_placement_transform(placement_id, rotation=90.0, mirror_x=True, mirror_y=False)
    reloaded = iq.get_placements_for_sheet(sheet_id)[0]
    assert reloaded.rotation == 90.0
    assert reloaded.mirror_x is True
    assert reloaded.mirror_y is False

    # Regression: dragging a placement (position-only update) must not
    # silently reset its rotation/mirror state back to defaults.
    iq.update_placement_position(placement_id, x=50.0, y=60.0)
    reloaded = iq.get_placements_for_sheet(sheet_id)[0]
    assert reloaded.x_mm == 50.0
    assert reloaded.y_mm == 60.0
    assert reloaded.rotation == 90.0
    assert reloaded.mirror_x is True


def test_net_and_wire_segment(project):
    sheet_id = project.create_sheet("Sheet 1", "logical", "A4", 210, 297)

    net_id = nq.get_or_create_net("GND", sheet_id)
    assert net_id > 0

    seg = WireSegmentData(
        id=None, sheet_id=sheet_id, connection_id=None, net_id=net_id,
        net_name="GND", points=[Point(0.0, 0.0), Point(10.0, 0.0)],
    )
    seg_id = nq.create_wire_segment(seg)
    assert seg_id > 0

    segments = nq.get_wire_segments_for_sheet(sheet_id)
    assert len(segments) == 1

    nets = nq.get_nets_for_sheet(sheet_id)
    assert any(n.id == net_id for n in nets)
