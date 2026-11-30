# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Build Phase 11/testProject/Phase11d1Demo.dhelms for the hand test of company
frames (design log §164, Phase 11d part 1): the project of
scripts/add_phase11e2_demo.py (built afresh — the earlier demos are left as
they are), named "Phase 11d Company Frame Demo".

Added: the company frame "ACME" — the standard title block as a drawing with
a line "ACME GmbH · Harness Engineering" above it, and a border for A3 with
10 × 6 zones (Dendrite's own has 8 × 6) — not yet used: the project still
shows the standard title block, so the hand test switches it on.

Refuses to overwrite.

    python scripts/add_phase11d1_demo.py [source] [out] [step file]
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import add_phase11e1_demo  # noqa: E402
import add_phase11e2_demo  # noqa: E402
from add_phase10a_demo import DEFAULT_SOURCE, ROOT  # noqa: E402

DEFAULT_OUT = ROOT / "Phase 11" / "testProject" / "Phase11d1Demo.dhelms"


def main(source: Path, out: Path, step: Path) -> None:
    add_phase11e2_demo.main(source, out, step)        # refuses when `out` exists

    from app.database import company_frames as cf
    from app.models import symbol as sm
    from app.models.project import project

    project.open_project(out)
    project.name = "Phase 11d Company Frame Demo"
    block = cf.standard_block()
    block = sm.shifted(block, 0, 8)
    block["shapes"] += [{"t": "rect", "p": [0, 0, 180, 8], "w": 0.35, "fill": "body"},
                        {"t": "text", "p": [90, 4], "s": "ACME GmbH · Harness Engineering", "h": 3.2, "a": "center"}]
    frame = cf.create("ACME", block)
    w, h = cf.PAPERS["A3"]
    # Dendrite's A3 border redrawn with 10 columns: the hand test checks the port references follow.
    border = cf.standard_border(w, h, columns=10)
    cf.set_border(frame.id, w, h, border, 10, 6, cf.standard_zones(w, h)[2])
    project.save_project()
    stored = cf.get(frame.id)
    assert stored is not None
    print(f"{out.name}: company frame ACME (title block {cf.block_size(stored)}, A3 border 10 × 6 zones) "
          f"— not in use yet")
    project.close_project(save=False)
    for bak in out.parent.glob(f"{out.name}.v*.bak"):
        bak.unlink()


if __name__ == "__main__":
    args = sys.argv[1:]
    main(Path(args[0]) if args else DEFAULT_SOURCE, Path(args[1]) if len(args) > 1 else DEFAULT_OUT,
         Path(args[2]) if len(args) > 2 else add_phase11e1_demo.DEFAULT_STEP)
