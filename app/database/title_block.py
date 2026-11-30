# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — the title block (Phase 11a, design log §156, §159).

Two layouts, a project setting (§161):
  standard   laid out along ISO 7200: 180 × 40 mm in the bottom right corner
             of the drawing area, the same on every sheet size, with the
             revision table standing on it (a header and three rows, 24 mm,
             always — empty until releases fill them);
  strip      a strip along the bottom of the drawing area, 20 mm high, as
             wide as the drawing area up to A0's width (1189 mm; wider sheets:
             at the bottom right), the logo in its middle, the revision table
             (the last three) in its left half. A sheet too narrow for it (an
             old A4 portrait sheet) uses the standard layout.
Either way it
is filled from the project's fields (company, logo, project name and number,
customer, vehicle type, standard) and the sheet's (title, sheet number and
count, revision, scale, drawn / checked / approved by and their dates).

    cells(values)                  the block's boxes, in mm from its top left corner
    block_rect(width, height)      where it lies on a page
    values(sheet_id)               what it shows on a sheet
    set_sheet_fields / set_project_fields
    sheets_shown / set_shown       per sheet: the title block, the frame and zones

Sheets made before 11a show no title block until it is switched on (§159);
new sheets show it. No Qt here: the scene draws the cells, as the PDF and
DXF output will (11c, 11d).
"""

from __future__ import annotations

from dataclasses import dataclass

from app.database.connection import db
from app.utils.sheet_zones import frame_for

WIDTH_MM, HEIGHT_MM = 180.0, 40.0
CAPTION_MM, VALUE_MM, TITLE_MM = 1.6, 2.8, 3.6      # text heights
STANDARD, STRIP, COMPANY = "standard", "strip", "company"
LAYOUTS = {STANDARD: "Standard (ISO 7200, bottom right)", STRIP: "Bottom strip (20 mm, logo in the middle)"}


def layout_choices() -> dict[str, str]:
    """The layouts to choose from: the two built in, and the project's company frames (§164) — key "company:<id>"."""
    from app.database import company_frames as cf
    out = dict(LAYOUTS)
    for frame in cf.all_frames():
        out[f"{COMPANY}:{frame.id}"] = f"Company frame: {frame.name}"
    return out


def layout_choice() -> str:
    """The chosen layout as a key of layout_choices()."""
    from app.database import company_frames as cf
    frame = cf.chosen()
    return f"{COMPANY}:{frame.id}" if frame is not None else layout()
STRIP_HEIGHT_MM = 20.0
STRIP_MAX_MM = 1189.0           # A0's long side: a wider sheet's strip is this long, at the bottom right
STRIP_MIN_MM = 250.0            # narrower drawing areas (an old A4 portrait sheet) use the standard layout
STRIP_ROWS = 3                  # revisions the strip shows, under a header row
STRIP_CAPTION_MM, STRIP_VALUE_MM, STRIP_TITLE_MM = 1.4, 2.2, 3.0

SHEET_FIELDS = ("title", "drawn_by", "drawn_date", "checked_by", "checked_date", "approved_by", "approved_date")
PROJECT_FIELDS = ("company", "project_number", "customer", "vehicle_type", "standard")
_PROJECT_COLUMNS = {"project_number": "project_number", "customer": "customer", "vehicle_type": "vehicle_type",
                    "standard": "applicable_standard"}
FIELD_WORDS = {"title": "title", "drawn_by": "drawn by", "drawn_date": "drawn date", "checked_by": "checked by",
               "checked_date": "checked date", "approved_by": "approved by", "approved_date": "approved date",
               "company": "company", "project_number": "project number", "customer": "customer",
               "vehicle_type": "vehicle type", "standard": "standard"}
MAX_LENGTH = 80


@dataclass(frozen=True)
class Cell:
    key: str            # which value it shows ("logo": the picture)
    caption: str        # the small text in its top left corner ("" = none)
    x: float            # mm from the block's top left corner
    y: float
    w: float
    h: float
    value: str = ""
    style: str = "value"    # "value" | "title" | "name" (no caption line: a row label) | "logo"
    caption_mm: float = CAPTION_MM
    value_mm: float = VALUE_MM


