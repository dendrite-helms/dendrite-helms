# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Symbol layouts (design log §125, §129): named text layouts per symbol type in
the library, a default per type, a component's choice, symbols following
them right away, Standard drawing exactly as before, and the layouts
travelling with Library → Import / Export.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest
from PySide6.QtCore import QRectF, Qt
from PySide6.QtWidgets import QApplication

from app.canvas import text_layout as tl
from app.database import component_queries as cq
from app.database import symbol_layouts as sl
from app.database.connection import db
from app.models.component import Component, ComponentPin
from app.models.instance import PlacementData
from app.models.project import ProjectModel

A = Qt.AlignmentFlag


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def project(tmp_path, qapp):
    pm = ProjectModel()
    pm.new_project(tmp_path / "layouts.dhelms", "Layouts")
    yield pm
    if pm.is_open:
        pm.close_project()


def _connector(name="DT04-2P") -> int:
    return cq.create_component(Component(name=name, component_type="connector", attributes={},
                                         pins=[ComponentPin(pin_number="1"), ComponentPin(pin_number="2")]))


def _connector_item(component_id=0):
    from app.canvas.items.placement_item import PlacementItem
    pins = [ComponentPin(id=i, pin_number=str(i), gender="female") for i in (1, 2)]
    return PlacementItem(PlacementData(component_type="connector", component_id=component_id,
                                       designation="X1", component_name="DT04-2P"), pins=pins)


# ── Placing a text by its style ───────────────────────────────────────────────

def test_styled_rect_grows_about_its_anchor_and_moves():
    rect = QRectF(-10, -5, 20, 4)                         # centred, standing on y = -1
    same, flags = tl.styled_rect(rect, A.AlignHCenter | A.AlignBottom, sl.TextStyle())
    assert same == rect and flags == A.AlignHCenter | A.AlignBottom
    big, _ = tl.styled_rect(rect, A.AlignHCenter | A.AlignBottom, sl.TextStyle(size=2.0))
    assert (big.center().x(), big.bottom(), big.width(), big.height()) == (0.0, -1.0, 40.0, 8.0)
    left, flags = tl.styled_rect(rect, A.AlignHCenter | A.AlignBottom, sl.TextStyle(align="left", dx=1, dy=-2))
    assert (left.left(), left.bottom()) == (1.0, -3.0), "left end at the anchor (the centre), then moved"
    assert flags & A.AlignLeft and not flags & A.AlignHCenter


def test_text_style_values_are_kept_in_range():
    st = sl.TextStyle.from_dict({"size": 99, "dx": -999, "align": "diagonal", "shown": 0})
    assert (st.size, st.dx, st.align, st.shown) == (4.0, -200.0, "", False)


# ── The library ───────────────────────────────────────────────────────────────

def test_every_type_starts_with_a_standard_default(project):
    layouts = sl.get_layouts()
    assert [(x.symbol_type, x.name, x.is_default, x.texts) for x in layouts] == [
        (t, "Standard", True, {}) for t in sl.SYMBOL_TYPES]
    assert sl.symbol_type_of("connector") == "connector" and sl.symbol_type_of("splice") == "splice"
    assert sl.symbol_type_of("device") == "device"


def test_create_duplicate_rename_default_delete(project):
    compact = sl.create_layout("connector", "Compact", {"name": sl.TextStyle(shown=False)})
    with pytest.raises(ValueError, match="already exists"):
        sl.create_layout("connector", "compact")
    sl.create_layout("device", "Compact")                 # another type: its own names
    copy = sl.duplicate_layout(compact, "Compact 2")
    assert not sl.get_layout(copy).text("name").shown, "a copy keeps the texts"
    sl.rename_layout(copy, "Tiny")
    sl.set_default(compact)
    assert [x.name for x in sl.get_layouts("connector") if x.is_default] == ["Compact"]
    standard = next(x for x in sl.get_layouts("connector") if x.name == "Standard")
    cid = _connector()
    sl.set_component_layout(cid, copy)
    with pytest.raises(ValueError, match="used by DT04-2P"):
        sl.delete_layout(copy)
    sl.set_component_layout(cid, None)
    sl.delete_layout(copy)
    sl.delete_layout(compact)                             # the default: it passes to Standard
    assert sl.get_layout(standard.id).is_default
    with pytest.raises(ValueError, match="last"):
        sl.delete_layout(standard.id)


