# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — recently opened projects (a user preference, newest first).

Kept in the app's preferences (app_settings), so tests keep theirs in a
temporary folder. Files that no longer exist stay listed (a drive may be
unplugged) until removed from the list; callers check exists().
"""

from __future__ import annotations

from pathlib import Path

from app.utils.settings import app_settings

MAX_RECENT = 10
_SECTION = "RecentProjects"


def recent_projects() -> list[Path]:
    raw = app_settings(_SECTION).value("paths", [])
    if isinstance(raw, str):          # QSettings returns a lone entry as a string
        raw = [raw]
    if not isinstance(raw, (list, tuple)):
        return []
    return [Path(str(p)) for p in raw if p]


def _store(paths: list[Path]) -> None:
    app_settings(_SECTION).setValue("paths", [str(p) for p in paths[:MAX_RECENT]])


def add_recent(path: Path) -> None:
    path = Path(path).resolve()
    _store([path] + [p for p in recent_projects() if p != path])


def remove_recent(path: Path) -> None:
    _store([p for p in recent_projects() if p != Path(path)])


def show_at_startup() -> bool:
    return bool(app_settings(_SECTION).value("show_at_startup", True, type=bool))


def set_show_at_startup(on: bool) -> None:
    app_settings(_SECTION).setValue("show_at_startup", on)
