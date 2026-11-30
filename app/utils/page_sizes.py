# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — standard and custom page size definitions.
All dimensions in millimetres (width, height).
"""

from __future__ import annotations
from dataclasses import dataclass


@dataclass
class PageSize:
    name: str
    width_mm: float
    height_mm: float
    is_custom: bool = False

    def landscape(self) -> "PageSize":
        """Return a landscape orientation variant."""
        if self.width_mm >= self.height_mm:
            return self
        return PageSize(
            name=f"{self.name} (Landscape)",
            width_mm=self.height_mm,
            height_mm=self.width_mm,
            is_custom=self.is_custom,
        )

    def portrait(self) -> "PageSize":
        """Return a portrait orientation variant."""
        if self.height_mm >= self.width_mm:
            return self
        return PageSize(
            name=f"{self.name} (Portrait)",
            width_mm=self.height_mm,
            height_mm=self.width_mm,
            is_custom=self.is_custom,
        )

    def __str__(self) -> str:
        return f"{self.name} ({self.width_mm:.0f} × {self.height_mm:.0f} mm)"


# ── ISO A-series ──────────────────────────────────────────────────────────────
A4  = PageSize("A4",   210,  297)
A3  = PageSize("A3",   297,  420)
A2  = PageSize("A2",   420,  594)
A1  = PageSize("A1",   594,  841)
A0  = PageSize("A0",   841, 1189)

# ── US formats ────────────────────────────────────────────────────────────────
US_LETTER   = PageSize("US Letter",  215.9, 279.4)
US_TABLOID  = PageSize("US Tabloid", 279.4, 431.8)
US_D        = PageSize("ANSI D",     558.8, 863.6)
US_E        = PageSize("ANSI E",     863.6, 1117.6)

# ── Harness table formats ─────────────────────────────────────────────────────
HARNESS_TABLE_SMALL  = PageSize("Harness Table (2 m × 0.8 m)",  2000,  800, is_custom=True)
HARNESS_TABLE_MEDIUM = PageSize("Harness Table (5 m × 1 m)",    5000, 1000, is_custom=True)
HARNESS_TABLE_LARGE  = PageSize("Harness Table (10 m × 1 m)",  10000, 1000, is_custom=True)

# ── Master list (in display order) ───────────────────────────────────────────
STANDARD_SIZES: list[PageSize] = [
    A4, A3, A2, A1, A0,
    US_LETTER, US_TABLOID, US_D, US_E,
    HARNESS_TABLE_SMALL, HARNESS_TABLE_MEDIUM, HARNESS_TABLE_LARGE,
]

STANDARD_SIZE_NAMES: list[str] = [s.name for s in STANDARD_SIZES]


def get_standard_size(name: str) -> PageSize | None:
    """Look up a standard page size by name."""
    for s in STANDARD_SIZES:
        if s.name == name:
            return s
    return None


def make_custom_size(name: str, width_mm: float, height_mm: float) -> PageSize:
    """Create a custom page size."""
    return PageSize(name=name, width_mm=width_mm, height_mm=height_mm, is_custom=True)
