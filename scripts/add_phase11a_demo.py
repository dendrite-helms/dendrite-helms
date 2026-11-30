# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Build Phase 11/testProject/Phase11aDemo.dhelms for the hand test of the
title block (design log §159): the known project of the Phase 10 demos —
Phase 9's Phase145Demo, left unchanged — under its own name. Its sheets were
made before title blocks, so they show none until it is switched on; two of
them are empty portrait sheets ("Architecture", "Sheet 11") for Make
Landscape. Refuses to overwrite.

    python scripts/add_phase11a_demo.py [source] [out]
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from add_phase10a_demo import DEFAULT_SOURCE, ROOT, main  # noqa: E402

DEFAULT_OUT = ROOT / "Phase 11" / "testProject" / "Phase11aDemo.dhelms"

if __name__ == "__main__":
    args = sys.argv[1:]
    main(Path(args[0]) if args else DEFAULT_SOURCE, Path(args[1]) if len(args) > 1 else DEFAULT_OUT,
         "Phase 11a Title Block Demo")
