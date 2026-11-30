# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — a drawn symbol (Phase 11e part 2, design log §163).

Pure data, no Qt and no database. A symbol is drawn in mm, x to the right
and y down:

    shapes   lines, polylines, rectangles, circles, arcs and texts
                 {"t": "line", "p": [x1, y1, x2, y2]}
                 {"t": "polyline", "p": [x, y, …], "closed": false}
                 {"t": "rect", "p": [x, y, w, h]}
                 {"t": "circle", "p": [cx, cy, r]}
                 {"t": "arc", "p": [cx, cy, r, a0, a1]}     degrees clockwise from +x, drawn a0 → a1
                 {"t": "text", "p": [x, y], "s": "M", "h": 2.5, "a": "left" | "center" | "right"}
             each may have "w" (line width mm), "c" (a fixed colour "#RRGGBB";
             none = the standard symbol colour) and, when closed, "fill":
             "" | "body" (the symbol fill) | "solid" (its line colour).
             A text's "s" may hold fields — {DESIGNATION}, {PART_NUMBER},
             {COMPONENT}, {MANUFACTURER} or {attribute name} — filled on the sheet.
             In a company frame (§164) the fields are the title block's
             ({PROJECT}, {TITLE}, {REVISION} …); a text may have "mw", the
             width it must fit, and a rect "logo": true (the logo's place).
    pins     {"name": "30", "x": …, "y": …, "dir": "up" | "down" | "left" | "right", "show": true}
             where wires attach; dir is the way the wire leaves
    spots    {"slot": "X1", "x": …, "y": …, "facing": "right" | …}
             where a built-in connector sits (its spine's middle) and faces

    check(symbol, pins, slots, pin_map)   what a part still misses on it
    resolved(symbol, pins, pin_map)       the symbol as a placement draws it
    allowed_scales(symbol, grid)          the sizes that keep every pin on the grid
"""

from __future__ import annotations

import copy
import math
import re

DIRS = ("up", "down", "left", "right")
DIR_VECTORS = {"up": (0.0, -1.0), "down": (0.0, 1.0), "left": (-1.0, 0.0), "right": (1.0, 0.0)}
SHAPES = ("line", "polyline", "rect", "circle", "arc", "text")
FILLS = ("", "body", "solid")
ALIGNS = ("left", "center", "right")
FIELDS = {"DESIGNATION": "Designation", "PART_NUMBER": "Part number", "COMPONENT": "Component name",
          "MANUFACTURER": "Manufacturer", "VALUE": "Value", "RATING": "Rating"}
DEFAULT_WIDTH_MM = 0.25
DEFAULT_TEXT_MM = 2.5
SCALES = (0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 2.0, 2.5, 3.0, 4.0)
_FIELD = re.compile(r"\{([^{}]+)\}")
_COLOUR = re.compile(r"^#[0-9A-Fa-f]{6}$")


class SymbolError(Exception):
    """The symbol's data is not right; the message says what."""


def empty() -> dict:
    return {"shapes": [], "pins": [], "spots": []}


def _num(v, what: str) -> float:
    try:
        f = float(v)
    except (TypeError, ValueError):
        raise SymbolError(f"{what}: a number is needed, not {v!r}.") from None
    if math.isnan(f) or math.isinf(f) or abs(f) > 20000:      # a border can be a 20 m harness table
        raise SymbolError(f"{what}: {v!r} is out of range (a symbol is drawn in mm).")
    return round(f, 3)


def clean(data) -> dict:
    """The symbol's data checked and tidied (a new dict). Raises SymbolError."""
    if not isinstance(data, dict):
        raise SymbolError("A symbol is {shapes: […], pins: […], spots: […]}.")
    out = empty()
    for i, s in enumerate(data.get("shapes") or [], 1):
        if not isinstance(s, dict) or s.get("t") not in SHAPES:
            raise SymbolError(f"Shape {i}: its type \"t\" is one of {', '.join(SHAPES)}.")
        t = s["t"]
        p = s.get("p")
        need = {"line": 4, "rect": 4, "circle": 3, "arc": 5, "text": 2}.get(t)
        if not isinstance(p, (list, tuple)) or (need is not None and len(p) != need) \
                or (t == "polyline" and (len(p) < 4 or len(p) % 2)):
            raise SymbolError(f"Shape {i} ({t}): \"p\" needs "
                              + (f"{need} numbers." if need else "x, y pairs — at least two points."))
        shape: dict = {"t": t, "p": [_num(v, f"Shape {i}") for v in p]}
        if t == "rect" and (shape["p"][2] <= 0 or shape["p"][3] <= 0):
            raise SymbolError(f"Shape {i} (rect): width and height are more than 0.")
        if t in ("circle", "arc") and shape["p"][2] <= 0:
            raise SymbolError(f"Shape {i} ({t}): its radius is more than 0.")
        if t == "text":
            text = str(s.get("s") or "").strip()
            if not text:
                raise SymbolError(f"Shape {i} (text): its text \"s\" is empty.")
            shape["s"] = text[:120]
            h = _num(s.get("h", DEFAULT_TEXT_MM), f"Shape {i} text height")
            if not 0.5 <= h <= 50:
                raise SymbolError(f"Shape {i} (text): its height is 0.5 – 50 mm.")
            shape["h"] = h
            shape["a"] = s.get("a") if s.get("a") in ALIGNS else "left"
            if s.get("mw"):                       # the width it must fit (a frame's field, §164)
                mw = _num(s["mw"], f"Shape {i} text width")
                if mw > 0:
                    shape["mw"] = mw
        else:
            w = _num(s.get("w", DEFAULT_WIDTH_MM), f"Shape {i} line width")
            if not 0.05 <= w <= 5:
                raise SymbolError(f"Shape {i}: its line width is 0.05 – 5 mm.")
            if w != DEFAULT_WIDTH_MM:
                shape["w"] = w
            if t == "polyline" and s.get("closed"):
                shape["closed"] = True
            if s.get("fill") in ("body", "solid") and (t in ("rect", "circle") or shape.get("closed")):
                shape["fill"] = s["fill"]
            if t == "rect" and s.get("logo"):      # the project's logo goes here (a company frame, §164)
                shape["logo"] = True
        c = s.get("c")
        if c:
            if not isinstance(c, str) or not _COLOUR.match(c):
                raise SymbolError(f"Shape {i}: a colour is \"#RRGGBB\".")
            shape["c"] = c.upper()
        out["shapes"].append(shape)
    names: set[str] = set()
    for i, p in enumerate(data.get("pins") or [], 1):
        if not isinstance(p, dict) or not str(p.get("name") or "").strip():
            raise SymbolError(f"Pin {i}: {{name, x, y, dir}}.")
        name = str(p["name"]).strip()
        if name.lower() in names:
            raise SymbolError(f"Pin {name} is on the symbol twice.")
        names.add(name.lower())
        d = p.get("dir") if p.get("dir") in DIRS else None
        if d is None:
            raise SymbolError(f"Pin {name}: dir (the way the wire leaves) is one of {', '.join(DIRS)}.")
        out["pins"].append({"name": name, "x": _num(p.get("x"), f"Pin {name} x"), "y": _num(p.get("y"), f"Pin {name} y"),
                            "dir": d, "show": bool(p.get("show", True))})
    slots: set[str] = set()
    for i, sp in enumerate(data.get("spots") or [], 1):
        if not isinstance(sp, dict) or not str(sp.get("slot") or "").strip():
            raise SymbolError(f"Connector spot {i}: {{slot, x, y, facing}}.")
        slot = str(sp["slot"]).strip()
        if slot.lower() in slots:
            raise SymbolError(f"Connector spot {slot} is on the symbol twice.")
        slots.add(slot.lower())
        facing = sp.get("facing") if sp.get("facing") in DIRS else None
        if facing is None:
            raise SymbolError(f"Connector spot {slot}: facing is one of {', '.join(DIRS)}.")
        out["spots"].append({"slot": slot, "x": _num(sp.get("x"), f"Spot {slot} x"),
                             "y": _num(sp.get("y"), f"Spot {slot} y"), "facing": facing})
    return out


# ── Geometry ────────────────────────────────────────────────────────────────

def shape_points(s: dict) -> list[tuple[float, float]]:
    """Points that bound a shape (a text: its anchor only — its width needs a font)."""
    t, p = s["t"], s["p"]
    if t == "line":
        return [(p[0], p[1]), (p[2], p[3])]
    if t == "polyline":
        return [(p[i], p[i + 1]) for i in range(0, len(p) - 1, 2)]
    if t == "rect":
        return [(p[0], p[1]), (p[0] + p[2], p[1] + p[3])]
    if t == "circle":
        return [(p[0] - p[2], p[1] - p[2]), (p[0] + p[2], p[1] + p[2])]
    if t == "arc":
        cx, cy, r, a0, a1 = p
        span = (a1 - a0) % 360 or 360
        angles = [a0, a0 + span] + [a for a in range(-360, 721, 90) if a0 < a < a0 + span]
        return [(cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a))) for a in angles]
    return [(p[0], p[1])]


