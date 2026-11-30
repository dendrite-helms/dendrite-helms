# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Draws the Dendrite HELMS logo (design log §184) into resources/logo/:

    dendrite-symbol.svg / .png        the symbol on its navy tile (also the app icon)
    dendrite-symbol-mono.svg          one colour, navy, no tile (print, stamps)
    dendrite-symbol-mono-white.svg    one colour, white, no tile (on dark backgrounds)
    dendrite-logo.svg / -dark.svg     the symbol with "Dendrite" and "HELMS" (light / dark backgrounds)
    github-avatar.png                 500 × 500, the organisation picture
    github-social-preview.png         1280 × 640, the picture shown when the repository is linked

The symbol (L3) is drawn like the program's own line icons (the Device Tree,
the tool strip): a trunk rising from the bottom splits left and right at a
dot, each side splits again — an inner wire up (orange) and an outer wire to
the side (blue), each ending in an outlined connector. One ink colour for the
trunk and branches: white on the navy tile and on dark backgrounds, navy on
light ones (where the blue is a shade deeper, to stand out on white). The name
is set in Roboto (Apache 2.0) and turned into outlines, so the files look the
same on every computer.

    venv/bin/python scripts/make_logo.py

Then scripts/make_app_icon.py makes the app icon from dendrite-symbol.svg.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "resources" / "logo"

NAVY_A, NAVY_B = "#1f4e79", "#0e2a44"
WHITE, ORANGE = "#e8eef5", "#f2a541"
BLUE, BLUE_ON_LIGHT = "#5bc0eb", "#2a8bd0"
INK_LIGHT, SUB_LIGHT = "#0e2a44", "#5b6b7c"        # the name on light backgrounds
INK_DARK, SUB_DARK = "#e8eef5", "#9aa7b4"          # on dark backgrounds
FONT_FILES = ("/Library/Fonts/Roboto-Bold.ttf", "/Library/Fonts/Roboto-Medium.ttf")

# The mark on a 48-unit grid, as the tool strip's icons (stroke 3, round ends).
STROKE = 3.0
BASE, SPLIT = (24, 45), (24, 31)
LEFT, RIGHT = (14.5, 23), (33.5, 23)
ENDS = [(LEFT, (4, 13.5), "outer"), (LEFT, (16, 5), "inner"), (RIGHT, (32, 5), "inner"), (RIGHT, (44, 13.5), "outer")]
HALF_LEN, HALF_WIDTH = 3.5, 2.2                     # a connector: half its length along the wire, half its width


def mark(ink: str, inner: str | None = None, outer: str | None = None) -> str:
    """The mark (no tile) on the 48 grid; inner / outer colour those wires and connectors (default: ink)."""
    colour = {"inner": inner or ink, "outer": outer or ink}
    s = [f'<line x1="{BASE[0]}" y1="{BASE[1]}" x2="{SPLIT[0]}" y2="{SPLIT[1]}" stroke="{ink}"/>']
    for fork in (LEFT, RIGHT):
        s.append(f'<line x1="{SPLIT[0]}" y1="{SPLIT[1]}" x2="{fork[0]}" y2="{fork[1]}" stroke="{ink}"/>')
    for (fx, fy), (ex, ey), which in ENDS:
        c = colour[which]
        ang = math.atan2(ey - fy, ex - fx)
        bx, by = ex - math.cos(ang) * HALF_LEN, ey - math.sin(ang) * HALF_LEN     # the wire stops at its connector
        s.append(f'<line x1="{fx}" y1="{fy}" x2="{bx:.2f}" y2="{by:.2f}" stroke="{c}"/>')
        s.append(f'<rect x="{ex - HALF_LEN:g}" y="{ey - HALF_WIDTH:g}" width="{2 * HALF_LEN:g}" '
                 f'height="{2 * HALF_WIDTH:g}" rx="1" stroke="{c}" stroke-width="{STROKE * 0.8:g}" '
                 f'transform="rotate({math.degrees(ang):.1f} {ex} {ey})"/>')
    for x, y in (SPLIT, LEFT, RIGHT):
        s.append(f'<circle cx="{x}" cy="{y}" r="2.6" fill="{ink}" stroke="none"/>')
    return (f'<g stroke-width="{STROKE:g}" stroke-linecap="round" stroke-linejoin="round" fill="none">'
            + "".join(s) + "</g>")


def tile(gradient_id: str = "dhTile") -> str:
    """The navy tile on the Mac icon grid (824 of 1024, corner 185), on the 48 grid."""
    k = 48 / 1024
    return (f'<defs><linearGradient id="{gradient_id}" x1="0" y1="0" x2="1" y2="1">'
            f'<stop offset="0" stop-color="{NAVY_A}"/><stop offset="1" stop-color="{NAVY_B}"/></linearGradient></defs>'
            f'<rect x="{100 * k:.4f}" y="{100 * k:.4f}" width="{824 * k:.4f}" height="{824 * k:.4f}" '
            f'rx="{185 * k:.4f}" fill="url(#{gradient_id})"/>')


def symbol_svg() -> str:
    on_tile = mark(WHITE, ORANGE, BLUE)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48">{tile()}'
            f'<g transform="translate(24 24) scale(0.74) translate(-24 -24)">{on_tile}</g></svg>\n')


def mono_svg(colour: str) -> str:
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-1.5 -0.5 51 48">{mark(colour)}</svg>\n'


# ── The name as outlines ────────────────────────────────────────────────────

