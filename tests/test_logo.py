# SPDX-License-Identifier: AGPL-3.0-or-later
"""
§184 — the logo: every file scripts/make_logo.py writes is there and readable,
the name is outlines (no font needed to show it), the README shows it, and the
app icon is made from the symbol.
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from PySide6.QtGui import QImage
from PySide6.QtSvg import QSvgRenderer

from test_device_parts import qapp  # noqa: F401  (fixture)

LOGO = Path(__file__).resolve().parent.parent / "resources" / "logo"


def test_the_logo_files(qapp):
    for name in ("dendrite-symbol.svg", "dendrite-symbol-mono.svg", "dendrite-symbol-mono-white.svg",
                 "dendrite-logo.svg", "dendrite-logo-dark.svg"):
        text = (LOGO / name).read_text(encoding="utf-8")
        assert QSvgRenderer(str(LOGO / name)).isValid(), name
        assert "<text" not in text and "font-family" not in text, f"{name}: the name is outlines, not a font"
    for name, size in (("dendrite-symbol.png", (1024, 1024)), ("github-avatar.png", (500, 500)),
                       ("github-social-preview.png", (1280, 640))):
        img = QImage(str(LOGO / name))
        assert (img.width(), img.height()) == size, name


def test_the_readme_and_the_app_icon_use_it():
    root = LOGO.parent.parent
    readme = (root / "README.md").read_text(encoding="utf-8")
    assert "resources/logo/dendrite-logo.svg" in readme and "resources/logo/dendrite-logo-dark.svg" in readme
    assert "dendrite-symbol.svg" in (root / "scripts" / "make_app_icon.py").read_text(encoding="utf-8")
