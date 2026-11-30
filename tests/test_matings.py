# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Phase 8c-2 — mating (design log §137): the library's Mates with lists decide
which connectors may snap together; connectors are mated while drawn snapped
together on a logical sheet; nets pass through a mated pair pin by pin;
"connect?" when the two sides have different names; Unmate; the check for a
pair the library no longer lists; the one-time upgrade of older projects.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from unittest.mock import patch

import pytest
from PySide6.QtWidgets import QMessageBox

from app.database import component_queries as cq
from app.database import instance_queries as iq
from app.database import matings as mq
from app.database import net_queries as nq
from app.database.connection import db
from app.models.net import Point
from test_phase5_ui import _connector_with_pins, _drag, _placed
from test_wire_pin_links import _place, qapp, win  # noqa: F401  (fixtures)


@pytest.fixture
def pair(win):
    recep = _connector_with_pins("DT04-4P-T", 4, "male")
    plug = _connector_with_pins("DT06-4S-T", 4, "female")
    other = _connector_with_pins("MX-4S", 4, "female")        # fits, but not listed
    mq.add_mate(recep, plug)
    sheet = win.ids["sheet"]
    r = _place(recep, "X10", sheet, 40.0, 150.0)
    p = _place(plug, "X11", sheet, 80.0, 150.0)
    o = _place(other, "X12", sheet, 80.0, 220.0)
    for inst in (p, o):            # faces pointing left, at the receptacle
        (pl,) = iq.get_placements_for_instance(inst)
        iq.update_placement_transform(pl.id, 0.0, True, False)
    win._open_sheet(sheet)
    return {"recep": r, "plug": p, "other": o, "c_recep": recep, "c_plug": plug, "c_other": other}


def _pin_at(win, inst, num) -> Point:
    h = next(h for h in win._scene.pin_hits() if h.instance_id == inst and h.pin_number == num)
    return Point(h.x, h.y)


def _wire_from(win, inst, num, dx) -> int:
    """A loose wire from a pin, dx mm sideways; returns its segment id."""
    from app.canvas.items.wire_item import WireItem
    before = {it.segment_id for it in win._scene.items() if isinstance(it, WireItem)}
    a = _pin_at(win, inst, num)
    win._scene.wire_drawn.emit([a, Point(a.x + dx, a.y)])
    (seg,) = {it.segment_id for it in win._scene.items() if isinstance(it, WireItem)} - before
    return seg


def _net_of(win, seg) -> tuple[int, str]:
    s = next(s for s in nq.get_wire_segments_for_sheet(win.ids["sheet"]) if s.id == seg)
    return s.net_id, s.net_name


def _snap(win, mover, onto):
    t, f = onto.mating_faces()["1"][0], mover.mating_faces()["1"][0]
    _drag(win, mover, (t.x() - f.x()) + 1.5, (t.y() - f.y()) + 0.5)


# ── Library ───────────────────────────────────────────────────────────────────

def test_mates_with_lists(win, pair):
    assert mq.allowed(pair["c_recep"], pair["c_plug"]) and mq.allowed(pair["c_plug"], pair["c_recep"])
    assert not mq.allowed(pair["c_recep"], pair["c_other"])
    assert mq.mates_of(pair["c_plug"]) == [pair["c_recep"]]
    two_way = _connector_with_pins("DT06-2S-T", 2, "female")
    names = [n for _i, n in mq.candidates(pair["c_recep"])]
    assert "MX-4S" in names and "DT06-2S-T" not in names and "DT06-4S-T" not in names
    with pytest.raises(ValueError, match="same pin numbers"):
        mq.add_mate(pair["c_recep"], two_way)
    with pytest.raises(ValueError, match="own counterpart"):
        mq.add_mate(pair["c_recep"], pair["c_recep"])
    mq.remove_mate(pair["c_plug"], pair["c_recep"])
    assert not mq.allowed(pair["c_recep"], pair["c_plug"])


