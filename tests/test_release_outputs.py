# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Phase 11c part 3 (design log §162 point 8): what a release writes — a PDF of
a released sheet, project versions with their baseline and Project History,
harness file sets — drawn at release, written to Exports/Released on Save.
"""

from __future__ import annotations

import datetime
import os
import sqlite3
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest
from pypdf import PdfReader

from app.database import instance_queries as iq
from app.database import project_versions as pv
from app.database import revision_scheme as rs
from app.database import revisions as rv
from app.database.connection import db
from app.database.undo import undo
from app.exports import fileset, run
from app.exports import sheet_pages as sp
from app.exports.release_outbox import SHEET, VERSION, outbox, released_folder
from app.models.instance import HarnessData
from app.models.project import project
from test_ai_access import drawn  # noqa: F401  (fixture)
from test_device_parts import _items, lib, qapp  # noqa: F401  (fixtures)
from test_package_pdf import _outline
from test_sheet_pdf import _size_mm, _text

TODAY = datetime.date.today().isoformat()


def _harness_sheet(drawn) -> int:
    return project.create_sheet("Body Table", "harness", "Harness Table", 2000, 800, harness_id=drawn["har"],
                                true_scale=True)


def _move(lib, name: str, by: float) -> None:
    from app.database.instance_queries import update_placement_position
    item = _items(lib)[name]
    update_placement_position(item.placement_id, item.placement_data.x_mm + by, item.placement_data.y_mm)


def _files(folder: Path) -> list[str]:
    return sorted(str(p.relative_to(folder)) for p in folder.rglob("*") if p.is_file())


# ── Project versions ─────────────────────────────────────────────────────────

def test_a_version_releases_drafts_and_changed_sheets_and_records_the_baseline(drawn):
    sheet = drawn["sheet"]
    other = project.create_sheet("T", "logical", "A4", 297, 210)
    assert pv.scheme().pattern == "V{N}" and pv.propose()[0] == "V1" and pv.current() is None
    with pytest.raises(ValueError, match="needs a description"):
        pv.release("  ")
    assert rv.status(sheet).shown == "–", "a refused version releases nothing"
    v1, done = pv.release("End of day", "Anna")
    assert v1.version == "V1" and v1.date == TODAY and v1.folder_name == f"V1 – {TODAY}"
    assert {r.sheet_id: r.revision for r in done} == {sheet: "A", other: "A"}
    assert [(b.name, b.revision, b.released) for b in v1.baseline] == [("S", "A", True), ("T", "A", True)]
    assert rv.history(sheet)[-1].description == "End of day" and rv.history(sheet)[-1].released_by == "Anna"
    # Nothing changed: a version of the same baseline, no sheet released.
    v2, done = pv.release("Handed over")
    assert v2.version == "V2" and done == [] and all(not b.released for b in v2.baseline)
    # One sheet changed: only that one is released, with the revision typed for it.
    _move(drawn, "X6", 10)
    assert [st.sheet_id for st in pv.to_release()] == [sheet]
    with pytest.raises(ValueError, match="already has a version V2"):
        pv.release("Again", version="V2")
    with pytest.raises(ValueError, match="released as A before"):
        pv.release("Again", sheet_revisions={sheet: "A"})
    assert rv.status(sheet).shown == "A ●"
    v10, done = pv.release("Moved X6", version="V10", sheet_revisions={sheet: "C"})
    assert [(b.name, b.revision, b.released) for b in v10.baseline] == [("S", "C", True), ("T", "A", False)]
    assert pv.propose()[0] == "V11", "carries on from a version typed by hand"
    stored = pv.history()
    assert [v.version for v in stored] == ["V1", "V2", "V10"] and stored[-1].baseline == v10.baseline
    assert pv.current() == stored[-1] and pv.exists(v10.id, "V10") and not pv.exists(v10.id, "V9")


def test_the_version_pattern_is_the_projects_own(drawn):
    with pytest.raises(rs.SchemeError):
        pv.set_scheme("Version")                       # no counter
    with pytest.raises(rs.SchemeError):
        pv.set_scheme("{X}")
    pv.set_scheme("{N}.{N}", [2, 0])
    assert pv.propose()[0] == "2.0"
    v, _done = pv.release("First")
    assert v.version == "2.0" and pv.propose()[0] == "2.1" and pv.propose(level=0)[0] == "3.0"
    assert rv.scheme().stages[0].pattern == "{L}", "the sheets' numbering is another"


def test_a_version_31_file_gets_the_versions_table(tmp_path, qapp):
    path = tmp_path / "old.dhelms"
    project.new_project(path, "Old")
    project.create_sheet("S", "logical", "A3", 420, 297)
    project.save_project()
    project.close_project(save=False)
    conn = sqlite3.connect(path)
    conn.execute("DROP TABLE project_versions")
    conn.execute("PRAGMA user_version = 31")
    conn.execute("UPDATE project_info SET schema_version = 31")
    conn.commit()
    conn.close()
    project.open_project(path)
    try:
        assert pv.history() == [] and pv.release("First")[0].version == "V1"
    finally:
        project.close_project(save=False)


# ── A released sheet's PDF, written on Save ──────────────────────────────────

def test_a_released_sheets_pdf_waits_for_the_save(drawn):
    win, sheet = drawn["win"], drawn["sheet"]
    target = released_folder() / "Parts – 1  S – Rev A.pdf"
    assert released_folder() == Path(project.path).parent / "Exports" / "Released"
    release = rv.release(sheet, "First release")
    win._after_release([release], write_pdf=True)
    waiting = outbox.pending()
    assert [(p.kind, p.ident, p.text, p.name) for p in waiting] == [(SHEET, release.id, "A", target.name)]
    assert waiting[0].path.exists() and not released_folder().exists(), "drawn, not written yet"
    assert "will be written to Exports/Released" in win.statusBar().currentMessage()
    win._save_project()
    assert target.exists() and outbox.pending() == [] and project.delivered == []
    assert "Written to Exports/Released" in win.statusBar().currentMessage()
    page = PdfReader(str(target)).pages[0]
    assert _size_mm(page) == pytest.approx((420, 297), abs=0.5)
    assert "NOT RELEASED" not in _text(page), "the sheet as released"
    # Without the tick nothing is drawn.
    _move(drawn, "X6", 10)
    win._after_release([rv.release(sheet, "Moved X6")])
    win._save_project()
    assert outbox.pending() == [] and _files(released_folder()) == [target.name]


def test_an_undone_release_writes_nothing_and_a_redone_one_does(drawn):
    win, sheet = drawn["win"], drawn["sheet"]
    undo.mark()
    with undo.step("Release Revision"):
        release = rv.release(sheet, "First release")
        win._after_release([release], write_pdf=True)
    undo.mark()
    win.undo_steps(1)
    assert rv.status(sheet).shown == "–" and outbox.pending() == []
    win._save_project()
    assert not released_folder().exists(), "the release was undone before the save"
    win.redo_steps(1)
    assert rv.status(sheet).shown == "A" and len(outbox.pending()) == 1, "redone: its PDF is still there"
    win.undo_steps(1)
    outbox.prune()                                    # what the next release starts with
    assert outbox.pending() == [] and outbox._items == []
    with undo.step("Release Revision"):
        win._after_release([rv.release(sheet, "First release")], write_pdf=True)
    win._save_project()
    assert _files(released_folder()) == ["Parts – 1  S – Rev A.pdf"]


def test_closing_without_saving_discards_the_release_and_its_pdf(drawn):
    win, sheet = drawn["win"], drawn["sheet"]
    win._after_release([rv.release(sheet, "First release")], write_pdf=True)
    kept = outbox.pending()[0].path
    folder = released_folder()
    assert kept.exists()
    win._close_project_silent(save=False)
    assert not kept.exists() and outbox._items == [] and not folder.exists()


def test_the_release_dialogs_tick_follows_the_project_setting(drawn):
    from app.windows.dialogs.revision_dialogs import ReleaseDialog, RevisionSettingsDialog
    win, sheet = drawn["win"], drawn["sheet"]
    assert not rv.release_pdf() and not ReleaseDialog(sheet, win)._pdf.isChecked(), "off by default"
    settings = RevisionSettingsDialog(win)
    assert settings.tabs.tabText(settings.tabs.count() - 1) == "Release Outputs"
    assert settings._version_preview.text().startswith("V1, V2, V3")
    settings.set_version_pattern("Version")
    assert "counter" in settings._version_preview.text()
    settings.set_version_pattern("R{NN}")
    assert settings._version_preview.text().startswith("R01, R02")
    settings.set_release_pdf(True)
    settings._accept()
    assert settings.changed and rv.release_pdf() and pv.propose()[0] == "R01"
    dlg = ReleaseDialog(sheet, win)
    assert dlg._pdf.isChecked()
    dlg._accept()
    assert dlg.write_pdf and [r.revision for r in dlg.released] == ["A"]
    dlg = ReleaseDialog(sheet, win)
    dlg.set_write_pdf(False)
    assert not dlg._pdf.isChecked()


# ── Harness file sets ────────────────────────────────────────────────────────

def test_a_harness_file_set(drawn, tmp_path):
    win = drawn["win"]
    _harness_sheet(drawn)
    roof = iq.create_harness(HarnessData(name="Roof"))            # no harness sheet
    out = tmp_path / "sets"
    fs = fileset.FileSet()
    assert fs.formats == [run.PDF, run.XLSX] and fs.manufacturing and not fs.join
    assert fs.mode_for(420, 297) == (sp.SIZE, "A3") and fileset.FileSet(sheet_mode=sp.TILES).mode_for(2000, 800) \
        == (sp.TILES, "A4") and fileset.FileSet(sheet_mode=sp.FIT).mode_for(420, 297)[0] == sp.SIZE
    written = win.export_file_sets([drawn["har"], roof], fs, out)
    body = [f"Parts – Body/Parts – Body – {kind} – {TODAY}.{ext}"
            for kind, ext in (("BOM", "pdf"), ("BOM", "xlsx"), ("Harness Sheet", "pdf"), ("Manufacturing", "pdf"),
                              ("Manufacturing", "xlsx"))]
    roof_files = [f"Parts – Roof/Parts – Roof – {kind} – {TODAY}.{ext}"
                  for kind, ext in (("BOM", "pdf"), ("BOM", "xlsx"), ("Manufacturing", "pdf"),
                                    ("Manufacturing", "xlsx"))]
    assert _files(out) == sorted(body + roof_files) == sorted(str(p.relative_to(out)) for p in written)
    assert sorted(f"Parts – Body/{n}" for n in fileset.planned(drawn["har"], fs, True)) == sorted(body)
    assert sorted(f"Parts – Roof/{n}" for n in fileset.planned(roof, fs, False)) == sorted(roof_files)
    drawing = PdfReader(str(out / "Parts – Body" / f"Parts – Body – Harness Sheet – {TODAY}.pdf"))
    assert len(drawing.pages) == 1 and _size_mm(drawing.pages[0]) == pytest.approx((2000, 800), abs=1)
    assert "NOT RELEASED" in _text(drawing.pages[0]), "an export of the sheet as it stands"

    # Joined: the reports follow the drawing in one PDF; Excel stays beside it. BOM only, in tiles.
    joined = tmp_path / "joined"
    fs = fileset.FileSet(formats=[run.PDF, run.XLSX], manufacturing=False, join=True, sheet_mode=sp.TILES)
    win.export_file_sets([drawn["har"], roof], fs, joined)
    assert _files(joined) == sorted([f"Parts – Body/Parts – Body – {TODAY}.pdf",
                                     f"Parts – Body/Parts – Body – BOM – {TODAY}.xlsx",
                                     f"Parts – Roof/Parts – Roof – BOM – {TODAY}.pdf",
                                     f"Parts – Roof/Parts – Roof – BOM – {TODAY}.xlsx"])
    one = PdfReader(str(joined / "Parts – Body" / f"Parts – Body – {TODAY}.pdf"))
    tiles = len(sp.plan(2000, 800, sp.TILES, "A4"))
    assert len(one.pages) > tiles and _size_mm(one.pages[-1]) == pytest.approx((297, 210), abs=1)
    assert "Harness BOM — Body" in _text(one.pages[tiles])
    assert [t for _d, t, _p in _outline(one)][-2:] == ["Reports", "Harness BOM — Body"]
    assert fileset.planned(drawn["har"], fs, True) == [f"Parts – Body – {TODAY}.pdf",
                                                      f"Parts – Body – BOM – {TODAY}.xlsx"]
    # CSV: a file per worksheet; no format: the drawing alone.
    names = fileset.planned(drawn["har"], fileset.FileSet(formats=[run.CSV], manufacturing=False), True)
    assert names == [f"Parts – Body – Harness Sheet – {TODAY}.pdf", f"Parts – Body – BOM – Components – {TODAY}.csv",
                     f"Parts – Body – BOM – Wire List – {TODAY}.csv"]
    assert fileset.planned(roof, fileset.FileSet(formats=[]), False) == []


def test_the_file_set_dialog(drawn, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    from app.windows.dialogs.file_set_dialog import FileSetDialog
    win = drawn["win"]
    _harness_sheet(drawn)
    roof = iq.create_harness(HarnessData(name="Roof"))
    asked: list[str] = []
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: asked.append(a[2]) or QMessageBox.StandardButton.Yes)
    dlg = FileSetDialog(win)
    assert dlg.harness_ids() == [drawn["har"], roof] and dlg.folder() == run.default_folder()
    dlg.options.set_file_set(fileset.FileSet(formats=[run.PDF], manufacturing=False))
    assert dlg._summary.text().startswith("2 folders, 3 files:  Parts – Body/")
    dlg.set_checked([roof])
    dlg.options.set_file_set(fileset.FileSet(formats=[]))
    assert not dlg._export_btn.isEnabled() and "Nothing to write" in dlg._summary.text()
    assert not dlg.options._join.isEnabled(), "joining needs the PDF reports"
    dlg.check_all(False)
    assert dlg._summary.text() == "Tick a harness." and not dlg._export_btn.isEnabled()
    dlg.set_checked([drawn["har"]])
    dlg.options.set_file_set(fileset.FileSet(formats=[run.PDF], manufacturing=False, join=True))
    dlg.set_folder(tmp_path / "out")
    assert dlg._export_btn.isEnabled()
    assert [p.name for p in dlg.run()] == [f"Parts – Body – {TODAY}.pdf"] and asked == []
    assert len(dlg.run()) == 1 and len(asked) == 1 and "already exist" in asked[0], "asks before replacing"
    assert FileSetDialog(win, roof).harness_ids() == [roof]
    assert win._file_sets_act.isEnabled() and win._version_act.isEnabled()


# ── Releasing a project version through the window ───────────────────────────

def test_release_project_version_writes_the_package_and_file_sets_on_save(drawn, monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    from app.windows.dialogs.project_version_dialogs import ProjectHistoryDialog, ProjectVersionDialog
    win, sheet = drawn["win"], drawn["sheet"]
    warned: list[str] = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: warned.append(a[2]))
    table = _harness_sheet(drawn)
    rv.release(sheet, "First release")                # S is released and unchanged; the table is a draft
    undo.mark()
    dlg = ProjectVersionDialog(win)
    assert dlg._version.text() == "V1" and dlg.sheet_revisions() == {table: "A"}
    assert [dlg._table.item(r, 3).text() for r in range(2)] == ["unchanged", "first release"]
    assert "Exports/Released/V1 – " in dlg._where.text()
    dlg._accept()
    assert dlg.version is None and "Say what this version is" in warned[0], "a description is required"
    dlg.set_description("Prototype build")
    dlg.set_revision(table, "P1")
    dlg.options.set_file_set(fileset.FileSet(formats=[run.PDF, run.XLSX], manufacturing=False))
    with undo.step("Release Project Version"):
        dlg._accept()
        assert dlg.version is not None and dlg.package and dlg.file_sets is not None
        win._after_version(dlg.version, dlg.released, dlg.package, dlg.file_sets)
    undo.mark()
    assert rv.status(table).shown == "P1" and rv.status(sheet).shown == "A"
    folder = released_folder() / f"V1 – {TODAY}"
    waiting = outbox.pending()
    assert [(p.kind, p.text, p.name, p.files) for p in waiting] == [(VERSION, "V1", folder.name, 4)]
    assert not released_folder().exists() and "when the project is saved" in win.statusBar().currentMessage()

    win._save_project()
    assert _files(folder) == sorted([
        "Parts – Drawing Package – V1.pdf",
        f"Parts – Body/Parts – Body – Harness Sheet – {TODAY}.pdf",
        f"Parts – Body/Parts – Body – BOM – {TODAY}.pdf",
        f"Parts – Body/Parts – Body – BOM – {TODAY}.xlsx"])
    reader = PdfReader(str(folder / "Parts – Drawing Package – V1.pdf"))
    cover = _text(reader.pages[0])
    assert "Project version V1" in cover and f"Released {TODAY}" in cover
    assert "2 sheets · 2 reports · 2 released" in cover, "every sheet is released in a version's package"
    assert "Project version V1" in _text(reader.pages[1]) and "Body Table" in _text(reader.pages[1])
    assert all("NOT RELEASED" not in _text(p) for p in reader.pages)
    assert _size_mm(reader.pages[3]) == pytest.approx((2000, 800), abs=1)

    history = ProjectHistoryDialog(win)
    assert history.selected() == pv.current() and history._folder_btn.isEnabled()
    assert history.baseline_rows() == [["1", "S", "A", "unchanged"], ["2", "Body Table", "P1", "released"]]
    assert history._table.item(0, 4).text() == "1 of 2"

    # The next version, undone before the save: no folder for it; the first one stays.
    _move(drawn, "X6", 10)
    undo.mark()
    dlg = ProjectVersionDialog(win)
    assert dlg._version.text() == "V2" and list(dlg.sheet_revisions()) == [sheet]
    dlg.set_description("Moved X6")
    dlg.set_outputs(package=True, file_sets=False)
    with undo.step("Release Project Version"):
        dlg._accept()
        win._after_version(dlg.version, dlg.released, dlg.package, dlg.file_sets)
    undo.mark()
    assert [p.name for p in outbox.pending()] == [f"V2 – {TODAY}"] and outbox.pending()[0].files == 1
    win.undo_steps(1)
    assert pv.current().version == "V1" and rv.status(sheet).shown == "A ●"       # type: ignore[union-attr]
    win._save_project()
    assert sorted(p.name for p in released_folder().iterdir()) == [f"V1 – {TODAY}"]
    assert ProjectHistoryDialog(win)._table.rowCount() == 1
    assert db.fetchone("SELECT COUNT(*) AS c FROM project_versions")["c"] == 1


def test_a_version_without_outputs_writes_nothing(drawn):
    from app.windows.dialogs.project_version_dialogs import ProjectHistoryDialog, ProjectVersionDialog
    win = drawn["win"]
    assert ProjectHistoryDialog(win).selected() is None
    dlg = ProjectVersionDialog(win)
    dlg.set_description("Baseline only")
    dlg.set_version("2026.1")
    dlg.set_outputs(False, False)
    dlg._accept()
    win._after_version(dlg.version, dlg.released, dlg.package, dlg.file_sets)
    assert outbox.pending() == [] and pv.current().version == "2026.1"        # type: ignore[union-attr]
    history = ProjectHistoryDialog(win)
    assert not history._folder_btn.isEnabled() and history.baseline_rows() == [["1", "S", "A", "released"]]
