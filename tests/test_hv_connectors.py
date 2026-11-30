# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Phase 8b — HV connectors (design log §131): the Parts Assembly Table (rows,
a base connector with replace / hide, Copy rows from…), rows as BOM lines,
the HV Assembly export sheet, HV checks, HVIL pins, and the orange look.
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

from app.database import component_queries as cq
from app.database import hv_assembly as hva
from app.database import instance_queries as iq
from app.database import net_queries as nq
from app.database import wire_type_queries as wtq
from app.database.connection import db
from app.models.component import Component, ComponentPin
from app.models.instance import HarnessData, InstanceData
from app.models.net import WireConnectionData
from app.models.project import ProjectModel

Row = hva.AssemblyRow


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def project(tmp_path, qapp):
    pm = ProjectModel()
    pm.new_project(tmp_path / "hv.dhelms", "HV")
    yield pm
    if pm.is_open:
        pm.close_project()


def _connector(name: str, hv: bool = True, pins: int = 3, types: dict | None = None) -> int:
    return cq.create_component(Component(
        name=name, component_type="connector", sub_type="hv_connector" if hv else None, attributes={},
        pins=[ComponentPin(pin_number=str(i), pin_type=(types or {}).get(i, "signal"))
              for i in range(1, pins + 1)]))


def _wire_type(name: str, hv: bool) -> int:
    return cq.create_component(Component(name=name, component_type="wire",
                                         attributes={"voltage_class": "HV" if hv else "LV"}))


def _series():
    """HVC-SERIES (base: housing, terminal per cavity, seal per cavity) and HVC-2P based on it."""
    base = _connector("HVC-SERIES")
    hva.add_row(base, Row(role="housing", part_number="H-100", step=1))
    terminal = hva.add_row(base, Row(role="hv_terminal", part_number="T-35", per=hva.PER_CAVITY, step=2))
    seal = hva.add_row(base, Row(role="primary_seal", part_number="S-10", per=hva.PER_CAVITY, step=3))
    child = _connector("HVC-2P")
    hva.set_base(child, base)
    return base, child, terminal, seal


# ── The table ─────────────────────────────────────────────────────────────────

def test_a_connector_shows_its_base_rows_and_its_own(project):
    base, child, terminal, seal = _series()
    hva.add_row(child, Row(role="cpa", part_number="CPA-1", step=4))
    rows = hva.table(child)
    assert [(t.row.part_number, t.own, t.source) for t in rows] == [
        ("H-100", False, "HVC-SERIES"), ("T-35", False, "HVC-SERIES"),
        ("S-10", False, "HVC-SERIES"), ("CPA-1", True, "HVC-2P")]
    hva.update_row(Row(id=terminal, component_id=base, role="hv_terminal", part_number="T-50",
                       per=hva.PER_CAVITY, step=2))
    assert "T-50" in [t.row.part_number for t in hva.table(child)], "a change to the base reaches it"


def test_replace_and_hide_a_base_row(project):
    base, child, terminal, seal = _series()
    hva.replace_row(child, terminal, Row(role="hv_terminal", part_number="T-25", per=hva.PER_CAVITY, step=2))
    hva.hide_row(child, seal)
    rows = hva.table(child)
    assert [t.row.part_number for t in rows] == ["H-100", "T-25"]
    assert rows[1].replaces == "HV terminal T-35"
    shown = hva.table(child, hidden_too=True)
    assert [(t.row.part_number, t.hidden) for t in shown if not t.own] == [("H-100", False), ("S-10", True)]
    hva.hide_row(child, seal, False)
    assert "S-10" in [t.row.part_number for t in hva.table(child)]
    assert [t.row.part_number for t in hva.table(base)] == ["H-100", "T-35", "S-10"], "the base is unchanged"


def test_bases_chain_and_cannot_loop(project):
    base, child, _t, _s = _series()
    grandchild = _connector("HVC-2P-ANGLED")
    hva.set_base(grandchild, child)
    assert [t.row.part_number for t in hva.table(grandchild)] == ["H-100", "T-35", "S-10"]
    with pytest.raises(ValueError, match="circle"):
        hva.set_base(base, grandchild)
    with pytest.raises(ValueError, match="itself"):
        hva.set_base(child, child)
    with pytest.raises(ValueError, match="HV connector too"):
        hva.set_base(child, _connector("DT04-2P", hv=False))
    with pytest.raises(ValueError, match="HVC-2P is based on HVC-SERIES"):
        hva.check_delete(base)


def test_copy_rows_from_copies_once(project):
    base, child, _t, _s = _series()
    copy = _connector("HVC-3P")
    assert hva.copy_rows_from(copy, child) == 3
    hva.add_row(base, Row(role="cover", part_number="C-1", step=5))
    rows = hva.table(copy)
    assert all(t.own for t in rows) and [t.row.part_number for t in rows] == ["H-100", "T-35", "S-10"]


