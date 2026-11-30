# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Text size (design log section 92): a project default, a sheet's own size
(Sheet → Text Size…), and a label's / port's own size (right-click → Text
Size, also for several selected at once). Labels and ports scale about the
point where they sit on their wire; on harness sheets the node boxes and
names and the segment labels scale, the segment lines and wiring tables do
not.
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest
from PySide6.QtCore import QPointF
from PySide6.QtWidgets import QInputDialog, QMenu

from app.canvas.items.net_label_item import NetLabelItem
from app.canvas.items.port_item import SheetPortItem
from app.database import net_queries as nq
from app.database.connection import db
from app.models.net import NetLabelData, SheetPortData
from app.models.project import project

from test_device_tree_layout import win  # noqa: F401
from test_wire_pin_links import qapp  # noqa: F401


def _labels(win):
    return sorted((it for it in win._scene.items() if isinstance(it, NetLabelItem)),
                  key=lambda it: it.label_data.id)


def _setup_annotations(win):
    sheet = win.ids["A"]
    for i, name in enumerate(("SIG_A", "SIG_B", "SIG_C")):
        nq.create_net_label(NetLabelData(sheet_id=sheet, net_name=name, x=60 + 30 * i, y=60))
    nq.create_sheet_port(SheetPortData(sheet_id=sheet, port_name="P1", net_name="SIG_A",
                                       direction="out", x=150, y=100))
    win._open_sheet(sheet)


def test_project_default_and_sheet_size(win):
    assert project.project_text_scale() == 1.0
    assert project.sheet_text_scale(win.ids["A"]) == (1.0, None)
    project.set_project_text_scale(1.25)
    assert project.sheet_text_scale(win.ids["A"]) == (1.25, None)       # follows the default
    project.set_sheet_text_scale(win.ids["B"], 3.0)
    assert project.sheet_text_scale(win.ids["B"]) == (3.0, 3.0)
    assert project.sheet_text_scale(win.ids["A"]) == (1.25, None)
    project.set_sheet_text_scale(win.ids["B"], None)
    assert project.sheet_text_scale(win.ids["B"]) == (1.25, None)


def test_sheet_size_scales_labels_and_ports_about_their_wire_point(win):
    _setup_annotations(win)
    label = _labels(win)[0]
    port = next(it for it in win._scene.items() if isinstance(it, SheetPortItem))
    assert label.scale() == 1.0 and port.scale() == 1.0
    width = label.sceneBoundingRect().width()
    project.set_sheet_text_scale(win.ids["A"], 2.0)
    win.apply_text_size()                                   # live, without reopening
    assert label.scale() == 2.0 and port.scale() == 2.0
    assert label.sceneBoundingRect().width() == pytest.approx(width * 2, rel=1e-6)
    assert label.mapToScene(QPointF(0, 0)) == QPointF(60, 60), "still sits where it was on its wire"
    assert port.mapToScene(QPointF(0, 0)) == QPointF(150, 100), "connection point unchanged"
    # Reopening the sheet, and other sheets keeping the default.
    win._open_sheet(win.ids["B"])
    win._open_sheet(win.ids["A"])
    assert _labels(win)[0].scale() == 2.0
    # New labels placed afterwards come in at the sheet's size.
    item = NetLabelItem(NetLabelData(id=999, net_name="NEW", x=10, y=10))
    win._scene.addItem(item)
    assert item.scale() == 2.0


def test_several_labels_get_their_own_size_at_once(win, monkeypatch):
    _setup_annotations(win)
    a, b, c = _labels(win)
    port = next(it for it in win._scene.items() if isinstance(it, SheetPortItem))
    for it in (a, b, port):
        it.setSelected(True)
    scene = win._scene
    targets = scene._text_targets(a)
    assert set(targets) == {a, b, port}, "right-clicking one of the selection acts on all"
    assert scene._text_targets(c) == [c], "an unselected one alone"
    menu = QMenu()
    sizes = scene.text_size_menu(menu, targets)
    assert menu.actions()[0].text() == "Text Size (3 selected)"
    assert [act.text() for act in sizes] == ["Sheet Size (100 %)", "75 %", "100 %", "125 %",
                                            "150 %", "200 %", "300 %", "Custom…"]
    scene.choose_text_scale(targets, 1.5)
    assert (a.scale(), b.scale(), port.scale(), c.scale()) == (1.5, 1.5, 1.5, 1.0)
    stored = {r["id"]: r["text_scale"] for r in db.fetchall("SELECT id, text_scale FROM net_labels")}
    assert stored[a.label_data.id] == 1.5 and stored[c.label_data.id] is None
    # Their own size wins over the sheet's; Sheet Size puts them back.
    project.set_sheet_text_scale(win.ids["A"], 3.0)
    win.apply_text_size()
    assert (a.scale(), c.scale()) == (1.5, 3.0)
    menu2 = QMenu()
    sizes = scene.text_size_menu(menu2, [a, b])
    checked = [act.text() for act, v in sizes.items() if act.isChecked()]
    assert checked == ["150 %"]
    monkeypatch.setattr(QInputDialog, "getInt", staticmethod(lambda *a, **k: (225, True)))
    scene.choose_text_scale([a], "custom")
    assert a.scale() == 2.25
    scene.choose_text_scale([a, b], None)
    assert (a.scale(), b.scale()) == (3.0, 3.0)
    # Kept after reopening.
    win._open_sheet(win.ids["A"])
    a2, b2, c2 = _labels(win)
    port2 = next(it for it in win._scene.items() if isinstance(it, SheetPortItem))
    assert (a2.scale(), b2.scale(), port2.scale()) == (3.0, 3.0, 1.5)
    with pytest.raises(ValueError):
        nq.set_annotation_text_scale([a2.label_data.id], 0)


def test_text_size_dialog(win):
    from app.windows.dialogs.text_size_dialog import TextSizeDialog
    win._open_sheet(win.ids["A"])
    dlg = TextSizeDialog(win.ids["A"], win)
    assert dlg._project.value() == 100 and dlg._use_default.isChecked()
    assert not dlg._sheet.isEnabled()
    dlg._use_default.setChecked(False)
    dlg._sheet.setValue(300)
    dlg._project.setValue(125)
    dlg._accept()
    assert project.sheet_text_scale(win.ids["A"]) == (3.0, 3.0)
    assert project.project_text_scale() == 1.25
    dlg = TextSizeDialog(win.ids["A"], win)
    dlg._use_default.setChecked(True)
    dlg._accept()
    assert project.sheet_text_scale(win.ids["A"]) == (1.25, None)


def test_migration_12_columns(win):
    cols = [r[1] for r in db.conn.execute("PRAGMA table_info(sheets)")]
    assert "text_scale" in cols
    assert "text_scale" in [r[1] for r in db.conn.execute("PRAGMA table_info(net_labels)")]
