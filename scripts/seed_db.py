# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Import, export, or create projects from the component seed library.

Usage:
    python scripts/seed_db.py import <project.dhelms> [--seed <file.json>]
    python scripts/seed_db.py export <project.dhelms> [--out <file.json>]
    python scripts/seed_db.py create <project.dhelms> "Project Name"

import  — adds the seed file's components, vehicle sections and harnesses
          (default: seeds/components.json). Anything whose name already
          exists is skipped, so re-running is safe.
export  — writes the project's library to a seed file
          (default: seeds/exported.json).
create  — creates a blank project with a default "Sheet 1".

See app/utils/seed_importer.py for the file format.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.models.project import ProjectModel
from app.utils.seed_importer import (
    DEFAULT_SEED_PATH, SeedFormatError, export_to_seed_file, import_seed_file,
)


def _open(path: Path) -> ProjectModel:
    if not path.exists():
        sys.exit(f"Project file not found: {path}")
    project = ProjectModel()
    project.open_project(path)
    return project


def cmd_import(args) -> None:
    project = _open(args.project)
    try:
        result = import_seed_file(args.seed)
    except SeedFormatError as e:
        project.close_project()
        sys.exit(f"Nothing imported: {e}")
    project.close_project()
    print(f"Imported {args.seed} into {args.project}")
    print(result.summary())


def cmd_export(args) -> None:
    project = _open(args.project)
    try:
        count = export_to_seed_file(args.out)
    except ValueError as e:
        project.close_project()
        sys.exit(f"Nothing exported: {e}")
    project.close_project()
    print(f"Exported {count} components to {args.out}")


def cmd_create(args) -> None:
    if args.project.exists():
        sys.exit(f"Refusing to overwrite existing file: {args.project}")
    project = ProjectModel()
    project.new_project(args.project, args.name)
    project.create_sheet("Sheet 1", "logical", "A4", 210, 297)
    project.close_project()
    print(f"Created {args.project} ('{args.name}', with Sheet 1)")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Dendrite HELMS component seed library tool.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("import", help="import a seed file into a project")
    p.add_argument("project", type=Path)
    p.add_argument("--seed", type=Path, default=DEFAULT_SEED_PATH)
    p.set_defaults(func=cmd_import)

    p = sub.add_parser("export", help="export a project's library to a seed file")
    p.add_argument("project", type=Path)
    p.add_argument("--out", type=Path, default=ROOT / "seeds" / "exported.json")
    p.set_defaults(func=cmd_export)

    p = sub.add_parser("create", help="create a blank project with a default sheet")
    p.add_argument("project", type=Path)
    p.add_argument("name")
    p.set_defaults(func=cmd_create)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
