# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Makes the Mac app icon (resources/AppIcon.icns) from the logo's symbol,
resources/logo/dendrite-symbol.svg (design log §184; drawn by
scripts/make_logo.py): a harness bundle forking twice like a dendrite.

    venv/bin/python scripts/make_logo.py        (when the logo changed)
    venv/bin/python scripts/make_app_icon.py

Also writes resources/AppIcon.ico for the Windows build (§185, with Pillow).
Uses macOS's own `iconutil` to pack the sizes into the .icns file (skipped
elsewhere).
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "resources" / "AppIcon.icns"
ICO = ROOT / "resources" / "AppIcon.ico"
SYMBOL = ROOT / "resources" / "logo" / "dendrite-symbol.svg"

from PySide6.QtCore import QRectF, Qt  # noqa: E402
from PySide6.QtGui import QGuiApplication, QImage, QPainter  # noqa: E402
from PySide6.QtSvg import QSvgRenderer  # noqa: E402


def draw(size: int) -> QImage:
    """The symbol at size × size (its tile already sits on the Mac icon grid: 824 of 1024)."""
    img = QImage(size, size, QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    QSvgRenderer(str(SYMBOL)).render(p, QRectF(0, 0, size, size))
    p.end()
    return img


def write_ico() -> None:
    """The Windows icon: the symbol at 16 … 256 px in one .ico file."""
    from PIL import Image
    with tempfile.TemporaryDirectory() as tmp:
        big = Path(tmp) / "icon.png"
        draw(256).save(str(big))
        Image.open(big).save(ICO, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print(f"Wrote {ICO}")


def main() -> int:
    _app = QGuiApplication(sys.argv)
    write_ico()
    if shutil.which("iconutil") is None:
        print("iconutil not found (it comes with macOS): the .icns is not remade.", file=sys.stderr)
        return 0
    with tempfile.TemporaryDirectory() as tmp:
        iconset = Path(tmp) / "AppIcon.iconset"
        iconset.mkdir()
        for base in (16, 32, 128, 256, 512):
            draw(base).save(str(iconset / f"icon_{base}x{base}.png"))
            draw(base * 2).save(str(iconset / f"icon_{base}x{base}@2x.png"))
        OUT.parent.mkdir(exist_ok=True)
        subprocess.run(["iconutil", "-c", "icns", str(iconset), "-o", str(OUT)], check=True)
    print(f"Wrote {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