def bounds(symbol: dict) -> tuple[float, float, float, float]:
    """left, top, right, bottom of the shapes, pins and connector spots (texts by their anchors)."""
    pts = [pt for s in symbol.get("shapes", []) for pt in shape_points(s)]
    pts += [(p["x"], p["y"]) for p in symbol.get("pins", [])]
    pts += [(s["x"], s["y"]) for s in symbol.get("spots", [])]
    if not pts:
        return (0.0, 0.0, 0.0, 0.0)
    xs, ys = [x for x, _ in pts], [y for _, y in pts]
    return (min(xs), min(ys), max(xs), max(ys))


def _map_shape(s: dict, fn, turn: int = 0, mirror: bool = False) -> dict:
    """A shape with every point through fn; arcs' angles by turn (× 90° clockwise) / mirror (left ↔ right)."""
    out = copy.deepcopy(s)
    t, p = s["t"], s["p"]
    if t in ("line", "polyline"):
        q: list[float] = []
        for i in range(0, len(p) - 1, 2):
            q += list(fn(p[i], p[i + 1]))
        out["p"] = [round(v, 3) for v in q]
    elif t == "rect":
        (x0, y0), (x1, y1) = fn(p[0], p[1]), fn(p[0] + p[2], p[1] + p[3])
        out["p"] = [round(min(x0, x1), 3), round(min(y0, y1), 3), round(abs(x1 - x0), 3), round(abs(y1 - y0), 3)]
    elif t == "circle":
        x, y = fn(p[0], p[1])
        out["p"] = [round(x, 3), round(y, 3), p[2]]
    elif t == "arc":
        x, y = fn(p[0], p[1])
        a0, a1 = p[3], p[4]
        if mirror:
            a0, a1 = 180 - a1, 180 - a0
        a0, a1 = a0 + 90 * turn, a1 + 90 * turn
        out["p"] = [round(x, 3), round(y, 3), p[2], round(a0 % 360, 3), round(a1 % 360, 3)]
    else:
        x, y = fn(p[0], p[1])
        out["p"] = [round(x, 3), round(y, 3)]
        if mirror and s.get("a") in ("left", "right"):
            out["a"] = "right" if s["a"] == "left" else "left"
    return out