def test_a_component_chooses_a_layout_of_its_type(project):
    cid = _connector()
    compact = sl.create_layout("connector", "Compact")
    device = sl.create_layout("device", "Wide")
    assert sl.layout_for("connector", cid).name == "Standard"
    sl.set_component_layout(cid, compact)
    assert sl.layout_for("connector", cid).name == "Compact" and sl.component_layout_id(cid) == compact
    with pytest.raises(ValueError, match="not for this kind"):
        sl.set_component_layout(cid, device)
    sl.set_component_layout(cid, None)
    assert sl.layout_for("connector", cid).name == "Standard"


# ── Symbols follow their layout ───────────────────────────────────────────────

def test_standard_draws_exactly_as_before(project):
    item = _connector_item()
    standard = item.text_rects(), item.boundingRect()
    item.layout_override = sl.SymbolLayout(symbol_type="connector")
    assert (item.text_rects(), item.boundingRect()) == standard


def test_a_connector_follows_its_layout(project):
    cid = _connector()
    item = _connector_item(cid)
    before = item.text_rects()
    lid = sl.create_layout("connector", "Moved", {"designation": sl.TextStyle(dx=5.0),
                                                  "name": sl.TextStyle(shown=False)})
    sl.set_component_layout(cid, lid)
    after = item.text_rects()
    assert after["designation"].left() == pytest.approx(before["designation"].left() + 5.0)
    assert after["pin_numbers"] == before["pin_numbers"]
    names = [t for t in item._texts() if t.key == "name"]
    assert names and not names[0].shown, "the name is hidden"


def test_a_resized_text_is_drawn_without_errors(project, qapp):
    from PySide6.QtGui import QImage, QPainter
    item = _connector_item()
    item.layout_override = sl.SymbolLayout(symbol_type="connector", texts={
        "designation": sl.TextStyle(size=1.5, align="left"), "pin_numbers": sl.TextStyle(size=0.8)})
    image = QImage(200, 200, QImage.Format.Format_ARGB32)
    painter = QPainter(image)
    item.paint(painter, None)  # type: ignore[arg-type]
    painter.end()


def test_sheet_port_texts_follow_and_stay_on_their_side_when_turned(project):
    from app.canvas.items.port_item import SheetPortItem
    from app.models.net import SheetPortData
    item = SheetPortItem(SheetPortData(port_name="P1", net_name="CAN_H"))
    before = item.text_rects()["net"]
    item.layout_override = sl.SymbolLayout(symbol_type="sheet_port", texts={"net": sl.TextStyle(dy=-2.0)})
    assert item.text_rects()["net"].top() == pytest.approx(before.top() - 2.0)
    item.port_data.rotation = 180.0                       # turned: drawn upside down, text upright
    assert item.text_rects()["net"].top() > 0, "below the axis locally = still on the net name's side"
    item.layout_override = sl.SymbolLayout(symbol_type="sheet_port", texts={"far": sl.TextStyle(shown=False)})
    item.port_data.rotation = 0.0
    assert item.boundingRect().right() < before.right() + 30, "the far text no longer counts"


def test_net_label_texts_follow(project):
    from app.canvas.items.net_label_item import NetLabelItem
    from app.models.net import NetLabelData
    item = NetLabelItem(NetLabelData(net_name=""))
    item.set_wire_info("IGN_FEED", "WIRE-1.0mm²-RD", "W002")
    name, info = item._refined_rects()
    assert info is not None
    item.layout_override = sl.SymbolLayout(symbol_type="net_label", texts={
        "info": sl.TextStyle(shown=False), "name": sl.TextStyle(size=2.0)})
    name2, info2 = item._refined_rects()
    assert info2 is None and name2.height() == pytest.approx(name.height() * 2)
    assert item._types_text() == "", "classic style: the wire type line is hidden too"


