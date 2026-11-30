# SPDX-License-Identifier: AGPL-3.0-or-later
"""
When is a device with connectors fitted to its leads on the sheet a library
device assembly (design log §148)? The drawing matches an assembly when each
fitted connector agrees on

    - the connector part (an MX-2S is not a DT06-2S),
    - the cable it is fitted on (W2),
    - which lead goes into which cavity (lead 1 → 1, lead 2 → 2),
    - which leads run through an extension wire,

and NOT on the connector's number (the drawing's A1-X4 is the library's X3)
nor on an extension's wire type and length (typed for this harness).

The test library's PUMP-KIT is the PUMP-CTRL device with an MX-2S fitted on
its flying-lead cable W2 as X3: lead 1 → cavity 1, lead 2 → cavity 2.
Each test below is one case; the device's "placed as" (assembly_component_id)
says which assembly it is, None for the plain device.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.canvas.items.wire_item import WireItem
from app.database import component_queries as cq
from app.database import instance_queries as iq
from app.database.connection import db
from app.database.undo import undo
from app.models import device_parts as dp
from app.models.net import Point
from test_device_parts import _items, _place, lib, qapp  # noqa: F401  (fixtures)
from test_lead_fitting import _drop_end, _leads, _pin, _rules


def _is(lib, device: int):
    """The library assembly the device is now, by name, or None (the plain device)."""
    asm_id = iq.get_instance(device).assembly_component_id
    return cq.get_component(asm_id).name if asm_id else None


def _status(lib) -> str:
    return lib["win"].statusBar().currentMessage()


def _start(lib, part: str = "fit", desig: str = "X70"):
    """A plain PUMP-CTRL A1 with loose leads, and a free connector next to them."""
    a1 = _place(lib, lib["dev"], "A1", 60, 80, section=lib["sec"])
    x = _place(lib, lib[part], desig, 220, 60, harness=lib["har"])
    undo.mark()
    assert _is(lib, a1) is None
    return a1, x


def test_as_in_the_library_it_is_pump_kit(lib):
    a1, x70 = _start(lib)
    _drop_end(lib, _leads(lib, a1)[0], _pin(lib, "X70", "1"))
    _drop_end(lib, _leads(lib, a1)[1], _pin(lib, "A1-X70", "2"))
    assert iq.get_instance(x70).designation == "A1-X70"
    assert _is(lib, a1) == "PUMP-KIT"
    assert "A1 is now PUMP-KIT (a device assembly in the library)." in _status(lib)
    assert not _rules(lib, "ASSEMBLY_NOT_IN_LIBRARY")


def test_the_connectors_number_does_not_count(lib):
    # The free MX-2S is called X3, but PUMP-CTRL reserves X3 (PUMP-KIT's name
    # for its connector): fitted, it is renamed A1-X4 — and still PUMP-KIT.
    a1, x3 = _start(lib, desig="X3")
    _drop_end(lib, _leads(lib, a1)[0], _pin(lib, "X3", "1"))
    assert iq.get_instance(x3).designation == "A1-X4"
    _drop_end(lib, _leads(lib, a1)[1], _pin(lib, "A1-X4", "2"))
    assert _is(lib, a1) == "PUMP-KIT"


def test_one_lead_is_not_enough(lib):
    a1, _x = _start(lib)
    _drop_end(lib, _leads(lib, a1)[0], _pin(lib, "X70", "1"))
    assert _is(lib, a1) is None, "PUMP-KIT has lead 2 in cavity 2 as well"
    (msg,) = _rules(lib, "ASSEMBLY_NOT_IN_LIBRARY")
    assert msg.startswith("A1 (PUMP-CTRL) has A1-X70 fitted to its leads")
    _drop_end(lib, _leads(lib, a1)[1], _pin(lib, "A1-X70", "2"))
    assert _is(lib, a1) == "PUMP-KIT", "the second lead completes it"


def test_swapped_cavities_are_another_assembly(lib):
    a1, _x = _start(lib)
    _drop_end(lib, _leads(lib, a1)[0], _pin(lib, "X70", "2"))
    _drop_end(lib, _leads(lib, a1)[1], _pin(lib, "A1-X70", "1"))
    assert _is(lib, a1) is None
    assert _rules(lib, "ASSEMBLY_NOT_IN_LIBRARY")


def test_another_connector_part_is_another_assembly(lib):
    a1, _x = _start(lib, part="plug")               # a DT06-2S, not PUMP-KIT's MX-2S
    _drop_end(lib, _leads(lib, a1)[0], _pin(lib, "X70", "1"))
    _drop_end(lib, _leads(lib, a1)[1], _pin(lib, "A1-X70", "2"))
    assert _is(lib, a1) is None
    assert _rules(lib, "ASSEMBLY_NOT_IN_LIBRARY")


def test_undo_and_redo_keep_it_true_to_the_drawing(lib):
    win = lib["win"]
    a1, _x = _start(lib)
    _drop_end(lib, _leads(lib, a1)[0], _pin(lib, "X70", "1"))
    _drop_end(lib, _leads(lib, a1)[1], _pin(lib, "A1-X70", "2"))
    assert _is(lib, a1) == "PUMP-KIT"
    win.undo_steps(1)                               # lead 2 out again
    assert _is(lib, a1) is None
    win.redo_steps(1)
    assert _is(lib, a1) == "PUMP-KIT"


def test_which_leads_are_extended_counts_but_not_the_length(lib):
    win = lib["win"]
    win._scene.snap_wire_ends = True
    a1, _x = _start(lib)

    # lead 1 through an extension wire, lead 2 directly: not PUMP-KIT (no extension there)
    end = _leads(lib, a1)[0].segment.points[-1]
    pin = _pin(lib, "X70", "1")
    win._scene.wire_drawn.emit([Point(end.x, end.y), Point(end.x, pin.y), Point(pin.x, pin.y)])
    undo.mark()
    _drop_end(lib, _leads(lib, a1)[1], _pin(lib, "A1-X70", "2"))
    assert _is(lib, a1) is None
    ext = next(it for it in win._scene.items() if isinstance(it, WireItem) and it.segment.extension)
    db.execute("UPDATE wire_connections SET length_mm = 300 WHERE id = ?", (ext.segment.connection_id,))
    db.commit()
    assert win.save_device_assembly(a1, "PUMP-EXT")
    assert _is(lib, a1) == "PUMP-EXT"
    (fit,) = dp.device_assembly(cq.get_component(iq.get_instance(a1).assembly_component_id).attributes).fitted
    assert fit.extensions[1].length_mm == 300

    # another length: still PUMP-EXT
    db.execute("UPDATE wire_connections SET length_mm = 450 WHERE id = ?", (ext.segment.connection_id,))
    db.commit()
    win._sync_wires()
    assert _is(lib, a1) == "PUMP-EXT", "the length is typed per harness"

    # the extension deleted: lead 1 ends loose, A1 is neither assembly
    win._scene.clearSelection()
    ext.setSelected(True)
    win._delete_selected()
    undo.mark()
    assert _is(lib, a1) is None
    assert "A1 is now PUMP-CTRL — it no longer matches PUMP-EXT." in _status(lib)

    # lead 1 straight into cavity 1: no extension, as PUMP-KIT has it
    _drop_end(lib, _leads(lib, a1)[0], _pin(lib, "A1-X70", "1"))
    assert _is(lib, a1) == "PUMP-KIT"
