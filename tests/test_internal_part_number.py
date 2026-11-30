# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Internal part numbers (design log §140): every library component can have
one beside the manufacturer's part number — optional, unique ignoring case,
typed (numbering is left to an ERP); shown in the library and the BOMs,
carried by library export / import.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from unittest.mock import patch

import pytest
from PySide6.QtWidgets import QApplication

from app.database import component_queries as cq
from app.database import instance_queries as iq
from app.database import report_queries as rq
from app.models.component import Component
from app.models.instance import InstanceData, PlacementData, VehicleSection
from app.models.project import ProjectModel


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def project(tmp_path, qapp):
    pm = ProjectModel()
    pm.new_project(tmp_path / "ipn.dhelms", "IPN")
    yield pm
    if pm.is_open:
        pm.close_project()


def _device(name: str, ipn: str = "", pn: str = "") -> int:
    return cq.create_component(Component(name=name, component_type="device", part_number=pn,
                                         internal_part_number=ipn))


def test_unique_ignoring_case_and_optional(project):
    a = _device("ECU", " DH-0001 ")
    assert cq.get_component(a).internal_part_number == "DH-0001", "trimmed"
    _device("PUMP")
    _device("FAN")                                         # many without one
    with pytest.raises(cq.InternalPartNumberTaken, match="dh-0001 is already used by ECU"):
        _device("ECU-2", "dh-0001")
    assert cq.internal_part_number_owner("DH-0001") == "ECU"
    assert cq.internal_part_number_owner("DH-0001", exclude_id=a) is None
    pump = next(c for c in cq.get_all_components() if c.name == "PUMP")
    pump.internal_part_number = "DH-0001"
    with pytest.raises(cq.InternalPartNumberTaken):
        cq.update_component(pump)
    ecu = cq.get_component(a)
    assert ecu is not None
    cq.update_component(ecu)                                 # keeping its own: fine


def test_dialog_checks_first(project):
    from app.windows.dialogs import component_dialog as cd
    _device("ECU", "DH-0001")
    dlg = cd.ComponentDialog()
    dlg._type_combo.setCurrentIndex(next(i for i in range(dlg._type_combo.count())
                                         if dlg._type_combo.itemData(i)[0] == "device"))
    dlg._name_edit.setText("PUMP")
    dlg._ipn_edit.setText("dh-0001")
    with patch.object(cd.QMessageBox, "warning") as warned:
        dlg._accept()
    assert warned.called and "already used by ECU" in warned.call_args[0][2]
    assert not any(c.name == "PUMP" for c in cq.get_all_components())
    dlg._ipn_edit.setText("DH-0002")
    dlg._accept()
    assert next(c for c in cq.get_all_components() if c.name == "PUMP").internal_part_number == "DH-0002"


def test_in_the_boms_and_exports(project):
    from app.exports import build
    cid = _device("ECU", "DH-0001", pn="BOSCH-123")
    sec = iq.create_vehicle_section(VehicleSection(name="Cab"))
    sheet = project.create_sheet("S", "logical", "A3", 420, 297)
    inst = iq.create_instance(InstanceData(component_id=cid, designation="A1", vehicle_section_id=sec))
    iq.create_placement(PlacementData(instance_id=inst, sheet_id=sheet, x_mm=10, y_mm=10))
    (line,) = rq.infrastructure_bom().in_category("Devices")
    assert (line.part_number, line.internal_part_number) == ("BOSCH-123", "DH-0001")
    table = build.components_table(rq.infrastructure_bom())
    assert table.columns[:3] == ["Part number", "Name", "Internal P/N"]
    row = next(r for r in table.lines() if r.values[0] == "BOSCH-123")
    assert row.values[2] == "DH-0001"


def test_library_list_shows_and_finds_it(project):
    from app.windows.panels.component_browser_panel import ComponentBrowserPanel
    _device("ECU", "DH-0001")
    panel = ComponentBrowserPanel()
    panel.reload()
    items = [panel._tree.topLevelItem(i).child(j) for i in range(panel._tree.topLevelItemCount())
             for j in range(panel._tree.topLevelItem(i).childCount())]
    ecu = next(it for it in items if it.text(0).startswith("ECU"))
    assert ecu.text(0).endswith("· DH-0001")
    panel._apply_filter("dh-0001")
    assert not ecu.isHidden()


def test_travels_with_the_library_and_stays_unique(project, tmp_path):
    from app.utils import seed_importer as si
    _device("ECU", "DH-0001")
    data = si.export_seed_data()
    assert next(c for c in data["components"] if c["name"] == "ECU")["internal_part_number"] == "DH-0001"
    project.close_project()
    other = ProjectModel()
    other.new_project(tmp_path / "o.dhelms", "O")
    _device("OLD-ECU", "DH-0001")                       # the number is taken here already
    result = si.import_seed_data(data)
    ecu = next(c for c in cq.get_all_components() if c.name == "ECU")
    assert ecu.internal_part_number == "", "imported without it"
    assert result.internal_pn_left_out == ["ECU (DH-0001)"]
    assert "Internal part number left out" in result.summary()
    other.close_project()
