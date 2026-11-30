# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Device Tree layout (spec §27, design log §80): harnesses grouped into
Connectors / Splices / Wires, wire IDs (W001…), one row per physical wire
(parts joined through sheet ports are one wire), and looms.
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest
from PySide6.QtCore import Qt

from app.database import harness_queries as hq
from app.database import instance_queries as iq
from app.database import net_queries as nq
from app.database import wire_type_queries as wtq
from app.database import wires as wq
from app.database.connection import db
from app.models.instance import HarnessData
from app.models.net import Point
from app.models.project import project
from app.utils.theme import tree_text as tt

from test_ports_junctions import _place_port, _wire_to
from test_splices import _component
from test_wire_pin_links import _connector, _pin, _place, _wires, qapp  # noqa: F401

_ROLE = Qt.ItemDataRole.UserRole


@pytest.fixture
def win(qapp, tmp_path):
    from app.windows.main_window import MainWindow
    project.new_project(tmp_path / "tree.dhelms", "Tree")
    a = project.create_sheet("Sheet A", "logical", "A4", 210, 297)
    b = project.create_sheet("Sheet B", "logical", "A4", 210, 297)
    h = iq.create_harness(HarnessData(name="Engine Harness"))
    other = iq.create_harness(HarnessData(name="Body Harness"))
    comp, pins = _connector("DT04-2P", 2)
    x1 = _place(comp, "X1", a, 20.0, 40.0)
    x2 = _place(comp, "X2", b, 20.0, 40.0)
    x3 = _place(comp, "X3", a, 20.0, 120.0)
    for inst in (x1, x2, x3):
        i = iq.get_instance(inst)
        i.harness_id = h
        iq.update_instance(i)
    wt = _component("WIRE-1.0-RD", "wire", cross_section_mm2=1.0, color="RD")
    w = MainWindow()
    w._on_project_opened()
    w.ids = {"A": a, "B": b, "H": h, "Body": other, "X1": x1, "X2": x2, "X3": x3,
             "pins": pins, "wt": wt}
    yield w
    if project.is_open:
        project.close_project(save=False)
    w.close()


def _tree(win):
    tree = win._device_tree_panel
    tree.reload()
    return tree


def _children(item):
    return [item.child(i) for i in range(item.childCount())]


def _harness_item(tree, name):
    return next(r for r in tree._rows_of_type("harness") if name in r.text(0))


def _wire_rows(tree):
    return tree._rows_of_type("wire")


def _typed_wire(win, inst, pin_index, end: Point):
    a = _pin(win, win.ids[inst], win.ids["pins"][pin_index])
    win._scene.wire_drawn.emit([a, Point(end.x, a.y), end] if end.y != a.y else [a, end])
    conn = max(w.segment.connection_id for w in _wires(win))
    wtq.set_wire_type(conn, win.ids["wt"])
    return conn


def test_harness_is_grouped_into_connectors_splices_wires(win):
    win._open_sheet(win.ids["A"])
    a = _pin(win, win.ids["X1"], win.ids["pins"][0])
    b = _pin(win, win.ids["X3"], win.ids["pins"][0])
    win._scene.wire_drawn.emit([a, Point(60, a.y), Point(60, b.y), b])
    wtq.set_wire_type(_wires(win)[0].segment.connection_id, win.ids["wt"])
    sp_id = _place(_component("SPLICE-T", "splice"), "SP1", win.ids["A"], 150, 150)
    sp = iq.get_instance(sp_id)
    sp.harness_id = win.ids["H"]
    iq.update_instance(sp)
    tree = _tree(win)
    har = _harness_item(tree, "Engine Harness")
    groups = [c.text(0) for c in _children(har)]
    assert groups == [tt("🔌", "Connectors (3)"), tt("◆", "Splices (1)"), tt("〰", "Wires (1)")]
    connectors = _children(_children(har)[0])
    assert {c.text(0).removeprefix(tt("🔌", "")).split()[0] for c in connectors} == {"X1", "X2", "X3"}


def test_wire_rows_show_id_net_cross_section_colour_length(win):
    win._open_sheet(win.ids["A"])
    _typed_wire(win, "X1", 0, Point(80, 60))
    (row,) = _wire_rows(_tree(win))
    text = row.text(0)
    assert text.startswith(tt("〰", "W001   Net"))
    assert "1 mm²  RD" in text and "X1:1 → —" in text


