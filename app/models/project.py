# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — project model.
Handles new/open/save/close project operations.
"""

from __future__ import annotations

import json
import shutil
import sqlite3
import tempfile
from datetime import datetime
from pathlib import Path

from app.database.connection import db
from app.utils.constants import (
    DEFAULT_DISPLAY_GRID_MM, DEFAULT_SNAP_GRID_MM, PROJECT_EXTENSION,
)


def _copy_database(source: "Path | sqlite3.Connection", target: Path) -> None:
    """Copy a whole SQLite database (WAL content included) onto target."""
    src = source if isinstance(source, sqlite3.Connection) else sqlite3.connect(str(source))
    dst = sqlite3.connect(str(target))
    try:
        src.backup(dst)
    finally:
        dst.close()
        if src is not source:
            src.close()


def _check_grid(display_mm: float, snap_mm: float) -> None:
    if display_mm <= 0 or snap_mm <= 0:
        raise ValueError("Grid sizes must be greater than 0 mm.")


class ProjectModel:
    """High-level project operations — wraps the database manager."""

    # ── Lifecycle ─────────────────────────────────────────────────────────────
    # A project is edited in a working copy (a temporary file). Every edit is
    # committed there at once, but the user's .dhelms file only changes on
    # save_project(): closing without saving discards the edits.

    def __init__(self) -> None:
        self._work_dir: Path | None = None
        self._saved_changes = 0
        self.delivered: list[Path] = []          # release outputs the last save moved to Exports/Released
        self.delivery_errors: list[str] = []

    def new_project(self, path: Path, name: str) -> None:
        """Create a fresh project file at the given path and open it."""
        if not path.suffix:
            path = path.with_suffix(PROJECT_EXTENSION)
        if path.exists():
            path.unlink()
        db.open(path)
        db.execute("UPDATE project_info SET name = ? WHERE id = 1", (name,))
        db.commit()
        # This computer's own revision numbering for new projects, if one was chosen (§160).
        import json

        from app.utils.settings import app_settings
        scheme = str(app_settings("Revisions").value("default_scheme", "") or "")
        if scheme:
            try:
                json.loads(scheme)
                db.set_project_setting("revision_scheme", scheme)
            except ValueError:
                pass
        # This computer's default company frame, if one was chosen (§164): copied in and used.
        from app.database import company_frames
        company_frames.apply_default()
        db.close()
        self.open_project(path)

    def open_project(self, path: Path) -> None:
        """
        Open an existing project file. Upgrading an older file happens on the
        file itself first (with its .vN.bak backup, as before); then a working
        copy is opened for editing.
        """
        if not path.exists():
            raise FileNotFoundError(f"Project file not found: {path}")
        self._discard_work_dir()
        self._clear_outbox()
        db.open(path)          # migrate in place (raises, file untouched, on failure)
        db.close()
        self._work_dir = Path(tempfile.mkdtemp(prefix="dhelms-"))
        work = self._work_dir / path.name
        _copy_database(path, work)
        db.open(work)
        db.source_path = path
        from app.database.undo import undo
        undo.install(db.conn)              # the history starts empty with every opened project (§147)
        from app.database.wires import wire_label
        undo.wire_name = lambda number: wire_label(number) or f"W{number:03d}"
        self._saved_changes = self._changes()

    def save_project(self) -> None:
        """Write the working copy back to the project file."""
        if not db.is_open:
            return
        from app.database.undo import undo
        with undo.background():            # saving is not a step; the history stays (§147)
            db.execute(
                "UPDATE project_info SET modified_at = ? WHERE id = 1",
                (datetime.now().isoformat(timespec="seconds"),),
            )
            db.commit()
        if db.source_path is not None:
            _copy_database(db.conn, db.source_path)
        self._saved_changes = self._changes()
        self._export_json_snapshot()
        # What releases have drawn since the last save goes to Exports/Released now (§162 point 8).
        from app.exports.release_outbox import outbox
        self.delivered, self.delivery_errors = outbox.deliver()

    def close_project(self, save: bool = True) -> None:
        """Close the project, saving it first unless save is False (discard edits)."""
        if db.is_open:
            if save:
                self.save_project()
            from app.database.undo import undo
            undo.reset()
            db.close()
        self._discard_work_dir()
        self._clear_outbox()

    @staticmethod
    def _clear_outbox() -> None:
        from app.exports.release_outbox import outbox
        outbox.clear()

    def mark_saved(self) -> None:
        """Treat the current state as saved (after automatic upkeep on open)."""
        if db.is_open:
            self._saved_changes = self._changes()

    @staticmethod
    def _changes() -> int:
        """Rows changed in the working copy, without the undo history's own bookkeeping."""
        from app.database.undo import undo
        return db.conn.total_changes - (undo.own_changes if undo.installed else 0)

    @property
    def is_dirty(self) -> bool:
        """Edits since the project was opened or last saved."""
        return db.is_open and self._changes() != self._saved_changes

    def _discard_work_dir(self) -> None:
        if self._work_dir is not None:
            shutil.rmtree(self._work_dir, ignore_errors=True)
            self._work_dir = None

    # ── Project info ──────────────────────────────────────────────────────────

    @property
    def is_open(self) -> bool:
        return db.is_open

    @property
    def path(self) -> Path | None:
        """The user's project file (not the working copy)."""
        return db.file_path

    @property
    def name(self) -> str:
        if not db.is_open:
            return ""
        row = db.fetchone("SELECT name FROM project_info WHERE id = 1")
        return row["name"] if row else ""

    @name.setter
    def name(self, value: str) -> None:
        db.execute("UPDATE project_info SET name = ? WHERE id = 1", (value,))
        db.commit()

    # ── Sheet operations ──────────────────────────────────────────────────────

    def create_sheet(
        self,
        name: str,
        sheet_type: str,
        page_size_name: str,
        page_width_mm: float,
        page_height_mm: float,
        folder_id: int | None = None,
        harness_id: int | None = None,
        true_scale: bool = False,
        number: str | None = None,
    ) -> int:
        """
        Insert a new sheet and return its id. Harness sheets name the one
        harness they show, and whether they are drawn at 1:1. number: its
        sheet number (§120); None gives it the next one (next_sheet_number).
        """
        from app.database.sheet_numbers import next_sheet_number
        row_count = db.fetchone("SELECT COUNT(*) as c FROM sheets")
        order_index = row_count["c"] if row_count else 0
        if number is None:
            number = next_sheet_number()

        # A new sheet shows the title block (§159), drawn by this computer's user (Preferences).
        from app.utils.settings import user_name
        return db.lastrowid(
            """
            INSERT INTO sheets
                (name, sheet_type, page_size_name, page_width_mm,
                 page_height_mm, order_index, folder_id, harness_id, true_scale, number,
                 show_title_block, drawn_by, revision)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, '')
            """,
            (name, sheet_type, page_size_name,
             page_width_mm, page_height_mm, order_index, folder_id,
             harness_id, 1 if true_scale else 0, number.strip() or None, user_name() or None),
        )

    def get_sheets(self) -> list[dict]:
        """All sheets in the sheet tree's top-to-bottom order (folders included, section 86)."""
        rows = db.fetchall(
            """
            SELECT id, name, sheet_type, page_size_name,
                   page_width_mm, page_height_mm,
                   order_index, folder_id, revision, harness_id, true_scale,
                   COALESCE(number, '') AS number, created_at, modified_at
            FROM sheets
            ORDER BY order_index, id
            """
        )
        return [dict(r) for r in rows]

    def get_sheet(self, sheet_id: int) -> dict | None:
        row = db.fetchone("SELECT * FROM sheets WHERE id = ?", (sheet_id,))
        return dict(row) if row else None

    def rename_sheet(self, sheet_id: int, name: str) -> None:
        db.execute("UPDATE sheets SET name = ? WHERE id = ?", (name, sheet_id))
        db.commit()

    def delete_sheet(self, sheet_id: int) -> None:
        from app.database.instance_queries import orphan_unplaced_instances
        db.execute("DELETE FROM sheets WHERE id = ?", (sheet_id,))
        db.commit()
        # The cascade drops the sheet's placements; instances left with none
        # anywhere become orphaned.
        orphan_unplaced_instances()

    # ── Text size (project default, optional per-sheet size) ──────────────────

    def project_text_scale(self) -> float:
        try:
            value = float(db.get_project_setting("text_scale", 1.0))
        except (TypeError, ValueError):
            return 1.0
        return value if 0.1 <= value <= 20 else 1.0

    def set_project_text_scale(self, scale: float) -> None:
        db.set_project_setting("text_scale", f"{scale:g}")
        db.commit()

    def sheet_text_scale(self, sheet_id: int) -> tuple[float, float | None]:
        """(the size used on the sheet, the sheet's own size or None for the project default)."""
        row = db.fetchone("SELECT text_scale FROM sheets WHERE id = ?", (sheet_id,))
        own = row["text_scale"] if row else None
        return (own if own else self.project_text_scale()), own

    def set_sheet_text_scale(self, sheet_id: int, scale: float | None) -> None:
        db.execute("UPDATE sheets SET text_scale = ? WHERE id = ?", (scale, sheet_id))
        db.commit()

    # ── Grid (project defaults, optional per-sheet override) ──────────────────

    def project_grid(self) -> tuple[float, float]:
        """(visible grid mm, snap grid mm) used by sheets without an override."""
        def setting(key: str, default: float) -> float:
            try:
                value = float(db.get_project_setting(key, default))
            except (TypeError, ValueError):
                return default
            return value if value > 0 else default
        return (setting("display_grid_mm", DEFAULT_DISPLAY_GRID_MM),
                setting("snap_grid_mm", DEFAULT_SNAP_GRID_MM))

    def set_project_grid(self, display_mm: float, snap_mm: float,
                         wire_mm: float | None = None) -> None:
        """wire_mm: the grid wire points snap to; None = same as snap_mm."""
        _check_grid(display_mm, snap_mm)
        if wire_mm is not None:
            _check_grid(wire_mm, wire_mm)
        db.set_project_setting("display_grid_mm", display_mm)
        db.set_project_setting("snap_grid_mm", snap_mm)
        db.set_project_setting("wire_snap_grid_mm", "" if wire_mm is None else wire_mm)

    def project_wire_grid(self) -> float | None:
        """The project's own wire snap grid, or None (same as its snap grid)."""
        try:
            value = float(db.get_project_setting("wire_snap_grid_mm", "") or 0)
        except (TypeError, ValueError):
            return None
        return value if value > 0 else None

    def sheet_wire_grid(self, sheet_id: int) -> tuple[float, float | None]:
        """
        (effective wire snap grid, the sheet's own wire grid or None).
        A sheet with its own grid uses its own wire grid, else its snap grid;
        a sheet without uses the project's wire grid, else the project snap grid.
        """
        _display, snap, own = self.sheet_grid(sheet_id)
        if own:
            row = db.fetchone("SELECT wire_snap_grid_mm FROM sheets WHERE id = ?", (sheet_id,))
            wire = row["wire_snap_grid_mm"] if row and row["wire_snap_grid_mm"] else None
            return (wire or snap), wire
        wire = self.project_wire_grid()
        return (wire or snap), None

    def sheet_grid(self, sheet_id: int) -> tuple[float, float, bool]:
        """(visible mm, snap mm, overridden) for a sheet: its own values or the project's."""
        row = db.fetchone("SELECT display_grid_mm, snap_grid_mm FROM sheets WHERE id = ?", (sheet_id,))
        display, snap = self.project_grid()
        if row and row["display_grid_mm"] and row["snap_grid_mm"]:
            return float(row["display_grid_mm"]), float(row["snap_grid_mm"]), True
        return display, snap, False

    def set_sheet_grid(self, sheet_id: int, display_mm: float | None, snap_mm: float | None,
                       wire_mm: float | None = None) -> None:
        """
        Override the grid for one sheet; None, None goes back to the project
        defaults. wire_mm: the sheet's wire snap grid, None = same as snap_mm.
        """
        if display_mm is not None or snap_mm is not None:
            if display_mm is None or snap_mm is None:
                raise ValueError("Set both the visible and the snap grid, or neither.")
            _check_grid(display_mm, snap_mm)
        else:
            wire_mm = None
        if wire_mm is not None:
            _check_grid(wire_mm, wire_mm)
        db.execute("UPDATE sheets SET display_grid_mm = ?, snap_grid_mm = ?, wire_snap_grid_mm = ? "
                   "WHERE id = ?", (display_mm, snap_mm, wire_mm, sheet_id))
        db.commit()

    def update_sheet_order(self, sheet_ids: list[int]) -> None:
        for idx, sid in enumerate(sheet_ids):
            db.execute(
                "UPDATE sheets SET order_index = ? WHERE id = ?", (idx, sid)
            )
        db.commit()

    # ── JSON snapshot (Git-diffable archive) ─────────────────────────────────

    def _export_json_snapshot(self) -> None:
        """Write a .json file alongside the project for version control."""
        if not db.file_path:
            return
        snapshot_path = db.file_path.with_suffix(".json")
        info = db.fetchone("SELECT * FROM project_info WHERE id = 1")
        sheets = db.fetchall("SELECT * FROM sheets ORDER BY order_index")
        snapshot = {
            "dendrite_helms_version": 1,
            "project": dict(info) if info else {},
            "sheets": [dict(s) for s in sheets],
        }
        try:
            snapshot_path.write_text(
                json.dumps(snapshot, indent=2, ensure_ascii=False),
                encoding="utf-8",
            )
        except OSError:
            pass  # Non-fatal — snapshot is a convenience feature


# ── Module-level singleton ────────────────────────────────────────────────────
project = ProjectModel()
