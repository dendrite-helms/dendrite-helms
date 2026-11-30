# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Phase 5 UI and the gaps closed alongside it: Pin Table terminal groups (and
pin ids surviving a save), Wire Properties, the Net List, deleting wires /
labels / ports, net labels naming nets, and wire violations in DRC.
Driven headless through the real dialogs, MainWindow and SheetScene.
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest
from PySide6.QtCore import QPointF, Qt
from PySide6.QtWidgets import QDialogButtonBox

from app.canvas.items.net_label_item import NetLabelItem
from app.canvas.items.port_item import SheetPortItem
from app.database import component_queries as cq
from app.database import net_queries as nq
from app.database import wire_type_queries as wtq
from app.database.connection import db
from app.models.component import Component, ComponentPin, TerminalGroup, TerminalGroupEntry
from app.models.net import NetLabelData, Point, SheetPortData

from test_wire_pin_links import (  # noqa: F401  (fixtures)
    _connect_x1_x2, _draw, _pin, _wires, qapp, win,
)


def _component(name, ctype, **attrs) -> int:
    return cq.create_component(Component(
        id=None, name=name, component_type=ctype, sub_type=None, manufacturer="",
        part_number="", description="", attributes=attrs, pins=[], symbols=[],
    ))


def _terminal_group(name, terminal_id, lo=0.5, hi=2.5) -> int:
    return cq.create_terminal_group(TerminalGroup(
        id=None, name=name, description=None, connector_family_ref=None,
        cavity_plug_part_num=None, seals=[],
        entries=[TerminalGroupEntry(id=None, group_id=None, terminal_component_id=terminal_id,
                                    terminal_name="", min_cross_section_mm2=lo,
                                    max_cross_section_mm2=hi)],
    ))


def _net_name(conn_id) -> str:
    return db.fetchone(
        "SELECT n.name FROM wire_connections wc JOIN nets n ON n.id = wc.net_id WHERE wc.id = ?",
        (conn_id,),
    )["name"]


def _add_label(win, name, at: Point) -> NetLabelItem:
    """A label at `at`; with a name, typed into it — which renames its wire's net (§126)."""
    label = NetLabelData(sheet_id=win.ids["sheet"], net_name="", x=at.x, y=at.y)
    nq.create_net_label(label)
    item = NetLabelItem(label)
    item.label_edited.connect(win._on_label_renamed)
    item.move_finished.connect(win._on_label_moved)
    win._scene.addItem(item)
    win._sync_wires()
    if name:
        item.label_edited.emit(label.id, name)
        item = next(it for it in win._scene.items()            # the sheet may have reloaded
                    if isinstance(it, NetLabelItem) and it.label_data.id == label.id)
    return item


def _answer_connect(monkeypatch, yes: bool) -> list[str]:
    """Answer the "connect?" question (§126); returns the questions asked."""
    from app.windows import net_naming
    asked: list[str] = []
    answer = net_naming.QMessageBox.StandardButton.Yes if yes else net_naming.QMessageBox.StandardButton.No
    monkeypatch.setattr(net_naming.QMessageBox, "question",
                        lambda _p, _t, text, *a, **k: asked.append(text) or answer)
    return asked


# ── Pins keep their ids ───────────────────────────────────────────────────────

def test_save_pins_keeps_ids_offsets_and_wires(win):
    wire, conn = _connect_x1_x2(win)
    comp = win.ids["X1_comp"]
    before = cq.get_pins(comp)
    db.execute("UPDATE pins SET x_offset_mm = 3, y_offset_mm = 4 WHERE id = ?", (before[1].id,))
    db.commit()
    pins = cq.get_pins(comp)
    pins[0].pin_name = "renamed"
    new = ComponentPin(pin_number="3", pin_name="added")
    cq.save_pins(comp, pins + [new])

    after = {p.pin_number: p for p in cq.get_pins(comp)}
    assert after["1"].id == before[0].id and after["1"].pin_name == "renamed"
    assert (after["2"].x_offset_mm, after["2"].y_offset_mm) == (3, 4)
    assert after["3"].id == new.id
    assert wtq.get_wire_connection(conn.id).from_pin_id == before[0].id

    cq.save_pins(comp, [after["2"], after["3"]])   # pin 1 removed
    assert wtq.get_wire_connection(conn.id).from_pin_id is None


def test_pin_table_dialog_assigns_terminal_groups(win, monkeypatch):
    from app.windows.dialogs.pin_table_dialog import PinTableDialog, _COL_GROUP
    term = _component("TERM-A", "terminal")
    gid = _terminal_group("Ferrules", term)
    comp = win.ids["X1_comp"]
    ids_before = [p.id for p in cq.get_pins(comp)]

    dlg = PinTableDialog(comp, "DT04-2P")
    dlg._table.selectAll()
    dlg._bulk_group.setCurrentIndex(dlg._bulk_group.findData(gid))
    dlg._apply_group_to_selected()
    assert dlg._table.cellWidget(1, _COL_GROUP).currentData() == gid
    dlg._save()

    pins = cq.get_pins(comp)
    assert [p.id for p in pins] == ids_before
    assert all(p.terminal_group_id == gid for p in pins)


def test_pin_table_rejects_duplicate_numbers(win, monkeypatch):
    from app.windows.dialogs import pin_table_dialog as ptd
    warned = []
    monkeypatch.setattr(ptd.QMessageBox, "warning", lambda *a, **k: warned.append(a[2]))
    dlg = ptd.PinTableDialog(win.ids["X1_comp"], "DT04-2P")
    dlg._table.item(1, ptd._COL_NUMBER).setText("1")
    dlg._save()
    assert warned and "more than once" in warned[0]
    assert len(cq.get_pins(win.ids["X1_comp"])) == 2


