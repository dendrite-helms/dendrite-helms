# Dendrite HELMS

Wire harness design tool (schematic capture, harness topology, BOMs and
reports) — Python 3.12, PySide6, SQLite. Project files are `.dhelms`.
The user is a harness engineer, not a software engineer: write to them in
plain language, explain choices with examples.

## Where things are written down

- `docs/design-log.md` — every decision and what was built, by section (§).
  Read the section before changing a feature. The newest sections are at the end.
- `docs/CLAUDE.md` — one entry per built phase: the modules, functions and
  tables it added. Search it for a feature's code before exploring.
- `docs/Terminology.md` — the glossary; use its words in the UI and in messages.
- `Test Lists/` — hand-test checklists; `Phase N/testProject/` — demo projects.

## How the work goes

1. **Design first.** A new phase starts with a design discussion in the chat:
   each choice with its options, what each means in practice, an example, and
   the advised one marked "(recommended)" in words (no symbols). The user
   answers by number or "all as recommended". Record the decision as a new
   design-log section before building.
2. **Build in parts**, each hand-tested by the user before the next.
3. **Each part ends with:** tests in `tests/`, a demo project made by a new
   `scripts/add_phaseN_demo.py`, a hand-test list, the design log's
   "Built" entry, `docs/CLAUDE.md`, the glossary, and its page in the user
   guide (`docs/guide/`, §186; no [PLANNED] features in it; a new tool or window also gets
   its F1 entry in `help_window.CONTEXT`).
4. **Commit and push only when the user says so.** Suggest it at milestones.

## Rules that must not be broken

- **Never overwrite or delete a file in `Phase N/testProject/`** that you did
  not create in this session: they are the user's test files. Demos go to a
  new file name; inspect copies, not the originals.
- **The user's own demo saves stay out of commits** (modified `.dhelms` /
  `.json` in `Phase N/testProject/`, and `*.bak` files): stage files by name.
- **A changed database needs all four:** the table in `app/database/schema.py`,
  a `_migrate_to_N` in `migrations.py` with `SCHEMA_VERSION` raised, the
  entry in `MIGRATIONS`, and a test that an older file opens.
- **Nothing changes for existing projects until the user chooses it** — new
  looks and behaviours are additions (Standard layout, the box, the block).
- `app/database/` and `app/models/` stay free of Qt.
- Every user action that writes is one named undo step (`undo.step` / `@named`).
- Dialog tests must patch `QMessageBox` (a modal box hangs the run).

## Running and checking

All inside the venv (`venv/bin/python`); zero issues is the standard.

    QT_QPA_PLATFORM=offscreen venv/bin/python -m pytest -q      # about 3.5 minutes
    venv/bin/ruff check app tests scripts
    venv/bin/pyright
    venv/bin/python app/main.py                                 # the app

## Agents (`.claude/agents/`) — run them without being asked

The user has asked (2026-11-16) for these three checkers to be used
automatically, at these points, without naming them each time:

| When | Agent |
|---|---|
| After a build part's code is written, and again before any commit | `test-runner` — the suite, Ruff and Pyright; reports failures only |
| Whenever the file version (schema) was raised | `file-upgrade-checker` — copies of every demo project open with the new version |
| After a change to a window, dialog or what a sheet shows, before the hand test | `screenshot-checker` — a picture from a demo copy, judged against what is expected |

Fix what they report before going on; tell the user which ran and what they
found. A small fix (one file, a few lines) needs only `test-runner`.

Everything else stays in the main session, which knows what was decided and
why: the design discussion, the build, the demo project, the design log's
"Built" entry, the hand-test list, and the commit (only when the user says so).

## Current state

Schema version 41. Built through Phase 11 (11e views, symbols and editor;
11d part 1 company frames). **11d part 2 (DXF export) is not decided — do not
build it unasked.** Next by the user's order: Phase 13 (Module System), then
Phase 12 (Multi-User); both need their design discussion first. Also part of Phase 11 (added 2026-11-18): 11f the Mac app and its disk image (§168, `scripts/build_mac_app.sh` — the user works with the installed app, so rebuild it after changes they should try); 11g Claude Code rearranging sheets, mating, test contacts (§169, schema 37); 11h wire colours and devices without terminals (§170); 11i test contacts drawn with connector pin ends (§171); 11j built-in connector pin names inside the device (§172); 11k Claude Code deletes, moves and lines up labels, pins without a gender drawn plain (§173); 11l the Data menu and Symbol Layouts as a tab of the Database Editor (§174; an icon strip is planned, not built). 11m component values: Value and Rating on devices, drawn under the designation, a BOM column (§175; schema 38); 11n test points on device pins, Claude Code turning items, label and harness fixes (§176; part 11n-1 built, with test points as a special kind of connector, schema 39; 11n-2, devices that can be part of a harness, decided, built after 11n-1's hand test). Built 2026-11-23, hand tests open: §177 harness-sheet items turned by hand per sheet (schema 40), §178 the tool strip (a Database Editor strip is decided for later, not built), §179 settings export / import and project templates. Built 2026-11-24: §181 wiring tables for splices, and Claude Code placing wiring tables (11p). Built 2026-11-26: §182 part 1, markups (shapes and text on sheets, schema 41; 11q); part 2, Claude Code adding them, after its hand test. Built 2026-12-02/03: §186 the guide (Help menu, guide window, Getting Started with the Trailer Lighting example, glossary, shortcuts; part 2 the User Guide's nine chapters; part 3 F1 / Help Here by context; 11s). Open hand
tests are listed under "Next up" in `docs/CLAUDE.md`.
