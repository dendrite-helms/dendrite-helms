# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — markups: shapes and text drawn on a sheet (design log §182).

A markup is not part of the electrical design: a line, an arrow, a rectangle,
a circle (an oval when stretched) or a text, in one of eight colours, put on
a logical or harness sheet to point something out. It stays where it is put
(items moving do not take it along), prints like the rest of the sheet, and
can be hidden per sheet (View → Markups; hidden ones are not printed).

    get_markups(sheet_id)                 the sheet's markups, bottom first
    add(sheet_id, kind, x1, y1, x2, y2, …) a new one, on top
    update(markup_id, **fields)           colour, line, dashed, fill, text, text_mm, bold, angle, geometry
    move(ids, dx, dy) / delete(ids)
    to_front(ids) / to_back(ids)
    shown(sheet_id) / set_shown(sheet_id, on)

No Qt here; the canvas draws them (canvas/items/markup_item.py).
"""

from __future__ import annotations

from dataclasses import dataclass

from app.database.connection import db

KINDS = ("line", "arrow", "rect", "ellipse", "text")
KIND_WORDS = {"line": "Line", "arrow": "Arrow", "rect": "Rectangle", "ellipse": "Circle", "text": "Text"}
# The eight colours (§182 point 2): name → colour on the sheet.
COLOURS: dict[str, str] = {
    "red": "#D32F2F", "orange": "#EF6C00", "yellow": "#F9A825", "green": "#2E7D32",
    "blue": "#1565C0", "violet": "#7B1FA2", "black": "#000000", "grey": "#757575",
}
WIDTHS: dict[str, float] = {"thin": 0.25, "medium": 0.5, "thick": 1.0}     # line width in mm
TEXT_SIZES = (2.5, 3.5, 5.0, 7.0, 10.0)                                     # text height in mm (ISO)
DEFAULT_COLOUR = "red"
_FIELDS = ("x1", "y1", "x2", "y2", "colour", "line", "dashed", "fill", "text", "text_mm", "bold", "angle")
_COLUMN = {"x1": "x1_mm", "y1": "y1_mm", "x2": "x2_mm", "y2": "y2_mm"}


class MarkupError(ValueError):
    """A markup edit that is refused (shown to the user as is)."""


@dataclass
class Markup:
    id: int
    sheet_id: int
    kind: str
    x1: float
    y1: float
    x2: float = 0.0
    y2: float = 0.0
    colour: str = DEFAULT_COLOUR
    line: str = "medium"
    dashed: bool = False
    fill: bool = False
    text: str = ""
    text_mm: float = 3.5
    bold: bool = False
    angle: float = 0.0
    z: int = 0

    @property
    def words(self) -> str:
        """"Red arrow", "Blue text "Check rating: 15 A?"" — for the history, revisions and Claude Code."""
        what = KIND_WORDS[self.kind].lower()
        if self.kind == "text":
            first = self.text.splitlines()[0] if self.text else ""
            return f'{self.colour.capitalize()} text "{first[:40]}"'
        return f"{self.colour.capitalize()} {what}"


def _row(r) -> Markup:
    return Markup(id=r["id"], sheet_id=r["sheet_id"], kind=r["kind"], x1=r["x1_mm"], y1=r["y1_mm"],
                  x2=r["x2_mm"], y2=r["y2_mm"], colour=r["colour"], line=r["line"], dashed=bool(r["dashed"]),
                  fill=bool(r["fill"]), text=r["text"] or "", text_mm=r["text_mm"], bold=bool(r["bold"]),
                  angle=r["angle"] or 0.0, z=r["z"])


def get_markups(sheet_id: int) -> list[Markup]:
    return [_row(r) for r in db.fetchall("SELECT * FROM sheet_markups WHERE sheet_id = ? ORDER BY z, id",
                                         (sheet_id,))]


def get_markup(markup_id: int) -> Markup | None:
    r = db.fetchone("SELECT * FROM sheet_markups WHERE id = ?", (markup_id,))
    return _row(r) if r else None


def _check(fields: dict) -> None:
    if "colour" in fields and fields["colour"] not in COLOURS:
        raise MarkupError(f"Colours: {', '.join(COLOURS)}.")
    if "line" in fields and fields["line"] not in WIDTHS:
        raise MarkupError(f"Lines: {', '.join(WIDTHS)}.")
    if "text_mm" in fields and float(fields["text_mm"]) not in TEXT_SIZES:
        raise MarkupError("Text sizes: " + ", ".join(f"{s:g}" for s in TEXT_SIZES) + " mm.")


def add(sheet_id: int, kind: str, x1: float, y1: float, x2: float = 0.0, y2: float = 0.0, **style) -> Markup:
    """A new markup on top of the sheet's others."""
    if kind not in KINDS:
        raise MarkupError(f"Markups: {', '.join(KINDS)}.")
    unknown = [k for k in style if k not in _FIELDS]
    if unknown:
        raise MarkupError(f"Unknown: {', '.join(unknown)}.")
    _check(style)
    if kind == "text" and not str(style.get("text", "")).strip():
        raise MarkupError("A text markup needs some text.")
    top = db.fetchone("SELECT MAX(z) AS z FROM sheet_markups WHERE sheet_id = ?", (sheet_id,))
    z = (top["z"] or 0) + 1 if top and top["z"] is not None else 1
    cols = ["sheet_id", "kind", "x1_mm", "y1_mm", "x2_mm", "y2_mm", "z"]
    vals: list = [sheet_id, kind, x1, y1, x2, y2, z]
    for k, v in style.items():
        cols.append(_COLUMN.get(k, k))
        vals.append(int(v) if isinstance(v, bool) else v)
    mid = db.lastrowid(f"INSERT INTO sheet_markups ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})",
                       tuple(vals))
    return get_markup(mid)  # type: ignore[return-value]


