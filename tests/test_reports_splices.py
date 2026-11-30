# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Phase 7b — splices in the harness BOM (design log section 98): a splice
above the threshold is a BOM line, at or below it a consumable at the
bottom, and one whose class cannot be told is flagged.
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.database import instance_queries as iq
from app.database import report_queries as rq
from app.database import wire_type_queries as wtq
from app.database.connection import db

from test_splices import _component, _three_wires, win  # noqa: F401
from test_wire_pin_links import qapp  # noqa: F401


def _splice_lines(bom):
    return {(ln.category, ln.key): ln for ln in bom.lines if ln.key == "SPLICE-T"}


def test_splice_classes_in_the_bom(win):
    conns = _three_wires(win)
    sp = iq.get_instance(win.ids["SP1"])
    sp.harness_id = win.ids["H"]
    iq.update_instance(sp)
    lines = _splice_lines(rq.harness_bom(win.ids["H"]))
    (line,) = lines.values()
    assert line.category == "Splices" and "BOM class unknown" in line.note, "wires without type"
    small = _component("WIRE-1.5", "wire", cross_section_mm2=1.5)
    for cid in conns.values():
        wtq.set_wire_type(cid, small)
    lines = _splice_lines(rq.harness_bom(win.ids["H"]))        # 4.5 mm² ≤ 10: consumable
    assert list(lines) == [("Consumables", "SPLICE-T")] and lines[("Consumables", "SPLICE-T")].quantity == 1
    db.set_project_setting("splice_bom_threshold_mm2", 4.0)    # 4.5 > 4: a BOM item
    lines = _splice_lines(rq.harness_bom(win.ids["H"]))
    assert list(lines) == [("Splices", "SPLICE-T")] and not lines[("Splices", "SPLICE-T")].warn
    cats = [ln.category for ln in rq.harness_bom(win.ids["H"]).lines]
    assert cats == sorted(cats, key=rq.CATEGORIES.index), "categories in BOM order"
