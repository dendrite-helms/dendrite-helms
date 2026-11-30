# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — sheet revisions (Phase 11b, design log §156, §160).

Each sheet carries its own revision. A sheet that was never released is a
draft ("–"). **Release Revision** gives it the next revision of the
project's numbering scheme (revision_scheme.py) and records, with the date,
who released it and what changed, a **snapshot of what the sheet shows**.
A released sheet is **changed** when what it shows now differs from that
snapshot — whatever caused it, on whichever sheet or panel (the user's
option B): an edit on the sheet, a wire type changed on another sheet, an
item renamed in the Device Tree, a component changed in the library.
Putting things back (undo, or by hand) makes it unchanged again, and the
difference says what changed.

What counts is a project setting (count_settings): drawing changes always;
wires, item names, library, the sheet's own fields, zone references and
text sizes by default; the project's title block fields and the sheet count
by default not.

Saving never releases. With "Lock released sheets" on, a released sheet is
not edited on the canvas until Start Next Revision.

Qt-free. Refusals are ValueError in the UI's words.
"""

from __future__ import annotations

import datetime
import json
from dataclasses import dataclass, field

from app.database import revision_scheme as rs
from app.database.connection import db

DRAFT_MARK = "–"
CHANGED_MARK = "●"
TABLE_ROWS = 3                  # the revision table on the sheet: always this many rows, the last releases (§161)
ROW_MM = 6.0                    # … each this high, under a header row of the same height
MAX_DESCRIPTION = 200

# What counts as a change: key → (the tick's text, on by default). "drawing" always counts.
COUNTS: dict[str, tuple[str, bool]] = {
    "wires": ("Wire type, wire ID and net name — also when changed on another sheet or in a panel", True),
    "items": ("Item designations renamed, devices' values and test contacts' pins", True),
    "library": ("Library changes that show: component name, part number, pins", True),
    "sheet_fields": ("The sheet's own title block fields, its name and its number", True),
    "zones": ("Zone references on sheet ports (\"3.F8\")", True),
    "text": ("Text size and symbol layout", True),
    "markups": ("Markups: shapes and text drawn on the sheet, and whether they are shown", True),
    "project_fields": ("Project fields in the title block: project name, company, customer, logo …", False),
    "sheet_count": ("The sheet count (\"3 of 19\")", False),
}
ALWAYS = "drawing"


# ── Settings ────────────────────────────────────────────────────────────────

def scheme() -> rs.Scheme:
    raw = db.get_project_setting("revision_scheme", "")
    if not raw:
        return rs.Scheme()
    try:
        return rs.Scheme.from_dict(json.loads(raw))
    except (TypeError, ValueError):
        return rs.Scheme()


def set_scheme(new: rs.Scheme) -> None:
    rs.check(new)
    db.set_project_setting("revision_scheme", json.dumps(new.to_dict()))


def count_settings() -> dict[str, bool]:
    """Which kinds of change count towards a revision in this project."""
    out = {key: default for key, (_text, default) in COUNTS.items()}
    try:
        stored = json.loads(db.get_project_setting("revision_counts", "") or "{}")
    except (TypeError, ValueError):
        stored = {}
    for key in out:
        if isinstance(stored, dict) and key in stored:
            out[key] = bool(stored[key])
    return out


def set_count_settings(values: dict[str, bool]) -> None:
    now = count_settings()
    now.update({k: bool(v) for k, v in values.items() if k in COUNTS})
    db.set_project_setting("revision_counts", json.dumps(now))


def locking() -> bool:
    return str(db.get_project_setting("lock_released_sheets", "0")) == "1"


def set_locking(on: bool) -> None:
    db.set_project_setting("lock_released_sheets", "1" if on else "0")


def release_pdf() -> bool:
    """Write a PDF when releasing a single sheet (§162 point 8a) — off unless the project says so."""
    return str(db.get_project_setting("release_sheet_pdf", "0")) == "1"


def set_release_pdf(on: bool) -> None:
    db.set_project_setting("release_sheet_pdf", "1" if on else "0")


def exists(release_id: int, revision: str) -> bool:
    """This release is (still) in the project — not undone since."""
    return db.fetchone("SELECT 1 FROM sheet_revisions WHERE id = ? AND revision = ?",
                       (release_id, revision)) is not None


# ── What a sheet shows ──────────────────────────────────────────────────────
# {key: [label, {aspect: [category, value]}]} — key names the thing (stable ids),
# label is what the user calls it, each aspect one thing about it that shows.

def _r(value) -> float:
    return round(float(value or 0), 2)


def _wire_labels() -> dict[int, str]:
    from app.database.wires import wire_label
    return {r["id"]: wire_label(r["wire_number"]) for r in db.fetchall(
        "SELECT id, wire_number FROM wire_connections WHERE wire_number IS NOT NULL")}


_zones_cache: tuple[tuple, dict] | None = None


def _port_zones() -> dict[str, list[tuple[int, str]]]:
    """
    port name → [(sheet id, "3.F8")] for every sheet port of the project, in
    the Sheet tree's order — what net_queries.port_references shows beside a
    port, read once per change of the project instead of once per port.
    """
    global _zones_cache
    from app.database import net_queries as nq
    key = (db.generation, db.conn.total_changes)
    if _zones_cache is not None and _zones_cache[0] == key:
        return _zones_cache[1]
    out: dict[str, list[tuple[int, str]]] = {}
    for s in db.fetchall("SELECT id, name, number, page_width_mm, page_height_mm FROM sheets "
                         "ORDER BY order_index, id"):
        from app.database import company_frames as _cf
        frame = _cf.frame_of(s["page_width_mm"], s["page_height_mm"])      # the company's zones too (§164)
        for port in nq.get_sheet_ports_for_sheet(s["id"]):
            number = (s["number"] or "").strip()
            out.setdefault(port.port_name, []).append(
                (s["id"], f"{number or s['name']}.{frame.zone_of(port.x, port.y)}"))
    _zones_cache = (key, out)
    return out


def _value_shown(instance_id: int) -> str:
    from app.database import item_values
    v = item_values.of_item(instance_id)
    return v.shown if v is not None else ""


def _pin_shown(instance_id: int) -> str:
    from app.database.contacts import shown_pin
    return shown_pin(instance_id)


def _markup_snapshot(sheet_id: int, shown: bool, put) -> None:
    """Markups (§182): each one's place and look; only when the sheet has any (older releases have none)."""
    from app.database import markup_queries as mq
    markups = mq.get_markups(sheet_id)
    if not markups:
        return
    put("markups", "Markups", shown=("markups", "yes" if shown else "no"))
    for m in markups:
        look = f"{m.colour} {m.line}{' dashed' if m.dashed else ''}{' filled' if m.fill else ''}"
        if m.kind == "text":
            look = f"{m.colour} {m.text_mm:g} mm{' bold' if m.bold else ''} {_r(m.angle)}°"
        put(f"markup:{m.id}", m.words,
            position=("markups", f"{_r(m.x1)}, {_r(m.y1)} – {_r(m.x2)}, {_r(m.y2)}"),
            look=("markups", look), **({"text": ("markups", m.text)} if m.kind == "text" else {}))


