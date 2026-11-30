# SPDX-License-Identifier: AGPL-3.0-or-later
"""
A workbook independent of the file format: worksheets (tables) of rows.

A row is a heading (a BOM category: bold, across the sheet), a line, or a
piece nested under the line before it (indented; grouped in Excel). A row
marked warn is amber, like the notes in the Project Navigator. Values are
text or numbers; the writers format them.
"""

from __future__ import annotations

from dataclasses import dataclass, field

HEADING, LINE, PIECE = "heading", "line", "piece"


@dataclass
class Row:
    values: list[object]
    kind: str = LINE
    warn: bool = False


@dataclass
class Table:
    name: str                      # the worksheet's name (and in CSV file names)
    title: str                     # shown above it
    columns: list[str]
    rows: list[Row] = field(default_factory=list)
    numeric: set[int] = field(default_factory=set)    # right-aligned columns
    group_column: str = ""         # CSV: heading rows become this first column
    empty_text: str = "Nothing to list."

    def lines(self) -> list[Row]:
        return [r for r in self.rows if r.kind == LINE]


@dataclass
class Workbook:
    kind: str                      # "BOM", "Manufacturing", "Infrastructure"
    subject: str                   # the harness name, or "Infrastructure"
    title: str                     # e.g. "Harness BOM — Engine Harness"
    tables: list[Table] = field(default_factory=list)


@dataclass
class Header:
    """What every export shows at the top: company, logo, project, date."""
    project: str
    date: str
    company: str = ""
    logo_png: bytes | None = None
