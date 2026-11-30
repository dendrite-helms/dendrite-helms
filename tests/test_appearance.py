# SPDX-License-Identifier: AGPL-3.0-or-later
"""
View → Appearance (design log section 91): the Refined style and the
Classic one it can be rolled back to — palette, net labels as text on the
wire, slim sheet ports, tree icons, and a live switch that keeps the view.
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest
from PySide6.QtCore import QPointF

from app.canvas.items.net_label_item import NetLabelItem
from app.canvas.items.port_item import SheetPortItem
from app.models.net import NetLabelData, SheetPortData
from app.utils import theme
from app.utils.settings import app_settings

from test_device_tree_layout import _tree, win  # noqa: F401
from test_wire_pin_links import qapp  # noqa: F401


@pytest.fixture(autouse=True)
def _back_to_default():
    yield
    theme.set_style(theme.DEFAULT_STYLE)


def test_refined_is_default_and_classic_restores_the_original_colours(qapp):
    assert theme.style() == theme.REFINED
    assert theme.PAL.wire.name() == "#334155" and theme.PAL.select.name() == "#2563eb"
    theme.set_style(theme.CLASSIC)
    assert app_settings("Appearance").value("style") == theme.CLASSIC   # remembered
    # The original look, exactly.
    assert (theme.PAL.wire.name(), theme.PAL.select.name(), theme.PAL.comp_border.name(),
            theme.PAL.label_fill.name(), theme.PAL.port_line.name(), theme.PAL.grid_minor.name()) == \
        ("#1a1a8c", "#ff6600", "#2244aa", "#e8ffe8", "#800080", "#e0e0e0")
    with pytest.raises(ValueError):
        theme.set_style("neon")


def test_meaningful_colours_are_the_same_in_both(qapp):
    from app.canvas.items.harness_items import SEGMENT_OFF_SCALE, SEGMENT_TO_SCALE, SEGMENT_UNSET
    before = (SEGMENT_UNSET.name(), SEGMENT_TO_SCALE.name(), SEGMENT_OFF_SCALE.name())
    theme.set_style(theme.CLASSIC)
    assert (SEGMENT_UNSET.name(), SEGMENT_TO_SCALE.name(), SEGMENT_OFF_SCALE.name()) == before


def test_label_is_text_on_the_wire_in_refined_and_a_box_in_classic(qapp):
    item = NetLabelItem(NetLabelData(id=1, net_name="IGN_FEED", x=0, y=0))
    item.set_wire_info("IGN_FEED", "WIRE-1.0mm²-RD", "W002")
    assert item.wire_info_text() == "W002 · 1.0mm²-RD", "the wire ID, the type without WIRE-"
    name, info = item._refined_rects()
    assert name.bottom() < 0 and info.bottom() == name.bottom(), "one line, above the wire"
    assert info.left() > name.right(), "the wire info next to the net name"
    assert name.left() > 0, "starting just right of where it sits"
    refined = item.boundingRect()
    theme.set_style(theme.CLASSIC)
    item.restyle()
    classic = item.boundingRect()
    assert classic.left() < -2, "classic: a leader line to a box"
    assert refined.height() < classic.height() * 0.7, "one slim line instead of a two-line box"


def test_port_outline_shows_direction(qapp):
    def outline(direction):
        port = SheetPortItem(SheetPortData(id=1, port_name="TO_LIGHTS", net_name="LIGHT_FEED",
                                           direction=direction))
        return [(round(p.x(), 3), round(p.y(), 3)) for p in port._r_outline()], port
    # A 2 mm lead, then a 2 × 2 mm triangle, after the user's choice (§124).
    out, port = outline("out")
    assert out == [(2.0, -1.0), (4.0, 0.0), (2.0, 1.0)], "flat end towards the wire, pointed away"
    inn, _ = outline("in")
    assert inn == [(2.0, 0.0), (4.0, -1.0), (4.0, 1.0)], "pointed at the wire"
    both, _ = outline("bidir")
    assert (2.0, 0.0) in both and (4.0, 0.0) in both and len(both) == 4, "a diamond"
    assert port._r_parts() == ("TO_LIGHTS", "LIGHT_FEED")
    box = port._r_outline().boundingRect()
    assert (box.left(), box.width(), box.height()) == (2.0, 2.0, 2.0), "past the 2 mm lead, 2 × 2 mm"
    assert port._symbol_w() == 4.0 and port._far_rect().left() > 4.0, "the far text past both"


def test_tree_rows_use_icons_in_refined_and_emoji_in_classic(win):
    tree = _tree(win)
    har = next(r for r in tree._rows_of_type("harness") if "Engine Harness" in r.text(0))
    assert har.text(0) == "Engine Harness" and not har.icon(0).isNull()
    assert win._sheet_panel._add_btn.text() == "New Sheet"
    win.set_appearance(theme.CLASSIC)
    har = next(r for r in tree._rows_of_type("harness") if "Engine Harness" in r.text(0))
    assert har.text(0) == "🔌  Engine Harness" and har.icon(0).isNull()
    assert win._sheet_panel._add_btn.text() == "＋ New Sheet"
    sheet_row = win._sheet_panel._tree.topLevelItem(0)
    assert sheet_row.text(0) == "≡  1  Sheet A", "its number before its name (§120)"
    win.set_appearance(theme.REFINED)
    assert win._sheet_panel._tree.topLevelItem(0).text(0) == "1  Sheet A"


def test_switch_is_live_and_keeps_the_view(win):
    win._open_sheet(win.ids["A"])
    scene, canvas = win._scene, win._canvas
    from app.database import net_queries as nq
    nq.create_net_label(NetLabelData(sheet_id=win.ids["A"], net_name="SIG", x=80, y=60))
    win._open_sheet(win.ids["A"])
    scene, canvas = win._scene, win._canvas
    canvas.centerOn(QPointF(30, 40))
    centre = canvas.mapToScene(canvas.viewport().rect().center())
    label = next(it for it in scene.items() if isinstance(it, NetLabelItem))
    refined_rect = label.boundingRect()
    assert win._appearance_acts[theme.REFINED].isChecked()
    win._appearance_acts[theme.CLASSIC].trigger()             # View → Appearance → Classic
    assert theme.style() == theme.CLASSIC and win._scene is scene, "same sheet, not reopened"
    assert label.boundingRect() != refined_rect
    assert scene.backgroundBrush().color().name() == "#c8c8c8"
    assert canvas.mapToScene(canvas.viewport().rect().center()) == centre
    assert win._appearance_acts[theme.CLASSIC].isChecked()
    assert not win._appearance_acts[theme.REFINED].isChecked()