def snapshot(sheet_id: int) -> dict:
    """Everything the sheet shows, in all categories (the settings choose what is compared)."""
    import hashlib

    from app.database import net_queries as nq
    from app.database import title_block as tb
    sheet = db.fetchone("SELECT * FROM sheets WHERE id = ?", (sheet_id,))
    if sheet is None:
        return {}
    snap: dict = {}

    def put(key: str, label: str, **aspects) -> None:
        snap[key] = [label, {name: [cat, value] for name, (cat, value) in aspects.items()}]

    fields = tb.sheet_fields(sheet_id)
    put("sheet", "The sheet",
        **{"page size": (ALWAYS, f"{_r(sheet['page_width_mm'])} × {_r(sheet['page_height_mm'])} mm"),
           "title block shown": (ALWAYS, "yes" if sheet["show_title_block"] else "no"),
           "frame shown": (ALWAYS, "yes" if sheet["show_frame"] else "no"),
           "name": ("sheet_fields", sheet["name"] or ""),
           "number": ("sheet_fields", (sheet["number"] or "").strip()),
           "text size": ("text", str(sheet["text_scale"] or "")),
           **{tb.FIELD_WORDS[f]: ("sheet_fields", fields[f]) for f in tb.SHEET_FIELDS}})
    order = [r["id"] for r in db.fetchall("SELECT id FROM sheets ORDER BY order_index, id")]
    put("count", "The sheet",
        count=("sheet_count", f"{order.index(sheet_id) + 1 if sheet_id in order else 0} of {len(order)}"))
    info = db.fetchone("SELECT name FROM project_info WHERE id = 1")
    logo = str(db.get_project_setting("company_logo_png", "") or "")
    put("project", "The project",
        name=("project_fields", info["name"] if info else ""),
        **{"title block layout": ("project_fields", tb.layout())},
        logo=("project_fields", hashlib.sha1(logo.encode()).hexdigest()[:10] if logo else ""),
        **{tb.FIELD_WORDS[f]: ("project_fields", v) for f, v in tb.project_fields().items()})

    _markup_snapshot(sheet_id, bool(sheet["show_markups"]), put)
    wires = _wire_labels()
    if sheet["sheet_type"] == "harness":
        _harness_snapshot(sheet_id, put, wires)
        return snap

    # Items drawn here: where, what they are called, what the library says they are.
    for r in db.fetchall(
            "SELECT p.id, p.instance_id, p.x_mm, p.y_mm, p.rotation_deg, p.mirror_x, p.mirror_y, "
            "p.width_override_mm, p.height_override_mm, p.pin_layout_json, ci.designation, c.id AS comp_id, "
            "c.name AS comp, c.part_number, c.component_type, c.symbol_layout_id "
            "FROM placements p JOIN component_instances ci ON ci.id = p.instance_id "
            "JOIN components c ON c.id = ci.component_id WHERE p.sheet_id = ?", (sheet_id,)):
        if r["component_type"] == "splice":
            pins = ""                               # a splice's ports follow its wires
        else:
            pins = ", ".join(f"{p['pin_number']} {p['pin_name'] or ''}".strip() for p in db.fetchall(
                "SELECT pin_number, pin_name FROM pins WHERE component_id = ? AND instance_id IS NULL ORDER BY id",
                (r["comp_id"],)))
        put(f"item:{r['id']}", r["designation"] or "an item",
            position=(ALWAYS, f"{_r(r['x_mm'])}, {_r(r['y_mm'])}"),
            turned=(ALWAYS, f"{_r(r['rotation_deg'])}°{' mirrored' if r['mirror_x'] else ''}"
                            f"{' flipped' if r['mirror_y'] else ''}"),
            size=(ALWAYS, f"{r['width_override_mm'] or ''} × {r['height_override_mm'] or ''}"),
            **{"pin layout": (ALWAYS, r["pin_layout_json"] or ""),
               "designation": ("items", r["designation"] or ""),
               "component": ("library", r["comp"] or ""),
               "part number": ("library", r["part_number"] or ""),
               "pins": ("library", pins),
               "symbol layout": ("text", str(r["symbol_layout_id"] or "")),
               # Its value as drawn (§175) — only when it has one, so sheets released before are unchanged.
               **({"value": ("items", shown)} if (shown := _value_shown(r["instance_id"])) else {}),
               # A test contact's pin as drawn (§176) — only when shown, as the value.
               **({"pin": ("items", pin)} if (pin := _pin_shown(r["instance_id"])) else {})})

    # Wires: their path, and what is written beside them.
    for r in db.fetchall(
            "SELECT ws.id, ws.points_json, wc.id AS conn, n.name AS net, c.name AS wire_type "
            "FROM wire_segments ws LEFT JOIN wire_connections wc ON wc.id = ws.connection_id "
            "LEFT JOIN nets n ON n.id = wc.net_id LEFT JOIN components c ON c.id = wc.wire_type_id "
            "WHERE ws.sheet_id = ?", (sheet_id,)):
        label = wires.get(r["conn"] or 0) or "A wire"
        try:
            path = "; ".join(f"{_r(p[0])}, {_r(p[1])}" for p in json.loads(r["points_json"]))
        except (TypeError, ValueError, IndexError):
            path = ""
        put(f"wire:{r['id']}", label, path=(ALWAYS, path),
            **{"wire ID": ("wires", wires.get(r["conn"] or 0, "")),
               "wire type": ("wires", r["wire_type"] or ""),
               "net": ("wires", r["net"] or "")})

    for lab in nq.get_net_labels_for_sheet(sheet_id):
        put(f"label:{lab.id}", "A net label",
            position=(ALWAYS, f"{_r(lab.x)}, {_r(lab.y)}"), turned=(ALWAYS, f"{_r(lab.rotation)}°"),
            **{"shows wire info": (ALWAYS, "yes" if lab.show_info else "no"),
               "text size": ("text", str(lab.text_scale or ""))})
    zone_refs = _port_zones()
    for port in nq.get_sheet_ports_for_sheet(sheet_id):
        zones = ", ".join(ref for other, ref in zone_refs.get(port.port_name, []) if other != sheet_id)
        put(f"port:{port.id}", f"Sheet port {port.port_name}",
            position=(ALWAYS, f"{_r(port.x)}, {_r(port.y)}"), turned=(ALWAYS, f"{_r(port.rotation)}°"),
            name=(ALWAYS, port.port_name), direction=(ALWAYS, port.direction), shows=(ALWAYS, port.shows),
            net=("wires", port.net_name), **{"zone reference": ("zones", zones),
                                             "text size": ("text", str(port.text_scale or ""))})
    for jid, x, y in nq.get_junctions(sheet_id):
        put(f"junction:{jid}", "A junction", position=(ALWAYS, f"{_r(x)}, {_r(y)}"))
    for r in db.fetchall("SELECT m.id, m.x_mm, m.y_mm, c.cable_number FROM cable_markers m "
                         "JOIN cables c ON c.id = m.cable_id WHERE m.sheet_id = ?", (sheet_id,)):
        put(f"marker:{r['id']}", f"Cable marker C{r['cable_number']:03d}",
            position=(ALWAYS, f"{_r(r['x_mm'])}, {_r(r['y_mm'])}"))
    return snap