def test_removing_wired_pin_warns(win, monkeypatch):
    from app.windows.dialogs import pin_table_dialog as ptd
    _connect_x1_x2(win)
    asked = []

    def fake_question(parent, title, text, *a, **k):
        asked.append(text)
        return ptd.QMessageBox.StandardButton.Cancel

    monkeypatch.setattr(ptd.QMessageBox, "question", fake_question)
    dlg = ptd.PinTableDialog(win.ids["X1_comp"], "DT04-2P")
    dlg._table.selectRow(0)
    dlg._remove_selected()
    assert "1 wire(s) are connected" in asked[0]


# ── Wire Properties ───────────────────────────────────────────────────────────

@pytest.fixture
def library(win):
    term = _component("TERM-A", "terminal")
    special = _component("TERM-SPECIAL", "terminal")
    wire_type = _component("WIRE-1.5", "wire", cross_section_mm2=1.5, temperature_rating_c=105)
    cq.set_pins_terminal_group(win.ids["X1_pins"], _terminal_group("G", term))
    return {"term": term, "special": special, "wire": wire_type}


def test_wire_properties_dialog_sets_type_current_and_terminals(win, library):
    from app.windows.dialogs.wire_properties_dialog import WirePropertiesDialog
    wire, conn = _connect_x1_x2(win)
    dlg = WirePropertiesDialog(wire.segment_id)
    dlg._wire_type.setCurrentIndex(dlg._wire_type.findData(library["wire"]))
    assert dlg._from_term.itemText(0) == "Automatic  →  TERM-A"
    dlg._current.setValue(5.0)
    dlg._to_term.setCurrentIndex(dlg._to_term.findData(library["special"]))
    dlg._save()

    c = wtq.get_wire_connection(conn.id)
    assert c.wire_type_id == library["wire"] and c.expected_current_a == 5.0
    assert (c.from_terminal_id, c.from_terminal_source) == (library["term"], "auto")
    assert (c.to_terminal_id, c.to_terminal_source) == (library["special"], "manual")
    log = wtq.get_terminal_assignment_log(conn.id)
    assert [(e["end"], e["source"]) for e in log] == [("to", "manual")]

    # Back to automatic: override cleared and logged.
    dlg = WirePropertiesDialog(wire.segment_id)
    assert dlg._to_term.currentData() == library["special"]
    dlg._to_term.setCurrentIndex(0)
    dlg._save()
    c = wtq.get_wire_connection(conn.id)
    assert c.to_terminal_source == "none"
    assert wtq.get_terminal_assignment_log(conn.id)[-1]["source"] == "auto"


def test_wire_properties_on_unconnected_wire_creates_connection(win, library):
    from app.windows.dialogs.wire_properties_dialog import WirePropertiesDialog
    _draw(win, Point(10.0, 150.0), Point(50.0, 170.0))
    (wire,) = _wires(win)
    dlg = WirePropertiesDialog(wire.segment_id)
    dlg._wire_type.setCurrentIndex(dlg._wire_type.findData(library["wire"]))
    dlg._save()
    (seg,) = nq.get_wire_segments_for_sheet(win.ids["sheet"])
    assert wtq.get_wire_connection(seg.connection_id).wire_type_id == library["wire"]


def test_strict_enforcement_blocks_saving_violations(win, library):
    from app.windows.dialogs.wire_properties_dialog import WirePropertiesDialog
    db.set_project_setting("wire_enforcement", "strict")
    wire, _ = _connect_x1_x2(win)
    dlg = WirePropertiesDialog(wire.segment_id)
    ok = dlg._buttons.button(QDialogButtonBox.StandardButton.Ok)
    assert ok.isEnabled()
    # X2's pins have no Terminal Group → violation once a wire type is set.
    dlg._wire_type.setCurrentIndex(dlg._wire_type.findData(library["wire"]))
    assert not ok.isEnabled()
    assert "Strict enforcement" in dlg._violations.text()


def test_double_click_on_wire_selects_the_whole_wire(win, monkeypatch):
    """Double-click selects the whole wire (Delete then removes all of it);
    Wire Properties is on the right-click menu and Edit → Wire Properties…."""
    from app.windows.dialogs.wire_properties_dialog import WirePropertiesDialog
    opened = []
    monkeypatch.setattr(WirePropertiesDialog, "exec",
                        lambda self: opened.append(self._segment_id) or 0)
    wire, _ = _connect_x1_x2(win)
    mid = wire.segment.points[0]
    pt = QPointF(mid.x + 10.0, mid.y)
    view = win._canvas
    from PySide6.QtTest import QTest
    QTest.mouseDClick(view.viewport(), Qt.MouseButton.LeftButton,
                      Qt.KeyboardModifier.NoModifier, view.mapFromScene(pt))
    assert opened == [], "no dialog on double-click any more"
    assert wire.isSelected() and wire.selected_leg is None, "the whole wire is selected"
    win._edit_selected_wire()                       # Edit → Wire Properties…
    assert opened == [wire.segment_id]
    from PySide6.QtGui import QKeyEvent
    win._scene.keyPressEvent(QKeyEvent(QKeyEvent.Type.KeyPress, Qt.Key.Key_Delete,
                                       Qt.KeyboardModifier.NoModifier))
    assert _wires(win) == [], "Delete removes the whole wire"


# ── Deleting wires, labels, ports ─────────────────────────────────────────────

def test_delete_key_removes_wire_label_and_port(win):
    wire, conn = _connect_x1_x2(win)
    label = _add_label(win, "", wire.segment.points[1])
    port = SheetPortData(sheet_id=win.ids["sheet"], port_name="P1", net_name="SIG", x=150, y=150)
    nq.create_sheet_port(port)
    port_item = SheetPortItem(port)
    win._scene.addItem(port_item)

    for it in (wire, label, port_item):
        it.setSelected(True)
    assert win._scene._handle_delete_key(Qt.Key.Key_Delete)

    assert _wires(win) == []
    assert not any(isinstance(i, (NetLabelItem, SheetPortItem)) for i in win._scene.items())
    assert nq.get_wire_segments_for_sheet(win.ids["sheet"]) == []
    assert wtq.get_wire_connection(conn.id) is None
    assert nq.get_net_labels_for_sheet(win.ids["sheet"]) == []
    assert nq.get_sheet_ports_for_sheet(win.ids["sheet"]) == []
    assert db.fetchone("SELECT COUNT(*) AS c FROM nets")["c"] == 0


