# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — company frames (Phase 11d part 1, design log §164). No Qt here.

A company frame is drawn in the editor and kept in the project:

    block     its title block: a drawing (app/models/symbol.py shapes) whose
              texts hold the title block's fields — {PROJECT}, {TITLE},
              {REVISION}, {REV1_CHANGE} … It lies in the bottom right corner
              of the drawing area, on every sheet size.
    borders   optionally, per paper size ("420x297"): the frame line with the
              company's own zones, drawn in page mm from the page's top left
              corner — with how many columns and rows it has and where its
              drawing area is. Sheets of other sizes keep Dendrite's border.

A project uses one frame as its title block layout ("company", beside
"standard" and "strip", §161). Preferences can hold a default frame that new
projects start with.

    all_frames() / get(id) / by_name(name) / create / rename / duplicate / delete
    save_block(id, drawing) / set_border(id, w, h, drawing, columns, rows, area) / remove_border
    chosen() / use(id | None)        the project's frame
    frame_of(w, h)                   the sheet frame (zones) a page of this size has now
    block_rect(w, h)                 where the title block lies on such a page
    field_values(sheet_id)           what the fields show on a sheet
    standard_block() / standard_border(w, h)    drawings to start from: today's look
    set_default(id | None) / default_name() / apply_default()