def _harness_snapshot(sheet_id: int, put, wires: dict[int, str]) -> None:
    for r in db.fetchall(
            "SELECT n.id, n.node_type, n.label, n.x_mm, n.y_mm, n.position, n.instance_id, ci.designation "
            "FROM harness_nodes n LEFT JOIN component_instances ci ON ci.id = n.instance_id "
            "WHERE n.sheet_id = ?", (sheet_id,)):
        label = r["designation"] or r["label"] or f"A {r['node_type']}"
        aspects = {"position": (ALWAYS, f"{_r(r['x_mm'])}, {_r(r['y_mm'])}"),
                   "place on its segment": (ALWAYS, str(_r(r["position"])) if r["position"] is not None else ""),
                   "designation": ("items", r["designation"] or r["label"] or "")}
        if r["instance_id"] is not None:           # the wires on it: its wiring table shows them
            rows = db.fetchall(
                "SELECT wc.id, n.name AS net, c.name AS wire_type FROM wire_connections wc "
                "LEFT JOIN nets n ON n.id = wc.net_id LEFT JOIN components c ON c.id = wc.wire_type_id "
                "WHERE wc.from_instance_id = ? OR wc.to_instance_id = ? ORDER BY wc.id",
                (r["instance_id"], r["instance_id"]))
            aspects["wires"] = ("wires", "; ".join(sorted(
                f"{wires.get(w['id'], '')} {w['wire_type'] or ''} {w['net'] or ''}".strip() for w in rows)))
        put(f"node:{r['id']}", label, **aspects)
    for r in db.fetchall("SELECT id, label, length_mm, points_json, parent_id, from_node_id, to_node_id "
                         "FROM harness_segments WHERE sheet_id = ?", (sheet_id,)):
        put(f"segment:{r['id']}", f"Segment {r['label'] or ''}".strip(),
            length=(ALWAYS, "" if r["length_mm"] is None else f"{_r(r['length_mm'])} mm"),
            route=(ALWAYS, f"{r['from_node_id']}→{r['to_node_id']} {r['parent_id'] or ''} {r['points_json'] or ''}"),
            name=(ALWAYS, r["label"] or ""))
    for r in db.fetchall(
            "SELECT a.*, c.name AS comp FROM accessory_placements a JOIN components c ON c.id = a.component_id "
            "WHERE a.sheet_id = ?", (sheet_id,)):
        row = dict(r)
        name = row.pop("comp")
        for skip in ("id", "sheet_id", "harness_id"):
            row.pop(skip, None)
        put(f"accessory:{r['id']}", f"Accessory {name}", placing=(ALWAYS, json.dumps(row, sort_keys=True)),
            component=("library", name))
    for r in db.fetchall("SELECT id, node_id, x_mm, y_mm, scale, columns FROM wiring_tables WHERE sheet_id = ?",
                         (sheet_id,)):
        put(f"table:{r['id']}", "A wiring table", position=(ALWAYS, f"{_r(r['x_mm'])}, {_r(r['y_mm'])}"),
            size=(ALWAYS, str(_r(r["scale"]))), columns=(ALWAYS, r["columns"] or ""))


