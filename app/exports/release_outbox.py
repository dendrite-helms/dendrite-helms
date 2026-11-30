# SPDX-License-Identifier: AGPL-3.0-or-later
"""
What a release has written, waiting for Save (Phase 11c part 3, design log
§162 point 8, "When the record is written").

A release's PDFs are drawn at the moment of release — the sheet as released —
into a temporary folder, and moved to "Exports/Released" next to the project
when the project is **saved**. Closing without saving discards them with the
release; a release undone before the save is not written either (its entry
is dropped when its release is no longer in the project).

One outbox for the open project. Qt-free.
"""

from __future__ import annotations

import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path

SHEET, VERSION = "sheet", "version"
RELEASED = "Released"


@dataclass
class Pending:
    kind: str               # SHEET: a released sheet's PDF | VERSION: a project version's folder
    ident: int              # the release's / the version's row
    text: str               # its revision / version
    path: Path              # the file or folder, in the temporary folder
    files: int = 1          # how many files it holds

    @property
    def name(self) -> str:
        return self.path.name


def released_folder() -> Path:
    """Exports/Released next to the project."""
    from app.exports import run
    return run.default_folder() / RELEASED


class Outbox:
    def __init__(self) -> None:
        self._items: list[Pending] = []
        self._dir: Path | None = None
        self._count = 0

    # ── Filling ──────────────────────────────────────────────────────────────

    def place(self, name: str) -> Path:
        """Where to write a file or folder of this name for now (a folder of its own, so names never clash)."""
        if self._dir is None or not self._dir.exists():
            self._dir = Path(tempfile.mkdtemp(prefix="dhelms-released-"))
        self._count += 1
        slot = self._dir / f"{self._count:04d}"
        slot.mkdir(parents=True, exist_ok=True)
        return slot / name

    def add(self, kind: str, ident: int, text: str, path: Path) -> Pending:
        """Keep what was written at `path` (from place()) until the project is saved."""
        self._items = [p for p in self._items if not (p.kind == kind and p.name == path.name and self._drop(p))]
        files = sum(1 for f in path.rglob("*") if f.is_file()) if path.is_dir() else 1
        item = Pending(kind, ident, text, path, files)
        self._items.append(item)
        return item

    # ── Looking ──────────────────────────────────────────────────────────────

    @staticmethod
    def _valid(item: Pending) -> bool:
        from app.database import project_versions, revisions
        from app.database.connection import db
        if not db.is_open or not item.path.exists():
            return False
        if item.kind == SHEET:
            return revisions.exists(item.ident, item.text)
        return project_versions.exists(item.ident, item.text)

    @staticmethod
    def _drop(item: Pending) -> bool:
        shutil.rmtree(item.path.parent, ignore_errors=True)
        return True

    def prune(self) -> None:
        """Forget what belongs to a release that is no longer in the project (undone)."""
        keep = []
        for item in self._items:
            if self._valid(item):
                keep.append(item)
            else:
                self._drop(item)
        self._items = keep

    def pending(self) -> list[Pending]:
        """What a save would write now."""
        return [p for p in self._items if self._valid(p)]

    # ── Emptying ─────────────────────────────────────────────────────────────

    def deliver(self) -> tuple[list[Path], list[str]]:
        """
        The project is saved: move everything to Exports/Released (replacing
        what is there under the same name). What belongs to an undone release
        stays here — a redo brings the release back — until the next release
        starts (prune). Returns (what was written, what could not be — kept
        for the next save).
        """
        written: list[Path] = []
        errors: list[str] = []
        keep: list[Pending] = []
        folder = released_folder()
        for item in self._items:
            if not self._valid(item):
                if item.path.exists():          # its release is undone: kept, in case it is redone
                    keep.append(item)
                continue
            target = folder / item.name
            try:
                folder.mkdir(parents=True, exist_ok=True)
                if target.is_dir():
                    shutil.rmtree(target)
                elif target.exists():
                    target.unlink()
                shutil.move(str(item.path), str(target))
            except OSError as exc:
                errors.append(f"{item.name}: {exc}")
                keep.append(item)
                continue
            self._drop(item)
            written.append(target)
        self._items = keep
        return written, errors

    def clear(self) -> None:
        """The project is closed: nothing waits any more."""
        self._items = []
        if self._dir is not None:
            shutil.rmtree(self._dir, ignore_errors=True)
        self._dir = None


outbox = Outbox()
