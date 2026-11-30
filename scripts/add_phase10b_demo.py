# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Build Phase 10/testProject/Phase10bDemo.dhelms for the hand test of Claude
Code changing the project (design log §152): the same known project as the
10a demo — Phase 9's Phase145Demo, left unchanged — under its own name, so
the 10a test file stays as the tester left it. Refuses to overwrite.

    python scripts/add_phase10b_demo.py [source] [out]
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from add_phase10a_demo import DEFAULT_SOURCE, ROOT, main  # noqa: E402

DEFAULT_OUT = ROOT / "Phase 10" / "testProject" / "Phase10bDemo.dhelms"

if __name__ == "__main__":
    args = sys.argv[1:]
    main(Path(args[0]) if args else DEFAULT_SOURCE, Path(args[1]) if len(args) > 1 else DEFAULT_OUT,
         "Phase 10b AI Editing Demo")
