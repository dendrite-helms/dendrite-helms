# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Wire IDs given by hand, and dragging wires into looms in the Device Tree
(design log §110). Fixture as test_reports: X1, X2, X3 in Engine Harness;
wires X1:1 → X2:1 (W001), X1:2 → X3:1 (W002), the jumper X1:3 → X1:4 (W003).
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest
from PySide6.QtCore import QMimeData, QPointF, Qt
from PySide6.QtGui import QDropEvent

from app.database import report_queries as rq
from app.database import wire_type_queries as wtq
from app.database import wires as wq
from app.database.connection import db
from app.windows.panels import device_tree_panel as dtp

from test_harness_sheet import win  # noqa: F401
from test_reports import h  # noqa: F401
from test_wire_pin_links import qapp  # noqa: F401


@pytest.fixture
def typed(win, h):
    for key in ("w12", "w13", "jumper"):
        wtq.set_wire_type(win.ids[key], h["W10"])
    win._device_tree_panel.reload()
    return h


def _rows(tree):
    out = []

    def walk(item):
        out.append(item)
        for i in range(item.childCount()):
            walk(item.child(i))
    for i in range(tree.topLevelItemCount()):
        walk(tree.topLevelItem(i))
    return out


def _wire_row(panel, connection_id):
    return next(r for r in _rows(panel._tree) if r.data(0, dtp._ROLE_TYPE) == "wire"
                and connection_id in (r.data(0, dtp._ROLE_WIRE_PARTS) or []))


# ── Wire IDs ──────────────────────────────────────────────────────────────────

def test_rename_in_wire_properties_shows_everywhere(win, typed):
    from app.windows.dialogs.wire_properties_dialog import WirePropertiesDialog
    seg = db.fetchone("SELECT id FROM wire_segments WHERE connection_id = ?", (win.ids["w12"],))["id"]
    dlg = WirePropertiesDialog(seg)
    assert dlg._wire_id.text() == "W001" and dlg._wire_id.placeholderText() == "W001"
    dlg._wire_id.setText("ENG-12")
    dlg._save()
    assert dlg.wire_renamed
    number = wq.ensure_wire_numbers()[win.ids["w12"]]
    assert wq.wire_label(number) == "ENG-12"
    assert any(r.wire_id == "ENG-12" for r in rq.wire_list(win.ids["H"])), "wire list"
    bom = rq.harness_bom(win.ids["H"])
    assert any(p.text.startswith("ENG-12") for ln in bom.lines for p in ln.pieces), "BOM pieces"
    win._device_tree_panel.reload()
    assert "ENG-12" in _wire_row(win._device_tree_panel, win.ids["w12"]).text(0), "Device Tree"
    from app.database import wiring_table_queries as wtab
    cells = [r.cells.get("wire") for r in wtab.wiring_rows(win.ids["X1"])]
    assert "ENG-12" in cells, "wiring tables"


def test_duplicates_refused_and_empty_goes_back(win, typed):
    with pytest.raises(ValueError, match="already called"):
        wq.set_wire_name(win.ids["w13"], "W001")            # another wire's automatic ID
    wq.set_wire_name(win.ids["w12"], "MAIN")
    with pytest.raises(ValueError, match="already called MAIN"):
        wq.set_wire_name(win.ids["w13"], "MAIN")
    with pytest.raises(ValueError, match="40 characters"):
        wq.set_wire_name(win.ids["w13"], "X" * 41)
    assert wq.set_wire_name(win.ids["w12"], "  ") == "W001", "empty: the automatic ID again"
    assert wq.wire_label(wq.ensure_wire_numbers()[win.ids["w12"]]) == "W001"


