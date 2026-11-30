# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Phase 11b (design log §160): revisions per sheet — drafts, Release Revision,
"changed" as a difference between what a sheet shows and what it showed at
its release (whatever caused it), the settings for what counts, numbering
patterns with stages, the revision table, locking.
"""

from __future__ import annotations

import os
import sqlite3
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest

from app.database import net_queries as nq
from app.database import revision_scheme as rs
from app.database import revisions as rv
from app.database import title_block as tb
from app.database.connection import db
from app.database.undo import undo
from app.models.project import project
from test_ai_access import _wire, drawn  # noqa: F401  (fixture)
from test_device_parts import _items, _place, lib, qapp  # noqa: F401  (fixtures)


# ── Numbering patterns ──────────────────────────────────────────────────────

def test_the_default_letters_skip_what_reads_as_a_number():
    stage = rs.Stage()
    first25 = rs.preview(stage)
    assert first25[:8] == list("ABCDEFGH") and first25[8:13] == list("JKLMN") and first25[13:20] == list("PRTUVWY")
    assert first25[9] == "K" and first25[19] == "Y" and first25[20:23] == ["AA", "AB", "AC"]
    assert not set("IOQSXZ") & set("".join(first25))
    assert rs.preview(rs.Stage(pattern="{LL}"))[8] == "I" and rs.preview(rs.Stage(pattern="{LL}"), 27)[26] == "AA"


def test_patterns_with_text_numbers_and_two_counters():
    assert rs.preview(rs.Stage(pattern="{N}"), 3) == ["1", "2", "3"]
    assert rs.preview(rs.Stage(pattern="{NN}", starts=[0]), 3) == ["00", "01", "02"]
    assert rs.preview(rs.Stage(pattern="P{N}"), 3) == ["P1", "P2", "P3"]
    assert rs.preview(rs.Stage(pattern="Rev {NN}"), 12)[9:] == ["Rev 10", "Rev 11", "Rev 12"]
    two = rs.Stage(pattern="{L}.{N}")
    assert rs.levels(two) == ["Major change", "Minor change"] and rs.levels(rs.Stage()) == [""]
    c = rs.first(two)
    assert rs.render(two, c) == "A.1"
    c = rs.step(two, rs.step(two, c))                       # two minor changes
    assert rs.render(two, c) == "A.3"
    assert rs.render(two, rs.step(two, c, 0)) == "B.1", "a major change starts the minor counter again"
    assert rs.match(two, "C.7") == [3, 7] and rs.match(two, "C7") is None and rs.match(rs.Stage(), "I") is None
    assert rs.match(rs.Stage(pattern="P{N}"), "P12") == [12]


def test_a_list_typed_by_hand_and_what_is_refused():
    stage = rs.Stage("Own", "", [], rs.parse_list("A, B\nC; D"))
    assert rs.preview(stage) == ["A", "B", "C", "D"]
    with pytest.raises(rs.SchemeError, match="has run out after D"):
        rs.render(stage, [5])
    for bad, why in ((rs.Stage(pattern="Rev"), "needs a counter"), (rs.Stage(pattern="{X}"), "needs a counter"),
                     (rs.Stage(pattern="{L}{"), "can stand in braces"), (rs.Stage(name=" "), "needs a name"),
                     (rs.Stage(pattern="{L}", starts=[0]), "cannot start below 1"),
                     (rs.Stage("Own", "", [], ["A", "A"]), "an entry twice")):
        with pytest.raises(rs.SchemeError, match=why):
            rs.check_stage(bad)
    with pytest.raises(rs.SchemeError, match="same name"):
        rs.check(rs.Scheme([rs.Stage("S"), rs.Stage("s", "{N}")]))
    again = rs.Scheme.from_dict(rs.Scheme([rs.Stage("Proto", "P{N}"), rs.Stage("Series")]).to_dict())
    assert [s.name for s in again.stages] == ["Proto", "Series"]
    assert rs.Scheme.from_dict({"stages": [{"pattern": "nothing"}]}).stages[0].pattern == "{L}", "unusable: the default"


# ── Drafts, releasing, changed ──────────────────────────────────────────────

def test_a_draft_is_released_and_saving_never_releases(drawn, tmp_path):
    lib = drawn
    sheet = lib["sheet"]
    assert rv.status(sheet).shown == "–" and rv.status(sheet).text.startswith("Draft")
    assert tb.values(sheet)["revision"] == "–" and rv.table_rows(sheet) == []
    project.save_project()
    assert rv.status(sheet).shown == "–", "saving does not release"
    with pytest.raises(ValueError, match="needs a description"):
        rv.release(sheet, "  ")
    first = rv.release(sheet, "First release", "A. Tester", date="2026-11-14")
    assert (first.revision, first.date, first.released_by) == ("A", "2026-11-14", "A. Tester")
    now = rv.status(sheet)
    assert (now.shown, now.changed, now.changes) == ("A", False, [])
    assert tb.values(sheet)["revision"] == "A" and [r.revision for r in rv.table_rows(sheet)] == ["A"]
    with pytest.raises(ValueError, match="has not changed since A"):
        rv.release(sheet, "Again")
    assert rv.propose(sheet)[0] == "B"


def test_changed_follows_what_the_sheet_shows_and_goes_when_put_back(drawn):
    lib = drawn
    win, sheet = lib["win"], lib["sheet"]
    rv.release(sheet, "First release")
    undo.mark()
    from app.database.instance_queries import update_placement_position
    x6 = _items(lib)["X6"]
    update_placement_position(x6.placement_id, x6.placement_data.x_mm + 10, x6.placement_data.y_mm)
    now = rv.status(sheet)
    assert now.shown == "A ●" and now.text == "Changed since A" and "X6 moved" in now.changes
    update_placement_position(x6.placement_id, x6.placement_data.x_mm, x6.placement_data.y_mm)
    assert rv.status(sheet).shown == "A", "put back by hand: unchanged again"
    # Through the window: an edit marks it, undo clears it; the Rev. box and the Sheet tree follow.
    win.ai_edit("Rename", [{"op": "rename_item", "item": "X6", "new_designation": "X66"}])
    assert rv.status(sheet).changes == ["X66: designation X6 → X66"]
    win._follow_revisions()
    assert {c.key: c.value for c in win._scene.title_block}["revision"] == "A ●"
    assert win._sheet_panel._marks[sheet][0].strip() == "●" and "X66: designation" in win._sheet_panel._marks[sheet][1]
    win.undo_steps(1)
    win._follow_revisions()
    assert rv.status(sheet).shown == "A" and win._sheet_panel._marks[sheet][0] == ""
    assert {c.key: c.value for c in win._scene.title_block}["revision"] == "A"


def test_a_change_made_elsewhere_marks_every_sheet_it_shows_on(drawn):
    """The user's case: a wire type changed on another sheet, the wire running on through a sheet port."""
    lib = drawn
    win = lib["win"]
    from app.database import wire_type_queries as wtq
    from app.models.component import Component
    from app.database import component_queries as cq
    from app.windows import sheet_carry
    other = project.create_sheet("T", "logical", "A3", 420, 297)
    win._scene.clearSelection()
    _items(lib)["X6"].setSelected(True)
    sheet_carry.move_now(win, sheet_carry.selection_plan(win._scene), other, 0.0, 0.0)   # W… now on both sheets
    rv.release(lib["sheet"], "First release")
    rv.release(other, "First release")
    assert not rv.status(lib["sheet"]).changed and not rv.status(other).changed
    wire = cq.create_component(Component(name="FLRY-0.75-RD", component_type="wire",
                                         attributes={"cross_section_mm2": 0.75}))
    part = db.fetchone("SELECT id FROM wire_connections WHERE sheet_id = ? AND owner_instance_id IS NULL", (other,))
    wtq.set_wire_type(part["id"], wire)
    nq.propagate_wire_type(part["id"])                       # the other part of the same wire follows
    for sheet_id in (lib["sheet"], other):
        changes = rv.status(sheet_id).changes
        assert any("wire type (none) → FLRY-0.75-RD" in c for c in changes), changes
    # A port moved on T changes the zone reference beside its partner on S — counted by default.
    rv.release(lib["sheet"], "Wire type")
    rv.release(other, "Wire type")
    port = nq.get_sheet_ports_for_sheet(other)[0]
    port.x += 150
    nq.update_sheet_port(port)
    assert any("zone reference" in c for c in rv.status(lib["sheet"]).changes)
    rv.set_count_settings({"zones": False})
    assert not rv.status(lib["sheet"]).changed, "switched off in the project: not a change"
    assert rv.status(other).changed, "on its own sheet the port moved"