def differences(old: dict, new: dict, counts: dict[str, bool] | None = None) -> list[str]:
    """What changed between two snapshots, in the kinds that count: ["W012: wire type FLRY 0.5 → FLRY 0.75", …]."""
    counts = count_settings() if counts is None else counts

    def on(category: str) -> bool:
        return category == ALWAYS or counts.get(category, False)

    def drawn(entry) -> bool:                      # the thing itself is part of the drawing
        return any(cat == ALWAYS or (cat == "markups" and on(cat)) for cat, _v in entry[1].values())

    out: list[str] = []
    for key in sorted(set(old) | set(new), key=_sort_key):
        before, after = old.get(key), new.get(key)
        if before is None or after is None:
            entry = after or before
            if entry is not None and drawn(entry):
                out.append(f"{entry[0]} {'added' if before is None else 'removed'}")
            continue
        label = after[0]
        for aspect in list(after[1]) + [a for a in before[1] if a not in after[1]]:
            cat_a, val_a = after[1].get(aspect, [None, ""])
            cat_b, val_b = before[1].get(aspect, [cat_a, ""])
            category = cat_a or cat_b
            if val_a == val_b or not on(category):
                continue
            if aspect in ("position", "path", "route", "placing"):
                out.append(f"{label} moved")
            elif aspect in ("turned", "size", "pin layout", "logo", "pins", "columns", "wires", "symbol layout",
                            "place on its segment"):
                out.append(f"{label}: {aspect} changed")
            else:
                out.append(f"{label}: {aspect} {val_b or '(none)'} → {val_a or '(none)'}")
    return list(dict.fromkeys(out))


