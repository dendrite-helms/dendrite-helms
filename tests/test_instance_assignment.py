# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Instance assignment exclusivity (vehicle section XOR harness) and
per-placement deletion / orphaned state.
"""
import os
import sqlite3
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest
from PySide6.QtWidgets import QApplication, QComboBox

from app.database import component_queries as cq
from app.database import instance_queries as iq
from app.database.connection import db
from app.models.component import Component
from app.models.instance import (
    HarnessData, InstanceData, PlacementData, VehicleSection,
    STATE_NORMAL, STATE_ORPHANED,
)
from app.models.project import ProjectModel


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication(sys.argv)


@pytest.fixture
def project(tmp_path):
    pm = ProjectModel()
    pm.new_project(tmp_path / "assign.dhelms", "Assignment Test")
    yield pm
    if pm.is_open:
        pm.close_project()


def _component() -> int:
    return cq.create_component(Component(
        name="DT04-2P", component_type="connector", attributes={},
    ))


def _section() -> int:
    return iq.create_vehicle_section(VehicleSection(name="Engine Bay"))


def _harness() -> int:
    return iq.create_harness(HarnessData(name="Engine Harness"))


def _instance(comp_id, section_id=None, harness_id=None) -> InstanceData:
    inst = InstanceData(
        component_id=comp_id, designation=iq.auto_designate(comp_id),
        vehicle_section_id=section_id, harness_id=harness_id,
    )
    iq.create_instance(inst)
    return inst


def _place(inst_id, sheet_id, is_main=True) -> int:
    return iq.create_placement(PlacementData(
        instance_id=inst_id, sheet_id=sheet_id, is_main=is_main,
    ))


def _state(inst_id) -> str:
    return iq.get_instance(inst_id).state


# ── Section XOR harness ────────────────────────────────────────────────────────

def test_create_with_both_rejected(project):
    with pytest.raises(ValueError):
        _instance(_component(), _section(), _harness())
    assert iq.get_all_instances() == []


def test_update_to_both_rejected(project):
    sec, har = _section(), _harness()
    inst = _instance(_component(), harness_id=har)
    inst.vehicle_section_id = sec
    with pytest.raises(ValueError):
        iq.update_instance(inst)
    reloaded = iq.get_instance(inst.id)
    assert reloaded.harness_id == har
    assert reloaded.vehicle_section_id is None


def test_database_trigger_blocks_raw_sql(project):
    """The rule holds even for writes that bypass instance_queries."""
    comp, sec, har = _component(), _section(), _harness()
    with pytest.raises(sqlite3.IntegrityError):
        db.execute(
            "INSERT INTO component_instances (component_id, section_id, harness_id) "
            "VALUES (?,?,?)", (comp, sec, har),
        )
    inst = _instance(comp, section_id=sec)
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("UPDATE component_instances SET harness_id=? WHERE id=?", (har, inst.id))


def test_moving_between_section_and_harness(project):
    sec, har = _section(), _harness()
    inst = _instance(_component(), section_id=sec)
    inst.vehicle_section_id, inst.harness_id = None, har
    iq.update_instance(inst)
    assert [i.id for i in iq.get_instances_for_harness(har)] == [inst.id]
    assert iq.get_instances_for_section(sec) == []


def test_legacy_file_normalised_on_open(tmp_path):
    """A project saved before the rule, with both set, keeps the harness."""
    path = tmp_path / "legacy.dhelms"
    pm = ProjectModel()
    pm.new_project(path, "Legacy")
    comp, sec, har = _component(), _section(), _harness()
    db.execute("DROP TRIGGER trg_instance_assignment_insert")
    db.execute(
        "INSERT INTO component_instances (component_id, designation, section_id, harness_id) "
        "VALUES (?,?,?,?)", (comp, "X1", sec, har),
    )
    db.commit()
    pm.close_project()

    pm.open_project(path)
    try:
        (inst,) = iq.get_all_instances()
        assert inst.harness_id == har
        assert inst.vehicle_section_id is None
        assert iq.get_instances_for_section(sec) == []
    finally:
        pm.close_project()


def test_device_tree_lists_each_instance_once(project, qapp):
    from app.windows.panels.device_tree_panel import DeviceTreePanel, _ROLE_ID, _ROLE_TYPE

    comp, sec, har = _component(), _section(), _harness()
    in_sec = _instance(comp, section_id=sec)
    in_har = _instance(comp, harness_id=har)
    loose = _instance(comp)

    panel = DeviceTreePanel()
    panel.reload()

    seen = []

    def walk(item):
        if item.data(0, _ROLE_TYPE) == "instance":
            seen.append(item.data(0, _ROLE_ID))
        for i in range(item.childCount()):
            walk(item.child(i))

    for i in range(panel._tree.topLevelItemCount()):
        walk(panel._tree.topLevelItem(i))
    assert sorted(seen) == sorted([in_sec.id, in_har.id, loose.id])


def test_assignment_combo_round_trip(project, qapp):
    from app.windows.dialogs.instance_dialog import (
        assignment_from_combo, populate_assignment_combo,
    )
    sec, har = _section(), _harness()
    combo = QComboBox()

    populate_assignment_combo(combo)
    assert assignment_from_combo(combo) == (None, None)

    populate_assignment_combo(combo, section_id=sec)
    assert assignment_from_combo(combo) == (sec, None)

    populate_assignment_combo(combo, harness_id=har)
    assert assignment_from_combo(combo) == (None, har)


# ── Per-placement delete / orphaned state ──────────────────────────────────────

def test_deleting_last_placement_orphans_instance(project):
    sheet = project.create_sheet("S1", "logical", "A4", 210, 297)
    inst = _instance(_component())
    pl = _place(inst.id, sheet)
    assert _state(inst.id) == STATE_NORMAL

    assert iq.delete_placement(pl) == inst.id
    assert _state(inst.id) == STATE_ORPHANED
    assert iq.get_instance(inst.id) is not None   # master survives


def test_deleting_one_of_several_placements_keeps_normal(project):
    sheet = project.create_sheet("S1", "logical", "A4", 210, 297)
    inst = _instance(_component())
    first = _place(inst.id, sheet)
    _place(inst.id, sheet, is_main=False)

    iq.delete_placement(first)
    assert _state(inst.id) == STATE_NORMAL


def test_replacing_orphaned_instance_restores_normal(project):
    sheet = project.create_sheet("S1", "logical", "A4", 210, 297)
    inst = _instance(_component())
    iq.delete_placement(_place(inst.id, sheet))
    assert _state(inst.id) == STATE_ORPHANED

    _place(inst.id, sheet)
    assert _state(inst.id) == STATE_NORMAL


def test_deleting_sheet_orphans_its_instances(project):
    s1 = project.create_sheet("S1", "logical", "A4", 210, 297)
    s2 = project.create_sheet("S2", "logical", "A4", 210, 297)
    comp = _component()
    only_on_s1 = _instance(comp)
    on_both = _instance(comp)
    never_placed = _instance(comp)
    _place(only_on_s1.id, s1)
    _place(on_both.id, s1)
    _place(on_both.id, s2, is_main=False)

    project.delete_sheet(s1)
    assert _state(only_on_s1.id) == STATE_ORPHANED
    assert _state(on_both.id) == STATE_NORMAL
    assert _state(never_placed.id) == "unplaced"