def test_deleting_one_of_two_merged_segments_keeps_shared_connection(win):
    wire, conn = _connect_x1_x2(win)
    db.execute("INSERT INTO wire_segments (sheet_id, connection_id, points_json) VALUES (?, ?, '[]')",
               (win.ids["sheet"], conn.id))
    db.commit()
    nq.delete_wire(wire.segment_id)
    assert wtq.get_wire_connection(conn.id) is not None


# ── Nets from pins and labels ─────────────────────────────────────────────────

def test_wires_sharing_a_pin_share_a_net(win):
    a = _pin(win, win.ids["X1"], win.ids["X1_pins"][0])
    _draw(win, a, Point(60.0, 120.0))
    _draw(win, a, Point(60.0, 140.0))
    nets = {w.segment.net_id for w in _wires(win)}
    assert len(nets) == 1 and 0 not in nets


def test_label_names_the_net_and_snaps_onto_wire(win):
    wire, conn = _connect_x1_x2(win)
    p0, p1 = wire.segment.points[0], wire.segment.points[1]
    ax, ay = win._label_anchor((p0.x + p1.x) / 2 + 0.3, p0.y + 1.4)   # near, not on
    assert ay == p0.y
    _add_label(win, "IGN_FEED", Point(ax, ay))
    assert _net_name(conn.id) == "IGN_FEED"
    (wire,) = _wires(win)                                 # the sheet reloaded after the rename
    assert wire.segment.net_name == "IGN_FEED"
    # The auto net it replaced is gone.
    assert db.fetchone("SELECT COUNT(*) AS c FROM nets WHERE name LIKE 'Net%'")["c"] == 0


def test_typing_a_taken_name_into_a_label_asks_before_joining(win, monkeypatch):
    _draw(win, Point(10.0, 150.0), Point(50.0, 150.0))
    _draw(win, Point(10.0, 180.0), Point(50.0, 180.0))
    _add_label(win, "GND", Point(30.0, 150.0))
    asked = _answer_connect(monkeypatch, yes=False)
    _add_label(win, "GND", Point(30.0, 180.0))
    assert asked == ["GND already exists (sheet 1) — connect this wire to GND?"]
    names = sorted(_net_name(w.segment.connection_id) for w in _wires(win))
    assert names[0] == "GND" and names[1].startswith("Net"), "No: unchanged"
    _answer_connect(monkeypatch, yes=True)
    lower = next(it for it in win._scene.items()
                 if isinstance(it, NetLabelItem) and it.label_data.y == 180.0)
    lower.label_edited.emit(lower.label_data.id, "GND")
    win._sync_wires()                                     # stays joined through re-derivation
    assert {_net_name(w.segment.connection_id) for w in _wires(win)} == {"GND"}
    assert len({w.segment.net_id for w in _wires(win)}) == 1, "one net"
    assert {it.display_name for it in win._scene.items() if isinstance(it, NetLabelItem)} == {"GND"}


def test_wires_with_different_names_joined_by_a_pin_warn(win):
    from app.canvas.wire_links import sync_wire_links
    wire, conn = _connect_x1_x2(win)
    nq.rename_net(wire.segment.net_id, "A_NET")
    _draw(win, Point(10.0, 150.0), Point(50.0, 150.0))
    _add_label(win, "B_NET", Point(30.0, 150.0))          # a label gives a wire on no pin a net
    other = next(w for w in _wires(win) if w.segment_id != wire.segment_id)
    a = _pin(win, win.ids["X1"], win.ids["X1_pins"][0])
    nq.update_wire_segment_points(other.segment_id, [a, Point(a.x, 150.0), Point(50.0, 150.0)])
    win._open_sheet(win.ids["sheet"])
    warnings = sync_wire_links(win._scene)
    assert {_net_name(w.segment.connection_id) for w in _wires(win)} == {"A_NET"}
    assert any("had different names: A_NET, B_NET" in w for w in warnings) or \
        "different names" in win.statusBar().currentMessage()


def test_label_rename_move_and_delete_update_the_net(win):
    wire, conn = _connect_x1_x2(win)
    item = _add_label(win, "OLD", wire.segment.points[1])
    item = next(it for it in win._scene.items() if isinstance(it, NetLabelItem))
    assert _net_name(conn.id) == "OLD"
    win._on_label_renamed(item.label_data.id, "NEW")
    item = next(it for it in win._scene.items() if isinstance(it, NetLabelItem))
    assert _net_name(conn.id) == "NEW" and item.display_name == "NEW"

    item.setPos(QPointF(180.0, 250.0))            # dragged off the wire
    item.move_finished.emit(item.label_data.id, 180.0, 250.0)
    (stored,) = nq.get_net_labels_for_sheet(win.ids["sheet"])
    assert (stored.x, stored.y) == (180.0, 250.0)  # position saved
    assert _net_name(conn.id) == "NEW", "a label never named the net: it keeps its name"
    assert item.display_name == "?", "on no wire, it shows nothing"

    item.setPos(QPointF(wire.segment.points[1].x, wire.segment.points[1].y + 1.0))
    item.move_finished.emit(item.label_data.id, item.pos().x(), item.pos().y())
    assert item.display_name == "NEW"             # snapped back onto the wire: shows it again


def test_port_move_is_saved(win):
    port = SheetPortData(sheet_id=win.ids["sheet"], port_name="P1", net_name="X", x=10, y=10)
    nq.create_sheet_port(port)
    item = SheetPortItem(port)
    item.move_finished.connect(win._on_port_moved)
    win._scene.addItem(item)
    item.setPos(QPointF(40.0, 70.0))
    item.move_finished.emit(port.id, 40.0, 70.0)
    (stored,) = nq.get_sheet_ports_for_sheet(win.ids["sheet"])
    assert (stored.x, stored.y) == (40.0, 70.0)