# key, caption, x, y, w, h, style
_LAYOUT = (
    ("logo", "", 0, 0, 30, 16, "logo"),
    ("company", "Company", 30, 0, 85, 8, "value"),
    ("project_number", "Project no.", 115, 0, 65, 8, "value"),
    ("project", "Project", 30, 8, 85, 8, "value"),
    ("customer", "Customer", 115, 8, 32.5, 8, "value"),
    ("vehicle_type", "Vehicle", 147.5, 8, 32.5, 8, "value"),
    ("_drawn", "", 0, 16, 22, 6, "name"),
    ("drawn_by", "", 22, 16, 40, 6, "value"),
    ("drawn_date", "", 62, 16, 28, 6, "value"),
    ("_checked", "", 0, 22, 22, 6, "name"),
    ("checked_by", "", 22, 22, 40, 6, "value"),
    ("checked_date", "", 62, 22, 28, 6, "value"),
    ("_approved", "", 0, 28, 22, 6, "name"),
    ("approved_by", "", 22, 28, 40, 6, "value"),
    ("approved_date", "", 62, 28, 28, 6, "value"),
    ("_standard", "", 0, 34, 22, 6, "name"),
    ("standard", "", 22, 34, 68, 6, "value"),
    ("title", "Title", 90, 16, 90, 12, "title"),
    ("scale", "Scale", 90, 28, 22, 12, "value"),
    ("revision", "Rev.", 112, 28, 22, 12, "value"),
    ("sheet", "Sheet", 134, 28, 46, 12, "value"),
)
_ROW_NAMES = {"_drawn": "Drawn", "_checked": "Checked", "_approved": "Approved", "_standard": "Standard"}


def cells(values: dict[str, str], layout: str = STANDARD, width: float = WIDTH_MM,
          revision_rows: list | None = None) -> list[Cell]:
    """The title block's boxes with their texts (the strip's: `width` long, with its revision rows)."""
    if layout == STRIP:
        return _strip_cells(values, width, revision_rows or [])
    out = []
    for key, caption, x, y, w, h, style in _LAYOUT:
        value = _ROW_NAMES.get(key) or str(values.get(key, "") or "")
        if key == "sheet" and values.get("sheet_of"):
            caption = f"Sheet  ({values['sheet_of']})"
        out.append(Cell(key, caption, float(x), float(y), float(w), float(h), value, style,
                        CAPTION_MM, TITLE_MM if style == "title" else VALUE_MM))
    return out


def _strip_cells(values: dict[str, str], width: float, revision_rows: list) -> list[Cell]:
    """
    The bottom strip (§161): left half — the revision table (Rev., Date, Change,
    Released by; the last three under a header row) and the project; the logo in
    the middle; right half — title and standard, drawn / checked / approved, then
    scale, revision and sheet. Change and Title take up the room the rest leaves,
    so the logo stays in the middle.
    """
    h = STRIP_HEIGHT_MM
    row = h / (STRIP_ROWS + 1)
    third = h / 3
    logo_w = 30.0
    half = (width - logo_w) / 2
    cap, val = STRIP_CAPTION_MM, STRIP_VALUE_MM
    out: list[Cell] = []

    def add(key, caption, x, y, w, hh, value="", style="value", vmm=val):
        out.append(Cell(key, caption, x, y, w, hh, value, style, cap, vmm))

    # Left half: the revision table, then the project.
    rev_cols = [("revision", "Rev.", 10.0), ("date", "Date", 18.0), ("description", "Change", 0.0),
                ("released_by", "Released by", 20.0)]
    project_w = 38.0
    change_w = half - project_w - sum(w for _k, _t, w in rev_cols)
    x = 0.0
    for key, title, w in rev_cols:
        w = w or change_w
        add(f"rev_head_{key}", "", x, 0, w, row, title, "name")
        shown = revision_rows[-STRIP_ROWS:]
        for i in range(STRIP_ROWS):
            text = str(getattr(shown[i], key, "") or "") if i < len(shown) else ""
            add(f"rev_{key}_{i}", "", x, row * (i + 1), w, row, text, "value", val - 0.2)
        x += w
    joined = lambda *parts: "  ·  ".join(p for p in parts if p)          # noqa: E731
    add("company", "Company", x, 0, project_w, third, str(values.get("company", "") or ""))
    add("project", "Project", x, third, project_w, third,
        joined(str(values.get("project", "") or ""), str(values.get("project_number", "") or "")))
    add("customer", "Customer · Vehicle", x, 2 * third, project_w, third,
        joined(str(values.get("customer", "") or ""), str(values.get("vehicle_type", "") or "")))
    # The logo, in the middle.
    add("logo", "", half, 0, logo_w, h, "", "logo")
    # Right half: title and standard, who and when, then scale, revision, sheet.
    x = half + logo_w
    who = [(14.0, "name"), (24.0, "by"), (15.0, "date")]
    corner = [("scale", "Scale", 11.0), ("revision", "Rev.", 11.0), ("sheet", "Sheet", 15.0)]
    title_w = half - sum(w for w, _k in who) - sum(w for _k, _t, w in corner)
    add("title", "Title", x, 0, title_w, 2 * third, str(values.get("title", "") or ""), "title", STRIP_TITLE_MM)
    add("standard", "Standard", x, 2 * third, title_w, third, str(values.get("standard", "") or ""))
    x += title_w
    for i, (label, field) in enumerate((("Drawn", "drawn"), ("Checked", "checked"), ("Approved", "approved"))):
        cx = x
        for w, part in who:
            if part == "name":
                add(f"_{field}", "", cx, i * third, w, third, label, "name")
            else:
                add(f"{field}_{part}", "", cx, i * third, w, third, str(values.get(f"{field}_{part}", "") or ""))
            cx += w
    x += sum(w for w, _k in who)
    for key, caption, w in corner:
        if key == "sheet" and values.get("sheet_of"):
            caption = f"Sheet ({str(values['sheet_of']).replace(' of ', '/')})"
        add(key, caption, x, 0, w, h, str(values.get(key, "") or ""))
        x += w
    return out