def test_an_open_sheet_follows_a_layout_change(project, qapp):
    from app.canvas.items.placement_item import PlacementItem
    from app.database import instance_queries as iq
    from app.models.instance import InstanceData
    from app.windows.main_window import MainWindow
    sheet = project.create_sheet("S", "logical", "A4", 297, 210)
    cid = _connector()
    inst = iq.create_instance(InstanceData(component_id=cid, designation="X1"))
    iq.create_placement(PlacementData(instance_id=inst, sheet_id=sheet, x_mm=50, y_mm=50))
    win = MainWindow()
    win._on_project_opened()
    win._open_sheet(sheet)
    item = next(i for i in win._scene.items() if isinstance(i, PlacementItem))
    before = item.text_rects()["designation"]
    standard = next(x for x in sl.get_layouts("connector") if x.is_default)
    sl.save_texts(standard.id, {"designation": sl.TextStyle(dy=-3.0)})
    win.refresh_current_sheet()
    item = next(i for i in win._scene.items() if isinstance(i, PlacementItem))
    assert item.text_rects()["designation"].top() == pytest.approx(before.top() - 3.0)
    project.close_project()
    win.close()


# ── Import / export ───────────────────────────────────────────────────────────

def test_layouts_travel_with_the_library(project, tmp_path):
    from app.utils import seed_importer as si
    cid = _connector()
    compact = sl.create_layout("connector", "Compact", {"name": sl.TextStyle(shown=False)}, is_default=True)
    sl.set_component_layout(cid, compact)
    data = si.export_seed_data()
    assert {"symbol_type": "connector", "name": "Compact", "is_default": True,
            "texts": {"name": {"shown": False, "dx": 0.0, "dy": 0.0, "size": 1.0, "align": "", "anchor": ""}}} \
        in data["symbol_layouts"]
    assert next(c for c in data["components"] if c["name"] == "DT04-2P")["symbol_layout"] == "Compact"
    project.close_project()

    other = ProjectModel()
    other.new_project(tmp_path / "other.dhelms", "Other")
    result = si.import_seed_data(data)
    assert "Connector: Compact" in result.layouts_added and "Connector: Standard" in result.layouts_skipped
    new = next(c for c in cq.get_all_components() if c.name == "DT04-2P")
    assert sl.layout_for("connector", new.id).name == "Compact"
    assert [x.name for x in sl.get_layouts("connector") if x.is_default] == ["Compact"], \
        "the project's default was an unchanged Standard: the imported default is taken"
    other.close_project()


def test_a_seed_file_without_layouts_still_imports(project):
    from app.utils import seed_importer as si
    result = si.import_seed_data({"_format_version": 1, "components": [
        {"name": "DT06-2S", "component_type": "connector", "symbol_layout": "Missing"}]})
    assert result.components_added == ["DT06-2S"]
    assert db.fetchone("SELECT symbol_layout_id FROM components WHERE name = 'DT06-2S'")["symbol_layout_id"] is None


# ── The Symbol Layouts tab and the drop-down ──────────────────────────────────────────────

def test_symbol_layouts_tab_edits_and_saves(project, qapp):
    from app.windows.panels.symbol_layouts_panel import SymbolLayoutsPanel
    dlg = SymbolLayoutsPanel()
    dlg.reload()
    changed = []
    dlg.layouts_changed.connect(lambda: changed.append(1))
    standard = next(x for x in sl.get_layouts("connector") if x.is_default)
    dlg.select_layout(standard.id)
    assert dlg.symbol_type == "connector" and dlg._text_combo.count() == 3
    before = dlg._item.text_rects()["designation"]
    dlg.move_text("designation", 2.0, -1.5)
    saved = sl.get_layout(standard.id)
    assert saved.text("designation").anchor == "top", "dragged: placed from the nearest point"
    after = dlg._item.text_rects()["designation"]
    assert (after.left() - before.left(), after.top() - before.top()) == pytest.approx((2.0, -1.5))
    dlg.select_text("name")
    dlg._shown.setChecked(False)
    dlg._size.setValue(150)
    saved = sl.get_layout(standard.id)
    assert not saved.text("name").shown and saved.text("name").size == 1.5
    dlg._notify.timeout.emit()
    assert changed
    dlg._reset_text()
    assert sl.get_layout(standard.id).text("name").is_standard
    port = next(x for x in sl.get_layouts("sheet_port"))
    dlg.select_layout(port.id)
    assert {h.key for h in dlg._scene.items() if hasattr(h, "key")} == {"net", "far"}