_TURN_DIR = {"up": "right", "right": "down", "down": "left", "left": "up"}
_MIRROR_DIR = {"left": "right", "right": "left", "up": "up", "down": "down"}


def moved(elem: dict, dx: float, dy: float) -> dict:
    """A shape, pin or spot moved by dx, dy."""
    if "t" in elem:
        return _map_shape(elem, lambda x, y: (x + dx, y + dy))
    return {**elem, "x": round(elem["x"] + dx, 3), "y": round(elem["y"] + dy, 3)}


def turned(elem: dict, cx: float, cy: float) -> dict:
    """Turned 90° clockwise about cx, cy."""
    def fn(x: float, y: float) -> tuple[float, float]:
        return (cx - (y - cy), cy + (x - cx))
    if "t" in elem:
        return _map_shape(elem, fn, turn=1)
    x, y = fn(elem["x"], elem["y"])
    key = "dir" if "dir" in elem else "facing"
    return {**elem, "x": round(x, 3), "y": round(y, 3), key: _TURN_DIR[elem[key]]}


def mirrored(elem: dict, cx: float) -> dict:
    """Mirrored left ↔ right about the vertical line x = cx."""
    def fn(x: float, y: float) -> tuple[float, float]:
        return (2 * cx - x, y)
    if "t" in elem:
        return _map_shape(elem, fn, mirror=True)
    key = "dir" if "dir" in elem else "facing"
    return {**elem, "x": round(2 * cx - elem["x"], 3), key: _MIRROR_DIR[elem[key]]}


def shifted(symbol: dict, dx: float, dy: float) -> dict:
    return {"shapes": [moved(s, dx, dy) for s in symbol.get("shapes", [])],
            "pins": [moved(p, dx, dy) for p in symbol.get("pins", [])],
            "spots": [moved(s, dx, dy) for s in symbol.get("spots", [])]}


# ── Fields ──────────────────────────────────────────────────────────────────

def fields_in(symbol: dict) -> set[str]:
    return {m.upper() for s in symbol.get("shapes", []) if s["t"] == "text" for m in _FIELD.findall(s["s"])}


def fill_fields(text: str, values: dict[str, str]) -> str:
    """ "{DESIGNATION}" → "K1"; an unknown field stays as typed."""
    upper = {k.upper(): v for k, v in values.items()}
    return _FIELD.sub(lambda m: str(upper.get(m.group(1).upper(), m.group(0))), text)