def layout() -> str:
    """The project's title block layout (§161)."""
    value = str(db.get_project_setting("title_block_layout", STANDARD) or STANDARD)
    if value == COMPANY:                         # a company frame (§164) — while it is still in the project
        from app.database import company_frames as cf
        return COMPANY if cf.chosen() is not None else STANDARD
    return value if value in LAYOUTS else STANDARD


def set_layout(value: str) -> None:
    if value.startswith(COMPANY + ":"):         # "company:<id>": that company frame (§164)
        from app.database import company_frames as cf
        try:
            cf.use(int(value.split(":", 1)[1]))
        except (ValueError, cf.FrameRefused) as exc:
            raise ValueError(str(exc)) from None
        return
    if value not in LAYOUTS:
        raise ValueError(f"No title block layout {value!r}.")
    db.set_project_setting("title_block_layout", value)


def layout_on(page_width_mm: float, page_height_mm: float, chosen: str = STANDARD) -> str:
    """The layout a sheet of this size uses: the chosen one, unless the strip does not fit (§161)."""
    if chosen == COMPANY:
        return COMPANY
    if chosen == STRIP:
        left, _t, right, _b = frame_for(page_width_mm, page_height_mm).inner
        if right - left >= STRIP_MIN_MM:
            return STRIP
    return STANDARD


def block_rect(page_width_mm: float, page_height_mm: float,
               chosen: str = STANDARD) -> tuple[float, float, float, float]:
    """
    left, top, right, bottom of the title block: the standard one in the bottom
    right corner of the drawing area; the strip along its bottom (§161).
    """
    if chosen == COMPANY:
        from app.database import company_frames as cf
        rect = cf.block_rect(page_width_mm, page_height_mm)
        if rect is not None:
            return rect
    left, _t, right, bottom = frame_for(page_width_mm, page_height_mm).inner
    if layout_on(page_width_mm, page_height_mm, chosen) == STRIP:
        return (max(left, right - STRIP_MAX_MM), bottom - STRIP_HEIGHT_MM, right, bottom)
    return (right - WIDTH_MM, bottom - HEIGHT_MM, right, bottom)


def sheet_cells(sheet_id: int, revision_rows: list | None = None) -> tuple[list[Cell], str]:
    """The cells a sheet shows, and the layout it uses."""
    row = db.fetchone("SELECT page_width_mm, page_height_mm FROM sheets WHERE id = ?", (sheet_id,))
    if row is None:
        return [], STANDARD
    used = layout_on(row["page_width_mm"], row["page_height_mm"], layout())
    if used == COMPANY:                           # drawn from the company frame, not from cells (§164)
        return [], COMPANY
    left, _t, right, _b = block_rect(row["page_width_mm"], row["page_height_mm"], used)
    return cells(values(sheet_id), used, right - left, revision_rows), used