# ── Net List and DRC ──────────────────────────────────────────────────────────

def test_net_list_shows_wires_and_issues(win, library):
    from app.windows.panels.net_list_panel import NetListPanel, _C_FROM, _C_ISSUES, _C_TYPE, _C_FROM_T
    wire, conn = _connect_x1_x2(win)
    wtq.apply_wire_properties(conn.id, library["wire"], None, None, None)
    panel = NetListPanel()
    panel.reload()
    net_item = panel._tree.topLevelItem(0)
    assert net_item.text(0) == "Net1" and net_item.childCount() == 1
    child = net_item.child(0)
    assert child.text(_C_FROM) == "X1:1" and child.text(_C_TYPE) == "WIRE-1.5"
    assert child.text(_C_FROM_T) == "TERM-A"
    assert "Terminal Group" in child.text(_C_ISSUES)    # X2 pin has none

    got = []   # double-click shows the wire (section 99); Wire Properties is on right-click
    panel.show_requested.connect(lambda hid, refs, where: got.append((refs, where)))
    panel._on_double_click(child, 0)
    assert got == [([("wire", conn.id)], "logical")]


def test_drc_reports_wire_violations_by_enforcement_mode(win, library):
    wire, conn = _connect_x1_x2(win)
    wtq.apply_wire_properties(conn.id, library["wire"], None, None, None)
    found = [v for v in nq.run_basic_drc(win.ids["sheet"]) if v.rule == "WIRE"]
    assert found and found[0].severity == "warning"
    db.set_project_setting("wire_enforcement", "strict")
    assert nq.run_basic_drc(win.ids["sheet"])[0].severity == "error"
    db.set_project_setting("wire_enforcement", "off")
    assert not [v for v in nq.run_basic_drc(win.ids["sheet"]) if v.rule == "WIRE"]


def test_sheet_ports_are_not_loaded_as_net_labels(win):
    port = SheetPortData(sheet_id=win.ids["sheet"], port_name="P1", net_name="SIG", x=10, y=10)
    nq.create_sheet_port(port)
    assert nq.get_net_labels_for_sheet(win.ids["sheet"]) == []
    win._open_sheet(win.ids["sheet"])
    assert not any(isinstance(i, NetLabelItem) for i in win._scene.items())
    assert sum(isinstance(i, SheetPortItem) for i in win._scene.items()) == 1


def test_build_demo_project_script(tmp_path):
    import subprocess
    out = tmp_path / "demo.dhelms"
    root = Path(__file__).resolve().parent.parent
    res = subprocess.run([sys.executable, str(root / "scripts" / "build_demo_project.py"), str(out)],
                         capture_output=True, text=True, timeout=120)
    assert res.returncode == 0, res.stderr
    assert "IGN_FEED   1 wire(s)" in res.stdout and "GND        2 wire(s)" in res.stdout
    assert "Net3       2 wire(s)" in res.stdout            # double crimp on X2:1
    assert "exceeds derated capacity" in res.stdout
    assert "one wire belongs to one harness" in res.stdout  # the deliberate X3 → X7 wire


# ── Feedback round 1: click area, label double-click, net rename ──────────────

def test_connector_click_area_is_the_symbol_not_the_label_band(win):
    from app.canvas.items.placement_item import PlacementItem
    item = next(i for i in win._scene.items()
                if isinstance(i, PlacementItem) and i.instance_id == win.ids["X1"])
    body = item.mapToScene(item._body_rect).boundingRect()
    hit = lambda x, y: item in win._scene.items(QPointF(x, y))   # noqa: E731
    assert hit(body.center().x(), body.center().y())          # on the stubs
    assert hit(body.center().x(), body.top() - 2.5)           # on the designation
    assert not hit(body.left() - 10.0, body.center().y())     # empty canvas left
    assert not hit(body.right() + 10.0, body.center().y())    # and right


def test_double_click_on_label_over_wire_renames_label(win, monkeypatch):
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QInputDialog
    from app.windows.dialogs.wire_properties_dialog import WirePropertiesDialog
    opened = []
    monkeypatch.setattr(WirePropertiesDialog, "exec", lambda self: opened.append(1) or 0)
    monkeypatch.setattr(QInputDialog, "getText", staticmethod(lambda *a, **k: ("RENAMED", True)))
    wire, conn = _connect_x1_x2(win)
    p0, p1 = wire.segment.points[0], wire.segment.points[1]
    item = _add_label(win, "SIG", Point((p0.x + p1.x) / 2, p0.y))
    on_label = item.mapToScene(item.boundingRect().center())   # text box, lying across the wire
    assert isinstance(win._scene.items(on_label)[0], NetLabelItem)
    view = win._canvas
    QTest.mouseDClick(view.viewport(), Qt.MouseButton.LeftButton,
                      Qt.KeyboardModifier.NoModifier, view.mapFromScene(on_label))
    assert opened == []
    assert _net_name(conn.id) == "RENAMED"


def _rename_in_dialog(win, segment_id, name, monkeypatch=None):
    from app.windows.dialogs.wire_properties_dialog import WirePropertiesDialog
    dlg = WirePropertiesDialog(segment_id)
    dlg._net.setText(name)
    dlg._save()
    return dlg


def test_net_rename_in_wire_properties_sticks(win):
    wire, conn = _connect_x1_x2(win)
    dlg = _rename_in_dialog(win, wire.segment_id, "MAIN_FEED")
    assert dlg.result() == dlg.DialogCode.Accepted and dlg.renamed == ("Net1", "MAIN_FEED")
    win._sync_wires()
    # Survives re-derivation, e.g. moving a component.
    item = next(i for i in win._scene.items()
                if getattr(i, "instance_id", None) == win.ids["X2"] and hasattr(i, "placement_id"))
    item.setPos(QPointF(130.0, 70.0))
    item.move_finished.emit(item.placement_id, 130.0, 70.0)
    assert _net_name(conn.id) == "MAIN_FEED"
    # A second wire joining by a shared pin takes the same name.
    a = _pin(win, win.ids["X1"], win.ids["X1_pins"][0])
    _draw(win, a, Point(a.x, 150.0))
    assert {w.segment.net_name for w in _wires(win)} == {"MAIN_FEED"}


