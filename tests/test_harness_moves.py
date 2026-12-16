# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Moving items to another harness (design log §134): the strict rules (every
wire open-ended, to a device, to an item moving along or already in the
target harness; not while still on the old harness sheet), the confirmation,
Split Wire Here and Split Wires Along a Line, several items in Properties,
Move to Harness in the Device Tree, Rename / Delete Harness, Move Everything.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest
from PySide6.QtWidgets import QMessageBox

from app.database import harness_moves as hm
from app.database import harness_queries as hq
from app.database import instance_queries as iq
from app.database import net_queries as nq
from app.database import wire_type_queries as wtq
from app.database import wires as wq
from app.database.connection import db
from app.models.net import Point

from test_harness_sheet import win  # noqa: F401  (fixture)
from test_wire_pin_links import _draw, _pin, _wires, qapp  # noqa: F401


def _harness_of(win, name: str) -> int | None:
    return iq.get_instance(win.ids[name]).harness_id


def _answer(monkeypatch, button=QMessageBox.StandardButton.Ok) -> list[str]:
    from app.windows import main_window as mw
    asked: list[str] = []
    monkeypatch.setattr(mw.QMessageBox, "question", lambda _p, _t, text, *a, **k: asked.append(text) or button)
    monkeypatch.setattr(mw.QMessageBox, "warning", lambda _p, _t, text, *a, **k: asked.append(text))
    return asked


# ── The rules ─────────────────────────────────────────────────────────────────

def test_a_wire_to_an_item_that_stays_refuses_the_move(win):
    plan = hm.check_move([win.ids["X2"]], None, win.ids["Body"])
    assert not plan.ok
    assert any("X1:1 → X2:1" in r and "runs to X1 in Engine Harness" in r for r in plan.refusals), plan.refusals
    assert "Split Wire Here" in plan.refusal_text()


def test_items_moving_together_take_their_wires(win, monkeypatch):
    asked = _answer(monkeypatch)
    assert win.move_items([win.ids["X1"], win.ids["X2"], win.ids["X3"]], None, win.ids["Body"])
    assert {_harness_of(win, x) for x in ("X1", "X2", "X3")} == {win.ids["Body"]}
    assert "3 wires go along" in asked[0]
    conn = wtq.get_wire_connection(win.ids["w12"])
    assert wtq.effective_harness(conn) == win.ids["Body"]


def test_not_while_on_the_old_harness_sheet(win):
    hq.add_connector_node(win.ids["hsheet"], win.ids["X2"], 100, 100)
    plan = hm.check_move([win.ids["X1"], win.ids["X2"], win.ids["X3"]], None, win.ids["Body"])
    assert plan.on_sheet == ["X2 on 'Engine Harness'"]
    assert "delete them there first" in plan.refusal_text()
    hq.delete_node(next(n.id for n in hq.get_nodes(win.ids["hsheet"]) if n.instance_id == win.ids["X2"]))
    assert hm.check_move([win.ids["X1"], win.ids["X2"], win.ids["X3"]], None, win.ids["Body"]).ok, \
        "instances on logical sheets do not refuse it"


def test_open_ends_devices_and_the_target_harness_are_fine(win):
    # Cut X1:1 → X2:1, so X2's piece ends loose.
    win._open_sheet(win.ids["logical"])
    w12 = next(w for w in _wires(win) if w.segment.connection_id == win.ids["w12"])
    mid = w12.segment.points[0]
    end = w12.segment.points[-1]
    win._split_wire_here(w12.segment_id, (mid.x + end.x) / 2, (mid.y + end.y) / 2)
    # X2:2 → X9 (already in Body Harness).
    x9 = iq.get_instance(win.ids["X9"])
    x9.harness_id = win.ids["Body"]
    iq.update_instance(x9)
    _draw(win, _pin(win, win.ids["X2"], db.fetchone(
        "SELECT id FROM pins WHERE component_id = (SELECT component_id FROM component_instances WHERE id = ?) "
        "AND pin_number = '2'", (win.ids["X2"],))["id"]),
        _pin(win, win.ids["X9"], db.fetchone(
            "SELECT id FROM pins WHERE component_id = (SELECT component_id FROM component_instances WHERE id = ?) "
            "AND pin_number = '1'", (win.ids["X9"],))["id"]))
    plan = hm.check_move([win.ids["X2"]], None, win.ids["Body"])
    assert plan.ok, plan.refusal_text()
    assert len(plan.wires) == 2, "its loose piece and the wire to X9"


