# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Phase 8a — multi-core and HV cables (design log §107, §109). Fixture as in
test_harness_sheet: X1 (4 pins), X2, X3 in Engine Harness; wires X1:1 → X2:1
(w12), X1:2 → X3:1 (w13), the jumper X1:3 → X1:4; the logical sheet open.
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest

from app.canvas.items.cable_marker_item import CableMarkerItem
from app.canvas.items.wire_item import WireItem
from app.database import cable_queries as cabq
from app.database import component_queries as cq
from app.database import harness_queries as hq
from app.database import report_queries as rq
from app.database import wire_type_queries as wtq
from app.database.connection import db
from app.models import cable as cm
from app.models.component import Component

from test_harness_sheet import _build_topology, win  # noqa: F401
from test_wire_pin_links import qapp  # noqa: F401


def _cable_type(name="CABLE-2C-1.0mm²", sub=None, conductors=(("BN", 1.0), ("BU", 1.0)), od=6.0):
    attrs = cm.default_attributes(sub)
    attrs.update(outer_diameter_mm=od, core_outer_diameter_mm=1.9,
                 conductors=[{"no": i + 1, "colour": c, "cross_section_mm2": x} for i, (c, x) in enumerate(conductors)])
    return cq.create_component(Component(name=name, component_type=cm.CTYPE_CABLE, sub_type=sub,
                                         part_number=name + "-PN", attributes=attrs))


def _wire(win, connection_id) -> WireItem:
    return next(it for it in win._scene.items()
                if isinstance(it, WireItem) and it.segment.connection_id == connection_id)


def _assign(win, monkeypatch, conns, type_id, at=(80.0, 40.0), mapping=None):
    from app.windows.dialogs.cable_dialog import CableAssignDialog

    def run(self):
        self.choose(False, type_id)
        for row, no in (mapping or {}).items():
            self.set_conductor(row, no)
        self._accept()
        return self.result()
    monkeypatch.setattr(CableAssignDialog, "exec", run)
    win._assign_to_cable([_wire(win, c).segment_id for c in conns], *at)


@pytest.fixture
def cabled(win, monkeypatch):
    t = _build_topology(win)
    for key, length in (("s1", 500), ("s2", 800), ("s3", 300)):
        hq.set_segment_length(t[key].id, length)
    type_id = _cable_type()
    win._open_sheet(win.ids["logical"])
    _assign(win, monkeypatch, [win.ids["w12"], win.ids["w13"]], type_id)
    t["type"] = type_id
    return t


def test_assign_to_cable_makes_conductors_with_core_types(win, cabled):
    (cable,) = cabq.get_cables()
    assert cable.label == "C001" and cable.assigned == {1: [win.ids["w12"]], 2: [win.ids["w13"]]}
    core = cq.get_component(wtq.get_wire_connection(win.ids["w12"]).wire_type_id)
    assert (core.name, core.sub_type) == ("CORE-1mm²-BN", cm.SUB_CABLE_CONDUCTOR)
    assert core.attributes["outer_diameter_mm"] == 1.9
    assert cq.get_component(wtq.get_wire_connection(win.ids["w13"]).wire_type_id).name == "CORE-1mm²-BU"
    assert "C001 / 1 BN" in _wire(win, win.ids["w12"]).toolTip()
    (marker,) = [it for it in win._scene.items() if isinstance(it, CableMarkerItem)]
    assert marker.text == "C001  CABLE-2C-1.0mm²" and len(marker._points) == 2, "an oval across both wires"
    assert "C001" in win.statusBar().currentMessage()


def test_conductors_are_ordered_as_the_cable(win, cabled):
    db.set_project_setting("wire_end_allowance_mm", "10")
    bom = rq.harness_bom(win.ids["H"])
    cables = [ln for ln in bom.lines if ln.category == "Cables"]
    assert len(cables) == 1 and cables[0].part_number == "CABLE-2C-1.0mm²-PN"
    assert cables[0].quantity == 1300 + 20, "the longest conductor (500 + 800) + 2 × allowance"
    assert "C001" in cables[0].pieces[0].text and "W001, W002" in cables[0].pieces[0].text
    wires = [ln for ln in bom.lines if ln.category == "Wires"]
    assert not any(p.text.startswith(("W001", "W002")) for ln in wires for p in ln.pieces), "not as wires"
    assert bom.categories().index("Cables") == bom.categories().index("Wires") + 1
    row = next(r for r in rq.wire_list(win.ids["H"]) if r.wire_id == "W001")
    assert (row.cable, row.conductor) == ("C001", "1 BN")


