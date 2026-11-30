# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Connectors fitted to a device's flying leads on the sheet (design log §145,
§148): a loose end dragged onto a free connector's pin, or a wire drawn on
from it (an extension), makes the connector a fitted part of the device;
the device is the library assembly its drawing matches, or a plain device
with "assembly not in the library" until Save as Device Assembly.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from PySide6.QtCore import QPointF

from app.canvas.items.wire_item import WireItem
from app.database import component_queries as cq
from app.database import instance_queries as iq
from app.database import lead_fitting as lf
from app.database import net_queries as nq
from app.database import report_queries as rq
from app.database.connection import db
from app.database.undo import undo
from app.models import device_parts as dp
from app.models.component import Component
from app.models.net import Point
from app.utils.wire_geometry import move_end
from test_device_layout import _drag
from test_device_parts import _items, _parts, _place, lib, qapp  # noqa: F401  (fixtures)


def _leads(lib, owner: int) -> list[WireItem]:
    """The device's flying leads (W2's conductors, loose at one end), by conductor."""
    rows = {r["connection_id"]: r["conductor_no"] for r in db.fetchall(
        "SELECT cc.connection_id, cc.conductor_no FROM cable_conductors cc JOIN cables c ON c.id = cc.cable_id "
        "WHERE c.owner_instance_id = ? AND c.name LIKE '%-W2'", (owner,))}
    wires = [it for it in lib["win"]._scene.items() if isinstance(it, WireItem)
             and it.segment.connection_id in rows]
    return sorted(wires, key=lambda w: rows[w.segment.connection_id])


def _pin(lib, desig: str, number: str):
    item = _items(lib)[desig]
    return next(h for h in lib["win"]._scene.pin_hits()
                if h.instance_id == item.instance_id and h.pin_number == number)


def _drop_end(lib, wire: WireItem, pin) -> None:
    """Drag the wire's loose end (its last point) onto the pin, as the user does."""
    before = list(wire.segment.points)
    after = move_end(before, False, Point(pin.x, pin.y))
    lib["win"]._scene.wire_end_moved.emit(wire, before, after)
    undo.mark()


def _rules(lib, rule: str) -> list[str]:
    return [v.message for v in nq.run_basic_drc(lib["sheet"]) if v.rule == rule]


def test_a_loose_end_dropped_onto_a_free_connector_fits_it(lib):
    win = lib["win"]
    a1 = _place(lib, lib["dev"], "A1", 60, 80, section=lib["sec"])
    x16 = _place(lib, lib["plug"], "X16", 220, 60, harness=lib["har"])    # not PUMP-KIT's MX-2S
    undo.mark()
    lead1, lead2 = _leads(lib, a1)
    end = lead1.segment.points[-1]

    # the real mouse: select the lead, press on its loose end, drag onto X16 pin 1
    win._scene.clearSelection()
    lead1.setSelected(True)
    pin = _pin(lib, "X16", "1")
    win._canvas.resize(1200, 900)
    win._canvas.centerOn(QPointF((end.x + pin.x) / 2, (end.y + pin.y) / 2))
    _drag(win, QPointF(end.x, end.y), QPointF(pin.x, pin.y))
    undo.mark()
    x = iq.get_instance(x16)
    assert x is not None and x.designation == "A1-X16" and x.parent_instance_id == a1
    assert x.part_role == "fitted" and x.harness_id is None and x.vehicle_section_id == lib["sec"]
    assert "A1-X16" in _items(lib), "its symbol shows the new name"
    assert win.statusBar().currentMessage().startswith("X16 is now A1-X16, fitted to A1's leads")
    row = db.fetchone("SELECT to_instance_id FROM wire_connections WHERE id = ?", (lead1.segment.connection_id,))
    assert row["to_instance_id"] == x16
    assert undo.undo_name == "Connect Lead"

    _drop_end(lib, _leads(lib, a1)[1], _pin(lib, "A1-X16", "2"))
    actual = lf.actual_assembly(a1)
    assert [(f.cable_slot, f.slot, f.cavities) for f in actual.fitted] == [("W2", "X16", {1: "1", 2: "2"})]
    assert iq.get_instance(a1).assembly_component_id is None, "PUMP-KIT has an MX-2S, not a DT06-2S"
    (msg,) = _rules(lib, "ASSEMBLY_NOT_IN_LIBRARY")
    assert msg.startswith("A1 (PUMP-CTRL) has A1-X16 fitted to its leads, but that assembly is not in the library")
    names = [ln.name for ln in rq.infrastructure_bom().in_category("Device assemblies")]
    assert names == ["PUMP-CTRL + fitted (not in the library)"]

    # Save as Device Assembly: the drawing into the library, A1 is now that assembly
    assert win.save_device_assembly(a1, "PUMP-KIT-16", "DH-0099")
    new = next(c for c in cq.get_all_components(dp.CTYPE_DEVICE_ASSEMBLY) if c.name == "PUMP-KIT-16")
    assert new.internal_part_number == "DH-0099" and new.attributes["designation_prefix"] == "A"
    da = dp.device_assembly(new.attributes)
    assert da.device_id == lib["dev"] and [(f.slot, f.cavities) for f in da.fitted] == [("X16", {1: "1", 2: "2"})]
    assert iq.get_instance(a1).assembly_component_id == new.id
    assert not _rules(lib, "ASSEMBLY_NOT_IN_LIBRARY")

    # undo takes it all back, one step at a time
    undo.mark()
    for _ in range(3):
        win.undo_steps(1)
    x = iq.get_instance(x16)
    assert x is not None and x.designation == "X16" and x.parent_instance_id is None and x.harness_id == lib["har"]


