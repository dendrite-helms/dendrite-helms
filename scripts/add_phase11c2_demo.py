# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Build Phase 11/testProject/Phase11c2Demo.dhelms for the hand test of the
drawing package and publications (design log §162, part 2): the project of
scripts/add_phase11c_demo.py (built afresh — Phase11cDemo is left as it is),
named "Phase 11c Package Demo", with one saved publication:

* "Service manual – lighting": a package of "Power & Signals", "Lighting" and
  "Lighting Harness" with a cover, a sheet index and the Lighting Harness BOM.

Refuses to overwrite.

    python scripts/add_phase11c2_demo.py [source] [out]
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import add_phase11c_demo  # noqa: E402
from add_phase10a_demo import DEFAULT_SOURCE, ROOT  # noqa: E402

DEFAULT_OUT = ROOT / "Phase 11" / "testProject" / "Phase11c2Demo.dhelms"


def main(source: Path, out: Path) -> None:
    add_phase11c_demo.main(source, out)             # refuses when `out` exists

    from app.database.connection import db
    from app.exports import publications as pubs
    from app.exports import sheet_pages as sp
    from app.models.project import project

    project.open_project(out)
    project.name = "Phase 11c Package Demo"
    by_name = {s["name"]: s["id"] for s in project.get_sheets()}
    harness = db.fetchone("SELECT id FROM harnesses WHERE name = 'Lighting Harness'")
    pubs.save(pubs.Publication(
        name="Service manual – lighting", what=pubs.PACKAGE,
        sheets=[[by_name[n], sp.SIZE] for n in ("Power & Signals", "Lighting", "Lighting Harness")],
        report_harnesses=[harness["id"]] if harness else [], workbooks=["BOM"], infrastructure=False))
    project.save_project()
    names = [p.name for p in pubs.all_publications()]
    project.close_project(save=False)
    for bak in out.parent.glob(f"{out.name}.v*.bak"):
        bak.unlink()
    print(f"Publications in {out.name}: {names}")


if __name__ == "__main__":
    args = sys.argv[1:]
    main(Path(args[0]) if args else DEFAULT_SOURCE, Path(args[1]) if len(args) > 1 else DEFAULT_OUT)