def test_what_counts_is_a_project_setting(drawn):
    lib = drawn
    sheet = lib["sheet"]
    rv.release(sheet, "First release")
    assert rv.count_settings() == {"wires": True, "items": True, "library": True, "sheet_fields": True,
                                   "zones": True, "text": True, "markups": True, "project_fields": False,
                                   "sheet_count": False}
    tb.set_project_fields(customer="Contoso")
    project.create_sheet("One more", "logical", "A3", 420, 297)
    assert not rv.status(sheet).changed, "project fields and the sheet count do not count by default"
    rv.set_count_settings({"project_fields": True, "sheet_count": True})
    assert set(rv.status(sheet).changes) == {"The sheet: count 1 of 1 → 1 of 2",
                                             "The project: customer (none) → Contoso"}
    rv.set_count_settings({"project_fields": False, "sheet_count": False})
    db.execute("UPDATE components SET part_number = 'PN-NEW' WHERE name = 'DT06-2S'")
    db.commit()
    assert any("part number PN-DT06-2S → PN-NEW" in c for c in rv.status(sheet).changes), "a library change shows"
    rv.set_count_settings({"library": False})
    assert not rv.status(sheet).changed
    tb.set_sheet_fields(sheet, title="Pump")
    assert rv.status(sheet).changes == ["The sheet: title (none) → Pump"]