def test_a_given_id_taken_in_the_target_falls_back_and_wires_leave_their_loom(win, monkeypatch):
    _answer(monkeypatch)
    loom = wq.create_loom(win.ids["H"], "Main")
    wq.set_wire_loom([win.ids["w13"]], loom)
    wq.set_wire_name(win.ids["w12"], "FEED")
    x9 = iq.get_instance(win.ids["X9"])
    x9.harness_id = win.ids["Body"]
    iq.update_instance(x9)
    win._open_sheet(win.ids["logical"])
    pin = db.fetchone("SELECT id FROM pins WHERE component_id = (SELECT component_id FROM component_instances "
                      "WHERE id = ?) AND pin_number = '1'", (win.ids["X9"],))["id"]
    start = _pin(win, win.ids["X9"], pin)
    _draw(win, start, Point(start.x + 30, start.y))          # a wire of X9, staying in Body Harness …
    x9_wire = next(r["id"] for r in db.fetchall("SELECT id FROM wire_connections WHERE from_instance_id = ? "
                                                "OR to_instance_id = ?", (win.ids["X9"], win.ids["X9"])))
    wq.set_wire_name(x9_wire, "FEED")                       # … called FEED too
    plan = hm.check_move([win.ids["X1"], win.ids["X2"], win.ids["X3"]], None, win.ids["Body"])
    assert plan.leaving_looms == 1
    number = wq.ensure_wire_numbers()[win.ids["w12"]]
    assert plan.renamed == [("FEED", wq.automatic_label(number))]
    hm.apply_move(plan)
    assert wq.wire_label(number) == wq.automatic_label(number)
    assert win.ids["w13"] not in wq.loom_memberships()


# ── Split Wire Here, Split Wires Along a Line ─────────────────────────────────

def test_split_wire_here_on_a_straight_wire(win):
    win._open_sheet(win.ids["logical"])
    seg = next(w.segment for w in _wires(win) if w.segment.connection_id == win.ids["w12"])
    a, b = seg.points[0], seg.points[-1]
    win._split_wire_here(seg.id, (a.x + b.x) / 2, (a.y + b.y) / 2)
    pieces = [w.segment for w in _wires(win) if w.segment.points[0] == a or w.segment.points[-1] == b]
    assert len(pieces) == 2
    gap = next(p for p in pieces if p.points[0] == a).points[-1]
    other = next(p for p in pieces if p.points[-1] == b).points[0]
    assert abs(((gap.x - other.x) ** 2 + (gap.y - other.y) ** 2) ** 0.5 - nq.SPLIT_GAP_MM) < 1e-6
    numbers = wq.ensure_wire_numbers()
    assert len({numbers[p.connection_id] for p in pieces}) == 2, "two wire IDs"
    t1, t2 = (wtq.get_wire_connection(p.connection_id) for p in pieces)
    assert (t1.wire_type_id, t1.harness_source) == (t2.wire_type_id, t2.harness_source)


@pytest.mark.parametrize("off", [0.06, 0.3, -0.9])
def test_split_wire_here_beside_the_centre_line(win, monkeypatch, off):
    """§187: wherever the menu offers it (1 mm to either side), the wire is split, on its own line."""
    import PySide6.QtWidgets as qw
    from PySide6.QtCore import QEvent, QPoint, QPointF

    class Menu(qw.QMenu):
        def exec(self, *_args):
            return next(a for a in self.actions() if a.text() == "Split Wire Here")
    monkeypatch.setattr(qw, "QMenu", Menu)
    win._open_sheet(win.ids["logical"])
    seg = next(w.segment for w in _wires(win) if w.segment.connection_id == win.ids["w12"])
    a, b = seg.points[0], seg.points[-1]
    assert len(seg.points) == 2 and a.y == b.y, "a straight, level wire"
    before = len(_wires(win))
    event = qw.QGraphicsSceneContextMenuEvent(QEvent.Type.GraphicsSceneContextMenu)
    event.setScenePos(QPointF(a.x + 30, a.y + off))
    event.setScreenPos(QPoint(5, 5))
    win._scene.contextMenuEvent(event)
    assert len(_wires(win)) == before + 1
    first = next(w.segment for w in _wires(win) if w.segment.points[0] == a)
    assert first.points[-1].y == a.y, "still straight"
    assert abs(first.points[-1].x - (a.x + 30 - nq.SPLIT_GAP_MM / 2)) < 1e-6, "the gap is centred on the click"


def test_split_takes_the_leg_clicked_and_refuses_far_away(win):
    win._open_sheet(win.ids["logical"])
    seg = next(w.segment for w in _wires(win) if w.segment.connection_id == win.ids["w12"])
    a = seg.points[0]
    corner, end = Point(a.x + 20, a.y), Point(a.x + 20, a.y + 40)
    nq.update_wire_segment_points(seg.id, [a, corner, end])
    assert nq.split_wire_gap(seg.id, a.x + 25, a.y + 15) is None, "not on the wire"
    new_id = nq.split_wire_gap(seg.id, a.x + 20.7, a.y + 15)      # right of the second, upright leg
    parts = {s.id: s.points for s in nq.get_wire_segments_for_sheet(win.ids["logical"])}
    assert parts[seg.id] == [a, corner, Point(a.x + 20, a.y + 14)]
    assert parts[new_id] == [Point(a.x + 20, a.y + 16), end]


