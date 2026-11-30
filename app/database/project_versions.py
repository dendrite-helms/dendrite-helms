# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — project versions (Phase 11c part 3, design log §162 point 8b).

Sheets are released one by one during the day (revisions.py). A **project
version** (V1, V2 … — a numbering of its own) is the project as a whole at
one moment: Release Project Version releases every draft and every changed
sheet, each with its next revision, and records the **baseline** — every
sheet's revision then (V3 = sheet 1 rev C, sheet 2 rev B …). Unchanged sheets
keep their revision. The sheets' title blocks do not show the project
version; the package's cover and sheet index do.

The numbering is one pattern of the revision scheme's kind ("V{N}",
"{N}.{N}" …), stored in the project setting `version_scheme`.

Qt-free. Refusals are ValueError in the UI's words.
"""

from __future__ import annotations

import datetime
import json
from dataclasses import dataclass, field

from app.database import revision_scheme as rs
from app.database import revisions
from app.database.connection import db

DEFAULT_PATTERN = "V{N}"
_KEY = "version_scheme"
_STAGE_NAME = "Project versions"


# ── Numbering ────────────────────────────────────────────────────────────────

def scheme() -> rs.Stage:
    """The pattern project versions are numbered by."""
    default = rs.Stage(_STAGE_NAME, DEFAULT_PATTERN)
    try:
        data = json.loads(str(db.get_project_setting(_KEY, "") or "{}"))
        stage = rs.Stage(_STAGE_NAME, str(data["pattern"]), [int(v) for v in data.get("starts") or []])
        rs.check_stage(stage)
    except (KeyError, TypeError, ValueError):          # SchemeError is a ValueError
        return default
    return stage


def check_pattern(pattern: str, starts: list[int] | None = None) -> rs.Stage:
    """The stage a pattern makes; SchemeError says why it cannot be used."""
    stage = rs.Stage(_STAGE_NAME, pattern.strip(), list(starts or []))
    rs.check_stage(stage)
    if not stage.counters():
        raise rs.SchemeError("A version pattern needs a counter: {N}, {NN}, {L} …")
    return stage


def set_scheme(pattern: str, starts: list[int] | None = None) -> None:
    stage = check_pattern(pattern, starts)
    db.set_project_setting(_KEY, json.dumps({"pattern": stage.pattern, "starts": list(stage.starts)}))


# ── Versions ─────────────────────────────────────────────────────────────────

@dataclass
class Line:
    """One sheet in a baseline."""
    sheet_id: int
    number: str
    name: str
    revision: str               # "" = the sheet was a draft (only in a baseline from outside the dialog)
    released: bool = False      # released with this version (else it kept its revision)

    @property
    def label(self) -> str:
        return f"{self.number}  {self.name}" if self.number else self.name


@dataclass
class Version:
    id: int
    version: str
    date: str
    released_by: str
    description: str
    counters: list[int] = field(default_factory=list)
    baseline: list[Line] = field(default_factory=list)

    @property
    def folder_name(self) -> str:
        """Its folder in Exports/Released: "V3 – 2026-11-14"."""
        return f"{_safe(self.version)} – {self.date[:10]}"


def _safe(name: str) -> str:
    return "".join("-" if ch in '/\\:*?"<>|' else ch for ch in name).strip() or "version"


def history() -> list[Version]:
    """The project's versions, oldest first."""
    out = []
    for r in db.fetchall("SELECT id, version, released_on, released_by, description, counters_json, baseline_json "
                         "FROM project_versions ORDER BY id"):
        try:
            counters = [int(v) for v in json.loads(r["counters_json"] or "[]")]
        except (TypeError, ValueError):
            counters = []
        try:
            lines = [Line(int(b["sheet_id"]), str(b.get("number") or ""), str(b.get("name") or ""),
                          str(b.get("revision") or ""), bool(b.get("released")))
                     for b in json.loads(r["baseline_json"] or "[]")]
        except (TypeError, ValueError, KeyError):
            lines = []
        out.append(Version(r["id"], r["version"], r["released_on"] or "", r["released_by"] or "",
                           r["description"] or "", counters, lines))
    return out


def current() -> Version | None:
    """The last version released (None before the first)."""
    versions = history()
    return versions[-1] if versions else None


def exists(version_id: int, version: str) -> bool:
    """This version is (still) in the project — not undone since."""
    return db.fetchone("SELECT 1 FROM project_versions WHERE id = ? AND version = ?",
                       (version_id, version)) is not None


def propose(level: int | None = None) -> tuple[str, list[int]]:
    """The next version: (text, counters). level: which counter steps (None: the last)."""
    stage = scheme()
    versions = history()
    used = {v.version for v in versions}
    last = versions[-1].counters if versions else []
    new = rs.step(stage, last, level) if last else rs.first(stage)
    for _ in range(500):                        # skip what was typed by hand earlier
        text = rs.render(stage, new)
        if text not in used:
            return text, new
        new = rs.step(stage, new)
    raise rs.SchemeError("No free version found in this pattern.")