def test_numbering_stages_and_a_revision_typed_by_hand(drawn):
    lib = drawn
    sheet = lib["sheet"]
    rv.set_scheme(rs.Scheme([rs.Stage("Prototype", "P{N}"), rs.Stage("Series", "{L}.{N}")]))

    def touch(n):
        tb.set_sheet_fields(sheet, title=f"T{n}")

    assert rv.release(sheet, "First").revision == "P1"
    touch(1)
    assert rv.release(sheet, "Second").revision == "P2"
    touch(2)
    assert rv.release(sheet, "Typed", revision="P7").revision == "P7"
    touch(3)
    assert rv.propose(sheet)[0] == "P8", "carries on from what was typed"
    assert rv.propose(sheet, stage_index=1)[0] == "A.1", "the next stage starts at its first revision"
    assert rv.release(sheet, "Series", stage_index=1).revision == "A.1"
    touch(4)
    assert rv.propose(sheet)[0] == "A.2" and rv.propose(sheet, level=0)[0] == "B.1"
    assert rv.release(sheet, "Major", level=0).revision == "B.1"
    touch(5)
    with pytest.raises(ValueError, match="released as P2 before"):
        rv.release(sheet, "Dup", revision="P2")
    assert rv.release(sheet, "Odd one", revision="SPECIAL").revision == "SPECIAL"
    touch(6)
    assert rv.propose(sheet)[0] == "B.2", "a revision that fits no pattern leaves the scheme where it was"
    assert [r.revision for r in rv.history(sheet)] == ["P1", "P2", "P7", "A.1", "B.1", "SPECIAL"]
    assert [r.revision for r in rv.table_rows(sheet)] == ["A.1", "B.1", "SPECIAL"], "the last three"
    assert rv.table_height(sheet) == 24.0


# ── The window ──────────────────────────────────────────────────────────────