def test_net_rename_renames_its_labels(win):
    wire, conn = _connect_x1_x2(win)
    _add_label(win, "OLD_NAME", wire.segment.points[1])
    from app.windows.dialogs.wire_properties_dialog import WirePropertiesDialog
    monkey = WirePropertiesDialog.exec
    try:
        WirePropertiesDialog.exec = lambda self: (self._net.setText("NEW_NAME"), self._save(),
                                                  self.result())[-1]
        win._edit_wire_properties(wire.segment_id)
    finally:
        WirePropertiesDialog.exec = monkey
    assert _net_name(conn.id) == "NEW_NAME"
    assert [l.net_name for l in nq.get_net_labels_for_sheet(win.ids["sheet"])] == [""], "labels only show"
    labels = [i for i in win._scene.items() if isinstance(i, NetLabelItem)]
    assert labels[0].display_name == "NEW_NAME" and not labels[0].automatic


def test_net_rename_to_existing_name_asks_to_connect(win, monkeypatch):
    wire, conn = _connect_x1_x2(win)
    _draw(win, Point(10.0, 150.0), Point(50.0, 150.0))
    _add_label(win, "TAKEN", Point(30.0, 150.0))
    asked = _answer_connect(monkeypatch, yes=False)
    dlg = _rename_in_dialog(win, wire.segment_id, "TAKEN")
    assert asked == ["TAKEN already exists (sheet 1) — connect this wire to TAKEN?"]
    assert dlg.result() != dlg.DialogCode.Accepted
    assert _net_name(conn.id) == "Net1"
    _answer_connect(monkeypatch, yes=True)
    dlg = _rename_in_dialog(win, wire.segment_id, "TAKEN")
    assert dlg.result() == dlg.DialogCode.Accepted
    win._sync_wires()
    assert {_net_name(w.segment.connection_id) for w in _wires(win)} == {"TAKEN"}


def test_blank_net_name_leaves_name_unchanged(win):
    wire, conn = _connect_x1_x2(win)
    _rename_in_dialog(win, wire.segment_id, "   ")
    assert _net_name(conn.id) == "Net1"


# ── Wire Type tool and two-line labels ────────────────────────────────────────

def _labels(win):
    return [i for i in win._scene.items() if isinstance(i, NetLabelItem)]


def _click(win, pt: Point):
    from PySide6.QtTest import QTest
    view = win._canvas
    QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton,
                     Qt.KeyboardModifier.NoModifier, view.mapFromScene(QPointF(pt.x, pt.y)))


def _key(win, key):
    from PySide6.QtTest import QTest
    QTest.keyClick(win._canvas.viewport(), key)


def test_tool_keys_and_escape(win, monkeypatch):
    from PySide6.QtWidgets import QInputDialog
    from app.canvas.sheet_scene import SceneMode
    picked = []
    monkeypatch.setattr(QInputDialog, "getItem",
                        staticmethod(lambda *a, **k: picked.append(a[3]) or ("", False)))
    _component("WIRE-0.75", "wire", cross_section_mm2=0.75)
    scene = win._scene
    for key, mode in ((Qt.Key.Key_W, SceneMode.WIRE), (Qt.Key.Key_L, SceneMode.LABEL),
                      (Qt.Key.Key_P, SceneMode.PORT)):
        _key(win, key)
        assert scene.mode == mode
        _key(win, Qt.Key.Key_Escape)
        assert scene.mode == SceneMode.SELECT
    asked = []
    scene.tool_requested.connect(asked.append)
    _key(win, Qt.Key.Key_T)
    assert asked == ["wire_type"]
    assert picked == [["WIRE-0.75"]]          # the picker offered the library's wire types
    assert scene.mode == SceneMode.SELECT     # cancelled picker → still in Select


def test_wire_type_tool_applies_type_and_adds_label(win, library):
    from app.canvas.sheet_scene import SceneMode
    wire, conn = _connect_x1_x2(win)
    win._start_wire_type_tool(library["wire"])
    assert win._scene.mode == SceneMode.WIRE_TYPE
    p0, p1 = wire.segment.points[0], wire.segment.points[1]
    _click(win, Point((p0.x + p1.x) / 2, p0.y + 1.0))   # near the wire, snaps onto it

    assert wtq.get_wire_connection(conn.id).wire_type_id == library["wire"]
    (label,) = _labels(win)
    assert label.label_data.net_name == ""                 # shows, does not name
    assert (label.display_name, label.wire_type) == ("Net1", "WIRE-1.5")
    assert win._scene.mode == SceneMode.WIRE_TYPE           # ready for the next wire

    # A second wire type on the same wire: type replaced, no second label.
    other = _component("WIRE-2.5", "wire", cross_section_mm2=2.5)
    win._start_wire_type_tool(other)
    _click(win, Point((p0.x + p1.x) / 2 + 3.0, p0.y))
    assert wtq.get_wire_connection(conn.id).wire_type_id == other
    (label,) = _labels(win)
    assert label.wire_type == "WIRE-2.5"
    # Clicking empty canvas does nothing.
    _click(win, Point(150.0, 250.0))
    assert len(_labels(win)) == 1


def test_follow_label_tracks_net_renames_and_names_net_once_renamed(win, library):
    wire, conn = _connect_x1_x2(win)
    win._start_wire_type_tool(library["wire"])
    p0, p1 = wire.segment.points[0], wire.segment.points[1]
    _click(win, Point((p0.x + p1.x) / 2, p0.y))
    _rename_in_dialog(win, wire.segment_id, "PUMP_FEED")
    win._sync_wires()
    (label,) = _labels(win)
    assert label.display_name == "PUMP_FEED" and label.label_data.net_name == ""
    # Typing into the label renames the net; the label still only shows it.
    label.label_edited.emit(label.label_data.id, "PUMP_MAIN")
    assert _net_name(conn.id) == "PUMP_MAIN"
    (label,) = _labels(win)
    assert label.label_data.net_name == "" and label.display_name == "PUMP_MAIN"
    assert db.fetchone("SELECT COUNT(*) AS c FROM nets WHERE name = ''")["c"] == 0


