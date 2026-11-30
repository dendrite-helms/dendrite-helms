# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Build Phase 11/testProject/Phase11bDemo.dhelms for the hand test of
revisions (design log §160): the known project of the Phase 10 demos —
Phase 9's Phase145Demo, left unchanged — under its own name. None of its
sheets has been released, so all are drafts ("–"). Refuses to overwrite.

    python scripts/add_phase11b_demo.py [source] [out]
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from add_phase10a_demo import DEFAULT_SOURCE, ROOT, main  # noqa: E402

DEFAULT_OUT = ROOT / "Phase 11" / "testProject" / "Phase11bDemo.dhelms"

if __name__ == "__main__":
    args = sys.argv[1:]
    main(Path(args[0]) if args else DEFAULT_SOURCE, Path(args[1]) if len(args) > 1 else DEFAULT_OUT,
         "Phase 11b Revisions Demo")