def test_component_page_layout_drop_down(project, qapp):
    from app.windows.panels.component_detail_panel import ComponentDetailPanel
    cid = _connector()
    compact = sl.create_layout("connector", "Compact")
    panel = ComponentDetailPanel()
    panel.show_component(cid)
    combo = panel._layout_combo
    assert [combo.itemText(i) for i in range(combo.count())] == ["Default (Standard)", "Standard", "Compact"]
    got = []
    panel.layout_changed.connect(got.append)
    combo.setCurrentIndex(2)
    panel._on_layout_chosen(2)
    assert sl.component_layout_id(cid) == compact and got == [cid]
    wire = cq.create_component(Component(name="FLRY-0.5", component_type="wire", attributes={}))
    panel.show_component(wire)
    assert panel._layout_row.isHidden(), "only for symbols placed on sheets"


# ── Anchors: the same place on connectors of any pin count ───────────────────

def _connector_with(pins: int, layout: sl.SymbolLayout):
    from app.canvas.items.placement_item import PlacementItem
    item = PlacementItem(PlacementData(component_type="connector", designation="X1", component_name="DT04"),
                         pins=[ComponentPin(id=i, pin_number=str(i)) for i in range(1, pins + 1)])
    item.layout_override = layout
    return item


def test_a_name_moved_above_stays_above_every_connector(project):
    """Reported: the name dragged above the designation landed in the pins of an 8-pin connector."""
    layout = sl.SymbolLayout(symbol_type="connector", texts={"name": sl.TextStyle(anchor="top", dy=-9.0)})
    tops = {n: _connector_with(n, layout).text_rects()["name"].top() for n in (2, 4, 8, 12)}
    assert len({round(t, 6) for t in tops.values()}) == 1, tops
    assert all(t < -5 for t in tops.values()), "above the designation"


def test_rebase_keeps_the_text_where_it_is(project):
    item = _connector_with(4, sl.SymbolLayout(symbol_type="connector"))
    old = sl.TextStyle(dy=-25.0)                          # an old move, from the bottom
    rect = item.layout_rect("name", old)[0]
    new = item.rebased("name", old)
    assert new.anchor == "top" and item.layout_rect("name", new)[0] == rect
    to_bottom = item.rebased("name", new, anchor="bottom")
    assert to_bottom.anchor == "bottom" and item.layout_rect("name", to_bottom)[0] == rect


def test_opening_a_layout_anchors_old_moves(project, qapp):
    from app.windows.panels.symbol_layouts_panel import SymbolLayoutsPanel
    standard = next(x for x in sl.get_layouts("connector") if x.is_default)
    sl.save_texts(standard.id, {"name": sl.TextStyle(dy=-25.0)})
    sample_rect = _connector_with(4, sl.get_layout(standard.id)).layout_rect("name", sl.TextStyle(dy=-25.0))[0]
    dlg = SymbolLayoutsPanel()
    dlg.reload()
    dlg.select_layout(standard.id)
    saved = sl.get_layout(standard.id).text("name")
    assert saved.anchor == "top"
    assert _connector_with(4, sl.get_layout(standard.id)).layout_rect("name", saved)[0] == sample_rect, \
        "as it appeared on the sample it was placed on"
    assert _connector_with(12, sl.get_layout(standard.id)).text_rects()["name"].top() < 0, "and above a 12-pin one"


def test_placed_from_and_size_keep_the_text_in_place(project, qapp):
    from app.windows.panels.symbol_layouts_panel import SymbolLayoutsPanel
    standard = next(x for x in sl.get_layouts("connector") if x.is_default)
    dlg = SymbolLayoutsPanel()
    dlg.reload()
    dlg.select_layout(standard.id)
    dlg.move_text("name", 0.0, -28.0)                     # above the designation
    dlg.select_text("name")
    rect = dlg._item.text_rects()["name"]
    assert rect.bottom() < dlg._item.text_rects()["designation"].top(), "above the designation"
    dlg._anchor.setCurrentIndex(dlg._anchor.findData("bottom"))
    assert sl.get_layout(standard.id).text("name").anchor == "bottom"
    assert dlg._item.text_rects()["name"].top() == pytest.approx(rect.top()), "chosen point: the text stays"
    dlg._anchor.setCurrentIndex(dlg._anchor.findData("top"))
    bottom = dlg._item.text_rects()["name"].bottom()
    dlg._size.setValue(200)
    assert dlg._item.text_rects()["name"].bottom() == pytest.approx(bottom, abs=0.05), \
        "above its point, it grows upwards"
