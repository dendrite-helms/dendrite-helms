# SPDX-License-Identifier: AGPL-3.0-or-later
"""
§186 part 1 — the guide: its pages (links and pictures resolve, nothing planned
or internal in them, the generated glossary and shortcuts up to date), the
guide window (contents, links, search), the Help menu, Open Example Project (a
copy, the example untouched), Report a Problem's address, and the example
project matching the tutorial.
"""
import hashlib
import os
import re
import sys
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.windows import help_window as hw
from test_device_parts import lib, qapp  # noqa: F401  (fixtures)

ROOT = Path(__file__).resolve().parent.parent
GUIDE = ROOT / "docs" / "guide"
EXAMPLES = ROOT / "resources" / "examples"


def test_the_pages_links_and_pictures():
    pages = {p for _t, p in hw.PAGES}
    assert pages == {"README.md", "getting-started.md", "user-guide.md", "projects-and-sheets.md",
                     "the-library.md", "drawing-and-wiring.md", "nets-and-labels.md",
                     "harness-sheets.md", "outputs.md", "revisions.md", "claude-code.md",
                     "preferences.md", "shortcuts.md", "glossary.md"}
    for page in pages:
        text = (GUIDE / page).read_text(encoding="utf-8")
        assert "[PLANNED" not in text and "[DECISION" not in text and "§" not in text, page
        for target in re.findall(r"\]\(([^)#]+)\)", text):
            if target.startswith("http"):
                continue
            assert (GUIDE / target).is_file(), f"{page}: {target}"
    for pic in ("gs-library.png", "gs-logical.png", "gs-harness.png", "gs-bom.png"):
        assert (GUIDE / "images" / pic).stat().st_size > 10_000, pic
    for pic in ("ug-main-window.png", "ug-split-view.png", "ug-new-sheet.png", "ug-terminal-group.png",
                "ug-pin-table.png", "ug-place.png", "ug-wire-properties.png",
                "ug-nets.png", "ug-segments.png", "ug-export-pdf.png", "ug-release.png",
                "ug-claude-changes.png", "ug-tool-strip.png"):
        assert (GUIDE / "images" / pic).stat().st_size > 10_000, pic


def test_the_generated_pages_are_up_to_date(lib):
    sys.path.insert(0, str(ROOT / "scripts"))
    import make_guide_pages as mg
    assert (GUIDE / "glossary.md").read_text(encoding="utf-8") == mg.glossary_text(), \
        "run scripts/make_guide_pages.py (the glossary changed)"
    assert (GUIDE / "shortcuts.md").read_text(encoding="utf-8") == mg.shortcuts_text(lib["win"]), \
        "run scripts/make_guide_pages.py (a menu key changed)"


def test_the_guide_window(lib):
    win = hw.GuideWindow.show_page("README.md", lib["win"])
    assert win.current_page == "README.md" and "Dendrite HELMS Guide" in win.page.toPlainText()
    win.contents.setCurrentRow(1)
    assert win.current_page == "getting-started.md" and "Trailer Lighting" in win.page.toPlainText()
    from PySide6.QtCore import QUrl
    win._link(QUrl("glossary.md"))
    assert win.current_page == "glossary.md"
    opened = []
    with patch.object(hw.QDesktopServices, "openUrl", lambda url: opened.append(url.toString())):
        win._link(QUrl("https://github.com/dendrite-helms/dendrite-helms"))
    assert opened == ["https://github.com/dendrite-helms/dendrite-helms"] and win.current_page == "glossary.md"
    win.page.backward()
    assert win.current_page == "getting-started.md", "Back"
    assert hw.GuideWindow.show_page("shortcuts.md") is win, "one guide window"


def test_searching_the_guide(lib):
    hits = hw.search("splice position")
    assert hits and hits[0][0] == "getting-started.md" and "Draw the harness sheet" in hits[0][1]
    assert hw.search("x") == [], "one letter finds nothing"
    win = hw.GuideWindow.show_page("README.md", lib["win"])
    win.search_box.setText("Wire Type")
    assert win.results.isVisible() and win.results.count() >= 1
    win._result(win.results.item(0))
    assert win.current_page == win.results.item(0).data(256)
    win.search_box.setText("zzqq")
    assert win.results.item(0).text() == "Nothing found."
    win.search_box.setText("")
    assert not win.results.isVisible()