def test_the_release_dialog_releases_the_ticked_sheets(drawn):
    lib = drawn
    win = lib["win"]
    from app.windows.dialogs.revision_dialogs import HistoryDialog, ReleaseDialog
    other = project.create_sheet("T", "logical", "A3", 420, 297)
    dlg = ReleaseDialog(lib["sheet"], win)
    assert dlg.checked() == [(lib["sheet"], "A")], "the active sheet is ticked, its next revision proposed"
    assert dlg._description.text() == "First release"
    dlg.set_checked([lib["sheet"], other])
    dlg._by.setText("A. Tester")
    dlg._accept()
    assert [(r.sheet_id, r.revision) for r in dlg.released] == [(lib["sheet"], "A"), (other, "A")]
    win._after_release(dlg.released)
    assert "Released S as A, T as A" in win.statusBar().currentMessage()
    scene = win._scene
    assert [r.revision for r in scene.revision_rows] == ["A"] and scene.revision_rows[0].released_by == "A. Tester"
    block = tb.block_rect(420, 297)
    assert scene.title_block_rect().top() == block[1] - 24.0, "the table (a header and three rows) stands on the block"
    undo.mark()
    again = ReleaseDialog(lib["sheet"], win)
    assert again.checked() == [] and not again._candidates, "nothing changed: nothing to release"
    tb.set_sheet_fields(lib["sheet"], title="Pump")
    third = ReleaseDialog(lib["sheet"], win)
    assert third.checked() == [(lib["sheet"], "B")] and "title (none) → Pump" in third._changes.toPlainText()
    third.set_revision(lib["sheet"], "A")
    third._description.setText("x")
    from unittest.mock import patch
    from PySide6.QtWidgets import QMessageBox
    with patch.object(QMessageBox, "warning") as warned:
        third._accept()
    assert "released as A before" in warned.call_args[0][2] and not third.released
    history = HistoryDialog(lib["sheet"], win)
    assert history.table.rowCount() == 1 and history.table.item(0, 2).text() == "First release"
    win.undo_steps(1)                                   # the title, then the release itself
    win.undo_steps(1)
    assert rv.status(lib["sheet"]).shown == "–" and rv.history(lib["sheet"]) == [], "a release is one undo step"


def test_the_release_dialog_ticks_are_real_tick_boxes(drawn):
    """Hand test 11b R2 / N5: macOS 27 drew no check marks in the table's cells."""
    lib = drawn
    from PySide6.QtWidgets import QCheckBox
    from app.windows.dialogs.revision_dialogs import ReleaseDialog
    other = project.create_sheet("Power & Signals", "logical", "A3", 420, 297)
    dlg = ReleaseDialog(lib["sheet"], lib["win"])
    rows = {dlg._cell(r, 0).data(0x0100): r for r in range(dlg._table.rowCount())}
    box = dlg._table.cellWidget(rows[other], 0).findChild(QCheckBox)
    assert isinstance(box, QCheckBox) and box.text().endswith("Power && Signals") and not box.isChecked()
    assert dlg._cell(rows[other], 0).text() == "", "the name is the box's text, not drawn twice"
    box.click()                                         # ticking a second sheet by hand
    assert dict(dlg.checked()) == {lib["sheet"]: "A", other: "A"}
    assert dlg._table.currentRow() == rows[other], "ticking selects the row: its changes are shown"
    box.click()
    assert dlg.checked() == [(lib["sheet"], "A")]


def test_project_settings_names_what_changed_in_the_history(drawn):
    """Hand test 11b C5: the step listed the wires the re-check touched, not the setting."""
    lib = drawn
    win = lib["win"]
    from app.windows.dialogs import project_settings_dialog as psd

    def change(dlg):
        dlg._block_edits["customer"].setText("Contoso")
        dlg._block_edits["project_number"].setText("P-2026-014")
        dlg._accept()
        return dlg.result()

    undo.mark()
    from unittest.mock import patch
    with patch.object(psd.ProjectSettingsDialog, "exec", change):
        win._project_settings()
    undo.mark()                                         # the user's action is over
    assert undo.undo_texts()[0] == "Project Settings — project number, customer"
    assert tb.project_fields()["customer"] == "Contoso"
    win.undo_steps(1)
    assert tb.project_fields()["customer"] == "", "one undo step"