def values(sheet_id: int) -> dict[str, str]:
    """What the title block shows on this sheet."""
    sheet = db.fetchone("SELECT * FROM sheets WHERE id = ?", (sheet_id,))
    info = db.fetchone("SELECT * FROM project_info WHERE id = 1")
    if sheet is None or info is None:
        return {}
    order = [r["id"] for r in db.fetchall("SELECT id FROM sheets ORDER BY order_index, id")]
    position = order.index(sheet_id) + 1 if sheet_id in order else 0
    number = (sheet["number"] or "").strip()
    drawn_date = (sheet["drawn_date"] or "").strip() or str(sheet["created_at"] or "")[:10]
    true_scale = sheet["sheet_type"] == "harness" and bool(sheet["true_scale"])
    return {
        "company": str(db.get_project_setting("company_name", "") or ""),
        "project": info["name"] or "",
        "project_number": info["project_number"] or "",
        "customer": info["customer"] or "",
        "vehicle_type": info["vehicle_type"] or "",
        "standard": info["applicable_standard"] or "",
        "title": (sheet["title"] or "").strip() or sheet["name"] or "",
        "drawn_by": sheet["drawn_by"] or "",
        "drawn_date": drawn_date,
        "checked_by": sheet["checked_by"] or "",
        "checked_date": sheet["checked_date"] or "",
        "approved_by": sheet["approved_by"] or "",
        "approved_date": sheet["approved_date"] or "",
        "scale": "1:1" if true_scale else "NTS",
        "revision": _revision_shown(sheet_id),
        "sheet": number or str(position),
        "sheet_of": f"{position} of {len(order)}",
    }


def _revision_shown(sheet_id: int) -> str:
    """ "–" for a draft, "B", or "B ●" when the sheet has changed since its release (§160)."""
    from app.database import revisions
    return revisions.status(sheet_id).shown


def sheet_fields(sheet_id: int) -> dict[str, str]:
    """The sheet's own fields as stored ("" = not set: the title then shows the sheet's name)."""
    row = db.fetchone(f"SELECT {', '.join(SHEET_FIELDS)} FROM sheets WHERE id = ?", (sheet_id,))
    return {f: (row[f] or "") if row else "" for f in SHEET_FIELDS}


def project_fields() -> dict[str, str]:
    info = db.fetchone("SELECT * FROM project_info WHERE id = 1")
    out = {"company": str(db.get_project_setting("company_name", "") or "")}
    for field, column in _PROJECT_COLUMNS.items():
        out[field] = (info[column] or "") if info else ""
    return out


def _clean(field: str, value) -> str:
    text = " ".join(str(value if value is not None else "").split())
    if len(text) > MAX_LENGTH:
        raise ValueError(f"The {FIELD_WORDS.get(field, field)} can be at most {MAX_LENGTH} characters long.")
    return text


def set_sheet_fields(sheet_id: int, **fields) -> list[str]:
    """Set some of a sheet's title block fields; returns the names of those that changed."""
    unknown = [f for f in fields if f not in SHEET_FIELDS]
    if unknown:
        raise ValueError(f"Not a title block field of a sheet: {', '.join(unknown)}.")
    now = sheet_fields(sheet_id)
    changed = []
    for field, value in fields.items():
        text = _clean(field, value)
        if text != now[field]:
            db.execute(f"UPDATE sheets SET {field} = ? WHERE id = ?", (text or None, sheet_id))
            changed.append(field)
    if changed:
        db.commit()
    return changed


def set_project_fields(**fields) -> list[str]:
    """Set some of the project's title block fields (every sheet shows them); returns those that changed."""
    unknown = [f for f in fields if f not in PROJECT_FIELDS]
    if unknown:
        raise ValueError(f"Not a title block field of the project: {', '.join(unknown)}.")
    now = project_fields()
    changed = []
    for field, value in fields.items():
        text = _clean(field, value)
        if text == now[field]:
            continue
        if field == "company":
            db.set_project_setting("company_name", text)
        else:
            db.execute(f"UPDATE project_info SET {_PROJECT_COLUMNS[field]} = ? WHERE id = 1", (text or None,))
        changed.append(field)
    if changed:
        db.commit()
    return changed


