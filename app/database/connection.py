# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — SQLite connection manager.
Provides a single shared connection per project file.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Callable
from pathlib import Path
from typing import Any

from app.database import migrations
from app.database.schema import get_schema_sql


class DatabaseManager:
    """Manages the SQLite connection for the open project."""

    def __init__(self) -> None:
        self._conn: sqlite3.Connection | None = None
        self._path: Path | None = None
        # The user's project file when the connection is to a working copy of
        # it (ProjectModel); None when the file itself is open.
        self.source_path: Path | None = None
        # Called when a statement that may write runs (the window closes the
        # undo step once the action that wrote is over, database/undo.py).
        self.on_write: Callable[[], None] | None = None
        # Counts the connections opened: caches key on it with total_changes, since a
        # new connection can get the old one's id() and start counting from 0 again.
        self.generation = 0

    # ── Connection lifecycle ──────────────────────────────────────────────────

    def open(self, path: Path) -> None:
        """Open (or create) a project database at the given path."""
        if self._conn is not None:
            self.close()
        conn = sqlite3.connect(str(path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        try:
            self._apply_schema(conn, path)
        except Exception:
            conn.close()
            raise
        self._conn = conn
        self._path = path
        self.generation += 1

    def close(self) -> None:
        """Commit and close the current connection."""
        if self._conn:
            self._conn.commit()
            self._conn.close()
            self._conn = None
            self._path = None
            self.source_path = None

    @staticmethod
    def _apply_schema(conn: sqlite3.Connection, path: Path) -> None:
        """
        Migrate an existing file to the current schema version, then create
        any tables that do not yet exist.
        """
        is_new = migrations.is_new_database(conn)
        if not is_new:
            migrations.migrate(conn, path)
        conn.executescript(get_schema_sql())
        conn.commit()
        from app.database.symbol_layouts import seed_standard_layouts
        seed_standard_layouts(conn)        # every symbol type has a layout (§129)
        if is_new:
            migrations.stamp_new(conn)

    # ── Properties ────────────────────────────────────────────────────────────

    @property
    def is_open(self) -> bool:
        return self._conn is not None

    @property
    def path(self) -> Path | None:
        """The file the connection is open on (a working copy, see source_path)."""
        return self._path

    @property
    def file_path(self) -> Path | None:
        """The user's project file: the source of a working copy, else the open file."""
        return self.source_path or self._path

    @property
    def conn(self) -> sqlite3.Connection:
        if self._conn is None:
            raise RuntimeError("No database is open.")
        return self._conn

    # ── Convenience helpers ───────────────────────────────────────────────────

    def execute(self, sql: str, params: tuple = ()) -> sqlite3.Cursor:
        if self.on_write is not None and sql.lstrip()[:6].upper() not in ("SELECT", "PRAGMA"):
            self.on_write()
        return self.conn.execute(sql, params)

    def fetchone(self, sql: str, params: tuple = ()) -> sqlite3.Row | None:
        return self.conn.execute(sql, params).fetchone()

    def fetchall(self, sql: str, params: tuple = ()) -> list[sqlite3.Row]:
        return self.conn.execute(sql, params).fetchall()

    def commit(self) -> None:
        self.conn.commit()

    def lastrowid(self, sql: str, params: tuple = ()) -> int:
        cur = self.execute(sql, params)
        self.conn.commit()
        return cur.lastrowid  # type: ignore[return-value]

    # ── Settings helpers ──────────────────────────────────────────────────────

    def get_project_setting(self, key: str, default: Any = None) -> Any:
        row = self.fetchone(
            "SELECT value FROM project_settings WHERE key = ?", (key,)
        )
        return row["value"] if row else default

    def set_project_setting(self, key: str, value: Any) -> None:
        self.execute(
            "INSERT OR REPLACE INTO project_settings (key, value) VALUES (?, ?)",
            (key, str(value)),
        )
        self.commit()

    def get_app_setting(self, key: str, default: Any = None) -> Any:
        row = self.fetchone(
            "SELECT value FROM app_settings WHERE key = ?", (key,)
        )
        return row["value"] if row else default

    def set_app_setting(self, key: str, value: Any) -> None:
        self.execute(
            "INSERT OR REPLACE INTO app_settings (key, value) VALUES (?, ?)",
            (key, str(value)),
        )
        self.commit()

    # ── JSON helpers ──────────────────────────────────────────────────────────

    def get_app_setting_json(self, key: str, default: Any = None) -> Any:
        raw = self.get_app_setting(key)
        if raw is None:
            return default
        try:
            return json.loads(raw)
        except (json.JSONDecodeError, TypeError):
            return default

    def set_app_setting_json(self, key: str, value: Any) -> None:
        self.set_app_setting(key, json.dumps(value))


# ── Module-level singleton ────────────────────────────────────────────────────
db = DatabaseManager()