def test_the_settings_dialog(drawn):
    lib = drawn
    from app.windows.dialogs.revision_dialogs import RevisionSettingsDialog
    dlg = RevisionSettingsDialog(lib["win"])
    assert dlg._preview.text().startswith("A, B, C, D, E, F, G, H, J, K")
    dlg._pattern.setText("Rev {NN}")
    dlg._store_stage()
    assert dlg._preview.text().startswith("Rev 01, Rev 02")
    dlg._pattern.setText("nothing")
    dlg._store_stage()
    assert "needs a counter" in dlg._preview.text()
    dlg._pattern.setText("P{N}")
    dlg._name.setText("Prototype")
    dlg._store_stage()
    dlg._add_stage()
    assert dlg._list.count() == 2 and dlg._list.currentRow() == 1
    dlg._counts["zones"].setChecked(False)
    dlg._lock.setChecked(True)
    dlg._accept()
    assert dlg.changed
    assert [(s.name, s.pattern) for s in rv.scheme().stages] == [("Prototype", "P{N}"), ("Stage 2", "{L}")]
    assert rv.count_settings()["zones"] is False and rv.locking() is True


def test_a_locked_sheet_is_view_only_until_the_next_revision_is_started(drawn):
    lib = drawn
    win, sheet = lib["win"], lib["sheet"]
    rv.set_locking(True)
    assert rv.lock_refusal(sheet) == "", "a draft is never locked"
    rv.release(sheet, "First release")
    win._refresh_title_blocks()
    why = "S is released as A and locked: Sheet → Start Next Revision to change it."
    assert rv.lock_refusal(sheet) == why and win._scene.lock_reason == why and win._start_next_act.isEnabled()
    from app.canvas.sheet_scene import SceneMode
    win._scene.set_mode(SceneMode.WIRE)
    assert win._scene.mode == SceneMode.SELECT, "no tools"
    from app.ai_access.tools import ToolRefusal
    with pytest.raises(ToolRefusal, match="released as A and locked"):
        win.ai_edit("Place", [{"op": "place_item", "component": "DT04-2P", "sheet": "S"}])
    with pytest.raises(ToolRefusal, match="released as A and locked"):
        win.ai_edit("Title", [{"op": "set_title_block", "sheet": "S", "title": "x"}])
    other = project.create_sheet("T", "logical", "A3", 420, 297)
    _items(lib)["X6"].setSelected(True)
    assert win.move_selection_to_sheet(other) is False and "locked" in win.statusBar().currentMessage()
    win._edit_title_block()
    assert "locked" in win.statusBar().currentMessage()
    win._start_next_revision()
    assert rv.lock_refusal(sheet) == "" and win._scene.lock_reason == "" and not win._start_next_act.isEnabled()
    assert rv.status(sheet).shown == "A", "open for changes, still A"
    win._scene.set_mode(SceneMode.WIRE)
    assert win._scene.mode == SceneMode.WIRE
    win._scene.set_mode(SceneMode.SELECT)
    tb.set_sheet_fields(sheet, title="Pump")
    rv.release(sheet, "Title")
    assert rv.lock_refusal(sheet).startswith("S is released as B and locked"), "locked again by the release"


def test_older_files_become_drafts(tmp_path, qapp):
    path = tmp_path / "old.dhelms"
    project.new_project(path, "Old")
    sheet = project.create_sheet("S", "logical", "A3", 420, 297)
    project.save_project()
    project.close_project(save=False)
    conn = sqlite3.connect(path)
    conn.execute("DROP TABLE sheet_revisions")
    conn.execute("ALTER TABLE sheets DROP COLUMN revision_open")
    conn.execute("UPDATE sheets SET revision = 'A'")          # as every sheet said before 11b
    conn.execute("PRAGMA user_version = 30")
    conn.execute("UPDATE project_info SET schema_version = 30")
    conn.commit()
    conn.close()
    project.open_project(path)
    try:
        assert rv.status(sheet).shown == "–" and rv.history(sheet) == []
        assert rv.release(sheet, "First release").revision == "A"
    finally:
        project.close_project(save=False)


# ── Hand-test wishes of 2026-11-16 (§165) ───────────────────────────────────