**Custom fields** (the project's own, e.g. {DRAWING_NO}, {DEPARTMENT}): a key,
a label, and whether each sheet has its own value or the project one for all.
    custom_fields() / set_custom_fields(fields)
    custom_values(sheet_id) / set_custom_values(values, sheet_id)
    all_fields()                     the built-in fields and the custom ones (the editor's Field list)

**Borders for any page size:** `border_sizes()` offers the standard papers,
landscape and portrait, and every size a sheet of the project has.
"""

from __future__ import annotations

import datetime
import json
import re
from dataclasses import dataclass, field

from app.database.connection import db
from app.models import symbol as sm
from app.utils.sheet_zones import FRAME_INSET_MM, STRIP_MM, Frame, frame_for, row_letter

COMPANY = "company"                 # the title block layout's key (title_block.LAYOUTS)
REV_ROWS = 8                        # {REV1} … {REV8}: as many as a frame draws
FIELDS: dict[str, str] = {
    "COMPANY": "Company", "PROJECT": "Project name", "PROJECT_NUMBER": "Project number", "CUSTOMER": "Customer",
    "VEHICLE_TYPE": "Vehicle type", "STANDARD": "Standard",
    "TITLE": "Sheet title", "SHEET": "Sheet number", "SHEET_OF": "Sheet 3 of 19", "SHEET_COUNT": "Number of sheets",
    "REVISION": "Revision", "SCALE": "Scale", "SHEET_SIZE": "Sheet size", "STATUS": "Status",
    "DRAWN_BY": "Drawn by", "DRAWN_DATE": "Drawn date", "CHECKED_BY": "Checked by", "CHECKED_DATE": "Checked date",
    "APPROVED_BY": "Approved by", "APPROVED_DATE": "Approved date", "PRINT_DATE": "Print date",
    "REV1": "Revision table: revision (1 = the latest)", "REV1_DATE": "Revision table: date",
    "REV1_CHANGE": "Revision table: change", "REV1_BY": "Revision table: released by",
}
PAPERS: dict[str, tuple[float, float]] = {       # the sizes a border can be drawn for (landscape)
    "A4": (297.0, 210.0), "A3": (420.0, 297.0), "A2": (594.0, 420.0), "A1": (841.0, 594.0), "A0": (1189.0, 841.0),
}


_KEY = re.compile(r"^[A-Z][A-Z0-9_]{0,29}$")


@dataclass
class CustomField:
    key: str                        # DRAWING_NO: typed {DRAWING_NO} in a frame
    label: str                      # "Drawing no."
    per_sheet: bool = False         # each sheet its own value; else one for the project


class FrameRefused(Exception):
    """Not done; the message says why."""


@dataclass
class Border:
    drawing: dict
    columns: int
    rows: int
    area: tuple[float, float, float, float]          # the drawing area: left, top, right, bottom


@dataclass
class CompanyFrame:
    id: int = 0
    name: str = ""
    block: dict = field(default_factory=sm.empty)
    borders: dict[str, Border] = field(default_factory=dict)


def size_key(width_mm: float, height_mm: float) -> str:
    return f"{round(width_mm)}x{round(height_mm)}"


def paper_name(width_mm: float, height_mm: float) -> str:
    key = size_key(width_mm, height_mm)
    for name, (w, h) in PAPERS.items():
        if key in (size_key(w, h), size_key(h, w)):
            return name
    return f"{width_mm:g} × {height_mm:g} mm"


def size_label(width_mm: float, height_mm: float) -> str:
    """ "A3 (420 × 297 mm)", "A3 portrait (297 × 420 mm)", "7000 × 1500 mm"."""
    key = size_key(width_mm, height_mm)
    for name, (w, h) in PAPERS.items():
        if key == size_key(w, h):
            return f"{name} ({w:g} × {h:g} mm)"
        if key == size_key(h, w):
            return f"{name} portrait ({h:g} × {w:g} mm)"
    return f"{width_mm:g} × {height_mm:g} mm"


def border_sizes() -> list[tuple[float, float]]:
    """
    The page sizes a border can be drawn for: the standard papers, landscape
    then portrait, and every other size a sheet of the project has (a
    harness table, an old portrait sheet). A border fits exactly one size.
    """
    out = [(w, h) for w, h in PAPERS.values()] + [(h, w) for w, h in PAPERS.values()]
    seen = {size_key(w, h) for w, h in out}
    for r in db.fetchall("SELECT DISTINCT page_width_mm, page_height_mm FROM sheets ORDER BY page_width_mm"):
        key = size_key(r["page_width_mm"], r["page_height_mm"])
        if key not in seen:
            seen.add(key)
            out.append((float(r["page_width_mm"]), float(r["page_height_mm"])))
    return out


def key_size(key: str) -> tuple[float, float]:
    w, h = key.split("x")
    return float(w), float(h)


# ── Reading and writing ─────────────────────────────────────────────────────

def _drawing(value) -> dict:
    try:
        return sm.clean(value if isinstance(value, dict) else {})
    except sm.SymbolError:
        return sm.empty()


def _row(r) -> CompanyFrame:
    try:
        data = json.loads(r["data_json"])
    except (TypeError, ValueError):
        data = {}
    frame = CompanyFrame(r["id"], r["name"], _drawing(data.get("block")))
    for key, b in (data.get("borders") or {}).items():
        try:
            area = tuple(float(v) for v in b["area"])
            frame.borders[str(key)] = Border(_drawing(b.get("drawing")), int(b["columns"]), int(b["rows"]),
                                             (area[0], area[1], area[2], area[3]))
        except (KeyError, TypeError, ValueError, IndexError):
            continue
    return frame


def _data(frame: CompanyFrame) -> str:
    return json.dumps({"block": frame.block,
                       "borders": {k: {"drawing": b.drawing, "columns": b.columns, "rows": b.rows,
                                       "area": list(b.area)} for k, b in frame.borders.items()}},
                      separators=(",", ":"))


def _store(frame: CompanyFrame) -> None:
    db.execute("UPDATE company_frames SET data_json = ? WHERE id = ?", (_data(frame), frame.id))
    db.commit()


def all_frames() -> list[CompanyFrame]:
    return [_row(r) for r in db.fetchall("SELECT * FROM company_frames ORDER BY name COLLATE NOCASE")]


def get(frame_id: int | None) -> CompanyFrame | None:
    if not frame_id:
        return None
    r = db.fetchone("SELECT * FROM company_frames WHERE id = ?", (frame_id,))
    return _row(r) if r else None


def by_name(name: str) -> CompanyFrame | None:
    r = db.fetchone("SELECT * FROM company_frames WHERE lower(name) = lower(?)", ((name or "").strip(),))
    return _row(r) if r else None


def _free_name(name: str, own_id: int = 0) -> str:
    name = (name or "").strip()
    if not name:
        raise FrameRefused("A company frame needs a name.")
    other = by_name(name)
    if other is not None and other.id != own_id:
        raise FrameRefused(f'There is a company frame called "{other.name}" already.')
    return name


def _clean(drawing: dict) -> dict:
    try:
        tidy = sm.clean(drawing)
    except sm.SymbolError as exc:
        raise FrameRefused(str(exc)) from None
    tidy["pins"], tidy["spots"] = [], []            # a frame has lines, texts and fields only
    return tidy


def create(name: str, block: dict | None = None) -> CompanyFrame:
    """A new company frame; without a drawing, its title block starts as the standard one."""
    name = _free_name(name)
    frame = CompanyFrame(0, name, _clean(block if block is not None else standard_block()))
    frame.id = db.lastrowid("INSERT INTO company_frames (name, data_json) VALUES (?, ?)", (name, _data(frame)))
    return frame


def rename(frame_id: int, name: str) -> None:
    name = _free_name(name, frame_id)
    db.execute("UPDATE company_frames SET name = ? WHERE id = ?", (name, frame_id))
    db.commit()


def duplicate(frame_id: int, name: str) -> CompanyFrame:
    src = get(frame_id)
    if src is None:
        raise FrameRefused("That frame is no longer in the project.")
    new = create(name, src.block)
    new.borders = dict(src.borders)
    _store(new)
    return new


def delete(frame_id: int) -> None:
    """Remove a frame; a project that used it goes back to the standard title block."""
    used = chosen()
    if used is not None and used.id == frame_id:
        use(None)
    db.execute("DELETE FROM company_frames WHERE id = ?", (frame_id,))
    db.commit()


def save_block(frame_id: int, drawing: dict) -> None:
    frame = get(frame_id)
    if frame is None:
        raise FrameRefused("That frame is no longer in the project.")
    tidy = _clean(drawing)
    if not tidy["shapes"]:
        raise FrameRefused("A title block needs at least one line.")
    left, top, _r, _b = sm.bounds(tidy)
    frame.block = sm.shifted(tidy, -left, -top)            # its own top left corner at (0, 0)
    _store(frame)


def set_border(frame_id: int, width_mm: float, height_mm: float, drawing: dict, columns: int, rows: int,
               area: tuple[float, float, float, float]) -> None:
    """A border for one paper size (page mm from the page's top left corner), with its zones and drawing area."""
    frame = get(frame_id)
    if frame is None:
        raise FrameRefused("That frame is no longer in the project.")
    left, top, right, bottom = (float(v) for v in area)
    if not (1 <= int(columns) <= 200 and 1 <= int(rows) <= 200):
        raise FrameRefused("A border has 1 – 200 columns and rows of zones.")
    if not (0 <= left < right <= width_mm and 0 <= top < bottom <= height_mm):
        raise FrameRefused(f"The drawing area lies inside the page ({width_mm:g} × {height_mm:g} mm): "
                           "left < right, top < bottom.")
    size = block_size(frame)
    if right - left < size[0] or bottom - top < size[1]:
        raise FrameRefused(f"The drawing area is smaller than the title block ({size[0]:g} × {size[1]:g} mm).")
    frame.borders[size_key(width_mm, height_mm)] = Border(_clean(drawing), int(columns), int(rows),
                                                          (left, top, right, bottom))
    _store(frame)


def remove_border(frame_id: int, width_mm: float, height_mm: float) -> None:
    frame = get(frame_id)
    if frame is not None and frame.borders.pop(size_key(width_mm, height_mm), None) is not None:
        _store(frame)


# ── The project's frame ─────────────────────────────────────────────────────

def chosen() -> CompanyFrame | None:
    """The frame the project's sheets use — None while its layout is Standard or Bottom strip."""
    if not db.is_open or str(db.get_project_setting("title_block_layout", "") or "") != COMPANY:
        return None
    try:
        return get(int(db.get_project_setting("company_frame_id", 0) or 0))
    except (TypeError, ValueError):
        return None


def use(frame_id: int | None) -> None:
    """The project's title block layout: this company frame, or (None) the standard one again."""
    if frame_id is None:
        if str(db.get_project_setting("title_block_layout", "") or "") == COMPANY:
            db.set_project_setting("title_block_layout", "standard")
        return
    if get(frame_id) is None:
        raise FrameRefused("That frame is no longer in the project.")
    db.set_project_setting("company_frame_id", frame_id)
    db.set_project_setting("title_block_layout", COMPANY)


def block_size(frame: CompanyFrame) -> tuple[float, float]:
    left, top, right, bottom = sm.bounds({"shapes": frame.block.get("shapes", [])})
    return (round(right - left, 3), round(bottom - top, 3))


def border_for(frame: CompanyFrame | None, width_mm: float, height_mm: float) -> Border | None:
    return frame.borders.get(size_key(width_mm, height_mm)) if frame is not None else None


def frame_of(width_mm: float, height_mm: float) -> Frame:
    """The sheet frame of a page of this size: the company border's zones where the project's frame has one."""
    border = border_for(chosen(), width_mm, height_mm)
    if border is None:
        return frame_for(width_mm, height_mm)
    return Frame(width_mm, height_mm, border.columns, border.rows, border.area)


def block_rect(width_mm: float, height_mm: float) -> tuple[float, float, float, float] | None:
    """left, top, right, bottom of the company title block on such a page; None without a company frame."""
    frame = chosen()
    if frame is None:
        return None
    w, h = block_size(frame)
    _l, _t, right, bottom = frame_of(width_mm, height_mm).inner
    return (right - w, bottom - h, right, bottom)


# ── What the fields show ────────────────────────────────────────────────────

def field_values(sheet_id: int) -> dict[str, str]:
    from app.database import revisions
    from app.database import title_block as tb
    v = tb.values(sheet_id)
    row = db.fetchone("SELECT page_width_mm, page_height_mm FROM sheets WHERE id = ?", (sheet_id,))
    status = revisions.status(sheet_id)
    out = {
        "COMPANY": v.get("company", ""), "PROJECT": v.get("project", ""),
        "PROJECT_NUMBER": v.get("project_number", ""), "CUSTOMER": v.get("customer", ""),
        "VEHICLE_TYPE": v.get("vehicle_type", ""), "STANDARD": v.get("standard", ""),
        "TITLE": v.get("title", ""), "SHEET": v.get("sheet", ""), "SHEET_OF": v.get("sheet_of", ""),
        "SHEET_COUNT": (v.get("sheet_of", "").split(" of ") + [""])[1] if " of " in v.get("sheet_of", "") else "",
        "REVISION": v.get("revision", ""), "SCALE": v.get("scale", ""),
        "SHEET_SIZE": paper_name(row["page_width_mm"], row["page_height_mm"]) if row else "",
        "STATUS": ("Draft" if not status.released else f"Changed since {status.revision}" if status.changed
                   else "Released"),
        "DRAWN_BY": v.get("drawn_by", ""), "DRAWN_DATE": v.get("drawn_date", ""),
        "CHECKED_BY": v.get("checked_by", ""), "CHECKED_DATE": v.get("checked_date", ""),
        "APPROVED_BY": v.get("approved_by", ""), "APPROVED_DATE": v.get("approved_date", ""),
        "PRINT_DATE": datetime.date.today().isoformat(),
    }
    out.update(custom_values(sheet_id))                             # the project's own fields
    releases = list(reversed(revisions.history(sheet_id)))          # 1 = the latest
    for i in range(1, REV_ROWS + 1):
        rel = releases[i - 1] if i <= len(releases) else None
        out[f"REV{i}"] = rel.revision if rel else ""
        out[f"REV{i}_DATE"] = rel.date if rel else ""
        out[f"REV{i}_CHANGE"] = rel.description if rel else ""
        out[f"REV{i}_BY"] = rel.released_by if rel else ""
    return out


# ── Custom fields ───────────────────────────────────────────────────────────

def custom_fields() -> list[CustomField]:
    try:
        rows = json.loads(str(db.get_project_setting("custom_fields", "") or "") or "[]")
    except ValueError:
        return []
    return [CustomField(str(r["key"]), str(r.get("label") or r["key"]), bool(r.get("per_sheet")))
            for r in rows if isinstance(r, dict) and r.get("key")]


def _built_in(key: str) -> bool:
    if key in FIELDS:
        return True
    return any(key in (f"REV{i}", f"REV{i}_DATE", f"REV{i}_CHANGE", f"REV{i}_BY") for i in range(1, REV_ROWS + 1))


def set_custom_fields(fields: list[CustomField]) -> None:
    """The project's custom fields. Values of a field taken away are kept (it may come back). Raises FrameRefused."""
    seen: set[str] = set()
    tidy = []
    for f in fields:
        key = (f.key or "").strip().upper().replace(" ", "_")
        if not _KEY.match(key):
            raise FrameRefused(f'"{f.key}": a field\'s name is capital letters, digits and _ , starting with a '
                               "letter (DRAWING_NO).")
        if _built_in(key):
            raise FrameRefused(f"{{{key}}} is one of Dendrite's own fields — choose another name.")
        if key in seen:
            raise FrameRefused(f"{{{key}}} is given twice.")
        seen.add(key)
        tidy.append({"key": key, "label": (f.label or "").strip() or key, "per_sheet": bool(f.per_sheet)})
    db.set_project_setting("custom_fields", json.dumps(tidy))


def _dict(text) -> dict[str, str]:
    try:
        value = json.loads(text or "{}")
    except (TypeError, ValueError):
        return {}
    return {str(k): str(v) for k, v in value.items()} if isinstance(value, dict) else {}


def custom_values(sheet_id: int | None) -> dict[str, str]:
    """Each custom field's text on this sheet: the sheet's own for a per-sheet field, else the project's."""
    project_values = _dict(db.get_project_setting("custom_field_values", ""))
    row = db.fetchone("SELECT custom_fields_json FROM sheets WHERE id = ?", (sheet_id,)) if sheet_id else None
    sheet_values = _dict(row["custom_fields_json"]) if row is not None else {}
    return {f.key: (sheet_values if f.per_sheet else project_values).get(f.key, "") for f in custom_fields()}


def set_custom_values(values: dict[str, str], sheet_id: int | None) -> bool:
    """Store custom field texts (per-sheet ones on this sheet). Returns whether anything changed."""
    before = custom_values(sheet_id)
    project_values = _dict(db.get_project_setting("custom_field_values", ""))
    row = db.fetchone("SELECT custom_fields_json FROM sheets WHERE id = ?", (sheet_id,)) if sheet_id else None
    sheet_values = _dict(row["custom_fields_json"]) if row is not None else {}
    for f in custom_fields():
        if f.key not in values:
            continue
        text = str(values[f.key]).strip()[:120]
        if f.per_sheet:
            sheet_values[f.key] = text
        else:
            project_values[f.key] = text
    db.set_project_setting("custom_field_values", json.dumps(project_values))
    if sheet_id and row is not None:
        db.execute("UPDATE sheets SET custom_fields_json = ? WHERE id = ?", (json.dumps(sheet_values), sheet_id))
        db.commit()
    return custom_values(sheet_id) != before


def all_fields() -> dict[str, str]:
    """Every field a frame can show: Dendrite's own, then the project's custom ones."""
    out = dict(FIELDS)
    for f in custom_fields():
        out[f.key] = f.label + ("  (per sheet)" if f.per_sheet else "  (project)")
    return out


def known_field(key: str) -> bool:
    key = key.upper()
    if key in FIELDS or (db.is_open and key in {f.key for f in custom_fields()}):
        return True
    for i in range(1, REV_ROWS + 1):
        if key in (f"REV{i}", f"REV{i}_DATE", f"REV{i}_CHANGE", f"REV{i}_BY"):
            return True
    return False


def unknown_fields(drawing: dict) -> list[str]:
    return sorted(f for f in sm.fields_in(drawing) if not known_field(f))


# ── Drawings to start from: today's look ────────────────────────────────────

def _line(x1: float, y1: float, x2: float, y2: float, w: float = 0.2) -> dict:
    return {"t": "line", "p": [x1, y1, x2, y2], "w": w}


def _text(x: float, y: float, s: str, h: float, mw: float = 0.0, a: str = "left") -> dict:
    return {"t": "text", "p": [x, y], "s": s, "h": h, "a": a, **({"mw": mw} if mw else {})}


def standard_block() -> dict:
    """The standard title block (ISO 7200, 180 × 40 mm) with a three-row revision table above it, as a drawing."""
    from app.database import title_block as tb
    from app.database.revisions import ROW_MM
    keys = {"company": "COMPANY", "project_number": "PROJECT_NUMBER", "project": "PROJECT", "customer": "CUSTOMER",
            "vehicle_type": "VEHICLE_TYPE", "drawn_by": "DRAWN_BY", "drawn_date": "DRAWN_DATE",
            "checked_by": "CHECKED_BY", "checked_date": "CHECKED_DATE", "approved_by": "APPROVED_BY",
            "approved_date": "APPROVED_DATE", "standard": "STANDARD", "title": "TITLE", "scale": "SCALE",
            "revision": "REVISION", "sheet": "SHEET"}
    table = 4 * ROW_MM                                   # a header and three rows
    shapes: list[dict] = []
    columns = (("Rev.", 18.0, ""), ("Date", 26.0, "_DATE"), ("Change", 96.0, "_CHANGE"), ("Released by", 40.0, "_BY"))
    for r in range(4):                                   # header, then REV3, REV2, REV1 (the latest lowest)
        y, x = r * ROW_MM, 0.0
        for label, width, suffix in columns:
            shapes.append({"t": "rect", "p": [x, y, width, ROW_MM], "w": 0.2})
            if r == 0:
                shapes.append(_text(x + 1, y + ROW_MM / 2, label, 1.8))
            else:
                shapes.append(_text(x + 1, y + ROW_MM / 2, "{REV" + str(4 - r) + suffix + "}", 2.4, width - 2))
            x += width
    for cell in tb.cells({}):
        x, y = cell.x, cell.y + table
        if cell.style == "logo":
            shapes.append({"t": "rect", "p": [x, y, cell.w, cell.h], "w": 0.2, "logo": True})
            continue
        shapes.append({"t": "rect", "p": [x, y, cell.w, cell.h], "w": 0.2})
        if cell.style == "name":
            shapes.append(_text(x + 1, y + cell.h / 2, cell.value, 2.0))
            continue
        key = keys.get(cell.key)
        if cell.caption:
            shapes.append(_text(x + 1, y + 1.4, "Sheet  ({SHEET_OF})" if cell.key == "sheet" else cell.caption, 1.6))
        if key:
            high = 3.6 if cell.style == "title" else 2.8
            mid = y + (cell.h + (2.4 if cell.caption else 0)) / 2
            shapes.append(_text(x + 1, mid, "{" + key + "}", high, cell.w - 2))
    shapes.append({"t": "rect", "p": [0, table, tb.WIDTH_MM, tb.HEIGHT_MM], "w": 0.35})
    return sm.clean({"shapes": shapes})


def standard_border(width_mm: float, height_mm: float, columns: int | None = None, rows: int | None = None) -> dict:
    """
    Dendrite's own frame for a page of this size (§120), as a drawing: its
    lines, zone ticks, numbers and letters — with another number of columns
    or rows when given.
    """
    f = frame_for(width_mm, height_mm)
    f = Frame(width_mm, height_mm, columns or f.columns, rows or f.rows)
    ol, ot, orr, ob = f.outer
    il, it, ir, ib = f.inner
    shapes: list[dict] = [{"t": "rect", "p": [ol, ot, orr - ol, ob - ot], "w": 0.35},
                          {"t": "rect", "p": [il, it, ir - il, ib - it], "w": 0.35}]
    for c in range(f.columns):
        x = il + c * f.zone_width
        if c:
            shapes += [_line(x, ot, x, it), _line(x, ib, x, ob)]
        shapes.append(_text(x + f.zone_width / 2, ot + STRIP_MM / 2, str(c + 1), 2.5, a="center"))
    for r in range(f.rows):
        y = it + r * f.zone_height
        if r:
            shapes += [_line(ol, y, il, y), _line(ir, y, orr, y)]
        for x in (ol + STRIP_MM / 2, ir + STRIP_MM / 2):
            shapes.append(_text(x, y + f.zone_height / 2, row_letter(r + 1), 2.5, a="center"))
    return sm.clean({"shapes": shapes})


def standard_zones(width_mm: float, height_mm: float) -> tuple[int, int, tuple[float, float, float, float]]:
    f = frame_for(width_mm, height_mm)
    i = FRAME_INSET_MM + STRIP_MM
    return f.columns, f.rows, (i, i, width_mm - i, height_mm - i)


# ── Portable form, and this computer's default for new projects ─────────────

def to_portable(frame: CompanyFrame) -> dict:
    return {"name": frame.name, **json.loads(_data(frame))}


def from_portable(entry: dict, name: str | None = None) -> CompanyFrame:
    """Add a frame from its portable form; a name already there gets a number."""
    base = (name or str(entry.get("name") or "Company frame")).strip() or "Company frame"
    free, n = base, 2
    while by_name(free) is not None:
        free, n = f"{base} {n}", n + 1
    frame = create(free, _drawing(entry.get("block")))
    loaded = _row({"id": frame.id, "name": free, "data_json": json.dumps(entry)})
    frame.borders = loaded.borders
    _store(frame)
    return frame


def _settings():
    from app.utils.settings import app_settings
    return app_settings("CompanyFrame")


def set_default(frame_id: int | None) -> None:
    """Preferences: the frame new projects start with (a copy of this one), or none."""
    frame = get(frame_id)
    s = _settings()
    s.setValue("default_json", json.dumps(to_portable(frame)) if frame is not None else "")
    s.sync()


def default_name() -> str:
    try:
        return str(json.loads(str(_settings().value("default_json", "") or "") or "{}").get("name") or "")
    except ValueError:
        return ""


def apply_default() -> CompanyFrame | None:
    """In a new project: copy Preferences' default frame in and use it. None when there is none."""
    try:
        entry = json.loads(str(_settings().value("default_json", "") or "") or "{}")
    except ValueError:
        return None
    if not isinstance(entry, dict) or not entry.get("block"):
        return None
    frame = from_portable(entry)
    use(frame.id)
    return frame
