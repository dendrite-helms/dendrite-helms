# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — running from the source folder or as the installed Mac app.

From the source folder, Dendrite is `python app/main.py`; the helper programs
it starts (the STEP reader, Open Project in New Window) are that Python again.
Installed (Dendrite HELMS.app, built by scripts/build_mac_app.sh), there is
no separate Python: the app starts itself again, with a word saying which
helper it should be (`--step-worker`).
"""

from __future__ import annotations

import sys
from pathlib import Path

MAIN_PY = Path(__file__).resolve().parents[1] / "main.py"
STEP_WORKER_FLAG = "--step-worker"


def is_installed() -> bool:
    """True inside the built app (PyInstaller sets sys.frozen)."""
    return bool(getattr(sys, "frozen", False))


def program_command(*args: str) -> list[str]:
    """The command that starts Dendrite itself again with these arguments."""
    if is_installed():
        return [sys.executable, *args]
    return [sys.executable, str(MAIN_PY), *args]


def step_worker_command(*args: str) -> list[str]:
    """The command for the STEP reader in a process of its own."""
    if is_installed():
        return [sys.executable, STEP_WORKER_FLAG, *args]
    return [sys.executable, "-m", "app.cad.step_worker", *args]


def save_folder() -> Path:
    """Where a save box starts when nothing better is known: not inside the app itself."""
    if is_installed():
        docs = Path.home() / "Documents"
        return docs if docs.is_dir() else Path.home()
    return Path(__file__).resolve().parents[2] / "seeds"