def test_device_tree_lists_cables_with_their_conductors(win, cabled):
    from PySide6.QtCore import Qt
    tree = win._device_tree_panel._tree
    win._device_tree_panel.reload()
    texts = []

    def walk(item, depth=0):
        texts.append((depth, item.text(0), item.data(0, Qt.ItemDataRole.UserRole)))
        for i in range(item.childCount()):
            walk(item.child(i), depth + 1)
    for i in range(tree.topLevelItemCount()):
        walk(tree.topLevelItem(i))
    cable = next((d, t) for d, t, _r in texts if "C001" in t and "CABLE-2C" in t)
    assert "(2/2 conductors)" in cable[1] and "1300 mm" in cable[1]
    conductor_rows = [t for d, t, _r in texts if t.startswith(("1 BN · ", "2 BU · "))]
    assert len(conductor_rows) == 2
    group = next(t for _d, t, _r in texts if "Multi-Core Cables" in t)
    assert "(1)" in group
    assert not [t for _d, t, _r in texts if "Wires (" in t and "not in a harness" not in t], \
        "no Wires group: the conductors are under their cable (the jumper has no type)"


def test_route_rule(win, cabled):
    from app.models.harness import WireRoute
    cable = cabq.get_cables()[0]
    fan_out = {win.ids["w12"]: WireRoute("ok", 1, [1, 2]), win.ids["w13"]: WireRoute("ok", 1, [1, 3])}
    assert cabq.route_problem(cable, fan_out) == "", "fanning out at the end is fine"
    apart = {win.ids["w12"]: WireRoute("ok", 1, [1]), win.ids["w13"]: WireRoute("ok", 1, [2])}
    assert "share no segment" in cabq.route_problem(cable, apart)
    rejoin = {win.ids["w12"]: WireRoute("ok", 1, [1, 2, 3]), win.ids["w13"]: WireRoute("ok", 1, [1, 4, 3])}
    assert "joins them again" in cabq.route_problem(cable, rejoin)
    rules = {v.rule for v in hq.harness_drc(win.ids["hsheet"])}
    assert "CABLE_ROUTE" not in rules, "the fixture's cable fans out at BP1"


def test_conduit_check_uses_the_cable_diameter(win, cabled):
    from app.database import accessory_queries as aq
    d, missing = aq.bundle_diameter({win.ids["w12"], win.ids["w13"]})
    assert missing == [] and d == pytest.approx(aq.BUNDLE_FACTOR * 6.0), "one cable of Ø 6, not two cores"


def test_hv_cable_is_orange_on_both_sheets(win, monkeypatch):
    t = _build_topology(win)
    hv = _cable_type("CABLE-HV-1C-16", cm.SUB_HV_CABLE, (("BK", 16.0),), 9.0)
    win._open_sheet(win.ids["logical"])
    _assign(win, monkeypatch, [win.ids["w12"]], hv)
    assert _wire(win, win.ids["w12"]).hv and not _wire(win, win.ids["w13"]).hv
    (marker,) = [it for it in win._scene.items() if isinstance(it, CableMarkerItem)]
    assert marker.hv
    win._open_sheet(win.ids["hsheet"])
    segs = {it.segment.label: it.hv for it in win._harness_editor.segments.values()}
    assert segs == {"S1": True, "S2": True, "S3": False}, "the segments it runs through"
    assert "C001" in win._harness_editor.segments[t["s1"].id].toolTip()


