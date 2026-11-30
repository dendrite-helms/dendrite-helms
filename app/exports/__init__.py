# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — report exports (Phase 7c, design log §105).

tables.py    a format-neutral workbook: named worksheets of rows
build.py     the BOM, Manufacturing and Infrastructure workbooks from the reports
writers.py   Excel (.xlsx), CSV (European: ; and decimal comma) and PDF
run.py       file names, the exports folder, writing the chosen workbooks
"""
