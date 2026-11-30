# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Phase 7b — BOMs, wire list and segment report (design log section 98; the
decisions in section 90). Fixture: test_harness_sheet — X1 (4 pins), X2 and
X3 (2 pins) in Engine Harness; wires X1:1 → X2:1, X1:2 → X3:1 and the jumper
X1:3 → X1:4; the topology X1 —S1— BP1 —S2— X2, BP1 —S3— X3.
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest

from app.database import accessory_queries as aq
from app.database import component_queries as cq
from app.database import harness_queries as hq
from app.database import instance_queries as iq
from app.database import report_queries as rq
from app.database import wire_type_queries as wtq
from app.database.connection import db
from app.models.component import Component, TerminalGroup, TerminalGroupEntry, TerminalGroupSeal

from test_accessories import _acc
from test_harness_sheet import _build_topology, win  # noqa: F401
from test_wire_pin_links import qapp  # noqa: F401


def _comp(name, ctype, pn="", **attrs):
    return cq.create_component(Component(id=None, name=name, component_type=ctype, sub_type=None,
                                         manufacturer="", part_number=pn, description="", pins=[],
                                         symbols=[], attributes=attrs))


@pytest.fixture
def h(win):
    t = _build_topology(win)
    for key, length in (("s1", 500), ("s2", 800), ("s3", 300)):
        hq.set_segment_length(t[key].id, length)
    t["W10"] = _comp("WIRE-1.0-RD", "wire", "FLRY-1.0-RD", cross_section_mm2=1.0, outer_diameter_mm=1.9,
                     color="RD")
    t["W05"] = _comp("WIRE-0.5-BK", "wire", "", cross_section_mm2=0.5, color="BK")   # no OD
    t["H"] = win.ids["H"]
    return t


def _line(bom, category, key):
    return next((ln for ln in bom.lines if ln.category == category and ln.key == key), None)


# ── Harness BOM ───────────────────────────────────────────────────────────────

def test_connectors_and_wires_per_type_with_total_length(win, h):
    wtq.set_wire_type(win.ids["w12"], h["W10"])
    wtq.set_wire_type(win.ids["w13"], h["W10"])
    wtq.set_wire_type(win.ids["jumper"], h["W05"])
    bom = rq.harness_bom(h["H"])
    assert bom.title == "Harness BOM — Engine Harness"
    conn = [ln for ln in bom.lines if ln.category == "Connectors"]
    assert sorted((ln.key, ln.quantity) for ln in conn) == [("DT04-2P", 2), ("DT06-4S", 1)]
    red = _line(bom, "Wires", "FLRY-1.0-RD")          # by part number
    assert (red.quantity, red.unit) == (1300 + 800, "mm")     # 500+800 and 500+300
    assert [p.quantity for p in red.pieces] == [1300, 800]
    black = _line(bom, "Wires", "WIRE-0.5-BK")         # no part number: by name
    assert black.quantity == 200, "the jumper at its default length"


def test_end_allowance_and_length_unit(win, h):
    wtq.set_wire_type(win.ids["w12"], h["W10"])
    db.set_project_setting("wire_end_allowance_mm", "10")
    db.set_project_setting("bom_length_unit", "m")
    red = _line(rq.harness_bom(h["H"]), "Wires", "FLRY-1.0-RD")
    assert (red.quantity, red.unit) == (1.32, "m"), "1300 mm + 2 × 10 mm"
    assert "2 × 10 mm" in red.pieces[0].text


def test_unknown_lengths_and_untyped_wires_are_noted(win, h):
    wtq.set_wire_type(win.ids["w12"], h["W10"])
    wtq.set_wire_type(win.ids["w13"], h["W10"])
    hq.set_segment_length(h["s3"].id, None)            # X1 → X3 has no length now
    bom = rq.harness_bom(h["H"])
    red = _line(bom, "Wires", "FLRY-1.0-RD")
    assert red.quantity == 1300 and red.note == "+ 1 wire without length" and red.warn
    untyped = _line(bom, "Wires", "(no wire type)")
    assert untyped.note == "1 wire without a wire type" and untyped.quantity == 200


