# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — the guide window (design log §186).

The user guide's pages are Markdown files in docs/guide/ (the same files
GitHub shows), shipped with the program. One window, opened from the Help
menu: the contents on the left, the page on the right, Back / Forward, and
a search over every page (its results list the page and the heading the text
is under; a click opens the page at the first place it occurs).

    GuideWindow.show_page("getting-started.md")      the window, at that page
    guide_dir()                                      where the pages are
    CONTEXT, place_of(active, main)                  F1: the page (and heading) for where you are (part 3)
"""

from __future__ import annotations

import re
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QImage, QTextCursor, QTextDocument
from PySide6.QtWidgets import (
    QHBoxLayout, QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QPushButton, QSplitter, QTextBrowser,
    QVBoxLayout, QWidget,
)

from app.utils.constants import APP_NAME

START = "README.md"
# The contents, in order: (title, page). The User Guide's nine chapters (§186 part 2) are indented under it.
PAGES: list[tuple[str, str]] = [
    ("Start", START),
    ("Getting Started", "getting-started.md"),
    ("User Guide", "user-guide.md"),
    ("    1. Projects and Sheets", "projects-and-sheets.md"),
    ("    2. The Library", "the-library.md"),
    ("    3. Drawing and Wiring", "drawing-and-wiring.md"),
    ("    4. Nets and Labels", "nets-and-labels.md"),
    ("    5. Harness Sheets", "harness-sheets.md"),
    ("    6. Outputs", "outputs.md"),
    ("    7. Revisions", "revisions.md"),
    ("    8. Claude Code", "claude-code.md"),
    ("    9. Preferences", "preferences.md"),
    ("Keyboard Shortcuts", "shortcuts.md"),
    ("Glossary", "glossary.md"),
]


# F1 / Cmd+? (§186 part 3): where you are → (page, the heading it opens at; "" = the page's top).
# A test checks that every heading here is a heading of its page.
CONTEXT: dict[str, tuple[str, str]] = {
    "no_project": ("getting-started.md", ""),
    "no_sheet": ("projects-and-sheets.md", "Sheets"),
    "logical": ("drawing-and-wiring.md", ""),
    "logical.wire": ("drawing-and-wiring.md", "Drawing wires"),
    "logical.label": ("nets-and-labels.md", "Net labels"),
    "logical.port": ("nets-and-labels.md", "Sheet ports: wires that continue on another sheet"),
    "logical.wire_type": ("drawing-and-wiring.md", "Wire types"),
    "logical.knife": ("drawing-and-wiring.md", "Changing wires"),
    "logical.place": ("drawing-and-wiring.md", "Placing items"),
    "markup": ("drawing-and-wiring.md", "Markups"),
    "harness": ("harness-sheets.md", ""),
    "harness.segment": ("harness-sheets.md", "Segments and breakout points"),
    "harness.breakout": ("harness-sheets.md", "Segments and breakout points"),
    "harness.splice": ("harness-sheets.md", "Splices on segments"),
    "harness.accessory": ("harness-sheets.md", "Accessories"),
    "harness.place_connector": ("harness-sheets.md", "Connectors and device references"),
    "library": ("the-library.md", ""),
    "library.terminal_groups": ("the-library.md", "Terminal groups: terminals chosen for you"),
    "library.symbol_layouts": ("the-library.md", "Symbol layouts"),
    "navigator": ("outputs.md", "The Project Navigator"),
    "navigator.bom": ("outputs.md", "The BOM"),
    "navigator.warnings": ("outputs.md", "Design rule check"),
    "navigator.nets": ("nets-and-labels.md", "Finding nets"),
    "navigator.segments": ("harness-sheets.md", "Lists of lengths"),
    "guide": ("user-guide.md", ""),
}


def place_of(active, main) -> str:
    """The CONTEXT key for where the user is: the active window, its tab, the sheet's type and tool."""
    from app.windows.database_editor import DatabaseEditorWindow
    from app.windows.project_navigator import ProjectNavigatorWindow
    if isinstance(active, GuideWindow):
        return "guide"
    if isinstance(active, DatabaseEditorWindow):
        tab = active._tabs.currentWidget()
        return ("library.terminal_groups" if tab is active._tg_panel
                else "library.symbol_layouts" if tab is active._layouts else "library")
    if isinstance(active, ProjectNavigatorWindow):
        text = active._tabs.tabText(active._tabs.currentIndex())
        return {"BOM": "navigator.bom", "Warnings": "navigator.warnings", "Nets": "navigator.nets",
                "Segments": "navigator.segments"}.get(text, "navigator")
    from app.canvas.sheet_scene import SceneMode
    from app.models.project import project
    if not project.is_open:
        return "no_project"
    scene = getattr(main, "_scene", None)
    if scene is None:
        return "no_sheet"
    if scene.mode == SceneMode.MARKUP:
        return "markup"
    tool = {SceneMode.WIRE: "wire", SceneMode.LABEL: "label", SceneMode.PORT: "port",
            SceneMode.WIRE_TYPE: "wire_type", SceneMode.KNIFE: "knife", SceneMode.PLACE: "place",
            SceneMode.SEGMENT: "segment", SceneMode.BREAKOUT: "breakout", SceneMode.SPLICE: "splice",
            SceneMode.ACCESSORY: "accessory", SceneMode.NODE_PLACE: "place_connector"}.get(scene.mode, "")
    base = "harness" if getattr(main, "_harness_editor", None) is not None else "logical"
    key = f"{base}.{tool}"
    return key if key in CONTEXT else base