def test_conductor_types_are_locked(win, cabled, monkeypatch):
    from app.windows.dialogs.wire_properties_dialog import WirePropertiesDialog
    dlg = WirePropertiesDialog(_wire(win, win.ids["w12"]).segment_id)
    assert not dlg._wire_type.isEnabled()
    other = cq.create_component(Component(name="WIRE-X", component_type="wire",
                                          attributes={"cross_section_mm2": 1.0}))
    win._scene.wire_type_id, win._scene.wire_type_name = other, "WIRE-X"
    win._on_wire_type_clicked(_wire(win, win.ids["w12"]).segment_id, 50.0, 40.0)
    assert "Not changed" in win.statusBar().currentMessage()
    assert cq.get_component(wtq.get_wire_connection(win.ids["w12"]).wire_type_id).name == "CORE-1mm²-BN"


def test_cables_in_different_harnesses_are_reported(win, cabled):
    from app.database import net_queries as nq
    wtq.set_wire_harness(win.ids["w13"], win.ids["Body"])
    rules = [v for v in nq.run_basic_drc(win.ids["logical"]) if v.rule == "CABLE_HARNESS"]
    assert rules and "Body Harness" in rules[0].message and "Engine Harness" in rules[0].message


def test_remove_from_cable(win, cabled):
    win._remove_from_cable([_wire(win, win.ids["w12"]).segment_id])
    (cable,) = cabq.get_cables()
    assert list(cable.assigned) == [2]
    win._remove_from_cable([_wire(win, win.ids["w13"]).segment_id])
    assert cabq.get_cables() == [], "an empty cable goes"
    assert not [it for it in win._scene.items() if isinstance(it, CableMarkerItem)], "with its marker"
    assert not db.fetchall("SELECT * FROM cable_markers")


def test_existing_cable_and_refusals(win, cabled, monkeypatch):
    from app.windows.dialogs.cable_dialog import CableAssignDialog, WireChoice
    win._remove_from_cable([_wire(win, win.ids["w13"]).segment_id])
    (cable,) = cabq.get_cables()
    dlg = CableAssignDialog([WireChoice(win.ids["w13"], "W002", "Net2", "X1:2 → X3:1")])
    dlg.choose(True, cable.id)
    assert [dlg._combos[0].itemData(i) for i in range(dlg._combos[0].count())] == [2], "only the free one"
    two = CableAssignDialog([WireChoice(win.ids["w13"], "W002", "", ""), WireChoice(win.ids["jumper"], "W003", "", "")])
    two.choose(True, cable.id)
    assert not two._ok.isEnabled() and "Not enough conductors" in two._note.text()
    with pytest.raises(cabq.CableError):
        cabq.assign(cable.id, [(win.ids["w13"], 1)])             # conductor 1 carries W001


def test_library_cable_page(win):
    from app.windows.dialogs.component_dialog import ComponentDialog
    dlg = ComponentDialog()
    combo = dlg._type_combo
    combo.setCurrentIndex(next(i for i in range(combo.count())
                               if combo.itemData(i) == (cm.CTYPE_CABLE, cm.SUB_HV_CABLE)))
    dlg._name_edit.setText("CABLE-HV-2C-6mm²")
    dlg._cable_count.setValue(2)
    dlg._cable_table.item(1, 1).setText("RD")
    dlg._cable_table.item(0, 2).setText("6")
    dlg._cable_table.item(1, 2).setText("6")
    dlg._cable_fields["outer_diameter_mm"].setValue(11.0)     # type: ignore[attr-defined]
    assert "hv_safety_class" in dlg._cable_fields, "HV fields on an HV cable"
    dlg._accept()
    comp = next(c for c in cq.get_all_components("cable") if c.name == "CABLE-HV-2C-6mm²")
    assert comp.sub_type == cm.SUB_HV_CABLE and comp.attributes["outer_diameter_mm"] == 11.0
    assert [(c["no"], c["colour"], c["cross_section_mm2"]) for c in cm.conductors(comp.attributes)] == \
        [(1, "BN", 6.0), (2, "RD", 6.0)]
    edit = ComponentDialog(component=cq.get_component(comp.id))
    assert edit._cable_count.value() == 2 and edit._cable_table.item(1, 1).text() == "RD"
