# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Phase 8c-3 (design log §139, §141): devices with built-in connectors and
attached cables, cable assemblies, device assemblies — the library
definitions, placing them with their parts, pre-wired locked conductors,
moving and deleting, the Device Tree, harness rules and sheets, BOMs,
checks and library export / import.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest
from PySide6.QtCore import QPointF
from PySide6.QtWidgets import QApplication

from app.database import component_queries as cq
from app.database import instance_queries as iq
from app.database import matings as mq
from app.database import net_queries as nq
from app.database import report_queries as rq
from app.database.connection import db
from app.models import device_parts as dp
from app.models.component import Component, ComponentPin
from app.models.instance import HarnessData, InstanceData, VehicleSection
from app.models.project import project


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


def _connector(name: str, n: int, gender: str) -> int:
    return cq.create_component(Component(
        name=name, component_type="connector", part_number=f"PN-{name}", attributes={"gender": gender},
        pins=[ComponentPin(pin_number=str(i), gender=gender) for i in range(1, n + 1)]))


def _cable(name: str = "CABLE-2C", n: int = 2) -> int:
    return cq.create_component(Component(name=name, component_type="cable", attributes={
        "conductors": [{"no": i, "cross_section_mm2": 0.75, "colour": c}
                       for i, c in zip(range(1, n + 1), ("BK", "RD", "BU", "GN"))]}))


@pytest.fixture
def lib(qapp, tmp_path):
    project.new_project(tmp_path / "parts.dhelms", "Parts")
    hdr = _connector("ECU-HDR-4", 4, "male")
    plug = _connector("DT06-2S", 2, "female")
    recep = _connector("DT04-2P", 2, "male")
    fit = _connector("MX-2S", 2, "female")
    cable = _cable()
    attrs = {"designation_prefix": "A", **dp.device_parts_attrs(dp.DeviceParts(
        builtin=[dp.BuiltinConnector("X1", hdr)],
        cables=[dp.AttachedCable("W1", cable, 500, plug, "X2", [dp.Lead(1, "3", "1"), dp.Lead(2, "4", "2")]),
                dp.AttachedCable("W2", cable, 300, None, "", [dp.Lead(1, "1"), dp.Lead(2, "2")])]))}
    dev = cq.create_component(Component(name="PUMP-CTRL", component_type="device", part_number="PN-PUMP",
                                        attributes=attrs, pins=[ComponentPin(pin_number=str(i)) for i in range(1, 5)]))
    asm = cq.create_component(Component(
        name="PUMP-KIT", component_type="device_assembly", internal_part_number="DH-0042",
        attributes={"designation_prefix": "A", **dp.device_assembly_attrs(dp.DeviceAssembly(
            dev, [dp.Fitted("W2", fit, "X3", {1: "1", 2: "2"})]))}))
    ca = cq.create_component(Component(
        name="CA-DT-1500", component_type="cable_assembly", part_number="PN-CA",
        attributes={"designation_prefix": "W", **dp.cable_assembly_attrs(dp.CableAssembly(
            cable, 1500, recep, plug, [dp.Lead(1, "1", "1"), dp.Lead(2, "2", "2")]))}))
    sec = iq.create_vehicle_section(VehicleSection(name="Engine"))
    har = iq.create_harness(HarnessData(name="Body"))
    sheet = project.create_sheet("S", "logical", "A3", 420, 297)
    from app.windows.main_window import MainWindow
    win = MainWindow()
    win._on_project_opened()
    win._open_sheet(sheet)
    yield {"win": win, "sheet": sheet, "dev": dev, "asm": asm, "ca": ca, "sec": sec, "har": har,
           "hdr": hdr, "plug": plug, "recep": recep, "fit": fit, "cable": cable}
    if project.is_open:
        project.close_project(save=False)
    win.close()


def _place(lib, component_id: int, desig: str, x: float, y: float, section=None, harness=None) -> int:
    from unittest.mock import patch

    from app.windows.dialogs import instance_dialog as idl
    inst = InstanceData(component_id=component_id, designation=desig, vehicle_section_id=section,
                        harness_id=harness)
    with patch.object(idl.InstanceDialog, "exec", lambda self: idl.InstanceDialog.DialogCode.Accepted), \
            patch.object(idl.InstanceDialog, "build_instance", lambda self: inst):
        lib["win"]._on_component_placed(component_id, x, y)
    return db.fetchone("SELECT id FROM component_instances WHERE designation = ?", (desig,))["id"]


