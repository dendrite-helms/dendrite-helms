# SPDX-License-Identifier: AGPL-3.0-or-later
"""
A harness's file set (Phase 11c part 3, design log §162 point 8c): a folder
"‹Project› – ‹Harness›" with the harness sheet's PDF (at sheet size, fitted
or in 1:1 tiles) and the harness's BOM (Components, Wire List) and — ticked —
Manufacturing workbooks in the chosen formats, as Export Reports writes them.
A tick joins the PDF reports onto the drawing as one PDF.

Written by File → Export Harness File Sets… (into Exports) and by Release
Project Version (into the version's folder in Exports/Released).
"""

from __future__ import annotations

import datetime
from dataclasses import dataclass, field
from pathlib import Path

from app.database.connection import db
from app.exports import package, run, sheet_pdf
from app.exports import sheet_pages as sp
from app.exports.sheet_pdf import Options, SheetJob


@dataclass
class FileSet:
    """What a file set holds."""
    formats: list[str] = field(default_factory=lambda: [run.PDF, run.XLSX])
    manufacturing: bool = True
    join: bool = False                  # the PDF reports onto the drawing, as one PDF
    sheet_mode: str = sp.SIZE           # a harness sheet of no standard size: SIZE | FIT | TILES
    fit_paper: str = "A3"
    tile_paper: str = "A4"
    pieces: bool = True                 # BOM lines with what each counts

    def workbooks(self) -> set[str]:
        return {run.BOM, run.MANUFACTURING} if self.manufacturing else {run.BOM}

    def mode_for(self, width_mm: float, height_mm: float) -> tuple[str, str]:
        """(mode, paper) for a harness sheet of this size: a standard size comes out at its size."""
        if sp.is_standard(width_mm, height_mm) or self.sheet_mode == sp.SIZE:
            return sp.SIZE, self.fit_paper
        return self.sheet_mode, (self.tile_paper if self.sheet_mode == sp.TILES else self.fit_paper)


def harness_name(harness_id: int) -> str:
    row = db.fetchone("SELECT name FROM harnesses WHERE id = ?", (harness_id,))
    return row["name"] if row else "?"


def harness_sheet(harness_id: int) -> int | None:
    """The harness's harness sheet, if it has one."""
    row = db.fetchone("SELECT id FROM sheets WHERE harness_id = ? AND sheet_type = 'harness'", (harness_id,))
    return row["id"] if row else None


def _stem(harness_id: int) -> str:
    from app.models.project import project
    return f"{run.safe(project.name or 'Project')} – {run.safe(harness_name(harness_id))}"


def folder_name(harness_id: int) -> str:
    """ "‹Project› – ‹Harness›" """
    return _stem(harness_id)


def joined(fs: FileSet, has_sheet: bool) -> bool:
    return fs.join and has_sheet and run.PDF in fs.formats


def planned(harness_id: int, fs: FileSet, has_sheet: bool) -> list[str]:
    """The names of the files a harness's set will hold."""
    date = datetime.date.today().isoformat()
    stem = _stem(harness_id)
    choice = run.Choice([harness_id], fs.workbooks())
    names: list[str] = []
    if joined(fs, has_sheet):
        names.append(f"{stem} – {date}.pdf")
    elif has_sheet:
        names.append(f"{stem} – Harness Sheet – {date}.pdf")
    for fmt in fs.formats:
        if fmt == run.PDF and joined(fs, has_sheet):
            continue
        names += [p.name for p in run.planned_files(choice, fmt, Path("."))]
    return names


def write(harness_id: int, parent: Path, fs: FileSet, job: SheetJob | None = None,
          opts: Options | None = None) -> list[Path]:
    """
    One harness's file set into parent/‹Project› – ‹Harness›/. job: its
    harness sheet, ready to draw (None: the harness has no harness sheet —
    the reports alone). Returns the files written.
    """
    opts = opts or Options()
    folder = parent / folder_name(harness_id)
    folder.mkdir(parents=True, exist_ok=True)
    date = datetime.date.today().isoformat()
    stem = _stem(harness_id)
    choice = run.Choice([harness_id], fs.workbooks())
    written: list[Path] = []
    together = joined(fs, job is not None)
    if job is not None:
        if together:
            path = folder / f"{stem} – {date}.pdf"
            spec = package.Spec(title=harness_name(harness_id), reports=choice, pieces=fs.pieces)
            written.append(package.write([job], path, Options(opts.black_and_white, opts.long_pages), spec))
        else:
            path = folder / f"{stem} – Harness Sheet – {date}.pdf"
            written.append(sheet_pdf.write_pdf([job], path, Options(opts.black_and_white, opts.long_pages)))
    for fmt in fs.formats:
        if fmt == run.PDF and together:
            continue
        written += run.export(choice, fmt, folder, fs.pieces)
    return written