def test_rows_only_on_hv_connectors_and_need_a_quantity(project):
    with pytest.raises(ValueError, match="Only an HV connector"):
        hva.add_row(_connector("DT04-2P", hv=False), Row())
    with pytest.raises(ValueError, match="more than 0"):
        hva.add_row(_connector("HVC"), Row(quantity=0))


# ── BOM, export, checks ───────────────────────────────────────────────────────

def _harness_with(child: int, lv: int | None = None):
    """Harness H: X10 (child, two cavities wired with an HV wire) and optionally X11 (LV)."""
    sheet = db.lastrowid("INSERT INTO sheets (name, sheet_type) VALUES ('S', 'logical')")
    hid = iq.create_harness(HarnessData(name="H"))
    x10 = iq.create_instance(InstanceData(component_id=child, designation="X10", harness_id=hid))
    pins = cq.get_pins(child)
    hv_wire = _wire_type("WIRE-35-HV", hv=True)
    net = nq.get_or_create_net("HV+", sheet)
    for pin in pins[:2]:
        wtq.create_wire_connection(WireConnectionData(net_id=net, sheet_id=sheet, from_instance_id=x10,
                                                      from_pin_id=pin.id, wire_type_id=hv_wire))
    x11 = None
    if lv is not None:
        x11 = iq.create_instance(InstanceData(component_id=lv, designation="X11", harness_id=hid))
    return sheet, hid, x10, x11, hv_wire


def test_rows_are_bom_lines(project):
    from app.database import report_queries as rq
    _base, child, _t, _s = _series()
    _sheet, hid, x10, _x11, _w = _harness_with(child)
    lines = {ln.key: ln for ln in rq.harness_bom(hid).in_category("HV assembly parts")}
    assert {k: v.quantity for k, v in lines.items()} == {"H-100": 1, "T-35": 2, "S-10": 2}, \
        "per connector ×1, per used cavity × the 2 wired cavities"
    assert lines["T-35"].pieces[0].text.startswith("X10 (HVC-2P, 2 used cavities")
    assert hva.used_cavities(x10) == 2


def test_hv_assembly_export_sheet(project):
    from app.exports import build
    _base, child, _t, _s = _series()
    _sheet, hid, *_ = _harness_with(child)
    table = next(t for t in build.manufacturing_workbook(hid).tables if t.name == "HV Assembly")
    assert [r.values for r in table.rows] == [
        ["X10", "HVC-2P", 1, "Housing", "H-100", "", 1, ""],
        ["X10", "HVC-2P", 2, "HV terminal", "T-35", "", 2, ""],
        ["X10", "HVC-2P", 3, "Primary seal", "S-10", "", 2, ""]]


def test_hv_checks(project):
    _base, child, _t, _s = _series()
    lv = _connector("DT04-2P", hv=False, pins=2)
    sheet, _hid, x10, x11, hv_wire = _harness_with(child, lv)
    lv_wire = _wire_type("WIRE-0.5", hv=False)
    hvil_conn = _connector("HVC-IL", pins=2, types={2: "hvil"})
    hva.add_row(hvil_conn, Row(role="housing", part_number="H-IL"))
    x12 = iq.create_instance(InstanceData(component_id=hvil_conn, designation="X12"))
    net = nq.get_or_create_net("N", sheet)
    lv_pins, hvil_pins, hv_pins = cq.get_pins(lv), cq.get_pins(hvil_conn), cq.get_pins(child)
    for inst, pin, wire in ((x11, lv_pins[0], hv_wire),       # HV wire on an LV connector
                            (x10, hv_pins[2], lv_wire),       # LV wire on an HV signal cavity
                            (x12, hvil_pins[1], lv_wire)):    # LV wire on an HVIL pin: fine
        wtq.create_wire_connection(WireConnectionData(net_id=net, sheet_id=sheet, from_instance_id=inst,
                                                      from_pin_id=pin.id, wire_type_id=wire))
    found = [(v.rule, v.message.split(" (")[0]) for v in hva.hv_drc(sheet)]
    assert ("HV_ON_LV", "HV wire W003 on LV connector X11:1") in found or \
        any(r == "HV_ON_LV" and "X11:1" in m for r, m in found)
    assert any(r == "LV_ON_HV" and "X10:3" in m for r, m in found)
    assert not any("X12" in m for _r, m in found), "an HVIL pin takes an LV wire"
    assert sum(r == "LV_ON_HV" for r, _m in found) == 1


def test_hv_connector_without_table_is_warned(project):
    bare = _connector("HVC-NEW")
    sheet = db.lastrowid("INSERT INTO sheets (name, sheet_type) VALUES ('S', 'logical')")
    inst = iq.create_instance(InstanceData(component_id=bare, designation="X20"))
    from app.models.instance import PlacementData
    iq.create_placement(PlacementData(instance_id=inst, sheet_id=sheet))
    rules = [v for v in nq.run_basic_drc(sheet) if v.rule == "HV_NO_ASSEMBLY"]
    assert len(rules) == 1 and "X20" in rules[0].message and rules[0].severity == "warning"


# ── Library import / export ──────────────────────────────────────────────────

