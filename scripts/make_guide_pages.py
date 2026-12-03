# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Writes the user guide's generated pages (design log §186) into docs/guide/:

    glossary.md     from docs/Terminology.md: sections 1–10, each term and its meaning —
                    without [PLANNED] / [DECISION] entries, design-log references (§n)
                    and glossary decision numbers (D10)
    shortcuts.md    from the program's own menus (every command with a key) and the
                    sheets' one-letter tool keys

    venv/bin/python scripts/make_guide_pages.py

tests/test_guide.py fails when a page is out of date: run this after changing the
glossary or a menu key.
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

ROOT = Path(__file__).resolve().parent.parent
GUIDE = ROOT / "docs" / "guide"
TERMS = ROOT / "docs" / "Terminology.md"

_REF = re.compile(r"\s*\((?:§\s?\d+[a-z]?(?:[–,;]\s*§?\s?\d+[a-z]?)*|D\d+(?:,\s*D\d+)*)(?:[;,]\s*[^)]*)?\)")
_SECTION = re.compile(r",?\s*(?:since\s+)?§\s?\d+[a-z]?(?:\s+(?:point|part)\s+\w+)?:?")


def _clean(text: str) -> str:
    """No design-log or decision references in the user's glossary."""
    text = re.sub(r"\s*\(see §\d+ of this file\)", "", text)
    text = _REF.sub("", text)
    text = _SECTION.sub("", text)
    text = re.sub(r"\s*\((?:built|built,?)?\s*[:;,]?\s*\)", "", text)     # what is left of "(built, §163)"
    return text.replace(" .", ".").replace(" ,", ",").replace("  ", " ")


def glossary_text() -> str:
    """The glossary page: the term bullets of Terminology.md's sections 1–10, cleaned for users."""
    out = ["# Glossary", "",
           "The words Dendrite uses, and what each one means. "
           "See also [Getting Started](getting-started.md) and [Keyboard Shortcuts](shortcuts.md).", ""]
    section_ok = False
    entry: list[str] = []

    def flush() -> None:
        if not entry:
            return
        parts: list[list[str]] = [[]]                     # the entry, then its nested "  - " items
        for line in entry:
            if line.startswith("  - "):
                parts.append([])
            parts[-1].append(line.strip())
        entry.clear()
        head = " ".join(parts[0])
        if "[PLANNED" in head or "[DECISION" in head:
            return
        out.append(f"- {_clean(head).removeprefix('- ')}")
        for sub in parts[1:]:
            text = " ".join(sub)
            if "[PLANNED" not in text and "[DECISION" not in text:
                out.append(f"  - {_clean(text).removeprefix('- ')}")

    for line in TERMS.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^## (\d+)\. (.+)$", line)
        if m or line.startswith("## "):
            flush()
            section_ok = bool(m) and int(m.group(1)) <= 10
            if section_ok and m:
                out += ["", f"## {m.group(2)}", ""]
            continue
        if not section_ok:
            continue
        if line.startswith("- **"):
            flush()
            entry.append(line)
        elif entry and line.startswith("  ") and line.strip():
            entry.append(line)
        else:
            flush()
    flush()
    return "\n".join(out).rstrip() + "\n"


def _key(text: str) -> str:
    """"Ctrl+Shift+N" → "Cmd/Ctrl+Shift+N" (Qt's Ctrl is Cmd on a Mac)."""
    return text.replace("Ctrl+", "Cmd/Ctrl+")


def shortcuts_text(window) -> str:
    """The shortcuts page from the window's menus, and the sheets' tool keys."""
    from app.canvas import sheet_scene as ss
    from app.windows.tool_strip import clean, commands
    rows: dict[str, list[tuple[str, str]]] = {}
    # Qt's standard keys differ by system: said in words.
    standard = {"Undo": "Cmd/Ctrl+Z", "Redo": "Cmd+Shift+Z on a Mac, Ctrl+Y elsewhere",
                "Quit": "Cmd+Q on a Mac", "Delete Selected": "Delete or Backspace",
                "Help Here": "F1, or Cmd+? on a Mac"}
    for _cid, top, act in commands(window.menuBar()):
        key = act.shortcut().toString() or (act.text().split("\t")[1] if "\t" in act.text() else "")
        name = clean(act.text())
        name = "Undo" if name.startswith("Undo") else "Redo" if name.startswith("Redo") else name
        if key and top != "Draw":
            rows.setdefault(top, []).append((name, standard.get(name, _key(key))))
    names = {"wire": "Wire", "label": "Net Label", "port": "Sheet Port", "wire_type": "Wire Type…",
             "place": "Place Component", "knife": "Split Wires Along a Line", "segment": "Harness Segment",
             "breakout": "Breakout Point", "splice": "Place Splice on Segment",
             "accessory": "Place Accessory (Conduit, Tape, Clamp…)",
             "place_connector": "Place Connector / Device Reference"}

    def keys(table: dict) -> list[tuple[str, str]]:
        found: dict[str, list[str]] = {}
        for k, tool in table.items():
            found.setdefault(names[tool], []).append(k.name.removeprefix("Key_"))
        return [(tool, " or ".join(ks)) for tool, ks in found.items()]

    out = ["# Keyboard Shortcuts", "",
           "*Cmd/Ctrl* means **Cmd** on a Mac and **Ctrl** on Windows and Linux. "
           "The one-letter keys work while a sheet has the focus and no tool is on.", ""]
    out += ["## Logical sheets (tools)", "", "| Key | Tool |", "|---|---|"]
    out += [f"| {k} | {t} |" for t, k in keys(ss._TOOL_KEYS)]
    out += ["", "## Harness sheets (tools)", "", "| Key | Tool |", "|---|---|"]
    out += [f"| {k} | {t} |" for t, k in keys(ss._HARNESS_TOOL_KEYS)]
    out += ["", "## On any sheet", "", "| Key | What it does |", "|---|---|",
            "| Esc | Ends the tool that is on (back to Select) |",
            "| Delete or Backspace | Deletes what is selected from the sheet |",
            "| R | Rotates the selected items clockwise (a selected text markup: 90°) |",
            "| Y | Mirrors the selected items left / right |",
            "| X | Mirrors the selected items top / bottom (logical sheets) |",
            "| Arrow keys | Move the selection one grid step (logical sheets) |",
            "| Shift + click / Shift + drag | Adds items to the selection / selects with a box |",
            "| Shift while drawing a wire | A straight leg to a grid point |",
            "| Tab while drawing a wire | Switches between horizontal and vertical first |"]
    for top, items in rows.items():
        out += ["", f"## {top} menu", "", "| Key | Command |", "|---|---|"]
        out += [f"| {k} | {t} |" for t, k in items]
    return "\n".join(out).rstrip() + "\n"


def main() -> None:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    _app = QApplication.instance() or QApplication([])
    from app.windows.main_window import MainWindow
    win = MainWindow()
    GUIDE.mkdir(parents=True, exist_ok=True)
    (GUIDE / "glossary.md").write_text(glossary_text(), encoding="utf-8")
    (GUIDE / "shortcuts.md").write_text(shortcuts_text(win), encoding="utf-8")
    win.close()
    print(f"Wrote {GUIDE.relative_to(ROOT)}/glossary.md and shortcuts.md")


if __name__ == "__main__":
    main()
