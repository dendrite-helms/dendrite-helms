# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — the undo history (Phase 9, design log §147).

The database records how to take back every change itself: temporary
triggers on every project table write, for each row added, changed or
removed, the SQL that reverses it into a temporary log (the working copy's
connection only — the .dhelms file never sees them). Nothing an edit does
can be forgotten, and edits written later are undoable from the start.

A **step** is what one Undo takes back: all changes logged under one step
number. Changes made outside a named step still make a step ("Edit"), so
nothing escapes; `step("Draw Wire")` names what the user did. Upkeep that is
not an edit of the user's (re-deriving nets while a sheet is drawn, saving)
runs in `background()` and rides along with the step before it.

    undo.install(conn)             when a project's working copy is opened
    with undo.step("Move A10"):    part of one user action (the first name counts)
    undo.mark()                    the action is over: close its step (the window
                                   does this when the event that wrote has been handled)
    undo.undo() / undo.redo()      → the step's name, or None if there is none
"""

from __future__ import annotations

import functools
import sqlite3
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass

MAX_STEPS = 100
UNNAMED = "Edit"
_SKIP_TABLES = {"app_settings"}          # window and view settings: not project edits

# What a changed row is called in the history ("Move — A10"): table → (kind, SQL for
# its name, {r} = the row). Tables not listed add nothing to a step's detail.
_INSTANCE = "(SELECT designation FROM component_instances WHERE id = {r}.instance_id)"
_WIRE = "(SELECT wire_number FROM wire_connections WHERE id = {r}.connection_id)"
# table → (kind, SQL for the name, SQL for what it is the name of — a row renamed in
# the step is said once, by its last name; NULL: the name itself)
_LABELS: dict[str, tuple[str, str, str]] = {
    "sheets": ("sheet", "{r}.name", "{r}.id"),
    "sheet_revisions": ("sheet", "(SELECT name FROM sheets WHERE id = {r}.sheet_id)", "{r}.sheet_id"),
    "components": ("component", "{r}.name", "{r}.id"),
    "pins": ("component", "(SELECT name FROM components WHERE id = {r}.component_id)", "{r}.component_id"),
    "component_instances": ("item", "{r}.designation", "{r}.id"),
    "placements": ("item", _INSTANCE, "{r}.instance_id"),
    "harness_nodes": ("item", _INSTANCE, "{r}.instance_id"),
    "wire_connections": ("wire", "{r}.wire_number", "{r}.id"),
    "wire_segments": ("wire", _WIRE, "'seg:' || {r}.id"),
    "cables": ("cable", "{r}.name", "{r}.id"),
    "nets": ("net", "{r}.name", "{r}.id"),
    "net_labels": ("net", "{r}.net_name", "NULL"),
    "harnesses": ("harness", "{r}.name", "{r}.id"),
    "vehicle_sections": ("section", "{r}.name", "{r}.id"),
}
# A step is described by one kind of thing: the first of these it touched — unless its
# name says what it is about (placing a device also creates its cables' wire types).
_KIND_ORDER = ("item", "wire", "cable", "sheet", "component", "net", "harness", "section")
_KIND_WORDS = (("Sheet Port", "net"), ("Harness Sheet", "item"), ("Net", "net"), ("Sheet", "sheet"),
               ("Component", "component"), ("Pin Table", "component"), ("Library", "component"),
               ("Symbol", "component"), ("Rename Harness", "harness"), ("Delete Harness", "harness"),
               ("Wire", "wire"))
_DETAIL_MAX = 3                          # names shown; the rest as "+2"


@dataclass
class Step:
    id: int
    name: str
    # What it changed ("A10", "W012, W013 +2"): read from the log while the step can be
    # undone (upkeep after it may still name a new wire), fixed once it has been replayed.
    detail: str | None = None


class UndoHistory:
    def __init__(self) -> None:
        self._conn: sqlite3.Connection | None = None
        self._undo: list[Step] = []
        self._redo: list[Step] = []
        self._pending = 1                 # the step number changes are logged under now
        self._pending_name = ""
        self._pending_detail: str | None = None   # what the step changed, said by the action itself
        self._next = 2
        self.own_changes = 0              # rows the history wrote in its own tables (_own)
        self._depth = 0                   # open step(...) blocks
        self._background = 0
        self.on_change: Callable[[], None] | None = None     # the stacks changed (menu texts)
        # Set by the window: called when a step(...) block ends, to close the step once the
        # user's action is over — one drag can run several named handlers, and is one step.
        self.defer: Callable[[], None] | None = None
        self.wire_name: Callable[[int], str] = lambda n: f"W{n:03d}"      # a wire number as the user sees it

    # ── Set-up ────────────────────────────────────────────────────────────────

    def install(self, conn: sqlite3.Connection) -> None:
        """Start recording on this connection, with an empty history."""
        self._conn = conn
        self._undo, self._redo = [], []
        self._pending, self._next, self._pending_name = 1, 2, ""
        self._depth = self._background = 0
        conn.execute("PRAGMA temp_store = MEMORY")          # the log lives in memory, not in a temp file
        conn.execute("PRAGMA recursive_triggers = ON")      # INSERT OR REPLACE logs the row it replaces
        conn.execute("CREATE TEMP TABLE IF NOT EXISTS undo_log "
                     "(seq INTEGER PRIMARY KEY AUTOINCREMENT, step INTEGER NOT NULL, sql TEXT NOT NULL, "
                     "kind TEXT, label, ref, op TEXT)")
        conn.execute("CREATE INDEX IF NOT EXISTS temp.undo_log_step ON undo_log(step)")
        conn.execute("CREATE TEMP TABLE IF NOT EXISTS undo_state (step INTEGER NOT NULL)")
        self.own_changes = 0
        self._own(conn, "DELETE FROM undo_log")
        self._own(conn, "DELETE FROM undo_state")
        self._own(conn, "INSERT INTO undo_state VALUES (1)")
        tables = [r[0] for r in conn.execute(
            "SELECT name FROM main.sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'")]
        for table in tables:
            if table not in _SKIP_TABLES:
                self._add_triggers(conn, table)
        conn.commit()
        self._changed()

    @staticmethod
    def _add_triggers(conn: sqlite3.Connection, table: str) -> None:
        info = conn.execute(f'PRAGMA main.table_info("{table}")').fetchall()
        cols = [r[1] for r in info]
        pk = [r for r in info if r[5]]
        alias = len(pk) == 1 and (pk[0][2] or "").upper() == "INTEGER"     # the column is the rowid
        t = f'"{table}"'
        kind, label, ref = _LABELS.get(table, ("", "NULL", "NULL"))
        log = ("INSERT INTO undo_log (step, sql, kind, label, ref, op) SELECT step, {sql}, "
               f"'{kind}', {label}, {ref}, '{{op}}' FROM undo_state WHERE step != 0")
        sets = " || ',' || ".join(f"""'"{c}"=' || quote(old."{c}")""" for c in cols)
        names = ",".join(f'"{c}"' for c in cols)
        values = " || ',' || ".join(f'quote(old."{c}")' for c in cols)
        if not alias:
            names, values = "rowid," + names, "old.rowid || ',' || " + values
        conn.execute(f'DROP TRIGGER IF EXISTS temp."undo_{table}_i"')
        conn.execute(f'DROP TRIGGER IF EXISTS temp."undo_{table}_u"')
        conn.execute(f'DROP TRIGGER IF EXISTS temp."undo_{table}_d"')
        conn.execute(f'CREATE TEMP TRIGGER "undo_{table}_i" AFTER INSERT ON main.{t} BEGIN '
                     + log.format(sql=f"'DELETE FROM {t} WHERE rowid=' || new.rowid", r="new", op="add") + "; END")
        conn.execute(f'CREATE TEMP TRIGGER "undo_{table}_u" AFTER UPDATE ON main.{t} BEGIN '
                     + log.format(sql=f"'UPDATE {t} SET ' || {sets} || ' WHERE rowid=' || old.rowid", r="new", op="change") + "; END")
        conn.execute(f'CREATE TEMP TRIGGER "undo_{table}_d" BEFORE DELETE ON main.{t} BEGIN '
                     + log.format(sql=f"'INSERT INTO {t} ({names}) VALUES (' || {values} || ')'", r="old", op="remove") + "; END")

    def reset(self) -> None:
        """The project is closed: no history."""
        self._conn = None
        self._undo, self._redo = [], []
        self._depth = self._background = 0
        self._changed()

    @property
    def installed(self) -> bool:
        return self._conn is not None

    # ── Steps ─────────────────────────────────────────────────────────────────

    def _set_step(self, number: int) -> None:
        assert self._conn is not None
        self._own(self._conn, "UPDATE undo_state SET step = ?", (number,))

    def _own(self, conn: sqlite3.Connection, sql: str, params: tuple = ()) -> None:
        """
        A write to the history's own tables: counted apart (own_changes), so
        that it does not count as an unsaved change of the project
        (ProjectModel.is_dirty) — reading, or upkeep in undo.background(),
        leaves "— Edited" off.
        """
        before = conn.total_changes
        conn.execute(sql, params)
        self.own_changes += conn.total_changes - before

    def _has_entries(self, number: int) -> bool:
        assert self._conn is not None
        return self._conn.execute("SELECT 1 FROM undo_log WHERE step = ? LIMIT 1", (number,)).fetchone() is not None

    def _drop(self, steps: list[Step]) -> None:
        assert self._conn is not None
        for s in steps:
            self._own(self._conn, "DELETE FROM undo_log WHERE step = ?", (s.id,))

    def mark(self) -> None:
        """
        Close the step in progress, if it changed anything: it goes onto the
        undo stack, and what was undone before can no longer be redone.
        Inside a step(...) block nothing happens — the block closes it.
        """
        if self._conn is None or self._depth or self._background:
            return
        self._close()

    def _close(self) -> None:
        if not self._has_entries(self._pending):
            self._pending_name, self._pending_detail = "", None
            return
        self._undo.append(Step(self._pending, self._pending_name or UNNAMED, self._pending_detail))
        self._drop(self._redo)
        self._redo = []
        if len(self._undo) > MAX_STEPS:
            self._drop(self._undo[:-MAX_STEPS])
            self._undo = self._undo[-MAX_STEPS:]
        self._new_pending()
        self._changed()

    def _detail(self, number: int, name: str) -> str:
        """What a step changed, from the names its rows carried: one kind, a few names."""
        assert self._conn is not None
        latest: dict[tuple, object] = {}           # (kind, what) → its last name in the step
        made: set[tuple] = set()                   # … those added or removed, not just changed
        for kind, label, ref, op in self._conn.execute(
                "SELECT kind, label, ref, op FROM undo_log WHERE step = ? AND kind != '' ORDER BY seq", (number,)):
            key = (kind, ref if ref is not None else label)
            if op != "change":                     # (a new wire gets its number a moment later)
                made.add(key)
            if (label is None or label == "") and op == "add" and str(ref).startswith("seg:"):
                # a wire just drawn gets its connection and number after its line: ask now
                row = self._conn.execute(
                    "SELECT wc.wire_number FROM wire_segments ws JOIN wire_connections wc "
                    "ON wc.id = ws.connection_id WHERE ws.id = ?", (str(ref)[4:],)).fetchone()
                label = row[0] if row else None
            if label is not None and label != "":
                latest[key] = label
        found: dict[str, list] = {}
        for key, label in latest.items():
            # a new wire re-links and renumbers others: say the one that was drawn
            if key in made or not any(k[0] == key[0] for k in made):
                if label not in found.setdefault(key[0], []):
                    found[key[0]].append(label)
        first = next((kind for word, kind in _KIND_WORDS if word in name), None)
        order = ((first,) if first else ()) + _KIND_ORDER
        kind = next((k for k in order if k in found), None)
        if kind is None:
            return ""
        labels = found[kind]
        if kind == "wire":
            labels = list(dict.fromkeys(self.wire_name(int(n)) for n in labels))
        else:
            labels = [str(n) for n in labels]
            if kind == "item":                 # a device's parts (A10-X1) are said with it
                labels = [n for n in labels if not any(n.startswith(o + "-") for o in labels if o != n)]
        more = len(labels) - _DETAIL_MAX
        return ", ".join(labels[:_DETAIL_MAX]) + (f" +{more}" if more > 0 else "")

    def _new_pending(self) -> None:
        self._pending, self._next, self._pending_name = self._next, self._next + 1, ""
        self._pending_detail = None
        self._set_step(self._pending)

    @contextmanager
    def step(self, name: str) -> Iterator[None]:
        """One user action, by name. Nested blocks belong to the outermost one."""
        if self._conn is None or self._background:
            yield
            return
        if self._depth == 0 and not self._pending_name:
            self._pending_name = name          # changes just before it in the same action belong to it
        self._depth += 1
        try:
            yield
        finally:
            self._depth -= 1
            if self._depth == 0 and self._conn is not None:
                if self.defer is not None:
                    self.defer()               # the window closes it when the whole action is over
                else:
                    self._close()

    def discard_pending(self) -> None:
        """
        Take back what the step in progress changed and forget it — no undo
        step, nothing to redo. For a change set refused partway (§152: all or
        nothing). Call it outside step(...) blocks.
        """
        conn = self._conn
        if conn is None or self._depth or self._background:
            return
        rows = [r[0] for r in conn.execute("SELECT sql FROM undo_log WHERE step = ? ORDER BY seq DESC",
                                           (self._pending,))]
        self._own(conn, "DELETE FROM undo_log WHERE step = ?", (self._pending,))
        self._set_step(0)                        # the reversing writes are not logged
        conn.commit()
        conn.execute("BEGIN")
        try:
            conn.execute("PRAGMA defer_foreign_keys = ON")
            for sql in rows:
                conn.execute(sql)
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            self._set_step(self._pending)
            conn.commit()
        self._pending_name, self._pending_detail = "", None

    def describe(self, detail: str) -> None:
        """Say what the step in progress changed ("A2-W2 1 → A2-X16:1"), instead of reading it from the log."""
        if self._conn is not None:
            self._pending_detail = detail

    def name_step(self, name: str) -> None:
        """Name the step in progress, unless it has a name already."""
        if self._conn is not None and not self._pending_name:
            self._pending_name = name

    @contextmanager
    def background(self) -> Iterator[None]:
        """
        Upkeep, not an edit: what changes here joins the last step (undone
        with it; re-derived when the sheets are redrawn), or is not recorded
        when there is none. It never clears what can be redone.
        """
        if self._conn is None or self._depth:
            yield                              # inside a user's step: part of that step
            return
        if self._background == 0:
            self._close()
            self._set_step(self._undo[-1].id if self._undo else 0)
        self._background += 1
        try:
            yield
        finally:
            self._background -= 1
            if self._background == 0 and self._conn is not None:
                self._set_step(self._pending)

    # ── Undo / redo ───────────────────────────────────────────────────────────

    @property
    def undo_name(self) -> str | None:
        return self._undo[-1].name if self._undo else None

    @property
    def redo_name(self) -> str | None:
        return self._redo[-1].name if self._redo else None

    def undo_names(self) -> list[str]:
        """Names of the steps that can be undone, the latest first."""
        return [s.name for s in reversed(self._undo)]

    def undo_texts(self) -> list[str]:
        """The steps that can be undone with what they changed ("Move — A10"), the latest first."""
        return [self._text(s) for s in reversed(self._undo)]

    def redo_texts(self) -> list[str]:
        return [self._text(s) for s in reversed(self._redo)]

    def _text(self, step: Step) -> str:
        detail = step.detail if step.detail is not None else self._detail(step.id, step.name)
        return f"{step.name} — {detail}" if detail else step.name

    def redo_names(self) -> list[str]:
        """Names of the steps that can be redone, the next one first."""
        return [s.name for s in reversed(self._redo)]

    def undo(self) -> str | None:
        """Take back the last step; returns its name (None: nothing to undo)."""
        if self._conn is None or self._depth or self._background:
            return None
        self._close()
        if not self._undo:
            return None
        step = self._undo.pop()
        self._redo.append(self._replay(step))
        self._changed()
        return step.name

    def redo(self) -> str | None:
        """Do the last undone step again; returns its name (None: nothing to redo)."""
        if self._conn is None or self._depth or self._background:
            return None
        self._close()                      # nothing pending here, or redo would be gone already
        if not self._redo:
            return None
        step = self._redo.pop()
        self._undo.append(self._replay(step))
        self._changed()
        return step.name

    def _replay(self, step: Step) -> Step:
        """Run a step's reversing SQL, latest first; what that changes is logged as a new step."""
        conn = self._conn
        assert conn is not None
        detail = step.detail if step.detail is not None else self._detail(step.id, step.name)
        rows = [r[0] for r in conn.execute("SELECT sql FROM undo_log WHERE step = ? ORDER BY seq DESC", (step.id,))]
        self._own(conn, "DELETE FROM undo_log WHERE step = ?", (step.id,))
        new_id, self._next = self._next, self._next + 1
        self._set_step(new_id)
        conn.commit()
        conn.execute("BEGIN")
        try:
            conn.execute("PRAGMA defer_foreign_keys = ON")      # rows come back child before parent
            for sql in rows:
                conn.execute(sql)
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            self._set_step(self._pending)
            conn.commit()
        return Step(new_id, step.name, detail)

    def _changed(self) -> None:
        if self.on_change is not None:
            self.on_change()


undo = UndoHistory()


def named(name: str):
    """Decorator: the method is one named step (see UndoHistory.step)."""
    def wrap(fn):
        @functools.wraps(fn)
        def inner(*args, **kwargs):
            with undo.step(name):
                return fn(*args, **kwargs)
        return inner
    return wrap