def test_a_locked_sheet_shows_a_lock_in_the_sheet_tree_and_on_its_tab(drawn):
    lib = drawn
    win, sheet = lib["win"], lib["sheet"]
    from app.utils import theme
    panel = win._sheet_panel
    view = win._views[sheet]
    index = view.pane.tabs.indexOf(view.canvas)
    rv.set_locking(True)
    rv.release(sheet, "First release")
    win._refresh_title_blocks()
    assert panel.locked_sheet_ids() == {sheet}
    assert "\nLocked — released" in view.pane.tabs.tabToolTip(index)
    if theme.refined():
        assert not view.pane.tabs.tabIcon(index).isNull()
    else:
        row = next(i for i in panel._walk() if i.data(0, 0x0100) == sheet)
        assert "(locked)" in row.text(0)
    win._start_next_revision()
    win._refresh_title_blocks()
    assert panel.locked_sheet_ids() == set() and "Locked" not in view.pane.tabs.tabToolTip(index)
    assert view.pane.tabs.tabIcon(index).isNull()


def test_an_item_is_renamed_from_the_device_tree(drawn, monkeypatch):
    lib = drawn
    win = lib["win"]
    from PySide6.QtWidgets import QInputDialog, QMessageBox
    from app.database import instance_queries as iq
    x6 = next(i for i in iq.get_all_instances() if i.designation == "X6")
    undo.mark()
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: ("X60", True))
    win._device_tree_panel.item_rename_requested.emit(x6.id)
    undo.mark()
    assert iq.get_instance(x6.id).designation == "X60" and "X60" in _items(lib)
    assert undo.undo_texts()[0] == "Rename Item — X6 → X60"
    warned = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: warned.append(a[2]))
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: ("X5", True))
    win._device_tree_panel.item_rename_requested.emit(x6.id)
    assert warned == ["X5 is the designation of another item."] and iq.get_instance(x6.id).designation == "X60"
    undo.mark()
    win.undo_steps(1)
    assert iq.get_instance(x6.id).designation == "X6", "one undo step"


def test_each_released_sheet_can_have_its_own_change_text(drawn):
    """§166: the box's text goes to every ticked sheet; a row overtyped keeps its own."""
    lib = drawn
    from unittest.mock import patch
    from PySide6.QtWidgets import QMessageBox
    from app.windows.dialogs.revision_dialogs import ReleaseDialog
    sheet = lib["sheet"]
    other = project.create_sheet("T", "logical", "A3", 420, 297)
    third = project.create_sheet("U", "logical", "A3", 420, 297)
    dlg = ReleaseDialog(sheet, lib["win"])
    rows = {dlg._cell(r, 0).data(0x0100): r for r in range(dlg._table.rowCount())}
    assert dlg._cell(rows[sheet], 3).text() == "First release" and dlg._cell(rows[other], 3).text() == "", \
        "only ticked sheets show the text (hand test R8)"
    dlg.set_checked([sheet, other, third])
    assert set(dlg.changes().values()) == {"First release"}, "the box's text, in every ticked row"
    dlg.set_checked([sheet, other])
    assert dlg._cell(rows[third], 3).text() == "", "unticked again: empty again"
    dlg.set_checked([sheet, other, third])
    dlg.set_change(other, "Lamp connector moved")
    dlg._description.setText("Fuse F3 now 15 A")
    assert dlg.changes() == {sheet: "Fuse F3 now 15 A", other: "Lamp connector moved", third: "Fuse F3 now 15 A"}
    dlg.set_change(third, "x" * 300)
    assert len(dlg.changes()[third]) == rv.MAX_DESCRIPTION
    dlg.set_change(third, "")
    assert dlg.changes()[third] == "Fuse F3 now 15 A", "emptied: it follows the box again"
    dlg._description.setText("")
    with patch.object(QMessageBox, "warning") as warned:
        dlg._accept()
    assert "say what changed" in warned.call_args[0][2] and not dlg.released, "a ticked sheet without a text"
    dlg._description.setText("Fuse F3 now 15 A")
    dlg._accept()
    assert [rv.history(s)[0].description for s in (sheet, other, third)] == \
        ["Fuse F3 now 15 A", "Lamp connector moved", "Fuse F3 now 15 A"]
