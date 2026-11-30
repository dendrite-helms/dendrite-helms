# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — running the STEP worker and remembering its results
(Phase 11e, design log §163). No Qt here.

The worker runs as its own process (`python -m app.cad.step_worker`), so a
model the engine cannot cope with never takes Dendrite down. Its result is
kept in a cache folder by the file's contents, so the same file is drawn
once: Claude Code looks at the six pictures first and imports them after.

    command(path, out)       the worker's command line and working folder
    cached(path)             a result made before for this file, or None
    remember(path, result)   keep a result
    run(path, timeout)       run the worker and wait (Claude Code; tests)
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent      # the folder holding the app package
CACHE = Path(tempfile.gettempdir()) / "dendrite_step_cache"
TIMEOUT_S = 300.0
STEP_SUFFIXES = (".stp", ".step", ".STP", ".STEP")


class StepRunError(Exception):
    """The worker could not make the views; the message says why."""


def command(path: str | Path, out: str | Path) -> tuple[list[str], Path]:
    from app.utils.installed import step_worker_command
    return step_worker_command(str(path), str(out)), ROOT


def _key(path: Path) -> str:
    h = hashlib.sha1()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def cached(path: str | Path) -> dict | None:
    p = Path(path)
    if not p.is_file():
        return None
    hit = CACHE / f"{_key(p)}.json"
    if not hit.is_file():
        return None
    try:
        result = json.loads(hit.read_text())
    except (OSError, ValueError):
        return None
    result["file"] = p.name
    return result


def remember(path: str | Path, result: dict) -> None:
    if result.get("error"):
        return
    p = Path(path)
    try:
        CACHE.mkdir(parents=True, exist_ok=True)
        (CACHE / f"{_key(p)}.json").write_text(json.dumps(result, separators=(",", ":")))
    except OSError:
        pass                                  # only a cache


def run(path: str | Path, timeout: float = TIMEOUT_S) -> dict:
    """The worker's result for a STEP file (from the cache when made before). Raises StepRunError."""
    p = Path(path).expanduser()
    if not p.is_file():
        raise StepRunError(f"No file {p}.")
    hit = cached(p)
    if hit is not None:
        return hit
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "result.json"
        cmd, cwd = command(p, out)
        try:
            subprocess.run(cmd, cwd=str(cwd), capture_output=True, timeout=timeout, check=False)
        except subprocess.TimeoutExpired:
            raise StepRunError(f"{p.name}: drawing the views took longer than {timeout:g} s.") from None
        if not out.is_file():
            raise StepRunError(f"{p.name}: the model could not be read.")
        result = json.loads(out.read_text())
    if result.get("error"):
        raise StepRunError(str(result["error"]))
    remember(p, result)
    return result