def _sort_key(key: str) -> tuple:
    kind, _sep, rest = key.partition(":")
    order = ("sheet", "project", "count", "item", "node", "wire", "segment", "port", "label", "junction",
             "marker", "accessory", "table")
    return (order.index(kind) if kind in order else len(order), int(rest) if rest.isdigit() else 0)


# ── Releases ────────────────────────────────────────────────────────────────

@dataclass
class Release:
    id: int
    sheet_id: int
    revision: str
    date: str
    released_by: str
    description: str
    stage: str
    counters: list[int] = field(default_factory=list)


def history(sheet_id: int) -> list[Release]:
    """A sheet's releases, oldest first."""
    out = []
    for r in db.fetchall("SELECT id, sheet_id, revision, released_on, released_by, description, stage, counters_json "
                         "FROM sheet_revisions WHERE sheet_id = ? ORDER BY id", (sheet_id,)):
        try:
            counters = [int(v) for v in json.loads(r["counters_json"] or "[]")]
        except (TypeError, ValueError):
            counters = []
        out.append(Release(r["id"], r["sheet_id"], r["revision"], r["released_on"] or "", r["released_by"] or "",
                           r["description"] or "", r["stage"] or "", counters))
    return out


def table_rows(sheet_id: int) -> list[Release]:
    """The releases the sheet's revision table shows: the last few, the newest last."""
    return history(sheet_id)[-TABLE_ROWS:]


