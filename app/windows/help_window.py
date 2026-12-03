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
"""

from __future__ import annotations

import re
from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices, QImage, QTextDocument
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
    def show_page(cls, page: str = START, parent: QWidget | None = None) -> GuideWindow:
        if cls._instance is None:
            cls._instance = GuideWindow(parent)
        win = cls._instance
        win.open_page(page)
        win.show()
        win.raise_()
        win.activateWindow()
        return win

    @property
    def current_page(self) -> str:
        return Path(self.page.source().toLocalFile()).name

    def open_page(self, page: str, find: str = "") -> None:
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
        if find:
            self.page.moveCursor(self.page.textCursor().MoveOperation.Start)
            self.page.find(find)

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
