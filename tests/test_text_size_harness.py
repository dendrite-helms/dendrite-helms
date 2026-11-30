# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Text size on harness sheets (design log section 92): node boxes and names
and segment labels grow with the sheet's text size; segment lines and
wiring tables do not.
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest
from PySide6.QtCore import QPointF

from app.canvas.items.harness_items import HarnessNodeItem, HarnessSegmentItem
from app.models.project import project

from test_harness_sheet import _build_topology, win  # noqa: F401
from test_wire_pin_links import qapp  # noqa: F401


def test_harness_sheet_text_grows_lines_do_not(win):
    from app.database import wiring_table_queries as wtab
    t = _build_topology(win)
    wtab.place_table(t["n1"].id, 50, 10)
    project.set_sheet_text_scale(win.ids["hsheet"], 3.0)
    win._open_sheet(win.ids["hsheet"])
    ed = win._harness_editor
    node = ed.nodes[t["n1"].id]
    seg = ed.segments[t["s1"].id]
    assert isinstance(node, HarnessNodeItem) and node.scale() == 3.0
    assert node.mapToScene(QPointF(0, 0)) == QPointF(20, 50), "the node stays where it is"
    assert isinstance(seg, HarnessSegmentItem) and seg.scale() == 1.0, "the line is not scaled"
    label_h = seg._label_rect().height()
    project.set_sheet_text_scale(win.ids["hsheet"], None)
    win.apply_text_size()
    assert node.scale() == 1.0
    assert seg._label_rect().height() == pytest.approx(label_h / 3)
    (table,) = ed.tables.values()
    assert table.scale() == 1.0, "wiring tables keep their own size"
