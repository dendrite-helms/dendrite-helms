# SPDX-License-Identifier: AGPL-3.0-or-later
"""
What an Export PDF is made of, and the named publications kept in the project
(Phase 11c part 2, design log §162 points 2–4 and 8c).

A `Publication` is the Export PDF dialog's choices: which sheets and how each
comes out, the papers, the ticks, and — for a package — cover, sheet index
and reports. Saved under a name ("Service manual – lighting") it is made
again in one click: an export of the sheets as they stand, never a release.
Sheets and harnesses deleted since are left out when it is made.

Stored as JSON in the project setting `publications`.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field

from app.database.connection import db

THIS, CHOSEN, PACKAGE = "this", "chosen", "package"
PACKAGE_TITLE = "Drawing Package"
_KEY = "publications"


@dataclass
class Publication:
    name: str = ""                                   # "" = not saved: the dialog's choices as they are
    what: str = CHOSEN                               # THIS | CHOSEN | PACKAGE
    sheets: list[list] = field(default_factory=list)     # [[sheet id, mode]] in the Sheet tree's order
    fit_paper: str = "A3"
    tile_paper: str = "A4"
    long_pages: str = "userunit"
    mark_unreleased: bool = True
    black_and_white: bool = False
    # A package:
    cover: bool = True
    index: bool = True
    report_harnesses: list[int] = field(default_factory=list)
    workbooks: list[str] = field(default_factory=lambda: ["BOM"])
    infrastructure: bool = True
    pieces: bool = True

    @property
    def package(self) -> bool:
        return self.what == PACKAGE

    @property
    def title(self) -> str:
        """What the cover and the file name call it."""
        return self.name or PACKAGE_TITLE

    def sheet_modes(self) -> list[tuple[int, str]]:
        return [(int(sid), str(mode)) for sid, mode in self.sheets]


def default_package() -> Publication:
    """A package as first offered: every sheet, BOM for every harness, Infrastructure (§162 point 4)."""
    harnesses = [r["id"] for r in db.fetchall("SELECT id FROM harnesses ORDER BY order_index, name")]
    return Publication(what=PACKAGE, report_harnesses=harnesses)


def _from_dict(data: dict) -> Publication | None:
    known = Publication.__dataclass_fields__
    try:
        pub = Publication(**{k: v for k, v in data.items() if k in known})
        pub.sheets = [[int(s), str(m)] for s, m in pub.sheets]
        pub.report_harnesses = [int(h) for h in pub.report_harnesses]
        pub.workbooks = [str(w) for w in pub.workbooks]
    except (TypeError, ValueError):
        return None
    return pub if pub.name else None


def all_publications() -> list[Publication]:
    """The project's saved publications, by name."""
    try:
        raw = json.loads(str(db.get_project_setting(_KEY, "") or "[]"))
    except ValueError:
        return []
    out = [p for p in (_from_dict(d) for d in raw if isinstance(d, dict)) if p is not None]
    return sorted(out, key=lambda p: p.name.lower())


def get(name: str) -> Publication | None:
    return next((p for p in all_publications() if p.name == name), None)


def _store(pubs: list[Publication]) -> None:
    db.set_project_setting(_KEY, json.dumps([asdict(p) for p in pubs], ensure_ascii=False))


def save(pub: Publication) -> None:
    """Keep a publication under its name (replacing one of that name)."""
    name = " ".join(pub.name.split())
    if not name:
        raise ValueError("A publication needs a name.")
    if len(name) > 60:
        raise ValueError("A publication's name can be at most 60 characters long.")
    pub.name = name
    _store([p for p in all_publications() if p.name != name] + [pub])


def delete(name: str) -> None:
    _store([p for p in all_publications() if p.name != name])


def present(pub: Publication) -> Publication:
    """The publication with only the sheets and harnesses the project still has."""
    sheets = {r["id"] for r in db.fetchall("SELECT id FROM sheets")}
    harnesses = {r["id"] for r in db.fetchall("SELECT id FROM harnesses")}
    out = Publication(**asdict(pub))
    out.sheets = [[s, m] for s, m in pub.sheet_modes() if s in sheets]
    out.report_harnesses = [h for h in pub.report_harnesses if h in harnesses]
    return out