def test_terminals_seals_and_cavity_plugs(win, h):
    term = _comp("TERM-T", "terminal", "T-123", min_cross_section_mm2=0.35, max_cross_section_mm2=1.5)
    group = cq.create_terminal_group(TerminalGroup(
        name="GRP-T", cavity_plug_part_num="PLUG-9",
        entries=[TerminalGroupEntry(terminal_component_id=term, min_cross_section_mm2=0.35,
                                    max_cross_section_mm2=1.5)],
        seals=[TerminalGroupSeal(min_wire_diameter_mm=1.5, max_wire_diameter_mm=2.2,
                                 seal_part_number="SEAL-A")]))
    x2 = iq.get_instance(win.ids["X2"])            # X2 and X3 are the same part: both get the group
    cq.set_pins_terminal_group([p.id for p in cq.get_pins(x2.component_id)], group)
    x1 = iq.get_instance(win.ids["X1"])
    cq.set_pins_terminal_group([p.id for p in cq.get_pins(x1.component_id)][:1], group)
    wtq.set_wire_type(win.ids["w12"], h["W10"])        # X1:1 → X2:1, OD 1.9: both ends sealed
    wtq.set_wire_type(win.ids["w13"], h["W05"])        # no OD, X1:2 has no group
    bom = rq.harness_bom(h["H"])
    t = _line(bom, "Terminals", "T-123")
    assert t.quantity == 3 and {p.text.split(" ")[0] for p in t.pieces} == {"X1:1", "X2:1", "X3:1"}
    none = _line(bom, "Terminals", "(no terminal)")
    assert none.quantity == 3 and none.note == "3 wire ends without a terminal"   # X1:2, X1:3, X1:4
    assert _line(bom, "Seals", "SEAL-A").quantity == 2, "X1:1 and X2:1, wire Ø 1.9 mm"
    assert _line(bom, "Seals", "(seal: diameter missing)").quantity == 1, "X3:1: its wire has no Ø"
    plug = _line(bom, "Cavity plugs", "PLUG-9")
    assert plug.quantity == 2 and {p.text for p in plug.pieces} == {"X2:2", "X3:2"}, "the empty cavities"
    # A sealed cavity on a wire without outer diameter: flagged, not dropped.
    wtq.set_wire_type(win.ids["w12"], h["W05"])
    missing = _line(rq.harness_bom(h["H"]), "Seals", "(seal: diameter missing)")
    assert missing.quantity == 3 and missing.warn


def test_accessories_total_with_pieces_nested(win, h):
    from test_accessories import _span
    t = dict(h)
    t["sheet"] = win.ids["hsheet"]
    t["conduit"] = _acc("CONDUIT-R13", "conduit", inner_diameter_mm=13.0, outer_diameter_mm=16.0)
    t["tape"] = _acc("TAPE-R19", "tape", overlap_pct=50.0)
    clamp = _acc("CLAMP-R", "clamp")
    _span(t, "s1", 0.2, "s2", 0.75)                    # 1300 − 100 − 200 = 1000
    _span(t, "s3", 0.0, "s3", 0.5)                     # 150
    _span(t, "s1", 0.0, "s1", 0.4, comp="tape", layers=2)
    aq.create_point(t["sheet"], clamp, h["s1"].id, h["n1"].id, 0.5)
    aq.create_point(t["sheet"], clamp, h["s2"].id, h["n2"].id, 0.5)
    bom = rq.harness_bom(h["H"])
    c = _line(bom, "Accessories", "CONDUIT-R13")
    assert (c.quantity, c.unit) == (1150, "mm")
    assert [(p.text, p.quantity) for p in c.pieces] == [("S1 → BP1 → S2", 1000), ("S3", 150)]
    assert _line(bom, "Accessories", "TAPE-R19").quantity == 200 * 1.5 * 2
    assert _line(bom, "Accessories", "CLAMP-R").quantity == 2


# ── Sections, infrastructure ──────────────────────────────────────────────────