def test_the_help_menu(lib):
    from PySide6.QtWidgets import QMenu
    win = lib["win"]
    menus = {m.title().replace("&", ""): m for m in win.menuBar().findChildren(QMenu)}
    texts = [a.text() for a in menus["Help"].actions() if not a.isSeparator()]
    assert texts == ["Getting Started", "User Guide", "Help Here", "Keyboard Shortcuts", "Glossary",
                     "Open Example Project", "Report a Problem…", "Source Code on GitHub", "About Dendrite HELMS"]
    from PySide6.QtCore import Qt
    assert win._help_here_act.shortcuts()[0].toString() == "F1", "F1 first; Cmd+? after it on a Mac"
    assert win._help_here_act.shortcutContext() == Qt.ShortcutContext.ApplicationShortcut, "from every window"
    assert [a.text() for a in win._example_menu.actions()] == ["Trailer Lighting (tutorial)", "Full demo (everything)"]
    shown = []
    with patch.object(hw.GuideWindow, "show_page",
                      classmethod(lambda cls, page, parent=None, heading="": shown.append(page))):
        next(a for a in menus["Help"].actions() if a.text() == "User Guide").trigger()
    assert shown == ["user-guide.md"], "Help → User Guide: the chapters"


def test_open_example_opens_a_copy(lib, tmp_path):
    from app.database.connection import db
    from app.models.project import project
    win = lib["win"]
    example = EXAMPLES / "Trailer Lighting.dhelms"
    before = hashlib.sha1(example.read_bytes()).hexdigest()
    target = tmp_path / "My trailer"
    with patch("app.windows.main_window.QFileDialog.getSaveFileName", return_value=(str(target), "")), \
            patch.object(win, "_close_project_interactive", return_value=True):
        win.open_example("Trailer Lighting.dhelms")
    assert project.path == target.with_suffix(".dhelms") and project.path.is_file()
    assert [s["name"] for s in project.get_sheets()] == ["Trailer lighting", "Trailer harness"]
    assert db.fetchone("SELECT COUNT(*) AS n FROM component_instances WHERE harness_id IS NOT NULL")["n"] == 5
    assert hashlib.sha1(example.read_bytes()).hexdigest() == before, "the example itself stays as it is"


def test_the_example_matches_the_tutorial(lib, tmp_path):
    import shutil

    from app.ai_access import tools
    from app.database.connection import db
    from app.models.project import project
    copy = tmp_path / "t.dhelms"
    shutil.copyfile(EXAMPLES / "Trailer Lighting.dhelms", copy)
    project.close_project(save=False)
    project.open_project(copy)
    wires = {(w["from_end"], w["to_end"]): w for w in tools.wire_list("Trailer")["wires"]}
    assert len(wires) == 11
    x1x2 = wires.get(("X1:1", "X2:1")) or wires.get(("X2:1", "X1:1"))
    assert x1x2 is not None and x1x2["length_mm"] == 3400 and x1x2["net"] == "IND_L", "2500 + 900, as the guide says"
    assert x1x2["wire_type"] == "WIRE-1.0mm²-RD"
    assert {w["net"] for w in wires.values() if w["wire_type"] == "WIRE-1.5mm²-BK"} == {"GND"}
    assert db.fetchone("SELECT COUNT(*) AS n FROM sheets WHERE drawn_by IS NOT NULL AND drawn_by <> ''")["n"] == 0, \
        "a shipped example carries nobody's name"
    assert db.fetchone("SELECT COUNT(*) AS n FROM wiring_tables")["n"] == 2
    project.close_project(save=False)


def test_report_a_problem_address():
    import types
    from app.windows.main_window import problem_report_url
    fake = types.SimpleNamespace(mac_ver=lambda: ("15.3", "", ""), release=lambda: "11")
    url = problem_report_url("https://github.com/dendrite-helms/dendrite-helms", "0.1.0", "darwin", fake)
    assert url.startswith("https://github.com/dendrite-helms/dendrite-helms/issues/new?template=bug_report.yml")
    assert "os=macOS" in url and "os_version=macOS+15.3" in url and "commit=Dendrite+HELMS+0.1.0" in url
    assert "os=Windows" in problem_report_url("u", "1", "win32", fake)


