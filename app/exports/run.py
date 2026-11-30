# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Exporting the chosen workbooks (design log §105): file names, the default
Exports folder next to the project, the company header.

File names: "‹Project› – ‹Harness› – BOM – ‹date›.xlsx" (Manufacturing,
Infrastructure likewise); CSV adds the worksheet: "… – BOM – Wire List –
‹date›.csv". Several harnesses give separate files for every harness.
"""

from __future__ import annotations

import datetime
from dataclasses import dataclass, field
from pathlib import Path

from app.database.connection import db
from app.exports import build, writers
from app.exports.tables import Header, Workbook

XLSX, CSV, PDF = "xlsx", "csv", "pdf"
FORMATS = {XLSX: "Excel (.xlsx)", CSV: "CSV (European Excel: ; and decimal comma)", PDF: "PDF"}
BOM, MANUFACTURING = "BOM", "Manufacturing"


@dataclass
class Choice:
    """What to export: harness ids, which of their workbooks, and the infrastructure."""
    harnesses: list[int] = field(default_factory=list)
    workbooks: set[str] = field(default_factory=lambda: {BOM, MANUFACTURING})
    infrastructure: bool = False


def default_folder() -> Path:
    from app.models.project import project
    base = project.path.parent if project.path is not None else Path.home()
    return base / "Exports"


def header() -> Header:
    from app.models.project import project
    from app.exports.logo import decode
    png = decode(str(db.get_project_setting("company_logo_png", "") or ""))
    return Header(project=project.name or "Project", date=datetime.date.today().isoformat(),
                  company=str(db.get_project_setting("company_name", "") or ""), logo_png=png)


def safe(name: str) -> str:
    """A file-name-safe version of a name (no / \\ : * ? \" < > |)."""
    return "".join("-" if ch in '/\\:*?"<>|' else ch for ch in name).strip() or "unnamed"


def workbooks(choice: Choice, pieces: bool = True) -> list[Workbook]:
    books: list[Workbook] = []
    for hid in choice.harnesses:
        if BOM in choice.workbooks:
            books.append(build.bom_workbook(hid, pieces))
        if MANUFACTURING in choice.workbooks:
            books.append(build.manufacturing_workbook(hid))
    if choice.infrastructure:
        books.append(build.infrastructure_workbook(pieces))
    return books


def file_names(book: Workbook, fmt: str, head: Header) -> list[str]:
    """The files one workbook is written to (CSV: one per worksheet)."""
    if book.kind == "Infrastructure":
        stem = f"{safe(head.project)} – Infrastructure"
    else:
        stem = f"{safe(head.project)} – {safe(book.subject)} – {book.kind}"
    if fmt == CSV:
        return [f"{stem} – {safe(t.name)} – {head.date}.csv" for t in book.tables]
    return [f"{stem} – {head.date}.{fmt}"]


def planned_files(choice: Choice, fmt: str, folder: Path) -> list[Path]:
    """The files an export would write (to ask before replacing existing ones)."""
    head = header()
    names: list[str] = []
    for hid in choice.harnesses:
        name = db.fetchone("SELECT name FROM harnesses WHERE id = ?", (hid,))
        subject = name["name"] if name else "?"
        for kind in (BOM, MANUFACTURING):
            if kind in choice.workbooks:
                tables = (["Components", "Wire List"] if kind == BOM else
                          ["Wire List", "Connector Pin Table", "Unconnected Pins", "Unassigned",
                           "Connections", "Design Rules", "Segments"])
                stub = Workbook(kind, subject, "", [_stub(t) for t in tables])
                names += file_names(stub, fmt, head)
    if choice.infrastructure:
        names += file_names(build.infrastructure_workbook(False), fmt, head)
    return [folder / n for n in names]


def _stub(name: str):
    from app.exports.tables import Table
    return Table(name, "", [])


def export(choice: Choice, fmt: str, folder: Path, pieces: bool = True) -> list[Path]:
    """Write the chosen workbooks in one format; returns the files written."""
    head = header()
    written: list[Path] = []
    for book in workbooks(choice, pieces):
        names = file_names(book, fmt, head)
        if fmt == XLSX:
            written.append(writers.write_xlsx(book, folder / names[0], head))
        elif fmt == PDF:
            written.append(writers.write_pdf(book, folder / names[0], head, pieces))
        else:
            for table, name in zip(book.tables, names):
                written.append(writers.write_csv(table, folder / name, pieces))
    return written