def test_section_and_infrastructure_boms(win):
    from app.models.instance import InstanceData, VehicleSection
    sec = iq.create_vehicle_section(VehicleSection(name="Engine Bay"))
    ecu = _comp("ECU-R", "device", "ECU-9")
    iq.create_instance(InstanceData(component_id=ecu, designation="A1", vehicle_section_id=sec))
    iq.create_instance(InstanceData(component_id=ecu, designation="A2"))
    s = rq.section_bom(sec)
    assert s.title == "Section BOM — Engine Bay" and _line(s, "Devices", "ECU-9").quantity == 1
    infra = _line(rq.infrastructure_bom(), "Devices", "ECU-9")
    assert infra.quantity == 2 and infra.note == "a device in no section"


# ── Wire list, segments ───────────────────────────────────────────────────────

def test_wire_list(win, h):
    wtq.set_wire_type(win.ids["w12"], h["W10"])
    conn = wtq.get_wire_connection(win.ids["w12"])
    conn.expected_current_a = 5.0
    wtq.apply_wire_properties(conn.id, h["W10"], 5.0, None, None)
    rows = {r.from_end + "→" + r.to_end: r for r in rq.wire_list(h["H"])}
    r = rows["X1:1→X2:1"]
    assert (r.wire_type, r.cross_section, r.colour, r.length_mm, r.length_source) == \
        ("WIRE-1.0-RD", 1.0, "RD", 1300, "Segments")
    assert r.capacity_a and r.current_a == 5.0
    from app.utils import wire_calc
    assert r.voltage_drop_v == pytest.approx(wire_calc.voltage_drop_v(1.0, 1300, 5.0) / 2, abs=1e-3)
    j = rows["X1:3→X1:4"]
    assert j.jumper and j.length_source == "Default — verify" and j.warn
    assert all(row.harness == "Engine Harness" for row in rows.values())
    assert rq.wire_list(only_without_harness=True) == []


def test_segment_report(win, h):
    wtq.set_wire_type(win.ids["w12"], h["W10"])
    rows = {r.label: r for r in rq.segment_report(h["H"])}
    assert (rows["S1"].from_node, rows["S1"].to_node, rows["S1"].length_mm) == ("X1", "BP1", 500)
    assert len(rows["S1"].wires) == 2 and len(rows["S2"].wires) == 1 and len(rows["S3"].wires) == 1


# ── In the Project Navigator; settings ────────────────────────────────────────

def test_navigator_tabs(win, h, monkeypatch):
    from app.windows.project_navigator import ProjectNavigatorWindow
    wtq.set_wire_type(win.ids["w12"], h["W10"])
    nav = ProjectNavigatorWindow(win)
    nav._tabs.setCurrentWidget(nav._bom)
    combo = nav._bom._combo
    choices = [combo.itemText(i) for i in range(combo.count())]
    assert "Harness — Engine Harness" in choices and choices[-1] == "Infrastructure — all devices"
    combo.setCurrentIndex(choices.index("Harness — Engine Harness"))
    cats = [nav._bom._tree.topLevelItem(i).text(0) for i in range(nav._bom._tree.topLevelItemCount())]
    assert cats[:2] == ["Connectors", "Wires"]
    assert "with notes" in nav._bom._summary.text()
    nav._tabs.setCurrentWidget(nav._wire_list)
    assert nav._wire_list._tree.topLevelItemCount() == 3
    item = nav._wire_list._tree.topLevelItem(0)
    nav._wire_list._tree.itemDoubleClicked.emit(item, 0)
    assert win._current_sheet_id == win.ids["hsheet"], "shown on its harness sheet (test_reports_navigate)"
    nav._tabs.setCurrentWidget(nav._segments)
    assert nav._segments._tree.topLevelItemCount() == 3
    nav.close()


def test_project_settings_allowance_and_unit(win):
    from app.windows.dialogs.project_settings_dialog import ProjectSettingsDialog
    dlg = ProjectSettingsDialog(win)
    dlg._allowance.setValue(15)
    dlg._unit.setCurrentIndex(dlg._unit.findData("cm"))
    dlg._accept()
    assert rq.wire_end_allowance_mm() == 15 and rq.length_unit() == "cm"
