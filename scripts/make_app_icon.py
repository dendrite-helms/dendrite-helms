# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Draws the Mac app icon (resources/AppIcon.icns): a harness branching like a
dendrite — one trunk splitting into branches, each ending in a connector.

    venv/bin/python scripts/make_app_icon.py

Uses macOS's own `iconutil` to pack the sizes into the .icns file.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "resources" / "AppIcon.icns"

from PySide6.QtCore import QPointF, QRectF, Qt  # noqa: E402
from PySide6.QtGui import (  # noqa: E402
    QColor, QGuiApplication, QImage, QLinearGradient, QPainter, QPainterPath, QPen,
)


def draw(size: int) -> QImage:
    img = QImage(size, size, QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.transparent)
    s = size / 1024.0
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(s, s)

    # The rounded square of a Mac icon (824 of 1024, centred).
    tile = QRectF(100, 100, 824, 824)
    grad = QLinearGradient(tile.topLeft(), tile.bottomRight())
    grad.setColorAt(0.0, QColor("#1f4e79"))
    grad.setColorAt(1.0, QColor("#0e2a44"))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(grad)
    p.drawRoundedRect(tile, 185, 185)

    # The trunk enters from the lower left and splits.
    trunk = QPointF(250, 760)
    split = QPointF(470, 560)
    ends = [QPointF(760, 300), QPointF(790, 520), QPointF(700, 740), QPointF(520, 280)]
    wire = QPen(QColor("#e8eef5"), 30, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                Qt.PenJoinStyle.RoundJoin)
    p.setPen(wire)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawLine(trunk, split)
    for end in ends:
        path = QPainterPath(split)
        mid = QPointF((split.x() + end.x()) / 2, split.y())
        path.quadTo(mid, end)
        p.drawPath(path)

    # Connectors: a small housing at each branch end, a splice dot at the split.
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#f2a541"))
    for end in ends:
        p.drawRoundedRect(QRectF(end.x() - 42, end.y() - 42, 84, 84), 16, 16)
    p.setBrush(QColor("#e8eef5"))
    p.drawEllipse(split, 34, 34)
    p.drawEllipse(trunk, 26, 26)
    p.end()
    return img


def main() -> int:
    if shutil.which("iconutil") is None:
        print("iconutil not found (it comes with macOS).", file=sys.stderr)
        return 1
    _app = QGuiApplication(sys.argv)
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
