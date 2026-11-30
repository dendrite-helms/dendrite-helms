# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Net labels only show their net; nets are named deliberately (design log §126):
placing a label asks nothing, a taken name asks "connect?", a wire cut in two
stays one net, and Cut Net Here / Separate from Net split a net on purpose.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.canvas.items.net_label_item import NetLabelItem
from app.canvas.sheet_scene import SheetScene
from app.database import net_queries as nq
from app.database.connection import db
from app.models.net import Point

from test_wire_pin_links import _pin, _wires, qapp, win  # noqa: F401  (fixtures)


def _net(conn_id) -> tuple[int, str]:
    row = db.fetchone("SELECT n.id, n.name FROM wire_connections wc JOIN nets n ON n.id = wc.net_id "
                      "WHERE wc.id = ?", (conn_id,))
    return row["id"], row["name"]


def _labels(win) -> list[NetLabelItem]:
    return [it for it in win._scene.items() if isinstance(it, NetLabelItem)]


def _three_leg_wire(win):
    """X1:1 → down → across → up → X2:1, with a middle leg (index 1) to cut."""
    a = _pin(win, win.ids["X1"], win.ids["X1_pins"][0])
    b = _pin(win, win.ids["X2"], win.ids["X2_pins"][0])
    win._scene.wire_drawn.emit([a, Point(a.x, 150.0), Point(b.x, 150.0), b])
    (wire,) = _wires(win)
    return wire


def _named(win, name):
    wire = _three_leg_wire(win)
    nq.rename_net(wire.segment.net_id, name)
    win._sync_wires()
    return wire.segment_id


def _conns(win) -> dict[int, int]:
    """wire segment id → connection id, as on the sheet now."""
    return {w.segment_id: w.segment.connection_id for w in _wires(win)}


# ── Labels ────────────────────────────────────────────────────────────────────

def test_placing_a_label_asks_nothing_and_shows_the_net(win):
    wire = _three_leg_wire(win)
    win._on_label_placed(100.0, 150.4)                    # near the middle leg: snaps onto it
    (label,) = _labels(win)
    assert label.label_data.net_name == "" and (label.label_data.x, label.label_data.y) == (100.0, 150.0)
    assert label.display_name == _net(wire.segment.connection_id)[1] and label.automatic, \
        "an automatic name (Net1) is drawn in italics"
    label.label_edited.emit(label.label_data.id, "PUMP")
    (label,) = _labels(win)
    assert label.display_name == "PUMP" and not label.automatic, "a given name, upright"


def test_a_label_on_a_wire_on_no_pin_gives_it_a_net_to_show(win):
    win._scene.wire_drawn.emit([Point(10.0, 200.0), Point(60.0, 200.0)])
    win._on_label_placed(30.0, 200.0)
    (label,) = _labels(win)
    assert label.display_name.startswith("Net")


def test_a_label_on_no_wire_says_so_when_renamed(win):
    win._on_label_placed(10.0, 250.0)
    (label,) = _labels(win)
    assert label.display_name == "?"
    win._on_label_renamed(label.label_data.id, "X")
    assert "on no wire" in win.statusBar().currentMessage()


# ── A wire cut in two ─────────────────────────────────────────────────────────

def test_delete_this_leg_keeps_both_pieces_on_the_net(win):
    seg = _named(win, "FEED")
    win._delete_wire_legs([(seg, 1)])
    conns = _conns(win)
    assert len(conns) == 2
    nets = {_net(c) for c in conns.values()}
    assert len(nets) == 1 and next(iter(nets))[1] == "FEED", "one net, still FEED"
    win._sync_wires()
    assert len({_net(c) for c in _conns(win).values()}) == 1, "and it stays so"
    wire = next(w for w in _wires(win) if w.segment_id == seg)
    assert SheetScene._net_in_pieces(wire), "two pieces joined by name: Separate from Net is offered"


def test_cut_net_here_gives_the_far_side_its_own_net(win):
    seg = _named(win, "FEED")
    win._cut_net(seg, 1)
    conns = _conns(win)
    here = _net(conns[seg])[1]
    (far,) = [_net(c)[1] for s, c in conns.items() if s != seg]
    assert here == "FEED" and far.startswith("Net")
    assert win.statusBar().currentMessage() == f"Net FEED cut — this side is FEED, the other side {far}."
    win._sync_wires()
    assert _net(_conns(win)[seg])[1] == "FEED" and far in {_net(c)[1] for c in _conns(win).values()}


def test_cut_net_here_on_an_automatic_net(win):
    wire = _three_leg_wire(win)
    seg, (_id, name) = wire.segment_id, _net(wire.segment.connection_id)
    win._cut_net(seg, 1)
    names = {_net(c)[1] for c in _conns(win).values()}
    assert len(names) == 2, "an automatic net is split by the cut itself"
    assert win.statusBar().currentMessage().startswith(f"Net {name} cut — this side is ")


def test_cut_net_here_where_the_sides_stay_connected(win):
    seg = _named(win, "FEED")
    a = _pin(win, win.ids["X1"], win.ids["X1_pins"][0])
    b = _pin(win, win.ids["X2"], win.ids["X2_pins"][0])
    win._scene.wire_drawn.emit([a, Point(a.x, 180.0), Point(b.x, 180.0), b])   # a second path
    win._cut_net(seg, 1)
    assert {_net(c)[1] for c in _conns(win).values()} == {"FEED"}
    assert "still one net" in win.statusBar().currentMessage()


# ── Separate from Net ─────────────────────────────────────────────────────────

def test_separate_from_net(win):
    seg = _named(win, "FEED")
    win._delete_wire_legs([(seg, 1)])
    other = next(s for s in _conns(win) if s != seg)
    win._separate_from_net(other)
    conns = _conns(win)
    assert _net(conns[seg])[1] == "FEED"
    new = _net(conns[other])[1]
    assert new.startswith("Net") and new in win.statusBar().currentMessage()
    win._sync_wires()
    assert _net(_conns(win)[other])[1] == new, "kept through re-derivation"
    for w in _wires(win):
        assert not SheetScene._net_in_pieces(w), "each net is one piece now"


def test_separate_from_net_on_a_net_in_one_piece(win):
    seg = _named(win, "FEED")
    wire = next(w for w in _wires(win) if w.segment_id == seg)
    assert not SheetScene._net_in_pieces(wire)
    win._separate_from_net(seg)
    assert _net(_conns(win)[seg])[1] == "FEED"
    assert "one piece" in win.statusBar().currentMessage()