def with_value(shapes: list[dict]) -> list[dict]:
    """
    The shapes with a {VALUE} text right under the {DESIGNATION} text, for a
    symbol that has no {VALUE} field of its own (§175 point 4): same height
    and alignment, one line lower. A designation standing above the drawing
    moves up one line instead and the value takes its place, so the value
    never runs into the drawing. Unchanged when there is no designation text.
    """
    texts = [s for s in shapes if s["t"] == "text"]
    if any("VALUE" in {m.upper() for m in _FIELD.findall(s["s"])} for s in texts):
        return shapes
    desig = next((s for s in texts if "DESIGNATION" in {m.upper() for m in _FIELD.findall(s["s"])}), None)
    if desig is None:
        return shapes
    h = float(desig.get("h", DEFAULT_TEXT_MM))
    step = h * 1.2
    x, y = float(desig["p"][0]), float(desig["p"][1])
    drawing = [pt for s in shapes if s["t"] != "text" for pt in shape_points(s)]
    above = bool(drawing) and y + h * 0.6 <= min(py for _, py in drawing) + 1e-6
    value = {"t": "text", "p": [x, y if above else y + step], "s": "{VALUE}", "h": h,
             "a": desig.get("a", "left")}
    out = []
    for s in shapes:
        if s is desig and above:
            s = {**s, "p": [x, y - step]}
        out.append(s)
    return out + [value]


# ── A symbol on a part ──────────────────────────────────────────────────────

def pin_assignment(symbol: dict, part_pins: list[str], pin_map: dict[str, str] | None = None) -> dict[str, str]:
    """
    part pin number → the symbol pin it sits on: by the map (symbol pin name →
    part pin number) first, then by name (letter case ignored).
    """
    names = {p["name"].lower(): p["name"] for p in symbol.get("pins", [])}
    numbers = {n.lower(): n for n in part_pins}
    out: dict[str, str] = {}
    taken: set[str] = set()
    for sym_name, number in (pin_map or {}).items():
        s, n = names.get(str(sym_name).lower()), numbers.get(str(number).lower())
        if s and n and n not in out and s not in taken:
            out[n] = s
            taken.add(s)
    for n in part_pins:
        s = names.get(n.lower())
        if n not in out and s and s not in taken:
            out[n] = s
            taken.add(s)
    return out


def check(symbol: dict, part_pins: list[str], slots: list[str], pin_map: dict[str, str] | None = None) -> list[str]:
    """What stops a part from using the symbol ([] = it fits): every pin and built-in connector needs its place."""
    problems = []
    got = pin_assignment(symbol, part_pins, pin_map)
    missing = [n for n in part_pins if n not in got]
    if missing:
        problems.append(("Pin " if len(missing) == 1 else "Pins ") + ", ".join(missing)
                        + (" has" if len(missing) == 1 else " have") + " no place on the symbol.")
    have = {s["slot"].lower() for s in symbol.get("spots", [])}
    lost = [s for s in slots if s.lower() not in have]
    if lost:
        problems.append(("Built-in connector " if len(lost) == 1 else "Built-in connectors ") + ", ".join(lost)
                        + (" has" if len(lost) == 1 else " have") + " no spot on the symbol.")
    if "DESIGNATION" not in fields_in(symbol):
        problems.append("The symbol has no {DESIGNATION} field: its items could not be told apart.")
    return problems


def resolved(symbol: dict, part_pins: list[str], slots: list[str], pin_map: dict[str, str] | None = None) -> dict | None:
    """
    The symbol as a placement draws it, or None when the part does not fit it
    (the box is drawn then): moved so its bounds start at (0, 0), with
    "w" / "h", "pins" by part pin number ({number: {x, y, dir, show, name}})
    and "spots" by slot ({slot: {x, y, facing}}).
    """
    if check(symbol, part_pins, slots, pin_map):
        return None
    left, top, right, bottom = bounds(symbol)
    sym = shifted(symbol, -left, -top)
    by_name = {p["name"]: p for p in sym["pins"]}
    got = pin_assignment(symbol, part_pins, pin_map)
    wanted = {s.lower() for s in slots}
    return {"shapes": sym["shapes"], "w": round(right - left, 3), "h": round(bottom - top, 3),
            "pins": {number: by_name[name] for number, name in got.items()},
            "spots": {next(s for s in slots if s.lower() == sp["slot"].lower()): sp
                      for sp in sym["spots"] if sp["slot"].lower() in wanted}}


def allowed_scales(symbol: dict, grid: float, candidates: tuple[float, ...] = SCALES) -> list[float]:
    """
    The sizes at which every pin and connector spot stays on the wire grid
    (the first pin is put on it; the others by their distance from it). 100 %
    is always offered — the symbol as drawn.
    """
    pts = [(p["x"], p["y"]) for p in symbol.get("pins", [])] + [(s["x"], s["y"]) for s in symbol.get("spots", [])]
    if grid <= 0 or len(pts) < 2:
        return list(candidates)
    x0, y0 = pts[0]
    offsets = [v for x, y in pts[1:] for v in (x - x0, y - y0)]

    def on_grid(scale: float) -> bool:
        return all(abs(v * scale / grid - round(v * scale / grid)) < 1e-6 for v in offsets)
    return [s for s in candidates if s == 1.0 or on_grid(s)]
