# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Build Phase 11/testProject/Phase11c3Demo.dhelms for the hand test of the
release outputs (design log §162 point 8, part 3): the project of
scripts/add_phase11c2_demo.py (built afresh — the earlier demos are left as
they are), named "Phase 11c Release Demo".

As in the earlier demos "Power & Signals" is released as A, "Lighting" is
released as A and changed since, every other sheet is a draft; no project
version has been released yet, and "Write a PDF when releasing a single
sheet" is off.

Refuses to overwrite.

    python scripts/add_phase11c3_demo.py [source] [out]
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import add_phase11c2_demo  # noqa: E402
from add_phase10a_demo import DEFAULT_SOURCE, ROOT  # noqa: E402

DEFAULT_OUT = ROOT / "Phase 11" / "testProject" / "Phase11c3Demo.dhelms"


def main(source: Path, out: Path) -> None:
    add_phase11c2_demo.main(source, out)            # refuses when `out` exists

    from app.database import project_versions as pv
    from app.database import revisions
    from app.database.connection import db
    from app.models.project import project

    project.open_project(out)
    project.name = "Phase 11c Release Demo"
    project.save_project()
    states = [revisions.status(s["id"]) for s in project.get_sheets()]
    harnesses = len(db.fetchall("SELECT id FROM harnesses"))
    with_sheet = len(db.fetchall("SELECT id FROM sheets WHERE sheet_type = 'harness' AND harness_id IS NOT NULL"))
    print(f"{out.name}: {len(states)} sheets — {sum(1 for s in states if not s.released)} drafts, "
          f"{sum(1 for s in states if s.changed)} changed, "
          f"{sum(1 for s in states if s.released and not s.changed)} released; "
          f"{harnesses} harnesses, {with_sheet} with a harness sheet; next version {pv.propose()[0]}")
    project.close_project(save=False)
    for bak in out.parent.glob(f"{out.name}.v*.bak"):
        bak.unlink()


if __name__ == "__main__":
    args = sys.argv[1:]
    main(Path(args[0]) if args else DEFAULT_SOURCE, Path(args[1]) if len(args) > 1 else DEFAULT_OUT)