def test_the_app_carries_the_guide_and_examples():
    spec = (ROOT / "packaging" / "DendriteHELMS.spec").read_text(encoding="utf-8")
    assert '"docs" / "guide"), "docs/guide")' in spec and '"resources" / "examples"), "resources/examples")' in spec
    assert (EXAMPLES / "Full Demo.dhelms").is_file()


def test_every_user_guide_chapter_is_listed_and_ends_with_try_it(lib):
    """§186 part 2: each chapter is in the contents and on the User Guide page, and ends with Try it."""
    chapters = [p for t, p in hw.PAGES if t.startswith("    ")]
    assert chapters == ["projects-and-sheets.md", "the-library.md", "drawing-and-wiring.md", "nets-and-labels.md",
                        "harness-sheets.md", "outputs.md", "revisions.md",
                        "claude-code.md", "preferences.md"]
    index = (GUIDE / "user-guide.md").read_text(encoding="utf-8")
    for page in chapters:
        assert f"]({page})" in index, page
        assert "\n## Try it\n" in (GUIDE / page).read_text(encoding="utf-8"), page
    from PySide6.QtCore import QUrl
    win = hw.GuideWindow.show_page("user-guide.md", lib["win"])
    win._link(QUrl("projects-and-sheets.md"))
    assert win.current_page == "projects-and-sheets.md" and "working copy" in win.page.toPlainText()
    assert any(p == "projects-and-sheets.md" for p, _h, _l in hw.search("Sheet Layout"))


def test_the_library_chapters_try_it_gives_x2_and_x3_terminals(lib, tmp_path):
    """The Library's Try it, as the program does it: a terminal group on DT04-4P's pins; after the pin
    table (the sheet is refreshed) the BOM has 8 terminals for X2 and X3, and only X1 and X4 lack one."""
    import shutil

    from app.database import component_queries as cq
    from app.database import report_queries as rq
    from app.database.connection import db
    from app.models.component import Component, TerminalGroup, TerminalGroupEntry
    from app.models.project import project
    win = lib["win"]
    copy = tmp_path / "t.dhelms"
    shutil.copyfile(EXAMPLES / "Trailer Lighting.dhelms", copy)
    project.close_project(save=False)
    project.open_project(copy)
    win._on_project_opened()
    sheet = next(s["id"] for s in project.get_sheets() if s["name"] == "Trailer lighting")
    win._open_sheet(sheet)
    tid = cq.create_component(Component(component_type="terminal", sub_type="signal", name="TERM-DT-SIZE16",
                                        attributes={"min_cross_section_mm2": 0.5, "max_cross_section_mm2": 1.5}))
    gid = cq.create_terminal_group(TerminalGroup(name="DT size 16", entries=[
        TerminalGroupEntry(terminal_component_id=tid, min_cross_section_mm2=0.5, max_cross_section_mm2=1.5)]))
    dt = db.fetchone("SELECT id FROM components WHERE name = 'DT04-4P'")
    assert dt is not None
    cq.set_pins_terminal_group([p.id for p in cq.get_pins(dt["id"])], gid)
    win.refresh_current_sheet()                       # what the pin table's Save does
    harness = db.fetchone("SELECT id FROM harnesses WHERE name = 'Trailer'")
    assert harness is not None
    terminals = {ln.name: ln for ln in rq.harness_bom(harness["id"]).lines if ln.category == "Terminals"}
    assert terminals["TERM-DT-SIZE16"].quantity == 8
    left = {p.text.split(":")[0] for p in terminals["(no terminal)"].pieces}
    assert left == {"X1", "X4"}
    project.close_project(save=False)