def test_label_shows_wire_type_and_shows_nothing_off_wire(win, library):
    wire, conn = _connect_x1_x2(win)
    wtq.apply_wire_properties(conn.id, library["wire"], None, None, None)
    item = _add_label(win, "SIG", wire.segment.points[1])
    assert (item.display_name, item.wire_type) == ("SIG", "WIRE-1.5")
    item.setPos(QPointF(180.0, 250.0))
    item.move_finished.emit(item.label_data.id, 180.0, 250.0)
    assert (item.display_name, item.wire_type) == ("?", "")
    assert _net_name(conn.id) == "SIG"


def test_strict_mode_refuses_violating_wire_type(win, library):
    db.set_project_setting("wire_enforcement", "strict")
    wire, conn = _connect_x1_x2(win)            # X2 pins have no Terminal Group
    win._start_wire_type_tool(library["wire"])
    p0, p1 = wire.segment.points[0], wire.segment.points[1]
    _click(win, Point((p0.x + p1.x) / 2, p0.y))
    assert wtq.get_wire_connection(conn.id).wire_type_id is None
    assert "not applied" in win.statusBar().currentMessage()
    assert _labels(win) == []


def test_placing_a_wire_component_starts_wire_type_tool(win, library):
    from app.canvas.sheet_scene import SceneMode
    before = db.fetchone("SELECT COUNT(*) AS c FROM component_instances")["c"]
    win.start_place_component(library["wire"])
    assert win._scene.mode == SceneMode.WIRE_TYPE
    assert win._scene.wire_type_id == library["wire"]
    assert db.fetchone("SELECT COUNT(*) AS c FROM component_instances")["c"] == before


# ── Wires in the Device Tree, under their harness ─────────────────────────────

def _harness(name) -> int:
    from app.database import instance_queries as iq
    from app.models.instance import HarnessData
    return iq.create_harness(HarnessData(name=name))


def _put_in_harness(inst_id, harness_id):
    db.execute("UPDATE component_instances SET harness_id=?, section_id=NULL WHERE id=?",
               (harness_id, inst_id))
    db.commit()


def _tree_wires(win) -> dict[str, list[str]]:
    """Device Tree: harness (or "Wires not in a harness") label → wire labels in it.
    Wires sit in the harness's Wires group (and possibly a loom) — section 80."""
    tree = win._device_tree_panel._tree
    out: dict[str, list[str]] = {}

    def owner(item):
        while item is not None and item.data(0, Qt.ItemDataRole.UserRole) in ("group", "loom"):
            item = item.parent()
        return item

    def walk(item):
        for i in range(item.childCount()):
            child = item.child(i)
            if child.data(0, Qt.ItemDataRole.UserRole) == "wire":
                out.setdefault(owner(item).text(0), []).append(child.text(0))
            walk(child)
    for i in range(tree.topLevelItemCount()):
        walk(tree.topLevelItem(i))
    return out


def _type_wire(win, wire, type_id):
    win._start_wire_type_tool(type_id)
    p0, p1 = wire.segment.points[0], wire.segment.points[1]
    _click(win, Point((p0.x + p1.x) / 2, p0.y))


def test_typed_wire_joins_its_connectors_harness(win, library):
    h = _harness("Engine Harness")
    _put_in_harness(win.ids["X1"], h)
    wire, conn = _connect_x1_x2(win)
    assert _tree_wires(win) == {}                      # no type yet: not listed
    _type_wire(win, wire, library["wire"])
    (parent, wires), = _tree_wires(win).items()
    assert "Engine Harness" in parent and "X1:1 → X2:2" in wires[0] and "1.5 mm²" in wires[0]


def test_wire_with_no_harness_end_is_listed_as_not_in_a_harness(win, library):
    wire, _ = _connect_x1_x2(win)
    _type_wire(win, wire, library["wire"])
    (parent, wires), = _tree_wires(win).items()
    assert "Wires not in a harness" in parent


def test_ends_in_different_harnesses_are_not_guessed(win, library):
    _put_in_harness(win.ids["X1"], _harness("Engine Harness"))
    _put_in_harness(win.ids["X2"], _harness("Body Harness"))
    wire, conn = _connect_x1_x2(win)
    _type_wire(win, wire, library["wire"])
    (parent, _), = _tree_wires(win).items()
    assert "Wires not in a harness" in parent
    hid, found = wtq.auto_harness(wtq.get_wire_connection(conn.id))
    assert hid is None and len(found) == 2


def test_wire_follows_connector_moved_to_another_harness(win, library):
    a, b = _harness("A-Harness"), _harness("B-Harness")
    _put_in_harness(win.ids["X1"], a)
    wire, _ = _connect_x1_x2(win)
    _type_wire(win, wire, library["wire"])
    _put_in_harness(win.ids["X1"], b)
    win._on_instance_updated(win.ids["X1"])           # what the Properties panel calls
    (parent, _), = _tree_wires(win).items()
    assert "B-Harness" in parent


def test_manual_harness_choice_and_harness_delete(win, library):
    from app.database import instance_queries as iq
    a, b = _harness("A-Harness"), _harness("B-Harness")
    _put_in_harness(win.ids["X1"], a)
    wire, conn = _connect_x1_x2(win)
    _type_wire(win, wire, library["wire"])
    wtq.set_wire_harness(conn.id, b)
    win._device_tree_panel.reload()
    (parent, _), = _tree_wires(win).items()
    assert "B-Harness" in parent
    iq.delete_harness(b)                               # back to following its connector
    win._device_tree_panel.reload()
    (parent, _), = _tree_wires(win).items()
    assert "A-Harness" in parent
    wtq.set_wire_harness(conn.id, None)                # deliberately in no harness
    win._device_tree_panel.reload()
    (parent, _), = _tree_wires(win).items()
    assert "Wires not in a harness" in parent