def update(markup_id: int, **fields) -> None:
    unknown = [k for k in fields if k not in _FIELDS]
    if unknown:
        raise MarkupError(f"Unknown: {', '.join(unknown)}.")
    _check(fields)
    if not fields:
        return
    if "text" in fields and not str(fields["text"]).strip():
        raise MarkupError("A text markup needs some text.")
    sets = ", ".join(f"{_COLUMN.get(k, k)} = ?" for k in fields)
    vals = [int(v) if isinstance(v, bool) else v for v in fields.values()]
    db.execute(f"UPDATE sheet_markups SET {sets} WHERE id = ?", (*vals, markup_id))
    db.commit()


def move(ids: list[int], dx: float, dy: float) -> None:
    for mid in ids:
        db.execute("UPDATE sheet_markups SET x1_mm = x1_mm + ?, y1_mm = y1_mm + ?, x2_mm = x2_mm + ?, "
                   "y2_mm = y2_mm + ? WHERE id = ?", (dx, dy, dx, dy, mid))
    db.commit()


def delete(ids: list[int]) -> None:
    for mid in ids:
        db.execute("DELETE FROM sheet_markups WHERE id = ?", (mid,))
    db.commit()


def _restack(sheet_id: int, order: list[int]) -> None:
    for z, mid in enumerate(order, start=1):
        db.execute("UPDATE sheet_markups SET z = ? WHERE id = ?", (z, mid))
    db.commit()


def to_front(ids: list[int]) -> None:
    """Above the sheet's other markups, keeping their own order."""
    for sheet_id in {m.sheet_id for m in map(get_markup, ids) if m is not None}:
        order = [m.id for m in get_markups(sheet_id)]
        _restack(sheet_id, [i for i in order if i not in ids] + [i for i in order if i in ids])


def to_back(ids: list[int]) -> None:
    for sheet_id in {m.sheet_id for m in map(get_markup, ids) if m is not None}:
        order = [m.id for m in get_markups(sheet_id)]
        _restack(sheet_id, [i for i in order if i in ids] + [i for i in order if i not in ids])


def shown(sheet_id: int) -> bool:
    r = db.fetchone("SELECT show_markups FROM sheets WHERE id = ?", (sheet_id,))
    return bool(r["show_markups"]) if r else True


def set_shown(sheet_id: int, on: bool) -> None:
    db.execute("UPDATE sheets SET show_markups = ? WHERE id = ?", (int(on), sheet_id))
    db.commit()