def test_tables_travel_with_the_library(project, tmp_path):
    from app.utils import seed_importer as si
    base, child, terminal, seal = _series()
    hva.replace_row(child, terminal, Row(role="hv_terminal", part_number="T-25", per=hva.PER_CAVITY, step=2))
    hva.hide_row(child, seal)
    data = si.export_seed_data()
    entry = next(c for c in data["components"] if c["name"] == "HVC-2P")["hv_assembly"]
    assert entry["based_on"] == "HVC-SERIES" and entry["hidden"] == [{"role": "primary_seal", "part_number": "S-10"}]
    assert entry["rows"][0]["replaces"] == {"role": "hv_terminal", "part_number": "T-35"}
    data["components"].reverse()                         # the base after the connector based on it
    project.close_project()
    other = ProjectModel()
    other.new_project(tmp_path / "other.dhelms", "Other")
    si.import_seed_data(data)
    cid = next(c.id for c in cq.get_all_components() if c.name == "HVC-2P")
    assert [(t.row.part_number, t.own) for t in hva.table(cid)] == [("H-100", False), ("T-25", True)]
    other.close_project()


# ── The look and the UI ───────────────────────────────────────────────────────

def test_harness_node_of_an_hv_connector_is_marked(project):
    from app.database import harness_queries as hq
    _base, child, _t, _s = _series()
    _sheet, hid, x10, *_ = _harness_with(child)
    hsheet = project.create_sheet("H", "harness", "A3", 420, 297, harness_id=hid)
    node = hq.add_connector_node(hsheet, x10, 50, 50)
    assert hq.get_node(node.id).hv


def test_assembly_tab(project, monkeypatch):
    from app.windows.dialogs import hv_assembly_row_dialog as rd
    from app.windows.panels.component_detail_panel import ComponentDetailPanel
    base, child, terminal, seal = _series()
    panel = ComponentDetailPanel()
    panel.show_component(_connector("DT04-2P", hv=False))
    assert not panel._tabs.isTabVisible(panel._tabs.indexOf(panel._asm_tab)), "LV connectors have none"
    panel.show_component(child)
    assert panel._tabs.isTabVisible(panel._tabs.indexOf(panel._asm_tab))
    assert panel._base_combo.currentText() == "HVC-SERIES"
    assert panel._asm_table.rowCount() == 3
    monkeypatch.setattr(rd.AssemblyRowDialog, "exec", lambda self: rd.AssemblyRowDialog.DialogCode.Accepted)
    monkeypatch.setattr(rd.AssemblyRowDialog, "row", lambda self: Row(role="tpa", part_number="TPA-1", step=4))
    panel._add_row()
    assert [t.row.part_number for t in hva.table(child)][-1] == "TPA-1"
    panel._asm_table.selectRow(2)                        # S-10, from the base
    assert not panel._asm_edit.isEnabled() and panel._asm_hide.isEnabled()
    panel._toggle_hidden()
    assert "S-10" not in [t.row.part_number for t in hva.table(child)]
    assert "(hidden)" in panel._asm_table.item(2, 7).text()
    panel._base_combo.setCurrentIndex(panel._base_combo.findData(None))
    panel._on_base_chosen(0)
    assert hva.base_of(child) is None and panel._asm_table.rowCount() == 1


def test_component_dialog_keeps_hv_attributes(project, qapp):
    from app.windows.dialogs.component_dialog import ComponentDialog
    cid = _connector("HVC-ATTR")
    dlg = ComponentDialog(None, component=cq.get_component(cid))
    assert dlg._hv_box.isVisibleTo(dlg) or not dlg._hv_box.isHidden()
    dlg._hv_fields["voltage_class"].setCurrentText("C")      # type: ignore[attr-defined]
    dlg._hv_fields["assembly_torque_nm"].setValue(2.5)        # type: ignore[attr-defined]
    values = dlg._hv_values()
    assert values["voltage_class"] == "C" and values["assembly_torque_nm"] == 2.5


def test_hvil_cavities_are_not_counted_per_used_cavity(project):
    """Found building the 8b demo: an HVIL cavity takes an LV terminal, not the HV terminal and seal."""
    from app.database import report_queries as rq
    base = _connector("HVC-IL-2P", pins=3, types={3: "hvil"})
    hva.add_row(base, Row(role="hv_terminal", part_number="T-35", per=hva.PER_CAVITY, step=1))
    _sheet, hid, x10, _x11, _w = _harness_with(base)
    lv = _wire_type("WIRE-0.5", hv=False)
    net = nq.get_or_create_net("IL", _sheet)
    wtq.create_wire_connection(WireConnectionData(net_id=net, sheet_id=_sheet, from_instance_id=x10,
                                                  from_pin_id=cq.get_pins(base)[2].id, wire_type_id=lv))
    assert hva.used_cavities(x10) == 2, "pins 1 and 2; the wired HVIL pin 3 not"
    (line,) = rq.harness_bom(hid).in_category("HV assembly parts")
    assert line.quantity == 2