def test_wire_ids_are_stable_and_never_reused(win):
    win._open_sheet(win.ids["A"])
    _typed_wire(win, "X1", 0, Point(80, 60))
    second = _typed_wire(win, "X1", 1, Point(90, 70))
    numbers = wq.ensure_wire_numbers()
    assert sorted(wq.wire_label(n) for n in numbers.values()) == ["W001", "W002"]
    seg = db.fetchone("SELECT id FROM wire_segments WHERE connection_id = ?", (second,))["id"]
    win._delete_annotations([seg], [], [])          # the highest number goes
    third = _typed_wire(win, "X3", 0, Point(100, 140))
    assert wq.wire_label(wq.ensure_wire_numbers()[third]) == "W003", "W002 is not given out again"


def test_wire_joined_through_ports_is_one_wire(win, monkeypatch):
    """X1 (sheet A) → port FEED → X2 (sheet B): one ID, one row, X1:1 → X2:1, one length."""
    win._open_sheet(win.ids["A"])
    _wire_to(win, "X1", Point(80, 60))
    _place_port(win, monkeypatch, "FEED", 80, 60)
    win._open_sheet(win.ids["B"])
    _wire_to(win, "X2", Point(90, 70))
    _place_port(win, monkeypatch, "FEED", 90, 70)
    conn_b = _wires(win)[0].segment.connection_id
    wtq.set_wire_type(conn_b, win.ids["wt"])
    win._propagate_type_through_ports(conn_b)
    numbers = wq.ensure_wire_numbers()
    assert len(set(numbers.values())) == 1, "both parts share one wire ID"
    rows = _wire_rows(_tree(win))
    assert len(rows) == 1 and "X1:1 → X2:1" in rows[0].text(0)
    # Its length runs X1 → X2 on the harness sheet, not "one end not connected".
    hs = project.create_sheet("Engine Harness", "harness", "A3", 420, 297, harness_id=win.ids["H"])
    n1 = hq.add_connector_node(hs, win.ids["X1"], 20, 50)
    n2 = hq.add_connector_node(hs, win.ids["X2"], 200, 50)
    seg = hq.add_segment(n1.id, n2.id)
    hq.set_segment_length(seg.id, 750)
    routes = hq.compute_routes(win.ids["H"])
    assert {routes[c].length_mm for c in numbers} == {750}
    assert hq.segment_wires(routes)[seg.id] == [min(numbers)], "counted once in the bundle"


def test_looms(win):
    win._open_sheet(win.ids["A"])
    c1 = _typed_wire(win, "X1", 0, Point(80, 60))
    _typed_wire(win, "X1", 1, Point(90, 70))
    loom = wq.create_loom(win.ids["H"], "Main Power Bundle")
    wq.set_wire_loom([c1], loom)
    tree = _tree(win)
    wires_group = next(c for c in _children(_harness_item(tree, "Engine Harness"))
                       if c.text(0).startswith(tt("〰", "Wires")))
    (loom_item, standalone) = _children(wires_group)
    assert loom_item.data(0, _ROLE) == "loom" and "Main Power Bundle  (1)" in loom_item.text(0)
    assert "W001" in _children(loom_item)[0].text(0) and "W002" in standalone.text(0)
    with pytest.raises(ValueError):
        wq.set_wire_loom([c1], wq.create_loom(win.ids["Body"], "Elsewhere"))
    # A wire moved to another harness leaves its loom.
    wtq.set_wire_harness(c1, win.ids["Body"])
    tree = _tree(win)
    main = next(r for r in tree._rows_of_type("loom") if "Main Power Bundle" in r.text(0))
    assert "Main Power Bundle  (0)" in main.text(0)
    row = next(r for r in wq.physical_wire_rows() if c1 in r["connection_ids"])
    assert row["loom_id"] is None, "in Body Harness it is standalone"
    wtq.set_wire_harness(c1, "auto")
    wq.delete_loom(loom)
    assert tree and not wq.loom_memberships(), "deleting a loom makes its wires standalone"


def test_tree_menu_assigns_a_loom(win, monkeypatch):
    from PySide6.QtWidgets import QInputDialog
    win._open_sheet(win.ids["A"])
    c1 = _typed_wire(win, "X1", 0, Point(80, 60))
    tree = _tree(win)
    monkeypatch.setattr(QInputDialog, "getText", staticmethod(lambda *a, **k: ("Signals", True)))
    tree._assign_loom([c1], "new")                   # Loom ▸ New Loom…
    assert [name for _id, name in wq.looms_for_harness(win.ids["H"])] == ["Signals"]
    assert wq.loom_memberships() == {c1: wq.looms_for_harness(win.ids["H"])[0][0]}
    tree._assign_loom([c1], None)                    # Loom ▸ Not in a loom
    assert wq.loom_memberships() == {}