def shown(sheet_id: int) -> tuple[bool, bool]:
    """(the title block is shown, the frame and zones are shown) on this sheet."""
    row = db.fetchone("SELECT show_title_block, show_frame FROM sheets WHERE id = ?", (sheet_id,))
    return (bool(row["show_title_block"]), bool(row["show_frame"])) if row else (False, True)


def set_shown(sheet_id: int, title_block: bool | None = None, frame: bool | None = None) -> None:
    if title_block is not None:
        db.execute("UPDATE sheets SET show_title_block = ? WHERE id = ?", (1 if title_block else 0, sheet_id))
    if frame is not None:
        db.execute("UPDATE sheets SET show_frame = ? WHERE id = ?", (1 if frame else 0, sheet_id))
    db.commit()


def under_block(sheet_id: int) -> list[str]:
    """What lies under the sheet's title block: item designations, and "n wires" (by their points)."""
    row = db.fetchone("SELECT page_width_mm, page_height_mm, show_title_block FROM sheets WHERE id = ?", (sheet_id,))
    if row is None or not row["show_title_block"]:
        return []
    from app.database.revisions import table_height
    used = layout_on(row["page_width_mm"], row["page_height_mm"], layout())
    left, top, right, bottom = block_rect(row["page_width_mm"], row["page_height_mm"], used)
    if used == STANDARD:
        top -= table_height()                     # the revision table on it is part of it
    names = [r["designation"] or "an item" for r in db.fetchall(
        "SELECT ci.designation FROM placements p JOIN component_instances ci ON ci.id = p.instance_id "
        "WHERE p.sheet_id = ? AND p.x_mm > ? AND p.x_mm < ? AND p.y_mm > ? AND p.y_mm < ? ORDER BY ci.designation",
        (sheet_id, left, right, top, bottom))]
    names += [r["label"] or "a harness node" for r in db.fetchall(
        "SELECT label FROM harness_nodes WHERE sheet_id = ? AND x_mm > ? AND x_mm < ? AND y_mm > ? AND y_mm < ?",
        (sheet_id, left, right, top, bottom))]
    import json
    wires = 0
    for r in db.fetchall("SELECT points_json FROM wire_segments WHERE sheet_id = ?", (sheet_id,)):
        try:
            points = json.loads(r["points_json"])
        except (TypeError, ValueError):
            continue
        if any(left < p[0] < right and top < p[1] < bottom for p in points):
            wires += 1
    if wires:
        names.append(f"{wires} wire{'s' if wires != 1 else ''}")
    return names


def is_empty(sheet_id: int) -> bool:
    """Nothing is drawn on the sheet (it can be turned, §156)."""
    return not any(db.fetchone(f"SELECT 1 FROM {table} WHERE sheet_id = ? LIMIT 1", (sheet_id,))
                   for table in ("placements", "wire_segments", "net_labels", "junctions", "cable_markers",
                                 "harness_nodes", "harness_segments", "accessory_placements", "wiring_tables"))


def item_count(sheet_id: int) -> int:
    total = 0
    for table in ("placements", "wire_segments", "net_labels", "junctions", "cable_markers",
                  "harness_nodes", "harness_segments", "accessory_placements", "wiring_tables"):
        row = db.fetchone(f"SELECT COUNT(*) AS n FROM {table} WHERE sheet_id = ?", (sheet_id,))
        total += row["n"] if row else 0
    return total


def make_landscape(sheet_id: int) -> None:
    """Turn a portrait sheet (§156): only while nothing is drawn on it."""
    row = db.fetchone("SELECT name, page_width_mm, page_height_mm FROM sheets WHERE id = ?", (sheet_id,))
    if row is None:
        raise ValueError("That sheet no longer exists.")
    if row["page_width_mm"] >= row["page_height_mm"]:
        raise ValueError(f"{row['name']} is landscape already.")
    if not is_empty(sheet_id):
        n = item_count(sheet_id)
        raise ValueError(f"{row['name']} has {n} item{'s' if n != 1 else ''} — move them to another sheet first "
                         "(a sheet can only be turned while it is empty).")
    db.execute("UPDATE sheets SET page_width_mm = ?, page_height_mm = ? WHERE id = ?",
               (row["page_height_mm"], row["page_width_mm"], sheet_id))
    db.commit()