def test_the_revisions_chapters_try_it(lib, tmp_path):
    """Revisions' Try it: both sheets released as A; X4 moved: the logical sheet is changed ("X4 moved");
    the project version V1 releases only it, as B, and keeps the harness sheet at A."""
    import shutil

    from app.database import project_versions as pv
    from app.database import revisions as rv
    from app.database.connection import db
    from app.models.project import project
    copy = tmp_path / "t.dhelms"
    shutil.copyfile(EXAMPLES / "Trailer Lighting.dhelms", copy)
    project.close_project(save=False)
    project.open_project(copy)
    sheets = {s["name"]: s["id"] for s in project.get_sheets()}
    for sid in sheets.values():
        rv.release(sid, "First issue")
    logical = sheets["Trailer lighting"]
    assert rv.status(logical).revision == "A" and not rv.status(logical).changed
    db.execute("UPDATE placements SET x_mm = x_mm + 5 WHERE sheet_id = ? AND instance_id = "
               "(SELECT id FROM component_instances WHERE designation = 'X4')", (logical,))
    db.commit()
    assert rv.status(logical).changes == ["X4 moved"]
    assert [st.sheet_id for st in pv.to_release()] == [logical]
    version, _released = pv.release("To customer")
    assert version.version == "V1"
    assert [(ln.name, ln.revision, ln.released) for ln in version.baseline] == [
        ("Trailer lighting", "B", True), ("Trailer harness", "A", False)]
    project.close_project(save=False)


def test_every_f1_place_opens_a_heading_of_its_page():
    """§186 part 3: each CONTEXT entry names a page of the guide and a heading that page has."""
    for key, (page, heading) in hw.CONTEXT.items():
        text = (GUIDE / page).read_text(encoding="utf-8")
        assert page in {p for _t, p in hw.PAGES}, key
        if heading:
            assert any(line.lstrip("#").strip() == heading for line in text.splitlines() if line.startswith("#")), \
                f"{key}: {page} has no heading '{heading}'"


def test_f1_follows_where_you_are(lib, tmp_path):
    """F1 (Help Here): no project → Getting Started; the sheet's type and tool; the Database Editor's and the
    Project Navigator's tabs; the guide opens at the heading."""
    import shutil

    from PySide6.QtWidgets import QApplication

    from app.canvas.sheet_scene import SceneMode
    from app.models.project import project
    from app.windows.database_editor import DatabaseEditorWindow
    from app.windows.project_navigator import ProjectNavigatorWindow
    win = lib["win"]
    project.close_project(save=False)
    assert hw.place_of(win, win) == "no_project"
    copy = tmp_path / "t.dhelms"
    shutil.copyfile(EXAMPLES / "Trailer Lighting.dhelms", copy)
    project.open_project(copy)
    win._on_project_opened()
    sheets = {s["name"]: s["id"] for s in project.get_sheets()}
    win._open_sheet(sheets["Trailer lighting"])
    assert hw.place_of(win, win) == "logical"
    win._scene.set_mode(SceneMode.WIRE)
    assert hw.place_of(win, win) == "logical.wire"
    win._scene.set_mode(SceneMode.SELECT)
    win._open_sheet(sheets["Trailer harness"])
    win._scene.set_mode(SceneMode.SEGMENT)
    assert hw.place_of(win, win) == "harness.segment"
    with patch.object(QApplication, "activeWindow", return_value=win):
        win.help_here()
    guide = hw.GuideWindow._instance
    assert guide is not None and guide.current_page == "harness-sheets.md"
    assert guide.page.textCursor().block().text() == "Segments and breakout points", "opens at the heading"
    win._scene.set_mode(SceneMode.SELECT)
    win._open_database_editor()
    editor = next(w for w in QApplication.topLevelWidgets() if isinstance(w, DatabaseEditorWindow))
    editor._tabs.setCurrentWidget(editor._tg_panel)
    assert hw.place_of(editor, win) == "library.terminal_groups"
    editor.close()
    win._open_project_navigator()
    nav = next(w for w in QApplication.topLevelWidgets() if isinstance(w, ProjectNavigatorWindow))
    nav._tabs.setCurrentIndex(next(i for i in range(nav._tabs.count()) if nav._tabs.tabText(i) == "BOM"))
    assert hw.place_of(nav, win) == "navigator.bom"
    nav.close()
    assert hw.place_of(guide, win) == "guide"
    project.close_project(save=False)