def test_wire_properties_show_id_and_set_loom(win):
    from app.windows.dialogs.wire_properties_dialog import WirePropertiesDialog
    win._open_sheet(win.ids["A"])
    c1 = _typed_wire(win, "X1", 0, Point(80, 60))
    loom = wq.create_loom(win.ids["H"], "Bundle")
    seg = db.fetchone("SELECT id FROM wire_segments WHERE connection_id = ?", (c1,))["id"]
    dlg = WirePropertiesDialog(seg, win)
    assert dlg._wire_id_text() == "W001"
    dlg._loom.setCurrentIndex(dlg._loom.findData(loom))
    dlg._save()
    assert wq.loom_memberships() == {c1: loom}


def test_net_list_shows_wire_ids(win):
    from app.windows.panels.net_list_panel import NetListPanel
    win._open_sheet(win.ids["A"])
    _typed_wire(win, "X1", 0, Point(80, 60))
    panel = NetListPanel()
    panel.reload()
    assert panel._tree.topLevelItem(0).child(0).text(0) == "W001"
    assert nq  # imported for parity with other suites


# ── The tree keeps the user's layout (design log §81) ─────────────────────────

def test_first_load_shows_only_the_top_level(win):
    tree = win._device_tree_panel                    # loaded when the project opened
    (har_root,) = tree._rows_of_type("harness_root")
    assert har_root.isExpanded(), "harness names are visible"
    assert not any(r.isExpanded() for r in tree._rows_of_type("harness")), "their contents are not"
    assert not any(r.isExpanded() for r in tree._rows_of_type("group"))


def test_changes_keep_expansion_selection_and_scroll(win):
    win._open_sheet(win.ids["A"])
    for i in range(2):
        _typed_wire(win, "X1", i, Point(80 + 10 * i, 60 + 10 * i))
    loom = wq.create_loom(win.ids["H"], "Bundle")
    tree = win._device_tree_panel
    tree.reload()
    engine = _harness_item(tree, "Engine Harness")
    body = _harness_item(tree, "Body Harness")
    engine.setExpanded(True)
    wires_group = next(c for c in _children(engine) if c.text(0).startswith(tt("〰", "Wires")))
    wires_group.setExpanded(True)
    row = next(r for r in _wire_rows(tree) if "W002" in r.text(0))
    tree._tree.setCurrentItem(row)
    tree._tree.verticalScrollBar().setValue(0)
    conn = row.data(0, Qt.ItemDataRole.UserRole + 2)[2]

    tree._assign_loom([conn], loom)                  # an action that reloads the tree

    engine = _harness_item(tree, "Engine Harness")
    assert engine.isExpanded(), "the harness being worked on stays open"
    wires_group = next(c for c in _children(engine) if c.text(0).startswith(tt("〰", "Wires")))
    assert wires_group.isExpanded(), "even though its count changed"
    assert not _harness_item(tree, "Body Harness").isExpanded(), "others are not opened"
    assert body is not None
    current = tree._tree.currentItem()
    assert current is not None and "W002" in current.text(0), "the selected wire stays selected"



def test_double_click_wire_in_tree_selects_it_on_its_sheet(win, monkeypatch):
    """No dialog: the wire's sheet opens and the whole wire is selected."""
    from app.windows.dialogs.wire_properties_dialog import WirePropertiesDialog
    opened = []
    monkeypatch.setattr(WirePropertiesDialog, "exec", lambda self: opened.append(1) or 0)
    win._open_sheet(win.ids["A"])
    conn = _typed_wire(win, "X1", 0, Point(80, 60))
    win._open_sheet(win.ids["B"])                      # somewhere else
    tree = _tree(win)
    (row,) = _wire_rows(tree)
    tree._tree.itemDoubleClicked.emit(row, 0)
    assert opened == []
    assert win._current_sheet_id == win.ids["A"]
    (sel,) = win._scene.selectedItems()
    assert sel.segment.connection_id == conn and sel.selected_leg is None
    assert "W001 selected" in win.statusBar().currentMessage()


def test_double_click_port_joined_wire_stays_on_the_open_sheet(win, monkeypatch):
    win._open_sheet(win.ids["A"])
    _wire_to(win, "X1", Point(80, 60))
    _place_port(win, monkeypatch, "FEED", 80, 60)
    win._open_sheet(win.ids["B"])
    _wire_to(win, "X2", Point(90, 70))
    _place_port(win, monkeypatch, "FEED", 90, 70)
    part_b = _wires(win)[0].segment.connection_id
    wtq.set_wire_type(part_b, win.ids["wt"])
    win._propagate_type_through_ports(part_b)
    tree = _tree(win)
    (row,) = _wire_rows(tree)                           # one row for both parts
    tree._tree.itemDoubleClicked.emit(row, 0)
    assert win._current_sheet_id == win.ids["B"], "this sheet has a part of it: no switch"
    (sel,) = win._scene.selectedItems()
    assert sel.segment.connection_id == part_b
