# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — application-wide constants.
"""

APP_NAME        = "Dendrite HELMS"
APP_SUBTITLE    = "Harness, Electrical Logic Manager and Simulations"
APP_VERSION     = "0.1.1"
APP_FULL_TITLE  = f"{APP_NAME} — {APP_SUBTITLE}"

PROJECT_EXTENSION   = ".dhelms"
PROJECT_FILTER      = f"Dendrite HELMS Project (*{PROJECT_EXTENSION})"

# ── Sheet types ───────────────────────────────────────────────────────────────
SHEET_TYPE_LOGICAL  = "logical"
SHEET_TYPE_HARNESS  = "harness"

# ── Default grid settings (mm) ───────────────────────────────────────────────
DEFAULT_DISPLAY_GRID_MM = 2.0
DEFAULT_SNAP_GRID_MM    = 0.5

# ── Default project settings ─────────────────────────────────────────────────
DEFAULT_JUMPER_LENGTH_MM    = 200
DEFAULT_AMBIENT_TEMP_C      = 85
DEFAULT_SPLICE_BOM_THRESHOLD = 10.0  # mm²
WIRE_ENFORCEMENT_OFF        = "off"
WIRE_ENFORCEMENT_WARN       = "warn"
WIRE_ENFORCEMENT_STRICT     = "strict"

# ── Canvas ────────────────────────────────────────────────────────────────────
ZOOM_MIN            = 0.02
ZOOM_MAX            = 50.0
ZOOM_FACTOR         = 1.15
CANVAS_PADDING_MM   = 20.0   # empty space around page

# ── Colours (hex) ─────────────────────────────────────────────────────────────
COLOR_PAGE_BG           = "#FFFFFF"
COLOR_CANVAS_BG         = "#C8C8C8"   # grey area outside page
COLOR_GRID_MINOR        = "#E0E0E0"
COLOR_GRID_MAJOR        = "#C0C0C0"
COLOR_PAGE_BORDER       = "#888888"
COLOR_RULER_BG          = "#F0F0F0"
COLOR_RULER_TEXT        = "#333333"
COLOR_RULER_TICK        = "#888888"
COLOR_MINIMAP_VIEWPORT  = "#2060C0"

# ── UI dimensions ─────────────────────────────────────────────────────────────
RULER_SIZE_PX       = 20
MINIMAP_SIZE_PX     = 180
