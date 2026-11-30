# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — settings files and project templates (design log §179).

A settings file (".dhsettings", readable JSON) holds up to three groups, each
ticked when exporting and again when importing:

    standards   the project's standards: grids, text size, wire-type checking,
                ambient temperature, BOM length unit, allowances, revision and
                version patterns, locking, release outputs, publications …
                (every project setting but the company group, counters such
                as the next wire number, values filled in per sheet, and
                internal upgrade marks)
    company     the company frames, the chosen one, title block layout,
                company name and logo, custom title-block fields
    personal    the user's preferences (look, View switches, window layout,
                tool strip …) — never the user's name, never the Claude Code
                connection key (it works like a password and is not written)

The library is not in it (Library → Import / Export Library carries it).
A template is an empty project kept as a file: its library, standards,
company frames and symbol layouts, with no sheets, items or wires.
"""

from __future__ import annotations

import json
import shutil
import sqlite3
from pathlib import Path

from app.database.connection import db

FORMAT = 1
SUFFIX = ".dhsettings"
TEMPLATE_SUFFIX = ".dhelms"
GROUPS = {"standards": "Project standards", "company": "Company frame, logo and custom fields",
          "personal": "Personal preferences"}
COMPANY_KEYS = ("company_name", "company_logo_png", "title_block_layout", "custom_fields", "company_frame_id")
# Not standards: counters, values filled in per sheet, internal upgrade marks.
NOT_SETTINGS = ("next_wire_number", "next_cable_number", "custom_field_values", "matings_from_sheets",
                "subsegment_lengths")
PERSONAL_SECTIONS = ("Appearance", "MainWindow", "DatabaseEditor", "ProjectNavigator", "Revisions",
                     "SheetOutput", "FileSets", "ToolStrip", "CompanyFrame", "Markups")   # never "User" (name), "AIAccess"
WORDS = {"display_grid_mm": "Grid (mm)", "snap_grid_mm": "Snap (mm)", "wire_snap_grid_mm": "Wire grid (mm)",
         "text_scale": "Text size", "wire_enforcement": "Wire-type checking", "ambient_temp_c": "Ambient temperature",
         "bom_length_unit": "BOM length unit", "wire_end_allowance_mm": "Wire end allowance (mm)",
         "default_jumper_length_mm": "Default jumper length (mm)", "splice_bom_threshold_mm2": "Splice BOM threshold",
         "module_prefix_separator": "Module separator", "revision_scheme": "Revision pattern",
         "revision_counts": "What counts as a change", "lock_released_sheets": "Lock released sheets",
         "release_sheet_pdf": "Release outputs", "version_scheme": "Project version pattern",
         "publications": "Saved publications", "company_name": "Company name", "company_logo_png": "Company logo",
         "title_block_layout": "Title block layout", "custom_fields": "Custom title-block fields",
         "company_frame_id": "Company frame"}


class SettingsFileError(ValueError):
    """A file that is not a Dendrite settings file (or one this Dendrite cannot read)."""


# ── Reading the open project ────────────────────────────────────────────────

def _project_settings() -> dict[str, str]:
    return {r["key"]: r["value"] for r in db.fetchall("SELECT key, value FROM project_settings")}


def standards() -> dict[str, str]:
    return {k: v for k, v in _project_settings().items() if k not in COMPANY_KEYS and k not in NOT_SETTINGS}


def company() -> dict:
    settings = _project_settings()
    frames = [{"name": r["name"], "data_json": r["data_json"]}
              for r in db.fetchall("SELECT id, name, data_json FROM company_frames ORDER BY id")]
    chosen = settings.get("company_frame_id")
    chosen_name = next((r["name"] for r in db.fetchall("SELECT id, name FROM company_frames")
                        if str(r["id"]) == str(chosen)), "") if chosen else ""
    return {"settings": {k: settings[k] for k in COMPANY_KEYS if k in settings and k != "company_frame_id"},
            "frames": frames, "chosen_frame": chosen_name}


def personal() -> dict[str, dict]:
    from app.utils.settings import app_settings
    out: dict[str, dict] = {}
    for section in PERSONAL_SECTIONS:
        qs = app_settings(section)
        values = {}
        for key in qs.allKeys():
            v = qs.value(key)
            if isinstance(v, (str, int, float, bool)) or (isinstance(v, list) and all(isinstance(x, str) for x in v)):
                values[key] = v                      # (window geometry, stored as bytes, is left out)
        if values:
            out[section] = values
    return out


# ── The file ────────────────────────────────────────────────────────────────

def export(path: Path, groups: set[str]) -> Path:
    """Write the chosen groups to a settings file; returns its path (with the .dhsettings ending)."""
    from app.database.migrations import SCHEMA_VERSION
    path = Path(path)
    if path.suffix != SUFFIX:
        path = path.with_suffix(SUFFIX)
    content: dict = {"dendrite_settings": FORMAT, "file_version": SCHEMA_VERSION, "groups": {}}
    if "standards" in groups:
        content["groups"]["standards"] = standards()
    if "company" in groups:
        content["groups"]["company"] = company()
    if "personal" in groups:
        content["groups"]["personal"] = personal()
    path.write_text(json.dumps(content, indent=1, ensure_ascii=False), encoding="utf-8")
    return path


def read(path: Path) -> dict:
    try:
        content = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise SettingsFileError(f"Not a Dendrite settings file: {exc}") from None
    if not isinstance(content, dict) or "dendrite_settings" not in content or not isinstance(content.get("groups"), dict):
        raise SettingsFileError("Not a Dendrite settings file.")
    if int(content["dendrite_settings"]) > FORMAT:
        raise SettingsFileError("This settings file was written by a newer Dendrite HELMS — update to read it.")
    return content


def _short(value) -> str:
    text = str(value)
    if len(text) > 40:
        return f"({len(text)} characters)" if not text.startswith("iVBOR") else "(a picture)"
    return text or "—"


def changes(content: dict) -> dict[str, list[str]]:
    """What importing each group would change in the open project / your preferences, in words."""
    out: dict[str, list[str]] = {}
    groups = content.get("groups", {})
    if "standards" in groups:
        now = standards()
        lines = [f"{WORDS.get(k, k)}: {_short(now.get(k, '—'))} → {_short(v)}"
                 for k, v in sorted(groups["standards"].items()) if str(now.get(k)) != str(v)]
        out["standards"] = lines or ["(the same as this project)"]
    if "company" in groups:
        c, now = groups["company"], company()
        lines = [f"{WORDS.get(k, k)}: {_short(now['settings'].get(k, '—'))} → {_short(v)}"
                 for k, v in sorted(c.get("settings", {}).items()) if str(now["settings"].get(k)) != str(v)]
        have = {f["name"] for f in now["frames"]}
        lines += [f"Company frame {f['name']}: {'replaced' if f['name'] in have else 'added'}"
                  for f in c.get("frames", [])]
        if c.get("chosen_frame") and c["chosen_frame"] != now["chosen_frame"]:
            lines.append(f"Chosen company frame: {now['chosen_frame'] or '—'} → {c['chosen_frame']}")
        out["company"] = lines or ["(the same as this project)"]
    if "personal" in groups:
        n = sum(len(v) for v in groups["personal"].values() if isinstance(v, dict))
        out["personal"] = [f"{n} preferences (look, View switches, tool strip …) — not your name or Claude Code key"]
    return out


def apply(content: dict, groups: set[str]) -> None:
    """Import the chosen groups (the caller makes the project part one undo step)."""
    found = content.get("groups", {})
    if "standards" in groups and "standards" in found:
        for k, v in found["standards"].items():
            if k not in COMPANY_KEYS and k not in NOT_SETTINGS:
                db.set_project_setting(k, v)
    if "company" in groups and "company" in found:
        c = found["company"]
        for k, v in c.get("settings", {}).items():
            if k in COMPANY_KEYS and k != "company_frame_id":
                db.set_project_setting(k, v)
        for f in c.get("frames", []):
            if db.fetchone("SELECT 1 FROM company_frames WHERE name = ?", (f["name"],)):
                db.execute("UPDATE company_frames SET data_json = ? WHERE name = ?", (f["data_json"], f["name"]))
            else:
                db.execute("INSERT INTO company_frames (name, data_json) VALUES (?, ?)", (f["name"], f["data_json"]))
        if c.get("chosen_frame"):
            r = db.fetchone("SELECT id FROM company_frames WHERE name = ?", (c["chosen_frame"],))
            if r is not None:
                db.set_project_setting("company_frame_id", r["id"])
        db.commit()
    if "personal" in groups and "personal" in found:
        from app.utils.settings import app_settings
        for section, values in found["personal"].items():
            if section not in PERSONAL_SECTIONS or not isinstance(values, dict):
                continue                              # never the name, never the Claude Code key
            qs = app_settings(section)
            for k, v in values.items():
                qs.setValue(k, v)
            qs.sync()


# ── Templates ───────────────────────────────────────────────────────────────

# What a template keeps: the library and the project's standards; everything drawn or made goes.
_KEEP = {"components", "pins", "terminal_groups", "terminal_group_entries", "terminal_group_seals",
         "component_mates", "symbols", "symbol_layouts", "drawn_symbols", "component_views", "component_models",
         "hv_assembly_rows", "hv_assembly_hidden", "company_frames", "project_settings", "project_info",
         "app_settings", "users", "modules", "sqlite_sequence"}


def make_template(source: Path, target: Path, name: str) -> Path:
    """
    A template from a saved project file: a copy with its library, standards,
    company frames and symbol layouts — no sheets, items, wires, harnesses,
    sections, revisions or versions (§179).
    """
    target = Path(target)
    if target.suffix != TEMPLATE_SUFFIX:
        target = target.with_suffix(TEMPLATE_SUFFIX)
    shutil.copyfile(source, target)
    conn = sqlite3.connect(target)
    try:
        conn.execute("PRAGMA foreign_keys = OFF")
        tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")]
        for t in tables:
            if t not in _KEEP:
                conn.execute(f'DELETE FROM "{t}"')
        conn.execute("DELETE FROM pins WHERE instance_id IS NOT NULL")      # a splice's own ports
        conn.execute("DELETE FROM project_settings WHERE key IN (%s)" % ",".join("?" * len(NOT_SETTINGS)),
                     NOT_SETTINGS)
        conn.execute("UPDATE project_info SET name = ?", (name,))
        conn.commit()
        conn.execute("VACUUM")
    finally:
        conn.close()
    return target


def new_from_template(template: Path, target: Path, name: str) -> Path:
    """A new project file made from a template (opened by the caller)."""
    target = Path(target)
    if target.suffix != ".dhelms":
        target = target.with_suffix(".dhelms")
    shutil.copyfile(template, target)
    conn = sqlite3.connect(target)
    try:
        conn.execute("UPDATE project_info SET name = ?", (name,))
        conn.commit()
    finally:
        conn.close()
    return target