def guide_dir() -> Path:
    """docs/guide beside the program (the source folder, or inside the Mac app)."""
    import app
    return Path(app.__file__).resolve().parent.parent / "docs" / "guide"


def search(text: str) -> list[tuple[str, str, str]]:
    """Every place a text occurs in the guide: (page, the heading it is under, the line), at most 3 per page."""
    want = text.strip().lower()
    if len(want) < 2:
        return []
    out: list[tuple[str, str, str]] = []
    for _title, page in PAGES:
        path = guide_dir() / page
        if not path.is_file():
            continue
        heading, hits = "", 0
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.startswith("#"):
                heading = line.lstrip("#").strip()
            if want in line.lower() and hits < 3:
                plain = re.sub(r"[*_`#>|]|!\[[^\]]*\]\([^)]*\)|\[([^\]]*)\]\([^)]*\)", r"\1", line).strip()
                out.append((page, heading, plain.lstrip("- ").strip()[:120]))
                hits += 1
    return out


class _Page(QTextBrowser):
    """The page: pictures scaled down to the page's width (Markdown would show them at full size)."""

    def loadResource(self, kind: int, url: QUrl):  # type: ignore[override]
        if kind == QTextDocument.ResourceType.ImageResource.value:
            path = url.toLocalFile() or str(guide_dir() / url.path())
            img = QImage(path)
            if not img.isNull():
                room = max(320, self.viewport().width() - 60)
                return img.scaledToWidth(room, Qt.TransformationMode.SmoothTransformation) \
                    if img.width() > room else img
        return super().loadResource(kind, url)