def test_a_split_off_part_gets_its_own_id(win, typed):
    wq.set_wire_name(win.ids["w12"], "TRUNK")
    number = wq.ensure_wire_numbers()[win.ids["w12"]]
    db.execute("UPDATE wire_connections SET wire_number = ? WHERE id = ?", (number, win.ids["w13"]))
    db.commit()                                          # as two parts that were joined, now apart
    numbers = wq.ensure_wire_numbers()
    assert wq.wire_label(numbers[win.ids["w12"]]) == "TRUNK"
    assert wq.wire_label(numbers[win.ids["w13"]]).startswith("W"), "not a second TRUNK"


def test_rename_in_the_device_tree(win, typed, monkeypatch):
    from PySide6.QtWidgets import QInputDialog
    panel = win._device_tree_panel
    monkeypatch.setattr(QInputDialog, "getText", staticmethod(lambda *a, **k: ("ENG-7", True)))
    changed = []
    panel.wires_changed.connect(lambda: changed.append(1))
    assert panel.rename_wire(win.ids["w13"])
    assert "ENG-7" in _wire_row(panel, win.ids["w13"]).text(0) and changed


# ── Drag and drop into looms ──────────────────────────────────────────────────

def _drop_on(tree, item):
    tree.scrollToItem(item)
    rect = tree.visualItemRect(item)
    event = QDropEvent(QPointF(rect.center()), Qt.DropAction.MoveAction, QMimeData(),
                       Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    tree.dropEvent(event)


def test_drag_wires_into_a_loom_and_out_again(win, typed):
    panel = win._device_tree_panel
    loom = wq.create_loom(win.ids["H"], "Engine main")
    panel.reload()
    panel.show()
    tree = panel._tree
    tree.expandAll()
    tree.clearSelection()
    for key in ("w12", "w13"):
        _wire_row(panel, win.ids[key]).setSelected(True)
    tree._dragging = tree.dragged_wires()
    loom_row = next(r for r in _rows(tree) if r.data(0, dtp._ROLE_TYPE) == "loom")
    assert tree.drop_target(loom_row) == loom
    _drop_on(tree, loom_row)
    members = wq.loom_memberships()
    assert members.get(win.ids["w12"]) == loom and members.get(win.ids["w13"]) == loom
    tree = panel._tree
    tree.expandAll()
    tree.clearSelection()
    _wire_row(panel, win.ids["w12"]).setSelected(True)
    tree._dragging = tree.dragged_wires()
    group = next(r for r in _rows(tree) if r.data(0, dtp._ROLE_TYPE) == "group"
                 and r.data(0, dtp._ROLE_DROP) == (None, win.ids["H"]))
    _drop_on(tree, group)                                # onto the Wires group: out of the loom
    members = wq.loom_memberships()
    assert win.ids["w12"] not in members and members.get(win.ids["w13"]) == loom


def test_drops_refused_elsewhere(win, typed):
    panel = win._device_tree_panel
    other = wq.create_loom(win.ids["Body"], "Body loom")
    panel.reload()
    panel.show()
    tree = panel._tree
    tree.expandAll()
    tree.clearSelection()
    _wire_row(panel, win.ids["w12"]).setSelected(True)
    tree._dragging = tree.dragged_wires()
    rows = {r.data(0, dtp._ROLE_ID): r for r in _rows(tree) if r.data(0, dtp._ROLE_TYPE) == "loom"}
    assert other not in rows or tree.drop_target(rows[other]) is False, "another harness's loom"
    instance = next(r for r in _rows(tree) if r.data(0, dtp._ROLE_TYPE) == "instance")
    assert tree.drop_target(instance) is False, "not onto a connector"
    tree.clearSelection()
    instance.setSelected(True)
    assert tree.dragged_wires() == [], "a connector row is not dragged"


def test_drop_line_and_highlight_while_dragging(win, typed):
    """Reported: the Sheet tree shows a line where a sheet drops; wires get one too (§112)."""
    from PySide6.QtCore import QPoint
    panel = win._device_tree_panel
    loom = wq.create_loom(win.ids["H"], "Engine main")
    wq.set_wire_loom([win.ids["w12"]], loom)
    panel.reload()
    panel.show()
    tree = panel._tree
    tree.expandAll()
    tree.clearSelection()
    _wire_row(panel, win.ids["w13"]).setSelected(True)
    tree._dragging = tree.dragged_wires()
    loom_row = next(r for r in _rows(tree) if r.data(0, dtp._ROLE_TYPE) == "loom")
    rect = tree.visualItemRect(loom_row)
    box, y, _x = tree.indicator_at(rect.center())
    assert box == rect and y == rect.bottom(), "over the loom row: first in it"
    inside = _wire_row(panel, win.ids["w12"])                  # a wire already in the loom
    wire_rect = tree.visualItemRect(inside)
    box, y, _x = tree.indicator_at(QPoint(wire_rect.center().x(), wire_rect.top() + 1))
    assert box == rect and y == wire_rect.top(), "between its wires: the line above, the loom lit"
    connector = next(r for r in _rows(tree) if r.data(0, dtp._ROLE_TYPE) == "instance")
    assert tree.indicator_at(tree.visualItemRect(connector).center()) is None
    _drop_on(tree, inside)                                     # dropped between the loom's wires
    assert wq.loom_memberships().get(win.ids["w13"]) == loom
    assert panel._tree.indicator is None, "gone after the drop"



def test_a_wire_in_no_harness_dragged_into_one(win, typed, monkeypatch):
    """Reported on the 8a demo: a wire under "Wires not in a harness" could not be dragged in (§113)."""
    panel = win._device_tree_panel
    told = []
    monkeypatch.setattr(panel, "_tell", lambda title, text: told.append(text))
    wtq.set_wire_harness(win.ids["w13"], None)                 # deliberately in no harness
    panel.reload()
    panel.show()
    tree = panel._tree
    tree.expandAll()
    tree.clearSelection()
    _wire_row(panel, win.ids["w13"]).setSelected(True)
    tree._dragging = tree.dragged_wires()
    assert tree._dragging[0][1] is None
    harness_row = next(r for r in _rows(tree) if r.data(0, dtp._ROLE_TYPE) == "harness"
                       and r.data(0, dtp._ROLE_ID) == win.ids["H"])
    assert tree.indicator_at(tree.visualItemRect(harness_row).center()) is not None
    _drop_on(tree, harness_row)
    assert wq.group_harness(wq.physical_wire_of(win.ids["w13"])) == win.ids["H"] and not told
    # Its connectors in Engine Harness: dropped on Body Harness it is refused, with the reason.
    wtq.set_wire_harness(win.ids["w13"], None)
    panel.reload()
    tree = panel._tree
    tree.expandAll()
    tree.clearSelection()
    _wire_row(panel, win.ids["w13"]).setSelected(True)
    tree._dragging = tree.dragged_wires()
    body = next(r for r in _rows(tree) if r.data(0, dtp._ROLE_TYPE) == "harness"
                and r.data(0, dtp._ROLE_ID) == win.ids["Body"])
    _drop_on(tree, body)
    assert told and "in Engine Harness" in told[0] and wq.group_harness(wq.physical_wire_of(win.ids["w13"])) is None


def test_a_wire_between_two_harnesses_is_explained(win, typed, monkeypatch):
    from app.database import instance_queries as iq
    panel = win._device_tree_panel
    told = []
    monkeypatch.setattr(panel, "_tell", lambda title, text: told.append(text))
    inst = iq.get_instance(win.ids["X3"])
    inst.harness_id = win.ids["Body"]                          # W002: X1 (Engine) → X3 (Body)
    iq.update_instance(inst)
    panel._on_wires_dropped([[win.ids["w13"]]], None, win.ids["H"])
    assert told and "different harnesses" in told[0] and "X1 (Engine Harness)" in told[0] \
        and "X3 (Body Harness)" in told[0]
    assert wq.group_harness(wq.physical_wire_of(win.ids["w13"])) is None, "not moved"