def _path_d(path) -> str:
    """A QPainterPath as SVG path data (Qt glyph outlines are move / line / cubic)."""
    from PySide6.QtGui import QPainterPath
    out, i, n = [], 0, path.elementCount()
    while i < n:
        e = path.elementAt(i)
        if e.type == QPainterPath.ElementType.MoveToElement:
            out.append(f"M{e.x:.2f} {e.y:.2f}")
        elif e.type == QPainterPath.ElementType.LineToElement:
            out.append(f"L{e.x:.2f} {e.y:.2f}")
        elif e.type == QPainterPath.ElementType.CurveToElement:
            c1, c2 = path.elementAt(i + 1), path.elementAt(i + 2)
            out.append(f"C{e.x:.2f} {e.y:.2f} {c1.x:.2f} {c1.y:.2f} {c2.x:.2f} {c2.y:.2f}")
            i += 2
        i += 1
    return "".join(out) + "Z"


def _text_path(text: str, family: str, style: str, px: float, x: float, y: float, spacing: float = 0.0):
    """The text's outlines at baseline (x, y); spacing in px between letters. Returns (d, width)."""
    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QFontDatabase, QFontMetricsF, QPainterPath
    font = QFontDatabase.font(family, style, 12)
    font.setPixelSize(int(px))
    fm = QFontMetricsF(font)
    path = QPainterPath()
    cx = x
    for ch in text:
        path.addText(QPointF(cx, y), font, ch)
        cx += fm.horizontalAdvance(ch) + spacing
    width = cx - x - spacing
    return _path_d(path), width


def logo_svg(ink: str, sub: str, blue: str) -> str:
    """The mark (no tile, in the name's colour) with "Dendrite" and, beneath it, "HELMS" in spaced capitals."""
    name, w1 = _text_path("Dendrite", "Roboto", "Bold", 300, 1000, 560)
    helms, w2 = _text_path("HELMS", "Roboto", "Medium", 118, 1012, 760, spacing=52)
    width = 1000 + max(w1, w2) + 60
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="60 90 {width - 60:.0f} 844">'
            f'<g transform="translate(100 100) scale({824 / 48:.4f})">{mark(ink, ORANGE, blue)}</g>'
            f'<path d="{name}" fill="{ink}"/><path d="{helms}" fill="{sub}"/></svg>\n')


# ── Pictures ────────────────────────────────────────────────────────────────

def _render(svg_text: str, w: int, h: int, background: str | None = None):
    from PySide6.QtCore import QByteArray, QRectF, Qt
    from PySide6.QtGui import QColor, QImage, QPainter
    from PySide6.QtSvg import QSvgRenderer
    img = QImage(w, h, QImage.Format.Format_ARGB32)
    img.fill(QColor(background) if background else QColor(Qt.GlobalColor.transparent))
    r = QSvgRenderer(QByteArray(svg_text.encode()))
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    r.setAspectRatioMode(Qt.AspectRatioMode.KeepAspectRatio)
    r.render(p, QRectF(0, 0, w, h))
    p.end()
    return img


def social_preview(logo_dark: str):
    """1280 × 640: the logo on the navy tile's gradient, with what the program is for."""
    from PySide6.QtCore import QByteArray, QPointF, QRectF, Qt
    from PySide6.QtGui import QColor, QFontDatabase, QImage, QLinearGradient, QPainter
    from PySide6.QtSvg import QSvgRenderer
    img = QImage(1280, 640, QImage.Format.Format_ARGB32)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    grad = QLinearGradient(QPointF(0, 0), QPointF(1280, 640))
    grad.setColorAt(0, QColor("#0d1621"))          # darker than the tile, so the tile stands out
    grad.setColorAt(1, QColor("#05090e"))
    p.fillRect(QRectF(0, 0, 1280, 640), grad)
    r = QSvgRenderer(QByteArray(logo_dark.encode()))
    vb = r.viewBoxF()
    h = 250.0
    w = vb.width() * h / vb.height()
    r.render(p, QRectF((1280 - w) / 2, 150, w, h))
    font = QFontDatabase.font("Roboto", "Medium", 12)
    font.setPixelSize(34)
    p.setFont(font)
    p.setPen(QColor(SUB_DARK))
    p.drawText(QRectF(0, 450, 1280, 50), Qt.AlignmentFlag.AlignCenter,
               "Wire harness design — from the schematic to the manufacturing documents")
    p.end()
    return img


def main() -> int:
    from PySide6.QtGui import QFontDatabase, QGuiApplication
    _app = QGuiApplication.instance() or QGuiApplication(sys.argv)
    for f in FONT_FILES:
        if Path(f).exists():
            QFontDatabase.addApplicationFont(f)
    if "Roboto" not in QFontDatabase.families() or "Bold" not in QFontDatabase.styles("Roboto"):
        print("Roboto (Bold, Medium) is needed for the name: https://fonts.google.com/specimen/Roboto", file=sys.stderr)
        return 1
    OUT.mkdir(parents=True, exist_ok=True)
    files = {
        "dendrite-symbol.svg": symbol_svg(),
        "dendrite-symbol-mono.svg": mono_svg(INK_LIGHT),
        "dendrite-symbol-mono-white.svg": mono_svg("#ffffff"),
        "dendrite-logo.svg": logo_svg(INK_LIGHT, SUB_LIGHT, BLUE_ON_LIGHT),
        "dendrite-logo-dark.svg": logo_svg(INK_DARK, SUB_DARK, BLUE),
    }
    for name, text in files.items():
        (OUT / name).write_text(text, encoding="utf-8")
    _render(files["dendrite-symbol.svg"], 1024, 1024).save(str(OUT / "dendrite-symbol.png"))
    _render(files["dendrite-symbol.svg"], 500, 500).save(str(OUT / "github-avatar.png"))
    social_preview(files["dendrite-logo-dark.svg"]).save(str(OUT / "github-social-preview.png"))
    print(f"Wrote {len(files) + 3} files to {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