def _parts(parent: int) -> dict[str, dict]:
    return {r["designation"]: dict(r) for r in db.fetchall(
        "SELECT id, designation, part_role, section_id, harness_id FROM component_instances "
        "WHERE parent_instance_id = ?", (parent,))}


def _items(lib):
    from app.canvas.items.placement_item import PlacementItem
    return {it.placement_data.designation: it for it in lib["win"]._scene.items() if isinstance(it, PlacementItem)}


# ── Library ───────────────────────────────────────────────────────────────────

def test_configuration_numbers():
    b = [dp.BuiltinConnector("X1", 1)]
    plug = dp.AttachedCable("W1", 1, 100, 2, "X2")
    leads = dp.AttachedCable("W2", 1, 100, None)
    assert dp.configuration(dp.DeviceParts()) == ""
    assert dp.configuration(dp.DeviceParts(b)) == "1"
    assert dp.configuration(dp.DeviceParts([], [plug])) == "2"
    assert dp.configuration(dp.DeviceParts([], [leads])) == "3"
    assert dp.configuration(dp.DeviceParts(b, [plug])) == "4"
    assert dp.configuration(dp.DeviceParts(b, [leads])) == "5"
    assert dp.configuration(dp.DeviceParts(b, [plug, leads])) == "4 and 5"
    assert dp.configuration_text(dp.DeviceParts(b, [plug, leads])).startswith("4 and 5 — 1 built-in connector")


# ── Placing ───────────────────────────────────────────────────────────────────

def test_a_device_comes_with_its_parts(lib):
    a1 = _place(lib, lib["dev"], "A1", 60, 80, section=lib["sec"])
    parts = _parts(a1)
    assert set(parts) == {"A1-X1", "A1-X2"}
    assert parts["A1-X1"]["part_role"] == "builtin" and parts["A1-X2"]["part_role"] == "cable_end"
    assert all(p["section_id"] == lib["sec"] for p in parts.values())
    assert set(_items(lib)) >= {"A1", "A1-X1", "A1-X2"}
    owned = db.fetchall("SELECT id, to_instance_id FROM wire_connections WHERE owner_instance_id = ?", (a1,))
    assert len(owned) == 4, "2 conductors to A1-X2, 2 flying leads"
    assert sum(r["to_instance_id"] == parts["A1-X2"]["id"] for r in owned) == 2
    assert {r["name"] for r in db.fetchall("SELECT name FROM cables WHERE owner_instance_id = ?", (a1,))} == \
        {"A1-W1", "A1-W2"}
    segs = nq.get_wire_segments_for_sheet(lib["sheet"])
    assert len(segs) == 4 and all(s.locked for s in segs)

    # renamed with its parent
    inst = iq.get_instance(a1)
    assert inst is not None
    inst.designation = "A7"
    iq.update_instance(inst)
    assert set(_parts(a1)) == {"A7-X1", "A7-X2"}
    assert {r["name"] for r in db.fetchall("SELECT name FROM cables WHERE owner_instance_id = ?", (a1,))} == \
        {"A7-W1", "A7-W2"}


