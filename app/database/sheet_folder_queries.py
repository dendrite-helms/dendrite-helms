# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — sheet folders: the user's own grouping of sheets in the
sheet tree (collapsible, nestable). Purely organisational: a folder has no
effect on nets, harnesses or reports.

Order: sheets and folders share one order_index sequence, written by
save_layout() in the tree's top-to-bottom order, so every list of sheets
(project.get_sheets) comes out in the order the user sees.
"""

from __future__ import annotations

from app.database.connection import db


def get_folders() -> list[dict]:
    """[{id, name, parent_id, order_index}] ordered for display."""
    return [dict(r) for r in db.fetchall(
        "SELECT id, name, parent_id, order_index FROM sheet_folders ORDER BY order_index, id")]


def _next_index() -> int:
    row = db.fetchone(
        "SELECT MAX(m) AS m FROM (SELECT MAX(order_index) AS m FROM sheets "
        "UNION ALL SELECT MAX(order_index) FROM sheet_folders)")
    return (row["m"] if row and row["m"] is not None else -1) + 1


def create_folder(name: str, parent_id: int | None = None) -> int:
    name = name.strip()
    if not name:
        raise ValueError("A folder needs a name.")
    return db.lastrowid(
        "INSERT INTO sheet_folders (name, parent_id, order_index) VALUES (?, ?, ?)",
        (name, parent_id, _next_index()))


def rename_folder(folder_id: int, name: str) -> None:
    name = name.strip()
    if not name:
        raise ValueError("A folder needs a name.")
    db.execute("UPDATE sheet_folders SET name = ? WHERE id = ?", (name, folder_id))
    db.commit()


def delete_folder(folder_id: int) -> None:
    """Remove a folder only: its sheets and sub-folders move up into its parent."""
    row = db.fetchone("SELECT parent_id FROM sheet_folders WHERE id = ?", (folder_id,))
    if row is None:
        return
    parent = row["parent_id"]
    db.execute("UPDATE sheets SET folder_id = ? WHERE folder_id = ?", (parent, folder_id))
    db.execute("UPDATE sheet_folders SET parent_id = ? WHERE parent_id = ?", (parent, folder_id))
    db.execute("DELETE FROM sheet_folders WHERE id = ?", (folder_id,))
    db.commit()


def move_sheet(sheet_id: int, folder_id: int | None) -> None:
    """Put a sheet in a folder (None: top level), last in it."""
    db.execute("UPDATE sheets SET folder_id = ?, order_index = ? WHERE id = ?",
               (folder_id, _next_index(), sheet_id))
    db.commit()


def save_layout(entries: list[tuple[str, int, int | None]]) -> None:
    """
    Store the tree as shown: entries are (kind 'folder'|'sheet', id, parent
    folder id or None) in top-to-bottom order. A folder dropped inside
    itself is impossible in the tree, so no cycle check is needed here.
    """
    for i, (kind, item_id, parent) in enumerate(entries):
        if kind == "folder":
            db.execute("UPDATE sheet_folders SET parent_id = ?, order_index = ? WHERE id = ?",
                       (parent, i, item_id))
        else:
            db.execute("UPDATE sheets SET folder_id = ?, order_index = ? WHERE id = ?",
                       (parent, i, item_id))
    db.commit()