def test_wire_properties_harness_field(win, library):
    from app.windows.dialogs.wire_properties_dialog import WirePropertiesDialog
    a, b = _harness("A-Harness"), _harness("B-Harness")
    _put_in_harness(win.ids["X1"], a)
    wire, conn = _connect_x1_x2(win)
    dlg = WirePropertiesDialog(wire.segment_id)
    assert dlg._harness.itemText(0) == "Automatic  →  A-Harness"
    dlg._wire_type.setCurrentIndex(dlg._wire_type.findData(library["wire"]))
    dlg._harness.setCurrentIndex(dlg._harness.findData(b))
    dlg._save()
    c = wtq.get_wire_connection(conn.id)
    assert (c.harness_source, c.harness_id) == ("manual", b)
    dlg = WirePropertiesDialog(wire.segment_id)          # reopens showing the choice
    assert dlg._harness.currentData() == b


def test_device_tree_wire_double_click_shows_it_and_menu_opens_properties(win, library, monkeypatch):
    """Double-click a wire in the tree: it is selected on its sheet (section 82);
    Wire Properties is the right-click menu's (wire_activated)."""
    from app.windows.dialogs.wire_properties_dialog import WirePropertiesDialog
    opened = []
    monkeypatch.setattr(WirePropertiesDialog, "exec", lambda self: opened.append(self._segment_id) or 0)
    wire, _ = _connect_x1_x2(win)
    _type_wire(win, wire, library["wire"])
    panel = win._device_tree_panel
    tree = panel._tree
    loose = next(tree.topLevelItem(i) for i in range(tree.topLevelItemCount())
                 if "Wires not in a harness" in tree.topLevelItem(i).text(0))
    panel._on_double_click(loose.child(0), 0)
    assert opened == [] and wire.isSelected() and wire.selected_leg is None
    seg, sheet, _conn = loose.child(0).data(0, Qt.ItemDataRole.UserRole + 2)
    panel.wire_activated.emit(seg, sheet)          # right-click → Wire Properties…
    assert opened == [wire.segment_id]


# ── Feedback round 2: connector attach side, one wire one harness ─────────────

def test_connector_wires_attach_at_the_back_not_the_mating_face(win):
    from app.canvas.items.placement_item import PlacementItem
    item = next(i for i in win._scene.items()
                if isinstance(i, PlacementItem) and i.instance_id == win.ids["X1"])
    spine_x = item.mapToScene(QPointF(0.0, 0.0)).x()        # unmirrored: spine at local x 0
    tip_x = item.mapToScene(QPointF(6.0, 0.0)).x()          # mating face (cap / bar)
    for h in win._scene.pin_hits():
        if h.instance_id == win.ids["X1"]:
            assert abs(h.x - spine_x) < 1e-6 and abs(h.x - tip_x) > 5


def test_opening_a_sheet_reattaches_wires_saved_at_old_pin_positions(win):
    wire, conn = _connect_x1_x2(win)
    pts = list(wire.segment.points)
    old_end = Point(pts[0].x + 6.0, pts[0].y)                # where the pin used to be
    nq.update_wire_segment_points(wire.segment_id, [old_end] + pts[1:])
    win._open_sheet(win.ids["sheet"])
    (seg,) = nq.get_wire_segments_for_sheet(win.ids["sheet"])
    assert seg.points[0] == _pin(win, win.ids["X1"], win.ids["X1_pins"][0])
    c = wtq.get_wire_connection(conn.id)
    assert c.from_pin_id == win.ids["X1_pins"][0] and c.to_pin_id == win.ids["X2_pins"][1]


def test_wire_across_harnesses_is_in_none_coloured_and_reported(win, library):
    from app.windows.dialogs.wire_properties_dialog import WirePropertiesDialog
    a, b = _harness("Engine Harness"), _harness("Body Harness")
    _put_in_harness(win.ids["X1"], a)
    wire, conn = _connect_x1_x2(win)
    _type_wire(win, wire, library["wire"])
    wtq.set_wire_harness(conn.id, a)                         # chosen by hand earlier…
    _put_in_harness(win.ids["X2"], b)                        # …then the ends disagree
    win._on_instance_updated(win.ids["X2"])

    assert wtq.effective_harness(wtq.get_wire_connection(conn.id)) is None
    (parent, _), = _tree_wires(win).items()
    assert "Wires not in a harness" in parent
    assert wire.harness_conflict and "different harnesses" in wire.toolTip()
    dlg = WirePropertiesDialog(wire.segment_id)
    assert not dlg._harness.isEnabled()
    dlg._save()                                              # saving keeps the hand choice untouched
    assert wtq.get_wire_connection(conn.id).harness_id == a
    assert any(v.rule == "HARNESS" for v in nq.run_basic_drc(win.ids["sheet"]))
    net = next(n for n in wtq.get_net_wire_list() if n["wires"])
    assert any("one wire belongs to one harness" in v for v in net["wires"][0]["violations"])

    _put_in_harness(win.ids["X2"], a)                        # drawing corrected
    win._on_instance_updated(win.ids["X2"])
    assert not wire.harness_conflict
    (parent, _), = _tree_wires(win).items()
    assert "Engine Harness" in parent


# ── Connector mating snap ─────────────────────────────────────────────────────

def _connector_with_pins(name, n, gender, system="DT"):
    cid = cq.create_component(Component(
        id=None, name=name, component_type="connector", sub_type=None, manufacturer="Deutsch",
        part_number=name, description="", attributes={"gender": gender, "mating_system": system},
        pins=[], symbols=[],
    ))
    for i in range(n):
        cq.create_pin(ComponentPin(component_id=cid, pin_number=str(i + 1), gender=gender))
    return cid


