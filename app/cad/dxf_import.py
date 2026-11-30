# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — a DXF drawing as shapes for the symbol editor (Phase 11e
part 2b, design log §163): a manufacturer's 2D drawing as a starting point.
No Qt; reads with ezdxf.

    read(path) → DxfResult(shapes, skipped, size)

Read: LINE, LWPOLYLINE / POLYLINE (bulges as fine polylines), CIRCLE, ARC,
ELLIPSE and SPLINE (as polylines), TEXT / MTEXT, and blocks (INSERT, taken
apart). Not read — counted in `skipped`: hatches, dimensions, images and
anything else. The drawing is turned y-down (as on a sheet), in mm (inch
drawings are converted) and moved so it starts at (0, 0).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from app.models import symbol as sm

MAX_SHAPES = 5000
_INCH = 25.4


class DxfError(Exception):
    """The file cannot be read as a DXF drawing; the message says why."""


@dataclass
class DxfResult:
    shapes: list[dict] = field(default_factory=list)
    skipped: dict[str, int] = field(default_factory=dict)     # entity type → how many were left out
    size: tuple[float, float] = (0.0, 0.0)

    def skipped_text(self) -> str:
        words = {"HATCH": "hatches", "DIMENSION": "dimensions", "IMAGE": "pictures", "LEADER": "leaders"}
        return ", ".join(f"{n} {words.get(k, k.lower())}" for k, n in sorted(self.skipped.items()))


def _poly(points: list[tuple[float, float]], k: float, closed: bool = False) -> dict | None:
    flat: list[float] = []
    last = None
    for x, y in points:
        p = (round(x * k, 3), round(-y * k, 3))
        if p != last:
            flat += list(p)
            last = p
    if len(flat) < 4:
        return None
    if len(flat) == 4 and not closed:
        return {"t": "line", "p": flat}
    return {"t": "polyline", "p": flat, **({"closed": True} if closed and len(flat) >= 6 else {})}


def _entity_shapes(e, k: float, out: DxfResult, depth: int = 0) -> None:
    kind = e.dxftype()
    add = out.shapes.append
    try:
        if kind == "LINE":
            s = _poly([(e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y)], k)
            if s:
                add(s)
        elif kind == "CIRCLE":
            if e.dxf.radius > 0:
                add({"t": "circle", "p": [round(e.dxf.center.x * k, 3), round(-e.dxf.center.y * k, 3),
                                          round(e.dxf.radius * k, 3)]})
        elif kind == "ARC":
            # DXF: counter-clockwise from start to end, y up. Here: clockwise angles, y down.
            a0, a1 = (-float(e.dxf.end_angle)) % 360, (-float(e.dxf.start_angle)) % 360
            if e.dxf.radius > 0:
                add({"t": "arc", "p": [round(e.dxf.center.x * k, 3), round(-e.dxf.center.y * k, 3),
                                       round(e.dxf.radius * k, 3), round(a0, 3), round(a1, 3)]})
        elif kind in ("LWPOLYLINE", "POLYLINE", "ELLIPSE", "SPLINE"):
            from ezdxf import path as ezpath
            p = ezpath.make_path(e)
            pts = [(v.x, v.y) for v in p.flattening(0.05 / max(k, 1e-9))]
            closed = bool(getattr(e, "closed", False) or getattr(e, "is_closed", False))
            if closed and len(pts) > 2 and pts[0] == pts[-1]:
                pts = pts[:-1]
            s = _poly(pts, k, closed)
            if s:
                add(s)
        elif kind in ("TEXT", "MTEXT"):
            text = (e.plain_text() if kind == "MTEXT" else e.dxf.text) or ""
            text = " ".join(str(text).split())
            height = float(e.dxf.char_height if kind == "MTEXT" else e.dxf.height) * k
            at = e.dxf.insert
            if text and height > 0:
                add({"t": "text", "p": [round(at.x * k, 3), round(-at.y * k - height / 2, 3)], "s": text[:120],
                     "h": round(min(max(height, 0.5), 50), 2), "a": "left"})
        elif kind == "INSERT" and depth < 6:
            for sub in e.virtual_entities():
                _entity_shapes(sub, k, out, depth + 1)
        else:
            out.skipped[kind] = out.skipped.get(kind, 0) + 1
    except Exception:                       # an entity ezdxf cannot follow: left out, counted
        out.skipped[kind] = out.skipped.get(kind, 0) + 1


def read(path: str | Path) -> DxfResult:
    from ezdxf.filemanagement import readfile
    p = Path(path)
    if not p.is_file():
        raise DxfError(f"{p.name}: no such file.")
    try:
        doc = readfile(str(p))
    except Exception as exc:
        raise DxfError(f"{p.name} is not a DXF file Dendrite can read ({type(exc).__name__}).") from None
    k = _INCH if int(doc.header.get("$INSUNITS", 4) or 4) == 1 else 1.0
    out = DxfResult()
    for e in doc.modelspace():
        _entity_shapes(e, k, out)
        if len(out.shapes) > MAX_SHAPES:
            raise DxfError(f"{p.name} has more than {MAX_SHAPES} lines — too detailed for a symbol.")
    if not out.shapes:
        raise DxfError(f"{p.name} holds nothing Dendrite can draw (lines, arcs, circles, texts).")
    tidy = []
    for s in out.shapes:
        try:
            tidy.append(sm.clean({"shapes": [s]})["shapes"][0])
        except sm.SymbolError:
            out.skipped["(out of range)"] = out.skipped.get("(out of range)", 0) + 1
    left, top, right, bottom = sm.bounds({"shapes": tidy})
    out.shapes = [sm.moved(s, -left, -top) for s in tidy]
    out.size = (round(right - left, 2), round(bottom - top, 2))
    return out