def test_pre_wired_conductors_are_locked(lib):
    from app.canvas.items.wire_item import WireItem
    from app.models.net import Point
    _place(lib, lib["dev"], "A1", 60, 80, section=lib["sec"])
    seg = nq.get_wire_segments_for_sheet(lib["sheet"])[0]
    mid = seg.points[len(seg.points) // 2]
    assert nq.split_wire_gap(seg.id, mid.x, mid.y) is None
    assert nq.delete_wire_leg(seg.id, 0) is None
    p, q = Point(mid.x - 5, mid.y - 5), Point(mid.x + 5, mid.y + 5)
    assert nq.split_wires_along(lib["sheet"], p, q)[0] == 0
    scene = lib["win"]._scene
    wire = next(it for it in scene.items() if isinstance(it, WireItem) and it.segment_id == seg.id)
    scene.clearSelection()
    wire.setSelected(True)
    scene.delete_selected()
    assert any(s.id == seg.id for s in nq.get_wire_segments_for_sheet(lib["sheet"])), "not deleted"

    # a wire drawn from a flying lead's loose end: separate, joined by a junction
    lead = next(s for s in nq.get_wire_segments_for_sheet(lib["sheet"])
                if db.fetchone("SELECT to_instance_id FROM wire_connections WHERE id = ?",
                               (s.connection_id,))["to_instance_id"] is None)
    end = lead.points[-1]
    scene.wire_drawn.emit([end, Point(end.x - 20, end.y)])
    after = nq.get_wire_segments_for_sheet(lib["sheet"])
    assert len(after) == 5 and next(s for s in after if s.id == lead.id).points == lead.points
    assert any(abs(x - end.x) < 0.01 and abs(y - end.y) < 0.01 for _j, x, y in nq.get_junctions(lib["sheet"]))
    new = next(s for s in after if not s.locked)
    assert new.net_id == next(s for s in after if s.id == lead.id).net_id, "one net through the junction"


def test_parts_move_with_their_device(lib):
    from app.canvas.move_session import MoveSession
    _place(lib, lib["dev"], "A1", 60, 80, section=lib["sec"])
    items = _items(lib)
    dev, x1 = items["A1"], items["A1-X1"]
    before = x1.pos()
    scene = lib["win"]._scene
    scene.clearSelection()
    dev.setSelected(True)
    session = MoveSession(scene, dev)
    dev.setPos(dev.pos() + QPointF(20, 10))
    session.update()
    assert x1.pos() == before + QPointF(20, 10)
    lead = next(w for w, _pts in session.wires if w.segment.locked
                and db.fetchone("SELECT to_instance_id FROM wire_connections WHERE id = ?",
                                (w.segment.connection_id,))["to_instance_id"] is None)
    result = session.finish()
    assert x1 in result.placements
    assert lead.segment.points[-1].x == pytest.approx(session.wires[[w for w, _p in session.wires].index(lead)][1][-1].x + 20)


def test_deleting_takes_parts_and_conductors(lib):
    a1 = _place(lib, lib["dev"], "A1", 60, 80, section=lib["sec"])
    iq.delete_instance(a1)
    assert not db.fetchall("SELECT id FROM component_instances")
    assert not nq.get_wire_segments_for_sheet(lib["sheet"])
    assert not db.fetchall("SELECT id FROM cables")


def test_deleting_the_instance_on_the_sheet(lib):
    a1 = _place(lib, lib["dev"], "A1", 60, 80, section=lib["sec"])
    lib["win"]._delete_placements([_items(lib)["A1"].placement_id])
    assert not db.fetchall("SELECT id FROM placements")
    assert not nq.get_wire_segments_for_sheet(lib["sheet"])
    assert set(_parts(a1)) == {"A1-X1", "A1-X2"}, "the items stay (orphaned)"


def test_device_tree_nests_the_parts(lib):
    a1 = _place(lib, lib["dev"], "A1", 60, 80, section=lib["sec"])
    tree = lib["win"]._device_tree_panel
    tree.reload()
    row = tree._find_instance_item(a1)
    assert row is not None
    texts = [row.child(i).text(0) for i in range(row.childCount())]
    assert any("A1-X1" in t and "(built-in)" in t for t in texts)
    assert any("A1-X2" in t and "(cable end)" in t for t in texts)
    assert "Configuration 4 and 5" in row.toolTip(0)
    sec_row = tree._find_section_item(lib["sec"])
    assert sec_row is not None and sec_row.childCount() == 1, "the parts only under A1"


# ── Cable assemblies ─────────────────────────────────────────────────────────

def test_cable_assembly(lib):
    from app.database import harness_queries as hq
    w5 = _place(lib, lib["ca"], "W5", 100, 150, harness=lib["har"])
    parts = _parts(w5)
    assert set(parts) == {"W5-X1", "W5-X2"} and all(p["harness_id"] == lib["har"] for p in parts.values())
    assert not db.fetchall("SELECT id FROM placements WHERE instance_id = ?", (w5,)), "no symbol of its own"
    assert iq.get_instance(w5).state == "normal"
    owned = db.fetchall("SELECT from_instance_id, to_instance_id FROM wire_connections WHERE owner_instance_id = ?",
                        (w5,))
    assert len(owned) == 2 and all(r["from_instance_id"] == parts["W5-X1"]["id"]
                                   and r["to_instance_id"] == parts["W5-X2"]["id"] for r in owned)

    bom = rq.harness_bom(lib["har"])
    (line,) = bom.in_category("Cable assemblies")
    assert line.part_number == "PN-CA" and line.pieces[0].text == "W5  (1500 mm)"
    assert not bom.in_category("Connectors") and not bom.in_category("Wires") and not bom.in_category("Cables")
    assert not rq.wire_list(lib["har"])

    hsheet = project.create_sheet("Body", "harness", "A3", 420, 297, harness_id=lib["har"])
    a = hq.add_connector_node(hsheet, parts["W5-X1"]["id"], 50, 100)
    b = hq.add_connector_node(hsheet, parts["W5-X2"]["id"], 300, 100)
    seg = hq.add_segment(a.id, b.id)
    hq.set_segment_length(seg.id, 1720)
    (v,) = [v for v in hq.harness_drc(hsheet) if v.rule == "ASSEMBLY_LENGTH"]
    assert "W5 (CA-DT-1500) is 1500 mm, its route 1720 mm: it does not reach" in v.message
    hq.set_segment_length(seg.id, 1502)
    assert not [v for v in hq.harness_drc(hsheet) if v.rule == "ASSEMBLY_LENGTH"]

    # its ends go with it, never alone
    from app.database import harness_moves as hm
    plan = hm.check_move([parts["W5-X1"]["id"]], None, None)
    assert not plan.ok and "W5-X1 is part of W5" in plan.refusal_text()
    assert plan.refusal_text() == "W5-X1 is part of W5: move that instead", \
        "said alone — not its own conductors as wires to cut (§144)"


def test_cable_assembly_on_its_own_in_the_infrastructure_bom(lib):
    _place(lib, lib["ca"], "W6", 100, 150)
    (line,) = rq.infrastructure_bom().in_category("Cable assemblies")
    assert line.pieces[0].text.startswith("W6")


# ── Device assemblies ────────────────────────────────────────────────────────

def test_device_assembly(lib):
    from app.exports import build
    a2 = _place(lib, lib["asm"], "A2", 60, 80, section=lib["sec"])
    inst = iq.get_instance(a2)
    assert inst is not None and inst.component_id == lib["dev"] and inst.assembly_component_id == lib["asm"]
    parts = _parts(a2)
    assert parts["A2-X3"]["part_role"] == "fitted"
    fitted_ends = db.fetchall("SELECT to_instance_id FROM wire_connections WHERE owner_instance_id = ? "
                              "AND to_instance_id = ?", (a2, parts["A2-X3"]["id"]))
    assert len(fitted_ends) == 2, "the open-end cable's conductors now end in the fitted connector"
    assert _items(lib)["A2-X3"]._name_text == "MX-2S  · fitted"

    bom = rq.infrastructure_bom()
    (line,) = bom.in_category("Device assemblies")
    assert line.name == "PUMP-KIT" and line.internal_part_number == "DH-0042"
    names = {ln.name for ln in bom.in_category("Device assembly parts")}
    assert {"PUMP-CTRL", "MX-2S"} <= names
    assert not bom.in_category("Devices"), "ordered as its parts"
    table = next(t for t in build.infrastructure_workbook().tables if t.name == "Device Assemblies")
    assert table.rows[0].values[0] == "A2  PUMP-KIT  (DH-0042)"


# ── Checks, harness sheets ───────────────────────────────────────────────────

def test_no_wire_into_a_devices_connector_and_its_cable_on_harness_sheets(lib):
    from PySide6.QtCore import QPointF

    from app.canvas.items.wire_item import WireItem
    from app.database import harness_queries as hq
    from app.models.net import Point
    a1 = _place(lib, lib["dev"], "A1", 60, 80, section=lib["sec"])
    parts = _parts(a1)
    scene = lib["win"]._scene
    pin = next(h for h in scene.pin_hits() if h.instance_id == parts["A1-X1"]["id"])

    def wires():
        return [it for it in scene.items() if isinstance(it, WireItem) and not it.segment.locked]

    # drawing a wire into the device's own connector is refused (§146): started there, or ended there
    scene.wire_drawn.emit([Point(pin.x, pin.y), Point(pin.x, pin.y + 30)])
    scene.wire_drawn.emit([Point(pin.x + 40, pin.y + 30), Point(pin.x, pin.y)])
    assert wires() == []
    tool = scene._get_wire_tool()
    tool.activate()
    said = []
    scene.status_message.connect(said.append)
    assert tool.on_mouse_press(QPointF(pin.x, pin.y), 2.5) is None and tool._points == []
    assert said[-1] == ("Not drawn there: A1-X1 is the built-in connector of A1 — a wire cannot go into it. "
                        "Snap a mating connector onto it and draw the wire to that one.")
    tool.deactivate()
    assert not [v for v in nq.run_basic_drc(lib["sheet"]) if v.rule == "DEVICE_PIN_WIRED"]

    # one that got there anyway (an older drawing, a move) is found by the check
    scene.wire_drawn.emit([Point(pin.x + 40, pin.y + 30), Point(pin.x + 40, pin.y)])
    wire = wires()[0]
    wire.segment.points[-1] = Point(pin.x, pin.y)
    nq.update_wire_segment_points(wire.segment_id, wire.segment.points)
    wire.update_points(wire.segment)
    lib["win"]._sync_wires()
    found = [(v.severity, v.message) for v in nq.run_basic_drc(lib["sheet"]) if v.rule == "DEVICE_PIN_WIRED"]
    assert len(found) == 1 and found[0][0] == "error"
    assert found[0][1].startswith("A1-X1 (built-in connector of A1) has ")
    assert found[0][1].endswith(" drawn into it: a wire cannot go into a connector that is part of A1 — snap a "
                                "mating connector onto it and move the wire to that one.")

    # the harness connector X10 mated with A1-X2: on the harness sheet, A1's cable as a locked line
    x10 = iq.create_instance(InstanceData(component_id=lib["recep"], designation="X10", harness_id=lib["har"]))
    pa, pb = (db.fetchone("SELECT id FROM placements WHERE instance_id = ?", (parts["A1-X2"]["id"],))["id"], None)
    from app.models.instance import PlacementData
    iq.create_placement(PlacementData(instance_id=x10, sheet_id=lib["sheet"], x_mm=300, y_mm=200))
    pb = db.fetchone("SELECT id FROM placements WHERE instance_id = ?", (x10,))["id"]
    mq.set_sheet_pairs(lib["sheet"], [(pa, pb)])
    hsheet = project.create_sheet("Body", "harness", "A3", 420, 297, harness_id=lib["har"])
    assert a1 in {r["instance_id"] for r in hq.placeable_references(hsheet)}
    dev_node = hq.add_reference_node(hsheet, a1, 50, 100)
    conn_node = hq.add_connector_node(hsheet, x10, 200, 100)
    assert hq.device_cables(hsheet) == [(dev_node.id, conn_node.id, "A1-W1  🔒 500 mm")]


# ── The Parts dialog, library files ──────────────────────────────────────────

def test_parts_dialog(lib):
    from unittest.mock import patch

    from app.windows.dialogs import parts_dialog as pd
    comp = cq.get_component(lib["dev"])
    assert comp is not None
    dlg = pd.PartsDialog(comp)
    assert dlg._builtin.rowCount() == 1 and dlg._cables_t.rowCount() == 2
    assert dlg._leads.rowCount() == 2, "the first cable's conductors shown"
    dlg._add_builtin(None)
    assert pd._cell(dlg._builtin, 1, 0) == "X4", "the next free slot (X1–X3 taken)"
    with patch.object(pd.QMessageBox, "warning") as warned:
        dlg._save()
    assert warned.called and "slot and a connector" in warned.call_args[0][2]
    combo = dlg._builtin.cellWidget(1, 1)
    combo.setCurrentIndex(combo.findData(lib["fit"]))
    dlg._save()
    parts = dp.device_parts(cq.get_component(lib["dev"]).attributes)
    assert [b.slot for b in parts.builtin] == ["X1", "X4"]
    assert [ld.end_pin for ld in parts.cables[0].leads] == ["1", "2"], "leads kept"

    assert cq.parts_users(lib["fit"]) == ["PUMP-CTRL", "PUMP-KIT"]
    from app.windows.panels.component_browser_panel import delete_refusal
    assert "part of PUMP-CTRL, PUMP-KIT" in delete_refusal(lib["fit"]), "refused before asking (§144)"
    assert delete_refusal(lib["asm"]) == "", "PUMP-KIT itself is no one's part"


def test_definitions_travel_by_name(lib, tmp_path):
    from app.models.project import ProjectModel
    from app.utils import seed_importer as si
    data = si.export_seed_data()
    entry = next(c for c in data["components"] if c["name"] == "PUMP-CTRL")
    assert entry["attributes"]["builtin_connectors"] == [{"slot": "X1", "connector": "ECU-HDR-4"}]
    project.close_project(save=False)
    other = ProjectModel()
    other.new_project(tmp_path / "o.dhelms", "O")
    si.import_seed_data(data)
    ids = {c.name: c.id for c in cq.get_all_components()}
    parts = dp.device_parts(cq.get_component(ids["PUMP-CTRL"]).attributes)
    assert parts.builtin[0].connector_id == ids["ECU-HDR-4"]
    assert parts.cables[0].end_connector_id == ids["DT06-2S"]
    da = dp.device_assembly(cq.get_component(ids["PUMP-KIT"]).attributes)
    assert da.device_id == ids["PUMP-CTRL"] and da.fitted[0].connector_id == ids["MX-2S"]
    ca = dp.cable_assembly(cq.get_component(ids["CA-DT-1500"]).attributes)
    assert (ca.end_a_id, ca.end_b_id) == (ids["DT04-2P"], ids["DT06-2S"])
    other.close_project()
