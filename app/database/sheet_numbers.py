# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — sheet numbers (design log §120).

Each sheet has a number the user sets: free text such as 1, A_01, 01_A1. It
is kept when sheets are reordered, and is what a port's zone reference shows
("01_A1.B4"). Numbers are unique in the project (ignoring case: "a_01" and
"A_01" would read the same on a drawing). A new sheet gets the next number
after the last sheet's (01_A2 → 01_A3). Renumber Sheets… renames many at once
(rename_ids_dialog).
"""

from __future__ import annotations

import re

from app.database.connection import db

MAX_LENGTH = 20


def sheet_numbers() -> dict[int, str]:
    """sheet id → its number ('' if it has none), in the Sheet tree's order."""
    return {r["id"]: (r["number"] or "").strip()
            for r in db.fetchall("SELECT id, number FROM sheets ORDER BY order_index, id")}


def sheet_label(sheet_id: int) -> str:
    """'01_A1  Power & Signals' (the frame, the Sheet tree); the name alone without a number."""
    row = db.fetchone("SELECT name, number FROM sheets WHERE id = ?", (sheet_id,))
    if row is None:
        return ""
    number = (row["number"] or "").strip()
    return f"{number}  {row['name']}" if number else row["name"]


def _check(number: str) -> str:
    number = number.strip()
    if len(number) > MAX_LENGTH:
        raise ValueError(f"A sheet number has at most {MAX_LENGTH} characters.")
    return number


def sheet_with_number(number: str, except_ids: set[int]) -> str | None:
    """The name of another sheet with this number, if any."""
    for r in db.fetchall("SELECT id, name, number FROM sheets"):
        if r["id"] not in except_ids and (r["number"] or "").strip().casefold() == number.casefold():
            return r["name"]
    return None


def set_sheet_number(sheet_id: int, number: str) -> str:
    """Give a sheet a number; '' clears it. Raises ValueError if another sheet has it."""
    number = _check(number)
    if number:
        other = sheet_with_number(number, {sheet_id})
        if other is not None:
            raise ValueError(f"Sheet '{other}' already has the number {number}.")
    db.execute("UPDATE sheets SET number = ? WHERE id = ?", (number or None, sheet_id))
    db.commit()
    return number


def rename_sheet_numbers(renames: list[tuple[int, str]]) -> None:
    """Many at once (Renumber Sheets…): swaps are fine; a clash with a sheet left out is refused."""
    new = {sid: _check(n) for sid, n in renames}
    seen: dict[str, int] = {}
    for sid, number in new.items():
        if not number:
            continue
        key = number.casefold()
        if key in seen:
            raise ValueError(f"Two sheets would have the number {number}.")
        seen[key] = sid
        other = sheet_with_number(number, set(new))
        if other is not None:
            raise ValueError(f"Sheet '{other}' already has the number {number}.")
    for sid, number in new.items():
        db.execute("UPDATE sheets SET number = ? WHERE id = ?", (number or None, sid))
    db.commit()


def next_sheet_number() -> str:
    """
    The number for a new sheet: the last numbered sheet's (in the Sheet tree)
    counted on — its last digits, keeping their width (01_A2 → 01_A3, A_09 →
    A_10); a number without digits gets a 2 (A → A2). With no numbers yet: 1.
    Always one no other sheet has.
    """
    numbers = [n for n in sheet_numbers().values() if n]
    used = {n.casefold() for n in numbers}
    if not numbers:
        k = 1
        while str(k) in used:
            k += 1
        return str(k)
    m = re.match(r"^(.*?)(\d+)(\D*)$", numbers[-1])
    if m is None:
        prefix, value, width, suffix = numbers[-1], 1, 1, ""
    else:
        prefix, digits, suffix = m.groups()
        value, width = int(digits), len(digits)
    while True:
        value += 1
        candidate = f"{prefix}{value:0{width}d}{suffix}"
        if candidate.casefold() not in used:
            return candidate


def duplicate_sheet_numbers() -> dict[str, list[int]]:
    """number → the sheets sharing it (two or more), e.g. after an import."""
    by: dict[str, list[int]] = {}
    for sid, number in sheet_numbers().items():
        if number:
            by.setdefault(number.casefold(), []).append(sid)
    return {k: v for k, v in by.items() if len(v) > 1}
