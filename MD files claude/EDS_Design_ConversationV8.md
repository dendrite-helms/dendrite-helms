# EDS — Electrical Design Suite
## Complete Design Conversation Log

---

## Table of Contents

1. [Initial Requirements and OS Strategy](#1-initial-requirements-and-os-strategy)
2. [Two-Window Architecture](#2-two-window-architecture)
3. [Database Design](#3-database-design)
4. [Technology Stack Decision](#4-technology-stack-decision)
5. [Multi-Symbol and Multi-Part Components](#5-multi-symbol-and-multi-part-components)
6. [Wire and Net Connectivity](#6-wire-and-net-connectivity)
7. [Multi-User and Database Modes](#7-multi-user-and-database-modes)
8. [BOM and Export Reports](#8-bom-and-export-reports)
9. [Moving Components Between Sheets](#9-moving-components-between-sheets)
10. [Two Sheet Types — Logical and Harness](#10-two-sheet-types--logical-and-harness)
11. [Harness Accessories](#11-harness-accessories)
12. [Jumper Wires and Intra-Connector Connections](#12-jumper-wires-and-intra-connector-connections)
13. [Sheet Hierarchy and Module System](#13-sheet-hierarchy-and-module-system)
14. [Module Import Rules](#14-module-import-rules)
15. [Splice vs Breakout Point Clarification](#15-splice-vs-breakout-point-clarification)
16. [Harness Accessories Extended — TPU Splitters](#16-harness-accessories-extended--tpu-splitters)
17. [Complete Software Overview — First Pass](#17-complete-software-overview--first-pass)
18. [High Voltage Cables and Connectors](#18-high-voltage-cables-and-connectors)
19. [Connector Preview and Wiring Tables](#19-connector-preview-and-wiring-tables)
20. [Complete Software Overview — Second Pass](#20-complete-software-overview--second-pass)
21. [Splice Usage Clarification](#21-splice-usage-clarification)
22. [Splice BOM Rule — 10mm² Threshold](#22-splice-bom-rule--10mm-threshold)
23. [Custom Page Sizes and Point 15 Expansion](#23-custom-page-sizes-and-point-15-expansion)
24. [Engineer Database Access — Option B](#24-engineer-database-access--option-b)
26. [Ctrl+Click / Command+Click Cross-Navigation](#26-ctrlclick--commandclick-cross-navigation)
27. [Wire and Cable Hierarchy in the Device Tree](#27-wire-and-cable-hierarchy-in-the-device-tree)
28. [Development Roadmap](#28-development-roadmap)
29. [Development Environment Setup](#29-development-environment-setup)
30. [Software Naming Discussion](#30-software-naming-discussion)

---

## 1. Initial Requirements and OS Strategy

### User Requirements

**General Requirements:**
- Compatible with macOS (ARM), Linux (x86 and ARM), Windows (x86 and ARM)
- Main Project Window for working on opened projects
- Separate Database Editor window for creating/editing components
- Database editor supports creating components (devices or connectors) and symbols (DXF)
- Option to link components with symbols
- Components have attributes: Component name, ID number, Manufacturer, Part number, Description etc.
- Components have pin count, pin numbers, pin names, Male/Female pin choice
- Placed components create a main instance in the device tree; additional instances are different views

**Features Requirements:**
- Create sheets for different page sizes
- Sheet list
- Place components from database
- Move components between sheets
- Component tree showing placed components
- Right-click properties showing database attributes (read-only)
- Auto-naming of placed components with Component Designation, Level, Location

### Decision: Python + PySide6 (Qt6)

- Qt is the gold standard for CAD/EDA tools (used by KiCad, FreeCAD)
- PySide6 runs natively on all target platforms from a single codebase
- QGraphicsScene for 2D canvas — exactly what schematic drawing needs
- DXF via `ezdxf` library
- SQLite via Python built-in
- Much faster development than C++

---

## 2. Two-Window Architecture

### Project Window (Main)
- Sheet canvas with schematic drawing
- Sheet list/navigator panel
- Component tree (device tree) panel
- Properties panel

### Database Editor Window
- Component browser (devices vs connectors)
- Symbol manager (DXF symbols)
- Component creation/editing forms with pin table
- Link/assign symbols to components

### Third Window: Project Navigator / Report Viewer
- Net List View
- BOM Preview
- Unconnected Pins / Warnings
- Export buttons (Excel, CSV, PDF)

---

## 3. Database Design

**SQLite** — single portable file, no server needed.

Core tables:
- `components` — name, ID, manufacturer, part number, description, type
- `pins` — linked to components, pin number, pin name, gender (M/F)
- `symbols` — DXF file references, linked to components
- `project_instances` — placed components on sheets with designation, level, location
- `sheets` — page size, name, order

---

## 4. Technology Stack Decision

| Decision | Choice |
|---|---|
| Tech stack | Python + PySide6 (Qt6) |
| Cross-platform | One codebase, all OS from day one |
| Architecture | Two main windows + Project Navigator sharing one SQLite database |
| Graphics engine | QGraphicsScene |
| DXF support | `ezdxf` Python library |
| Database | SQLite (local) / PostgreSQL (network) |

---

## 5. Multi-Symbol and Multi-Part Components

**Confirmed features:**
- One component can have multiple symbol slots (e.g., relay coil + contacts on different sheets)
- Each symbol slot covers a defined subset of the component's pins
- Multi-part component pattern: one master instance in device tree, multiple graphical placements on sheets
- Same component can appear on multiple sheets showing different pins each time

---

## 6. Wire and Net Connectivity

**Confirmed:**
- Wires between components create electrical nets tracked and reported
- Net labels for power rails (GND, VBAT etc.)
- Sheet connectors/ports for inter-sheet harness connections
- Both implemented

**Cross-sheet connections:**
- Net labels — same label name = same net (for power rails)
- Sheet connectors/ports — explicit graphical connectors for physical harness routing

---

## 7. Multi-User and Database Modes

**Database modes:**
- **Local Mode** — SQLite, single user, no network
- **Network Mode** — PostgreSQL on shared server; project files remain local, only database is shared
- Offline cache with sync on reconnection

**Multi-user approach: Sheet-level locking + Version history**
- Each sheet individually lockable — Engineer A locks Sheet 3, Engineer B sees it read-only
- Lock ownership visible: "Sheet 3 — locked by [name]"
- Every checkin records a version snapshot with author, timestamp, change note
- Rollback one version back available
- Conflict on reconnect: diff presented, manual resolution required — no automatic merging

---

## 8. BOM and Export Reports

**Formats:** Excel (.xlsx), CSV, PDF

**Reports:**
- Bill of Materials (BOM)
- Wire List / From-To List
- Connection List
- Connector Pin Table
- Unconnected Pins Report
- Unplaced Symbols Report

**Libraries:** `openpyxl` for Excel, `csv` built-in, `ReportLab` for PDF

---

## 9. Moving Components Between Sheets

**Three layers:**
- **Layer 1 — Master Instance** — lives in device tree, never "on" a sheet. Owns designation, level, location, attributes, full pin list
- **Layer 2 — Symbol Placements** — graphical views placed on sheets, each covering a subset of pins
- **Layer 3 — Sheet** — canvas hosting placements

**Moving a placement within a sheet:** X/Y coordinates change only. Master instance untouched.

**Moving a placement to a different sheet:** Only that specific symbol view's sheet assignment changes. Other instances unaffected. Master instance unaffected.

**Orphaned master instances:** If all placements are deleted, master instance stays in device tree with a yellow warning icon. Still appears in BOM. Engineer alerted that it has no graphical representation.

---

## 10. Two Sheet Types — Logical and Harness

### Logical Sheets
- Define electrical connectivity — what connects to what
- Source of truth for all electrical connections
- No physical geometry or lengths

### Harness Sheets
- Define physical harness topology and geometry
- Consume connectivity from logical sheets
- Add physical info: segment lengths, routing, accessories
- No new electrical connections can be created here

### Harness Topology Objects

**Nodes:**
- Connector (component instance from logical sheets)
- Splice (physical wire joining point)
- Breakout Point (where harness physically splits into branches)

**Segments:**
- Wire bundles between nodes
- User-defined length
- Carry multiple wires (all nets physically routing through that section)

### Wire Length Derivation
- Each wire travels a path through harness segments
- Length = sum of segment lengths on the path between two endpoint connectors
- Implemented using graph path-finding (Dijkstra — harness is typically a tree)

### One Connector — One Harness Rule
- A connector can only appear in one harness
- Blocked from placement on a second harness sheet
- Small harness tag/badge shows which harness in device tree

---

## 11. Harness Accessories

All accessories appear in harness BOM. Created in database with full part numbers and attributes.

### Span Accessories (start + end point on segment)
- **Conduit** — Inner/Outer Diameter, Length, Bend Radius, Type (rigid/flexible/corrugated/braided)
- **Corrugated Sleeve** — Inner/Outer Diameter, Type (split/unsplit)
- **Tape Zone** — Width, Thickness, Overlap %, Type (PVC/fabric/self-amalgamating/foil)

### Point Accessories (single position on segment)
- **Clamp** — Bundle Diameter Range, Mounting Hole Diameter, Material, Fixing Type
- **Grommet** — Inner/Outer Diameter, Panel Thickness Range, Material
- **Label** — Width, Height, Print Type, Text content per placement

### BOM Quantity Calculation
- Span accessories: applied length from placement points
- Tape: applied length × (1 + overlap/100) × layers
- Point accessories: count of placements

---

## 12. Jumper Wires and Intra-Connector Connections

**Jumper wire** = wire connecting two pins on the same connector.

**Behavior:**
- Automatically detected by the software
- Default length of **200mm** assigned automatically
- Flagged "Default — verify" in amber
- Once engineer manually edits length, amber flag clears
- Default length configurable at project level
- Shown as a small loop symbol at connector on harness sheet
- Wire list shows type "Jumper" and length source "Manual"

**General rule:** Any wire whose path length is zero or whose endpoints share a location gets flagged for manual length entry.

---

## 13. Sheet Hierarchy and Module System

### Sheet Tree Hierarchy
- Sheets organized in hierarchical tree
- Folder nodes act as containers (grouping related sheets into systems/modules)
- Can be nested to any depth
- Sheets draggable between groups
- Folder group = basis for module export

### Module Export (.emod format)
```
module_name_v2.1.emod
├── module.json       — id (UUID), name, version, change note, author, date
├── sheets/           — all sheet JSON files
├── instances.json    — device tree entries
├── nets.json         — net data including open-ended interface nets
├── interface.json    — interface connector definitions
├── db_refs.json      — database component references
└── changelog.json    — full version history
```

### Module Import Workflow (5 steps)
1. Module Preview
2. Database Resolution
3. Designation Prefix Assignment
4. Net Mapping (optional)
5. Confirmation and Import

### Module Versioning
- **Major.Minor** format
- **Major** — breaking change (pin count changed, interface connectors added/removed)
- **Minor** — non-breaking (attribute correction, internal improvement)
- UUID assigned at first export — never changes across versions
- Minor updates: auto-applied with summary
- Major updates: guided review with diff

### Module Library Panel
- In Database Editor alongside component browser
- Browse, preview, and import .emod files
- From local or shared network folder

---

## 14. Module Import Rules

**Designation Prefix — Default: Prefix Mode**
- All imported designations receive module prefix using dot notation
- Example: Engine Management System → EMS.K1, EMS.X1
- If same module imported twice: SENS1.K1 and SENS2.K1
- Dot separator aligns with IEC 81346 hierarchical designation syntax

**Net Naming — All default to module prefix, no exceptions**
- ALL nets prefixed — no automatic merging, ever
- GND → EMS.GND, CAN_H → EMS.CAN_H
- Cross-module connections made explicitly by engineer through drawn connections
- Ensures wire list and From-To report are always complete
- No silent merges — every connection is visible and traceable

---

## 15. Splice vs Breakout Point Clarification

### Splice — Wire-Level Junction Within a Branch
- **NOT** a branching point for harness geometry
- A point **within a single segment** where multiple wires are physically joined
- The harness bundle continues in the same direction — no split
- Visual: distinct symbol (filled diamond ◆) **on top of the segment line**
- The segment continues continuously through the splice
- Engineer can note position along segment (offset from nearest connector)
- In wire list: wires terminate at splice ports

```
[X1]————————————◆SP1————————————[BP1]
     (splice within bundle, bundle does not split)
```

### Breakout Point — Geometric Branch
- Purely physical topology node
- Where harness bundle physically splits into two or more sub-bundles
- No electrical meaning, no BOM entry
- Visual: filled circle or T/Y junction where segment lines meet
- Auto-generated designator (BP1, BP2...) or user-defined

```
                [X1]
                 |  S2
[K1]——S1——●BP1
               |  S3
               [X2]
```

### Key Differences

| Property | Splice | Breakout Point |
|---|---|---|
| Electrical meaning | Yes — wires join here | No |
| BOM entry | Yes | No |
| Harness geometry | Sits on segment, no branching | Node where segments branch |
| Visual | Symbol on segment line | Junction where lines meet |
| Designator | SP1, SP2... | BP1, BP2... |
| Wire list entry | Yes — wires terminate here | No |

### Splice Sub-Segmentation
- Placing a splice on segment S1 → splits into S1a and S1b
- Placing another splice on S1b → splits into S1b-1 and S1b-2
- Recursive — can continue indefinitely
- Removing a splice merges its sub-segments back
- Sub-segment lengths sum to parent segment length
- Project Navigator shows hierarchy as expandable tree

---

## 16. Harness Accessories Extended — TPU Splitters

### 3D-Printed TPU Splitters
Custom harness accessories placed at breakout points. Connect multiple conduit sections.

**Three geometry configurations:**

| Type | Description |
|---|---|
| Y-Splitter | All three ports coplanar, diverging from one input |
| T-Splitter | Two ports coaxial (in-line), one perpendicular — all coplanar |
| 3-Axis Splitter | Each port on mutually perpendicular axes — 3D spatial |

**Configurable parameters:**
- Port A, B, C inner diameter (mm) — must match conduit OD on each branch
- Port A, B, C insertion length (mm)
- Wall thickness (mm)
- Divergence angle (°) — Y-type only
- TPU Shore hardness (e.g., 95A, 87A)
- Color, Print Specification Reference (STL file path or document number)

**Validation:** Port inner diameters auto-checked against conduit outer diameters on adjacent segments.

**Part number encodes configuration:** SPL-Y-16-16-20 = Y-splitter, 16/16/20mm ports

---

## 17. Complete Software Overview — First Pass

*(See full overview in conversation — covers all 15 sections including complete object taxonomy, device tree structure, wire connectivity, harness functionality, multi-user, module system, reports, and project settings.)*

**15 areas identified as not yet discussed:**
1. Wire colors and color coding standards
2. Title block and drawing frame
3. Print and plot output
4. User accounts and permissions
5. Undo/Redo system
6. Keyboard shortcuts
7. DXF/DWG export

---

## 18. High Voltage Cables and Connectors

### HV Cables
Sub-type of Multi-Core Cable. Double jacket, double shield construction.

**Additional layers vs LV cable:**
- Inner Shield (Foil/Braid/Foil+Braid, material, coverage %, drain wire)
- Inner Jacket (material, thickness, color)
- Outer Shield (type, material, coverage %, drain wire, **current capacity A** — safety critical fault return path)
- Outer Jacket (material, thickness, color — **orange mandatory per ISO 6469-3**, flame class)

**Additional electrical attributes:**
- Nominal Voltage (V AC/DC), Test Voltage, DC Resistance, Capacitance, Inductance
- Continuous/Peak/Short Circuit current rating (kA)

**Additional safety attributes:**
- HV Safety Class (B/C per ISO 6469)
- Orange jacket mandatory flag
- Standard compliance, OEM spec reference

**On harness sheets:** Rendered in orange with ⚡ HV indicator. Minimum bend radius validation possible.

### HV Connectors
Sub-type of Connector. Extended Parts Assembly Table with assembly sequence.

**Parts Assembly Table roles:**
- Housing, HV Terminal, Shield Clamp, Shield Ring, Rear Seal/Grommet, Primary Seal (per conductor), CPA, TPA, HVIL, Shell/EMC Housing, Cover/Cap, Backshell, Assembly Bolts

**Additional attributes:**
- Voltage Class (B/C), IP Rating, Shield Continuity, HVIL Signal Pin
- Assembly Torque (Nm), Assembly Tool references
- Post-assembly test voltage, insulation resistance

**On logical and harness sheets:** Placed and routed identically to standard connectors. Small ⚡ indicator distinguishes them visually. Complexity is entirely in the background BOM data.

---

## 19. Connector Preview and Wiring Tables

### Connector Preview Panel
- Docked panel in Main Project Window
- Renders DXF symbol of any connector clicked on logical sheet
- Cycles through multiple symbol slots with tab/arrow control
- Header shows component name and designation
- "Open in Database Editor" button
- Collapsible — state remembered
- Right-click context menu alternative: "Preview Symbol" floating popup

### Connector Wiring Table on Harness Sheets
Right-click connector on harness sheet → "Place Wiring Table"

**Table columns:**
- Cavity #, Pin Name, Wire Color, Cross Section (mm²), Net Name, Target Device, Target Pin, Wire Length (mm), Terminal

**Behavior:**
- Auto-populated from project connectivity data
- Live — updates automatically when data changes
- Moveable, resizable, anchored by leader line
- Column visibility configurable
- HV cavities highlighted
- Multi-target pins show all targets

---

## 20. Complete Software Overview — Second Pass

*(See PDF: EDS_Feature_Specification.pdf — comprehensive 17-section document)*

**17 sections:**
1. Application Architecture
2. Sheet System
3. Complete Object Taxonomy
4. Component Types — Detailed
5. Terminals and Terminal Groups
6. Harness Accessories
7. Device Tree and Instance System
8. Wire and Net Connectivity
9. Harness Sheet Functionality
10. Connector Preview Panel
11. Vehicle Sections
12. Multi-User System
13. Module System
14. Database Editor Features
15. Reports and Exports
16. Project-Level Settings
17. Technology Stack

---

## 21. Splice Usage Clarification

### On the Logical Sheet

Splice behaves like a small component with dynamic port count. Placed from database like any other component. Gets a designator (SP1, SP2...).

**Example — one power source feeding three loads:**
```
[Fuse F1 Pin 2] ——— net: PWR_LOAD ——— [SP1 Port 1]
                                       [SP1 Port 2] ——— [Light LT1 Pin +]
                                       [SP1 Port 3] ——— [Light LT2 Pin +]
                                       [SP1 Port 4] ——— [Light LT3 Pin +]
```

All ports belong to the same net. Software flags design rule violation if two different nets connect to the same splice.

### On the Harness Sheet

Splice sits on a segment as a point object. Does NOT branch the harness.

**Before splice:**
```
[X1] ————————S1 (600mm)———————— [BP1]
```

**After placing SP1 at 250mm from X1:**
```
[X1] ——S1a (250mm)—— ◆SP1 ——S1b (350mm)—— [BP1]
```

Bundle continues as one through the splice. SP1 is an endpoint for incoming wire and origin for outgoing wires.

**Wire list result:**
- F1 Pin 2 → SP1 Port 1: length = 250mm (S1a)
- SP1 Port 2 → LT1 Pin +: length = 350mm + further segments
- SP1 Port 3 → LT2 Pin +: length = 350mm + further segments
- SP1 Port 4 → LT3 Pin +: length = 350mm + further segments

### Splice vs Breakout Point at Same Location
Both can coexist — splice handles electrical join, breakout point handles physical geometry split. They are separate objects with separate roles regardless of physical proximity.

---

## 22. Splice BOM Rule — 10mm² Threshold

**The Rule:**
- Total cross section of all wires at splice **> 10mm²** → BOM line item with part number and quantity
- Total cross section **≤ 10mm²** → counted as consumable material

**Total cross section calculation:** Sum of cross sections of all wires connected to all ports. Calculated automatically once wire types are assigned.

**Consumables in BOM:**
- Not itemized per instance
- Aggregated into consumables section at bottom of harness BOM
- Total count shown so assembler knows how many small splice caps to have on hand

**Configurable at project level:**

| Setting | Default |
|---|---|
| Splice BOM threshold (mm²) | 10mm² |
| Threshold rule | Strictly greater than ("> threshold") |
| Consumable label | "Splice (≤10mm²)" |
| Show consumable count in BOM | Yes |

**Automatic re-evaluation:** Every time a wire is added to a splice port, total cross section recalculated and BOM classification updated automatically. Project Navigator notifies if classification changes.

**Design rule check (separate from BOM rule):** If splice total cross section exceeds the splice component's maximum rating defined in database → red warning regardless of BOM classification.

**Wire types not assigned:** Splice flagged amber — "BOM classification cannot be determined."

---

## 23. Custom Page Sizes and Point 15 Expansion

### Custom Page Sizes
- Any width and height — no upper limit enforced
- Named custom sizes saved per project (e.g., "Harness Table 10m" = 10000mm × 1000mm)
- Named sizes exportable/importable for company-wide distribution
- Standard sizes available as quick-select list

**Large format canvas handling:**
- QGraphicsScene renders only visible viewport — no performance issue at 10m
- Rulers on top and left edges showing real-world dimensions
- Grid auto-adjusts density at different zoom levels
- Minimap/overview panel with viewport indicator

**Print/plot for large formats:**
- Tiled PDF: sheet divided into standard-size tiles with overlap and registration marks
- Direct large-format PDF: single page at actual size for large-format plotters
- 1:1 scale output: true manufacturing template — wires laid over drawing to cut to length

### Wire Colors and Color Coding Standards

**Three levels:**
- **Level 1 (build time):** Passive storage — color attribute stored, displayed in wire list and wiring tables, no enforcement
- **Level 2 (future):** Standard color suggestions — advisory, overridable, based on signal type
- **Level 3 (future):** Enforced compliance — non-standard colors raise design rule warnings

**Standard reference tables shipped with software:**
- DIN 47002 / DIN EN 60446
- ISO 6722
- Custom/OEM-specific importable tables

**Color visualization toggle:** Display wire colors on canvas — per-engineer display preference, not project setting.

### Title Block and Drawing Frame

**Frame options:**
- No frame (draft work)
- Standard frame (border, corner marks, sheet number, title block)
- Custom DXF frame (company corporate identity, stored in database)

**Project-level fields (all sheets):** Project Name, Project Number, Customer, Vehicle Type, Company Name/Logo, Applicable Standard

**Sheet-level fields:** Sheet Title, Sheet Number, Revision, Scale, Date Created, Date Modified (auto), Drawn By (auto from login), Checked By, Approved By, Change Description

**Formal revision system:**
- Revision letters: A, B, C... or numbers 1, 2, 3... (configurable)
- Revision table block on sheet showing full history
- Locked revision cannot be edited without incrementing — optional enforcement
- Revision (A, B, C — formal document control) coexists with Version (internal collaboration history)

### Print and Plot Output

**Output modes:**
- Direct PDF plot (single page at sheet size)
- Tiled PDF plot (standard-size tiles with overlap and registration marks for assembly)
- Print to system printer

**Scale options:**
- 1:1 — true to scale (essential for harness table manufacturing templates)
- Fit to page — for review copies
- Custom scale (1:2, 1:5 etc.)

**PDF Drawing Package:**
- All logical sheets + harness sheets + report sheets in sheet number order
- Cover page and sheet index
- Each sheet has title block, revision, sheet number
- Suitable for formal customer/regulatory submission

### User Accounts and Permissions

**Three roles:**

| Action | Viewer | Engineer | Admin |
|---|---|---|---|
| View sheets and reports | ✓ | ✓ | ✓ |
| Edit logical/harness sheets | — | ✓ | ✓ |
| Create/edit/delete components in DB | — | ✓* | ✓ |
| Export/import modules | — | ✓ | ✓ |
| Manage user accounts | — | — | ✓ |
| Configure network database | — | — | ✓ |
| Force-release locks | — | — | ✓ |

*Engineers have database access by default. Administrator can restrict per user with "Restrict database editing" flag (opt-out model).

**Project-level permission override:** Administrator can set per-project permissions (Engineer A: edit on Project X, read-only on Project Y).

**Force-release locks:** Administrator can force-release any lock. Action is logged with timestamp and reason — auditable.

### Undo / Redo System

- **Per-session undo** — history cleared on application close
- **Default depth:** 100 actions — configurable in Application Settings (per machine)
- **Separate undo stacks:** Main canvas and Database Editor have independent stacks

**Undoable actions:** All canvas actions (place, delete, move, draw, assign, route, table placement, sheet operations)

**Not undoable by design:** Database changes, project settings, save/export operations, multi-user lock actions

**Multi-user undo:** Only applies to current engineer's session on their locked sheets. Warning shown if undoing an action that other engineers have since read.

### Keyboard Shortcuts

**Default shortcuts (selection):**

| Action | Shortcut |
|---|---|
| Zoom in/out | Scroll wheel |
| Fit to window | F |
| Pan | Middle mouse / Space+drag |
| Start wire (logical) | W |
| Draw segment (harness) | S |
| Place component | P or Insert |
| Place breakout point | B |
| Place splice | X |
| Delete selected | Delete |
| Undo | Ctrl+Z |
| Redo | Ctrl+Y |
| Toggle grid display | G |
| Toggle snap | Ctrl+G |
| Open database editor | Ctrl+D |
| Next sheet | Ctrl+Tab |
| Save | Ctrl+S |

**Customization:**
- All shortcuts reassignable
- Conflict detection — highlights red immediately
- Reset to defaults per category or all
- Shortcut profiles: exportable/importable for team standardization
- Profiles can mimic other tools (Zuken E3, EPLAN) to reduce relearning

### DXF/DWG Export

**Logical sheet layers:**
- `SYMBOLS`, `WIRES`, `NET_LABELS`, `ANNOTATIONS`, `TITLE_BLOCK`, `DIMENSIONS`

**Harness sheet layers:**
- `SEGMENTS`, `CONNECTORS`, `SPLICES`, `BREAKOUTS`, `ACCESSORIES`, `WIRING_TABLES`, `HV_ELEMENTS`, `TITLE_BLOCK`, `DIMENSIONS`

**Scale:**
- Logical sheets: 1:1 in DXF units (mm) — conventional, not-to-scale
- Harness sheets: true 1:1 scale in mm — 10m harness exports as 10000mm DXF

**Export settings:**
- DXF version (R2010/R2013/R2018)
- Unit (mm/inch)
- Layer naming convention (customizable)
- Include/exclude title block, wiring tables, dimensions
- Line weight mode (by layer / by bundle wire count / uniform)

---

## 24. Engineer Database Access — Option B

**Decision:** Option B — Engineers have database access by default. Administrator can restrict per user (opt-out).

**Final three-role permission system:**

| Action | Viewer | Engineer | Engineer (DB restricted) | Admin |
|---|---|---|---|---|
| View sheets and reports | ✓ | ✓ | ✓ | ✓ |
| Edit logical/harness sheets | — | ✓ | ✓ | ✓ |
| Create/edit components in DB | — | ✓ | — | ✓ |
| Delete components from DB | — | ✓ | — | ✓ |
| Export/import modules | — | ✓ | ✓ | ✓ |
| Manage user accounts | — | — | — | ✓ |
| Configure network database | — | — | — | ✓ |
| Force-release locks | — | — | — | ✓ |

"Restrict database editing" checkbox per Engineer account — toggled by Administrator.

---

## 25. Conversation Log Storage Request

**Decision:** Save full design conversation to `EDS_Design_Conversation.md` and update after every new prompt going forward.

---

## Appendix A — Complete Component Type Table

| Type | Sub-type | BOM | Pins/Holes | Current Calc | Length | Notes |
|---|---|---|---|---|---|---|
| Device | Standard | Yes | Via int. connectors | No | No | ECU, controller, light etc. |
| Device | Busbar | Infrastructure BOM | Yes — holes | Yes | No | Section-assigned, optional harness BOM |
| Connector | Standard LV | Yes | Yes | No | No | Harness endpoint |
| Connector | High Voltage | Yes (expanded) | Yes | No | No | Parts Assembly Table |
| Splice | — | Yes / Consumable | Dynamic ports | No | Offset on segment | >10mm² = BOM; ≤10mm² = consumable |
| Wire | Standard single-core | Yes | No | Yes | Segment-derived | Standard wire |
| Wire | Cable Conductor | Via parent cable | No | Yes | Segment-derived | Nested under multi-core cable |
| Cable | Multi-core LV | Yes | Per conductor | Yes | Segment-derived | Conductors nested |
| Cable | High Voltage | Yes | Per conductor | Yes | Segment-derived | Double shield/jacket, orange |
| Cable Assembly | Premade | Yes (as unit) | Fixed internal wiring | Yes | Fixed (DB) | Factory assembled |
| Busbar | Copper | Infrastructure/Optional | Yes — holes | Yes | No | Fixed infrastructure |
| Terminal | Signal Terminal | Yes | N/A | No | No | Connector cavities |
| Terminal | Power Terminal | Yes | N/A | No | No | Connector cavities |
| Terminal | Ferrule | Yes | N/A | No | No | Flying leads → terminal blocks |
| Terminal | Ring Terminal | Yes | N/A | No | No | Flying leads → bolted connections |
| Terminal | Fork Terminal | Yes | N/A | No | No | Flying leads → screw terminals |
| Terminal Group | — | Via connector | N/A | No | No | Auto terminal assignment |
| Harness Acc. | Conduit | Yes | No | No | Span | Inner diameter validation |
| Harness Acc. | Corrugated Sleeve | Yes | No | No | Span | — |
| Harness Acc. | Tape Zone | Yes | No | No | Span | Overlap factor in BOM qty |
| Harness Acc. | Clamp | Yes | No | No | Point | — |
| Harness Acc. | Grommet | Yes | No | No | Point | — |
| Harness Acc. | Label | Yes | No | No | Point | Text per placement |
| Harness Acc. | 3D TPU Splitter Y | Yes | No | No | Point at BP | Port diameter vs conduit OD |
| Harness Acc. | 3D TPU Splitter T | Yes | No | No | Point at BP | Port diameter vs conduit OD |
| Harness Acc. | 3D TPU Splitter 3-Axis | Yes | No | No | Point at BP | Port diameter vs conduit OD |

---

## Appendix B — Device Configurations

| Config | Integrated Connectors | Attached Cable | Free End |
|---|---|---|---|
| 1 | Yes | No | — |
| 2 | No | Yes | Connector |
| 3 | No | Yes | Flying Leads |
| 4 | Yes | Yes | Connector |
| 5 | Yes | Yes | Flying Leads |

---

## Appendix C — Project-Level Settings

| Setting | Default | Notes |
|---|---|---|
| Grid display size | 2 mm | Configurable per sheet |
| Grid snap size | 0.5 mm | Configurable per sheet |
| Wire type enforcement | Warn | Off / Warn / Strict |
| Default jumper wire length | 200 mm | Applied on auto-detection |
| Splice BOM threshold | 10 mm² | Strictly greater than = BOM item |
| Default ambient temperature | 85°C | For current capacity calculations |
| IEC 81346 prefix separator | . | Module designation separator |
| Harness BOM length units | mm | mm / cm / m |
| Module library folder | Local path | Or network share |
| Optional busbar in harness BOM | Off | Per busbar instance flag |

---

## Appendix D — Technology Stack

| Component | Technology | Purpose |
|---|---|---|
| UI Framework | Python + PySide6 (Qt6) | Cross-platform native desktop UI |
| Graphics Engine | QGraphicsScene (Qt6) | Schematic and harness canvas |
| Local Database | SQLite | Single-user library and project file |
| Network Database | PostgreSQL | Multi-user shared library |
| DXF Support | ezdxf (Python) | Symbol import/export/render |
| Excel Export | openpyxl (Python) | BOM and report generation |
| PDF Export | ReportLab (Python) | Report PDF generation |
| Wire Path Algorithm | Dijkstra / tree traversal | Wire length calculation |
| Project Archive | JSON | Git-diffable snapshots |
| Module Package | .emod (ZIP+JSON) | Reusable module export |
| Platforms | macOS ARM, Linux x86/ARM, Windows x86/ARM | Single codebase |

---

---

## 26. Ctrl+Click / Command+Click Cross-Navigation

### Feature
Holding `Ctrl` (Windows/Linux) or `Command` (macOS) and clicking any component on a logical or harness sheet highlights that component's master instance in the device tree. Device tree scrolls and expands automatically to reveal the entry.

### What Gets Highlighted Per Object Type

| Object Clicked | Device Tree Highlight |
|---|---|
| Device (ECU, fuse box, light etc.) | Master instance under its Vehicle Section |
| Connector | Master instance under its Harness |
| Splice | Master instance under its Harness |
| Busbar | Master instance under Infrastructure |
| Wire (single-core) | Net entry in net list panel |
| Multi-core cable | Cable instance under its Harness |
| Cable assembly | Cable assembly instance under its Harness |
| Breakout point | The harness it belongs to |
| Harness accessory | The harness it belongs to |

### Visual Behavior
- Device tree scrolls automatically, parent nodes expand to reveal entry
- Highlight color distinct from normal device tree selection — indicates cross-navigation origin
- Highlight persists until engineer clicks elsewhere
- Ctrl+clicking multiple components highlights all in device tree simultaneously

### Reverse Navigation — Device Tree to Sheet
- **Single click** on device tree entry → highlights all placements across all sheets (sheet list shows indicator dots)
- **Double click** on device tree entry → navigates to sheet containing main instance, centers canvas on it
- **Right-click → "Show all placements"** → popup listing all sheets with placements, each clickable to jump and center

### Multi-Selection
Ctrl+clicking multiple sheet components highlights all their device tree entries simultaneously. All relevant parent nodes (sections, harnesses) expand to show all highlighted entries.

---

## 27. Wire and Cable Hierarchy in the Device Tree

### The Problem
Previously the device tree under a harness only showed connectors and splices. Wires, cables, and cable assemblies were invisible in the tree. This section defines how wire-type objects are organized under harnesses.

### On-The-Fly Cable Container — "Loom"
A lightweight grouping object created directly in the device tree or on the harness sheet, without any database entry required. Purely organizational — groups individual wires that physically travel together.

**What it is:**
- Named container, no part number, no BOM entry by default
- Lives under a specific harness in the device tree
- Contains any number of individual wires
- Each wire can belong to only one loom, or be standalone

**Creating a loom:**
- Right-click harness in device tree → "New Wire Loom" → enter name
- On harness sheet: select multiple wire segments → right-click → "Group into Loom"
- Wires dragged into it in device tree or assigned from wire properties panel

**Optional BOM behavior:**
- No BOM entry by default
- Optional part number field — when filled, loom appears as BOM line item
- Can link a harness accessory to the loom (e.g., tape wrap covering the whole loom)

### Three Cable Categories Under Each Harness

```
🔌 H1 — Engine Harness
├── 🔌 Connectors
│   ├── X4 — ECU Main Connector
│   └── X5 — Injector Connector
├── ◆ Splices
│   ├── SP1 [7.0mm² — Consumable]
│   └── SP2 [12.5mm² — BOM item]
├── 📦 Wires
│   ├── 🔗 Loom A — Main Power Bundle
│   │   ├── W001 — PWR_LOAD — 1.5mm² Red — 450mm
│   │   └── W002 — GND — 1.5mm² Black — 450mm
│   └── W006 — BATT+ — 6mm² Red — 800mm [standalone]
├── 📡 Multi-Core Cables
│   └── CAB1 — CAN Bus 2×0.5mm² shielded
│       ├── CAB1.1 — CAN_H — White 0.5mm²
│       └── CAB1.2 — CAN_L — Blue 0.5mm²
└── 🔗 Cable Assemblies
    └── CA1 — Sensor Pigtail (TE-PIGTAIL-3P-500)
        ├── CA1.End_A — Weather Pack 3-pin
        └── CA1.End_B — Flying leads
```

### Wire Tree Entry
Each wire shows: Wire ID, net name, cross section, color, length (once determined from harness sheet).

### Confirmed Decisions on Open Questions
1. Wire moved to different harness → leaves its loom, becomes standalone in new harness. Old loom remains with one fewer wire.
2. Looms have no optional part number field — purely organizational containers, never BOM items.
3. No loom visualization on the harness sheet canvas — loom grouping exists only in the device tree.

---

## 28. Development Roadmap

### Phase 1 — Foundation
Application skeleton, SQLite schema, basic canvas, sheet creation, custom page sizes, minimap.
**Milestone:** Application launches, creates project, opens blank sheet with working canvas.

### Phase 2 — Database Editor and Symbol System
Component browser, create/edit/delete Devices and Connectors, DXF symbol system, place components on sheets, connector preview panel, basic device tree.
**Milestone:** Build component library and place components on logical sheet.

### Phase 3 — Wire Drawing and Net Connectivity
Orthogonal wire drawing, snap to grid/pin, net system, net labels, sheet connectors/ports, jumper wire detection (200mm default), basic design rule checks.
**Milestone:** Draw complete logical schematic with real electrical connectivity.

### Phase 4 — Device Tree, Instances, Multi-Part Components
Vehicle sections, harnesses, instance color states, Ctrl+click cross-navigation, reverse navigation, multi-part placement, main instance management, IEC 81346 designations, wire/cable hierarchy under harnesses, on-the-fly looms.
**Milestone:** Full instance management and multi-sheet project organization.

### Phase 5 — Wire Types and Terminal System
Wire component type, wire type enforcement (Off/Warn/Strict), terminal sub-types, terminal groups, cavity Terminal Group assignment (per cavity/range/non-contiguous), automatic terminal assignment, manual override with logging, re-evaluation on wire type change, current capacity and voltage drop calculations.
**Milestone:** Full wire type specification and automatic terminal assignment.

### Phase 6 — Harness Sheet and Topology
Harness sheet type, segment drawing, breakout points, wire routing through segments, wire length calculation, splice placement and sub-segmentation, splice BOM rule (>10mm² = BOM / ≤10mm² = consumable, configurable threshold), device/busbar reference endpoints, jumper wire loop symbol, connector wiring table.
**Milestone:** Complete harness flattenings with real segment lengths and computed wire lengths.

### Phase 7 — Harness Accessories and BOM
All accessory types in database (conduit, sleeve, tape, clamp, grommet, label, 3D TPU splitters), placement tools, applied length calculation, BOM generation (harness, infrastructure, section), wire list with lengths and current capacity, all report exports (Excel, CSV, PDF).
**Milestone:** Complete harness documentation ready for manufacturing.

### Phase 8 — Advanced Component Types
Busbars, multi-core cables, HV cables (double shield/jacket, orange rendering), HV connectors (Parts Assembly Table), cable assemblies, device configurations 1–5 (integrated connectors, attached cables, flying leads), mating connector assignment, splice component type.
**Milestone:** Full component taxonomy supported in database editor.

### Phase 9 — Title Block, Print, and DXF Export
Standard and custom DXF frames, title block fields, formal revision system (A/B/C), PDF plot (direct and tiled), 1:1 scale manufacturing output, PDF drawing package, DXF export with layers (logical and harness sheets at 1:1).
**Milestone:** Formal drawing packages and DXF files for manufacturing and customer submission.

### Phase 10 — Multi-User and Network Database
PostgreSQL network database, user accounts (Viewer/Engineer/Admin), "Restrict database editing" flag, sheet-level locking, version history, rollback, conflict handling with diff presentation, force-release locks.
**Milestone:** Multiple engineers working simultaneously with full data integrity.

### Phase 11 — Module System
Sheet hierarchy with folder nodes, .emod export (UUID, versioning, changelog), 5-step import dialog (database resolution, designation prefix, net prefix — no exceptions), module versioning (Major/Minor), update notification, Module Library panel.
**Milestone:** Reusable design modules exportable and importable across projects.

### Phase 12 — Polish, Shortcuts, and Undo
Per-session undo/redo (100 actions default), keyboard shortcuts with full default set, shortcut profiles (export/import), conflict detection, performance optimization for large projects.
**Milestone:** Professional-grade usability and interaction.

### Roadmap Summary

| Phase | Focus | Key Deliverable |
|---|---|---|
| 1 | Foundation | Launches, creates project, blank canvas |
| 2 | Database + Symbols | Build library, place components |
| 3 | Wire Drawing + Nets | Draw complete schematics |
| 4 | Device Tree + Instances | Full instance management |
| 5 | Wire Types + Terminals | Current calc, auto terminal assignment |
| 6 | Harness Sheet + Topology | Harness flattenings with lengths |
| 7 | Accessories + BOM | Complete harness documentation |
| 8 | Advanced Component Types | Full component taxonomy |
| 9 | Title Block + Print + DXF | Formal drawing output |
| 10 | Multi-User + Network DB | Simultaneous collaboration |
| 11 | Module System | Reusable design modules |
| 12 | Polish + Shortcuts + Undo | Professional usability |

---

## 29. Development Environment Setup

### Strategy
- **Git** for version control and syncing between machines
- **GitHub private repository** (`dendrite-helms`) as remote — single source of truth
- **Python virtual environment** per machine — isolated, reproducible
- **Neovim + LazyVim** as editor — fast, keyboard-driven, identical on both platforms
- **LazyGit** for Git management inside Neovim

### Technology Versions
- Python 3.12 (not 3.13 — PySide6 compatibility)
- PySide6, ezdxf, openpyxl, reportlab, pytest

### Project File Extension
`.dhelms` — Dendrite HELMS project files

### Repository Name
`dendrite-helms` (private on GitHub)

### Project Folder Structure
```
dendrite-helms/
├── app/
│   ├── __init__.py
│   ├── main.py
│   ├── windows/
│   ├── canvas/
│   ├── database/
│   ├── models/
│   └── utils/
├── resources/
├── tests/
├── docs/
├── requirements.txt
├── .gitignore
└── README.md
```

### main.py Window Title
`"Dendrite HELMS — Harness, Electrical Logic Manager and Simulations"`

### .gitignore Key Entries
- venv/ — never committed, recreated per machine
- *.db, *.sqlite, *.dhelms — project files not source code
- __pycache__/, *.pyc
- .DS_Store, Thumbs.db

### Neovim Setup
- **LazyVim** — pre-built Neovim distribution with LSP, fuzzy finder, file explorer, Git integration
- **Mason** — tool manager for language servers and formatters
- **Pyright** — Python language server (`:MasonInstall pyright`)
- **Ruff** — linter and formatter (`:MasonInstall ruff`)
- **LazyGit** — terminal Git UI (`Space + g + g` inside Neovim)
- **JetBrainsMono Nerd Font** — required for icons
- Config lives in separate `nvim-config` GitHub repo — synced independently between machines

### Neovim Prerequisites (both platforms)
Node.js, ripgrep, fd, JetBrainsMono Nerd Font

### Python Plugin Config
`lua/plugins/python.lua` — configures Pyright with autoSearchPaths, workspace diagnostics

### Critical Rule
Always activate venv before launching Neovim — Pyright auto-detects the active venv

### Daily Workflow
- **Before leaving:** `git add . && git commit -m "..." && git push origin main`
- **On arrival:** `git pull origin main`
- **New package:** `pip install X && pip freeze > requirements.txt && commit + push`
- **Nvim config change:** commit + push `nvim-config` repo, pull on other machine

### Branching Strategy
- `main` — always working, always runnable
- `dev` — active development; merge to main at phase milestones

### Quick Reference

| Task | Windows | macOS |
|---|---|---|
| Activate venv | `venv\Scripts\activate` | `source venv/bin/activate` |
| Open project | `nvim .` (venv active) | `nvim .` (venv active) |
| Run app | `python app/main.py` | `python3.12 app/main.py` |
| Pull latest | `git pull origin main` | Same |
| Open LazyGit | `Space + g + g` | Same |

---

## 30. Software Naming Discussion

### First Round Directions

**Functional/Descriptive:** WireForge, HarnessForge, SchematicWorks, VectorWire, ConductorStudio

**Technical/Acronym:** HELM (Harness and Electrical Layout Manager), VELD, NEXUS, ELARA, AVES

**Short/Brandable:** Volta, Ampere, Axon, Lynx, Flux, Conduit

**Professional Suite:** ElectraWorks, HarnessCAD, SchemaStudio

**Vehicle/Transport:** Pathfinder, Traverse, Meridian, Vector

### Second Round — Electrical Nervous System Theme

**Synapse, Plexus, Neuron, Axon, Cortex, Myelin, Dendrite, NeuroLoom** — all explored

### Third Round — Dendrite + HELMS Fusion

**Dendrite** — branching extensions of a nerve cell, mirrors harness branching exactly. Unusual, memorable, technically accurate.

**HELMS** — Harness and Electrical Logic Manager and Simulations. Professional acronym, nautical helm metaphor (steering/control), "Simulations" is forward-looking (current capacity, voltage drop, future expansion).

**Recommended name: Dendrite HELMS**

- **Short form** (everyday, window titles, file associations): `Dendrite`
- **Full form** (documentation, title blocks, formal): `Dendrite HELMS`
- **Subtitle**: *Harness and Electrical Logic Manager and Simulations*

### Final Decision
**Dendrite HELMS** confirmed.
- Short form: `Dendrite`
- Full form: `Dendrite HELMS`
- Subtitle: *Harness, Electrical Logic Manager and Simulations*

---

## 31. Phase 1 — Foundation (Coding)

### Files Created (22 total)

```
app/
├── main.py                              ← Entry point
├── utils/
│   ├── constants.py                     ← All app-wide constants
│   └── page_sizes.py                    ← Standard + custom page size definitions
├── database/
│   ├── schema.py                        ← Complete SQLite schema (all tables upfront)
│   └── connection.py                    ← DatabaseManager singleton (db)
├── models/
│   └── project.py                       ← ProjectModel singleton (project)
├── canvas/
│   ├── sheet_scene.py                   ← QGraphicsScene with grid rendering
│   └── sheet_canvas.py                  ← QGraphicsView with zoom/pan/rulers/minimap
└── windows/
    ├── main_window.py                   ← Main project window (menus, docks, canvas)
    ├── database_editor.py               ← Database editor window (stub tabs)
    ├── project_navigator.py             ← Project navigator window (stub tabs)
    ├── dialogs/
    │   ├── new_project_dialog.py        ← New project name + file location dialog
    │   └── new_sheet_dialog.py          ← Sheet name, type, page size dialog
    └── panels/
        └── sheet_list_panel.py          ← Sheet list dock panel
```

### Key Design Decisions
- Scene coordinates in mm: 1 scene unit = 1 mm — all dimensions real-world
- Grid drawn in `drawBackground` — only visible area rendered, efficient at any canvas size
- Minor grid every `display_grid_mm`, major grid every 10× minor
- Zoom: scroll wheel, clamped between ZOOM_MIN (0.02) and ZOOM_MAX (50.0)
- Pan: middle mouse button or Space + drag
- F key: fit page to window
- G key: toggle grid
- Three windows each save/restore geometry independently via QSettings
- `db` and `project` are module-level singletons imported wherever needed
- All 15 database tables created on first open — no future migrations needed

### Milestone Achieved
Application launches, creates a project, opens a blank sheet with a working canvas. Three windows operational. All 22 files syntax-clean, database operations tested and passing.

---

## 32. Phase 2 — Database Editor and Symbol System

### New Files (9 new, 1 replaced)

```
app/
├── models/
│   └── component.py                     ← Dataclasses + type registry for all component types
├── database/
│   └── component_queries.py             ← Full CRUD for components, pins, symbols, terminal groups
└── windows/
    ├── database_editor.py               ← REPLACED — real panels, 3 tabs, wired signals
    ├── dialogs/
    │   ├── component_dialog.py          ← Add/edit dialog with type-specific attribute forms
    │   ├── pin_table_dialog.py          ← Edit pin table (add/remove/auto-number rows)
    │   ├── terminal_group_dialog.py     ← Terminal group with entries + seals tables
    │   └── symbol_import_dialog.py      ← DXF file import, auto-size from ezdxf if available
    └── panels/
        ├── component_browser_panel.py   ← Left tree organized by component type + search
        ├── component_detail_panel.py    ← Right panel: Info / Pins / Symbols tabs
        └── terminal_group_panel.py      ← Terminal groups list + detail view
```

### Component Types Handled in Phase 2
device, connector (LV), wire, splice, terminal (signal / power / ferrule / ring / fork)
HV types, multi-core cables, cable assemblies, busbars → Phase 8

### Key Design Decisions
- `component_type` + `sub_type` pair identifies each type; sub_type=None for base types
- `attributes_json` stores type-specific fields as JSON — flexible, no extra columns
- Auto-generate connector pins on creation (`generate_connector_pins`) — 1 through N
- `replace_pins()` used for pin table saves — delete-and-reinsert is simpler than diffing
- DXF stored as raw text in `symbols.dxf_data` — ezdxf is optional (auto-size detection only)
- Terminal group entries validated: no empty terminal selection, seals need a part number
- Component names must be unique across the whole project (enforced at dialog level)
- Database Editor `showEvent` calls `browser.reload()` — always fresh on focus

### Milestone Achieved
Full component CRUD: create/read/update/delete for all Phase 2 types, with pin tables, symbol import, and terminal groups. Database operations tested and all passing (31 files syntax-clean).


---

## 33. Phase 3 — Wire Drawing and Net Connectivity

### New Files (10 new, 3 replaced)

```
app/
├── models/
│   └── net.py                               ← NetData, WireSegmentData, NetLabelData,
│                                               SheetPortData, Point, DrcViolation dataclasses
├── database/
│   └── net_queries.py                       ← CRUD for nets, wire segments, net labels,
│                                               sheet ports, snap helper, basic DRC runner
├── canvas/
│   ├── sheet_scene.py                       ← REPLACED — SceneMode enum, tool routing,
│   │                                           wire/label/port signals, mouse/key delegation
│   ├── items/                               ← NEW folder
│   │   ├── __init__.py
│   │   ├── wire_item.py                     ← Wire polyline — selectable, hover highlight
│   │   ├── junction_item.py                 ← Filled dot at T/cross junctions
│   │   ├── net_label_item.py                ← Net name flag — moveable, double-click to rename
│   │   └── port_item.py                     ← Inter-sheet arrow port — moveable
│   └── tools/                               ← NEW folder
│       ├── __init__.py
│       └── wire_tool.py                     ← Orthogonal wire drawing state machine
└── windows/
    ├── main_window.py                       ← REPLACED — Draw menu, tool mode status bar,
    │                                           wire/label/port signal handlers, DRC shortcut,
    │                                           _load_sheet_items on sheet open
    ├── project_navigator.py                 ← REPLACED — live NetListPanel + live DRC tab
    ├── dialogs/
    │   └── net_label_dialog.py              ← Net label name dialog + sheet port dialog
    └── panels/
        └── net_list_panel.py                ← Filterable net list with sheet and segment counts
```

### Wire Drawing — How It Works
- Press **W** to enter wire mode. Status bar shows guidance text.
- **Left-click** places a point. Each click appends the next segment using orthogonal routing — horizontal first, then vertical (H-then-V mode by default).
- **Tab** toggles to V-then-H routing mid-draw.
- **Double-click** finishes the wire — last point is placed and the segment is committed to the database.
- **Escape** cancels the in-progress wire and discards all uncommitted points.
- A dashed rubber-band preview follows the cursor at all times while drawing.
- The `WireTool` is a stateful object owned by `SheetScene`. It manages its own preview graphics items and removes them on cancel or completion.

### Routing Logic
- `_corner_point()` in `WireTool` computes the single intermediate corner between two non-axis-aligned points.
- `_deduplicated()` strips consecutive duplicate points before saving, preventing zero-length segments.
- Snap to grid is always active (`snap_grid_mm`, default 0.5 mm). Snap to existing wire endpoints will be tightened in Phase 4 when pin positions are known.

### Net System
- Every wire segment is stored in `wire_segments` with its point list as a JSON array.
- Net names live in the `nets` table. A net can be project-wide (sheet_id = NULL, for power rails like GND/VBAT) or sheet-scoped.
- `get_or_create_net(name, sheet_id)` is idempotent — same arguments always return the same net id.
- Wire segments are not yet automatically assigned to nets — that association is made in Phase 4 when wires connect to placed component pins.

### Net Labels
- Press **L** to enter label mode. A dialog asks for a net name (dropdown of existing names for quick reuse).
- Label is placed as a `NetLabelItem` — a green flag with a small leader dot at the connection point.
- Double-click any label to rename it inline. The rename persists to the database immediately.
- Labels are moveable (drag on canvas). Same net name on the same sheet = electrically connected.

### Sheet Ports (Inter-Sheet Connections)
- Press **P** to enter port mode. A dialog asks for port name, net name, and direction (in / out / bidir).
- Port appears as a purple arrow flag (`SheetPortItem`). Direction drives the arrow orientation.
- Matching port names on different sheets = electrically connected — fully enforced in Phase 4.
- Sheet ports are stored in the `net_labels` table with an encoded prefix (`PORT:<direction>:<name>:<net>`) to avoid a schema migration. Decoded transparently by `get_sheet_ports_for_sheet()`.

### Persistence on Sheet Open
- `_load_sheet_items()` in `MainWindow` runs whenever a sheet is opened. It queries all three item types and re-creates their `QGraphicsItem` objects on the scene. All items survive project close and reopen.

### Basic DRC (Phase 3 subset)
- **DUP_PORT** (error) — two sheet ports on the same sheet share the same port name.
- Accessible via `Sheet → Run Design Rule Check` (Ctrl+Shift+D) or the Warnings tab in the Project Navigator.
- Returns a list of `DrcViolation` dataclasses with rule code, severity, message, and optional position. Further rules added each phase.

### Project Navigator — Live Tabs
- **Nets tab** — all nets in the project with sheet assignment and wire segment count.
- **Warnings tab** — Run DRC button checks all sheets and displays violations in a tree widget.

### Key Design Decisions
- `SceneMode` enum (`SELECT`, `WIRE`, `LABEL`, `PORT`) drives all tool routing in `SheetScene`. In SELECT mode all events fall through to default `QGraphicsScene` behaviour.
- `WireTool` is lazily instantiated on first use — no import cost at startup.
- Wire items use `setCosmetic(False)` so wire widths scale with zoom (physically correct). Grid lines use cosmetic pens (always 1 screen pixel regardless of zoom).
- `JunctionItem` exists as a class but junction auto-placement is Phase 4 — requires full connectivity resolution to detect T-intersections.
- Sheet ports reuse `net_labels` table rather than a dedicated table — avoids schema migration; encoding is transparent behind query functions.

### What Is Not Yet Possible (coming in Phase 4)
- Placing a component from the database onto a sheet
- Wires snapping to specific pin positions on placed components
- Automatic net assignment when a wire connects two pins
- Junction dots auto-placed at T-intersections
- Device Tree panel showing placed instances

### Milestone Achieved
Orthogonal wire drawing with full persistence. Net labels and inter-sheet ports placeable and persistent. Basic DRC running on all sheets. Project Navigator Nets and Warnings tabs live. 42 files syntax-clean, all database integration tests passing.

---

*Last updated: Session — March 2026*
*Status: Phase 3 complete — ready for Phase 4 (Device Tree, Component Placement, Instances)*