def sheet_order() -> list[int]:
    """Every sheet's id as the Sheet tree lists them, folder by folder."""
    folders = [dict(r) for r in db.fetchall("SELECT id, parent_id, order_index FROM sheet_folders")]
    sheets = [dict(r) for r in db.fetchall("SELECT id, folder_id, order_index FROM sheets")]
    folder_ids = {f["id"] for f in folders}

    def below(parent: int | None) -> list[int]:
        nodes = [(f["order_index"], 0, f["id"]) for f in folders
                 if (f["parent_id"] if f["parent_id"] in folder_ids else None) == parent]
        nodes += [(s["order_index"], 1, s["id"]) for s in sheets
                  if (s["folder_id"] if s["folder_id"] in folder_ids else None) == parent]
        out: list[int] = []
        for _order, is_sheet, ident in sorted(nodes):
            out += [ident] if is_sheet else below(ident)
        return out

    return below(None)


def to_release() -> list[revisions.Status]:
    """The sheets a version releases now — drafts and changed ones — in the Sheet tree's order."""
    return [st for st in (revisions.status(sid) for sid in sheet_order()) if not st.released or st.changed]


def baseline(released: set[int] | None = None) -> list[Line]:
    """Every sheet's revision as it is now."""
    released = released or set()
    rows = {r["id"]: r for r in db.fetchall("SELECT id, name, COALESCE(number, '') AS number, revision FROM sheets")}
    return [Line(sid, (rows[sid]["number"] or "").strip(), rows[sid]["name"], (rows[sid]["revision"] or "").strip(),
                 sid in released) for sid in sheet_order() if sid in rows]


def release(description: str, released_by: str = "", version: str | None = None,
            sheet_revisions: dict[int, str] | None = None, level: int | None = None,
            date: str | None = None) -> tuple[Version, list[revisions.Release]]:
    """
    Release a project version: every draft and changed sheet gets its next
    revision (or the one given for it in sheet_revisions), with the version's
    description; the version and its baseline are recorded. Everything is
    checked before anything is released.
    """
    description = " ".join((description or "").split())
    if not description:
        raise ValueError("A project version needs a description.")
    if len(description) > revisions.MAX_DESCRIPTION:
        raise ValueError(f"The description can be at most {revisions.MAX_DESCRIPTION} characters long.")
    proposed, counters = propose(level)
    stage = scheme()
    text = " ".join((version or "").split()) or proposed
    if len(text) > rs.MAX_REVISION_LENGTH:
        raise ValueError(f"A version can be at most {rs.MAX_REVISION_LENGTH} characters long.")
    versions = history()
    if text in {v.version for v in versions}:
        raise ValueError(f"The project already has a version {text}.")
    if text != proposed:                        # typed by hand: carry on from it where it fits the pattern
        fitted = rs.match(stage, text)
        counters = fitted if fitted is not None else (versions[-1].counters if versions else [])
    typed = {sid: " ".join(rev.split()) for sid, rev in (sheet_revisions or {}).items() if rev and rev.strip()}
    sheets = to_release()
    names = {r["id"]: r["name"] for r in db.fetchall("SELECT id, name FROM sheets")}
    for st in sheets:
        rev = typed.get(st.sheet_id)
        if rev is None:
            revisions.propose(st.sheet_id)      # a list that has run out is said before anything is released
            continue
        if len(rev) > rs.MAX_REVISION_LENGTH:
            raise ValueError(f"A revision can be at most {rs.MAX_REVISION_LENGTH} characters long.")
        if rev in {r.revision for r in revisions.history(st.sheet_id)}:
            raise ValueError(f"{names.get(st.sheet_id, 'A sheet')} has been released as {rev} before — "
                             "a revision is used once per sheet.")
    date = date or datetime.date.today().isoformat()
    by = " ".join((released_by or "").split())
    done = [revisions.release(st.sheet_id, description, by, typed.get(st.sheet_id), date=date) for st in sheets]
    lines = baseline({r.sheet_id for r in done})
    vid = db.lastrowid(
        "INSERT INTO project_versions (version, released_on, released_by, description, counters_json, "
        "baseline_json) VALUES (?, ?, ?, ?, ?, ?)",
        (text, date, by, description, json.dumps(counters),
         json.dumps([{"sheet_id": b.sheet_id, "number": b.number, "name": b.name, "revision": b.revision,
                      "released": b.released} for b in lines], ensure_ascii=False)))
    db.commit()
    return Version(vid, text, date, by, description, counters, lines), done