def test_which_connector_takes_a_lead_and_under_which_name(lib):
    win = lib["win"]
    a1 = _place(lib, lib["dev"], "A1", 60, 80, section=lib["sec"])
    a2 = _place(lib, lib["dev"], "A2", 60, 200, section=lib["sec"])
    x3 = _place(lib, lib["fit"], "X3", 220, 60, harness=lib["har"])
    x9 = _place(lib, lib["fit"], "X9", 220, 120, harness=lib["har"])
    other = _place(lib, lib["plug"], "X30", 320, 120, harness=lib["har"])
    undo.mark()
    lead = _leads(lib, a1)[0]

    # another device's part: refused
    _drop_end(lib, lead, _pin(lib, "A2-X1", "1"))
    assert win.statusBar().currentMessage().startswith("Not connected there: A2-X1 is part of A2")
    assert iq.get_instance(a2) is not None and _leads(lib, a1)[0].segment.points[-1] == lead.segment.points[-1]

    # a connector with harness wires: refused
    p, q = _pin(lib, "X9", "2"), _pin(lib, "X30", "1")
    win._scene.wire_drawn.emit([Point(p.x, p.y), Point(q.x, q.y)])
    undo.mark()
    _drop_end(lib, _leads(lib, a1)[0], _pin(lib, "X9", "1"))
    assert "has harness wires on its pins" in win.statusBar().currentMessage()
    assert iq.get_instance(x9).parent_instance_id is None

    # X3 is a slot of A1's device assemblies (PUMP-KIT): the next free one, X4
    _drop_end(lib, _leads(lib, a1)[0], _pin(lib, "X3", "1"))
    assert iq.get_instance(x3).designation == "A1-X4"
    assert other

    # both leads into the MX-2S as PUMP-KIT has them: A1 is PUMP-KIT (whatever the slot is called)
    _drop_end(lib, _leads(lib, a1)[1], _pin(lib, "A1-X4", "2"))
    assert iq.get_instance(a1).assembly_component_id == lib["asm"]
    assert "A1 is now PUMP-KIT (a device assembly in the library)." in win.statusBar().currentMessage()
    assert not _rules(lib, "ASSEMBLY_NOT_IN_LIBRARY")


def test_an_extension_is_the_devices_wire(lib):
    win = lib["win"]
    win._scene.snap_wire_ends = True
    a1 = _place(lib, lib["dev"], "A1", 60, 80, section=lib["sec"])
    x16 = _place(lib, lib["fit"], "X16", 260, 60, harness=lib["har"])
    undo.mark()
    lead1 = _leads(lib, a1)[0]
    end = lead1.segment.points[-1]
    pin = _pin(lib, "X16", "1")
    win._scene.wire_drawn.emit([Point(end.x, end.y), Point(end.x, pin.y), Point(pin.x, pin.y)])
    undo.mark()
    assert iq.get_instance(x16).designation == "A1-X16"
    ext = next(it for it in win._scene.items() if isinstance(it, WireItem) and it.segment.extension)
    assert ext.segment.owner_instance_id == a1 and not ext.segment.locked, "the device's, but editable"
    assert nq.get_junctions(lib["sheet"]), "joined to the lead by a junction"
    actual = lf.actual_assembly(a1)
    assert actual.fitted[0].cavities == {1: "1"} and set(actual.fitted[0].extensions) == {1}
    (msg,) = _rules(lib, "EXTENSION_LENGTH")
    assert "extends a lead of A1" in msg and "Default — verify" in msg
    assert not _rules(lib, "DEVICE_PIN_WIRED"), "the one wire allowed into a part connector (§146)"
    from app.database.wires import ensure_wire_numbers, wire_label
    ext_id = wire_label(ensure_wire_numbers().get(ext.segment.connection_id))
    assert ext_id and ext_id not in {r.wire_id for r in rq.wire_list()}, "not in the Wire List"
    db.execute("UPDATE wire_connections SET length_mm = 450 WHERE id = ?", (ext.segment.connection_id,))
    db.commit()
    assert not _rules(lib, "EXTENSION_LENGTH")
    parts = [p.text for ln in rq.infrastructure_bom().in_category("Device assembly parts") for p in ln.pieces]
    assert any(t.startswith("extension of a lead of A1  (450 mm)") for t in parts)

    # saved with the assembly, and made again when that assembly is placed
    assert win.save_device_assembly(a1, "PUMP-EXT")
    asm = next(c for c in cq.get_all_components(dp.CTYPE_DEVICE_ASSEMBLY) if c.name == "PUMP-EXT")
    (fit,) = dp.device_assembly(asm.attributes).fitted
    assert fit.extensions[1].length_mm == 450
    a5 = _place(lib, asm.id, "A5", 60, 220, section=lib["sec"])
    exts = db.fetchall("SELECT length_mm FROM wire_connections WHERE owner_instance_id = ? AND extension = 1", (a5,))
    assert [r["length_mm"] for r in exts] == [450]
    assert iq.get_instance(a5).assembly_component_id == asm.id
    win._sync_wires()
    assert iq.get_instance(a5).assembly_component_id == asm.id, "its drawing matches it"