def table_height(sheet_id: int | None = None) -> float:
    """
    How high the revision table above the standard title block is: a header
    and its rows, always — empty until releases fill them, so the room is kept
    from the start and a release never covers what is drawn (§161).
    """
    return (TABLE_ROWS + 1) * ROW_MM


@dataclass
class Status:
    sheet_id: int
    revision: str = ""              # "" = a draft, never released
    changed: bool = False           # released, and what it shows differs from the release
    changes: list[str] = field(default_factory=list)
    locked: bool = False            # locking is on and the next revision has not been started

    @property
    def released(self) -> bool:
        return bool(self.revision)

    @property
    def shown(self) -> str:
        """What the title block's Rev. box says: "–", "B", "B ●"."""
        if not self.revision:
            return DRAFT_MARK
        return f"{self.revision} {CHANGED_MARK}" if self.changed else self.revision

    @property
    def text(self) -> str:
        if not self.revision:
            return "Draft — not released yet"
        if self.changed:
            return f"Changed since {self.revision}"
        return f"Released as {self.revision}" + (" — locked" if self.locked else "")


_cache: dict[tuple, Status] = {}


def status(sheet_id: int) -> Status:
    """A sheet's revision, and whether (and how) it has changed since its release."""
    key = (db.generation, db.conn.total_changes, sheet_id)
    if key in _cache:
        return _cache[key]
    if len(_cache) > 400:
        _cache.clear()
    row = db.fetchone("SELECT revision, revision_open FROM sheets WHERE id = ?", (sheet_id,))
    out = Status(sheet_id, (row["revision"] or "").strip() if row else "")
    if out.revision:
        last = db.fetchone("SELECT snapshot_json FROM sheet_revisions WHERE sheet_id = ? ORDER BY id DESC LIMIT 1",
                           (sheet_id,))
        try:
            released = json.loads(last["snapshot_json"]) if last and last["snapshot_json"] else None
        except (TypeError, ValueError):
            released = None
        if released is not None:
            out.changes = differences(released, snapshot(sheet_id))
            out.changed = bool(out.changes)
        out.locked = locking() and not (row["revision_open"] if row else 0)
    _cache[(db.generation, db.conn.total_changes, sheet_id)] = out
    return out


def position(sheet_id: int) -> tuple[int, list[int]]:
    """Where the sheet is in the numbering scheme: (stage index, counters); (0, []) before its first release."""
    releases = history(sheet_id)
    if not releases:
        return 0, []
    last = releases[-1]
    stages = scheme().stages
    index = next((i for i, s in enumerate(stages) if s.name == last.stage), 0)
    return index, list(last.counters)


