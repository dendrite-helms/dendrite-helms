# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — turns a STEP file into six flat views and a 3D display model,
in a process of its own (Phase 11e, design log §163).

    python -m app.cad.step_worker <model.stp> <result.json>

Prints "progress <done> <of> <what>" lines while it works and writes:

    {"file": "c-dt04-4p-a-3d.stp", "size": [w, d, h],
     "views": {"+X": {"lines": [[x, y, …], …], "look": [...], "up": [...]}, …},
     "mesh": {"vertices": "<base64 float32>", "triangles": "<base64 uint32>"}}

or {"error": "…"} when the file cannot be read. `run(path)` is the same
inside this process (tests, and Claude Code's import when the result is
already known).
"""

from __future__ import annotations

import base64
import json
import sys
from array import array
from collections.abc import Callable
from pathlib import Path

from app.cad.view_geometry import DIRECTION_KEYS


def run(path: str | Path, progress: Callable[[int, int, str], None] | None = None) -> dict:
    from app.cad import step_reader as sr
    p = Path(path)
    steps = len(DIRECTION_KEYS) + 2

    def say(done: int, what: str) -> None:
        if progress is not None:
            progress(done, steps, what)

    try:
        say(0, "Reading the model")
        shape = sr.read(p)
        out: dict = {"file": p.name, "size": [round(v, 3) for v in sr.size(shape)], "views": {}}
        for i, key in enumerate(DIRECTION_KEYS, 1):
            say(i, f"Drawing view {i} of {len(DIRECTION_KEYS)}")
            raw = sr.raw_view(shape, key)
            out["views"][key] = {"lines": [[round(v, 3) for v in line] for line in raw.lines],
                                 "look": list(raw.look), "up": list(raw.up)}
        say(steps - 1, "Making the 3D model")
        verts, tris = sr.mesh(shape)
        out["mesh"] = {"vertices": base64.b64encode(array("f", verts).tobytes()).decode(),
                       "triangles": base64.b64encode(array("I", tris).tobytes()).decode()}
        say(steps, "Done")
        return out
    except sr.StepError as exc:
        return {"error": str(exc)}
    except Exception as exc:                     # the engine's own faults: said, not raised
        return {"error": f"{p.name}: the model could not be read ({type(exc).__name__}: {exc})."}


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print("usage: python -m app.cad.step_worker <model.stp> <result.json>", file=sys.stderr)
        return 2

    def progress(done: int, of: int, what: str) -> None:
        print(f"progress {done} {of} {what}", flush=True)

    result = run(argv[1], progress)
    Path(argv[2]).write_text(json.dumps(result, separators=(",", ":")))
    return 1 if "error" in result else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