def test_mating_tab(win, pair):
    from app.windows.panels.component_detail_panel import ComponentDetailPanel
    panel = ComponentDetailPanel()
    panel.show_component(pair["c_recep"])
    tab = panel._tabs.indexOf(panel._mating_tab)
    assert panel._tabs.isTabVisible(tab) and panel._tabs.tabText(tab) == "Mating  (1)"
    assert panel._mates_list.item(0).text().startswith("DT06-4S-T")
    with patch("app.windows.panels.component_detail_panel.QInputDialog.getItem", return_value=("MX-4S", True)):
        panel._add_mate()
    assert mq.allowed(pair["c_recep"], pair["c_other"]) and panel._mates_list.count() == 2
    panel._mates_list.setCurrentRow(0)
    panel._remove_mate()
    assert panel._mates_list.count() == 1
    panel.show_component(cq.create_component(__import__("app.models.component", fromlist=["x"]).Component(
        name="W", component_type="wire")))
    assert not panel._tabs.isTabVisible(tab)


# ── On the sheet ──────────────────────────────────────────────────────────────

def test_only_a_listed_counterpart_snaps(win, pair):
    recep, other = _placed(win, pair["recep"]), _placed(win, pair["other"])
    _snap(win, other, recep)
    assert other.mated_with is None
    assert "X12 does not snap onto X10: MX-4S has no Mates with list" in win.statusBar().currentMessage()
    mq.add_mate(pair["c_other"], _connector_with_pins("ELSE-4P", 4, "male"))
    _drag(win, other, 20.0, 0.0)                     # away, then onto it again
    _snap(win, other, recep)
    assert "MX-4S does not list DT04-4P-T under Mates with" in win.statusBar().currentMessage()


def test_nets_pass_through_a_mated_pair_and_come_apart(win, pair):
    recep, plug = _placed(win, pair["recep"]), _placed(win, pair["plug"])
    wa = _wire_from(win, pair["recep"], "1", -15)
    wb = _wire_from(win, pair["plug"], "1", 15)
    wc = _wire_from(win, pair["plug"], "2", 15)
    assert _net_of(win, wa)[0] != _net_of(win, wb)[0]
    _snap(win, plug, recep)
    assert plug.mated_with is recep and recep.mated_with is plug
    assert "X11 mated with X10." in win.statusBar().currentMessage()
    assert mq.mated_instances() == [tuple(sorted((pair["recep"], pair["plug"])))]
    assert _net_of(win, wa)[0] == _net_of(win, wb)[0], "X10:1 and X11:1 are one net"
    assert _net_of(win, wc)[0] != _net_of(win, wa)[0]
    assert len(nq.net_pieces(_net_of(win, wa)[0])) == 1

    # the two names sit each on its own side of the faces
    na = recep.mapRectToScene(recep.text_rects()["name"])
    nb = plug.mapRectToScene(plug.text_rects()["name"])
    assert not na.intersects(nb)

    win._scene.unmate_requested.emit(plug.placement_id)              # right-click → Unmate
    assert plug.mated_with is None and not mq.mated_instances()
    assert "X11 unmated from X10." in win.statusBar().currentMessage()
    assert _net_of(win, wa)[0] != _net_of(win, wb)[0], "automatic names: apart again"
    assert abs(plug.pos().x() - (recep.pos().x() + 6 + 10)) < 1e-6 or plug.pos().x() > recep.pos().x() + 10


def test_given_names_stay_shared_after_unmating(win, pair):
    recep, plug = _placed(win, pair["recep"]), _placed(win, pair["plug"])
    wa = _wire_from(win, pair["recep"], "1", -15)
    wb = _wire_from(win, pair["plug"], "1", 15)
    nq.rename_net(_net_of(win, wa)[0], "CAN_H")
    win._sync_wires()
    _snap(win, plug, recep)
    assert _net_of(win, wb)[1] == "CAN_H"
    win._scene.unmate_requested.emit(plug.placement_id)
    msg = win.statusBar().currentMessage()
    assert "X11 unmated from X10. 1 net still shares a name across them (CAN_H)" in msg
    assert "Separate from Net" in msg
    assert _net_of(win, wb)[1] == "CAN_H"