def propose(sheet_id: int, stage_index: int | None = None, level: int | None = None) -> tuple[str, int, list[int]]:
    """
    The sheet's next revision: (revision, stage index, counters). stage_index:
    another stage than the sheet's (it starts there at that stage's first
    revision); level: which counter steps (None: the last — a minor change).
    Raises SchemeError when a typed list has run out.
    """
    stages = scheme().stages
    current, counters = position(sheet_id)
    released = bool(history(sheet_id))
    index = current if stage_index is None else max(0, min(stage_index, len(stages) - 1))
    stage = stages[index]
    if not released or index != current or not counters:
        new = rs.first(stage)
    else:
        new = rs.step(stage, counters, level)
    used = {r.revision for r in history(sheet_id)}
    for _ in range(500):                           # skip what was typed by hand earlier
        text = rs.render(stage, new)
        if text not in used:
            return text, index, new
        new = rs.step(stage, new)
    raise rs.SchemeError("No free revision found in this stage.")


def release(sheet_id: int, description: str, released_by: str = "", revision: str | None = None,
            stage_index: int | None = None, level: int | None = None, date: str | None = None) -> Release:
    """
    Release the sheet: its next revision (or the one typed), with the date,
    who and what changed, and the snapshot later changes are measured against.
    Refused for a released sheet that has not changed, an empty description
    and a revision the sheet has had before.
    """
    row = db.fetchone("SELECT name FROM sheets WHERE id = ?", (sheet_id,))
    if row is None:
        raise ValueError("That sheet no longer exists.")
    now = status(sheet_id)
    if now.released and not now.changed:
        raise ValueError(f"{row['name']} has not changed since {now.revision} — there is nothing to release.")
    description = " ".join((description or "").split())
    if not description:
        raise ValueError("A release needs a description of what changed.")
    if len(description) > MAX_DESCRIPTION:
        raise ValueError(f"The description can be at most {MAX_DESCRIPTION} characters long.")
    proposed, index, counters = propose(sheet_id, stage_index, level)
    stage = scheme().stages[index]
    text = " ".join((revision or "").split()) or proposed
    if len(text) > rs.MAX_REVISION_LENGTH:
        raise ValueError(f"A revision can be at most {rs.MAX_REVISION_LENGTH} characters long.")
    if text in {r.revision for r in history(sheet_id)}:
        raise ValueError(f"{row['name']} has been released as {text} before — a revision is used once per sheet.")
    if text != proposed:
        # Typed by hand: carry on from it where it fits the stage, else from where the scheme was.
        fitted = rs.match(stage, text)
        counters = fitted if fitted is not None else position(sheet_id)[1]
    date = date or datetime.date.today().isoformat()
    db.execute("UPDATE sheets SET revision = ?, revision_open = 0 WHERE id = ?", (text, sheet_id))
    db.commit()
    rid = db.lastrowid(
        "INSERT INTO sheet_revisions (sheet_id, revision, released_on, released_by, description, stage, "
        "counters_json, snapshot_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (sheet_id, text, date, " ".join((released_by or "").split()), description, stage.name,
         json.dumps(counters), ""))
    # The snapshot is taken with the new revision in place, so the release itself is not a change.
    db.execute("UPDATE sheet_revisions SET snapshot_json = ? WHERE id = ?", (json.dumps(snapshot(sheet_id)), rid))
    db.commit()
    return Release(rid, sheet_id, text, date, released_by, description, stage.name, counters)


def start_next(sheet_id: int) -> None:
    """Start Next Revision: a locked, released sheet can be edited again (it stays its revision until released)."""
    db.execute("UPDATE sheets SET revision_open = 1 WHERE id = ?", (sheet_id,))
    db.commit()


def lock_refusal(sheet_id: int) -> str:
    """Why this sheet cannot be edited now ("" = it can): released, and locking is on."""
    now = status(sheet_id)
    if not now.locked:
        return ""
    row = db.fetchone("SELECT name FROM sheets WHERE id = ?", (sheet_id,))
    return (f"{row['name'] if row else 'This sheet'} is released as {now.revision} and locked: "
            "Sheet → Start Next Revision to change it.")


def releasable() -> list[Status]:
    """The sheets that can be released now: drafts and changed ones, in the Sheet tree's order."""
    out = []
    for r in db.fetchall("SELECT id FROM sheets ORDER BY order_index, id"):
        now = status(r["id"])
        if not now.released or now.changed:
            out.append(now)
    return out
