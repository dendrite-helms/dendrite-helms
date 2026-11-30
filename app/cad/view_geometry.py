# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — a view's flat geometry (Phase 11e, design log §163).

Qt-free and engine-free. A view is a list of polylines in mm, x to the right
and y **down** (as on a sheet), made by `step_reader` from one of six
directions. The user names it (Top, Pin side …), turns it in 90° steps and
mirrors it; the stored picture starts at (0, 0) and is `w` × `h` mm.

    transform(lines, turn, mirror)    mirrored first (left ↔ right), then turned
                                      clockwise `turn` × 90°
    picture(raw, turn, mirror)        the stored view: lines, size, the 3D
                                      direction it is seen from and its up
    attach_point(picture, cable_dir)  where a segment meets a top view: the
                                      middle of its cable-side edge, and the
                                      direction out of it
    encode / decode                   the stored form (zlib-packed JSON, 0.01 mm)
"""

from __future__ import annotations

import json
import math
import zlib
from dataclasses import dataclass, field

Vec3 = tuple[float, float, float]
Lines = list[list[float]]          # each polyline: [x0, y0, x1, y1, …]

# The views a part can have (§163), in the order the library lists them.
TOP, BOTTOM, PIN_SIDE, CABLE_SIDE, LEFT, RIGHT = "top", "bottom", "pin_side", "cable_side", "left", "right"
NAMES = {TOP: "Top", BOTTOM: "Bottom", PIN_SIDE: "Pin side", CABLE_SIDE: "Cable side",
         LEFT: "Side (left)", RIGHT: "Side (right)"}
ORDER = (TOP, PIN_SIDE, CABLE_SIDE, BOTTOM, LEFT, RIGHT)
MIN_LINE_MM = 0.1                  # shorter polylines are dropped (rounded edges as dots)

# The six directions a model is drawn from: key → (seen from, up on the picture).
DIRECTIONS: dict[str, tuple[Vec3, Vec3]] = {
    "+X": ((1.0, 0.0, 0.0), (0.0, 0.0, 1.0)),
    "-X": ((-1.0, 0.0, 0.0), (0.0, 0.0, 1.0)),
    "+Y": ((0.0, 1.0, 0.0), (0.0, 0.0, 1.0)),
    "-Y": ((0.0, -1.0, 0.0), (0.0, 0.0, 1.0)),
    "+Z": ((0.0, 0.0, 1.0), (0.0, 1.0, 0.0)),
    "-Z": ((0.0, 0.0, -1.0), (0.0, 1.0, 0.0)),
}
DIRECTION_KEYS = tuple(DIRECTIONS)


def cross(a: Vec3, b: Vec3) -> Vec3:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def dot(a: Vec3, b: Vec3) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def neg(a: Vec3) -> Vec3:
    return (-a[0], -a[1], -a[2])


def right_of(look: Vec3, up: Vec3) -> Vec3:
    """The 3D direction that is "right" on a picture seen from `look` with `up` up."""
    return cross(up, look)


@dataclass
class RawView:
    """One of the six drawings of a model, before it is named."""
    key: str                       # "+X" … "-Z"
    lines: Lines
    look: Vec3                     # the direction it is seen from (towards the viewer)
    up: Vec3                       # the 3D direction that is up on it


@dataclass
class Picture:
    """A named, stored view."""
    name: str
    lines: Lines
    w: float
    h: float
    look: Vec3
    up: Vec3                       # after turning (mirroring is not a camera: ignored here)
    attach: tuple[float, float, float, float] | None = None   # x, y, dx, dy (top views)
    source: str = ""               # the STEP file's name it came from
    extra: dict = field(default_factory=dict)


# ── Plane geometry ───────────────────────────────────────────────────────────

def _turn_point(x: float, y: float, turn: int) -> tuple[float, float]:
    for _ in range(turn % 4):
        x, y = -y, x               # clockwise on a sheet (y down)
    return x, y


def transform(lines: Lines, turn: int = 0, mirror: bool = False) -> Lines:
    out: Lines = []
    for line in lines:
        pts = []
        for i in range(0, len(line) - 1, 2):
            x, y = line[i], line[i + 1]
            if mirror:
                x = -x
            x, y = _turn_point(x, y, turn)
            pts += [x, y]
        out.append(pts)
    return out


def transform_vector(dx: float, dy: float, turn: int = 0, mirror: bool = False) -> tuple[float, float]:
    if mirror:
        dx = -dx
    return _turn_point(dx, dy, turn)


def bounds(lines: Lines) -> tuple[float, float, float, float]:
    """left, top, right, bottom (0, 0, 0, 0 for nothing)."""
    xs = [v for line in lines for v in line[0::2]]
    ys = [v for line in lines for v in line[1::2]]
    if not xs:
        return (0.0, 0.0, 0.0, 0.0)
    return (min(xs), min(ys), max(xs), max(ys))


def shifted(lines: Lines, dx: float, dy: float) -> Lines:
    return [[v + (dx if i % 2 == 0 else dy) for i, v in enumerate(line)] for line in lines]


def line_length(line: list[float]) -> float:
    return sum(math.hypot(line[i + 2] - line[i], line[i + 3] - line[i + 1]) for i in range(0, len(line) - 3, 2))


def cleaned(lines: Lines, min_mm: float = MIN_LINE_MM) -> Lines:
    """Without the polylines shorter than `min_mm` (rounded edges drawn as dots)."""
    return [line for line in lines if len(line) >= 4 and line_length(line) >= min_mm]


def screen_vector(v: Vec3, look: Vec3, up: Vec3) -> tuple[float, float]:
    """A 3D direction as it points on a picture seen from `look` (y down)."""
    return (dot(v, right_of(look, up)), -dot(v, up))


# ── The stored picture ──────────────────────────────────────────────────────

def picture(raw: RawView, name: str, turn: int = 0, mirror: bool = False, source: str = "") -> Picture:
    lines = transform(raw.lines, turn, mirror)
    left, top, right, bottom = bounds(lines)
    lines = shifted(lines, -left, -top)
    # The 3D direction now pointing up on the picture.
    up = raw.up
    for cand in (raw.up, neg(raw.up), right_of(raw.look, raw.up), neg(right_of(raw.look, raw.up))):
        sx, sy = screen_vector(cand, raw.look, raw.up)
        tx, ty = transform_vector(sx, sy, turn, False)
        if abs(tx) < 1e-6 and ty < -0.5:
            up = cand
            break
    return Picture(name, _rounded(lines), round(right - left, 3), round(bottom - top, 3), raw.look, up,
                   source=source)


def attach_point(pic: Picture, cable_dir: Vec3 | None, turn: int = 0, mirror: bool = False,
                 raw: RawView | None = None) -> tuple[float, float, float, float]:
    """
    Where a segment meets a top view (§163 point 4): the middle of the edge on
    the cable side — the side `cable_dir` (3D, out of the cable end) points to
    on the picture. Without one: the right edge.
    """
    dx, dy = 1.0, 0.0
    if cable_dir is not None and raw is not None:
        sx, sy = screen_vector(cable_dir, raw.look, raw.up)
        sx, sy = transform_vector(sx, sy, turn, mirror)
        if abs(sx) > 1e-6 or abs(sy) > 1e-6:
            if abs(sx) >= abs(sy):
                dx, dy = (1.0 if sx > 0 else -1.0), 0.0
            else:
                dx, dy = 0.0, (1.0 if sy > 0 else -1.0)
    x = pic.w if dx > 0 else 0.0 if dx < 0 else pic.w / 2
    y = pic.h if dy > 0 else 0.0 if dy < 0 else pic.h / 2
    return (round(x, 3), round(y, 3), dx, dy)


def _rounded(lines: Lines) -> Lines:
    return [[round(v, 2) for v in line] for line in lines]


def encode(lines: Lines) -> bytes:
    return zlib.compress(json.dumps(_rounded(lines), separators=(",", ":")).encode())


def decode(blob: bytes | None) -> Lines:
    if not blob:
        return []
    return json.loads(zlib.decompress(blob).decode())
