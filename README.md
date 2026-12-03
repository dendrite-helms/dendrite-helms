<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="resources/logo/dendrite-logo-dark.svg">
    <img src="resources/logo/dendrite-logo.svg" alt="Dendrite HELMS" width="460">
  </picture>
</p>

# Dendrite HELMS

**Harness, Electrical Logic Manager and Simulations**

A desktop tool for designing vehicle wire harnesses, from the schematic to the
manufacturing documents. You draw what connects to what on **logical sheets**,
lay out the physical harness with real lengths on **harness sheets**, and the
program produces the BOMs, wire lists, connector wiring tables and exports a
harness shop needs.

Dendrite HELMS is written in Python with Qt (PySide6). It runs on macOS,
Windows and Linux, and keeps each project in a single SQLite file (`.dhelms`).

> **Status:** in active development, not yet released. Phases 1–10 are done
> and Phase 11 is built with hand tests open (see [Roadmap](#roadmap)).
> Dendrite HELMS is free software under the
> [GNU Affero General Public License v3](#license).

| Logical sheet (the schematic) | Harness sheet (the physical harness) |
|---|---|
| ![A logical sheet](UI%20Proposal/3%20Logical%20sheet%20-%20Refined.png) | ![A harness sheet](UI%20Proposal/6%20Accessories%20-%20Engine%20Harness.png) |

---

## Contents

- [Where the name comes from](#where-the-name-comes-from)
- [What it does](#what-it-does)
- [Downloads](#downloads)
- [Installation](#installation): [macOS](#macos), [Windows](#windows), [Linux](#linux)
- [First steps](#first-steps)
- [For testers](#for-testers)
- [Terminology](#terminology)
- [Roadmap](#roadmap) and [Beyond vehicles](#beyond-vehicles)
- [Repository layout](#repository-layout)
- [Development](#development)
- [Documentation](#documentation)

---

## Where the name comes from

**Dendrite.** A dendrite is the branching extension of a nerve cell, carrying
signals from one cell to the next. A wire harness looks and works the same
way: a trunk that branches again and again to carry power and signals around
a vehicle, which is its nervous system.

**HELMS** stands for **H**arness, **E**lectrical **L**ogic **M**anager and
**S**imulations. It also suggests a ship's helm, the place you steer from.
"Simulations" looks ahead to the calculations the program grows into, such as
current capacity and voltage drop.

- **Full name** (documents, title blocks): *Dendrite HELMS*
- **Short name** (everyday use, window titles): *Dendrite*
- **Project files:** `.dhelms`

## What it does

**Library (Database Editor)**
- Components with pins, symbols and attributes: devices, LV and HV
  connectors, wires, multi-core and HV cables, terminals, seals, busbars,
  harness accessories (conduit, sleeve, tape, clamps, grommets, ID tags).
- Pin Tables, Terminal Groups and automatic terminal assignment by wire type.
- Mating lists ("DT06-2S mates with DT04-2P"), internal part numbers, Parts
  Assembly Tables for HV connectors.
- Devices with built-in connectors and attached cables, cable assemblies and
  device assemblies.
- Library import and export as JSON, and a seed library of demo components.

**Logical sheets (the schematic)**
- Orthogonal wire drawing with grid and pin snapping, junctions, splices,
  net labels and sheet ports.
- Nets that span sheets by name, with a "connect?" question before two named
  nets are joined. Wire IDs (W001 …) and wire types.
- IEC 81346 reference designations (A1, X1, K1 …), multi-sheet instances of
  one item, a sheet frame with zones and cross-references.
- Connectors that snap together are mated, and their nets join through the
  mating.

**Harness sheets (the physical harness)**
- Connectors, device references, breakout points and segments with typed
  lengths. Wires are routed through the segments, and each wire's length is
  the sum of its segments.
- True 1:1 scale sheets with a scale check, or not-to-scale A1–A4 sheets.
- Accessories placed along segments, splices, jumper loops and connector
  wiring tables.

**Reports and exports**
- Project Navigator: nets, design rule checks (DRC warnings), BOMs (harness,
  infrastructure, section), wire list and segment report.
- Exports to Excel, CSV and PDF, including manufacturing sheets (HV assembly
  steps, device assemblies).

**Everyday use**
- Device Tree organised by vehicle section and harness, with Cmd/Ctrl+click
  cross-navigation between the tree and the sheets.
- Sheet tabs and split view, a Properties panel for editing several items or
  wires at once, and Refined and Classic appearance styles.
- Projects are edited in a working copy, and the file changes only on Save.

## Downloads

Ready-made programs are on the
[**Releases**](https://github.com/dendrite-helms/dendrite-helms/releases) page,
one set per version:

| Download | What it is |
|---|---|
| `Dendrite-HELMS-<version>-macos-arm64.dmg` | **The Mac app, built and tried by the maintainer** (Apple Silicon Macs, M1 and later) |
| `…-macos-arm64-AUTOMATIC-BUILD.dmg` | The Mac app, built automatically |
| `…-windows-x64-AUTOMATIC-BUILD.zip` | Windows: unpack it, then start `Dendrite HELMS.exe` |
| `…-linux-x64-AUTOMATIC-BUILD.tar.gz` | Linux: unpack it, then start `Dendrite HELMS` |

> **⚠ Automatic builds are not tested by hand.** Every download marked
> `AUTOMATIC-BUILD` was built by GitHub from the source code when the version
> was tagged. Nobody has installed or tried that build; it may not start, or
> parts of it may not work on your system. Windows and Linux are not tested
> regularly yet. Each one says so again in an `AUTOMATIC-BUILD.txt` file.
> Please report what happens, working or not, under **Issues** — that is how
> these builds become tested ones.

The programs are not signed: Windows SmartScreen warns on the first start
(**More info → Run anyway**), and macOS asks once (see
[macOS: as an installed app](#macos-as-an-installed-app-dmg)). On Linux, Qt
needs a few system libraries (Ubuntu / Debian:
`sudo apt install libxcb-cursor0 libegl1 libgl1`).

To run the newest code, or on a system without a download, install from the
source code as below.

## Installation

Dendrite HELMS needs **Python 3.12**. Python 3.13 is not supported yet,
because of PySide6 compatibility. All other dependencies are in
`requirements.txt` and are installed into a virtual environment inside the
project folder.

### macOS

```bash
# 1. Python 3.12 (with Homebrew, https://brew.sh; git comes with the Xcode tools)
brew install python@3.12

# 2. Get the code
git clone https://github.com/dendrite-helms/dendrite-helms.git
cd dendrite-helms

# 3. Virtual environment and dependencies
python3.12 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# 4. Run
python app/main.py
```

### Windows

Install Python 3.12 from [python.org](https://www.python.org/downloads/)
(tick "Add python.exe to PATH") or with `winget install Python.Python.3.12`.
Install git with `winget install Git.Git`. Then, in PowerShell:

```powershell
git clone https://github.com/dendrite-helms/dendrite-helms.git
cd dendrite-helms

py -3.12 -m venv venv
venv\Scripts\activate
pip install -r requirements.txt

python app\main.py
```

If PowerShell refuses to run `activate` ("running scripts is disabled"),
allow local scripts once with
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

### Linux

On Ubuntu / Debian (Ubuntu 24.04 ships Python 3.12):

```bash
sudo apt install python3.12 python3.12-venv git
# Qt needs these for its window system plugin:
sudo apt install libxcb-cursor0 libegl1 libgl1

git clone https://github.com/dendrite-helms/dendrite-helms.git
cd dendrite-helms

python3.12 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

python app/main.py
```

On Fedora use `sudo dnf install python3.12 git xcb-util-cursor`. If Qt reports
*"Could not load the Qt platform plugin xcb"*, a system library is missing.
Run with `QT_DEBUG_PLUGINS=1` to see which one.

> Development and testing happen on macOS. Windows and Linux use the same
> code (PySide6 is cross-platform), but are not tested regularly yet.
> Keyboard shortcuts written as **Cmd** are **Ctrl** on Windows and Linux.

### macOS: as an installed app (.dmg)

To use Dendrite like any other Mac program — in Applications, in the Dock,
opening a `.dhelms` file with a double-click — build the app once from the
code (steps 1–3 above first):

```bash
pip install -r requirements-build.txt
scripts/build_mac_app.sh              # about 3 minutes
```

This makes `dist/Dendrite-HELMS-<version>.dmg`. Open it and drag
**Dendrite HELMS** onto **Applications**. The app is signed on the Mac that
built it, not by Apple: built and installed on the same Mac, it opens
normally. Copied to another Mac (AirDrop, mail, a download), macOS refuses it
the first time; open **System Settings → Privacy & Security** and click
**Open Anyway** below the message about Dendrite HELMS (once). It runs on
Apple Silicon Macs (M1 and later).

After updating the code (`git pull`), build and install the app again: an
installed app does not change by itself. A project saved by a newer
Dendrite cannot be opened by an older app (it says so and leaves the file as
it is). The installed app and `python app/main.py` share preferences and
the recent projects list.

### Updating

```bash
git pull
source venv/bin/activate              # Windows: venv\Scripts\activate
pip install -r requirements.txt       # in case dependencies changed
```

Opening a project made by an older version upgrades it automatically. A
backup copy (`<name>.dhelms.vN.bak`) is written next to it first.

## First steps

The **user guide** is in the program under **Help** (F1 opens it where you are), and on GitHub in
[`docs/guide/`](docs/guide/README.md): [Getting Started](docs/guide/getting-started.md)
builds a small trailer lighting harness step by step, and **Help → Open Example
Project** opens the finished result. In short:

1. Start the program. The **Start Window** lists recent projects. Choose
   **New Project** (or open one of the demos under `Phase 8/testProject/`,
   for example `Phase8c3bDemo.dhelms`).
2. Open the **Database Editor** (Cmd+D) to see the library. Select a
   component and click **Place on Sheet**.
3. Draw wires with the **Wire tool (W)** from pin to pin.
4. In the **Device Tree**, file devices under a **vehicle section** and
   connectors under a **harness**.
5. Add a **harness sheet** for a harness, place its connectors, draw segments
   and type their lengths.
6. Open the **Project Navigator** (Cmd+Shift+P) for nets, warnings, BOMs and
   exports.
7. **Save** (Cmd+S). Until you save, every edit lives in a working copy, and
   closing without saving discards it. **Undo** (Ctrl+Z / Cmd+Z) takes back
   one action at a time, also past a Save, until the project is closed.
8. **Another project beside it:** File → **Open Project in New Window…**
   (Cmd+Shift+O). Each window has its own project, Save and Undo.

### Working with Claude Code

[Claude Code](https://claude.com/claude-code) can read the project open in
Dendrite, including unsaved edits, point at items, wires and nets on the
canvas, and change the project: rename items, wires and nets, set wire
properties and segment lengths, move items between harnesses, place new
items beside what they connect to and draw their wires, connect sheets
through sheet ports, add sheets, and add components to the library from a
datasheet it reads (changing components that are already there is a
separate switch, off by default). Each request
is one **change set**, listed in the **Claude Code Changes** panel and undone
as one step. It never saves: you do.

1. In Dendrite: **Tools → Connect Claude Code…**, **Copy Command**.
2. Paste the command into a terminal, once. It contains a key that Dendrite
   made for this computer, so keep it to yourself.
3. Ask Claude Code about the project, for example: "Which wires in harness
   Body have no length?", "Show me X16 in Dendrite." or "Give the pump
   supply wires 0.75 mm²." When a change would join two nets or move wires
   along, Claude Code asks you first.

Dendrite listens only on this computer (127.0.0.1, port 47321), and only for
programs that have the key. The same window has an Off switch and a list of
what Claude Code read. What Claude Code reads is sent to Anthropic, as with
any work in Claude Code.

## For testers

Thank you for helping test Dendrite HELMS! Anyone can: clone the
repository, run the program and open issues.

**1. Install and run.** Take a [download](#downloads) or follow
[Installation](#installation) for your system. Testing on **Windows and
Linux** is especially useful, because development happens on macOS: trying an
automatic build and reporting whether it starts and works already helps.

**2. Get the newest version before each session:**

```bash
git pull
pip install -r requirements.txt       # venv active; only matters if dependencies changed
```

**3. Work with copies of the demo projects.** The demos are in
`Phase N/testProject/`. The newest and fullest is
`Phase 10/testProject/Phase10aDemo.dhelms`. Copy a demo to a folder outside
the repository, then open the copy. Saving into the repository's own files
makes `git pull` complain later.

**4. Follow a hand-test list.** `Test Lists/` has one checklist per feature.
Each test has an ID (such as **P1b**), says what to do, and what should
happen. Mark each one:

    [x]  works as described
    [!]  does NOT work, or behaves differently (add a note)
    [-]  skipped / not tested

Mark them in a copy of the list, or straight in the issue (next step), not in
the repository's file.

**5. Report on GitHub,** under **Issues → New issue**:
- **Hand-test results:** one issue per list, with the IDs and marks.
- **Bug report:** one issue per problem. Include the steps, what happened,
  what you expected, your OS and a screenshot.

Anything else, such as confusing wording, something missing or slow, is
welcome as a blank issue. [Terminology](#terminology) explains the program's
words.

**Good to know:**
- **Undo / Redo** are in the Edit menu, with the action's name ("Undo Draw
  Wire"); Edit → History goes back several steps at once. 100 steps; the
  history ends when the project is closed.
- Opening a project from an older version **upgrades** it and leaves a
  `.bak` copy next to it.
- Keyboard shortcuts written as **Cmd** are **Ctrl** on Windows and Linux.

## Terminology

The program's words are defined in full in
[`docs/Terminology.md`](docs/Terminology.md), which is the groundwork for the
How-to guide. The most important ones:

| Term | Meaning |
|---|---|
| **Project** | One design, such as a vehicle's whole electrical system, stored in one `.dhelms` file together with its own library. |
| **Library** | The components available to the project, edited in the Database Editor. |
| **Component** | One catalogue entry in the library: a connector housing, a wire type, a device, a terminal. Stored once, used many times. Never called a "part"; only *part number* keeps that word. |
| **Item** | One use of a component in the project, with a designation such as **X1** or **A1**. Shown in the Device Tree. |
| **Instance** | One drawing of an item on a sheet. An item can be drawn on several sheets; each drawing is an instance. |
| **Designation** | The item's name, by IEC 81346: **A** devices, **X** connectors, **K** relays, **F** fuses, **W** cables and so on. |
| **Device** | A box-like unit: ECU, relay, fuse, sensor, lamp, motor. Belongs to a **vehicle section**, not a harness. It can have built-in connectors and attached cables. |
| **Connector** | A connector housing at the end of a harness. Belongs to exactly one harness. LV and HV connectors are separate types. |
| **Vehicle section** | A physical area of the vehicle (Engine Bay, Dashboard …). Devices are filed under sections. |
| **Harness** | Everything built and delivered as one piece: its connectors, splices, wires, cables, terminals, seals, looms and accessories. One connector, one harness; one wire, one harness; one harness sheet per harness. |
| **Logical sheet** | The schematic, the **source of truth** for what connects to what. No lengths, no physical geometry. |
| **Harness sheet** | The physical layout of one harness: nodes, segments, lengths, accessories. It never creates connections, it only routes the wires from the logical sheets. |
| **Wire / leg** | A wire is drawn between pins; a **leg** is one straight piece of it between two corners. |
| **Net** | Everything that is electrically one node. Wires form a net by sharing a pin, a splice, a junction, a net name, a pair of sheet ports or a mated connector. Wires that only touch or cross are *not* joined. |
| **Junction / splice** | A **junction** is where a wire is deliberately ended on another wire. A **splice** is a real crimp or weld, and above 10 mm² it is a BOM line. |
| **Segment / breakout point** | A **segment** is a straight bundle section between two nodes, with a typed length. A **breakout point** is where the bundle splits. A wire's length is the sum of the segments on its route. |
| **Mated** | Two connectors from each other's "Mates with" lists, snapped together on a logical sheet. Their pins are joined. |
| **DRC** | Design rule checks, shown as warnings in the Project Navigator. |
| **Working copy** | The temporary copy a project is edited in. The `.dhelms` file changes only on Save. |

> **For developers:** the code uses different words. Code *instance* = UI
> **item**, and code *placement* = UI **instance**. New user-facing text
> always uses the UI words.

## Roadmap

| Phase | Content | Status |
|---|---|---|
| 1 | Foundation: application skeleton, SQLite schema, canvas, sheets | ✅ Done |
| 2 | Database Editor and symbol system | ✅ Done |
| 3 | Wire drawing and net connectivity | ✅ Done |
| 4 | Device Tree, instances, multi-sheet items, IEC 81346 | ✅ Done |
| 5 | Wire types and terminal system | ✅ Done |
| 6 | Harness sheets and topology: segments, lengths, splices | ✅ Done |
| 7 | Harness accessories, BOMs, reports and exports | ✅ Done |
| 8 | Advanced components: busbars, cables, HV, mating, devices with parts, assemblies | ✅ Done |
| 9 | Operations and undo: undo / redo for every edit, callable operations for AI | ✅ Done |
| 10 | AI integration (MCP): AI clients read, show and edit the project; change sets you review | ✅ Done |
| 11 | 11a–11e title block, formal revisions, PDF printing, views and symbol editor, company frames; 11f the Mac app (.dmg); 11g Claude Code rearranging sheets, mating, test contacts; 11h wire colours; 11i test contact symbols; 11j built-in pin names; 11k Claude Code label tools, pins without a gender; 11l the Data menu, Symbol Layouts as a tab; 11m component values; 11n test contacts on device pins; 11o turning harness items by hand, the tool strip, settings files and templates; 11p wiring tables for splices; 11q markups (shapes and text on sheets) | 🔧 Built, hand tests open (DXF export not decided) |
| 12 | Multi-user network database (PostgreSQL), accounts, locking, version history | Planned |
| 13 | Module system: reusable design modules across projects | Planned |
| 14 | Polish: keyboard shortcut profiles, performance | Planned |

The full phase descriptions are in `docs/design-log.md`, §28; why the order
changed in November 2026 (AI editing first) is in §143.

### Beyond vehicles

*Ideas for later, not yet planned in detail.* The way Dendrite separates the
logic (what connects to what) from the physical layout (where the wires run,
how long they are) fits other kinds of electrical work too:

- **Industrial control:** PLC I/O lists, terminal strips, control cabinet
  layouts and their wiring.
- **Building installations:** distribution boards in houses, buildings and
  factories, single-line diagrams, cable sizing and voltage drop.

Interested in one of these? Open an issue and describe how you would use it.
That helps decide which direction comes first.

## Repository layout

```
app/                  the program
├── main.py           entry point (python app/main.py)
├── windows/          main window, dialogs, panels
├── canvas/           sheet scenes, drawn items, drawing tools
├── database/         SQLite schema, migrations and queries
├── models/           data classes
├── exports/          Excel / CSV / PDF exports
└── utils/            settings, theme, constants
tests/                pytest suite
scripts/              demo project builders and seeding helpers
seeds/                the seed component library (components.json)
docs/                 design log, terminology, project notes
Test Lists/           hand-test checklists, one per feature
Phase 1 … Phase 11/   each phase's demo and test projects (testProject/)
UI Proposal/          rendered screenshots used for design decisions
Images/               reference images
MD files claude/      the design write-up (V8, March 2026; the design log continues it)
                      and the development environment setup guides
packaging/, resources/  building the programs (scripts/build_mac_app.sh, the automatic builds in
                      .github/workflows/), the icons, and the logo (resources/logo/, scripts/make_logo.py)
sample_project.*      a small sample project
LICENSE               the GNU Affero General Public License v3
```

## Development

```bash
source venv/bin/activate
pip install ruff pyright            # linters, not in requirements.txt

pytest                              # the full test suite
ruff check app tests scripts        # lint (config: ruff.toml)
pyright                             # type check (config: pyrightconfig.json)
```

All three must be clean before a change is considered done: tests passing,
zero Ruff issues and zero Pyright errors. The tests run Qt offscreen, so no
windows open, and preferences go to a temporary folder (`tests/conftest.py`)
rather than yours.

**Project rules worth knowing before changing code** (full list in
[`docs/CLAUDE.md`](docs/CLAUDE.md)):
- Logical sheets are the source of truth. Harness sheets never create
  connections.
- Before building a feature, check `docs/design-log.md` for whether it was
  already decided, and follow that.
- Every user-facing term that is added or changed goes into
  `docs/Terminology.md` in the same step.
- Database changes go through a numbered migration in
  `app/database/migrations.py` (current schema version: 41). Older project
  files are upgraded on open.
- Hand-test checklists for each feature live in `Test Lists/`, with test IDs
  and marks: `[x]` passed, `[!]` failed, `[-]` skipped.
- The `.dhelms` files under `Phase N/testProject/` are test files. Demo
  scripts write new files and never overwrite them.

### Commit routine

Commit to `main` at points where the project is in a known good state:

- **A finished step:** a feature or sub-phase (such as 9a) is built and the
  tests, Ruff and Pyright are clean. The message names the step and its
  design-log section, for example `Phase 8c-3: devices with parts (§141)`.
- **Before a risky change:** a migration, a large refactor, or anything you
  might want to roll back.
- **After hand-test fixes:** a batch of `[!]` items from a test list fixed,
  with the list updated.
- **At the end of a working day,** if anything is unfinished, as a
  `WIP: …` commit, so the work is backed up on GitHub.

Push after every commit. The repository is the off-site backup.

## Documentation

| File | What's in it |
|---|---|
| [`docs/design-log.md`](docs/design-log.md) | Every design decision and what was built, numbered by section (§1–§183), plus the roadmap (§28). |
| [`docs/Terminology.md`](docs/Terminology.md) | The glossary: every term the program uses, its meaning and where to find it, with open decisions listed at the end. |
| [`docs/CLAUDE.md`](docs/CLAUDE.md) | The short project summary: status, tech stack, architecture and domain rules. |
| [`docs/EDS_Feature_Specification.pdf`](docs/EDS_Feature_Specification.pdf) | The original feature specification. |
| [`Test Lists/`](Test%20Lists/) | Hand-test checklists per phase and feature. |

## Tech stack

Python 3.12 · PySide6 (Qt 6) with QGraphicsScene for the sheets · SQLite
(PostgreSQL planned for multi-user) · ezdxf (DXF) · openpyxl (Excel) ·
ReportLab and pypdf (PDF) · OpenCASCADE (STEP models) · the MCP package
(Claude Code access) · pytest, Ruff, Pyright.

## License

Copyright © 2026 Dendrite HELMS contributors.

Dendrite HELMS is free software: you can redistribute it and/or modify it
under the terms of the **GNU Affero General Public License** as published by
the Free Software Foundation, either version 3 of the License, or (at your
option) any later version. It is distributed in the hope that it will be
useful, but **without any warranty**; without even the implied warranty of
merchantability or fitness for a particular purpose. See [`LICENSE`](LICENSE)
for the full text.

In practice: you may use, study, change and share Dendrite HELMS. If you
share it, changed or not, or offer a changed version to others over a
network, you must make its source code available under the same licence.
The program shows this in **Help → About Dendrite HELMS**.

The libraries it uses keep their own licences (PySide6 / Qt: LGPLv3,
OpenCASCADE: LGPL 2.1, the others MIT, BSD or Apache).

### Contributing

Issues and pull requests are welcome. By contributing you agree that your
contribution is published under the same licence (AGPL-3.0-or-later). Each
source file starts with the line `SPDX-License-Identifier: AGPL-3.0-or-later`;
new files get it too (a test checks this).