def test_several_connectors_on_one_cable_and_deleting_one(lib):
    win = lib["win"]
    a2 = _place(lib, lib["asm"], "A2", 60, 80, section=lib["sec"])     # PUMP-KIT: MX-2S fitted as X3
    assert iq.get_instance(a2).assembly_component_id == lib["asm"]
    win._sync_wires()
    assert iq.get_instance(a2).assembly_component_id == lib["asm"], "as drawn: still PUMP-KIT"
    undo.mark()
    x3 = _items(lib)["A2-X3"]
    win._scene.clearSelection()
    x3.setSelected(True)
    win._delete_selected()
    undo.mark()
    assert iq.get_instance(a2).assembly_component_id is None
    assert "A2 is now PUMP-CTRL — PUMP-KIT's X3 was removed." in win.statusBar().currentMessage()

    x16 = _place(lib, lib["fit"], "X16", 260, 40)
    x17 = _place(lib, lib["fit"], "X17", 260, 120)
    undo.mark()
    _drop_end(lib, _leads(lib, a2)[0], _pin(lib, "X16", "1"))
    _drop_end(lib, _leads(lib, a2)[1], _pin(lib, "X17", "2"))
    actual = lf.actual_assembly(a2)
    assert [(f.slot, f.cavities) for f in actual.fitted] == [("X16", {1: "1"}), ("X17", {2: "2"})]
    assert x16 and x17


def test_a_joint_splice_is_the_devices_part(lib):
    win = lib["win"]
    win._scene.snap_wire_ends = True
    cq.create_component(Component(name="SPL-1", component_type="splice"))
    a1 = _place(lib, lib["dev"], "A1", 60, 80, section=lib["sec"])
    _place(lib, lib["fit"], "X16", 260, 60)
    lead1 = _leads(lib, a1)[0]
    end = lead1.segment.points[-1]
    pin = _pin(lib, "X16", "1")
    win._scene.wire_drawn.emit([Point(end.x, end.y), Point(end.x, pin.y), Point(pin.x, pin.y)])
    (jid, _x, _y), = nq.get_junctions(lib["sheet"])
    win._replace_junction_with_splice(jid)
    joint = next(p for p in _parts(a1).values() if p["part_role"] == "joint")
    assert joint["designation"] == "A1-S1" and joint["harness_id"] is None
    ext = next(it for it in win._scene.items() if isinstance(it, WireItem) and it.segment.extension)
    assert ext.segment.owner_instance_id == a1, "still the lead's extension, through the splice"
    assert lf.actual_assembly(a1).fitted[0].cavities == {1: "1"}
    parts = [p.text for ln in rq.infrastructure_bom().in_category("Device assembly parts") for p in ln.pieces]
    assert any(t.startswith("A1-S1 — for A1") for t in parts)


def test_the_parts_dialog_takes_several_connectors_per_cable(lib):
    from app.windows.dialogs import parts_dialog as pd
    comp = cq.get_component(lib["asm"])
    assert comp is not None
    dlg = pd.PartsDialog(comp)
    assert dlg._da_fit.rowCount() == 1
    dlg._da_add()
    assert dlg._da_fit.rowCount() == 2 and pd._cell(dlg._da_fit, 1, 2) == "X10"
    combo = dlg._da_fit.cellWidget(1, 1)
    combo.setCurrentIndex(combo.findData(lib["fit"]))
    dlg._da_fit.selectRow(1)
    dlg._da_show(1)
    cav = dlg._da_cav.cellWidget(1, 2)                  # conductor 2 into X10's cavity 1
    cav.setCurrentIndex(cav.findData("1"))
    dlg._da_fit.selectRow(0)
    dlg._da_show(0)
    cav0 = dlg._da_cav.cellWidget(1, 2)                 # … and out of X3
    cav0.setCurrentIndex(cav0.findData(""))
    dlg._da_fit.selectRow(1)
    dlg._save()
    da = dp.device_assembly(cq.get_component(lib["asm"]).attributes)
    assert [(f.cable_slot, f.slot, f.cavities) for f in da.fitted] == [("W2", "X3", {1: "1"}),
                                                                      ("W2", "X10", {2: "1"})]
