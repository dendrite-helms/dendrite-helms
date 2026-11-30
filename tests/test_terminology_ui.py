# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Glossary decisions built into the UI (docs/Terminology.md D1, D2, D11, D16, D17):
item / instance wording, the Pin Table's Type drop-down, the ID Tag accessory,
and orphaned items in grey italics instead of HV orange.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from PySide6.QtCore import QPoint
from PySide6.QtWidgets import QComboBox, QMenu

from app.database import component_queries as cq
from app.models.accessory import ACC_LABEL, LABELS
from app.models.component import COMPONENT_TYPES
from app.windows.panels import device_tree_panel as dtp

from test_wire_pin_links import _placement_item, qapp, win  # noqa: F401  (fixtures)


def _tree(win) -> dtp.DeviceTreePanel:
    return win._device_tree_panel


# ── D11: pin type is a fixed list ─────────────────────────────────────────────

def test_pin_table_type_is_a_drop_down(win):
    from app.windows.dialogs import pin_table_dialog as ptd
    comp = win.ids["X1_comp"]
    dlg = ptd.PinTableDialog(comp, "DT04-2P")
    combo = dlg._table.cellWidget(0, ptd._COL_TYPE)
    assert isinstance(combo, QComboBox)
    assert [combo.itemText(i) for i in range(combo.count())] == ["signal", "power", "shield", "ground", "hvil"]
    assert combo.currentText() == "signal"
    combo.setCurrentText("ground")
    dlg._save()
    assert [p.pin_type for p in cq.get_pins(comp)] == ["ground", "signal"]


def test_pin_table_unknown_stored_type_shows_signal(win):
    from app.windows.dialogs import pin_table_dialog as ptd
    comp = win.ids["X1_comp"]
    pins = cq.get_pins(comp)
    pins[0].pin_type = "bogus"
    cq.save_pins(comp, pins)
    dlg = ptd.PinTableDialog(comp, "DT04-2P")
    assert dlg._table.cellWidget(0, ptd._COL_TYPE).currentText() == "signal"


def test_pin_table_gender_is_a_drop_down(win):
    from app.windows.dialogs import pin_table_dialog as ptd
    comp = win.ids["X1_comp"]
    dlg = ptd.PinTableDialog(comp, "DT04-2P")
    combo = dlg._table.cellWidget(0, ptd._COL_GENDER)
    assert isinstance(combo, QComboBox)
    assert [combo.itemText(i) for i in range(combo.count())] == ["unspecified", "male", "female"]
    combo.setCurrentText("male")
    dlg._save()
    assert cq.get_pins(comp)[0].gender == "male"


def test_pin_table_gender_for_selected_pins(win):
    from app.windows.dialogs import pin_table_dialog as ptd
    comp = win.ids["X1_comp"]
    dlg = ptd.PinTableDialog(comp, "DT04-2P")
    dlg._table.selectRow(1)
    dlg._bulk_gender.setCurrentText("female")
    dlg._apply_gender_to_selected()
    genders = [dlg._table.cellWidget(r, ptd._COL_GENDER).currentText() for r in range(2)]
    assert genders[1] == "female"
    dlg._table.selectAll()
    dlg._bulk_gender.setCurrentText("male")
    dlg._apply_gender_to_selected()
    dlg._save()
    assert [p.gender for p in cq.get_pins(comp)] == ["male", "male"]


def test_added_pin_has_drop_downs(win):
    from app.windows.dialogs import pin_table_dialog as ptd
    dlg = ptd.PinTableDialog(win.ids["X1_comp"], "DT04-2P")
    dlg._add_row()
    row = dlg._table.rowCount() - 1
    assert isinstance(dlg._table.cellWidget(row, ptd._COL_GENDER), QComboBox)
    assert dlg._table.cellWidget(row, ptd._COL_TYPE).currentText() == "signal"


# ── D16: the Label accessory is an ID Tag ─────────────────────────────────────

def test_label_accessory_is_called_id_tag():
    assert LABELS[ACC_LABEL] == "ID Tag"
    assert next(t["label"] for t in COMPONENT_TYPES if t["sub_type"] == "label") == "ID Tag"
    assert ACC_LABEL == "label"          # the stored type is unchanged: no migration


# ── D17: orphaned is grey italics, not orange ─────────────────────────────────

def test_orphaned_item_is_grey_italic_with_tooltip(win):
    pid = _placement_item(win, win.ids["X1"]).placement_id
    win._delete_placements([pid])
    row = _tree(win)._find_instance_item(win.ids["X1"])
    assert row.foreground(0).color() == dtp._COLOR_UNPLACED
    assert row.font(0).italic()
    assert "Orphaned: all its instances were deleted" in row.toolTip(0)
    assert dtp._COLOR_ORPHANED != dtp._COLOR_HV


def test_placed_item_is_not_italic(win):
    row = _tree(win)._find_instance_item(win.ids["X2"])
    assert not row.font(0).italic()


# ── D1 / D2: item and instance wording ────────────────────────────────────────

def test_item_context_menu_wording(win, monkeypatch):
    tree = _tree(win)
    row = tree._find_instance_item(win.ids["X1"])
    seen: list[str] = []
    monkeypatch.setattr(tree, "_exec_menu", lambda m, _at: seen.extend(a.text() for a in m.actions()))
    monkeypatch.setattr(tree._tree, "itemAt", lambda _pos: row)
    tree._context_menu(QPoint(0, 0))
    assert "Show all instances…" in seen and "Delete item…" in seen
    assert not [t for t in seen if "placement" in t.lower() or "instance…" in t]


def test_several_items_menu_and_question(win, monkeypatch):
    tree = _tree(win)
    rows = [tree._find_instance_item(win.ids[d]) for d in ("X1", "X2")]
    for r in rows:
        r.setSelected(True)
    seen: list[str] = []
    monkeypatch.setattr(tree, "_exec_menu", lambda m, _at: seen.extend(a.text() for a in m.actions()))
    tree._multi_context_menu(QMenu(), rows, QPoint(0, 0))
    assert seen == ["Move to Harness", "", "Delete 2 items…"]

    asked = []
    monkeypatch.setattr(dtp.QMessageBox, "question", lambda _p, title, text, *a, **k: asked.append(
        (title, text)) or dtp.QMessageBox.StandardButton.Cancel)
    tree._delete_selected_instances()
    assert asked[0][0] == "Delete Items"
    assert asked[0][1].startswith("Delete these 2 items and ALL their instances?")


def test_deleting_instances_status_message(win):
    pid = _placement_item(win, win.ids["X1"]).placement_id
    win._delete_placements([pid])
    assert win.statusBar().currentMessage() == "Deleted 1 instance — item kept in the Device Tree."


def test_properties_panel_titles(win):
    from PySide6.QtWidgets import QGroupBox
    titles = {b.title() for b in win._props_panel.findChildren(QGroupBox)}
    assert {"Item Properties", "Instances"} <= titles
    assert "Instance Properties" not in titles and "Placements" not in titles