class GuideWindow(QMainWindow):
    _instance: GuideWindow | None = None

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"{APP_NAME} Guide")
        self.resize(1100, 780)
        central = QWidget()
        self.setCentralWidget(central)
        lay = QVBoxLayout(central)
        bar = QHBoxLayout()
        self.back = QPushButton("◀ Back")
        self.forward = QPushButton("Forward ▶")
        self.search_box = QLineEdit()
        self.search_box.setPlaceholderText("Search the guide…")
        self.search_box.setClearButtonEnabled(True)
        bar.addWidget(self.back)
        bar.addWidget(self.forward)
        bar.addWidget(self.search_box, 1)
        lay.addLayout(bar)
        split = QSplitter()
        self.contents = QListWidget()
        for title, page in PAGES:
            item = QListWidgetItem(title)
            item.setData(256, page)
            self.contents.addItem(item)
        self.results = QListWidget()
        self.results.setWordWrap(True)                   # a result: page › heading, then its line
        self.results.setSpacing(3)
        self.results.setAlternatingRowColors(True)
        self.results.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.results.hide()
        side = QWidget()
        side_lay = QVBoxLayout(side)
        side_lay.setContentsMargins(0, 0, 0, 0)
        side_lay.addWidget(self.contents)
        side_lay.addWidget(self.results)
        split.addWidget(side)
        self.page = _Page()
        self.page.setOpenLinks(False)                    # links handled below: pages here, the web outside
        self.page.setSearchPaths([str(guide_dir())])
        self.page.document().setDocumentMargin(18)
        split.addWidget(self.page)
        split.setSizes([280, 820])
        lay.addWidget(split, 1)

        self.back.clicked.connect(self.page.backward)
        self.forward.clicked.connect(self.page.forward)
        self.page.backwardAvailable.connect(self.back.setEnabled)
        self.page.forwardAvailable.connect(self.forward.setEnabled)
        self.page.anchorClicked.connect(self._link)
        self.contents.currentItemChanged.connect(
            lambda cur, _prev: cur is not None and self.open_page(cur.data(256)))
        self.search_box.textChanged.connect(self._search)
        self.results.itemClicked.connect(self._result)
        self.back.setEnabled(False)
        self.forward.setEnabled(False)
        self._query = ""

    # ── Pages ─────────────────────────────────────────────────────────────────

    @classmethod
    def show_page(cls, page: str = START, parent: QWidget | None = None, heading: str = "") -> GuideWindow:
        if cls._instance is None:
            cls._instance = GuideWindow(parent)
        win = cls._instance
        win.show()                      # first: a page scrolled to a heading needs the window's size
        win.open_page(page, heading=heading)
        win.raise_()
        win.activateWindow()
        return win

    @property
    def current_page(self) -> str:
        return Path(self.page.source().toLocalFile()).name

    def open_page(self, page: str, find: str = "", heading: str = "") -> None:
        path = guide_dir() / page
        if not path.is_file():
            self.page.setMarkdown(f"# Not found\n\nThe page *{page}* is not in this copy of Dendrite.")
            return
        if self.current_page != page:
            self.page.setSource(QUrl.fromLocalFile(str(path)), QTextDocument.ResourceType.MarkdownResource)
        self.contents.blockSignals(True)
        for i in range(self.contents.count()):
            if self.contents.item(i).data(256) == page:
                self.contents.setCurrentRow(i)
        self.contents.blockSignals(False)
        if heading:
            self.go_to_heading(heading)
        elif find:
            self.page.moveCursor(self.page.textCursor().MoveOperation.Start)
            self.page.find(find)

    def go_to_heading(self, heading: str) -> bool:
        """Show the page from this heading on (F1, §186 part 3); False when the page has no such heading."""
        doc = self.page.document()
        block = doc.begin()
        while block.isValid():
            if block.blockFormat().headingLevel() > 0 and block.text().strip() == heading:
                self.page.setTextCursor(QTextCursor(block))

                def scroll(b=block) -> None:
                    if b.isValid() and b.document() is self.page.document():   # still the same page
                        top = int(b.document().documentLayout().blockBoundingRect(b).top())
                        self.page.verticalScrollBar().setValue(top)
                scroll()
                # Again once the window has laid the page out (a window opened just now has no size yet).
                QTimer.singleShot(0, scroll)
                QTimer.singleShot(60, scroll)
                return True
            block = block.next()
        return False

    def _link(self, url: QUrl) -> None:
        if url.scheme() in ("http", "https", "mailto"):
            QDesktopServices.openUrl(url)
            return
        name = Path(url.toLocalFile() or url.path()).name
        if name.endswith(".md"):
            self.open_page(name)

    # ── Search ────────────────────────────────────────────────────────────────

    def _search(self, text: str) -> None:
        self._query = text.strip()
        self.results.clear()
        hits = search(text)
        titles = dict((p, t) for t, p in PAGES)
        for page, heading, line in hits:
            item = QListWidgetItem(f"{titles.get(page, page).strip()} › {heading}\n{line}")
            item.setData(256, page)
            self.results.addItem(item)
        if self._query and not hits and len(self._query) >= 2:
            self.results.addItem(QListWidgetItem("Nothing found."))
        self.results.setVisible(bool(self._query))       # while searching, the results take the contents' place
        self.contents.setVisible(not self._query)

    def _result(self, item: QListWidgetItem) -> None:
        page = item.data(256)
        if page:
            self.open_page(page, find=self._query)