def _answer(text):
    return patch.object(QMessageBox, "exec", lambda self: 0), patch.object(
        QMessageBox, "clickedButton", lambda self: next(b for b in self.buttons() if b.text() == text))


def test_different_names_ask_first(win, pair):
    recep, plug = _placed(win, pair["recep"]), _placed(win, pair["plug"])
    wa = _wire_from(win, pair["recep"], "1", -15)
    wb = _wire_from(win, pair["plug"], "1", 15)
    nq.rename_net(_net_of(win, wa)[0], "CAN_H")
    nq.rename_net(_net_of(win, wb)[0], "CAN_X")
    win._sync_wires()
    start = plug.pos()
    exec_, clicked = _answer("Don't Mate")
    with exec_, clicked:
        _snap(win, plug, recep)
    assert plug.pos() == start and plug.mated_with is None and not mq.mated_instances()
    assert "X11 not mated with X10" in win.statusBar().currentMessage()
    assert (_net_of(win, wa)[1], _net_of(win, wb)[1]) == ("CAN_H", "CAN_X")
    stored = next(p for p in iq.get_placements_for_sheet(win.ids["sheet"]) if p.instance_id == pair["plug"])
    assert (stored.x_mm, stored.y_mm) == (start.x(), start.y())

    exec_, clicked = _answer("Connect")
    with exec_, clicked:
        _snap(win, plug, recep)
    assert plug.mated_with is recep
    assert _net_of(win, wa)[1] == _net_of(win, wb)[1] == "CAN_H", "the counterpart's name"


def test_check_for_a_pair_no_longer_listed(win, pair):
    recep, plug = _placed(win, pair["recep"]), _placed(win, pair["plug"])
    _snap(win, plug, recep)
    assert not [v for v in nq.run_basic_drc(win.ids["sheet"]) if v.rule == "MATING_NOT_ALLOWED"]
    mq.remove_mate(pair["c_recep"], pair["c_plug"])
    (v,) = [v for v in nq.run_basic_drc(win.ids["sheet"]) if v.rule == "MATING_NOT_ALLOWED"]
    assert v.message == ("X10 and X11 are snapped together, but DT04-4P-T and DT06-4S-T do not list each "
                         "other under Mates with (library).")


def test_upgrade_keeps_pairs_drawn_together(win, pair):
    from app.canvas.matings import scan_project_matings
    recep, plug = _placed(win, pair["recep"]), _placed(win, pair["plug"])
    _snap(win, plug, recep)
    db.execute("DELETE FROM component_mates")
    db.execute("DELETE FROM connector_matings")
    db.execute("INSERT INTO project_settings (key, value) VALUES ('matings_from_sheets', '1')")
    db.commit()
    assert scan_project_matings() == 1
    assert mq.allowed(pair["c_recep"], pair["c_plug"]) and len(mq.mated_instances()) == 1
    assert db.get_project_setting("matings_from_sheets") is None
    assert scan_project_matings() == 0, "once"


def test_mates_travel_with_the_library(win, pair, tmp_path):
    from app.models.project import ProjectModel, project
    from app.utils import seed_importer as si
    data = si.export_seed_data()
    entry = next(c for c in data["components"] if c["name"] == "DT04-4P-T")
    assert entry["mates_with"] == ["DT06-4S-T"]
    project.close_project()
    other = ProjectModel()
    other.new_project(tmp_path / "o.dhelms", "O")
    si.import_seed_file()                                   # the seed library's DT pair
    ids = {c.name: c.id for c in cq.get_all_components()}
    assert mq.allowed(ids["DT04-2P"], ids["DT06-2S"])
    si.import_seed_data(data)
    ids = {c.name: c.id for c in cq.get_all_components()}
    assert mq.allowed(ids["DT04-4P-T"], ids["DT06-4S-T"])
    other.close_project()
