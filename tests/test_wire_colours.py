# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Design log §170: View → Wire Colours draws wires in their wire type's colour;
a device ticked "Wires end on its pins without terminals" (and a test
contact) asks for no Terminal Group; the component dialog keeps a device's
parts when it is saved.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.ai_access import tools
from app.database import component_queries as cq
from app.database.connection import db
from app.models.component import Component, ComponentPin
from test_ai_access import drawn  # noqa: F401  (fixture)
from test_device_parts import lib, qapp  # noqa: F401  (fixtures)


def test_colour_codes():
    from app.canvas.wire_colours import colour_of
    assert colour_of("RD").name() == "#e02020" and colour_of("red").name() == "#e02020"
    assert colour_of("GNYE").name() == colour_of("GN").name()
    assert colour_of("") is None and colour_of("XX") is None


def test_wires_in_their_colour_only_when_switched_on(drawn):
    from app.canvas import wire_colours
    from app.canvas.items.wire_item import WireItem
    lib = drawn
    cq.create_component(Component(name="FLRY-0.5-RD", component_type="wire",
                                  attributes={"cross_section_mm2": 0.5, "color": "RD"}))
    wire = next(p for p in tools.get_item("X5")["pins"] if p["pin"] == "1")["wires"][0]
    lib["win"].ai_edit("Type", [{"op": "set_wire", "wire": wire, "wire_type": "FLRY-0.5-RD"}])
    from app.database.wires import ensure_wire_numbers, wire_label
    conn = next(c for c, n in ensure_wire_numbers().items() if wire_label(n) == wire)

    def colours():
        return {w.segment.connection_id: getattr(w, "_colour", None)
                for w in lib["win"]._scene.items() if isinstance(w, WireItem)}
    assert not any(colours().values()), "off to start with: drawn as before"
    lib["win"]._wire_colours_act.setChecked(True)
    try:
        assert wire_colours.enabled()
        assert colours()[conn].name() == "#e02020"
        lib["win"]._open_sheet(lib["sheet"])
        assert colours()[conn].name() == "#e02020", "kept when drawn again"
    finally:
        lib["win"]._wire_colours_act.setChecked(False)
    assert not any(colours().values())


def test_no_terminal_group_asked_for_a_ticked_device(drawn):
    from app.database import wire_type_queries as wtq
    lib = drawn
    dev = cq.create_component(Component(name="RES-1K", component_type="device", attributes={"designation_prefix": "R"},
                                        pins=[ComponentPin(pin_number="1"), ComponentPin(pin_number="2")]))
    wtype = cq.create_component(Component(name="W-05", component_type="wire", attributes={"cross_section_mm2": 0.5}))
    from test_device_parts import _place
    _place(lib, dev, "R1", 120, 220)
    from test_ai_access import _wire
    _wire(lib, ("R1", "2"), ("X5", "2"))
    conn = db.fetchone("SELECT id FROM wire_connections WHERE from_instance_id = (SELECT id FROM component_instances "
                       "WHERE designation = 'R1') OR to_instance_id = (SELECT id FROM component_instances "
                       "WHERE designation = 'R1')")
    wtq.set_wire_type(conn["id"], wtype)
    from app.database.wire_type_queries import get_connection_violations
    data = wtq.get_wire_connection(conn["id"])
    assert data is not None
    before = [v for v in get_connection_violations(data) if "Terminal Group" in v]
    assert len(before) == 2, before                     # R1's pin and X5's pin
    comp = cq.get_component(dev)
    comp.attributes["no_terminals"] = True
    cq.update_component(comp)
    after = [v for v in get_connection_violations(data) if "Terminal Group" in v]
    assert len(after) == 1, "only the connector's pin asks for one now"


def test_saving_a_device_keeps_its_parts(lib):
    from app.windows.dialogs import component_dialog as cd
    before = cq.get_component(lib["dev"]).attributes
    assert before.get("builtin_connectors")
    dlg = cd.ComponentDialog(component=cq.get_component(lib["dev"]))
    dlg._dev_no_terminals.setChecked(True)
    with patch.object(cd.QMessageBox, "warning"), patch.object(cd.QMessageBox, "critical"):
        dlg._accept()
    after = cq.get_component(lib["dev"]).attributes
    assert after["builtin_connectors"] == before["builtin_connectors"]
    assert after["attached_cables"] == before["attached_cables"] and after["no_terminals"] is True


def test_built_in_connector_pin_names_inside_the_device(lib):
    """§172 (11j): a device ticked "Show built-in connector pin names" writes them inside its box."""
    from test_device_parts import _items, _place
    names = {"1": "3V3", "2": "Pin 2", "3": "IO23 TACH OUT (a long name that does not fit)", "4": ""}
    for p in cq.get_pins(lib["hdr"]):
        db.execute("UPDATE pins SET pin_name = ? WHERE id = ?", (names[p.pin_number], p.id))
    db.commit()
    _place(lib, lib["dev"], "A1", 60, 80)
    x1 = _items(lib)["A1-X1"]
    assert not x1.inner_names and not x1._inner_name_rects(), "off to start with: as before"
    comp = cq.get_component(lib["dev"])
    comp.attributes["show_builtin_pin_names"] = True
    cq.update_component(comp)
    lib["win"]._open_sheet(lib["sheet"])
    x1 = _items(lib)["A1-X1"]
    texts = [t for _r, t in x1._inner_name_rects()]
    assert x1.inner_names and texts[0] == "3V3" and len(texts) == 2, "no 'Pin 2', no empty name"
    assert texts[1].endswith("…"), "cut at the box's middle"
    assert "IO23 TACH OUT (a long name that does not fit)" in x1.toolTip(), "the full name in the tooltip"
    dev = _items(lib)["A1"]
    centre = dev.mapToScene(dev._body_rect.center())
    for rect, _t in x1._inner_name_rects():
        r = x1.mapRectToScene(rect)
        assert dev.sceneBoundingRect().contains(r.center()), "inside the box"
        assert abs(r.right() - centre.x()) > 0.5 or abs(r.left() - centre.x()) > 0.5