def _drag(win, item, dx, dy, steps=6):
    """Drag a placement by (dx, dy) mm with real mouse events, grabbing its stub column."""
    from PySide6.QtTest import QTest
    view = win._canvas
    grab = item.mapToScene(item._body_rect.center())
    start = view.mapFromScene(grab)
    QTest.mousePress(view.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, start)
    for k in range(1, steps + 1):
        QTest.mouseMove(view.viewport(), view.mapFromScene(grab + QPointF(dx * k / steps, dy * k / steps)))
    QTest.mouseRelease(view.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                       view.mapFromScene(grab + QPointF(dx, dy)))


def _placed(win, inst_id):
    from app.canvas.items.placement_item import PlacementItem
    return next(i for i in win._scene.items()
                if isinstance(i, PlacementItem) and i.instance_id == inst_id)


@pytest.fixture
def mating(win):
    from test_wire_pin_links import _place
    recep = _connector_with_pins("DT04-4P-T", 4, "male")
    plug = _connector_with_pins("DT06-4S-T", 4, "female")
    plug2 = _connector_with_pins("DT06-2S-T", 2, "female")
    from app.database import matings as mq
    mq.add_mate(recep, plug)            # the library says they mate (§137)
    sheet = win.ids["sheet"]
    r = _place(recep, "X10", sheet, 40.0, 150.0)
    p = _place(plug, "X11", sheet, 80.0, 150.0)
    p2 = _place(plug2, "X12", sheet, 80.0, 220.0)
    from app.database import instance_queries as iq
    for inst in (p, p2):   # mirror the plugs so their faces point left, at the receptacle
        (pl,) = iq.get_placements_for_instance(inst)
        iq.update_placement_transform(pl.id, 0.0, True, False)
    win._open_sheet(sheet)
    return {"recep": r, "plug": p, "plug2": p2}


def _faces_meet(a, b) -> bool:
    fa, fb = a.mating_faces(), b.mating_faces()
    return set(fa) == set(fb) and all(
        abs(fa[n][0].x() - fb[n][0].x()) < 1e-6 and abs(fa[n][0].y() - fb[n][0].y()) < 1e-6 for n in fa)


def test_plug_snaps_onto_its_receptacle(win, mating):
    recep, plug = _placed(win, mating["recep"]), _placed(win, mating["plug"])
    target_x = recep.mating_faces()["1"][0].x()
    plug_x = plug.mating_faces()["1"][0].x()
    # Drag to ~2 mm short and 1 mm low of mated: it snaps the rest of the way.
    _drag(win, plug, (target_x - plug_x) + 2.0, 1.0)
    assert _faces_meet(recep, plug)
    assert plug.mated_with is recep
    assert "X11 mated with X10" in win.statusBar().currentMessage()
    stored = next(p for p in iq_placements(win) if p.instance_id == mating["plug"])
    assert (stored.x_mm, stored.y_mm) == (plug.pos().x(), plug.pos().y())


def iq_placements(win):
    from app.database import instance_queries as iq
    return iq.get_placements_for_sheet(win.ids["sheet"])


def test_no_snap_when_pin_counts_differ_or_too_far(win, mating):
    recep, plug2 = _placed(win, mating["recep"]), _placed(win, mating["plug2"])
    t = recep.mating_faces()["1"][0]
    f = plug2.mating_faces()["1"][0]
    _drag(win, plug2, (t.x() - f.x()) + 1.0, (t.y() - f.y()) + 0.5)   # 4-way vs 2-way
    assert plug2.mated_with is None and not _faces_meet(recep, plug2)

    plug = _placed(win, _placed(win, mating["plug"]).instance_id)
    t = recep.mating_faces()["1"][0]
    f = plug.mating_faces()["1"][0]
    _drag(win, plug, (t.x() - f.x()) + 6.0, (t.y() - f.y()))           # 6 mm short: too far
    assert plug.mated_with is None


def test_no_snap_between_two_male_connectors(win, mating):
    from test_wire_pin_links import _place
    from app.database import matings as mq
    male_b = _connector_with_pins("DT04-4P-B", 4, "male")
    mq.add_mate(male_b, _placed(win, mating["recep"]).placement_data.component_id)   # listed, still no snap
    other_male = _place(male_b, "X13", win.ids["sheet"], 80.0, 100.0)
    from app.database import instance_queries as iq
    (pl,) = iq.get_placements_for_instance(other_male)
    iq.update_placement_transform(pl.id, 0.0, True, False)
    win._open_sheet(win.ids["sheet"])
    recep, male = _placed(win, mating["recep"]), _placed(win, other_male)
    t, f = recep.mating_faces()["1"][0], male.mating_faces()["1"][0]
    _drag(win, male, (t.x() - f.x()) + 1.0, (t.y() - f.y()))
    assert male.mated_with is None



def test_ctrl_click_on_wire_highlights_it_in_device_tree(win):
    from PySide6.QtGui import QTransform
    from PySide6.QtTest import QTest
    wire, conn = _connect_x1_x2(win)
    tree = win._device_tree_panel
    p0, p1 = wire.segment.points[0], wire.segment.points[1]
    pt = QPointF((p0.x + p1.x) / 2, (p0.y + p1.y) / 2)
    view = win._canvas
    view.resize(900, 700)
    view.show()
    view.setTransform(QTransform.fromScale(6, 6))
    view.centerOn(pt)

    def cmd_click():
        QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton,
                         Qt.KeyboardModifier.ControlModifier, view.mapFromScene(pt))
    cmd_click()                                    # untyped: not listed in the tree
    assert "no wire type" in win.statusBar().currentMessage()
    wt = _component("WIRE-CC", "wire", cross_section_mm2=1.0)
    wtq.set_wire_type(conn.id, wt)
    tree.reload()
    cmd_click()
    lit = [i for i in tree._rows_of_type("wire") if i.background(0).color().name() == "#ffe680"]
    assert len(lit) == 1 and lit[0].data(0, Qt.ItemDataRole.UserRole + 2)[2] == conn.id