def test_split_wires_along_a_line(win):
    win._open_sheet(win.ids["logical"])
    xs = [p.x for w in _wires(win) for p in w.segment.points]
    ys = [p.y for w in _wires(win) for p in w.segment.points]
    before = len(_wires(win))
    x = (min(xs) + max(xs)) / 2
    win._split_wires_along(x, min(ys) - 5, x, max(ys) + 5)
    assert len(_wires(win)) > before
    assert "split along the line" in win.statusBar().currentMessage()


# ── Properties with several items; Device Tree ────────────────────────────────

def test_properties_for_several_items(win, monkeypatch):
    _answer(monkeypatch)
    panel = win._props_panel
    x9 = iq.get_instance(win.ids["X9"])
    panel.show_instances([win.ids["X1"], win.ids["X9"]])
    assert panel._type_lbl.text() == "2 items selected" and not panel._desig_edit.isEnabled()
    assert panel._assign_combo.currentText() == "— several —"
    panel._apply_changes()                                 # "— several —": nothing changes
    assert iq.get_instance(win.ids["X9"]).harness_id == x9.harness_id
    panel.show_instances([win.ids["X1"], win.ids["X2"], win.ids["X3"]])
    combo = panel._assign_combo
    combo.setCurrentIndex(next(i for i in range(combo.count()) if combo.itemData(i) == ("harness", win.ids["Body"])))
    panel._apply_changes()
    assert {_harness_of(win, x) for x in ("X1", "X2", "X3")} == {win.ids["Body"]}


def test_one_item_in_properties_goes_through_the_rules(win, monkeypatch):
    asked = _answer(monkeypatch)
    panel = win._props_panel
    panel.show_instance(win.ids["X2"])
    combo = panel._assign_combo
    combo.setCurrentIndex(next(i for i in range(combo.count()) if combo.itemData(i) == ("harness", win.ids["Body"])))
    panel._apply_changes()
    assert _harness_of(win, "X2") == win.ids["H"], "refused"
    assert any("runs to X1" in a for a in asked)


def test_device_tree_move_and_drop(win, monkeypatch):
    _answer(monkeypatch)
    tree = win._device_tree_panel
    tree._tree.items_dropped.emit([win.ids["X1"], win.ids["X2"], win.ids["X3"]], win.ids["Body"])
    assert _harness_of(win, "X1") == win.ids["Body"]


# ── Rename, Delete, Move Everything ───────────────────────────────────────────

def test_rename_harness_and_its_sheet(win, monkeypatch):
    from PySide6.QtWidgets import QInputDialog
    monkeypatch.setattr(QInputDialog, "getText", staticmethod(lambda *a, **k: ("Engine Loom A", True)))
    _answer(monkeypatch, QMessageBox.StandardButton.Yes)
    win._rename_harness(win.ids["H"])
    assert db.fetchone("SELECT name FROM harnesses WHERE id = ?", (win.ids["H"],))["name"] == "Engine Loom A"
    assert db.fetchone("SELECT name FROM sheets WHERE id = ?", (win.ids["hsheet"],))["name"] == "Engine Loom A"
    assert _harness_of(win, "X1") == win.ids["H"], "nothing moves"
    with pytest.raises(ValueError, match="already exists"):
        hm.rename_harness(win.ids["H"], "body harness")


def test_move_everything_then_delete_the_empty_harness(win, monkeypatch):
    _answer(monkeypatch)
    with pytest.raises(ValueError, match="still has 3 items"):
        hm.delete_harness(win.ids["H"])
    win._move_everything(win.ids["H"], win.ids["Body"])
    assert hm.harness_items(win.ids["H"]) == []
    hm.delete_harness(win.ids["H"])
    assert db.fetchone("SELECT 1 FROM harnesses WHERE id = ?", (win.ids["H"],)) is None
    assert hq.sheet_harness_id(win.ids["hsheet"]) is None, "its empty sheet shows no harness now"


def test_delete_refused_while_its_sheet_has_something(win):
    hq.add_breakout(win.ids["hsheet"], 10, 10)
    for x in ("X1", "X2", "X3"):
        inst = iq.get_instance(win.ids[x])
        inst.harness_id = None
        iq.update_instance(inst)
    with pytest.raises(ValueError, match="still has something drawn"):
        hm.delete_harness(win.ids["H"])


def test_knife_mode_draws_and_emits(win):
    from PySide6.QtCore import QPointF
    from app.canvas.sheet_scene import SceneMode
    win._open_sheet(win.ids["logical"])
    scene = win._scene
    got = []
    scene.knife_cut.connect(lambda *a: got.append(a))
    scene.set_mode(SceneMode.KNIFE)
    scene._start_knife(QPointF(10, 10))
    scene._finish_knife(QPointF(10, 90))
    assert got == [(10.0, 10.0, 10.0, 90.0)] and scene._knife is None
