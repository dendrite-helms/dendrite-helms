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
25. [Conversation Log Storage Request](#25-conversation-log-storage-request)
26. [Ctrl+Click / Command+Click Cross-Navigation](#26-ctrlclick--commandclick-cross-navigation)
27. [Wire and Cable Hierarchy in the Device Tree](#27-wire-and-cable-hierarchy-in-the-device-tree)
28. [Development Roadmap](#28-development-roadmap)
29. [Development Environment Setup](#29-development-environment-setup)
30. [Software Naming Discussion](#30-software-naming-discussion)
31. [Phase 1 — Foundation (Coding)](#31-phase-1--foundation-coding)
32. [Phase 2 — Database Editor and Symbol System](#32-phase-2--database-editor-and-symbol-system)
33. [Phase 3 — Wire Drawing and Net Connectivity](#33-phase-3--wire-drawing-and-net-connectivity)
34. [Phase 4 — Device Tree, Instances, and Component Placement](#34-phase-4--device-tree-instances-and-component-placement)
35. [Component Seed Library and Import/Export System](#35-component-seed-library-and-importexport-system)
36. [Component Naming Conventions](#36-component-naming-conventions)
37. [Project Tree Assembly — Phases 1–4 Merged into a Working `app/` Tree](#37-project-tree-assembly--phases-14-merged-into-a-working-app-tree)
38. [Phase 4 Bug Fixes (Found Auditing Against Section 34's Spec)](#38-phase-4-bug-fixes-found-auditing-against-section-34s-spec)
39. [Wire-Extend Merge Fix](#39-wire-extend-merge-fix)
40. [Phase 5 — Wire Types and Terminal System (In Progress)](#40-phase-5--wire-types-and-terminal-system-in-progress)
41. [Sample Component Library Seeding](#41-sample-component-library-seeding)
42. [Connector and Device Symbol Rendering Overhaul](#42-connector-and-device-symbol-rendering-overhaul)
43. [Dock Layout Sizing Fix](#43-dock-layout-sizing-fix)
44. [Known Gaps Closed — Assignment Exclusivity, Placement Delete, Seed Library](#44-known-gaps-closed--assignment-exclusivity-placement-delete-seed-library)
45. [Schema Versioning and Migrations](#45-schema-versioning-and-migrations)
46. [Wire Ends Attached to Component Pins](#46-wire-ends-attached-to-component-pins)
47. [Phase 5 UI Complete, and Gaps Closed Alongside](#47-phase-5-ui-complete-and-gaps-closed-alongside)
48. [Phase 5 Demo Project, and Canvas Text Fixes](#48-phase-5-demo-project-and-canvas-text-fixes)
49. [Hand-Testing Feedback, Round 1](#49-hand-testing-feedback-round-1)
50. [Wire Types Placed on Wires; Labels Show Net Name and Wire Type](#50-wire-types-placed-on-wires-labels-show-net-name-and-wire-type)
51. [Wires in the Device Tree, by Harness](#51-wires-in-the-device-tree-by-harness)
52. [Wires Attach at the Back of Connectors; One Wire, One Harness](#52-wires-attach-at-the-back-of-connectors-one-wire-one-harness)
53. [Connector Mating Snap](#53-connector-mating-snap)
54. [Phase 6a — Harness Sheets, Segments and Wire Lengths](#54-phase-6a--harness-sheets-segments-and-wire-lengths)
55. [Dark Mode Readability](#55-dark-mode-readability)
56. [Device Tree ↔ Active Sheet Navigation; Ctrl+Click on Segments](#56-device-tree--active-sheet-navigation-ctrlclick-on-segments)
57. [Left-Drag Panning](#57-left-drag-panning)
58. [Segment Length Moves the Drawing (1:1 Sheets), in a Chosen Direction](#58-segment-length-moves-the-drawing-11-sheets-in-a-chosen-direction)
59. [Grid Settings](#59-grid-settings)
60. [Components Snap to the Grid When Moved](#60-components-snap-to-the-grid-when-moved)
61. [Device Tree: Further Placements as Children of the Main Instance](#61-device-tree-further-placements-as-children-of-the-main-instance)
62. [Project Settings: Wire Type Enforcement and Ambient Temperature](#62-project-settings-wire-type-enforcement-and-ambient-temperature)
63. [Phase 6b — Splices](#63-phase-6b--splices)
64. [Wire Properties Stays on the Harness Sheet](#64-wire-properties-stays-on-the-harness-sheet)
65. [Device Tree Highlight Ends on a Click Elsewhere](#65-device-tree-highlight-ends-on-a-click-elsewhere)
66. [Wire Tool Keeps the Clicked Path Visible](#66-wire-tool-keeps-the-clicked-path-visible)
67. [Angled Wire Legs with Shift (5° Steps)](#67-angled-wire-legs-with-shift-5-steps)
68. [Snapping to Loose Wire Ends](#68-snapping-to-loose-wire-ends)
69. [Deleting Single Legs of a Wire](#69-deleting-single-legs-of-a-wire)
70. [Separate Snap Grid for Wires](#70-separate-snap-grid-for-wires)
71. [Angled Legs End on Grid Lines](#71-angled-legs-end-on-grid-lines)
72. [Shift Snaps to Grid Points; Shift+Option Keeps 5° Steps](#72-shift-snaps-to-grid-points-shiftoption-keeps-5-steps)
73. [Double-Click Selects the Whole Wire; Real Save / Don't Save](#73-double-click-selects-the-whole-wire-real-save--dont-save)
74. [Fix: "Could not save … QLabel already deleted" on Close](#74-fix-could-not-save--qlabel-already-deleted-on-close)
75. [Gaps Closed Before Phase 7: Code Checks, Sheet Ports Join Nets, T-Junctions](#75-gaps-closed-before-phase-7-code-checks-sheet-ports-join-nets-t-junctions)
76. [Deliberate Junctions; Wires Alongside; Replace Junction with Splice](#76-deliberate-junctions-wires-alongside-replace-junction-with-splice)
77. [Highlighted Wires Drawn Above Overlapping Wires](#77-highlighted-wires-drawn-above-overlapping-wires)
78. [Cmd+Click on a Wire Highlights It in the Device Tree](#78-cmdclick-on-a-wire-highlights-it-in-the-device-tree)
79. [Sheet Ports: Jump, Edit, Rotate; Wire Type Follows Through Ports; Isolated Test Preferences](#79-sheet-ports-jump-edit-rotate-wire-type-follows-through-ports-isolated-test-preferences)
80. [Device Tree Layout (§27): Groups, Wire IDs, Physical Wires, Looms; Port Flips](#80-device-tree-layout-27-groups-wire-ids-physical-wires-looms-port-flips)
81. [Device Tree Keeps the User's Place; Collapsed by Default](#81-device-tree-keeps-the-users-place-collapsed-by-default)
82. [Double-Click a Wire in the Device Tree Shows It](#82-double-click-a-wire-in-the-device-tree-shows-it)
83. [Phase 6c — Jumper Wires and Connector Wiring Tables](#83-phase-6c--jumper-wires-and-connector-wiring-tables)
84. [View Toggles: Jumper Loops and Wiring Table Leader Lines](#84-view-toggles-jumper-loops-and-wiring-table-leader-lines)
85. [Device Tree: Instance Rows Go to the Main Placement, Child Rows to Theirs](#85-device-tree-instance-rows-go-to-the-main-placement-child-rows-to-theirs)
86. [Sheet Folders in the Sheet Tree](#86-sheet-folders-in-the-sheet-tree)
87. [Device Tree: Multi-Selection (Looms, Harness, Delete)](#87-device-tree-multi-selection-looms-harness-delete)
88. [Start Window and Recent Projects](#88-start-window-and-recent-projects)
89. [Clear Highlight (Escape); Panning Keeps a Highlight](#89-clear-highlight-escape-panning-keeps-a-highlight)
90. [Phase 7 — Decisions Recorded in Advance](#90-phase-7--decisions-recorded-in-advance)
91. [Appearance: Refined Style, Classic to Roll Back To](#91-appearance-refined-style-classic-to-roll-back-to)
92. [Text Size per Sheet and per Label](#92-text-size-per-sheet-and-per-label)
93. [Net Labels in Columns; Rotated Labels; Align Labels; Wire Info Show / Hide](#93-net-labels-in-columns-rotated-labels-align-labels-wire-info-show--hide)
94. [Phase 7a — Harness Accessories](#94-phase-7a--harness-accessories)
95. [Device Tree: Accessories Under Each Harness](#95-device-tree-accessories-under-each-harness)
96. [Logical Sheets: Selecting and Moving Several Items; Wires on Top of Each Other](#96-logical-sheets-selecting-and-moving-several-items-wires-on-top-of-each-other)
97. [Net Labels Show Every Wire on a Shared Leg](#97-net-labels-show-every-wire-on-a-shared-leg)
98. [Phase 7b — BOMs, Wire List and Segment Report](#98-phase-7b--boms-wire-list-and-segment-report)
99. [Project Navigator: Double-Click Shows a Row on Its Sheet](#99-project-navigator-double-click-shows-a-row-on-its-sheet)
100. [Navigator: Items Not on a Harness Sheet; the Nets Tab](#100-navigator-items-not-on-a-harness-sheet-the-nets-tab)
101. [Sheet Tabs and Split View — Decisions Recorded in Advance](#101-sheet-tabs-and-split-view--decisions-recorded-in-advance)
102. [Sheet Tabs and Split View (Built)](#102-sheet-tabs-and-split-view-built)
103. [Renaming a Net Renames It Through Its Sheet Ports](#103-renaming-a-net-renames-it-through-its-sheet-ports)
104. [Renaming a Sheet Port Keeps It Connected; Rename and Disconnect](#104-renaming-a-sheet-port-keeps-it-connected-rename-and-disconnect)
105. [Phase 7c — Export Decisions](#105-phase-7c--export-decisions)
106. [Phase 7c — Exports (Built)](#106-phase-7c--exports-built)
107. [Phase 8 — Decisions Recorded in Advance](#107-phase-8--decisions-recorded-in-advance)
108. [Trackpad Scrolling Moves the Sheet; Shift + Scroll Zooms](#108-trackpad-scrolling-moves-the-sheet-shift--scroll-zooms)
109. [Phase 8a — Multi-Core and HV Cables (Built)](#109-phase-8a--multi-core-and-hv-cables-built)
110. [Wire IDs Can Be Renamed; Drag Wires into Looms](#110-wire-ids-can-be-renamed-drag-wires-into-looms)
111. [Wire and Cable IDs per Harness; Rename / Renumber — Decisions](#111-wire-and-cable-ids-per-harness-rename--renumber--decisions)
112. [A Drop Line While Dragging Wires](#112-a-drop-line-while-dragging-wires)
113. [Drag a Wire from "Not in a Harness" into a Harness](#113-drag-a-wire-from-not-in-a-harness-into-a-harness)
114. [Device Tree: Placement Rows Show the Connector, the Sheet in Brackets](#114-device-tree-placement-rows-show-the-connector-the-sheet-in-brackets)
115. [Connecting Ports Takes the Connection's Net; a Port Drop-Down](#115-connecting-ports-takes-the-connections-net-a-port-drop-down)
116. [Moving a Sheet Port Keeps Its Wire ID](#116-moving-a-sheet-port-keeps-its-wire-id)
117. [Sheet Ports on the Connectors' Grid](#117-sheet-ports-on-the-connectors-grid)
118. [A Sheet Port Carries Its Wire's Net; Port Names Are Not Nets](#118-a-sheet-port-carries-its-wires-net-port-names-are-not-nets)
119. [Decided: Sheet Zones and Port Cross-References](#119-decided-sheet-zones-and-port-cross-references)
120. [Sheet Frame with Zones; Sheet Numbers](#120-sheet-frame-with-zones-sheet-numbers)
121. [The Sheet Port's New Look: Net Above the Wire, Zones of Matching Ports](#121-the-sheet-ports-new-look-net-above-the-wire-zones-of-matching-ports)
122. [Selected Ports Switched Together; the Connection Point Marked](#122-selected-ports-switched-together-the-connection-point-marked)
123. [The Port Symbol: a Small Triangle](#123-the-port-symbol-a-small-triangle)
124. [The Port Symbol: 2 × 2 mm with a 1 mm Lead](#124-the-port-symbol-2--2-mm-with-a-1-mm-lead)
125. [Decided: Symbol Layouts in the Library; a Symbol Drawing Editor Later](#125-decided-symbol-layouts-in-the-library-a-symbol-drawing-editor-later)
126. [Decided: Net Labels Only Show Their Net; Joining by Name Asks First](#126-decided-net-labels-only-show-their-net-joining-by-name-asks-first)
127. [Glossary Decisions in the UI: Item / Instance Wording, Pin Type List, ID Tag, Orphaned in Grey](#127-glossary-decisions-in-the-ui-item--instance-wording-pin-type-list-id-tag-orphaned-in-grey)
128. [Net Labels Only Show Their Net (Built); Cut Net Here, Separate from Net](#128-net-labels-only-show-their-net-built-cut-net-here-separate-from-net)
129. [Symbol Layouts (Built)](#129-symbol-layouts-built)
130. [Symbol Layouts: Texts Placed from an Anchor](#130-symbol-layouts-texts-placed-from-an-anchor)
131. [Phase 8b — Decisions Recorded in Advance](#131-phase-8b--decisions-recorded-in-advance)
132. [Phase 8b — HV Connectors (Built)](#132-phase-8b--hv-connectors-built)
133. [A Harness Sheet Showing Another Harness: a Clear Refusal; Rebinding an Empty Sheet](#133-a-harness-sheet-showing-another-harness-a-clear-refusal-rebinding-an-empty-sheet)
134. [Moving Items to Another Harness; Rename / Delete Harness; Split Wire Here — Decisions Recorded in Advance](#134-moving-items-to-another-harness-rename--delete-harness-split-wire-here--decisions-recorded-in-advance)
135. [Moving Items Between Harnesses; Split Wire Here; Rename / Delete Harness (Built)](#135-moving-items-between-harnesses-split-wire-here-rename--delete-harness-built)
136. [Phase 8c-1 — Busbars and Infrastructure (Decided and Built)](#136-phase-8c-1--busbars-and-infrastructure-decided-and-built)
137. [Phase 8c-2 — Mating, and Busbar Holes, Rating and Ring Size (Decided and Built)](#137-phase-8c-2--mating-and-busbar-holes-rating-and-ring-size-decided-and-built)
138. [Nets and Wire Properties in the Properties Panel (Decided and Built)](#138-nets-and-wire-properties-in-the-properties-panel-decided-and-built)
139. [Phase 8c-3 — Device Configurations and Cable Assemblies (Decided)](#139-phase-8c-3--device-configurations-and-cable-assemblies-decided)
140. [Internal Part Numbers (Decided and Built)](#140-internal-part-numbers-decided-and-built)
141. [Phase 8c-3 — Devices, Cable Assemblies and Device Assemblies (Built)](#141-phase-8c-3--devices-cable-assemblies-and-device-assemblies-built)
142. [A Device's Box: Pin Layout, Built-in Connectors on the Border, Eight Grips (Decided and Built)](#142-a-devices-box-pin-layout-built-in-connectors-on-the-border-eight-grips-decided-and-built)
143. [Roadmap Changed: Operations and Undo, Then AI Integration (MCP), Then Drawing Output (Decided)](#143-roadmap-changed-operations-and-undo-then-ai-integration-mcp-then-drawing-output-decided)
144. [Device Box Hand-Test Fixes: Wires Leave the Box Outward; Resizing Moves Only the Dragged Edges](#144-device-box-hand-test-fixes-wires-leave-the-box-outward-resizing-moves-only-the-dragged-edges)
145. [Connectors Fitted on Flying Leads on the Sheet (Decided)](#145-connectors-fitted-on-flying-leads-on-the-sheet-decided)
146. [No Wire into a Device's Own Connector](#146-no-wire-into-a-devices-own-connector)
147. [Phase 9: Undo and Redo — the Database Records Every Change](#147-phase-9-undo-and-redo--the-database-records-every-change)
148. [Connectors Fitted on Flying Leads on the Sheet (Built)](#148-connectors-fitted-on-flying-leads-on-the-sheet-built)
149. [Phase 10a — AI Reads and Shows the Open Project (Decided)](#149-phase-10a--ai-reads-and-shows-the-open-project-decided)
150. [Phase 10a — Claude Code Reads and Shows the Open Project (Built)](#150-phase-10a--claude-code-reads-and-shows-the-open-project-built)
151. [Hand Test 10a: Show on a Harness Sheet; Open Project in New Window (Built)](#151-hand-test-10a-show-on-a-harness-sheet-open-project-in-new-window-built)
152. [Phase 10b — Claude Code Changes the Project (Decided and Built)](#152-phase-10b--claude-code-changes-the-project-decided-and-built)
153. [Phase 10c — Where Claude Code's New Items Go (Decided)](#153-phase-10c--where-claude-codes-new-items-go-decided)
154. [Phase 10c — Claude Code Places Items and Draws Wires (Built)](#154-phase-10c--claude-code-places-items-and-draws-wires-built)
155. [Phase 10d — Claude Code Adds to the Library from Datasheets (Decided and Built)](#155-phase-10d--claude-code-adds-to-the-library-from-datasheets-decided-and-built)
156. [Phase 11 — Title Block, Revisions, PDF, DXF (Decided)](#156-phase-11--title-block-revisions-pdf-dxf-decided)
157. [Moving Items Between Sheets (Decided)](#157-moving-items-between-sheets-decided)
158. [Moving Items Between Sheets (Built)](#158-moving-items-between-sheets-built)
159. [Phase 11a — Frame and Title Block (Decided and Built)](#159-phase-11a--frame-and-title-block-decided-and-built)
160. [Phase 11b — Revisions (Decided and Built)](#160-phase-11b--revisions-decided-and-built)
161. [Title Block Layout: the Bottom Strip (Decided and Built)](#161-title-block-layout-the-bottom-strip-decided-and-built)
162. [Phase 11c — PDF, Printing and Release Outputs (Decided and Built)](#162-phase-11c--pdf-printing-and-release-outputs-decided-and-built)
163. [Phase 11e — Connector and Device Views, Symbol Editor (Decided and Built)](#163-phase-11e--connector-and-device-views-symbol-editor-decided-and-built)
164. [Phase 11d — The Company Frame, Drawn in the Editor (Decided; Part 1 Built)](#164-phase-11d--the-company-frame-drawn-in-the-editor-decided-part-1-built)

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

*Phases 9 onward changed on 2026-11-08 (section 143): operations and undo come first, then AI integration (MCP), then the old Phases 9–12 as 11–14. Sections written before 143 use the old numbers — see the table in section 143.*

### Phase 9 — Operations and Undo
Every edit as a named, reversible operation that checks its inputs (the UI and the AI use the same operations), questions the UI asks in dialogs taken as parameters or returned as refusals, per-session undo/redo (100 actions default) with several operations grouped into one step.
**Milestone:** Every change can be undone, and every edit has one programmatic entry point.

### Phase 10 — AI Integration (MCP)
MCP server running inside the app on the live working copy: read tools (project, nets, wire list, segments, BOMs, DRC, library), a "show" tool that selects items on the canvas, write tools made from the Phase 9 operations, change sets reviewed and undone as one step, DRC after each change set, placement of AI-created items, library entries from datasheets.
**Milestone:** An AI client builds and changes a project under Dendrite's own rules, and the engineer reviews each change set.

### Phase 11 — Title Block, Print, and DXF Export (was Phase 9)
Standard and custom DXF frames, title block fields, formal revision system (A/B/C), PDF plot (direct and tiled), 1:1 scale manufacturing output, PDF drawing package, DXF export with layers (logical and harness sheets at 1:1); the symbol drawing editor and multi-part symbols (glossary D10).
**Milestone:** Formal drawing packages and DXF files for manufacturing and customer submission.

### Phase 12 — Multi-User and Network Database (was Phase 10)
PostgreSQL network database, user accounts (Viewer/Engineer/Admin), "Restrict database editing" flag, sheet-level locking, version history, rollback, conflict handling with diff presentation, force-release locks.
**Milestone:** Multiple engineers working simultaneously with full data integrity.

### Phase 13 — Module System (was Phase 11)
Sheet hierarchy with folder nodes, .emod export (UUID, versioning, changelog), 5-step import dialog (database resolution, designation prefix, net prefix — no exceptions), module versioning (Major/Minor), update notification, Module Library panel.
**Milestone:** Reusable design modules exportable and importable across projects.

### Phase 14 — Shortcuts, Profiles, and Performance (was Phase 12, without undo)
Keyboard shortcuts with full default set, shortcut profiles (export/import), conflict detection, performance optimization for large projects.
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
| 9 | Operations + Undo | Every change reversible, one entry point for edits |
| 10 | AI Integration (MCP) | AI builds and changes projects, engineer reviews |
| 11 | Title Block + Print + DXF | Formal drawing output |
| 12 | Multi-User + Network DB | Simultaneous collaboration |
| 13 | Module System | Reusable design modules |
| 14 | Shortcuts + Profiles + Performance | Professional usability |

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

## 34. Phase 4 — Device Tree, Instances, and Component Placement

### New Files (7 new, 4 patched)

```
app/
├── models/
│   └── instance.py                          ← NEW — VehicleSection, HarnessData,
│                                               InstanceData, PlacementData dataclasses
│                                               + IEC 81346 auto-designation helpers
├── database/
│   └── instance_queries.py                  ← NEW — CRUD for vehicle_sections, harnesses,
│                                               component_instances, placements
│                                               + auto_designate(), all_used_designations()
├── canvas/
│   ├── items/
│   │   └── placement_item.py                ← NEW — PlacementItem QGraphicsObject
│                                               body box + designation + pin squares
│                                               + Ctrl+click, drag, move_finished signal
│   └── tools/
│       └── place_tool.py                    ← NEW — PlaceTool state machine
│                                               ghost rectangle follows cursor on PLACE mode
├── windows/
│   ├── dialogs/
│   │   ├── instance_dialog.py               ← NEW — designation + section/harness dialog
│   │   │                                       shown when dropping a component
│   │   └── section_harness_dialog.py        ← NEW — quick create section / harness
│   └── panels/
│       ├── device_tree_panel.py             ← NEW — live hierarchical tree
│       │                                       sections → devices, harnesses → connectors
│       │                                       + Ctrl+click highlight, double-click navigate
│       └── properties_panel.py             ← NEW — selected instance detail + apply edits
```

**Patched files:**
- `canvas/sheet_scene.py` — added `SceneMode.PLACE`, `start_place()`, `component_placed` signal
- `canvas/sheet_canvas.py` — added `ctrl_click_instance` signal + Ctrl+click detection
- `canvas/panels/component_browser_panel.py` — added `place_requested` signal + "Place on Sheet" button
- `windows/database_editor.py` — wired `place_requested` → `_on_place_requested` → `MainWindow.start_place_component`
- `windows/main_window.py` — full Phase 4 rewrite: device tree + properties docks, PLACE mode handler, cross-navigation, reverse navigation, placement loading

### Three-Layer Model

```
Layer 1  Master Instance  (component_instances table)
         One per component in the design. Owns designation, vehicle section,
         harness assignment, location note, state. Lives in Device Tree.
         Never directly "on" a sheet.

Layer 2  Placement        (placements table)
         One graphical symbol view on a specific sheet at (x_mm, y_mm).
         Multiple placements can share one master instance (multi-part).
         is_main=True marks the "home" placement for double-click navigation.

Layer 3  Sheet            (sheets table)
         The canvas hosting placements.
```

### Placement Workflow
1. Open the Database Editor (Ctrl+D). Create a connector or device in the component browser.
2. Select it in the tree and click **"▼ Place on Sheet"** (or right-click → Place).
3. The DB Editor closes and the canvas enters **PLACE mode** — a dashed ghost rectangle follows the cursor.
4. Click to drop. The **Instance Dialog** appears: enter or confirm the auto-generated designation (e.g. X1), and optionally assign a vehicle section, harness, and location note.
5. On OK: a `component_instances` row and a `placements` row are written to the database. A `PlacementItem` appears on the canvas.
6. **Escape** at any point cancels without writing.

### IEC 81346 Auto-Designation
- `auto_designate(component_id)` computes the next free designation for a component's type.
- `default_prefix()` returns the IEC 81346 default prefix per type: X (connector), A (device), SP (splice), T (terminal), W (wire), BB (busbar). The component's `attributes_json.designation_prefix` can override this.
- `next_designation(prefix, used_set)` increments numerically until a free slot is found.
- The engineer can edit the proposed designation in the Instance Dialog before accepting.

### Instance States
| State | Meaning |
|---|---|
| `unplaced` | Master instance created; no placement on any sheet yet |
| `normal` | At least one placement exists |
| `orphaned` | Had placements, all were deleted; still in BOM, warned in Device Tree |

### Device Tree Panel
- **Structure:** Vehicle Sections → device instances; Harnesses section → harness instances; Unassigned bucket for anything not yet filed.
- **+ Section / + Harness** toolbar buttons open quick-create dialogs.
- **Single-click** on an instance → shows it in the Properties panel.
- **Double-click** on an instance → navigates to the sheet containing its main placement and centres the canvas on it. If on a different sheet, that sheet is opened first.
- **Right-click → Show all placements** → popup listing every sheet where the instance is placed.
- **Right-click → Delete instance** → deletes the master instance and all its placements after confirmation.
- Cross-navigation highlight (from Ctrl+click) uses a yellow background distinct from normal selection.

### Properties Panel
Shows the selected instance's designation, component name, type, vehicle section, harness assignment, location note, and a list of all placements with their sheet and coordinates. All fields are editable; "Apply Changes" writes to the DB and refreshes the Device Tree.

### Cross-Navigation (Ctrl+click)
- **Canvas → Tree:** Holding Ctrl and left-clicking any `PlacementItem` on the canvas emits `ctrl_click_instance(instance_id)`. The Device Tree scrolls and expands to reveal the instance's entry, which is highlighted in yellow. The Properties panel also updates.
- **Tree → Canvas:** Double-clicking a Device Tree instance entry calls `_navigate_to_instance`. If the main placement is on a different sheet, that sheet is opened. The canvas is centred on the placement and the item is selected.

### PlacementItem Rendering
- Fallback box renderer used for all Phase 4 placements (DXF rendering deferred to Phase 9 title block / export work).
- Body: light blue fill (`#F0F4FF`), dark blue border; selected state: yellow fill, orange border.
- Top portion: bold designation in dark blue. Lower portion: component name in grey.
- Pin connection points: small white squares distributed around the body edges, one per cavity. Distribution is automatic (first half on left edge, second half on right edge) unless the pin has explicit `x_offset_mm`/`y_offset_mm` set.
- HV sub-types get an additional inner orange border.
- Drag to move: position is persisted to DB on `mouseReleaseEvent` via `update_placement_position`.

### What Is Not Yet Possible (coming in Phase 5+)
- Wire endpoints snapping to specific pin positions on placed components
- Automatic net assignment when a wire connects two component pins
- Wire type assignment to drawn wires
- Terminal group / cavity assignment
- DXF symbol rendering replacing the fallback box (Phase 9)

### Milestone Achieved
Full component placement workflow end-to-end: create in DB, place on sheet, auto-designate, assign to section/harness, navigate between canvas and device tree bidirectionally. 50 files, all syntax-clean, all integration tests passing.

---

## 35. Component Seed Library and Import/Export System

### Problem
Every new project starts with an empty database. During development, each new Phase test requires manually recreating all test components (connectors, devices, wires, terminals) from scratch before any electrical work can begin. This wastes significant time and produces inconsistent test fixtures.

### Solution
A **seed file system** comprising three pieces: a reusable JSON library file, a CLI tool, and an in-app Library menu in the Database Editor.

### New Files

```
dendrite-helms/
├── seeds/
│   └── components.json          ← Master component library (edit freely)
├── scripts/
│   └── seed_db.py               ← CLI import / export / create tool
└── app/
    └── utils/
        └── seed_importer.py     ← Core import/export logic (used by CLI and GUI)
```

**Updated file:** `app/windows/database_editor.py` — new **Library** menu with Import and Export actions.

### Seed File Format (`seeds/components.json`)

```json
{
  "_format_version": 1,
  "vehicle_sections": [ { "name": "Engine Bay", "order_index": 1 } ],
  "harnesses":        [ { "name": "Engine Harness", "description": "..." } ],
  "components": [
    {
      "name": "Deutsch DT04-2P",
      "component_type": "connector",
      "sub_type": null,
      "manufacturer": "Deutsch",
      "part_number": "DT04-2P",
      "description": "2-way DT series plug",
      "attributes": { "cavities": 2, "gender": "plug", "symbol_width_mm": 12 },
      "pins": [
        { "pin_number": "1", "pin_name": "A", "gender": "female" },
        { "pin_number": "2", "pin_name": "B", "gender": "female" }
      ]
    }
  ]
}
```

All fields map directly to the `components`, `pins`, `vehicle_sections`, and `harnesses` database tables. `attributes` is stored verbatim as the component's `attributes_json`.

### Shipped Components (18 total)

| Category | Components |
|---|---|
| Devices | Generic ECU, Fuse 10A, Relay SPDT 12V |
| Connectors | Deutsch DT04-2P, DT06-2S, DT04-4P, DTM04-8PA, TE MCP 2-pin, TE MCP 6-pin |
| Splices | Splice Point (3-port) |
| Wires | 0.5mm² Black, 1.0mm² Red, 1.5mm² Red, 1.5mm² Black, 2.5mm² Red |
| Terminals | Ferrule 0.5mm², Ferrule 1.0mm², Ferrule 1.5mm² |

Plus 4 vehicle sections (Engine Bay, Dashboard, Door – Driver, Rear) and 3 harnesses (Engine, Body, Dashboard).

### Three Ways to Seed a New Project

**1 — CLI (fastest for Phase testing):**
```bash
python scripts/seed_db.py create tests/phase5.dhelms "Phase 5 Test"
python scripts/seed_db.py import tests/phase5.dhelms
# → 18 components, 4 sections, 3 harnesses in seconds
```

**2 — In-app (Database Editor → Library → Import Library…):**
Opens a file picker defaulting to `seeds/components.json`. Shows a summary dialog on completion.

**3 — Export from a finished project:**
```bash
python scripts/seed_db.py export my_project.dhelms --out seeds/my_library.json
```
Or via Database Editor → Library → Export Library….

### CLI Commands

| Command | Description |
|---|---|
| `seed_db.py import <project.dhelms>` | Import default seed file |
| `seed_db.py import <project.dhelms> --seed <file.json>` | Import specific seed file |
| `seed_db.py export <project.dhelms>` | Export to `seeds/exported.json` |
| `seed_db.py export <project.dhelms> --out <file.json>` | Export to specific path |
| `seed_db.py create <project.dhelms> "Name"` | Create blank project with default sheet |

### Conflict Strategy: Skip
If a component with the same `name` already exists in the project, it is left entirely untouched. Import is fully **idempotent** — running it twice on the same project produces no duplicates and no errors. Vehicle sections and harnesses follow the same skip-on-name-match rule.

### Export Round-Trip
`export_to_seed_file()` serialises every component with its full pin list and symbol dimensions back to the JSON format. The resulting file can be used as a seed for future projects, shared with team members, or committed to version control as a project-specific library.

### Integration Test Results
All passing: 18 components imported, pins verified (DT04-2P = 2 pins), full re-import skips all 18 (idempotent), export round-trip writes all 18 components to JSON with correct structure.

---

## 36. Component Naming Conventions

*Discussion — no code changes. Decision: adopt a per-type naming scheme for the `name` field; document as a style guide. Implementation (DB Editor validator) deferred to Phase 12.*

### The core distinction

Two different "names" live in the schema and require different treatment:

| Field | Purpose | Strategy |
|---|---|---|
| `name` | Human-readable library key — unique project-wide | **Structured internal scheme (this section)** |
| `part_number` | Manufacturer's catalogue number | Copied verbatim from datasheet — never invented |
| `designation` | IEC 81346 instance reference (X1, A3…) | Already handled by auto-designation |

The `name` field is what benefits from a defined scheme. `part_number` is ground truth for procurement and must never be fabricated.

### Relevant standards

**IEC 81346-2** — already used for designation prefixes. Defines a logical object-class taxonomy that can anchor a naming tree but does not define component names directly.

**IEC 60228** — defines the preferred conductor cross-section series: 0.5, 0.75, 1.0, 1.5, 2.5, 4, 6, 10, 16, 25 mm². All wire and cable cross-section values in component names should use values from this series exactly.

**ISO 6722 / ISO 19642** — automotive single-core wire standard. Defines construction, temperature ratings, and the two-letter colour code abbreviations used throughout the industry. This is the most directly applicable standard for wire naming.

**SAE J1128** — US equivalent of ISO 6722. If projects are EU-focused, ISO 6722 wins; US-focused, SAE J1128.

**ISO 6722 colour codes** (canonical two-letter set — pin this vocabulary to prevent BLK/BLACK/BK fragmentation):

| Code | Colour | Code | Colour |
|---|---|---|---|
| BK | Black | WH | White |
| RD | Red | GY | Grey |
| BU | Blue | BN | Brown |
| GN | Green | OG | Orange |
| YL | Yellow | PK | Pink |
| VT | Violet | GN/YL | Green-Yellow (earth, IEC) |
| BU/RD | Blue with Red tracer | — | — |

Slash (`GN/YL`) = earth conductor per ISO 6722. Hyphen = tracer colour (e.g. `GN-YL` = green wire, yellow tracer).

---

### Naming scheme per component type

#### Wires (single-core)

```
WIRE-{cross_section}mm²-{COLOR}[-{insulation}][-{voltage_class}]
```

- Cross-section from IEC 60228 series
- Colour from ISO 6722 two-letter codes
- Insulation appended only when non-default (PVC implied; XLPE, FLRY, FLRYY explicit)
- Voltage class appended only for HV variants

Examples:
```
WIRE-0.5mm²-BK
WIRE-1.5mm²-RD
WIRE-2.5mm²-GN/YL
WIRE-1.0mm²-BU-XLPE-HV
WIRE-1.5mm²-GN-YL          ← green with yellow tracer
```

#### Connectors

Manufacturer part numbers are themselves structured names (`DT04-2P` encodes series, orientation, and cavity count). Two valid approaches:

**Option A — Use manufacturer part number directly as `name`:**
```
DT04-2P          DTM04-8PA          282107-1
```
Zero ambiguity, zero invention. Best when the project library is dominated by one or two connector families.

**Option B — Internal structured scheme:**
```
{MFR}-{SERIES}-{N}C-{GENDER}[-{variant}]
```
Gender codes: `P` = plug (female socket cavities), `S` = socket/receptacle (male pin cavities).

```
DEUT-DT-2C-P         ← Deutsch DT 2-way plug
DEUT-DT-2C-S         ← Deutsch DT 2-way receptacle
DEUT-DTM-8C-P-A      ← Deutsch DTM 8-way plug variant A
TE-MCP28-6C-P        ← TE MCP 2.8mm 6-way plug
TE-SS-4C-P           ← TE SuperSeal 4-way plug
```

Advantage of Option B: sorting groups by manufacturer then series then size, which matches how engineers search. Recommended when the library spans many manufacturers.

#### Cables (multi-core)

No dominant standard defines names — IEC 60502 and ISO 6722-2 define construction, not naming. Proposed internal pattern:

```
CABLE-{N}C-{cross_section}mm²[-S][-{jacket}]
```

- `N` = number of conductors (use `{N}P` for twisted pairs)
- `S` = shielded
- Jacket appended when non-default: `PVC` implied; `PUR`, `TPE`, `FLRYY` explicit

```
CABLE-2C-0.5mm²
CABLE-2C-0.5mm²-S
CABLE-4C-1.0mm²-PUR
CABLE-7C-0.75mm²-S
CABLE-2P-0.5mm²-S        ← 2 twisted pairs, shielded
```

#### Terminals

Phoenix Contact's scheme for ferrules is a de facto industry standard and should be adopted directly:

```
AI {cross_section}-{length} {COLOR_CODE}      ← Phoenix Contact ferrule verbatim
```

For other terminal sub-types, internal pattern:

```
TERM-{subtype}-{cross_section}mm²[-{hole_or_stud}][-{color}]
```

Sub-type codes: `FE` = ferrule, `RG` = ring, `FK` = fork/spade, `BT` = butt splice.

```
TERM-FE-0.5mm²-WH
TERM-FE-1.5mm²-BK
TERM-RG-4mm²-M6           ← ring terminal, 4mm² wire, M6 stud
TERM-FK-2.5mm²-M5         ← fork/spade terminal, M5
```

#### Splices

Key attribute is the wire cross-section range accepted:

```
SPLICE-{min}to{max}mm²[-{type}]
```

Type codes: `UIS` = uninsulated, `IS` = insulated, `HT` = heat-shrink sealed.

```
SPLICE-0.5to1.5mm²-HT
SPLICE-1.5to4mm²-IS
```

#### Devices (ECU, relay, fuse, sensor, etc.)

Devices resist systematic naming more than any other type. Practical two-level pattern:

```
{FUNCTION}-{descriptor}
```

Function codes drawn from IEC 81346-2 reference designator classes:

| Code | Device type | IEC 81346 class |
|---|---|---|
| ECU | Electronic control unit | A |
| BCM | Body control module | A |
| FUSE | Fuse | F |
| RLY | Relay | K |
| BRKR | Circuit breaker | F |
| SNS | Sensor (generic) | B |
| ACT | Actuator | M |
| LAMP | Light / lamp | E |
| MTR | Motor | M |
| PDU | Power distribution unit | A |

```
ECU-ENGINE-MAIN
ECU-TRANSMISSION
FUSE-10A-STD
FUSE-20A-STD
RLY-SPDT-12V
SNS-TEMP-NTC
PDU-FRONT-32WAY
```

---

### Practical recommendation

**Two-level system:**

1. `part_number` — manufacturer's exact catalogue string, never invented. Used for BOM export and procurement. Examples: `DT04-2P`, `AI 0,5-8 WH`, `282107-1`.

2. `name` — internal library key following the per-type schemes above. Unique, human-readable, sortable, searchable. Not enforced by a regex at this stage — validated by the style guide.

**The one thing to encode now:** pin the ISO 6722 two-letter colour vocabulary in the seed file and documentation. This prevents `BLACK`/`BLK`/`BK`/`black` fragmentation, which is the most common library quality problem in shared EDS tools.

### What this means for the seed file

The existing `seeds/components.json` should be updated to align with these conventions. Wire names like `Wire 0.5mm² Black` should become `WIRE-0.5mm²-BK`. Connector names can either stay as manufacturer part numbers (Option A) or be reformatted to the `DEUT-DT-2C-P` scheme (Option B). This is a manual update to the JSON — no code changes required.

### Future implementation (Phase 12)

A name-pattern validator in the Database Editor would warn when a newly created component's name does not match the expected pattern for its type. This is a polish item, not a blocker for any current phase. The validator would be non-blocking (warning only) to preserve flexibility for genuinely unusual components.

---

## 37. Project Tree Assembly — Phases 1–4 Merged into a Working `app/` Tree

### Problem
Each phase's deliverable had been kept as a flat folder of new/patched files (`Phase 1/`, `Phase 2/`, `Phase 3/`, `Phase 4/`) matching the manifests in sections 31–34, but no assembled, runnable project tree existed anywhere — the one `dendrite-helms/` folder with a git history was a stale Phase 0/1 scaffold missing all of Phase 2–4's files.

### Solution
Built a fresh `app/`, `resources/`, `tests/` tree at the project root (alongside the existing `docs/` and `venv/`), copying the latest-phase version of every file per the directory structure in section 34, plus empty `__init__.py`s for every package. Result: 50 files, matching the running total in section 34's file-count table exactly.

### Verification
- `python -m py_compile` across all 50 files, and a full-module import pass (40/40 non-`__init__` modules import cleanly).
- Headless launch (`QT_QPA_PLATFORM=offscreen`) with no exceptions.
- `tests/test_smoke_phase4.py` — a real read/write round trip through project → component/pins → vehicle section/harness → instance → placement → net/wire-segment, exercised against the assembled tree.

**Working preference:** the old `dendrite-helms/` folder (and each Phase folder's embedded copy of it) was left untouched — no git commands were run against it or anywhere else in the project this session.

---

## 38. Phase 4 Bug Fixes (Found Auditing Against Section 34's Spec)

Auditing the assembled tree against every claimed Phase 4 behavior turned up two real bugs (both fixed, with regression tests added to `tests/`):

- **Sheet reload crash.** `main_window._load_sheet_items()` looked up each placement's pins via `pl.component_id`, but `PlacementData` never defined that field and `get_placements_for_sheet()` never selected it — silenced with a `# type: ignore` rather than fixed. This meant reopening (or simply re-loading) any sheet that had a saved placement raised `AttributeError`, breaking placement persistence across sessions entirely. Fixed by adding `component_id` to `PlacementData` and the join in `instance_queries.get_placements_for_sheet()`.
- **Device Tree "Unassigned" bucket.** `add_instance_to_tree()` (used for every newly placed component) fell back to adding a bare top-level row when an instance had no section/harness, instead of nesting it under the "⚠ Unassigned" root — because that root was only ever created during a full `reload()` and had no stable way to be found/created on the fly. Fixed by tagging the Unassigned root with a searchable role and finding-or-creating it in `add_instance_to_tree()`.

**Known gaps, not fixed (flagged for later):** there is no per-placement delete action anywhere in the UI (only whole-instance delete), so the documented `orphaned` instance state can never actually be reached in practice; and an instance assigned to both a vehicle section and a harness is listed twice in the Device Tree (once under each), since `get_instances_for_section()` and `get_instances_for_harness()` are independent, unfiltered queries.

---

## 39. Wire-Extend Merge Fix

### Problem
Drawing a new wire starting from an already-drawn wire's endpoint created a second, disconnected `wire_segments` row instead of extending the first one — even though visually the two touched. The snap-to-wire-endpoint machinery (`_SNAP_RADIUS_MM` in `wire_tool.py`, `find_snap_point()` in `net_queries.py`) existed but was never actually wired into the draw-finish path; `main_window._on_wire_drawn()` just called `create_wire_segment()` unconditionally for every completed stroke.

### Solution
Added `extend_or_create_wire_segment(sheet_id, new_points, snap_radius)` to `app/database/net_queries.py`: checks whether either end of the new polyline lands within `snap_radius` of an existing segment's start/end point, and if so merges the new points into that segment (`UPDATE`) instead of inserting a new row. Handles three cases:
- Extending from an existing segment's end → append.
- Extending from an existing segment's start → prepend (reversed).
- The new stroke's two ends land on two *different* existing segments → bridges all three into one, deleting the redundant segment.

`main_window._on_wire_drawn()` now calls this instead of `create_wire_segment()` directly, and reconciles the canvas (`WireItem.update_points()` on the surviving segment, removing any bridged-away `WireItem`).

### Tests
`tests/test_wire_extend.py` — extend-from-end, extend-from-start, bridge-two-into-one, and a control case confirming genuinely unrelated wires are still left separate.

---

## 40. Phase 5 — Wire Types and Terminal System (In Progress)

Phase 5 has no prior detailed write-up in this log (only the one-line roadmap bullet in section 28 and the `wire_enforcement`/`ambient_temp_c` defaults already seeded in `project_settings`). The schema had anticipated it — `terminal_groups`/`terminal_group_entries`/`terminal_group_seals` and a `wire_connections` table already existed from Phase 1–2 — but `wire_connections` had zero queries or UI touching it (confirmed dead), and nothing linked a connector's cavities to a Terminal Group.

### New Files
```
app/
├── utils/
│   └── wire_calc.py              ← NEW — ampacity table + IEC-60364-style temperature
│                                    derating + round-trip DC voltage-drop formula.
│                                    No standard ampacity/derating formula was specified
│                                    anywhere in this log; this is a documented reference
│                                    table/formula, swappable per project standard.
└── database/
    └── wire_type_queries.py      ← NEW — wire_connections CRUD, automatic terminal
                                     assignment (matches a wire's cross-section against
                                     the connected pin's Terminal Group entries),
                                     manual override with logging (terminal_assignment_log),
                                     re-evaluation on wire-type change, and Off/Warn/Strict
                                     enforcement (missing-group / out-of-range / over-capacity
                                     violations; Strict blocks, Warn/Off don't).
```

### Schema Patches
- `pins.terminal_group_id` — links a cavity to a Terminal Group (nullable; assignment is per-pin, so a single cavity, a contiguous range, or any non-contiguous selection all work identically from the UI's point of view).
- `wire_connections` — added `expected_current_a` (design load), and replaced the old ambiguous single `terminal_override`/`assignment_source` pair with **per-end** `from_terminal_id`/`from_terminal_source` and `to_terminal_id`/`to_terminal_source` (`'auto'|'manual'|'none'`), since the two ends of a wire connection can resolve to different terminals.
- New `terminal_assignment_log` table — records every manual override and reversion (old terminal, new terminal, source, note, timestamp).
- `app/models/component.py` — `ComponentPin.terminal_group_id`.
- `app/models/net.py` — new `WireConnectionData` dataclass mirroring `wire_connections`.

### Status
Backend/query layer is complete and tested (`tests/test_wire_type_assignment.py`, `tests/test_wire_calc.py`) — cavity→group assignment, auto terminal pick, manual override + log, re-evaluation on wire-type change, and Off/Warn/Strict enforcement against both terminal-range and derated current capacity all work end-to-end at the data layer.

**Not yet built (open work):** the UI layer — a Terminal Group column/assignment control in the Pin Table dialog, a "Set Wire Type" dialog for a selected net/wire (wire type picker, expected-current field, manual terminal override control), and Net List panel columns surfacing the resolved wire type/terminal/violations. Also open: an actual "connect this net to these two pins" UI — `wire_connections` is populated at the query layer today without a geometric pin-snap on the canvas; that link is currently made by the caller (e.g. a test or future dialog) picking pins explicitly, not by clicking wire endpoints onto placed component pins.

---

## 41. Sample Component Library Seeding

`scripts/seed_sample_components.py` fills a project's Database Editor library with 3 sample components of every component type/sub-type the UI currently supports for placement/editing (`PHASE_2_TYPES`: device, connector, wire, splice, and the 5 terminal sub-types — 9 types × 3 = 27 components), plus 2 Terminal Groups ("Signal Ferrules 0.35-1.5mm²", "Power Terminals 1.5-6.0mm²") with entries wired to the seeded ferrule/power terminal components. The DT04-2P connector's cavities are pre-assigned to the signal group so Phase 5's automatic terminal assignment can be tried immediately after drawing a wire, without a Pin Table detour.

Distinct from the "Component Seed Library and Import/Export System" in section 35 (`seeds/components.json`, `scripts/seed_db.py`, `app/utils/seed_importer.py`) — those files were never actually found in any Phase folder or on disk despite being documented there, so this is a standalone script against the existing `component_queries`/`instance_queries` API rather than a restoration of that JSON-driven system.

Run via `python scripts/seed_sample_components.py sample_project.dhelms` (creates the project and a default sheet if the file doesn't already exist).

---

## 42. Connector and Device Symbol Rendering Overhaul

### Device symbols (and every other box-rendered type)
Two bugs/gaps in `app/canvas/items/placement_item.py`:
- **Illegible text.** Designation/name labels were sized with `font.setPointSizeF(3.0 * 2.835)` — converting a "3mm" intent into points via the *screen's logical DPI*, which has nothing to do with the canvas's mm coordinate space (everything else — rects, lines — is drawn directly in mm and left to the view's own zoom transform to scale). Fixed by switching to `font.setPixelSize()`, which is DPI-independent and scales with the view transform exactly like every other primitive already drawn in this file.
- **No resize.** Added a drag handle in the selected item's bottom-right corner. Resizing persists per-placement (not per-component-symbol, so resizing one instance doesn't affect other placements of the same component) via two new nullable columns, `placements.width_override_mm` / `height_override_mm`, and `instance_queries.update_placement_size()`.

### Connector symbols
Replaced the generic box-with-two-pin-squares fallback with individual pin-stub line symbols, in two iterations based on live feedback:
1. First pass: pins split first-half-left / second-half-right, radiating from a central spine (mirroring the old box's pin-square layout).
2. Revised per feedback to: **one column**, all stubs parallel (same direction/length), stacked top-to-bottom in pin order (cavity 1 first), each cavity labeled with its pin number next to its stub.

Each stub still ends in an **open half-circle** for a female cavity, or a **short solid thickened bar** for a male cavity (`ComponentPin.gender`, falling back to the connector component's own `gender` attribute when a pin is `unspecified`). Verified by offscreen rendering to PNG and visual inspection (not just unit tests) — geometry/gender-resolution logic is covered by `tests/test_placement_item_render.py`.

---

## 43. Dock Layout Sizing Fix

### Problem
Opening a project — and, separately, opening or adding *any* sheet afterward — caused the Sheets/Device Tree and Properties docks to expand to claim most of the window width, squeezing the sheet canvas into a sliver. Root cause: `QMainWindow` derives its dock/central splitter proportions from each widget's size hint at first layout; before a project is open the central widget is a small welcome label, so the docks (which have no reason to stay small against such a tiny central widget) claim generous space. That proportion doesn't self-correct later — and worse, `_open_sheet()` builds a brand-new `SheetCanvas` and swaps it in via `setCentralWidget()` on *every* sheet open (not just the first), which lets Qt re-derive the same lopsided split again each time.

### Solution
`MainWindow._ensure_sane_dock_sizes()`, called at the end of every `_open_sheet()`, forces the left/right docks to a modest width (≤280px, or 18% of window width, whichever is smaller) via `resizeDocks()`, applied through `QTimer.singleShot(0, ...)` so it runs after Qt's own layout pass for the new central widget. It reapplies unconditionally on every sheet open/switch/add — a deliberate tradeoff, since a "once per session" guard was tried first and didn't fix the "also happens when adding a new sheet" recurrence. The tradeoff: a dock the user manually widens mid-session will snap back to the default width the next time they switch or add a sheet.

Verified headlessly by measuring actual widget widths (not just trusting the code): canvas stayed dominant (~1030px of a 1600px window) with both side docks at a consistent 280px, both immediately after opening a project and after subsequently adding a second sheet.

---

## 44. Known Gaps Closed — Assignment Exclusivity, Placement Delete, Seed Library

Closes the three gaps flagged in sections 38 and 41.

### Section XOR harness
**Rule:** an instance belongs to a vehicle section **or** a harness, never both. For example, a connector terminating a harness is part of that harness and cannot also sit in a vehicle section. This also fixes the "listed twice in the Device Tree" gap from section 38, which was a symptom of allowing both.

Enforced at three levels:
- **Database:** `BEFORE INSERT` / `BEFORE UPDATE` triggers on `component_instances` abort any write that sets both `section_id` and `harness_id`. Triggers rather than a table `CHECK`, because `CREATE TABLE IF NOT EXISTS` never alters existing project files, while `CREATE TRIGGER IF NOT EXISTS` is applied on every open. Before the triggers are created, a one-line `UPDATE` normalises legacy rows that had both set, **keeping the harness** (the more specific assignment).
- **Query layer:** `create_instance()` / `update_instance()` raise `ValueError` first, so the UI gets a clean Python error instead of a SQLite abort.
- **UI:** the separate "Vehicle section" and "Harness" combos in the Instance dialog and Properties panel are replaced by a single **"Assigned to"** combo (sections and harnesses as separated groups), so "both" can't be chosen at all. The shared helpers are `populate_assignment_combo()` / `assignment_from_combo()` in `instance_dialog.py`.

### Per-placement delete and the orphaned state
- **Delete / Backspace** in Select mode (or **Edit → Delete Selected Placements**) removes the selected placements from the sheet. The master instance stays. If that was its last placement anywhere, it becomes `orphaned` and shows orange in the Device Tree. The Edit menu item shows "Del" only as a hint: the scene handles the key itself, so a real shortcut can't steal Backspace from text fields.
- **Sheet delete** also orphans correctly now. Before, the `ON DELETE CASCADE` dropped the placements but left the instances `normal`. `instance_queries.orphan_unplaced_instances()` runs after both kinds of deletion.
- **Recovery:** Device Tree right-click → **Place on current sheet** drops a new placement of the *existing* instance (no Instance dialog, no new designation). `create_placement()` now promotes both `unplaced` and `orphaned` to `normal`. A re-placement is marked main only if the instance has no main placement left.

### Seed library rebuilt (section 35)
The files documented in section 35 were never recovered, so they were rebuilt from that spec:
- `seeds/components.json` — the 18 components, 4 vehicle sections and 3 harnesses listed in section 35. Names follow **section 36's conventions**, as that section asked: devices `ECU-GENERIC` / `FUSE-10A-STD` / `RLY-SPDT-12V`; connectors named by part number (Option A), except the two TE MCP parts, which are `TE-MCP-2P` / `TE-MCP-6P`; wires `WIRE-1.5mm²-RD`; ferrules `TERM-FE-0.5mm²-WH` with Phoenix `AI 0,5-8 WH` part numbers; splice `SPLICE-0.5to2.5mm²-IS`. Colours use ISO 6722 two-letter codes. Attribute keys match the current app (`num_cavities`, `gender: male|female`), not section 35's older example (`cavities`, `"plug"`). **TE-MCP-2P has a blank part number** — it had no verified one.
- `app/utils/seed_importer.py` — `import_seed_file()` / `export_to_seed_file()` as specified. Skip-on-name-match (idempotent). The whole file is validated before anything is written, so a malformed file imports nothing. Symbol `pin_coverage` is stored by pin *number* in the file, because pin ids are project-local. Export refuses `<project>.json`, since that is the project's save snapshot and would be overwritten on the next save.
- `scripts/seed_db.py` — `import` / `export` / `create` CLI as specified in section 35.
- Database Editor → **Library → Import Library… / Export Library…**. Importing also refreshes the main window's Device Tree, so new sections and harnesses appear.

Not in the seed format: terminal groups and pin→terminal-group links. `scripts/seed_sample_components.py` (section 41) remains the way to get those for Phase 5 testing. The two seeders use different component names, so running both on one project gives two parallel libraries.

### Tests
`tests/test_instance_assignment.py` covers query and trigger rejection, legacy normalisation on open, the Device Tree listing each instance once, the combo round trip, placement delete → orphaned, re-place → normal, and sheet delete → orphaned. `tests/test_seed_importer.py` covers the default import, idempotent re-import, a full export → re-import round trip, malformed-file rejection, the CLI end to end, and the snapshot-path guard. Suite: 55 passing. The delete / re-place / sheet-delete flow and the Library menu were also driven headlessly through the real `MainWindow` / `DatabaseEditorWindow`.

## 45. Schema Versioning and Migrations

**Problem:** `_apply_schema()` only ran `CREATE TABLE IF NOT EXISTS`, which never changes a table that already exists. Columns added to existing tables after a project file was created never reached that file. Every Phase 1–4 test project, and `tests/TestByHuman*.dhelms`, was missing some of `placements.mirror_y` / `width_override_mm` / `height_override_mm`, `pins.terminal_group_id` and the Phase 5 `wire_connections` columns. Five of them still had the pre-Phase-5 `terminal_override` / `assignment_source` pair. Opening a Phase 4 file and loading a sheet crashed with `no such column: p.mirror_y`. Only `sample_project.dhelms` was current.

**Design** (`app/database/migrations.py`):
- **Version store:** the schema version lives in SQLite's `PRAGMA user_version`, mirrored into `project_info.schema_version` for display. `user_version = 0` means the file predates versioning and is treated as version 1. Current version: **2**.
- **On open:** `DatabaseManager.open()` runs `migrations.migrate()` **before** the schema script, so that later schema-script statements (indexes, triggers) can rely on migrated columns. A brand-new file skips migration and is stamped with the current version.
- **One transaction:** all pending steps run in one transaction with foreign keys off. A `PRAGMA foreign_key_check` then aborts the migration only if it created new broken references, so dangling references already in a file don't block opening it. On any failure everything rolls back, the connection is closed and the file is unchanged.
- **Backup:** before changing a file, a copy is written next to it as `<name>.dhelms.v<old>.bak`, using the SQLite backup API so WAL content is included. This happens once per upgrade.
- **Newer files:** a file with a version higher than the app supports is refused with `SchemaVersionError`. The open dialog shows the message.
- **Migration 2:** adds the Phase 4–5 columns with `ADD COLUMN`, skipping any a file already has. This matters because legacy files have different subsets. It rebuilds `wire_connections` to drop the old override columns, which SQLite can't drop directly because they are foreign keys. The new table is created under a temporary name and renamed last. Renaming the *old* table instead would repoint the foreign keys in `wire_segments`, `loom_members` and `terminal_assignment_log` at it, since SQLite 3.26 and later rewrites them on rename. A legacy `terminal_override` becomes a `manual` override on the **from** end, because the old schema did not record which end it applied to. None of the existing files had one set.
- **Column order:** migrated `placements` tables have the new columns appended at the end rather than after `mirror_x`. All queries read columns by name, so this has no effect.

**Adding a future migration:** change the table in `schema.py` (what new files get), write `_migrate_to_N` to bring an N-1 file to the same shape, register it in `MIGRATIONS`, and bump `SCHEMA_VERSION`. Phases 6–8 will need this.

**Tests:** `tests/test_migrations.py` covers:
- a new file being stamped with the current version;
- a synthetic Phase 1–3 file with data gaining every column and keeping its placements, wire endpoints and wire type, with the legacy override mapped;
- child-table foreign keys still pointing at `wire_connections`, with cascades working;
- the backup written once;
- a partially migrated file;
- a newer file being refused;
- a failed migration rolling back to the untouched original;
- the three real `TestByHuman*.dhelms` files opening, from copies.

Suite: 66 passing. A migrated copy of `Phase 4/testProject/testProjectV04.dhelms` was also opened in the real `MainWindow` headlessly and all three sheets loaded. With migration disabled, the same file reproduces the `no such column` crash.

## 46. Wire Ends Attached to Component Pins

Closes the Phase 3 "snap to pin" item and the Phase 5 gap from section 40: before this, `wire_connections` was only filled in when code passed pins in explicitly. Drawn wires never knew which pins they touched.

**Drawing:**
- **Snapping:** the wire tool snaps a point onto a component pin within `PIN_SNAP_RADIUS_MM` (2 mm), and otherwise to the grid. Pin snap must win, because box-symbol pins usually sit off the grid. A green circle marks the pin the cursor will snap to.
- **Finishing:** clicking a pin while drawing ends the wire there. The tool stays in wire mode for the next wire; Escape leaves it. Double-click still finishes anywhere, as before.

**What "attached" means:**
- A wire end is attached to a pin when it lies on the pin's scene position (0.01 mm tolerance), taking the placement's rotation and mirroring into account (`SheetScene.pin_hits()` / `find_pin()`).
- The attachment is stored on the wire's `wire_connection`: **from** is the polyline's first point and **to** its last.
- `wire_type_queries.link_segment_to_pins()` keeps the connection in step with the geometry:
  - **Creation:** the first time an end lands on a pin, it creates the connection on a new auto-named net (`Net1`, `Net2`, …, per sheet) and links the segment. A wire touching no pin gets no connection.
  - **Reversed polyline:** if a merge reverses the polyline, the from/to ends swap along with their terminal data.
  - **Manual override:** an override on an end that moves to a *different* pin no longer applies. It is cleared and logged in `terminal_assignment_log`.
  - **Terminals:** they are then re-assigned automatically from the pins' Terminal Groups.

**Keeping wires attached** (`app/canvas/wire_links.py`):
- **Follows the component:** moving, rotating, mirroring or resizing a placement drags each attached wire end to the pin's new position (`follow_pins`). The polyline is rerouted by `utils/wire_geometry.move_end()` so every leg stays horizontal or vertical: the last corner slides along the leg before it, and a single straight wire becomes a Z. This is a rubber band, not a router, so after a rotation a wire can end up running across the symbol's own spine until it is redrawn. Wires update when the mouse is released, not live during the drag.
- **Re-checks every wire:** after the move, all wires are checked again (`sync_wire_links`), so a pin dropped exactly onto a loose wire end picks it up.
- **Placement deleted:** the wire stays and its end on that placement comes loose (pin and instance set to NULL). The connection keeps its wire type and current.

**Wire merging** (`extend_or_create_wire_segment`):
- **Pin ends never merge:** a wire end on a pin terminates the wire there. A second wire drawn from a pin that already has one stays a separate wire with its own connection (two wires crimped in one cavity). Before this, it was merged into the first wire.
- **Bug fix, adopted connection:** when a stroke bridged two wires and only the second had a connection, the merged wire showed that connection in memory but never saved it, leaving it orphaned. It is now saved.
- **Merged-away wires:** a wire merged into another loses its connection, unless another segment still uses it.

**Also fixed:** dragging a multi-selection moved every selected placement, but only the one under the mouse saved its position. The others now save too.

**Not done yet:** wire delete (the Delete key is still placements only), live rubber-banding during the drag, and net names from net labels. Wires get auto nets, and a label at a wire end does not rename the net yet. Connections are not created when an older file is opened: wires drawn before this change are linked the next time they or a component they touch is edited.

**Tests:** `tests/test_wire_pin_links.py` (17) covers:
- `move_end`/`simplify` geometry;
- snapping and finishing on a pin through the real wire tool;
- the connection created for pin-to-pin, pin-to-free and no-pin wires;
- a second wire on the same pin;
- following a move, a rotation and a mirror;
- a multi-selection move being saved;
- placement delete freeing the end;
- a moved end clearing a manual override with a log entry;
- reversed ends keeping their terminal data;
- the bridging-merge fix.

The multi-select and bridging tests were checked to fail with their fixes removed. Suite: 83 passing. Also driven with real mouse events through `MainWindow` headlessly (click near pin, corner, click near pin, then drag and press R), with renders checked by eye.

## 47. Phase 5 UI Complete, and Gaps Closed Alongside

### Decision: harnesses do not belong to vehicle sections
A harness typically runs through several vehicle sections, so linking it to one section makes no sense. There is deliberately no harness→section link. Removed the dead `HarnessData.vehicle_section_id` field, which was never stored, and the Device Tree's "New Harness under this section…" action, which only opened the normal New Harness dialog. *Instances* still belong to a section **or** a harness (section 44).

### Pin Table: Terminal Group column, and pin ids that survive a save
- **Bug fixed:** the dialog saved through `replace_pins()`, which deleted every pin of the component and inserted new ones. Every save gave all pins new ids. That detached every wire on those pins, erased the pins' Terminal Groups and x/y offsets, and broke symbol slot `pin_coverage`, which is stored as pin ids. It is replaced by `component_queries.save_pins()`, which updates existing pins in place, inserts new ones and deletes only the removed ones, in one transaction. The dialog keeps each row's pin id.
- **New:** a **Terminal Group** column (a combo per row), plus "Terminal Group for selected pins → Apply" for assigning one cavity, a range or any selection at once.
- **Removing wired pins:** the dialog warns how many wires are connected before removing pins (`count_wire_connections_on_pins`). Those wires stay on their sheets, unattached.
- **Duplicate pin numbers** are rejected on save.
- **Open sheet refreshed:** after a save, the Database Editor asks the main window to rebuild the open sheet (`refresh_current_sheet()`), and attached wire ends follow pins that moved.

### Wire Properties dialog (`wire_properties_dialog.py`)
- **Opening it:** double-click a wire, right-click a wire → Wire Properties…, Edit → Wire Properties…, or double-click a wire in the Net List.
- **Shows:** the wire's net and its from/to ends (`X1 : 2 (name)`).
- **Sets:**
  - the wire type, from components of type `wire`, showing cross-section;
  - the expected current, where 0 means not set;
  - the terminal for each end: **Automatic**, with the combo showing what it currently resolves to (`Automatic → TERM-FE-1.5mm²-BK` or `→ no match`), or any `terminal` component as a manual override.
- **Live violations:** they update as values change. **Warn** mode shows them; **Strict** disables OK until they are fixed; **Off** has no effect.
- **Backend:** `wire_type_queries.preview_wire_properties()` / `apply_wire_properties()`. Setting or clearing a manual override is logged in `terminal_assignment_log`.
- **Wires touching no pin** can get properties too: `ensure_segment_connection()` creates their connection on save, not on open, so cancelling leaves nothing behind.

### Net List (Project Navigator → Nets)
- **Layout:** now a tree, with each net and its wires underneath. Columns: from/to (`X1:1`), wire type, from/to terminal (marked "(manual)" for overrides), current, and issues.
- **Issues:** the net row counts wires with issues; the full messages are in the tooltip.
- **Data:** `wire_type_queries.get_net_wire_list()`.
- **Updates:** the panel reloads whenever wires or nets change while the navigator is open.
- **Correction to section 46's plan:** the panel was always in the Project Navigator, not unused.

### Deleting wires, net labels and sheet ports
- **Delete key:** Delete / Backspace (and Edit → **Delete Selected**) now remove *everything* selected: placements as before, plus wires, net labels and sheet ports. Right-click a wire → Delete Wire also works.
- **Wire delete:** `net_queries.delete_wire()` deletes the segment and its connection, unless another segment still uses it.

### Nets: shared pins and net labels
`net_queries.recompute_sheet_nets()` runs after every wire / pin / label change (`sync_wire_links`):
- **What joins wires into one net:** wires are on one net when they **share a pin** (several wires in one cavity) or carry **net labels with the same name**.
- **Naming:**
  - a net with labels takes the label's name;
  - one carrying *different* label names uses the first alphabetically and shows a status-bar warning;
  - a net without labels keeps an existing auto name (`Net1`, …), so names stay stable;
  - nets left with no wires and no labels are deleted.
- **A label is on a wire** when its anchor point lies on the wire's path. Placing or dropping a label within 2 mm of a wire snaps it onto the wire; otherwise it snaps to the grid. Renaming, moving or deleting a label updates the net immediately.
- **Not covered:** sheet ports, which join nets *across* sheets, and T-junctions (a wire ending in the middle of another).

### Smaller fixes
- **Positions not saved:** moving a net label or a sheet port updated it on screen but never saved the new position. Both are now saved (`move_finished` signals, like placements).
- **Rename handler:** `_on_label_renamed` now also updates the label item on the canvas, not only the database.
- **DRC:** Sheet → Run DRC and the navigator's Warnings tab now include wire violations (rule `WIRE`). They are warnings in Warn mode, errors in Strict, and skipped when enforcement is Off.

### Tests
`tests/test_phase5_ui.py` (18) covers:
- `save_pins` keeping ids, offsets and wire links;
- bulk Terminal Group assignment through the real Pin Table dialog;
- duplicate pin number rejection;
- the removal warning;
- the Wire Properties dialog setting type, current and terminals, auto preview text, override logging and clearing;
- a wire with no connection;
- Strict mode blocking;
- a real double-click on a wire opening the dialog;
- the Delete key on a wire, label and port together;
- shared-pin nets;
- labels naming, joining, conflicting, renamed, moved off and back on;
- the port move being saved;
- the Net List content and double-click;
- DRC per enforcement mode.

Breaking `save_pins` id preservation or label detection on purpose fails 6 of these. Suite: 101 passing. The Pin Table, Wire Properties and Net List were also rendered with the seed library and checked by eye.

**Phase 5 milestone ("automatic terminal assignment") can now be tested by hand end to end:**
1. Database Editor → Pin Table: give a connector's cavities a Terminal Group.
2. Place it and draw wires onto its pins.
3. Double-click a wire, pick a wire type, and see the terminal resolve.
4. Check Project Navigator → Nets.

## 48. Phase 5 Demo Project, and Canvas Text Fixes

**Demo project for hand-testing:** `Phase 5/testProject/Phase5Demo.dhelms`, built by `scripts/build_demo_project.py [output.dhelms]`. Rerunning the script overwrites the file. It is built through the app's own code paths (seed importer, queries, and a headless `MainWindow` receiving `wire_drawn`), so it behaves exactly like UI-made data.
- **Library:**
  - the seed library;
  - two demo DT size-16 contact terminals, whose part numbers are deliberately blank because none are verified;
  - Terminal Groups `DT-SZ16-CONTACTS` (on DT04-2P/DT04-4P/DT06-2S) and `FERRULES-STD` (on the ECU, fuse and relay). DTM04-8PA and the TE MCP connectors have none on purpose.
- **Sheet "Power & Signals":**
  - a clean wire (X1:1→X2:1, net IGN_FEED by label);
  - a second wire on X1:1, sharing its net;
  - an overloaded wire (X1:2→X2:2, 0.5 mm² at 15 A);
  - a wire ending on a pin with no Terminal Group (A1:4→X3:1);
  - a manual terminal override (K1:87→F1:1);
  - an untyped wire (A1:2→K1:86);
  - a loose end labelled BATT_+;
  - two separate wires joined into net GND by labels;
  - a wire touching no pin;
  - sheet port TO_LIGHTS.
- **Sheet "Lighting":** the matching port and three unwired connectors (X4–X6) to draw on.
- **Enforcement:** Warn.

**Bugs found while building it:**
- **Sheet ports loaded as net labels:** they share the `net_labels` table (prefix `PORT:`), and `get_net_labels_for_sheet()` returned them too. Every port therefore also appeared as a green "PORT:out:…" label. It could rename a wire's net if it sat on one, and deleting it deleted the port. Now filtered out.
- **Label and port text far too large:** both used `setPointSizeF()`, the DPI-dependent sizing section 42 already fixed for component symbols. Both now use `setPixelSize()` (pixel = scene mm). Box widths are measured with `QFontMetricsF` instead of estimated. Port text now sits beside the arrow instead of being squeezed inside it.
- **Mirrored placements drew their text backwards** (designation, part name, pin numbers). `PlacementItem._draw_text()` flips text back within its own rectangle. Rotation still turns text with the symbol, so at 180° it reads upside down.

Suite: 103 passing, including a test that runs the demo script end to end.

## 49. Hand-Testing Feedback, Round 1

- **Connector click area far too wide.** A connector's hit area was its bounding rect, which reserves a 34 mm label band. Clicking empty canvas up to about 14 mm either side grabbed the connector. `PlacementItem.shape()` now returns the stub column plus the *measured* designation and part-name text, so clicks, hover and rubber-band selection use that. The bounding rect is unchanged, since it is only for repainting.
- **Double-clicking a net label lying across a wire opened Wire Properties.** The scene took *any* wire under the cursor. `SheetScene._wire_at()` now only returns a wire when it is the topmost item, so the label gets its own rename. This applies to the right-click menu too.
- **Net name editable in Wire Properties.**
  - **New column:** `nets.name_source` (`auto` / `label` / `user`), added by **migration 3** (schema version 3). For existing files, nets named like a label on their sheet become `label`, other non-`NetN` names become `user`, and the rest stay `auto`.
  - **Re-derivation** (`recompute_sheet_nets`): labels still decide a net's name. A net without labels keeps an existing `user` name first, then an `auto` one. A `label` name is dropped once its labels are gone.
  - **`net_queries.rename_net()`:**
    - sets a `user` name;
    - renames the net's labels on the sheet when it has any, since they would otherwise override the new name, and the canvas labels update with them;
    - refuses a name that another net with wires on the same sheet already has (joining nets is done with same-named labels);
    - refuses an empty name or a `PORT:` prefix.
  - A blank Net field leaves the name unchanged.

Tests: 7 new (click area, label double-click over a wire, the rename sticking through a component move and a shared-pin join, labels renamed with the net, a clashing name refused, a blank name ignored, migration 3). Breaking the click area or the topmost-item check on purpose fails those tests. Suite: 110 passing.

## 50. Wire Types Placed on Wires; Labels Show Net Name and Wire Type

**Request:** wire types are applied to drawn wires the way net labels are placed, not dropped on the sheet as a component the way the ECU is. Labels show the net name *and* the wire type.

- **Wire Type tool** (Draw → Wire Type…, key **T**): pick a wire type (components of type `wire`; the last choice is remembered), then click wires. A click within 2 mm of a wire snaps onto it. Each click sets that wire's type (`set_wire_type`, so terminals re-resolve). The tool stays active for more wires, and Escape ends it.
  - **Warn mode:** the status bar lists any violations the type causes.
  - **Strict mode:** a type that would cause violations is not applied, and the status bar says why.
- **"Place on Sheet" for a wire component** in the Database Editor now starts the Wire Type tool with that type, instead of creating an instance and placement like a device (`MainWindow.start_place_component`).
- **Labels are two lines:** the net name, and under it the type of the wire the label's anchor lies on, in wire blue. It is one line while the wire has no type or the label is not on a wire. `wire_links.refresh_label_displays()` updates them on sheet load and after every wire, label, pin or properties change.
- **Labels that show without naming:** a wire clicked with the Wire Type tool that has no label yet gets one at the click point, saved with an **empty net name**.
  - **Display:** such a label shows its wire's *current* net name, in italics, and does not name the net. Placing a type therefore never fixes an automatic name such as `Net3`, which would later clash when nets join through shared pins.
  - **Renaming:** after a rename in Wire Properties the label shows the new name. Double-clicking the label and entering a name turns it into an ordinary naming label.
  - **Database:** empty-name labels never create a net row, and `labels_on_wires()` ignores them when deriving nets.
- **Tool shortcuts made real:** the Draw menu showed W / L / P / I as shortcuts, but nothing handled those keys. In Select mode, `SheetScene.keyPressEvent` now handles W (wire), L (net label), P (sheet port), T (wire type) and I (place component, which opens the Database Editor). Escape now also leaves Net Label, Sheet Port and Wire Type modes, which it did not before.
- **Demo project:** `scripts/build_demo_project.py` now also uses the Wire Type tool on three typed wires, so the demo shows both label kinds.

Tests: 6 new (tool keys and Escape; the tool applying a type, adding one label, replacing the type without a second label, and ignoring empty-canvas clicks; a showing-only label following a net rename, then naming the net once renamed; a naming label showing and dropping the wire type as it moves on and off the wire; Strict refusing; placing a wire component starting the tool without creating an instance). Suite: 116 passing. The demo was rendered and checked by eye.

## 51. Wires in the Device Tree, by Harness

**Request:** a wire given a type appears in the Device Tree, either in a harness or as not part of any harness. A wire connected to a connector that belongs to a harness belongs to that harness.

- **Schema (migration 4, schema version 4):** `wire_connections.harness_id` and `harness_source` (`auto` / `manual`).
- **Rule** (`wire_type_queries.auto_harness` / `effective_harness`):
  - A wire is in the harness of the *component instances at its ends* that have one. In practice these are connectors and splices, since devices sit in vehicle sections.
  - One harness found → that harness. None → not in a harness.
  - **Two different harnesses → not in a harness, flagged.** The engineer chooses; the app does not guess.
  - The harness is worked out when read, not stored, so moving a connector to another harness moves its wires too.
  - `manual` overrides it: a chosen harness, or deliberately none.
  - Deleting a harness sends its manually placed wires back to `auto`.
- **Device Tree:**
  - Wires *with a wire type* are listed under their harness, after its connectors (`〰 net  X1:1 → X2:1  type`).
  - Wires with no harness are listed under a new top-level group, **"Wires not in a harness (n)"**. Those whose ends disagree are shown in orange, with a tooltip naming both harnesses.
  - Double-click opens Wire Properties. Right-click → Harness ▸ Automatic / a harness / Not in a harness.
  - The tree reloads after every wire change.
  - Also fixed: harness groups were always shown collapsed, because they were expanded before being added to the tree.
- **Wire Properties:** a new **Harness** field: "Automatic → Engine Harness" (or "→ none (ends in A and B)"), each harness, or "Not in a harness".
- **Net List:** a new **Harness** column.

**Question, answered in section 52:** a wire between connectors of *different* harnesses is not allowed in any harness. One wire belongs to one harness, and a mated pair is drawn face to face with no wire between the two connectors.

**Differences from the section 27 spec (Wire and Cable Hierarchy):** this is a first, simplified version.
- **Grouping:** wires are listed directly under the harness, after its connectors, not in the spec's Connectors / Splices / Wires / Multi-Core Cables / Cable Assemblies sub-groups.
- **Wire entry:** each shows net, from → to and the wire type name (which carries cross-section and colour), not the spec's wire ID (W001…), cross-section, colour and length. Wires have no IDs yet, and lengths come with the Phase 6 harness sheets.
- **Looms:** not built yet.
- **Later work:** bringing the tree in line with section 27 should come with looms and Phase 6.

Tests: 7 new (joins its connector's harness, untyped wires not listed, no-harness group, different harnesses not guessed, follows a connector moved to another harness, manual choice and harness delete, the Wire Properties field, Device Tree double-click). Suite: 123 passing. The Device Tree was rendered with the demo project and checked by eye.

## 52. Wires Attach at the Back of Connectors; One Wire, One Harness

- **Connector attach point:** the end of a connector stub (female half-circle, male thickened bar) is the *mating face*, where it meets the counterpart connector. Wires were attaching there, and the wire tool's green snap circle showed there. `PinPoint` for connectors is now on the **spine**, at the back of the cavity, where wires are crimped in. The stub, cap and bar are still drawn at the front (the paint code takes the tip from `_STUB_LENGTH_MM`, no longer from the pin point). A mated pair is drawn face to face with no wire between them.
- **Existing files:** `_open_sheet()` now runs `follow_pins` after loading. It moves every attached wire end onto its pin's *current* position, using the stored attachments rather than geometry. Wires saved at the old tip position therefore stay attached instead of coming loose. This also covers pins that moved after a Pin Table edit, so `refresh_current_sheet()` no longer needs its own call.
- **One wire, one harness:** a wire whose connector ends are in two different harnesses is in **no** harness, even if one was chosen for it by hand earlier.
  - **Display:** it is drawn **magenta** on the canvas (`WireItem.set_harness_conflict`, with a tooltip), listed under "Wires not in a harness" in the same colour, and the Harness choice is locked in Wire Properties and the Device Tree menu.
  - **Reporting:** it is listed in the Net List's Issues column and in DRC (rule `HARNESS`, a warning, independent of enforcement mode). It is not a wire *type* violation, so Strict mode does not block applying a wire type to it.
  - **Correcting it:** once the drawing is fixed (both ends in one harness), the wire goes back to its normal colour and harness. An earlier hand choice is kept, not overwritten.
  - **Updates:** colours refresh after wire changes and when a connector's harness changes in the Properties panel.
- **Demo project redrawn:** X1 (DT06-2S, Engine Harness) and X2 (DT04-2P, Body Harness) form a mated pair, with wires leaving each from the back. A deliberately wrong X3 (Body) → X7 (Engine) wire shows the magenta case.

Tests: 3 new (connector pins at the spine, not the mating face; re-attachment on sheet open; cross-harness wire in none, magenta, locked, reported, then cleared when corrected). The demo-script test was updated for the new layout. Suite: 126 passing.

## 53. Connector Mating Snap

- **What it does:** while a connector is dragged (`PlacementItem._snap_to_counterpart`, from `itemChange(ItemPositionChange)` during a mouse drag only), it snaps when its mating faces come within `MATE_SNAP_RADIUS_MM` (3 mm) of another connector's mating faces. The faces are the stub ends: the female half-circle's centre and the male bar's end. When snapped, the male bar ends inside the female half-circle.
- **When it snaps:** only if every condition holds:
  - the pin-number sets are identical (1↔1, 2↔2, …), so a 4-way never latches onto a 2-way;
  - each pair of faces points at the other;
  - the genders are opposite (male/female);
  - the `mating_system` attributes match, when both components have one (seed DT parts: `"DT"`).
- **Selection:** connectors selected and moving together are ignored as targets.
- **Feedback:** the status bar shows "X2 mated with X1" on release.
- **Not stored:** the mating relationship is not saved; it is only geometry. Wires on either connector follow as usual.
- **Library:** `DT06-4S` (the 4-way DT plug that mates with the seed DT04-4P) is added by the test project builder only; it is not in `seeds/components.json` yet. ("DT04-4S" is not a Deutsch part number: DT04 is the pin receptacle, DT06 the socket plug.)
- **Test project:** `scripts/build_mating_test_project.py` → `Phase 5/testProject/MatingTest.dhelms`. It contains three unmated pairs, each with wires from the back: X1 DT04-4P ↔ X2 DT06-4S and X3 DT04-2P ↔ X4 DT06-2S, which should snap, and X5 DT04-4P ↔ X6 DT06-2S, which should not.
- **Known cosmetic issue:** when mated, the two part names under the pair overlap, since each is centred on its own symbol.

Tests: 3 new, driven by real mouse drags (plug snaps onto receptacle and the position is saved; no snap for different pin counts or 6 mm away; no snap between two male connectors). Disabling the snap fails the main test. Suite: 129 passing. The built project was also opened and dragged headlessly, then rendered and checked by eye.

## 54. Phase 6a — Harness Sheets, Segments and Wire Lengths

Phase 6 is split into three increments:
- **6a (this section):** harness sheet bound to a harness, connectors and breakout points, segments, segment lengths, automatic routing, wire lengths. Device/busbar reference endpoints were pulled forward from 6c, because wires from devices could not be routed without them.
- **6b:** splices on segments, sub-segmentation and the splice BOM rule.
- **6c:** jumper loop symbol and the 200 mm default length, and the connector wiring table.

### Decisions (from the user, 2026-10-07)
- **Segment length:** a segment has **no length until the engineer types one**. Segments without a length are drawn differently: dashed amber, labelled "length not set".
- **Sheet scale:** a harness is drawn either on a **1:1 custom-size sheet** (Custom…, or the harness-table formats) or **not to scale on A1, A2, A3 or A4**. This resolves the conflict between §9.2 ("user-defined length") and the DXF section ("harness sheets true 1:1"). Lengths are always typed. On 1:1 sheets the drawing can also be *checked* against them.
- **Scale check:** on 1:1 sheets, segments can optionally be coloured by whether they are drawn to scale. The setting is View → Scale Check, stored per sheet (`sheets.scale_check`).
  - **Colours:** green when the drawn length is within `SCALE_TOLERANCE_MM` (1 mm) of the typed length, red when not. Unset segments stay dashed amber.
  - The tooltip shows the drawn length, and right-click offers "Use Drawn Length (n mm)".
- **One sheet per harness:** each harness sheet shows exactly one harness, chosen (or created) in New Sheet. A harness has at most one harness sheet, enforced by a unique index on `sheets.harness_id`.

### Schema (migration 5, schema version 5)
- `sheets.harness_id`, `sheets.true_scale`, `sheets.scale_check`, and a partial unique index on `harness_id`.
- `harness_segments.label` holds the designator (S1, S2…, per harness). `length_mm` NULL means not set.
- A unique index on `harness_nodes(sheet_id, instance_id)`.
- The Phase 1 `harness_nodes` / `harness_segments` tables are used as they were. Segments are straight lines between nodes; `points_json` is still unused.

### Objects on a harness sheet
- **Connector:** an instance from the logical sheets, drawn as a box with its designation and part name.
  - A connector already in this harness, or in no harness and no vehicle section, can be placed. One in no harness **joins** this harness. One in another harness is refused (one connector, one harness).
  - Removing it from the sheet keeps it in the harness.
- **Device / busbar reference** (`node_type 'device'`): a device or busbar that wires of this harness end on, drawn as a dashed grey box marked "(ref)".
  - It stays in its vehicle section and is not part of the harness or its BOM.
  - It can appear on several harness sheets.
- **Breakout point:** a filled dot, BP1, BP2… per harness. Its label is placed on the diagonal furthest from its segments.
- **Segment:** drawn node to node, labelled "S1  450 mm".
  - **Line weight** grows with the number of wires routed through it (§9.2 "bundle thickness").
  - **Tooltip** lists the routed wires. Selecting a segment shows them in the status bar; this is the "wire routing overlay" from §9.4, as text.

### Tools (harness sheets only)
- **S Segment:** click node to node. Clicking empty canvas creates a breakout point there; clicking the middle of a segment splits it with one. The tool keeps chaining from the last node. The first Escape ends the chain, the second leaves the tool.
- **B Breakout point:** click to place one; on a segment it splits the segment.
- **I (or P) Place Connector / Device Reference:** pick from the harness's connectors not yet on the sheet, plus devices its wires end on, then click to drop. Device Tree → "Place on current sheet" does the same for one instance.
- **Editing lengths:** double-click a segment (or right-click → Set Length…) to type it. Empty means not set. The context menu also has Clear Length and Delete Segment.
- **Moving and deleting:** nodes move with grid snap and their segments follow. Delete removes selected nodes and segments.
- **Split and merge:**
  - Splitting a segment keeps its designator on the first part, gives the second the next one, and leaves both without a length, since only the engineer knows where along the bundle the split is.
  - Deleting a breakout point that joins exactly two segments merges them back into one. Its length is the sum when both are set.
- **Logical tools blocked:** W / L / T, the logical Draw actions and "Place Component" are disabled or refused on harness sheets, because harness sheets never create connections.
- **Ctrl+click** on a connector or reference node highlights its instance in the Device Tree.

### Routing and lengths (`harness_queries.compute_routes`)
- **Which wires:** each wire whose harness is this one (`wtq.effective_harness`).
- **Path:** the wire is routed between the nodes of its two end instances, along the path with the fewest segments, with ties broken by the shorter typed length. A harness should be a tree, so normally there is only one path.
- **Length:** the sum of the path's segment lengths. Breakout points add nothing.
- **Statuses:**
  - `ok`: every segment on the path has a length.
  - `incomplete`: some segments have none; the message names them.
  - `unrouted`: a loose end, an end instance not on the sheet, or no segment path.
  - `jumper`: both ends on one connector; lengths for these come in 6c.
  - `blocked`: Strict enforcement, while any wire of the harness has no wire type (§8.2). The path is still known; only the length is withheld.
- **Where lengths are shown:**
  - Net List: a new **Length** column, with the reason in the tooltip when there is no length.
  - Wire Properties: e.g. "1250 mm (S1 + S2)".
  - Device Tree wire rows.
- **Device Tree indicators** (§7.2): a connector of a harness that has a sheet shows a **green** dot when it is on the harness sheet and a **blue** one when it is not yet.

### DRC on harness sheets (`harness_drc`, rules are warnings)
- `HARNESS_SHEET`: the sheet has no harness. Sheet → Assign Harness… binds sheets made before this change.
- `SEG_LENGTH`: a segment has no length.
- `SEG_LOOP`: a segment closes a loop.
- `HARNESS_CONN`: a connector of the harness that is placed logically is not on the sheet.
- `WIRE_ROUTE`: a wire cannot be routed.

### New files
`app/models/harness.py`, `app/database/harness_queries.py`, `app/canvas/items/harness_items.py`, `app/canvas/harness_editor.py` (one editor per open harness sheet, hooked into `SheetScene.harness_editor`), and `tests/test_harness_sheet.py`.

### Demo
`scripts/build_demo_project.py` now writes **`Phase 6/testProject/Phase6Demo.dhelms`**. The Phase 5 file is left untouched. It adds two harness sheets:
- **Engine Harness** (A3, not to scale): A1 as a reference, BP1, S1 600 mm and S2 350 mm, so the A1 → X1 wires come out at 950 mm. S3 to X7 has no length.
- **Body Harness** (1:1 on the 2 m table, scale check on): S1 is drawn to scale (green), S2 is drawn 800 mm against 1000 mm typed (red). Both X2 → X3 wires come out at 1500 mm.

Both were rendered and checked by eye.

### Open points
- **Readability on 1:1 sheets:** text and symbols keep their true mm size (2–3 mm text). On a 2 m sheet at fit-to-window zoom they are unreadable until zoomed in. A per-sheet text scale for 1:1 sheets may be wanted. Not decided. *(Resolved in section 92: Sheet → Text Size….)*
- **Breakout positions:** segments are straight lines, and breakout points are not placed at a distance along the bundle. That comes with splice offsets in 6b.
- **Still to come:** the section 27 Device Tree layout (Splices group, wire IDs W001…) is unchanged.

**Tests:** `tests/test_harness_sheet.py` (20):
- **Query layer:**
  - designators and unset lengths;
  - sums along the path and wires per segment;
  - unrouted and jumper wires;
  - Strict blocking;
  - split and merge;
  - one connector one harness, and one sheet per harness;
  - segment rules;
  - harness DRC;
  - device references.
- **Through MainWindow, with real mouse clicks and keys:**
  - logical tools blocked and Draw actions switched by sheet type;
  - drawing a chain of segments that creates and snaps a breakout point, then branching from the middle of a segment;
  - double-clicking a segment to type and clear a length;
  - the scale check colours, remembered per sheet, and turning green after a node is moved to scale;
  - placing a connector from the Device Tree and deleting it;
  - component placement refused;
  - Net List and Wire Properties lengths;
  - the New Sheet dialog's harness sizes and harness list;
  - migration 5.

Breaking the length sum, the scale comparison or the logical-key block on purpose each fails tests. Suite: 149 passing. Ruff and Pyright are not installed in the venv, so lint and type-check were not run.

---

## 55. Dark Mode Readability

**Reported (hand-testing, macOS dark mode):** Device Tree text was hard to read on the dark background. The mode indicator (bottom right, e.g. SEGMENT) showed light text on a light badge.

**Cause:** in both places one colour was hard-coded and the other was left to the system theme.
- **Device Tree:** normal instances were forced black, while the tree background follows the theme.
- **Mode badge:** the background was fixed light blue, while the text follows the theme. In dark mode the text is light.
- **Ctrl+click highlight:** the same flaw. A pale yellow background was set while the text followed the theme, so it would show white text on yellow.

**Rule:** set a widget's text and background together, or set neither.

**Fixes:**
- **Device Tree:** normal instances use the theme's text colour. The state colours (grey unplaced, orange orphaned, magenta conflict) are mid-tones and stay.
- **Ctrl+click highlight:** sets a yellow background and black text together, and restores the item's own colour when it moves.
- **Mode badge:** white bold text on dark blue (`#1F5FAF`), readable in both themes.

The fixes were checked by rendering the tree and status bar with a dark palette. One test was added. Suite: 150 passing.

---

## 56. Device Tree ↔ Active Sheet Navigation; Ctrl+Click on Segments

**Request (hand-testing):**
1. On a harness sheet, double-clicking a connector or wire in the Device Tree jumped to the schematic sheet. It should show the item on the **active** sheet.
2. Ctrl/Command+click on a harness segment should highlight, in the Device Tree, the wires passing through it.

**Double-click an instance in the Device Tree** (`MainWindow._show_on_current_sheet`; *replaced by section 85*):
- If the instance is on the open sheet, it is selected and centred there: its node on a harness sheet, or its placement on a logical sheet (the main one if it has several there).
- Only otherwise does it jump to the sheet with its main placement, as before (section 26 "Reverse Navigation").

**Double-click a wire in the Device Tree** (`wire_double_clicked`):
- On the harness sheet of the wire's harness, the segments it runs through are selected and centred. The status bar shows the route and length ("Wire runs through S1 + S2 — 1250 mm") or why it is not routed.
- Anywhere else, it opens the wire's logical sheet and Wire Properties, as before.
- Right-click → Wire Properties… always opens the dialog.

**Ctrl/Command+click on a segment** (`SheetCanvas.ctrl_click_segment`): the Device Tree highlights every wire routed through it, expands their harness and scrolls to them. The status bar gives the count.
- Wires without a wire type are not listed in the Device Tree (section 51), so the status bar says how many of them were left out.
- Qt reports Command as Ctrl on macOS, so one code path serves both platforms.
- `DeviceTreePanel` highlighting now handles several items at once (`highlight_wires`, `_highlight`). This also prepares for section 26's multi-selection.

**Tests:** 3 new:
- instance on the harness sheet, not on it (fallback), and on a logical sheet;
- wire on the harness sheet selects S1 + S2, and on the logical sheet still opens Wire Properties;
- a real Ctrl+click on S1 highlights both wires.

Disabling each of the three behaviours on purpose fails its test. Tree double-clicks are driven through the tree's `itemDoubleClicked` signal, because `QTest.mouseDClick` does not trigger it on item views. Suite: 153 passing.

---

## 57. Left-Drag Panning

**Request:** keep scroll-wheel zoom, and when zoomed in, drag the sheet around with the left mouse button.

**Behaviour** (`SheetCanvas`, Select mode on any sheet type):
- **Panning:** left-dragging on empty canvas pans the view. So does left-dragging on an item that cannot be moved: a wire or a harness segment.
- **The press is still a click until the mouse moves past the system drag distance.** A plain click therefore still clears the selection on empty canvas and selects a wire or segment. *(Section 89: the click is now held back until the release, so a drag no longer clears the selection.)*
- **Movable items:** left-dragging a component, harness node, net label or port still moves it.
- **Drawing tools** (wire, segment, breakout, label, port, place) keep the left button for their clicks. Middle-mouse drag and Space+drag still pan everywhere.
- **Cursor:** a closed hand while panning.
- **No conflict:** there is no rubber-band selection, since the view uses `NoDrag`, so left-drag on empty canvas had no other use.

**Tests:** `tests/test_canvas_pan.py` (4), with real press/move/release on the viewport:
- empty-canvas drag pans exactly by the drag and clears the selection;
- dragging a component moves it, not the view;
- a click on a wire selects it, and a drag starting there pans;
- the wire tool keeps the left button.

Disabling the pan fails 2 of these. Suite: 157 passing.

---

## 58. Segment Length Moves the Drawing (1:1 Sheets), in a Chosen Direction

**Question (hand-testing):** what decides which way a segment grows or shrinks when its length is changed? Can the engineer choose? Adjusting the last segment of a branch must push that branch's connector out, not shift the whole harness the other way.

**Before:** nothing moved. A typed length was only a number. On a 1:1 sheet the scale check then showed the segment red until nodes were dragged by hand.

**Now** (`SegmentLengthDialog`, `harness_queries.segment_sides` / `fit_drawing_to_length`):
- **Where:** on **1:1 sheets** the Segment Length dialog shows the drawn length and asks how to adjust the drawing. The choices are "Move ‹end A›", "Move ‹end B› and the n nodes beyond it", or "Keep the drawing as it is".
- **How the move works:** the chosen end slides along the segment's own direction until the drawn length equals the typed length. **Every node on that end's side** of the harness moves by the same offset: everything that stays connected to it when the segment is cut. The branch keeps its shape, and the other side does not move.
- **Default:** the end with **fewer nodes beyond it**, which is the far end of a branch. The other end is one click away.
- **Loops:** a segment that closes a loop has no clean split, so only its end node moves, and the dialog says so.
- **Not-to-scale sheets (A1–A4):** the dialog only takes the length. Typed lengths never move the drawing there.
- **Unchanged:** empty input still means not set, and right-click → Use Drawn Length still copies the drawing into the length.
- **Positions:** moved nodes are not snapped to the grid, because the drawn length must match exactly on diagonals.

**Tests:** 4 new:
- the sides of a branch segment and of a loop segment;
- the branch end moving by default with the rest fixed;
- choosing the other end moves BP1 and both nodes beyond it while the branch keeps its segment lengths;
- no choice on a not-to-scale sheet, and "keep the drawing" on a 1:1 sheet.

The existing length test now goes through the new dialog. Moving only the end node, or always defaulting to one end, fails these tests. Suite: 161 passing.

---

## 59. Grid Settings

**Question (hand-testing):** is the visible grid the same as the snap grid, and can it be changed? It is not the same: the visible grid is 2 mm with a darker line every 10th, and the snap grid is 0.5 mm. Neither could be changed. Also, the project-level values in `project_settings` (`display_grid_mm`, `snap_grid_mm`, Appendix C) were **ignored**: every sheet fell back to the built-in constants.

**Now:** Sheet → **Grid Settings…** (`GridSettingsDialog`):
- **Project defaults:** visible grid and snap grid, stored in `project_settings`. Every sheet without its own values uses them.
- **This sheet:** "Use the project defaults", or its own visible and snap values, stored in the existing `sheets.display_grid_mm` / `snap_grid_mm` columns. Both are set or both are NULL.
  - **Use case:** e.g. a coarse grid on a 1:1 harness sheet.
  - **Display:** while inheriting, the sheet fields are locked and show the project values.
- **Applied live** to the open sheet. Snapping (wire tool, placement, harness nodes) uses the new snap grid. Pin snap still wins near pins.
- **Logic:** `ProjectModel.project_grid` / `set_project_grid` / `sheet_grid` / `set_sheet_grid`. `_open_sheet` now reads `sheet_grid()`.
- **Fixed:** a sheet name with "&" showed as a shortcut underline in the dialog's group title; it is now escaped.

**Tests:** `tests/test_grid_settings.py` (5):
- the fallback chain, plus input validation;
- an opened sheet using the project defaults;
- the dialog setting the defaults and an override, applied live, then going back to the defaults;
- the wire tool snapping to a 5 mm grid;
- the "&" title.

Suite: 166 passing.

---

## 60. Components Snap to the Grid When Moved

**Reported (hand-testing):** connectors on logical sheets did not snap to the grid and floated between grid lines. Harness sheet nodes did snap.

**Cause:** a placement was snapped once, when placed (`PlaceTool`). Dragging it afterwards moved it freely, because `PlacementItem.itemChange` only applied the connector mating snap. Rotate and flip pivot around the symbol's centre, so they could also leave pins off the grid.

**Fix** (`PlacementItem._grid_offset` / `snap_to_grid`):
- **While dragging,** the item is shifted so that its **first pin** (where wires attach), not its corner, lies on the sheet's snap grid. A symbol with no pins snaps its origin.
  - Only interactive drags snap, i.e. while the scene has a mouse grabber. Several selected items moving together each snap. Loading a sheet and wire-follow updates keep exact positions.
  - The mating snap is applied after the grid and wins when a counterpart is in range.
- **After R / X / Y,** the placement is snapped back onto the grid and the position saved along with the transform.
- **Existing off-grid placements** stay where they are until moved.

**Note:** pins land on the *snap* grid (0.5 mm by default), not on every visible line (2 mm). To have them on the drawn lines, set the snap grid equal to the visible grid in Sheet → Grid Settings… (section 59).

**Tests:** `tests/test_placement_snap.py` (4), with real drags at an odd zoom:
- the first pin lands on the 0.5 mm grid, and the snapped position is saved;
- it follows a 2 mm sheet grid;
- rotating on a 2 mm grid keeps every pin on it (on 0.5 mm a rotated connector happens to stay on the grid, so the test uses 2 mm);
- loading keeps an off-grid position.

Disabling either snap fails its test. Suite: 170 passing.

---

## 61. Device Tree: Further Placements as Children of the Main Instance

**Reported (hand-testing):** X1's main placement (logical sheet) is listed under Engine Harness, but its placement on the harness sheet is not shown under it. The spec (feature spec §7.3) says all subsequent placements, logical or harness, are child instances nested under the main. This had never been built: the tree listed each instance once.

**Now** (`instance_queries.get_child_placements`, `DeviceTreePanel`):
- **The instance row stands for the main placement.** That is the `is_main` one, or the oldest if none is marked; the same rule as `get_placements_for_instance`.
- **Each further placement is a child row** "↳ ‹sheet› (harness sheet)" / "(logical sheet)". This covers nodes on harness sheets (connectors, and device references such as A1 under its section) and extra logical placements of multi-part components.
  - Rows with children are expanded by default.
  - The designation is not repeated in child rows, since narrow panels cut it off.
- **Double-click a child row:** opens that sheet and selects and centres that placement or node (`navigate_to_placement`).
- **Single click** shows the instance in Properties, like the instance row.
- **Ctrl/Cmd+click on a sheet** highlights the child row for that sheet when the clicked placement is a child, and the instance row when it is the main placement (`highlight_instance(instance_id, sheet_id)`).

**Tests:** 3 new:
- the harness child row is listed, its parent is expanded, and double-click opens the node;
- Ctrl+click highlights the child row on the harness sheet and the instance row on the logical sheet;
- a second logical placement is listed and navigable.

Hand-test list items I9–I11 added. Suite: 173 passing.

---

## 62. Project Settings: Wire Type Enforcement and Ambient Temperature

**Gap closed:** Off / Warn / Strict enforcement (sections 40, 47) and the ambient temperature used for current derating were stored in `project_settings`, but nothing in the UI could change them.

**Now:** **File → Project Settings…** (`ProjectSettingsDialog`) sets both. This is the start of the spec's Project Properties dialog (§16).
- **On OK with a change,** the open sheet re-derives what depends on them: wire violations, harness routes and the Strict length block. The Device Tree and Net List reload.
- **Grid defaults** stay in Sheet → Grid Settings… (section 59).
- **Jumper length and splice BOM threshold** will be added with 6b/6c, when they take effect.
- **macOS menu role:** the action uses `MenuRole.NoRole`. Otherwise Qt on macOS would move an action named "…Settings…" into the application menu as Preferences.
- **Layout fix:** the explanation is fixed lines rather than a word-wrapped label. Wrapped labels did not size the dialog and rendered squeezed and overlapping.

**Tests:** 1 new: setting Strict and 60 °C through the dialog, the action staying in the File menu, and no refresh when nothing changed. Hand-test item G6 added. Suite: 174 passing.

---

## 63. Phase 6b — Splices

### Decisions (from the user, 2026-10-08)
- **Dynamic ports** (spec §4.5) on the logical sheet. Each wire drawn onto a splice gets a port of its own. Ports belong to that one splice instance: SP1 and SP2 of the same library splice can have different counts. The library's `max_port_count` is a rating checked by DRC.
- **The harness sheet always matches the logical sheet.** SP1 on a harness sheet is the same instance, so it has exactly the wires connected on the logical sheet. Ports are never created on the harness sheet.
- **Sub-segment lengths are enforced by default,** with a project setting to switch to warn-only.

### Logical side (`splice_queries.py`)
- **Storage:** ports are pins of the splice component that belong to one instance. The new column `pins.instance_id` (migration 6) holds the instance. `wire_connections`, terminals, labels and the Net List therefore treat them like any pin.
  - `get_pins()` (library pins: Pin Table, connectors) excludes them.
  - Main window placements of splices load `get_ports(instance)`.
- **Symbol:** a filled dot. A port is a short stub to one of 8 attach slots, 3 mm around it (`PORT_SLOTS`).
  - Hovering shows the free slots.
  - The designation goes in the corner with the fewest ports, outside the slot ring, so wires leaving a port sideways don't cross it.
  - Splices have no resize handle and snap their dot to the grid.
- **Wire tool:** `SheetScene.find_attach()` snaps within 3.5 mm of a splice dot to its nearest *free* slot. An existing port is used only when all 8 are taken. Free slots count as pin points, so wire ends there never merge.
- **Port lifecycle** (`wire_links.sync_wire_links`):
  - **Creation:** a wire end on a free slot creates the port, numbered with the lowest free number.
  - **Removal:** ports no wire refers to are removed, project-wide, which also covers a deleted splice placement leaving its wires loose.
- **One net:** in `recompute_sheet_nets` all ports of a splice count as one node, so its wires share a net. Different label names on them give the existing "different labels" warning.
- **No terminal checks** on splice ports (`get_connection_violations`).
- **BOM rule** (section 22, `splice_info`):
  - **Total:** the sum of the cross-sections of its wires.
  - **Classes:** strictly greater than the project's `splice_bom_threshold_mm2` is a BOM item, otherwise a consumable. While any wire has no type, it is unknown.
  - **Device Tree:** shows "[2 mm² — Consumable]" etc. Unknown is amber; over its cross-section or port rating is red.
- **DRC** (logical sheet of the main placement):
  - `SPLICE_RATING` (error): over `max_total_cross_section_mm2`.
  - `SPLICE_PORTS` (error): more wires than `max_port_count`.
  - `SPLICE_BOM` (warning): class undeterminable.

### Harness side (`harness_queries.py`)
- **Splice node:** `node_type 'splice'`, the same instance as on the logical sheet. Placing it assigns the splice to the harness (one splice, one harness, like connectors). It is drawn as a diamond on the segment and cannot be dragged.
- **Sub-segmentation:** placing a splice on a segment splits it into two children with `parent_id` set: S1 → S1a + S1b, then S1b → S1b-1 + S1b-2, then S1b-1 → S1b-1a…
  - The split segment stays as their parent and keeps its length.
  - **Only leaves** (`get_leaf_segments`) are drawn, routed through, styled and checked. A wire passing a splice without ending there runs along S1a + S1b, not the hidden S1.
- **Placing** (tool **X**, Draw → Place Splice on Segment, or Device Tree → Place on current sheet):
  - pick a splice of the harness, then click a segment;
  - if the segment has a length, the Splice Position dialog asks for the distance from either end, and the parts get their lengths;
  - otherwise the splice goes where clicked and the parts have no length.
- **Position** (`harness_nodes.position`, migration 6): the splice's fraction along the top-level segment.
  - Splices stay on the line when its end nodes move, live while dragging and saved on release.
  - When every part has a length, positions follow the lengths (`layout_splices`).
  - Fitting the drawing on a 1:1 sheet (section 58) carries them along.
- **Sub-segment lengths** (`set_split_length`, setting `subsegment_lengths`):
  - **Enforce:**
    - Setting a part adjusts its sibling. Inside the sibling, the part next to the change takes it, so further splices keep their absolute position.
    - Setting a split segment's whole length (right-click → "Set Length of S1 (whole)…") keeps its splices' distance from its start.
    - If the parent has no length, the parent gets the sum once both parts are set.
    - Changes are planned first; one that would make any part 0 mm or shorter is refused as a whole.
  - **Warn:** lengths are stored as typed. DRC `SUBSEG_SUM` warns when parts don't add up. This also flags files switched back from warn to enforce until the next edit.
- **Removing a splice** (right-click, or Delete):
  - its two neighbouring parts merge, with the length summed when both are set;
  - the segment's sub-segments are rebuilt around the remaining splices and relabelled;
  - the splice stays in the harness, off the sheet.
- **Rules:**
  - no segments drawn to a splice ("does not branch the harness");
  - no breakout on a split segment's parts;
  - a part cannot be deleted on its own;
  - removing a segment's end node removes the whole split segment with its splices.
- **DRC:** `HARNESS_SPLICE` (a splice of the harness, placed logically, not on its sheet) and `SUBSEG_SUM`.
- **Lengths through splices:** e.g. X10→SP1 = S1a; X11→SP1 = S2 + S1b.

### Project Settings
**Splice BOM threshold** and **Sub-segment lengths (Enforce / Warn)** are added to File → Project Settings….

### Demo
`scripts/build_demo_project.py` now writes **`Phase 6/testProject/Phase6bDemo.dhelms`**. It adds a Lighting Harness: X10 → SP1 → X11 / X12 on the "Lighting" sheet, with SP1 150 mm along S1 on its harness sheet.

**Incident:** an earlier run of the builder overwrote `Phase6Demo.dhelms`, which the user was hand-testing in. It was restored from a copy taken earlier in the session.
- **Builder now:** refuses to replace an existing file unless `--overwrite` is passed.
- **Rule:** user test files are never overwritten.

### Tests
`tests/test_splices.py` (19):
- **Logical side:**
  - ports per wire, one net;
  - port removal and reuse, and ports following the splice and surviving a reload;
  - no terminal warning, while the connector end is still checked;
  - BOM classes and the strictly-greater threshold;
  - rating and port DRC;
  - deleting the splice placement freeing its ports.
- **Harness side:**
  - split and routing;
  - enforced lengths, including refusal and the whole length;
  - nested splices with the adjacent part taking the change, and removal merging and relabelling;
  - warn mode and its DRC, switching back;
  - unset parent getting the sum;
  - the harness rules;
  - a wire passing a splice routing through its parts.
- **Through the window:** the X tool with the position dialog, splices following a dragged end node, the sub-segment dialog note, the Delete key, the Device Tree BOM text, and the Project Settings fields.

Breaking the adjacent-part rule, the splice net, port removal, `layout_splices` or leaf-only routing each fails tests. Suite: 193 passing. The Lighting sheet and Lighting Harness were rendered and checked by eye.

Hand-test list: `Test Lists/Phase 6b - Hand Test List.md` (38 tests).

---

## 64. Wire Properties Stays on the Harness Sheet

**Reported (hand-testing):** on a harness sheet, Device Tree → right-click a wire → Wire Properties… switched to the logical sheet. It should stay on the active harness sheet.

**Fix** (`MainWindow.open_wire_properties`, also used by the Net List's double-click):
- **On a harness sheet:** the sheet stays open. The segments the wire runs through are selected (`_show_wire_route`, none if it is not routed there), and the dialog opens.
- **After OK:** the harness sheet is refreshed, since a wire type change can change routes and Strict-mode lengths. The logical wire sync is not run against the harness scene.
- **On a logical sheet:** unchanged. It opens the wire's sheet and selects the wire.

**Tests:** 1 new: the tree menu's signal on a harness sheet stays there, selects S1 + S2 and opens the dialog, while on another logical sheet it still jumps. Restoring the old jump fails it. Hand-test item I12 added to the 6a list. Suite: 194 passing.

---

## 65. Device Tree Highlight Ends on a Click Elsewhere

**Reported (hand-testing):** after Cmd+click on a segment highlighted its wires in the Device Tree, clicking other tree items left the wires highlighted.

**Fix:** per section 26 ("highlight persists until engineer clicks elsewhere"), the yellow cross-navigation highlight now ends on:
- any click in the Device Tree (`itemPressed` → `DeviceTreePanel.clear_highlight`);
- any left click on the sheet that is not a Ctrl/Cmd+click on an item (`SheetCanvas.plain_left_click`).

A new Ctrl/Cmd+click replaces it as before. Highlighted rows get their normal colours back.

**Tests:** 1 new, covering both kinds of click. Removing either path fails it. Hand-test item I13 added to the 6a list. Suite: 195 passing.

---

## 66. Wire Tool Keeps the Clicked Path Visible

**Request (hand-testing):** in the wire tool (W), a single click should leave the dotted path drawn up to the clicked point while the same wire continues. Double-click behaves as before.

**Before:** clicks were kept as points of the same wire, but the preview only drew the leg from the *last* click to the cursor. Earlier legs vanished from the screen until the wire was finished, so it looked like a new wire.

**Fix** (`WireTool._update_preview`): the preview draws every leg between the clicked points, dotted, plus the leg from the last click to the cursor. Finishing by double-click or by clicking a pin, Escape and Tab/Shift are unchanged. The preview is removed when the wire is finished.

**Tests:** 1 new: after clicks at two points, both clicked legs and the cursor leg are drawn. The finished wire runs from the first to the last point, and the preview is gone afterwards. Restoring the old preview fails it. Hand-test item M1b added to the 6a list. Suite: 196 passing.

---

## 67. Angled Wire Legs with Shift (5° Steps)

**Request (hand-testing):** holding Shift while drawing a wire draws the next leg at an angle, in 5° steps, not only at right angles. This **extends the spec** (feature spec §2.3: "wires are drawn … in orthogonal segments (horizontal and vertical only)") at the user's request.

**Behaviour** (`WireTool`, `wire_geometry.angle_snap`):
- **While Shift is held:**
  - The leg from the last click to the cursor is one straight line. Its angle is the nearest multiple of `ANGLE_STEP_DEG` (5°), measured counter-clockwise from +x as seen on screen.
  - Its length is the cursor's distance along that direction, rounded to the snap grid. The end point therefore generally lies off the grid, since it cannot be both on the grid and at an exact angle. *(Superseded by section 71: the end now lands where the line crosses a grid line.)*
  - A readout next to the cursor shows "35° · 27.5 mm".
  - A Shift-click places that point. Releasing Shift returns to orthogonal legs. Pressing or releasing Shift updates the preview straight away.
- **Pins still win:** a Shift-click near a pin ends exactly on the pin, at whatever angle that takes.
- **Breaking change:** **Shift no longer toggles the corner direction.** Only **Tab** does. Shift was previously a second toggle key, which conflicts with holding it. The mode label in the status bar says so.
- **Moving components** (`move_end`): an angled leg into a moving pin **stretches**, i.e. only its end moves. Orthogonal legs rubber-band as before. Previously any non-orthogonal leg was turned into an L.
- **`simplify`** now also merges straight runs at any angle, not only horizontal and vertical.

**Tests:** 6 new:
- `angle_snap` (20° from a 19.3° cursor, screen y down, 180° and 270°);
- simplify of angled runs and a zigzag;
- stretching an angled leg;
- the Shift preview (one leg, readout "20° · 21 mm") and back to orthogonal with a corner;
- real Shift-clicks through the view, including a pin winning;
- Shift not toggling the corner while Tab does.

Ignoring the Shift state, turning angled legs back into Ls, or keeping Shift as a toggle each fails a test. Hand-test items M1c and M1d added to the 6a list. Suite: 202 passing.

---

## 68. Snapping to Loose Wire Ends

**Request (hand-testing):** an option for wire end point snapping while drawing.

**Before:** a stroke starting or ending within 2 mm of an existing wire's end was merged with it on save (section 39). The cursor did not snap there and nothing showed it, so aiming was blind, and the merge could not be switched off.

**Now:**
- **Snap order in the wire tool:** a pin (green circle) first, then the **loose end** of an existing wire within 2 mm (orange square, `SheetScene.find_wire_end`), then the grid. A wire end on a pin counts as the pin.
- **Clicking a wire end:** while drawing, this finishes the wire there, like a pin, and the two are joined on save. Starting a wire on a loose end continues that wire.
- **Shift (angled leg):** a wire end also wins over the angle, like a pin.
- **Option:** **View → Snap to Wire Ends**, on by default, stored as a preference in `QSettings` and remembered between sessions.
  - **Off:** no snapping, and a saved wire joins another only where their ends really touch (0.01 mm instead of the 2 mm near-miss merge).

**Tests:** 3 new:
- the marker, starting on a loose end continuing the same wire to a pin;
- a click on a wire end finishing and joining;
- snapping switched off giving a grid point and no join for a near miss. The test restores the stored preference.

Disabling the snap, or keeping the near-miss join when off, fails tests. Hand-test items M1e and M1f added to the 6a list. Suite: 205 passing.

**Clarification afterwards:** the user had meant something else, namely an adjustable snap grid for wire points. Wire points already snap to the sheet's snap grid (Sheet → Grid Settings…, shared with components). The user then asked for a separate wire snap grid (section 70). Wire-end snapping stays (the user likes the orange square), switchable under View.

---

## 69. Deleting Single Legs of a Wire

**Request (hand-testing):** to fix drawing mistakes, delete and redraw only part of a wire, not the whole wire.

**Design:** a wire stays one `wire_segments` row (one polyline, one connection). Its straight **legs** are selectable individually; no separate segment objects are stored.
- **Selecting:**
  - Clicking a wire selects the leg under the cursor (`WireItem.selected_leg`, `leg_at`). Only that leg is drawn in the selection colour, thicker.
  - A wire selected as a whole, from the Net List, Device Tree or a route, or a single-leg wire, is drawn and deleted as a whole, as before.
- **Delete / Backspace** (also Edit → Delete Selected, right-click → **Delete This Leg**), via `net_queries.delete_wire_leg`:
  - **Only leg:** the whole wire goes.
  - **First or last leg:** the wire gets shorter, and that end becomes loose (pin attachment cleared on the next sync).
  - **Middle leg:** the wire **splits in two**. The first part keeps the row and connection. The second gets a new connection copying wire type, design current, harness choice and its end's terminal data. The two parts become separate nets until rejoined, which is correct, since the drawing is cut.
- **Delete Wire** (right-click) still removes the whole wire.
- **Rejoining:** drawing from one loose end to the other, using the wire-end snapping from section 68, merges both parts back into one wire (section 39 merge), with the wire type kept.

**Tests:** 3 new, with real clicks:
- a click selects the middle leg, Delete splits it: geometry, ends, wire type kept on both, two nets;
- redrawing the gap with the tool gives one wire, pin to pin, typed, with the original points;
- deleting the last leg shortens the wire and loosens the end; whole-wire delete via the menu and a whole selection still works.

Making a click select the whole wire, or not copying the connection to the second part, fails tests. Hand-test items M1g–M1i added to the 6a list. Suite: 208 passing.

---

## 70. Separate Snap Grid for Wires

**Request (hand-testing):** like components, the grid that wire points snap to should be adjustable, separately from the components' snap grid.

**Model:**
- **Project:** `project_settings.wire_snap_grid_mm`. Empty means "same as the snap grid".
- **Sheet override (section 59):** new column `sheets.wire_snap_grid_mm`, **migration 7, schema version 7**. NULL means "same as the sheet's snap grid".

**Effective value** (`ProjectModel.sheet_wire_grid`):
- a sheet with its own grid uses its own wire grid, else its own snap grid;
- a sheet without one uses the project's wire grid, else the project's snap grid.

**Where it applies:** `SheetScene.wire_snap_grid_mm` is used by the wire tool for clicks, the preview, double-click and the length steps of Shift-angled legs. Components, net labels, ports and harness nodes keep the snap grid. Pins and loose wire ends still take priority over both grids.

**UI:** Sheet → Grid Settings… has a "Wire snap grid" row with a "same as snap grid" checkbox, both under Project defaults and under This sheet.
- While "same" is ticked, the value follows the snap grid and is locked.
- While the sheet inherits the project defaults, its wire row is locked too.
- The status bar after OK reads "Grid: visible … snap … wires … mm".

**Tests:** 2 new:
- the fallback chain through project and sheet values;
- the dialog setting a 5 mm project wire grid, a real click in the wire tool landing on it while the component snap grid stays 0.5 mm, then a sheet override of 1 mm kept on reopening.

Making the tool use the component grid, or not applying the wire grid on sheet open, fails them. Hand-test items K8 and K9 added to the 6a list. Suite: 210 passing.

---

## 71. Angled Legs End on Grid Lines

**Reported (hand-testing):** with Shift-angled legs (section 67), a diagonal could not be drawn corner to corner through, e.g., a 4×4 mm square. The leg's *length* was rounded to the grid step (5.66 mm → 5.5 or 6), so its end missed the grid corner.

**Fix** (`wire_geometry.angle_snap`):
- **Angle:** still an exact multiple of 5°.
- **End point:** where that line **crosses a grid line** (x or y a multiple of the wire snap grid), choosing the crossing nearest the cursor. The end therefore always lies on the edge of a grid square. A 45° diagonal from a grid point crosses both lines at once, so it ends exactly on a **corner**. The coordinate on the crossed line is set exactly, without float noise.
- **Readout:** shows the real length, to 0.1 mm.

**Note:** the grid is the wire snap grid (section 70). To snap to the drawn squares, set it equal to the visible grid.

**Tests:** 2 new (a 45° diagonal ending on the 4×4 and 2×2 corners; a 30° leg ending on a grid line), 2 updated. Restoring the old length rounding fails 4 tests. Rendered on a 2 mm grid and checked by eye. Hand-test item M1c2 added to the 6a list. Suite: 212 passing.

---

## 72. Shift Snaps to Grid Points; Shift+Option Keeps 5° Steps

**Reported (hand-testing):** after section 71, a diagonal through a 2×4 mm rectangle was still impossible. Its angle (26.57°) is not a multiple of 5°. The user suggested snapping to the grid squares rather than to 5° angles.

**Now** (`wire_tool.ANGLE_GRID` / `ANGLE_STEP`, `sheet_scene._angle_for`):
- **Shift:** the leg runs straight to the **nearest wire-grid point**, at any angle. Every diagonal of every grid rectangle is reachable, and the end is always on a grid corner. The readout shows the angle to 0.1° and the length ("26.6° · 4.5 mm").
- **Shift + Option (Alt):** the 5° steps of sections 67 and 71, ending where the line crosses a grid line. The readout shows a whole-degree angle.
- **Pins and loose wire ends** still win in both modes.
- **Keys:** pressing or releasing Shift or Option switches the mode immediately. A release still reported with the key held, as happens on some platforms, is corrected for.
- **Status bar:** the mode label describes both.

**Tests:**
- 2 new: the Shift leg to the corner of a 2×4 rectangle with readout "26.6° · 4.5 mm"; the Shift / Option key presses and releases switching modes.
- 2 updated to use Shift+Option for 5° steps, including a real Shift+Option click through the view.

Making Shift alone give 5° steps, or using 5° steps in grid mode, fails tests. Hand-test items M1c and M1c2 rewritten in the 6a list. Suite: 214 passing.

---

## 73. Double-Click Selects the Whole Wire; Real Save / Don't Save

### Double-click on a wire
**Request:** double-clicking a wire should select the whole wire, so it is easy to delete, instead of opening Wire Properties.
- **Now:** double-click selects the whole wire (`selected_leg = None`, drawn entirely in orange), and Delete removes all of it. A single click still selects one leg (section 69).
- **Wire Properties** remains on the right-click menu, Edit → Wire Properties…, and in the Device Tree and Net List.

### Save, Don't Save, Cancel
**Reported:** whatever was chosen in the close prompt, the project seemed to be saved; even Cancel quit.

**Causes:**
1. **Cancel:** `closeEvent` ignored the answer. The window closed anyway, so quitting could not be cancelled.
2. **Don't Save:** every edit was committed straight into the `.dhelms` file (all queries commit immediately). By the time the prompt appeared there was nothing left to discard, so "Don't Save" and "Save" were the same.

**Fix:**
- **Working copy** (`ProjectModel`): opening a project copies it with the SQLite backup API, so WAL content is included, into a temporary directory (`dhelms-…`), and the connection works on that copy. Every edit still commits at once, but **only into the working copy**.
- **Save:**
  - **Save (Cmd+S):** copies the working copy back onto the `.dhelms` file and writes the `.json` snapshot next to the real file.
  - **Close without saving:** discards the working copy.
  - `project.path` / `db.file_path` are the user's file; `db.path` is the working copy.
- **Migrations** still run on the file itself before copying, with the `.vN.bak` backup next to it as before (section 45).
- **Close prompt** (`MainWindow._close_project_interactive`):
  - Shown **only when there are unsaved changes**: "Save the changes to "…"? If you don't save, your changes since the last save are lost."
  - **Save** writes and closes, **Don't Save** discards and closes, **Cancel** (or Escape) keeps the project open. When quitting, Cancel also keeps the app open (`event.ignore()`).
  - New Project and Open Project go through the same prompt.
- **Unsaved changes:** `ProjectModel.is_dirty` compares SQLite's `total_changes` with its value at the last save. The window title carries `[*]`, refreshed every 0.5 s, so macOS shows the dot in the close button. The automatic upkeep when a project is opened (re-deriving wire attachments and nets) does not count as a change.
- **Trade-off:** until Save, edits exist only in the working copy, so a crash loses unsaved work. Previously everything was on disk at once, which is exactly why nothing could be discarded.
- **Scripts and tests:** `close_project()` still saves by default; `close_project(save=False)` discards.

**Tests:**
- `tests/test_save_model.py` (7):
  - the file unchanged until Save;
  - close without saving discards and removes the working copy;
  - Cancel keeps the project and app open;
  - Don't Save discards and Save writes through the window;
  - no question without changes;
  - the title mark.
- The double-click test is rewritten: the whole wire is selected, the menu opens the dialog, and Delete removes the wire.

Letting Cancel quit, or editing the file in place again, fails the save tests. Hand-test items N1–N6 added to the 6a list. Suite: 221 passing.

---

## 74. Fix: "Could not save … QLabel already deleted" on Close

**Reported:** after deleting a wire and choosing Don't Save, the error *"Could not save: Internal C++ object (PySide6.QtWidgets.QLabel) already deleted."* appeared.

**Cause:**
- The welcome screen (a `QLabel`) was created once and kept in `self._welcome_label`. Qt deletes a `QMainWindow` central widget once another widget replaces it, here the first sheet's canvas.
- Closing the project put the destroyed label back with `setCentralWidget`, which raised.
- Section 73's close code wrapped that UI step in its save error handler, so the error was reported as a save failure, and the close was treated as cancelled.
- The discard itself had already happened, so no data was affected.
- Deleting a project's last sheet hit the same stale widget.
- The tests missed it because Qt deletes the replaced widget only when its event loop processes deferred deletes, which the tests never did.

**Fix:**
- `MainWindow._show_welcome()` builds a new welcome label each time it is shown, at startup, on close and after the last sheet is deleted.
- The close flow now only puts the save in a try/except. "Could not save" is shown only for a real save failure, and then the project stays open. Discarding and resetting the window are not reported as save errors.

**Tests:** 2 new. They flush Qt's deferred deletes as the running app does: Don't Save after deleting a wire (reproduced the exact message before the fix), and deleting the last sheet then closing. Suite: 223 passing.

---

## 75. Gaps Closed Before Phase 7: Code Checks, Sheet Ports Join Nets, T-Junctions

User decisions (2026-10-08): text size on 1:1 sheets stays as it is; close every smaller gap before Phase 7; **sheet ports must join nets**.

### Ruff and Pyright
- **Installed in the venv.** Project configs:
  - **`ruff.toml`:** pyflakes, bugbear and pycodestyle errors. Import order is not enforced. Deliberate style choices are ignored: one-line `if x: y`, short names, small lambdas, `zip` without `strict`. Tests may import fixtures.
  - **`pyrightconfig.json`:** basic mode, over `app` and `scripts`.
- **Commands:** `ruff check app tests scripts` and `pyright`. Both now report **zero issues**.
- **Fixed on the way:**
  - unused imports and variables;
  - two closures over loop variables, made explicit (not bugs, since each was used in the same pass);
  - about 140 type findings, mostly "may be None":
    - `require_segment` / `require_node` for harness lookups that must exist;
    - explicit `None` checks where Qt returns nothing;
    - precise key types on the pin-end label maps;
    - `cast` for table cell widgets;
    - `ezdxf.filemanagement.read`;
    - a dead `_sheet_name` attribute removed from the navigator;
    - script models no longer built with `id=None`.

### Sheet ports join nets across sheets (spec §6, §8.1)
**Rule:** a net is identified by its name on *any* sheet.
- **Ports name nets:** a sheet port names the net of the wire it sits on, like a net label. The name is the port's net name, else its port name (`wire_links.labels_on_wires`). A port with the same name on another sheet names that sheet's wire the same, so both are **one net**. Net labels with the same name on different sheets join the same way.
- **Placing:** a port dropped or moved near a wire lands on a **loose wire end** first, else on the wire (`MainWindow._port_anchor`). The wire tool snaps to a port's connection point (green circle) and ends the wire there (`SheetScene.find_port_anchor`).
- **Automatic names** (Net1…) are now unique in the **whole project** (`_next_auto_net_name`). They are never treated as joining across sheets; only label, port and user names do.
- **Net List:** `merge_named_nets` shows one entry per electrical net. Its Sheet column reads "2 sheets: A, B", and each wire row shows its own sheet.
- **DRC** (`_port_drc`):
  - `PORT_OPEN` (warning): a port on no wire;
  - `PORT_UNMATCHED` (warning): no port of the same name on another sheet;
  - `PORT_NET` (error): same-named ports naming different nets.
  - The existing `DUP_PORT` stays.

### T-junctions
- **Joining** (`wire_links.tee_junctions`, `recompute_sheet_nets(..., tee_joins)`): a wire end lying on the **middle** of another wire joins that wire's net. "Middle" means not on a pin and not on the other wire's end, since ends that meet are merged into one wire (section 39). Wires that merely cross do not join.
- **Junction dot:** drawn at each T (`JunctionItem`, drawing only).
- **Snapping:** the wire tool snaps onto a wire's middle within 1 mm (`SheetScene.find_wire_body`, orange circle), and a click there ends the wire. Priority: pin > port > wire end > wire body > grid.
- **Option renamed:** View → **Snap to Wires (ends and T-junctions)** (section 68) covers both.
- **DRC `TEE` (warning):** a T joins the wires in the schematic only. The spec says junction dots are distinct from splices, so the harness needs a splice there. One warning per T.

### Tests
`tests/test_ports_junctions.py` (8):
- a port snapping onto the wire end and naming its net;
- matching ports on two sheets giving one net in the Net List with both sheets;
- automatic names not joining;
- port DRC (open, unmatched, net mismatch);
- the wire tool ending on a port;
- a T joining nets with one dot and one `TEE` warning;
- crossing wires not joining;
- the wire tool snapping onto a wire's middle and ending there.

Removing ports from naming, the cross-sheet merge, project-unique automatic names, or T joins each fails tests. Rendered and checked by eye. Suite: 231 passing.

Hand-test list: `Test Lists/Gaps before Phase 7 - Hand Test List.md` (12 tests).

---

## 76. Deliberate Junctions; Wires Alongside; Replace Junction with Splice

**Reported (hand-testing, after section 75):**
1. A T-junction on the logical sheet could not be turned into a splice.
2. A wire must be able to run **alongside** an existing wire to the same connector pin or splice of the net *without* becoming a T-junction.

**Cause:** section 75 joined wires by geometry alone, so any wire end lying on another wire's middle joined it. Running a wire alongside, or clicking near another wire while routing, joined or ended it unintentionally. The junction dot was drawing-only, with nothing to act on.

**Now:** junctions are **explicit objects**. The new table `junctions (sheet_id, x_mm, y_mm)` is added by **migration 8, schema version 8**.
- **Creation:** a junction is created only when a wire is ended or started on another wire's middle *with T-junction snapping on*, i.e. at the orange circle (`MainWindow._on_wire_drawn`).
- **Joining:** a junction joins every wire whose path passes through its point (`wire_links.tee_junctions`, still passed to `recompute_sheet_nets` as `tee_joins`). Wires that touch, overlap, run alongside or cross **without a junction are not joined**.
- **Clean-up:** a junction left with fewer than two wires through it, e.g. after a wire is deleted, is removed automatically.
- **Dots:** junction dots are selectable (`JunctionItem.junction_id`, a larger click area). **Delete** removes the junction, so the wires are separate again. Right-click offers **Replace with Splice…** and **Delete Junction**.
- **Two View options** (preferences in `QSettings`):
  - **Snap to Wire Ends** (orange square, continuing a wire);
  - **Snap to Wire Middles (T-junctions)** (orange circle). Switching it off allows routing alongside another wire: no snapping onto it, no ending there, no junction.
- **Replace with Splice…** (`MainWindow._replace_junction_with_splice`):
  - choose a splice from the library if there are several;
  - the wire running through the junction is split there (`net_queries.split_wire_at`), and the second part gets a copy of its wire type, current and harness choice;
  - every wire end at the point is moved onto a free splice port slot pointing back along that wire (`move_end`), and a splice instance SP# is placed at the junction;
  - the next sync turns the ends into its ports (section 63), so all wires are one net through a real splice. That splice can go on the harness sheet and gets a BOM class.
  - At most 8 wire ends, one per slot.
- **DRC:**
  - `TEE` (warning) per junction now says "right-click the dot → Replace with Splice";
  - new `WIRE_ON_WIRE` (warning): a loose wire end on another wire's middle without a junction is not connected.

**Tests:** `tests/test_ports_junctions.py` now has 12:
- with the option off, a wire ending alongside stays separate, gives `WIRE_ON_WIRE` and no snap;
- deleting a junction unjoins;
- a junction goes when a wire through it is deleted;
- Replace with Splice puts the splice at the point with three ports on the left, right and bottom slots, one net, wire types kept, and a consumable at 2.25 mm².

Junctions made with the option off, or stale junctions kept, fail tests. Rendered before and after Replace with Splice. Ruff and Pyright: zero issues. Suite: 235 passing. Hand-test section T rewritten (T1–T7) in `Test Lists/Gaps before Phase 7 - Hand Test List.md`.

---

## 77. Highlighted Wires Drawn Above Overlapping Wires

**Reported (hand-testing):** with one wire drawn on top of another, a selected bottom wire was highlighted only up to where the two overlapped. The top wire was painted over it.

**Fix** (`WireItem._restack`): wires stack at z 1. A **hovered** wire is lifted to 1.4 and a **selected** one to 1.5, so its highlight is painted over the other wires along its whole length. It returns to 1 when no longer hovered or selected. Components (z 5), labels and junction dots (z 2) stay above all wires.

**Also fixed:** "Slot 'HarnessEditor::' not found" messages printed when a harness sheet's scene was torn down.
- **Cause:** the `HarnessEditor` was a Qt child of its scene, so it was destroyed during the scene's own teardown while the scene still emitted `selectionChanged` to it.
- **Fix:** it now has no Qt parent; the main window holds it.
- **Related:** one full test run had 2 unexplained failures that did not reproduce in about 65 further runs. The teardown issue is the likeliest cause.

**Tests:** 1 new: two overlapping wires; the selected one is topmost where they overlap, then the other one, and both are equal again when neither is selected. Removing the restacking fails it. Hand-test item M1j added to the 6a list. Ruff and Pyright: zero issues. Suite: 236 passing.

---

## 78. Cmd+Click on a Wire Highlights It in the Device Tree

**Reported (hand-testing):** Command+click on a wire on a logical sheet did not highlight anything in the Device Tree. Only components and harness segments were handled.

**Fix:** `SheetCanvas.ctrl_click_wire` → `MainWindow._on_canvas_ctrl_click_wire` highlights the wire's row (`DeviceTreePanel.highlight_wires`). The Device Tree lists only wires with a wire type (section 51), so for an untyped wire the status bar says so. The highlight ends on the next click elsewhere (section 65).

Section 26 originally named the Net List as the target for wires. The Device Tree is used here, as requested, since it is in the main window.

**Tests:** 1 new: a real Ctrl+click first on an untyped wire, which gives the status message, then on the same wire typed, which highlights exactly its row. Removing the wire branch fails it. Hand-test item I14 added to the 6a list. Suite: 237 passing.

---

## 79. Sheet Ports: Jump, Edit, Rotate; Wire Type Follows Through Ports; Isolated Test Preferences

**Requests (hand-testing):** jump between matching ports; rotate ports like components; the wire on the other sheet should inherit the **wire type**, not only the net.

### Ports
- **Right-click a port:**
  - **Go to Matching Port on "‹sheet›"**, one entry per same-named port on another sheet (`net_queries.matching_ports`). It opens that sheet with the port selected and centred (`MainWindow._goto_port`).
  - **Edit Port…**, **Rotate**, **Delete Port**.
- **Double-click** edits the port (`SheetPortDialog.set_values`). A changed name or net renames its wire's net on the next sync. Editing a port was not possible before.
- **R** rotates selected ports 90° clockwise about their connection point (the item origin), so a port stays on its wire. Rotation is stored in the existing `rotation` field and applied on load.
- **Text** stays readable: upright, and vertical text reads bottom to top (drawing convention). Text is turned 180° within its box at 90° and 180°. Checked by rendering all four rotations.

### Wire type follows through ports
A wire continuing on another sheet through matching ports is physically the same wire.
- **Groups:** `net_queries.port_joined_groups()` returns the sets of wires (connections) joined through same-named ports on any sheets, chained across several ports. It returns early when the project has no ports.
- **Setting a type** with the Wire Type tool or Wire Properties also sets it on the joined wires (`propagate_wire_type`). The status bar says how many.
  - **Strict:** a partner the type would put in violation, e.g. a terminal range, is left unchanged and reported.
- **Joining:** when ports join wires, i.e. a port is placed, moved or edited, or a matching port is added, untyped wires in a group with exactly **one** wire type take it (`reconcile_port_wire_types`, run with each sync on logical sheets).
- **Different types** in one group are not overwritten. DRC reports `PORT_WIRE_TYPE` (warning).
- **For Phase 7:** port-joined wires are to be treated as one physical wire in the wire list, e.g. X1 → X5 across two sheets.

### Test preferences isolated (cause of the intermittent failures)
The occasional 2 failing tests (section 77) are explained.
- **The problem:** the tests created the real main window, which read and wrote the **user's own app preferences** (`QSettings`, e.g. Snap to Wire Middles). With that option switched off in the running app, the two T-junction tests failed. The tests also changed the user's preferences.
- **The fix:**
  - `app/utils/settings.app_settings(section)` replaces direct `QSettings("DendriteHELMS", …)`.
  - When `DHELMS_SETTINGS_DIR` is set, preferences live in INI files in that folder.
  - `tests/conftest.py` sets it to a temporary folder for every test run.
- **Verified:** the user's preference was set to off, the suite still passed, and the preference was unchanged afterwards. It was then restored to on.

**Tests:** 7 new in `tests/test_ports_junctions.py`:
- R rotation (stays on its wire, still names the net, saved);
- jumping to the matching port;
- editing through the double-click signal;
- a type set with the Wire Type tool following to the other sheet;
- an untyped wire inheriting when a port joins it;
- different types reported, not overwritten;
- Strict leaving a violating partner untyped, while Warn sets it.

Each feature fails a test when removed. Ruff and Pyright: zero issues. Suite: 244 passing. Hand-test items P8–P13 added to the gaps list.

---

## 80. Device Tree Layout (§27): Groups, Wire IDs, Physical Wires, Looms; Port Flips

User decision (2026-10-09): a wire joined through sheet ports is listed as **one wire**. That applies to the wire list in Phase 7, and here already to IDs, routing and the Device Tree.

### Port flips
**Reported:** X and Y did not flip sheet ports.
- **How it works:** the port arrow is symmetric along its own axis, so a flip across that axis changes nothing, and a flip across the other is a half turn about the connection point.
  - **Y** (left/right) turns a horizontal port round.
  - **X** (top/bottom) turns an upright one round.
- **Storage:** the result is a rotation, so nothing new is stored (`SheetPortItem.flip`). Text stays readable as in section 79.

### Physical wires (`app/database/wires.py`)
- **Definition:** `physical_wire_groups()` is every wire, as the list of its wire_connections. Port-joined parts (`port_joined_groups`, section 79) form one group; all other wires are a group of one.
- **Ends:** `pin_ends(group)` gives a wire's ends on pins. For a port-joined wire these are its far ends; the port ends are not ends.
- **Harness:** `group_harness` is the one harness its parts agree on.
- **Routing** (`harness_queries.compute_routes`) now works per physical wire:
  - a port-joined wire is routed between its far ends, e.g. X1 → X5 along the harness sheet, instead of each part being "one end not connected";
  - all parts share one `WireRoute` (`connection_ids`);
  - `segment_wires` and harness DRC count it once.

### Wire IDs
- **Storage:** `wire_connections.wire_number`, **migration 9, schema version 9**. Shown as `W001`.
- **Assignment** (`ensure_wire_numbers`): lazily, in connection order, from the counter `project_settings.next_wire_number`, so **a deleted wire's ID is never given out again**.
- **Port-joined wires** share the group's lowest number. A split part (section 69) gets a new number.
- **Shown in:** Device Tree rows, Wire Properties ("Wire: W003", noting "continues through a sheet port: n parts") and the Net List wire rows.

### Device Tree layout
- **Under each harness:**
  - **Connectors (n)**, **Splices (n)**, and **Other (n)** for anything else filed under a harness;
  - **Wires (n):** looms first, each with its wires, then the standalone wires.
  - Multi-core cables and cable assemblies are Phase 8 component types; their groups come then.
- **Wire row:** `W001   NET   1 mm²  RD   950 mm   A1:3 → X1:1`, i.e. ID, net, cross-section and colour from the wire type's attributes, length (section 54), from → to. The tooltip names the wire type.
- **Rules kept:** only wires with a type are listed (section 51). "Wires not in a harness" uses the same row format.
- **Harness choice:** right-click → Harness applies to every part of a port-joined wire.

### Looms (spec §27)
The existing `looms` / `loom_members` tables are used. A loom is a named group of wires that travel together, organisational only: no part number, no BOM.
- **New loom:** right-click a harness or its groups → **New Wire Loom…**.
- **Loom menu:** rename, or delete (its wires become standalone).
- **Wire:** right-click → **Loom ▸** a loom of its harness / Not in a loom / New Loom…. Wire Properties has a **Loom** field, disabled for a wire in no harness.
- **Rules:**
  - a wire is in at most one loom, stored on its first part;
  - only a loom of its own harness can be chosen;
  - a wire whose harness changes leaves its loom, i.e. it is shown standalone (`physical_wire_rows` checks the loom's harness on read).

### Tests
- **`tests/test_device_tree_layout.py` (8):**
  - harness groups and counts;
  - the wire row format;
  - IDs never reused (deleting the highest number);
  - a port-joined wire being one ID and one row X1:1 → X2:1, with a 750 mm route counted once;
  - looms (grouping, harness rule, leaving on a harness change, delete);
  - the tree's Loom menu;
  - Wire Properties ID and Loom field;
  - Net List IDs.
- **Port flips:** 1 new test.
- **Updated:** 4 tree tests now find a wire's harness through its group, and expect cross-section instead of the type name.

Reusing numbers, not merging port-joined wires, or keeping a loom across harnesses each fails tests. The tree was rendered from a copy of the 6b demo and checked by eye. Ruff and Pyright: zero issues. Suite: 253 passing.

Hand-test list: `Test Lists/Device Tree Layout - Hand Test List.md` (12 tests). P14 (port flips) added to the gaps list.

---

## 81. Device Tree Keeps the User's Place; Collapsed by Default

**Reported (hand-testing):** after any action in the Device Tree, e.g. adding a wire to a loom, every harness expanded and the tree scrolled to the top, so the harness being worked on had to be found again. Nested entries should start collapsed.

**Cause:** the tree is rebuilt from the database after every change, and the rebuild expanded everything.

**Now** (`DeviceTreePanel.reload`):
- **First load** (an empty tree, i.e. a project just opened): only the top level shows. That is the vehicle sections, "Harnesses" opened to show the harness names, "Wires not in a harness" and "Unassigned". Everything nested is collapsed.
- **Every later rebuild** restores what was expanded, the selected row and the scroll position.
  - **Row identity** (`_item_key`): kind and id. Wires, instances and placement rows are identified by themselves, so a wire moved into a loom is still found. Groups and looms are identified within their harness, with counts ignored.
  - **Selection:** the parents of the selected row are opened, e.g. the loom a wire was just moved into, so it stays visible.
- **Unchanged:** Ctrl/Cmd+click and double-click still open the path to the item they highlight (section 56).

**Tests:** 2 new:
- the first load shows only the top level;
- after a loom assignment that reloads the tree, the open harness and its renamed-count Wires group stay open, the other harness stays collapsed, and the moved wire stays selected.

The child-placement test now expects collapsed. Not restoring the layout, or expanding everything, fails tests. Suite: 255 passing. Hand-test items K1–K2 added to the Device Tree list.

---

## 82. Double-Click a Wire in the Device Tree Shows It

**Request (hand-testing):** double-clicking a wire in the Device Tree should just highlight the wire on the sheet. It used to also open Wire Properties on logical sheets.

**Now** (`MainWindow._show_wire`):
- **Logical sheets:** the wire's sheet opens if needed, and the **whole wire** is selected (`selected_leg = None`) and centred. The status bar reads "W003 selected." No dialog.
- **Port-joined wires** (section 80): the part on the open sheet is shown when there is one, so the sheet does not switch needlessly.
- **Harness sheets:** unchanged (section 56). The segments it runs through are selected, with route and length in the status bar.
- **Wire Properties:** right-click the row → Wire Properties…, or right-click the wire on the sheet.

**Tests:**
- 2 new: the wire's sheet opened and the whole wire selected with no dialog; a port-joined wire shown on the open sheet.
- 2 updated for the new behaviour: the tree's logical-sheet double-click, and the right-click menu still opening the dialog.

Restoring the old behaviour fails the new test.

**Incident:** a mutation run that restored the old behaviour opened a real, blocking Wire Properties dialog in a test that did not stub it, and hung. It was stopped, and `main_window.py` was restored from the backup taken before the mutation. Mutation checks that can open a dialog now run only on tests that stub it.

Suite: 257 passing. Hand-test item D7 added.

---

## 83. Phase 6c — Jumper Wires and Connector Wiring Tables

Completes Phase 6 (spec §12 and §19). The user did not specify further decisions for 6c; the points below marked **choice** were made where the spec was silent, and can be revisited after hand-testing.

### Jumper wires (spec §12)
- **Detection:** a physical wire whose two pin ends are on the same instance (`compute_routes`, as since 6a). It runs through no segment.
- **Length:**
  - the length typed for it, else the project default `default_jumper_length_mm` (200 mm, now in File → Project Settings…);
  - a default length is flagged **"Default — verify"** (amber) until a length is typed. Typing the default value itself (or "Confirm Default Length") clears the flag;
  - **choice:** an unverified jumper follows the project default when it changes; a typed one keeps its length.
- **Storage:** `wire_connections.length_mm` (migration 10, schema version 10), on every part of a port-joined wire. NULL = the default. Only jumpers take a typed length (`hq.set_jumper_length` refuses other wires: their length comes from the segments).
- **No harness sheet needed:** a jumper's length is known without segments, so it is set even when its harness has no sheet.
- **Strict:** the harness-wide Strict rule (section 54) applies to jumpers too: no lengths while any wire of the harness has no type. **Choice**, for one simple rule.
- **WireRoute** gains `length_source` (`segments` / `default` / `manual`), `jumper_instance_id` (set whatever the status, so a blocked jumper still shows its loop), `is_jumper`, `needs_verify`. `text` reads "200 mm  (verify)" for a default.
- **Where it shows:**
  - **Harness sheet:** a loop (`JumperLoopItem`) on top of the connector box, labelled with its length; amber and dashed while on the default, grey "—" when blocked. Several jumpers on one connector stand side by side. It is a child of the connector item (moves with it) and not selectable (a press drags the connector). Double-click: type the length (empty = default). Right-click: Set Jumper Length… / Confirm Default Length / Reset to Default Length.
  - **Wire Properties:** for a jumper the Length row is a field (empty = default) with the verify note.
  - **Net List:** the length in amber with the reason in the tooltip; **Device Tree** wire rows: "200 mm  (verify)".
  - **DRC** (harness sheet): `JUMPER_LENGTH` warning per jumper still on the default.
- **Spec wording:** "Wire list shows type Jumper and length source Manual" — the Net List shows it in the length text and tooltip ("jumper on X7: length typed (manual)"); a wire list with its own columns comes in Phase 7.
- **"Path length zero / endpoints share a location"** (spec §12 general rule): on a harness sheet every instance is one node and segments are > 0 mm, so this only happens for jumpers, which are covered.

### Connector wiring tables (spec §19)
- **Placing:** right-click a connector on a harness sheet → **Place Wiring Table** (connectors only, not device references or splices; one per connector). It goes above-right of the connector and is selected. The same menu then offers Remove Wiring Table.
- **Storage:** table `wiring_tables` (schema script): `node_id` (unique, `ON DELETE CASCADE`: the table goes when the connector leaves the sheet), top-left `x_mm`/`y_mm`, `scale`, `columns` (comma list; NULL = default set). Nothing else is stored.
- **Rows** (`wiring_table_queries.wiring_rows`), worked out from the connections each time the sheet refreshes, so the table is **live**:
  - every library cavity in pin order; **choice:** unused cavities are listed too, in grey, so free cavities are visible;
  - a line per wire on a cavity (cavity named on the first line, dotted rule between them) — "multi-target pins show all targets"; a wire joined through ports to more than one other pin lists them all in one cell;
  - **columns** (spec): Cavity, Pin Name, Wire Colour, Cross Section (mm²), Net Name, Target Device, Target Pin, Wire Length (mm), Terminal (this end's terminal). **Choice:** an optional **Wire** column (W001…), off by default;
  - target of a port-joined wire: the pin at its far end; of a jumper: the other cavity; a loose end: "—";
  - length from the route; a default jumper length reads "200  (verify)" in amber; no length: "—".
- **HV cavities highlighted** (orange background). HV components are Phase 8, so for now: the connector's sub-type is `hv_connector`, or the wire type is HV (attribute `voltage_class` = HV, or a part name ending "-HV" per the naming rules).
- **On the sheet** (`WiringTableItem`):
  - moved by dragging (grid snap); several selected nodes and tables dragged together are all stored;
  - **resized** with the corner handle (shown when selected): this scales the whole table, text included, 25–2000 %, in 5 % steps. **Choice:** resizing means scaling, because it also answers the readability open point of section 54 for tables on large 1:1 sheets. Right-click → Reset Size (100 %);
  - a dashed **leader line** from the table's nearest edge to its connector, drawn under segments and connectors, following both;
  - right-click → Columns… (checkboxes, at least one, Restore Defaults) / Reset Size / Remove Wiring Table; Delete removes selected tables.

### Files
New: `app/database/wiring_table_queries.py`, `app/canvas/items/wiring_table_item.py`, `app/windows/dialogs/wiring_columns_dialog.py`, `tests/test_phase6c.py`. Changed: `harness_queries.py`, `models/harness.py`, `models/net.py`, `harness_items.py`, `harness_editor.py`, Wire Properties, Project Settings, Net List, schema and migrations.

### Demo
`scripts/build_demo_project.py` now writes **`Phase 6/testProject/Phase6cDemo.dhelms`** (new file; 6a/6b demos untouched). Jumper X7:3 → X7:4 on the default, X3:5 → X3:6 typed 150 mm; wiring tables on X1 and X7 (Engine Harness), X3 at 400 % (Body Harness, 1:1), X10 (Lighting Harness). Engine and Body Harness were rendered and checked by eye.

### Tests
`tests/test_phase6c.py` (18):
- **Jumpers:** default and verify flag, default following the setting, typed length and reset, rules, no sheet needed, Strict, length source of segment routes, DRC until typed, the loop (parent, colour, tooltip, double-click typing and clearing, reload), Wire Properties field, Project Settings field.
- **Wiring tables:** rows per cavity with targets / lengths / jumpers / unused cavities, colour / cross-section / net / wire ID, two wires on one cavity, HV highlighting, storage rules (one per connector, connectors only, column order, default stored as NULL, scale range, cascade with the connector), placing / moving / resizing / columns / reload / Delete through the editor, live update after length changes, the Columns dialog.
- **Migration 10.**

Two 6a tests were updated for the new behaviour (a jumper now has "200 mm (verify)" and a `JUMPER_LENGTH` DRC warning). Breaking the typed-length lookup, the table refresh, the per-instance row filter or the DRC rule each fails tests. Suite: 275 passing; Ruff and Pyright clean.

Hand-test list: `Test Lists/Phase 6c - Hand Test List.md`.

---

## 84. View Toggles: Jumper Loops and Wiring Table Leader Lines

**Request (user, 2026-10-09):** separate on/off toggles for the jumper loop symbols and for the dashed leader lines between connectors and their wiring tables. On a crowded harness the tables can then be gathered at one side of the sheet while the harness drawing stays clean.

**Now:**
- **View → Jumper Loops (harness sheets)** and **View → Wiring Table Leader Lines (harness sheets)**: two independent checkable actions, enabled only on harness sheets, both on by default.
- **Per sheet**, like Scale Check: `sheets.show_jumper_loops` and `sheets.show_table_leaders` (migration 11, schema version 11, default 1). They are saved with the project and restored when the sheet is opened.
- **Loops off:** no loop items are built (`HarnessEditor._build_jumper_loops`), also after later refreshes. Jumper lengths and the "verify" flag still show in wiring tables, Wire Properties, the Net List, the Device Tree and DRC.
- **Leaders off:** only the dashed lines are hidden; tables stay where they are and keep updating. A table placed while leaders are off has none shown either.

**Tests:** 1 new (each toggle independent, persists across a refresh and reopening the sheet, disabled on logical sheets, switching back on). The migration test now also checks migration 11; the 6a migration test's schema trimming was widened for the new sheet columns. Removing either toggle's effect fails the test. Suite: 276 passing. Hand-test items E1–E4 added to the Phase 6c list.

---

## 85. Device Tree: Instance Rows Go to the Main Placement, Child Rows to Theirs

**Request (user, 2026-10-09):** double-clicking a parent instance in the Device Tree (e.g. a connector, placed on a logical sheet) should jump to the logical sheet, and its child rows (its placements on other sheets, here a harness sheet) should jump to those sheets. The same for every component type.

**Before:** since section 56, an instance row showed the instance on the *open* sheet when it was there (e.g. its node on the harness sheet) and only otherwise jumped to its main placement. Child rows (section 61) already jumped to their own sheets.

**Now** (`MainWindow._navigate_to_instance`; `_show_on_current_sheet` removed):
- **Instance row:** always its main placement (the `is_main` one, else the oldest), opening that logical sheet if needed, selected and centred. This applies to connectors, devices (also when on a harness sheet as a reference), splices and multi-part components alike.
- **Child rows** (unchanged): "↳ ‹sheet› (harness sheet / logical sheet)" open that sheet and select the node or placement.
- **An instance with no logical placement** (only its node on a harness sheet left) goes to that node.
- **Wires:** unchanged (section 82): double-click shows the wire; on its harness sheet, the segments it runs through.

**Tests:** the section 56 test is replaced by one for the new rule (instance row from the harness sheet → the logical sheet, child row → the harness sheet node, a logical-only connector), plus one for an instance only on a harness sheet. Suite: 277 passing. Hand-test items F1–F3 added to the Phase 6c list.

---

## 86. Sheet Folders in the Sheet Tree

**Request (user, 2026-10-09):** sheets in the sheet tree organised by the user in collapsible groups / folders, like the Device Tree.

**Now** (`app/database/sheet_folder_queries.py`, `SheetListPanel`):
- **Folders** use the `sheet_folders` table (in the schema since Phase 1, unused until now; `parent_id` nests them) and `sheets.folder_id`. No migration. They are purely organisational: no effect on nets, harnesses or reports. This pulls the basic "sheet hierarchy with folder nodes" forward from Phase 11; module export stays there.
- **Creating:** "＋ Folder" next to "＋ New Sheet", or right-click empty space / a folder (New Folder…, New Folder Inside…). A new folder goes into the selected folder.
- **Moving:** drag sheets and folders (also between and into folders; sheets accept no drops, so a drop lands above or below them), or right-click a sheet → Move to Folder ▸ (folders shown as paths, "(top level)", New Folder…).
- **Order:** sheets and folders share one `order_index` sequence, saved after every move in the tree's top-to-bottom order (`save_layout`). `project.get_sheets()` now orders by it, so every list of sheets follows the tree (the first sheet opened with a project is the top one).
- **New sheets** go into the selected folder (or the folder of the selected sheet), last; right-click a folder → New Sheet in This Folder….
- **Rename / delete folder:** deleting removes the folder only; its sheets and sub-folders move up into its parent.
- **Collapsed folders** stay collapsed across reloads during the session; opening a sheet inside one (e.g. from the Device Tree) opens its folders.

**Tests:** 5 (nesting, order shared with `get_sheets`, collapse kept, drag-and-drop stored, drop flags, delete keeping contents, new sheet in the selected folder, the Move to Folder menu and New Folder from it).

**Follow-up (reported, 2026-10-09): several sheets at once.** Only one sheet could be selected, so sheets had to be moved one by one.
- The sheet tree now has extended selection. **Shift/Cmd+click selects without opening the sheet**; a plain click still opens it.
- **Drag** several selected sheets (and folders) together.
- **Right-click** one of them → **Move n Sheets to Folder ▸** (or New Folder… for them). They keep their order, land last in the folder, and stay selected. Rename and Delete are single-sheet only and are disabled for a multi-selection.
- **Tests:** 2 more (moving two of three sheets through the menu, and the stored layout after a multi-row drag; a modifier click not opening a sheet). Suite: 292 passing. Hand-test items S10–S11.

---

## 87. Device Tree: Multi-Selection (Looms, Harness, Delete)

**Request (user, 2026-10-09):** select several wires in the Device Tree to put them in a loom at once; select several connectors to delete them.

**Now** (`DeviceTreePanel`, extended selection: Shift/Cmd+click):
- **Several wires selected → right-click:** Harness (all n) ▸ and Loom (all n) ▸ (that harness's looms, Not in a loom, New Loom…). Looms need all the wires in one harness, else the entry says so. Each physical wire is set as a whole (all its port-joined parts).
- **Several components selected → right-click → Delete n instances…,** or the **Delete / Backspace** key in the tree. One confirmation lists them. The single "Delete instance…" goes the same way.
- **A mixed selection** (wires and components) offers no action, only a note.
- **The selection survives the tree's reload** after an action, so a next action can follow.
- **Fix found on the way:** deleting an instance in the tree left its placement drawn on the open sheet. The tree now emits `instances_deleted` and the window redraws the open sheet (and the Net List).
- Context menus go through `_exec_menu`, so tests can choose an action: PySide6 does not see a class-level patch of `QMenu.exec`, and a real menu blocks.

**Tests:** 3 (bulk New Loom, Not in a loom and Harness with the selection kept; bulk delete removing them from the open sheet; the mixed-selection note).

---

## 88. Start Window and Recent Projects

**Request (user, 2026-10-09):** a dialog with recently opened projects when the program starts.

**Now:**
- **Recent projects** (`app/utils/recent_projects.py`): the last 10 project files opened, newest first, in the app preferences (`app_settings`, so tests keep theirs apart). Opening or creating a project puts it on top.
- **Start window** (`StartDialog`), shown when the app starts (`app/main.py`, once the window is up): the list with folder and last-modified time; Open (or double-click), Remove from List, Open Other…, New Project…, Continue without a Project. A file that no longer exists is shown grey, "not found", and cannot be opened.
- **"Show this window when Dendrite starts"** checkbox in it; **File → Start Window…** always shows it (also to switch it back on).
- **File → Open Recent ▸** lists the same projects (missing ones disabled) and Clear List. Opening one that has disappeared since says so and drops it from the list, leaving the open project as it was.

**Tests:** 3 (list order, de-duplication and the 10 limit; opening adds it, the start window lists it and a missing file, opens the chosen one, the startup switch; Open Recent of a missing file).

---

## 89. Clear Highlight (Escape); Panning Keeps a Highlight

**Request (user, 2026-10-09):** a separate function with a shortcut to cancel the highlight of connectors, wires etc. Clicking to move the sheet (to zoom onto the highlighted item) made the highlight disappear.

**Cause:** a left press on empty canvas (or on a wire / segment) started the pan of section 57 but was also passed on as a click at once, which clears the selection, and ended the Device Tree highlight (section 65).

**Now:**
- **Panning keeps the highlight** (`SheetCanvas`): that press is held back until the release. A drag pans and touches nothing else; only a press released without moving becomes the click (selects a wire, or clears the selection on empty canvas, and ends the tree highlight, as before). Zooming never changed it.
- **View → Clear Highlight, Escape:** deselects everything on the sheet, ends the Device Tree's yellow highlight and clears the tree's selection. It works wherever the focus is in the main window (sheet or Device Tree).
- **Escape still ends drawing tools:** while a tool is active (wire, label, port, segment chain, …), the canvas keeps Escape for it (`ShortcutOverride`), so Clear Highlight only acts in Select mode.

**Tests:** 2 (a drag keeps the selection and the tree highlight, then Clear Highlight ends both and the shortcut is Escape; Escape belongs to the wire tool when it is active). The pan test of section 57 now checks that a drag keeps the selection and a plain click still clears it. Suite: 290 passing.

Hand-test list: `Test Lists/Workflow Requests - Hand Test List.md` (sections 86–89).

---

## 90. Phase 7 — Decisions Recorded in Advance

Not built yet. The user answered these on 2026-10-09 and asked that Phase 7 not start until later. Apply them when it is built.

### Decisions (from the user, 2026-10-09)
- **Increments:** Phase 7 is split like Phase 6:
  - **7a:** accessory types, placing them, applied lengths, splitter diameter check;
  - **7b:** BOMs (harness, infrastructure, section) and the wire list, as previews in the Project Navigator;
  - **7c:** Excel, CSV and PDF exports.
- **Placing span accessories** (conduit, sleeve, tape / wrap): **click their start and end** on the harness sheet; the distances can then be typed afterwards, as with splices (Splice Position dialog).
- **Spanning segments — both options:**
  - **Per segment** (the default): the accessory lies on one segment and ends at its nodes. It covers the whole segment **across splices** (a splice does not branch the bundle, so S1a + S1b count as S1). At a breakout point the pieces are joined by a **3D TPU splitter** (§16), whose port diameters are checked against the conduit on each branch. In the BOM, pieces with the same part number add up.
  - **Across segments and breakout points:** one conduit, wrap or tape item may run along several segments through breakout points, e.g. A1 → BP1 → X1 as one 950 mm item. The user's reason: branches are sometimes led out of the conduit without a TPU splitter when none is available. Here, no splitter is required at the breakout points it passes, and the splitter port check does not apply.
  - The path of a multi-segment accessory follows connected segments (a chain through breakout points); the applied length is the sum over the path, minus the start and end offsets.
- **Background (example given to the user):** Engine Harness, A1 —S1 600— BP1, BP1 —S2 350— X1, BP1 —S3— X7. Per segment: conduit on S1 + conduit on S2 joined by a Y/T splitter at BP1. Across: one conduit S1 → S2 (950 mm), the X7 branch leaving through its side.

### Further decisions (from the user, 2026-10-09)
- **Look on the harness sheet:** span accessories as a translucent band along the segment(s) with a short label (e.g. "Conduit 16"); point accessories as a small symbol. Shown to the user as rendered pictures before it is final (as with the label redesign).
- **Conduit quantity in the BOM:** the **total length** per part number, with the **pieces nested** under it (each placed piece with where it runs and its length). *Interpretation to confirm when 7b starts: "pieces" = the placed pieces, not catalogue lengths.*
- **Tape layers:** set **per placement** (e.g. 2 layers on this stretch); BOM quantity = applied length × (1 + overlap/100) × layers.
- **Conduit size check:** a wire type with **no outer diameter gives a warning** (the check cannot be done for that bundle), rather than being skipped silently.
- **TPU splitters:** **one database part per configuration** (the part number encodes it, e.g. `SPL-Y-16-16-20`); the port diameters etc. are attributes of that part.

### Phase 7b decisions (from the user, 2026-10-11 — "use your suggestions"; built in section 98)
- **Where:** new Project Navigator tabs **BOM** (choose: a harness / a section / infrastructure), **Wire List**, **Segments**.
- **Infrastructure BOM:** until busbars exist (Phase 8) it lists **all devices** of all sections; the Section BOM shows the same devices per section.
- **Extra wire length:** a project setting for an allowance **per wire end** (stripping, crimping, service loop), **default 0 mm**; added to BOM wire lengths only.
- **Wires with unknown length** (not routed, or a segment without length): the BOM line shows the **known total plus "+ n wires without length"** in amber — never left out silently.
- **Seals** are chosen per sealed cavity from its Terminal Group by wire outer diameter; a wire **without an outer diameter gives a flagged "seal: diameter missing" entry** (consistent with the conduit check).
- **BOM lines are grouped by part number**, falling back to the component name when a part has none.
- **Accessories** (section 90): total length per part number with the **placed pieces nested** under it; tape = length × (1 + overlap/100) × layers; points and splitters counted.
- **Harness BOM content:** connectors (count), splices (BOM-class as lines, consumables counted at the bottom, threshold 10 mm²), wires (per type, total length), terminals (per wire end, unassigned ends flagged), seals, cavity plugs (empty cavities with a plug part in their group), accessories.
- **Wire list columns:** wire ID, net, from / to (component and pin), wire type, cross-section, length and length source (segments / manual / default for jumpers), current capacity, voltage drop; jumpers flagged; cable / conductor columns empty until Phase 8.
- **Segment / bundle report:** per harness segment — from / to node, length, wire count, the wires through it.

### Content per increment (from spec §6, §11, §15, §16)
- **7a:** accessory types in the database (conduit, corrugated sleeve, tape; clamp, grommet, label; TPU splitters Y / T / 3-axis), placement on harness sheets (span: start / end, also across segments and breakouts; point: offset from the nearest node; splitters at breakout points), applied lengths and quantities, checks (splitter port vs conduit OD, conduit undersizing, missing wire OD).
- **7b:** Harness BOM (connectors, splices, wires by type and total length, terminals / seals / cavity plugs counted, accessories), Section BOM, Infrastructure BOM (devices only until busbars in Phase 8), wire list (net, from / to, type, cross-section, length + source, current capacity, voltage drop), Segment / Bundle report — previews in the Project Navigator.
- **7c:** Excel / CSV / PDF exports of those, plus connection list, unconnected pins, unassigned wire types / terminals, design rule violations. HV assembly and module reports wait for Phases 8 / 11.

---

## 91. Appearance: Refined Style, Classic to Roll Back To

**Request (user, 2026-10-09):** the UI looks a bit cartoonish and should be more elegant; net labels and sheet ports are too bulky. A new design is wanted, with the option to roll back to the current one. Asked whether to do this now or later: **now**, before Phase 7 adds accessories and BOM previews and Phase 9 reuses the canvas drawing for PDF/DXF, so new items are built in the new style from the start.

**Now** (`app/utils/theme.py`, View → Appearance ▸ Refined / Classic):
- **Two styles, switched live** (the open sheet is redrawn in place, zoom and position kept; the trees are rebuilt). It is a user preference (`app_settings("Appearance")`), not part of the project. **Refined is the default**; **Classic is the original look, exactly**, to roll back to.
- **Refined canvas:** slate ink on white instead of blue boxes, dark-slate wires, one blue accent for selection (instead of orange), a lighter grid and canvas.
- **Net labels:** no green box or leader. One line of plain text just above the wire: the net name (teal, semi-bold, 2.2 mm), then beside it in grey (1.6 mm) the wire's ID and its type without the "WIRE-" prefix, e.g. "IGN_FEED  W001 · 1.0mm²-RD". A short "/" tick crosses the wire where the label sits. A faint page-coloured backing keeps a wire passing behind the text from running through it. Selected: a soft blue rounded background. Italic still means "shows the wire's net, does not name it". *(Revised after the user's review, 2026-10-09: first version had the wire type below the wire and a dot.)*
- **Sheet ports:** a slim outlined off-page connector (3 mm high) with the port name inside in dark semi-bold and the net in grey; no purple. The pointed end shows the direction: **out** points away from the wire, **in** points towards it, **both** has two points. Upright text at any rotation, as before.
- **Trees and buttons:** line icons drawn for folders, sheets, harness sheets, sections, harnesses, connectors, splices, devices, wires, looms, terminals, Unassigned and child placements, instead of emoji in the row text. The harness-sheet indicator becomes a small coloured dot on the connector's icon. Buttons read "New Sheet" instead of "＋ New Sheet".
- **Unchanged in both:** colours that mean something — unset length and verify amber, scale check green / red, harness conflict magenta, HV orange, the yellow Device Tree highlight.
- **For later code:** canvas items take their neutral colours from `theme.PAL` at paint time (not fixed constants), tree rows use `theme.tree_text()` / `theme.tree_icon()`, button captions `theme.plus()`, and `theme.draw_text_mm()` gives text at any mm size (font pixel sizes are whole mm otherwise).
- **Not restyled yet:** the Database Editor's own panels follow the style when reopened, but its symbol previews and dialogs are unchanged; the ruler and minimap keep their colours. Component symbols from DXF are drawn as imported.
- **Comparison images** (Classic vs Refined: labels, sheet port, a logical sheet, a harness sheet) are in the project folder `UI Proposal/`.

**Tests:** `tests/test_appearance.py` (6): Refined default and Classic restoring the original colours exactly, the stored preference; meaningful colours equal in both; label text above / wire type below the wire vs the classic box; port outlines per direction; tree rows with icons vs emoji and button captions; the live switch keeping the same scene and the view centre. Device Tree and placement tests now build expected row texts with `theme.tree_text`, so they hold in both styles. Suite: 298 passing.

Hand-test list: `Test Lists/Appearance - Hand Test List.md`.

---

## 92. Text Size per Sheet and per Label

**Request (user, 2026-10-09):** adjustable label size. Options proposed: (A) per sheet with a project default, (B) per label, (C) both. **Decision: C, A first then B; sheet ports follow the same size; several selected labels can be changed at once.** On 1:1 sheets the default stays as it is (100 %), with the possibility to increase it. This also resolves the open point of section 54 (text unreadable on 1:1 sheets at fit-to-window zoom).

**Sheet size** (Sheet → **Text Size…**, `TextSizeDialog`):
- **Project default** (project setting `text_scale`, 100 %) and **this sheet's own size** (`sheets.text_scale`, NULL = the project default), 25–1000 % in 25 % steps.
- **What it sizes:** net labels and sheet ports; on harness sheets also the connector / device reference / splice boxes and their names, breakout points and their labels, jumper loops, and the segment labels ("S1  500 mm"). **Not:** segment lines (they keep their width), wires and component symbols, and wiring tables (their own corner-handle size).
- **How:** `SheetScene.text_scale`, set when a sheet opens before its items are added. Items scale themselves when added to the scene (`apply_text_scale`, on `ItemSceneHasChanged`), so labels placed later come in at the sheet's size; `set_text_scale` rescales everything at once (applied live after the dialog). Labels and ports scale about the point where they sit on their wire, nodes about their centre, so nothing moves; segment labels scale only their text.

**Own size of a label or port** (right-click → **Text Size ▸**):
- **Sheet Size (n %)** (no own size), **75 / 100 / 125 / 150 / 200 / 300 %**, **Custom…** (25–1000 %). The current choice is ticked; mixed selections tick nothing.
- **Several at once:** right-clicking a label or port that is part of a selection applies it to every selected label and port ("Text Size (3 selected)").
- Stored in `net_labels.text_scale` (ports share that table), NULL = the sheet's. An own size wins over the sheet's.
- Labels now have a right-click menu: Rename…, Text Size ▸, Delete Label. Ports gained Text Size ▸.

**Schema:** migration 12 (schema version 12): `sheets.text_scale`, `net_labels.text_scale`.

**Tests:** `tests/test_text_size.py` (5) and `tests/test_text_size_harness.py` (1): project default and sheet size; labels and ports scaling live and after reopening, about their wire / connection point, new labels at the sheet's size; three selected at once, the menu entries and ticks, own size winning over the sheet's, Custom…, back to the sheet's, kept after reopening, range check; the dialog; harness nodes and segment labels scaling while segment lines and wiring tables do not; the migration columns. The migration tests of sections 54 and 83 trim the new sheet column too. Not applying the sheet size on open, or ignoring a label's own size, fails tests. Suite: 304 passing.

Hand-test items T1–T7 added to the Appearance list.

---

## 93. Net Labels in Columns; Rotated Labels; Align Labels; Wire Info Show / Hide

**Reported (user, 2026-10-09):** labels on wires one above the other do not line up, because net names and wire info differ in length. Options discussed: the user's idea (slash between a right-aligned name and the info), two separate labels (name + info tag), and automatic columns. **Decision: automatic columns (option A), with Align Labels and Wire Info Show / Hide; and rotated labels lining up on the same y.**

**Columns** (`app/canvas/label_columns.py`, refined style only):
- Labels form a column when they sit at the **same x** (horizontal labels, wires stacked one above the other) or the **same y** (rotated labels, wires side by side), have the **same text size**, and each is at most **10 label heights** (about 32 mm at 100 %) from the next in the stack.
  - *Fix after hand-testing (2026-10-09):* the first limit, 3 label heights (~10 mm), was too tight for vertical wires, which are usually drawn further apart: after Align Labels only the slashes lined up. Labels land on their wire exactly where dropped, so they share an x / y only when lined up on purpose, and a generous gap is safe. Test: rotated labels on wires 12 mm apart line up.
- In a column the wire info of every label starts at one position: just after the longest net name in the column (`NetLabelItem.set_info_column`). Each label still shows only its own info; a label on its own is unchanged. The slash and the name stay at the start, so nothing runs into components to the left.
- Worked out again after anything that changes labels: wire sync (moves, renames, rotation, wire info), text size, appearance switch. Classic: no columns.

**Rotated labels:** `net_labels.rotation` (in the schema since Phase 3, not drawn until now) is applied. **R** (or right-click → Rotate) switches a selected label between horizontal and **vertical, reading upwards** (270°), about the point where it sits on the wire; the text is then to the left of a vertical wire. Saved like a move.

**Align Labels** (right-click one of several selected labels → **Align n Labels to This One**): horizontal labels move to its x, vertical ones to its y, each sliding along its own wire; a label whose new point would leave its wire, or that runs the other way, stays (the status bar says how many). Then the column forms.

**Wire Info ▸ Show / Hide** (right-click, also for several selected): hides the ID and type beside the name (`net_labels.show_info`, migration 13, schema version 13). A hidden one is left out of its column.

**Tests:** `tests/test_label_columns.py` (8): a stack lining up after the longest name, a single label unchanged, classic without columns; a gap and a different text size breaking the column; rotated labels lining up on the same y and reading upwards left of the wire; R rotating and saving; Align Labels (moved, the other orientation skipped, saved, then a column; off the wire skipped); Show / Hide with the menu, the rest still lining up, kept after reopening; the migration column. Ignoring the column position, grouping vertical labels by x, or not checking the wire when aligning each fails tests. Suite: 312 passing. Rendered and checked: `UI Proposal/5 Label columns - Refined.png`.

Hand-test items L1–L6 added to the Appearance list.

---

## 94. Phase 7a — Harness Accessories

Built to the decisions of section 90 (spec §6, §11, §16).

### Library (`app/models/accessory.py`, Database Editor)
- **Component type `accessory`**, sub-types: **conduit, corrugated sleeve, tape** (span), **clamp, grommet, label** (point), **TPU splitter Y / T / 3-axis** (one part per configuration; the part number encodes it).
- **Attributes per sub-type** (spec §6), entered in the New / Edit Component dialog on a page built for the chosen sub-type: conduit inner / outer diameter, catalogue length, bend radius, type; sleeve diameters, split / unsplit; tape width, thickness, overlap %, type; clamp bundle range, hole Ø, material, fixing; grommet diameters, panel thickness range, material; label width, height, print type; splitter port A / B / C inner Ø and insertion length, wall thickness, divergence angle (Y), Shore hardness, colour, print reference.
- The component browser lists them under **Harness Accessories**. "Place on Sheet" for an accessory starts the Place Accessory tool on a harness sheet.
- **Seed library** (`seeds/components.json`): 11 demo accessories — conduits NW10 / NW13 / NW17, a split sleeve, PVC and fabric tape, a P-clamp, a grommet, a heat-shrink label, splitters SPL-Y-16-16-16 and SPL-T-16-16-13 (part numbers blank except the splitters' configuration codes; "demo data, not a verified part"). The seed wires now have typical **outer diameters** (FLRY-B: 0.5 mm² 1.6, 1.0 mm² 1.9, 1.5 mm² 2.1, 2.5 mm² 2.7 mm) so the conduit check has data. Existing projects get them via Library → Import Library… (existing names are skipped, so their wires keep their 0 diameter).

### Placing (`app/canvas/accessory_layer.py`; Draw → Place Accessory…, **A**, harness sheets)
- Choose the part, then:
  - **conduit / sleeve / tape:** click the start on a segment, then the end. On the same segment it covers that stretch; on another segment it **runs along the segments between, across breakout points** (shortest path), with no splitter needed. It follows **top-level segments**, so a splice does not cut it.
  - **clamp / grommet / label:** click its point; it is measured from the nearer end node. A label asks its text.
  - **TPU splitter:** click a breakout point with exactly 3 branches (one splitter per breakout).
- A click within 3 % of a segment end counts as at the node. Escape drops a pending start point, then leaves the tool.
- **Storage:** new table `accessory_placements` (migration 14, schema version 14): spans as the ordered top-level segment path from a start node, with a start distance from the start node and an end distance from the end node — **mm** when the segment has a length (typed or from the click), else the **clicked fraction**, which becomes mm once the length is typed. Points: segment, node and distance; splitters: node. The unused Phase 1 table `harness_accessories` stays untouched.
- **Accessory Properties** (double-click, or right-click): exact start / end distances (a span), tape **layers** (per placement), distance and the node measured from (a point; switching keeps the point), label text; the applied length and tape needed update live. Right-click → Delete; the Delete key works too.

### Drawing (`app/canvas/items/accessory_items.py`)
- **Span:** a translucent band (3.4 mm at 100 % text size) along the segments it covers, under the segment line, with end ticks and a label on the side opposite the segment labels, e.g. "Conduit Ø13 · 870 mm", "Tape 19 ×2 · 120 mm" ("length ?" until known). Several on one segment are drawn side by side (lanes). Colours: conduit slate blue, sleeve teal, tape ochre.
- **Point:** a clip with its fixing (clamp), a ring (grommet), a tag with its text (label), turned across the bundle.
- **Splitter:** a badge (Y / T / 3D) on the breakout point.
- Sizes follow Sheet → Text Size (so they stay visible on 1:1 sheets); everything follows node moves and length changes.

### Lengths and quantities (`accessory_queries`)
- **Applied length** = the typed lengths of the path's segments − start distance − end distance (unknown while a segment on it has no length).
- **Quantity per placement:** span = applied length; **tape = applied length × (1 + overlap/100) × layers**; point / splitter = 1 piece. The BOM (7b) adds these up per part number, with the placed pieces nested under the total (section 90).

### Checks (harness sheet DRC, all warnings)
- `ACC_CONDUIT_SIZE`: the estimated bundle (1.25 × √Σ d²) on a segment is larger than the conduit's inner diameter.
- `ACC_WIRE_OD`: a conduit's bundle cannot be checked because a wire on it has no outer diameter (or no wire type) — decision 4 of section 90.
- `ACC_SPLITTER_PORT`: a conduit ending at a splitter's breakout (within its insertion length) fits none of its free ports (port inner Ø vs conduit outer Ø, ±0.5 mm).
- `ACC_LENGTH`: a span's length is unknown (a segment without length).
- `ACC_PATH`: a span no longer follows connected segments (the harness was changed under it).
- `ACC_POSITION`: a point is beyond the end of its segment.

### Demo
`scripts/build_demo_project.py` now writes **`Phase 7/testProject/Phase7aDemo.dhelms`** (new; earlier demos untouched). Engine Harness: a conduit NW13 from 50 mm after A1 across BP1 to 30 mm before X1 (870 mm, one piece), conduit NW10 on S3, 2 layers of tape over the first 120 mm of S1, a clamp, a grommet and a label "X7 FEED" (S3 is given 200 mm). Lighting Harness: conduit NW13 on S1 (across SP1), S2 and S3, joined at BP1 by SPL-Y-16-16-16. Rendered and checked: `UI Proposal/6 …` and `7 …` (the decision of section 90 to show the look as pictures first). **Known:** a point accessory placed exactly halfway along a segment sits under that segment's label.

### Tests
`tests/test_accessories.py` (16): a span on one segment either way round, across a breakout point both ways and onto the other branch, node snapping, across a splice, tape quantity with overlap and layers, unknown length until typed, typed distances and their refusals, refusals without a connection or of zero length; points measured from either node, labels, the 3-branch splitter rule and wrong kinds; bundle size and missing wire diameters, splitter ports, length and broken-path warnings; the tool through the editor (span across BP1 by two clicks, Escape, a label with text, a splitter, following a node move, Properties typing a distance, Delete); the Database Editor fields; the migration table. Seed importer counts updated (18 → 29 parts). Breaking the tape factor, the start-distance direction, the conduit size check, the 3-branch rule or the node-move redraw each fails tests. Suite: 328 passing.

Hand-test list: `Test Lists/Phase 7a - Hand Test List.md`.

---

## 95. Device Tree: Accessories Under Each Harness

**Request (user, 2026-10-11):** the accessories of a harness should appear in the Device Tree under it, next to Connectors, Splices and Wires. **Never specified before:** spec §7.1 lists only connectors, splices and cable assembly ends under a harness, and section 27's layout has no accessories (only an unconfirmed idea of linking an accessory to a loom).

**Now** (`DeviceTreePanel._fill_harness`, `accessory_queries.tree_text`):
- An **Accessories (n)** group after Wires, **one row per placed piece**, sorted by kind (conduit, sleeve, tape, clamp, grommet, label, splitters) and part: type and size, part name, a label's text, where it runs, and its length — e.g. "Conduit Ø13   CONDUIT-NW13-PA6   S1 → BP1 → S2   870 mm", "Tape 19 ×2   TAPE-PVC-19-BK   S1   120 mm (tape 360 mm)", "Clamp   CLAMP-P-13   S1 (300 mm from A1)"; "length ?" until the segments have lengths. These are the pieces 7b's BOM will total per part number.
- **Double-click** (or right-click → Show on Harness Sheet): its harness sheet opens with the accessory selected and centred; the status bar says where it runs.
- **Right-click:** Accessory Properties… / Delete Accessory; several selected → Delete n Accessories; the Delete key too. The open harness sheet redraws.
- **Cmd/Ctrl+click an accessory on the sheet** highlights its row.
- The tree follows placing, editing and deleting on the sheet (through the harness editor's change signal), and keeps rows' expansion and selection like the others (section 81).

**Also fixed:** the demo builder reused the names `s1`–`s3` for segments, shadowing the sheet variable `s1` used earlier (found by Pyright; harmless at run time because of the order, renamed).

**Tests:** 3 new in `tests/test_accessories.py` (the group and row texts; double-click opening the sheet with the accessory selected, the Cmd+click highlight, Properties from the tree, Delete removing them from the sheet too; placing on the sheet showing in the tree); the mixed-selection note test updated. Suite: 331 passing. Hand-test items G1–G5 added to the Phase 7a list.

---

## 96. Logical Sheets: Selecting and Moving Several Items; Wires on Top of Each Other

### Requests and decisions (user, 2026-10-11)
- **Shift+click** selects several components / connectors / devices to move together (Cmd+click stays the Device Tree highlight); also a **Shift+drag selection box**; **arrow-key nudging**.
- Wires follow **live** while dragging; labels on wires move with them.
- **Rule:** two wires may lie on top of each other only if they **share an end on one side and end on different pins on the other** (the drawn line visibly splits): allowed X1:1 → X2:1 and X1:1 → X2:2; not allowed X1:1 → X2:1 twice (one unsplit line, two wires), nor two wires sharing nothing. Two wires between the **same two pins on separate routes**: a **DRC warning**.
- **Refused while drawing; after moving: not undone**, shown in a warning colour, status bar, DRC.
- To fix an overlap: **click again to cycle** through the wires lying there, and **drag a selected leg** ("select first, then drag").

### Selecting (`SheetScene._select_press`, `_finish_band`, `_cycle_wires`, `helpEvent`)
- **Shift+click** adds an item to the selection or takes it out (components, wires — as whole wires —, labels, ports). **Shift+drag on empty canvas** draws a selection box; what lies fully inside is added. A plain click selects one item, a plain drag pans, Esc clears (sections 57, 89).
- **Click again to cycle:** a second click on the same spot (within 1 mm) where wires lie on top of each other selects the next one there, in a fixed order; the status bar says "W003, leg 2 (2 of 2 here) — click again for the next". The selected wire is drawn on top (section 77). **Hover** where several wires lie: the tooltip names all of them.

### Moving (`app/canvas/move_session.py`)
- **MoveSession**, started when a selected component / label / port is dragged, or by the **arrow keys** (one snap-grid step):
  - a wire whose **both ends move** (on pins of moved components or on selected ports), or that is **selected itself**, **moves whole**, keeping its shape;
  - a wire with **one end moving stretches** (that end rerouted at right angles, `move_end`, as before);
  - **junctions** in the middle of a wire that moves whole move with it, and wires *ending* on such a junction then have a moving end; a junction whose wire does not move stays, so connections never break;
  - **labels** on a wire that moves whole move with it; on a stretched wire they keep their place along their leg, so they stay on the wire; label columns re-align afterwards (section 93).
- **Live:** wires, labels and junctions follow while dragging, in memory only. On release the result is stored (`selection_moved` → `MainWindow._on_selection_moved`: wire points, labels, junctions), **before** the moved items report their own positions, then nets are re-derived once.
- **Mated connectors:** the mating snap (section 53) ignores connectors that move along, so two selected mated connectors move together; one moved alone still snaps / unsnaps as before. *(Correction of an earlier remark that mated connectors always move together.)*

### Dragging a wire leg (`LegDrag`)
- **Select first, then drag:** pressing on the selected leg of a selected wire drags that leg sideways (snapping to the wire grid); a drag on an unselected wire still pans (the canvas lets that one press through, `SheetCanvas._starts_left_pan`).
- The legs before and after it stretch. A leg that starts or ends on a **pin, port or junction keeps that end** and gets a short stub and jog (2 mm, or a third of the leg); a loose end moves with the leg.
- **Angled legs** (drawn with Shift) *(added after hand-testing, 2026-10-11; the first version refused them, the second moved them only along their normal, so between two horizontal legs they could not go up or down)*: the leg **follows the mouse** in wire-grid steps (x and y), **keeping its angle and length**. At each corner the drag is split along the neighbouring leg: the part *along* it slides the corner, the part *across* it becomes a **new leg** — between two horizontal legs, left / right slides the corners, up / down grows **vertical legs** from the horizontal legs' ends, diagonally both. An angled leg on a pin keeps the pin and its stub; the stub joins the moved leg with a leg in the drag direction. Right-angle legs keep moving only at right angles to themselves. Tests: sideways (corners slid, no new legs), up (vertical legs grown: exact points), diagonal, stored; a leg from a pin keeping it. Suite: 347.
- Labels on the leg move with it, others on the wire stay on it; a junction on the leg moves, and wires ending there follow.
- A press and release without moving is a click — the click-again cycling above.

### The rule (`app/utils/wire_rules.py`, `app/database/wire_rule_queries.py`)
- **On top** = along the same line for more than 0.5 mm (crossing or touching at one point is not). Ends are keyed by pin (a splice port is its own pin), sheet port, else position.
- **While drawing** (`WireTool._refused` → `SheetScene.wire_refusal`): a leg on top of a wire that does not share the new wire's start is refused at once; the click that finishes a wire is refused if it would make an unsplit duplicate. The status bar says why; the drawing stays, so another route can be clicked.
- **After moving:** both wires turn **red** (`WireItem.set_overlap`, tooltip), the status bar names them, and DRC reports **`WIRE_OVERLAP`**. **`WIRE_DUPLICATE`**: two wires between the same two pins on separate routes. Existing drawings are not changed.
- **Found on the way:** a splice test drew a 4th wire from X1:2 straight on top of W001's leg — now refused; the test approaches the splice from above.

### Tests
`tests/test_move_selection.py` (13): the user's allowed / not-allowed cases, crossing and touching, duplicates, refusal while drawing (also through the real tool); red marks and WIRE_OVERLAP / WIRE_DUPLICATE; a wire between two moved connectors moving whole, one moved end stretching with its label staying on the wire (both stored); a real Shift+click selection (in, out, in) and drag moving everything; the Shift+drag box; an arrow key nudging with the wire following; a junction moving with its wire and the wire ending there following; dragging a selected leg (real mouse), a pin-to-pin leg getting jogs at both ends; click-again cycling; wires following mid-drag with nothing stored until release. The pan test now checks that a drag on an unselected wire pans (a selected leg is dragged instead). Removing rigid moving, the jog, the rule, the drawing refusal, live following, Shift-toggling or junction following each fails tests. Suite: 344 passing.

Hand-test list: `Test Lists/Moving and Selecting - Hand Test List.md`.

---

## 97. Net Labels Show Every Wire on a Shared Leg

**Request (user, 2026-10-11):** a net label placed on a leg that two or more wires run along (from one pin — allowed by the rule of section 96) showed only one of them; it should show all wires coming from that pin / point.

**Now** (`wire_links.refresh_label_displays`, `wires_along`, `NetLabelItem.set_wire_info(…, more)`):
- The label lists **every wire lying along the same leg at its point**, in wire-ID order: "**FEED**  W001 · 1.0mm²-RD, W004 · 0.5mm²-BK". The net name is shown once (wires from one pin are one net). Classic style: the wire types under the name, joined ("WIRE-1.0mm²-RD, WIRE-0.5mm²-BK").
- **Only wires running together count:** a wire that merely crosses at the label's point is not listed. Where the label sits past the split, only the wire(s) still running there are shown.
- **Crossings:** `wire_under_label` now prefers the wire running in the label's own direction (a horizontal label sits on a horizontal leg; rotated: vertical), in the display, moving and Align Labels. Previously the first wire found was taken, which at a crossing could be the crossing wire.
- Column alignment (section 93) uses the whole info text, so a column with such a label still lines up.

**Tests:** 1 new in `tests/test_move_selection.py` (two wires from X1:1 along y 44 and a crossing wire: both listed, the crossing one not; classic types joined; after moving the label past the split only one). Suite: 345 passing. Hand-test item R7 added to the Moving and Selecting list.

---

## 98. Phase 7b — BOMs, Wire List and Segment Report

Built to the 7b decisions of section 90 (the user: "use your suggestions"). Previews only; exports are 7c.

### Where (Project Navigator)
- The **BOM** and **Wire List** stubs are replaced, and a **Segments** tab is added. Each report tab reloads when it is shown and when the project changes (`reload_nets`).
- **BOM tab** (`app/windows/panels/report_panels.py`, `BomPanel`): a chooser with every harness ("Harness — …"), every vehicle section ("Section — …") and "Infrastructure — all devices". Columns: Part number, Name, Description, Qty, Unit, Note. The category rows are bold, and each line's pieces are nested under it. **Expand All** / **Collapse Pieces** buttons. A line with a note is **amber**. The summary reads "n lines, m with notes".
- **Wire List tab** (`WireListPanel`): "All wires" / one harness / "Not in a harness". It is sortable, and double-clicking a row opens the wire (as from the Net List).
- **Segments tab** (`SegmentPanel`): the harnesses that have a harness sheet.

### Data (`app/database/report_queries.py`; no Qt)
- **Models:** `Bom(title, lines)`, `BomLine(category, part_number, name, description, quantity, unit, note, pieces)`, `BomPiece(text, quantity, warn)`.
- **Grouping:** lines are keyed by **part number, else the component name**, within the categories Connectors, Splices, Wires, Terminals, Seals, Cavity plugs, Accessories, Consumables (Devices for section and infrastructure BOMs).
- **Harness BOM** (`harness_bom`):
  - **Connectors:** counted, with the designations as pieces.
  - **Splices:** the splice class (section 63, threshold 10 mm²) puts a BOM-class splice under Splices and a consumable under **Consumables** (at the bottom). A splice whose class cannot be decided gets a note.
  - **Wires:** per wire type, the **total routed length** plus **2 × the wire end allowance** per wire. The pieces are the wire IDs with their length, e.g. "W001 · 1300 mm + 2 × 10 mm". Wires without a known length are counted in the note "**+ n wires without length**" (amber), and the line keeps the known total. Wires without a type are listed as "(no wire type)" with their known length and the note "n wires without a wire type".
  - **Terminals:** one per wire end on a connector pin (splice ports have none), chosen from the pin's Terminal Group by cross-section. The pieces are the cavities ("X1:1 · W001"). Unassigned ends are collected under "(no terminal)" with the note "n wire ends without a terminal".
  - **Seals:** for a pin whose group has seals, the seal is chosen by the wire's **outer diameter**. A wire without an outer diameter gives the flagged entry "**(seal: diameter missing)**". A diameter that no seal fits gives "(no seal for Ø x mm)".
  - **Cavity plugs:** every **empty cavity** of a harness connector whose group has a cavity plug part.
  - **Accessories:** from section 94. Spans give the **total length per part with the placed pieces nested** (where each runs, e.g. "S1 → BP1 → S2", and its length). Tape is length × (1 + overlap/100) × layers. Points and splitters are counted.
- **Section BOM / Infrastructure BOM** (`section_bom`, `infrastructure_bom`): devices, counted by part. Infrastructure lists **all devices** until busbars exist (Phase 8). A device in no section gets the note "a device in no section".
- **Settings** (Project Settings dialog): **Wire end allowance** (mm per wire end, default 0; added to BOM wire lengths only) and **BOM length unit** (mm / cm / m; wires and spans are shown in it, to 3 decimals).
- **Wire list** (`wire_list`): one row per **physical wire** (port-joined parts are one wire). Columns:
  - wire ID, net, harness, from, to (component:pin), kind ("Jumper");
  - wire type, mm², colour, length and **length source**: "Segments", "Manual", "**Default — verify**" (a jumper at its default length), the routing message when it cannot be routed, or "not in a harness";
  - **current capacity** (`wire_calc.current_capacity_a`), expected current and **voltage drop**;
  - Cable and Conductor (empty until Phase 8).
  A row is amber when its length is unknown, it has no wire type, its default length needs verifying, or its current exceeds the capacity.
- **Voltage drop:** the wire list shows the **one-way** drop over the wire's own length (`wire_calc.wire_voltage_drop_v` = the round-trip `voltage_drop_v` / 2). The return path is a separate wire, with its own row.
- **Segment report** (`segment_report`): per leaf segment (split segments as their parts): label, from / to node, length ("not set" in amber), wire count and the wire IDs through it.

### Demo
`scripts/build_demo_project.py` now writes **`Phase 7/testProject/Phase7bDemo.dhelms`** (new; the 7a demo, which the user has edited, is untouched). It is the 7a demo plus BOM data: the DT contact group has wire seals by outer diameter (1.35–2.0 mm "SEAL-DT-GN (demo)", 2.01–3.0 mm "SEAL-DT-GY (demo)") and a cavity plug "PLUG-DT-SZ16 (demo)".
- Engine Harness: 15 lines, 4 seals and 2 plugs.
- Body Harness: an untyped wire, 5 ends without a terminal and a "seal: diameter missing" entry.
- Lighting Harness: the conduit pieces nested.
Demo part numbers, not verified.

### Tests
`tests/test_reports.py` (10) and `tests/test_reports_splices.py` cover:
- connectors and wires per type, by part number and by name;
- the allowance and the length unit (1300 mm + 2 × 10 mm = 1.32 m);
- unknown lengths and untyped wires noted;
- terminals per end, "(no terminal)", seals by OD and "diameter missing", plugs only in empty cavities;
- accessories in total with nested pieces, tape factor, clamps counted;
- section and infrastructure BOMs;
- the wire list (lengths, sources, jumper "Default — verify", one-way drop);
- the segment report;
- the Navigator tabs (choices, categories, double-click opens the wire);
- the Project Settings fields;
- splice classes (an unknown class noted, consumables after a threshold change, category order).

Breaking any of these fails tests: the allowance, the empty-cavity check for plugs, the seal fit, the consumable class, the one-way drop, the untyped note. Suite: 358 passing; Ruff and Pyright clean.

Hand-test list: `Test Lists/Phase 7b - Hand Test List.md`.

---

## 99. Project Navigator: Double-Click Shows a Row on Its Sheet

**Request (user, 2026-10-11):** as in the Device Tree, double-clicking a row in the Project Navigator should show the component. Until now this only worked with the harness sheet already open.

**Now** (`MainWindow.show_report_items`; `report_panels`):
- **Whichever sheet is open,** the needed sheet is opened, the items are selected and centred, and the main window comes to the front.
- **BOM:** every piece carries what it counts (`BomPiece.ref`: an instance, a wire or an accessory placement).
  - **Double-click a piece** to show that one thing. **Double-click a line** to show all its pieces (e.g. DT04-2P → X2 and X3). A category row does nothing.
  - A **harness BOM** goes to **that harness's sheet**: connectors and splices as their nodes, a wire as the segments it runs through, a jumper or unrouted wire as its connector(s), and accessories.
  - Terminals, seals and cavity plugs show their **connector**.
  - A **section / infrastructure BOM** goes to the device's main placement on its **logical sheet**.
  - A harness without a harness sheet falls back to the logical sheet.
- **Right-click** (BOM): **Show on Harness Sheet** / **Show on Logical Sheet**. Accessories exist only on harness sheets, so the logical option is greyed out for them.
  - On a logical sheet the open sheet is used if it has any of the items; otherwise the first sheet that has them. The status bar says if there are more on other sheets.
- **Wire List:**
  - **Double-click** a wire in a harness to show its route on the harness sheet (status: "Wire runs through S1 + S2 — 950 mm"). A wire in no harness is shown on its logical sheet.
  - **Right-click** offers Show on Harness Sheet, Show on Logical Sheet and **Wire Properties…**. Wire Properties used to open on double-click; now it is on right-click, as in the Device Tree.
- **Segments:** double-click selects the segment on the harness sheet.
- The Nets tab was left unchanged here; it follows in section 100.

**Tests:** `tests/test_reports_navigate.py` (8). They cover:
- a line and a piece opening the harness sheet from the logical sheet;
- the wire route, and a jumper showing its connector;
- a terminal piece showing its connector, and category rows doing nothing;
- an accessory piece;
- right-click to the logical sheet and back;
- a section BOM going to the logical sheet;
- the Wire List (double-click, right-click logical, Wire Properties);
- Segments.

Breaking the logical choice, the jumper fallback or the choice of sheet each fails tests. All BOM rows and wires of the 7b demo were run through it on a copy. Suite: 366 passing.

Hand-test items K1–K7 in `Test Lists/Phase 7b - Hand Test List.md`.

---

## 100. Navigator: Items Not on a Harness Sheet; the Nets Tab

**Report (user, 2026-10-11):** a net that exists only on a logical sheet did not open the logical sheet on double-click; it was only selected when the logical sheet was already open.

**Causes:**
- **Nets tab:** a double-click still opened Wire Properties (section 99 had left it unchanged). With a harness sheet open, `open_wire_properties` stayed on that sheet even for a wire that is not in its harness, so nothing was shown.
- **BOM:** a connector assigned to a harness but **not yet placed on its harness sheet** opened that sheet with nothing to show.

**Now:**
- **Nets tab** (`NetListPanel.show_requested`):
  - **Double-click a net** to select all its wires on the logical sheet. The open sheet is used if it has them, else the first sheet that does.
  - **Double-click a wire** to show it on its **logical sheet**, whichever sheet is open. Nets belong to logical sheets, so this is the default here; the Wire List shows harness wires on the harness sheet.
  - **Right-click:** Show on Logical Sheet, Show on Harness Sheet (for a wire in a harness), Wire Properties….
- **Not drawn on the harness sheet yet:** a harness report row whose items are not on the harness sheet goes to the **logical sheet**. That means a connector not placed there, or a wire neither routed nor ending on a placed connector. The status bar says "Not on the harness sheet yet — selected on its logical sheet." Right-click → Show on Harness Sheet still opens the harness sheet if wanted. A harness without a harness sheet already went to the logical sheet.
- **Wire Properties** (from any list) stays on the open harness sheet only when the wire is routed in that harness. Otherwise it opens the wire's logical sheet first.
- `get_net_wire_list` rows carry `harness_id`.

**Tests:** 3 new in `tests/test_reports_navigate.py`:
- a connector in the harness but not on its sheet goes to the logical sheet, while a drawn one goes to the harness sheet;
- the Nets tab opens the logical sheet from a harness sheet (a net row, a harness wire), and right-click opens the harness sheet;
- Wire Properties for a wire not in the open harness goes to its sheet.

`test_phase5_ui` was updated for the double-click. Undoing the fallback, the Wire Properties check, or the Nets tab's logical default each fails tests. Suite: 369 passing.

Hand-test items K8–K10 in `Test Lists/Phase 7b - Hand Test List.md`.

---

## 101. Sheet Tabs and Split View — Decisions Recorded in Advance

Built in section 102. The user asked on 2026-10-11 for this to be discussed first ("Don't build yet"), then said "Start now".

### Request (user, 2026-10-11)
- Sheets open as **tabs**: e.g. five sheets open to work on, and the **Sheet tree shows which sheets are open**. Closing a sheet removes it from the tabs.
- An option to show open sheets **next to each other**.
- An earlier idea, a checkmark for "sheets opened at some point", is replaced by this: the mark means "open as a tab right now".

### Decisions (from the user, 2026-10-11)
- **Tabs:**
  - Opening a sheet (Sheet tree, Device Tree, Navigator) opens it in a new tab, or switches to its tab if it is already open.
  - Closing a tab (×, ⌘W) only closes the view. Nothing is deleted, and changes stay in the working copy until Save.
  - Each tab keeps its own zoom and scroll position.
- **Sheet tree:** open sheets are marked; the active one stands out more. Closing the tab removes the mark.
- **A sheet is shown in only one place:** one tab, in one area, never in two areas at once.
- **Start:** a project opens with **no sheet open**. The drawing area shows a hint ("Open a sheet from the Sheet tree"), and the user chooses the first sheet. Open tabs are not restored when a project is reopened.
- **Layouts:** one area, **left / right**, **top / bottom**, **four quadrants**. Every visible sheet can be edited; the area clicked last is active for menus, tools, the Device Tree and the Navigator, and is outlined.
- **Moving a tab to another area:** **both** dragging it there and right-click → Move to Left / Right / Top / Bottom.
- **Keeping sheets up to date:** after a completed change on one sheet (not during a drag), the other visible sheets redraw from the project; hidden tabs redraw when shown.
- **Jumping to an item** (Device Tree, Navigator, ports):
  - The item's **target sheet** is the one chosen as now (sections 85, 99, 100).
  - If that sheet is visible, the item is selected and centred there and the area becomes active.
  - If the sheet is open in a hidden tab, that tab comes forward in its area.
  - If the sheet is not open, it opens as a new tab in the active area.
- **Other visible areas — a preference, chosen by the user:** View → Show Found Items in → **All Visible Areas** (default) / **Target Sheet Only**.
  - *All Visible Areas:* every other visible sheet containing the item also selects and centres it. Example: X1 on the logical sheet on the left and on the harness sheet on the right. A wire is shown as the wire on a logical sheet and as its route on a harness sheet.
  - *Target Sheet Only:* the other areas stay as they are.
  - The choice is saved as a program preference (all projects), not in the project.
  - Hidden tabs are never changed. ⌘+click in one area highlights in the Device Tree as now, and with All Visible Areas it also shows the item in the other visible areas. Escape (Clear Highlight) clears every area.
  - A possible middle mode (select everywhere, centre only the target) was mentioned; it is not wanted unless asked for.

### Plan
1. **Rebuild underneath, no visible change:** everything belonging to "the open sheet" (scene, canvas, harness editor, current sheet; about 170 uses in `main_window.py`) moves into a sheet-view object, and the main window works through the active view. The whole suite must still pass.
2. **Tabs and split view** as one step, with its own hand-test list.
3. Then Phase 7c (exports).

---

## 102. Sheet Tabs and Split View (Built)

Built to the decisions of section 101 (the user: "Start now", 2026-10-11).

### Step 1 — one view per open sheet (no visible change)
- **`SheetView`** (`app/windows/sheet_area.py`) holds an open sheet's scene, canvas and harness editor.
- In `MainWindow`, `_scene`, `_canvas`, `_harness_editor` and `_current_sheet_id` are now **properties of the active view**. So the existing code, and the 238 uses in tests, work unchanged.
- **`_acting_on(view)`** runs code written for "the open sheet" on another view, e.g. while rebuilding a sheet that is not active.
- `_open_sheet` was split into:
  - `_new_scene`: page, grid, signals;
  - `_new_canvas`: signals, the click that activates;
  - `_build_view`: load the items, or the harness editor;
  - `_activate`: menus, status bar, Sheet tree.
- **Rebuilding keeps the canvas:** `SheetCanvas.set_sheet_scene` swaps in the new scene, so the zoom and centre stay.
- **`_open_sheet` keeps its old meaning for callers:** on the active sheet it reloads it (Database Editor edits, Assign Harness, deleted instances). Another open sheet is only rebuilt if the project changed since it was built.
- Re-deriving wire attachments and nets while showing a sheet is upkeep: a project unmodified before stays unmodified.

### Step 2 — tabs and areas
- **`SheetArea`** is the central widget while a project is open.
  - It has four `SheetPane`s; the layout shows 1, 2 or 4 of them. Each pane is a tab widget with closable, reorderable tabs.
  - **Layouts** (View → Sheet Layout): **One Sheet**, **Left | Right**, **Top / Bottom**, **Four Quadrants**. The choice is remembered as a program preference; this was not specified.
  - When a layout has fewer areas, their tabs move to the nearest remaining area (e.g. bottom right → right; everything → the one area).
  - An empty area says "Open a sheet from the Sheet tree".
- **A project opens with no sheet open.** The tools for logical and harness sheets are disabled until one is open.
- **Opening:**
  - Clicking a sheet in the Sheet tree (also the Device Tree, Navigator and ports) switches to its tab if it is open, else opens a new tab in the **active area**.
  - A sheet has **one view**, so it is never in two places.
  - Each tab keeps its zoom and position.
- **Closing:**
  - The tab's × or **File → Close Sheet (Cmd+W)** closes only the view; changes stay in the working copy.
  - The next tab of that area becomes active, else another visible sheet, else none.
  - Deleting a sheet closes its tab; renaming renames it ("&" is shown as typed).
- **Active area:**
  - A click in a sheet or its tab bar makes that area active. It is outlined in blue when more than one area is visible.
  - Menus, tools, the Device Tree, the Navigator, the status bar and the mode label work on the active sheet.
- **Moving tabs:**
  - **Drag** a tab out of its bar onto another area. Moving along the bar still reorders.
  - **Right-click a tab:** Move to (the other areas) and Close Sheet.
  - In the one-area layout the menu offers Move to Left / Right / Top / Bottom, which splits. With Left / Top the tab stays first and the other tabs go to the other side.
- **Sheet tree:** sheets open in a tab end in "•", and the active one is also **bold**. The tooltip says "Open in a tab (active)".
- **Keeping sheets current** (`_sync_views`, on the 500 ms timer and before switching sheets):
  - After a change (the project's change counter moved), every visible sheet other than the active one is rebuilt from the project.
  - A hidden tab is rebuilt when it is shown.
  - The active sheet made the change and is kept current by the code that made it, as before.
  - A rebuild of a sheet that is not active does not reload the Device Tree or the Navigator (`_background`).
- **Found items in the other areas** (`_found_items`, `_echo_found`):
  - Applies to Device Tree double-clicks (instance, placement, wire, accessory), Navigator rows (`show_report_items`) and Cmd+click on a connector or wire.
  - With **View → Show Found Items in → All Visible Areas** (default), every other visible sheet that has the item selects and centres it. A connector shows as its placement or node; a wire as the wire on a logical sheet and its route on a harness sheet.
  - **Target Sheet Only** leaves the other areas alone.
  - Hidden tabs are never changed.
  - **Escape** (Clear Highlight) clears every open sheet.
  - Jumps to a logical sheet prefer the active sheet, then one in view, then one open in a tab.
- **Minimap:** 180 px in a large view as before, smaller (down to 90 px) in a small area, so it does not cover the drawing.

### Tests
`tests/test_sheet_tabs.py` (17) covers:
- no sheet on open;
- tabs and the Sheet tree marks;
- the zoom kept per tab;
- closing tabs (×, Cmd+W, the last one);
- delete and rename (with "&");
- Move to Right splitting, and a click making an area active;
- Move to Left;
- a dropped tab;
- the layout remapping;
- a visible sheet redrawn after a change, and not again without one;
- a hidden tab redrawn when shown (tab click and Sheet tree);
- found items in all areas, and Escape;
- Target Sheet Only;
- Cmd+click on the other sheet, with a hidden tab left alone;
- navigation preferring the sheet in view;
- the minimap size;
- a tab drag starting only when leaving the bar.

Changed tests:
- `test_save_model` opens its sheet explicitly, and deleting the last sheet now leaves the empty area, not the welcome screen.
- Two tests in `test_reports_navigate` reload the open sheet after writing to the project directly, as the app does.
- `conftest` resets the layout and found-items preferences before each test.

Breaking the redraw, the found items, the activating click, the Sheet tree mark, the layout remap or the hidden-tab rebuild each fails tests. Suite: 386 passing. Rendered and checked offscreen on a copy of the 7b demo (two and four areas).

**Not covered by automatic tests:** a real mouse drag of a tab across areas; only the drag start and the drop are tested.

Hand-test list: `Test Lists/Sheet Tabs and Split View - Hand Test List.md`.

---

## 103. Renaming a Net Renames It Through Its Sheet Ports

**Report (user, 2026-10-11):** renaming a wire's net that goes to a sheet port did not rename the net connected to that port on the other sheet.

**Cause:**
- `rename_net` (Wire Properties) renamed the net and the net labels **on its own sheet only**.
- The sheet port kept the old net name. Its matching port on the other sheet kept naming that sheet's wire with the old name.
- Since a port names its wire's net, the open sheet could also fall back to the old name on the next sync.
- Editing a label's text changed only that label, which left two names on one net.

**Now** (`net_queries.rename_net`):
- **A named net is renamed on every sheet** (named means from labels, ports or typed). Same-named nets on any sheet are one net (spec §8.1), so a rename must not split it. That covers:
  - its nets;
  - the **net labels** with the old name;
  - the **sheet ports** naming it, which get the new net name.
- **A port called after the net** (port name = old net name, e.g. CAN_H) is **renamed too**, on every sheet, so the sheets stay joined. A port with its own name (P7) keeps it.
- An **automatic** name (Net1…) belongs to one sheet, so only that sheet is renamed (as before).
- **Refused, with nothing changed,** when another net with wires already has the new name on any sheet the net is on. The message names that sheet. A ":" is refused in a name a port would take, because ":" separates the parts of a stored port.
- **Editing a net label's text** that names its wire's net renames the net the same way: its other labels, its ports and the other sheets. If the new text is another net's name, only that label changes, as before (that joins the nets).
- **Display:** after a rename the open sheet reloads (its port and label items carry the names). Other open sheets follow through the redraw of section 102.
  - The status bar says "Net … renamed to … — with its labels and sheet ports, on every sheet."
  - The Wire Properties tooltip says the same.

**Tests:** 5 new in `tests/test_ports_junctions.py`:
- a rename through CAN_H ports renames both sheets and both ports, which stay joined with no port DRC;
- a port with its own name keeps it;
- a label edit renames through the ports;
- a clash on the other sheet is refused with nothing changed;
- an automatic name stays on its own sheet.

Undoing the project-wide rename, the port update, the port renaming or the label-edit rename each fails tests. Suite: 391 passing.

Hand-test items P15–P18 in `Test Lists/Gaps before Phase 7 - Hand Test List.md`.

### Follow-up (user, 2026-10-11): "Renaming the net on one sheet still does not rename the net on the other sheet through the sheet port. Changing the wire properties though, works."
- **Cause 1 — labels that only show the net.** The Wire Type tool places labels that show their wire's net and type but have no name of their own. Their rename box is pre-filled with the net's name, so typing a new name looks like renaming the net. Only that label got the name; the port and the other sheet kept the old one.
- **Cause 2 — port edits.** Editing a sheet port's net name (double-click the port) changed only that port. The matching port on the other sheet disagreed (PORT_NET).
- **Cause 3 — names that already disagree.** The user's 7b demo had a label **KL30_Lights** (from cause 1) and the port **Lights** on the same wire on Power & Signals, and Lights on Lighting. A rename changed only the winning name, KL30_Lights; the port kept Lights.
- **Now:**
  - **Every name on the net's wires is its old name** (`_names_on_net`): its net name, plus every label and port name on its wires on that sheet. A rename replaces all of them on every sheet, so a mixed state becomes one name again.
  - **A label or port sitting on a wire renames that wire's net** (`_net_named_by`), whether it names the net, only shows it, or carries one of two disagreeing names. Typing another net's name still only relabels, which joins the nets.
  - **Editing a port's net name** renames the net through the matching ports. The ports keep their names (`rename_net(…, port_names=False)`). If the port was called after the net and is renamed with it (net name left empty), the matching ports are renamed too.
- **Checked on a copy of the user's demo:** all three ways — the label, Wire Properties and the port — give LIGHT_MAIN on both sheets and the ports agree.
- **Tests:** 4 more in `test_ports_junctions.py`:
  - a showing label renamed;
  - a port's net name edited (port names kept);
  - a port called after its net renamed (the matching port too);
  - disagreeing names made one.

  Undoing each part fails a test. Suite: 395 passing. Hand-test items P19–P21 added.

---

## 104. Renaming a Sheet Port Keeps It Connected; Rename and Disconnect

**Report (user, 2026-10-11):** changing the net name in Edit Port reaches the other sheet (section 103), but changing the **port name** "disconnects" the previously connected ports. Ports match by port name, so renaming one port left its partners behind.

**Decision (user):** a rename renames both and does not disconnect. Right-click on the port offers a separate option to rename and disconnect.

**Now** (`MainWindow._edit_port`; `SheetScene` port menu):
- **Edit Port… (double-click or right-click): renaming a port renames its matching ports** (the same port name on other sheets) **and they stay connected.**
  - The partners keep their own net names and directions.
  - A new net name renames the net on every sheet, as in section 103.
  - If the net follows the port name (Net name left empty), the net is renamed on every sheet with it.
  - The status bar says "Port … renamed to … on n sheets — still connected".
- **Refused:** renaming a connected port to a name another connection already uses (it would join the two). The message points to Rename and Disconnect….
- **A port without matching ports** takes any name. Renaming it to an existing port's name connects it to that port, which is how ports are connected. Its net is renamed on every sheet as in section 103.
- **Right-click → Rename and Disconnect…** (enabled only when the port has matching ports): the same dialog, titled "Rename and Disconnect Port".
  - It changes **only this port**, which no longer matches the others.
  - Its net changes on this sheet only (re-derived as before).
  - The status bar says "Port … renamed alone: disconnected from … on n other sheets".
- **Checked on a copy of the user's demo:**
  - Lights → Lamps (a lone port) renames its net everywhere;
  - PortTest02 → PortTest03 reconnects that pair (the user had disconnected it by renaming);
  - renaming the pair to KL30_PORT renames both, still connected.

**Tests:** 5 new in `tests/test_ports_junctions.py`:
- a rename renaming the matching port, still connected, no port DRC;
- port and net renamed together on both sheets;
- Rename and Disconnect changing only this port, its net on this sheet only, disconnected;
- a rename to another connection's name refused;
- a lone port renaming its net and connecting by its new name.

Undoing the partner rename, the disconnect option or the refusal each fails tests. Suite: 400 passing.

Hand-test items P22–P25 in `Test Lists/Gaps before Phase 7 - Hand Test List.md`.

---

## 105. Phase 7c — Export Decisions

Built in section 106. Questions asked on 2026-10-11 before Phase 7c (scope: section 90 and spec §8).

### Decided (user, 2026-10-11)
- **Choosing what to export:** you choose **which harness(es)** to export. Several harnesses → **separate files for every harness**.
- **Two workbooks per harness:**
  - **BOM** (for purchasing): worksheets **Components** and **Wire List**. Components keeps one line per wire type with its total length (for ordering); the Wire List has each wire (for cutting).
  - **Manufacturing** (the harness's manufacturing specification and guidelines): **Wire List**, **Connector Pin Table**, **Unconnected Pins**, **Unassigned** (wires without type, ends without terminal), **Connections** (the harness's nets and their pins), **Design Rules** (findings concerning the harness) and **Segments** (always included). Everything covers only the exported harness.
- **Formats:** Excel / CSV / PDF, chosen in the export dialog.
  - **CSV:** one file per worksheet, with European Excel settings: **semicolon**, **decimal comma**, UTF-8 (marked so Excel reads Ø, ²).
  - **PDF:** one document per workbook (a BOM PDF and a Manufacturing PDF per harness), the worksheets as sections.
- **Company name and logo** on the exports, set **per project** (Project Settings); the logo is a PNG / SVG file.
- **Things not in any harness:** no "Not in a harness" BOM; a **design rule warning** instead (e.g. "6 wires and 2 connectors are in no harness").

- **Sections / Infrastructure (option 2):** one **Infrastructure** workbook with **All Devices** plus a worksheet per section (empty ones left out); busbars join in Phase 8.

### Suggested and taken (no objection; "Start build")
- File names "‹Project› – ‹Harness› – BOM / Manufacturing – ‹date›"; a folder chosen once for several; default an **Exports** folder next to the project.
- PDF: A4 landscape; header with company name, logo, project, report and date; footer "page x of y". (Title blocks proper: Phase 9.)
- BOM pieces: indented, grouped rows in Excel; included in PDF (can be switched off); CSV totals only, or with pieces.
- Amber notes stay amber (Excel, PDF); a Note column in CSV.
- Unplaced items (instances with no placement): in the harness's Manufacturing workbook when assigned to it (as part of Unassigned).

---

## 106. Phase 7c — Exports (Built)

Built to the decisions of section 105 (the user: "Option 2 is good. Start build.", 2026-10-11).

### Where
- **File → Export Reports… (Cmd+E).** The open harness sheet's harness is ticked.
- **Export…** buttons on the Project Navigator's **BOM**, **Wire List** and **Segments** tabs. They tick the harness shown; the BOM tab with a section or Infrastructure chosen ticks Infrastructure.

### The dialog (`app/windows/dialogs/export_dialog.py`)
- **Choosing:**
  - tick harnesses (All Harnesses / None) and **Infrastructure**;
  - the workbooks for each harness: **BOM** and/or **Manufacturing**;
  - the format: **Excel / CSV / PDF**;
  - "Include what each BOM line counts": on for Excel and PDF, off for CSV by default;
  - the folder: default **Exports** next to the project file.
- **Feedback:** "n files will be written". Existing files → one "Replace them?" question. When done: "n files written to …" with **Open Folder**. A note points to Project Settings while no company name is set.

### Workbooks (`app/exports/build.py`, data in `report_queries` and the new `manufacturing_queries`)
- **BOM** — **Components** and **Wire List**:
  - Components: category headings, the lines, and the pieces nested; wire totals per type.
  - Wire List: each wire with ends, type, mm², colour, length and source, capacity, current, voltage drop.
- **Manufacturing** — **Wire List**, then:
  - **Connector Pin Table:** every cavity of the harness's connectors, with the wire, net, mm², colour, terminal, the **seal** (by wire OD from the cavity's Terminal Group), the far end ("not connected" for a loose end) and the length. A note flags no wire type, no terminal, a seal that cannot be chosen, or a default length; empty cavities show "empty — cavity plug …". Built on the wiring-table rows, which now also carry the wire type, OD and connection.
  - **Unconnected Pins:** the empty cavities.
  - **Unassigned:** wires without a wire type, wire ends without a terminal, seals that cannot be chosen, connectors of the harness not on its harness sheet or not placed at all.
  - **Connections:** the harness's nets, each with every pin on it on any sheet; named nets are merged across sheets.
  - **Design Rules:** all findings of the harness sheet, plus logical-sheet findings naming one of its nets or connectors.
  - **Segments.**
  - Everything covers only that harness. Several harnesses → separate files for each.
- **Infrastructure** — **All Devices**, plus a worksheet per section with devices. Names are made Excel-safe and unique.

### Formats (`app/exports/writers.py`; model `tables.py`; files `run.py`)
- **Excel (openpyxl):**
  - each worksheet starts with the company name, the report title and "Project: … Exported: …", with the **logo** top right;
  - the header row (row 5) is frozen and repeated when printed; landscape, fit to width;
  - **pieces are grouped rows** (Excel's +/−) and indented under their line; headings bold and shaded; **amber** lines as in the app;
  - numbers stay numbers (mm², lengths, quantities).
- **CSV:** one file per worksheet, **semicolon**, **decimal comma**, UTF-8 with BOM (Excel reads Ø, ²).
  - Headings become a first column (Category). Totals only, or with pieces (a Level column: line / piece).
- **PDF (ReportLab):**
  - A4 landscape, one document per workbook, a section (page) per worksheet;
  - header: logo, company name, workbook title, project; footer: export date and "**page x of y**";
  - tables repeat their header on each page; headings shaded, pieces indented, amber lines;
  - column widths from the measured text (short columns keep their width, long ones wrap);
  - font: Arial (macOS / Windows) or DejaVu (Linux) for Ø, ², →; else ReportLab's Vera, with → written as ->;
  - numbers as on screen (1.32).
- **File names:** "‹Project› – ‹Harness› – BOM / Manufacturing – ‹date›.xlsx", "‹Project› – Infrastructure – ‹date›"; CSV adds the worksheet ("… – BOM – Wire List – ‹date›.csv"). Characters not allowed in file names become "-".

### Company name and logo (per project)
- **File → Project Settings…** has a new **Company** group: name, logo (**Choose Logo…** PNG / JPEG / SVG, preview, **Remove**).
- The logo is stored **in the project** as PNG, 160 px high (SVG rendered), as base64 in the project setting `company_logo_png`, so it travels with the project file.

### Design rule NOT_IN_HARNESS
- On a logical sheet, one warning lists the wires and the connectors / splices that are in no harness ("… not counted in any harness BOM. Assign a harness …").
- Wires whose ends are in different harnesses stay with the HARNESS rule. This replaces a "Not in a harness" BOM (decision of section 105).

### Fix found while exporting: duplicate wire IDs
- The parts of a port-joined wire share one ID. After a port's Rename and Disconnect (section 104), the former parts kept that same ID (the user's demo had two W016s).
- `ensure_wire_numbers` now gives a number to one physical wire only. The first part (lowest connection id) keeps it, the others get new numbers.

### Tests
`tests/test_exports.py` (13), plus 1 in `test_ports_junctions.py`. They cover:
- the BOM workbook (worksheets, headings, wire totals, pieces on / off, the wire list);
- the Manufacturing workbook (seven worksheets; the pin table with terminal, seal, plug and far end; unconnected; unassigned incl. a seal and a connector not on the harness sheet; connections; segments);
- design rules filtered to the harness;
- the Infrastructure worksheets (empty sections left out);
- Excel (header block, frozen row, grouped and indented pieces, amber, logo, numbers);
- CSV (BOM mark, header, Category column, decimal comma, totals only / with pieces);
- PDF (7 pages, company, title, "page 1 of 7");
- file names, separate files per harness, CSV per worksheet;
- the dialog (preselection, file count, CSV default, export, replace refused);
- the Navigator's Export buttons and the menu;
- company name and logo (SVG → PNG, removed);
- NOT_IN_HARNESS (and gone once assigned);
- disconnected wire parts getting their own IDs.

Undoing the decimal comma, the grouping, the harness filter, the seal choice, NOT_IN_HARNESS, the CSV totals-only option or the unique IDs each fails tests. Suite: 414 passing.
- Rendered and checked on a copy of the user's 7b demo: both PDFs with a logo, the Excel workbooks read back, CSV.

Hand-test list: `Test Lists/Phase 7c - Hand Test List.md`.

**Fix (user, 2026-10-11): "I see a checkbox only next to the first harness."**
- **Cause:** the export targets were checkable list rows. The macOS style hardly draws an unticked box in a list, except on the current row.
- **Now:** they are ordinary check boxes in a scrolling frame, so every harness and Infrastructure shows its box. `test_export_dialog` checks that each target is a real check box and that All Harnesses / None work.

**Project name (user, 2026-10-11):** the 7b demo's window showed "Phase 6 Demo". That is the project name stored in the file (`project_info.name`), set when the file was created. The demo script always used "Phase 6 Demo", and the program had no way to change it. Since 7c the name is also in every export's file names and headers.
- **File → Project Settings… → Project name** (top). Empty is refused. On OK the window title, the status bar and the exports follow at once. The rename is an edit, saved with the project; the file keeps its own file name.
- **Demo script:** a new demo is named after its file (`demo_name`: "Phase7bDemo.dhelms" → "Phase 7b Demo"). Existing demo files are not touched.
- **Tests:** 2 in `test_exports.py` (the name in settings, the title and the export header; an empty name refused; demo names). Suite: 416 passing.

**Demo (user, 2026-10-11): "Why is there no 7c demo project?"** None had been built: 7c adds nothing to draw. Its project-stored parts (project name, company, logo) make one useful, though.
- `scripts/build_demo_project.py` now writes **`Phase 7/testProject/Phase7cDemo.dhelms`** (new; Phase7bDemo, with the user's edits, is untouched). It is named "Phase 7c Demo" and has a demo company "Dendrite Demo Engineering (demo)" with a logo drawn by the script (no file needed).
- Its NOT_IN_HARNESS warning lists W006–W010.
- Checked on a copy: all harnesses plus Infrastructure exported as 9 Excel, 39 CSV and 9 PDF files, with the logo on the PDFs.
- The 7c hand-test list now uses it.

---

## 107. Phase 8 — Decisions Recorded in Advance

8a built in section 109; 8b and 8c not yet. Scope from the phase list and spec §18, Appendices A and B: multi-core and HV cables, HV connectors with a Parts Assembly Table, busbars, cable assemblies, device configurations 1–5, mating connector assignment. Splices were already done in 6b.

### Decisions (user, 2026-10-11)
- **Increments, in this order:**
  - **8a:** multi-core cables and HV cables;
  - **8b:** HV connectors (Parts Assembly Table, assembly sequence);
  - **8c:** busbars, device configurations 1–5, cable assemblies, stored mating.
- **A cable on a logical sheet:** the wires are drawn as now, then selected → right-click → **Assign to Cable…**. A cable type is chosen and each wire gets a conductor (by colour or number). A **cable marker** (a small oval across the wires with the cable's ID and type, e.g. "C001 CABLE-4C-1.0mm²") shows they belong together.
- **IDs:** the conductors **keep their wire IDs** (W001 …) and show which cable and conductor they are; the cable itself gets its own ID (suggested C001).
- **Routing:** the conductors of a cable **run along the same route** — the cable is one jacket. At the cable's ends they fan out to their connectors; a conductor taking another route is a design rule finding.
- **BOM:** a cable is ordered **by length per cable type** (its route length + the wire end allowance), like wires. Its conductors are **not** counted as separate wires; terminals and seals are counted per conductor end; the conduit size check uses the **cable's outer Ø**.
- **HV cables:** drawn **orange on both sheet types** (logical and harness).
- **No ⚡ (thunder) symbols anywhere** — not for HV cables, not for HV connectors (user, 2026-10-11), although spec §18 mentions them. HV is shown in **orange** instead:
  - logical sheets: the existing orange ticks / outline;
  - harness sheets: an orange outline on HV connector nodes (8b);
  - **Device Tree:** the existing connector icon left of the designation (e.g. X10) is **orange for HV connectors** (8b).

### For 8a, from the spec (§18, Appendix A, naming §1703)
- Cable library attributes: conductor count, cross-section, conductor colours, shield, jacket material / thickness / colour, outer Ø; twisted pairs ("{N}P").
- HV cables as a cable sub-type: inner / outer shield (type, material, coverage, drain wire; outer shield current capacity), inner / outer jacket (orange mandatory), nominal / test voltage, resistance, capacitance, inductance, continuous / peak / short-circuit current, HV safety class B / C, standard and OEM reference.
- Naming: `CABLE-{N}C-{cross_section}mm²[-S][-{jacket}]`.
- The Device Tree: "Multi-Core Cables" under each harness, with the conductors nested (§27). The wire list's Cable / Conductor columns are filled.

---

## 108. Trackpad Scrolling Moves the Sheet; Shift + Scroll Zooms

**Request (user, 2026-10-11):** on the trackpad, scrolling up / down and left / right should move the sheet in the direction of scrolling when zoomed in (it zoomed). Zooming is done by Shift + scroll up / down.

**Now** (`SheetCanvas.wheelEvent`; every sheet, both sheet types, every area of a split view):
- **Trackpad, two fingers:** the sheet moves with the scrolling, vertically and horizontally, by the trackpad's own pixel steps. The view moves like a document, so macOS's "natural" scroll direction setting is followed. The rulers and minimap follow.
- **Shift + two fingers:** zooms around the pointer, in proportion to the movement (`ZOOM_FACTOR ** (delta / 120)`), so it is smooth rather than a jump per event. Vertical or horizontal scrolling both count, since macOS may turn Shift + vertical into horizontal.
- **Mouse wheel:** unchanged, one zoom step (×1.15) per notch; Shift + wheel the same.
- **Trackpad or wheel:** a trackpad is recognised by Qt's device type (TouchPad) or by its scroll phases (begin / update / end / momentum); a wheel has none.
- Middle-mouse drag, Space + drag and left-drag on empty canvas still pan; F fits the page.

**Tests:** `tests/test_canvas_scrolling.py` (3): trackpad scrolling moves the view both ways without zooming; Shift + trackpad zooms in small steps, horizontally too, and back out; a mouse wheel notch zooms one step. Making the trackpad zoom again, or zooming a full step per trackpad event, each fails a test. Suite: 419 passing.

Hand-test items I1–I4 in `Test Lists/Workflow Requests - Hand Test List.md`.

---

## 109. Phase 8a — Multi-Core and HV Cables (Built)

Built to the decisions of section 107 (the user: "Start 8a.", 2026-10-11).

### Library (`app/models/cable.py`, Database Editor)
- **Cable types:** "Multi-Core Cable" and "HV Cable" (component type `cable`, sub-type `hv_cable`), now offered in New Component.
- **The Attributes page:**
  - the **conductor table** (count, then per conductor: No., colour, cross-section);
  - outer Ø, core outer Ø, core insulation, temperature and voltage rating, twisted pairs, shield, drain wire, jacket material / colour / thickness;
  - for an HV cable also spec §18's extras: inner / outer shield (type, material, coverage, drain; outer shield fault current), inner jacket, orange jacket mandatory, flame class, nominal / test voltage, DC resistance, capacitance, inductance, continuous / peak / short-circuit current, HV safety class B / C, standard, OEM spec.
- **The detail panel** shows the conductors, Ø, shield, jacket and, for HV, the class, voltage and outer shield.
- **Cores:** a conductor's wire type is a library wire of sub-type **Cable Conductor** (spec Appendix A, "via parent cable"), named `CORE-{mm²}mm²-{colour}`.
  - It is made the first time a wire is assigned to such a conductor, with the cable's core Ø, insulation and ratings.
  - It is shown in the browser under "Cable Conductor (core)" and can be edited, but is not offered in New Component, the Wire Type tool or Wire Properties.
  - So terminals, current capacity, mm² and colour work as for any wire.
- **Seed library:** 5 demo cables (not verified parts): CABLE-2C-0.5mm², CABLE-4C-1.0mm²-S, CABLE-2P-0.5mm²-S (twisted pairs), CABLE-HV-1C-35mm²-S and CABLE-HV-2C-4mm²-S (orange). The seed count goes 29 → 34.

### In the project (`cable_queries`; schema version 15)
- **New tables:**
  - `cables`: number, shown **C001 …** from a project counter; the cable type;
  - `cable_conductors`: wire connection → cable and conductor number, for every part of a port-joined wire; it goes when the wire is deleted;
  - `cable_markers`: sheet, anchor.
- **A cable without conductors is deleted with its markers.**
- **Assign to Cable…** (right-click a wire; with several wires selected, all of them; `CableAssignDialog`):
  - a **new cable** of a library type, or an **existing cable** with free conductors;
  - each wire gets a conductor, suggested by colour and cross-section, else the next free one;
  - refused when a conductor is used twice or there are too few;
  - the wires **keep their IDs** and take the conductor's core as their wire type (terminals re-picked);
  - a **marker** is put where the wire was right-clicked, if the cable has none on that sheet yet.
- **Remove from Cable** (right-click a conductor) takes the wire out; it keeps its core type. The marker's right-click: **Remove Cable** (its wires stay) or **Delete This Marker**.
- **A conductor's type is locked:** the Wire Type tool refuses it ("conductor 1 BN of cable C001 …"), and Wire Properties shows "Cable: C001 — conductor 1 BN (…)" with the type field disabled.

### On the sheets
- **Logical sheet — the cable marker** (`CableMarkerItem`): an oval through the nearest point of each of the cable's wires on that sheet, with "C001 CABLE-4C-1.0mm²-S".
  - The label goes below the oval when the wires run horizontally across it, else beside it.
  - Drag it to move it; it follows the wires (`cable_display.refresh` after every wire sync).
  - A conductor's tooltip names its cable and conductor.
- **HV cables are orange** (#F07800) with **no symbol**, on both sheet types:
  - logical sheets: the conductors and the marker;
  - harness sheets: every segment an HV cable runs through, unless the scale check colours it.
  - Segment tooltips list their cables and which wire is which conductor.

### Reports and checks
- **BOM:** conductors are **not** listed as wires. A new **Cables** category after Wires counts each cable type by **length**: the cable's longest conductor route + 2 × the wire end allowance (it is cut to that). The pieces are "C001 (W001, W002) …"; a cable without length gets a note. Terminals and seals are still counted per conductor end.
- **Lists:** the Wire List's **Cable / Conductor** columns are filled, in the Navigator and the export. The exported Connector Pin Table gets a **Cable** column ("C001 / 1 BN").
- **Device Tree:** under each harness, **Multi-Core Cables (n)**. Each cable row shows "C001 CABLE-2C-0.5mm² (2/2 conductors) 950 mm", orange for HV, with its conductors nested ("1 BN · W001 …"). The conductors are no longer in the Wires group.
- **Conduit size check:** a cable counts **once, with its outer Ø**; a cable type without Ø is reported like a wire without one.
- **Design rules:**
  - **CABLE_ROUTE** (harness sheet): the conductors must run along one route. They may fan out at the cable's ends; they may not share nothing, or part in the middle and join again.
  - **CABLE_HARNESS** (logical sheet): a cable's conductors in more than one harness.

### Demo
`Phase 8/testProject/Phase8aDemo.dhelms` (new; earlier demos untouched; named "Phase 8a Demo"):
- W001 and W002 are the two conductors of **C001** (CABLE-2C-0.5mm², Engine Harness), with the marker on Power & Signals. In the BOM: one 950 mm cable, no longer two wires.
- A new sheet **HV** and harness sheet **HV Harness**: X30 → X31 through **C002** (CABLE-HV-2C-4mm²-S), orange on both sheets.
- Checked by screenshots on a copy.

### Tests
`tests/test_cables.py` (11):
- assigning (conductors, cores made with the cable's core Ø, tooltip, marker across both wires);
- the BOM by cable length with allowance, not as wires, the category order, and the wire list columns;
- the Device Tree (group, conductors nested, not in Wires);
- the route rule (fan-out allowed; nothing shared and leave-and-rejoin reported; the fixture clean);
- the conduit check with the cable Ø;
- HV orange on both sheets (conductors, marker, the segments it runs through);
- the locked type (Wire Properties, Wire Type tool);
- CABLE_HARNESS;
- removing (the cable and marker go when empty);
- an existing cable's free conductors, too few, a taken conductor;
- the library page (HV fields, conductors saved and read back).

Seed counts updated. Undoing the BOM exclusion, the cable Ø, the rejoin check, the HV segments, the type lock or the tree grouping each fails a test. Suite: 430 passing.

Hand-test list: `Test Lists/Phase 8a - Hand Test List.md`.

---

## 110. Wire IDs Can Be Renamed; Drag Wires into Looms

**Request (user, 2026-10-11):** wires inside harnesses typically have their wire name (e.g. "W020") changed; wires inside a harness need to be dragged and dropped into a loom.

### Wire IDs given by hand (`wires.set_wire_name`, `wire_label`; table `wire_names`, schema version 16)
- **Where:** in **Wire Properties** the Wire field is now editable (placeholder: the automatic ID), and the Device Tree's wire right-click has **Rename Wire…**. Any wire can be renamed, in a harness or not; a port-joined wire is renamed as one.
- **Rules:** the name must be **unique in the project**, compared with other wires' given names and automatic IDs ("Another wire is already called …"), and at most 40 characters. **Empty**, or its own W-number, gives the automatic ID back.
- **Shown everywhere the ID is,** because `wire_label()` returns the given name: labels on sheets, wiring tables, the Device Tree, the Net List, the Wire List, BOM pieces, segment reports, exports, messages and design rules.
- **Stored by wire number,** not on the wire rows. When parts of a wire that shared a number are split apart (section 104), the split-off part gets a new number and so its own automatic ID, never a second copy of the name. Names of deleted wires are dropped.

### Drag wires into a loom (Device Tree, `_Tree`)
- **Into a loom:** select one or more wire rows under a harness (Shift / Cmd+click), drag them onto one of **that harness's looms**.
- **Out of a loom:** drop them on the harness's **Wires** group.
- **Refused** (no drop cursor): a loom of another harness, any other row, or a drag that includes non-wire rows or a cable's conductors (they stay with their cable). The rows are rebuilt after the drop; nothing else moves.
- The right-click Loom menu still works.

**Tests:** `tests/test_wire_names.py` (6):
- a rename in Wire Properties shown in the wire list, BOM, Device Tree and wiring tables;
- duplicates (a given name and an automatic ID) and too long refused; empty restores the ID;
- a split-off part getting its own ID;
- Rename Wire… in the tree;
- dragging two wires into a loom and one back out;
- drops refused on another harness's loom and on a connector, and connector rows not dragged.

Ignoring the given names, the duplicate check or the harness check each fails tests. Suite: 436 passing. A real mouse drag is for hand-testing (the drop target and the drop are tested).

Hand-test items J1–J6 in `Test Lists/Workflow Requests - Hand Test List.md`.

---

## 111. Wire and Cable IDs per Harness; Rename / Renumber — Decisions

Built 2026-10-12 (the user: "Build it now"; see "Built" below). Discussed 2026-10-11/12 after section 110. The user: "How can it be done so I can have wires with the same ID in different harnesses?"

### Decided (user)
- **Unique per harness:** wire IDs need to be unique only **within a harness**. Wires in no harness are their own group. Two wires in different harnesses may both be W002.
- **Automatic numbers stay project-wide** (option a): a new wire gets the next project number (W018 …) wherever it is drawn. An ID never changes by itself, also not when a wire moves to another harness.
- **Behind the scenes:** every wire keeps its hidden, permanent internal number, unique in the project. Everything (routes, BOM, cables, looms, terminals, navigation, exports) works by that number. A renumbered or typed ID is the wire's label (`wire_names`), checked for uniqueness **per harness** instead of project-wide. Project-wide views (Net List, Wire List "All wires", messages) show the harness with the ID, e.g. "W002 (Body Harness)".
- **WIRE_ID_DUPLICATE:** a wire moved into a harness that already uses its ID keeps it; a design rule warning names both wires. It is not renamed automatically.
- **Cable IDs** (C001 …) follow the same rules.

### Proposed (no objection so far)
- **One Rename / Renumber dialog** (Device Tree):
  - right-click a harness → **Rename Wires…** (all its wires except cable conductors), or right-click selected wires → **Rename n Wires…**;
  - **Rename Cables…** for a harness's cables (prefix C).
- **Pattern:** prefix, start, step, digits, suffix. "W", 1, 1, 3 gives W001 … (renumbering); e.g. "ENG-", 100, 10 gives ENG-100, ENG-110 ….
- **Options:** also wires with their own ID; also cable conductors (both off by default).
- **Preview:** old → new before renaming; a clash within the harness is shown red and blocks Rename.
- **Order of numbering (user, 2026-10-12):**
  - **default: as they are now (by current ID)** — keeps the existing order and closes the gaps (W001, W002, W011 → W001, W002, W003); new wires go to the end;
  - **quick to choose: "Start with: [connector]"** — that connector's wires first, then the rest, each part in the order chosen below;
  - **also offered:** **by connector and cavity** (natural sort, X2 before X10; a wire under the end on the connector that sorts first; jumpers by the lower cavity; loose wires by their one pin end, wires on no pin last; cable conductors together by cable and conductor), and **by net** (alphabetical, then connector and cavity);
  - **not offered:** along the harness route (complex, result hard to predict);
  - **in every case:** rows can be dragged in the preview to fine-tune the order before Rename.

### Built (2026-10-12)
- **Storage:** schema version 17. `wire_names` is rebuilt without its UNIQUE name (migration 17) and `cables` gets a `name`.
  - `wires.rename_wires` and `cable_queries.rename_cables` check uniqueness **per harness** on the final state, so swaps (W001 ↔ W002) work; nothing changes on a clash.
  - `set_wire_name` uses the same check.
- **Names with their harness:** `wires.qualified_label` gives "W002 (Body Harness)" only where another harness has a wire of the same ID. It is used in the WIRE_OVERLAP / WIRE_DUPLICATE and NOT_IN_HARNESS messages and the scene's status messages. The Wire List and Net List already have a Harness column.
- **WIRE_ID_DUPLICATE / CABLE_ID_DUPLICATE** (logical sheets): two wires (cables) of one harness with the same ID, e.g. after moving a connector, with both wires' ends named. Nothing is renamed automatically.
- **The dialog** (`rename_ids_dialog.py`; Device Tree: harness → **Rename Wires…** / **Rename Cables…**; selected wires → **Rename n Wires…**; a cable row → **Rename Cable…**):
  - the pattern (prefix W / C, start, step, digits, suffix), with an example;
  - the order: current (default) / by connector and cavity / by net (wires), with **Start with** a connector;
  - "also those with an ID of their own" and "also multi-core cable conductors", both off for a whole harness and **on for wires chosen by selection**;
  - the preview (From → To, Old, New) with draggable rows;
  - clashes with kept IDs of the same harness in red, which disables Rename.
- **Renaming only the new wires:** the **start defaults to the next free number** when 1 would clash with kept IDs, e.g. renumbered before or with their own ID. So renaming only the new wires continues the sequence (W004 after W001–W003).
- **Fix:** assigning wires to a cable no longer deletes *other* cables still waiting for their wires; only a cable a wire was taken from is removed when empty.
- **Tests:** `tests/test_rename_ids.py` (10):
  - the same ID in two harnesses, refused within one, qualified labels;
  - WIRE_ID_DUPLICATE after moving back, without renaming;
  - a swap;
  - cables per harness and CABLE_ID_DUPLICATE;
  - renumbering closing gaps in the current order;
  - Start with, by connector and dragging a row;
  - own IDs and conductors left out, and the ENG-100 / step 10 pattern;
  - a red clash blocking, and the next free start;
  - the Device Tree entries (harness, selection, cables);
  - migration 17.

  Undoing the per-harness check, the duplicate rule, the next free start, Start with or the qualified label each fails tests. Suite: 446 passing. Hand-test items K1–K8 in `Test Lists/Workflow Requests - Hand Test List.md`.

---

## 112. A Drop Line While Dragging Wires

**Request (user, 2026-10-14):** dragging sheets in the Sheet tree shows a horizontal line where the sheet will drop; the same is wanted when dragging wires.

**Now** (Device Tree, `_Tree.indicator_at`, `paintEvent`):
- While wires are dragged over a place they may go, a **blue line** shows where they go (between rows, as in the Sheet tree), and the **loom or Wires group they join is highlighted**. Wires in a loom are listed by ID, so the line shows the group, not a fixed position.
- **Dropping between the wires of a loom** puts the wires in that loom, and **between standalone wires** makes them standalone. This is the same as dropping on the loom row or the Wires group, and easier to aim.
- **Over a loom row:** the line is just below it.
- **No line and no drop:** a connector, another harness's loom, or a cable's conductors.
- The line goes when the drag leaves the tree or is dropped.

**Tests:** 1 more in `tests/test_wire_names.py`: the indicator over a loom row and between its wires (above or below by the cursor's half), none over a connector, a drop between a loom's wires joining that loom, and the line gone after it. Checked by a screenshot (a wire dragged into "Body main"). Suite: 447 passing.

Hand-test item J7 in `Test Lists/Workflow Requests - Hand Test List.md`.

---

## 113. Drag a Wire from "Not in a Harness" into a Harness

**Report (user, 2026-10-14):** on the 8a demo, W012 is under "Wires not in a harness" and cannot be dragged into the Engine Harness.

**Why W012 is there:** in the user's file it is one wire through a sheet port, from **X7 (Engine Harness)** to **X6 (Dashboard Harness)**. Its ends are in two harnesses, and a wire belongs to one harness (section 51), so it is in none. Dragging it into a harness cannot fix that.

**Now** (Device Tree; `_on_wires_dropped`, `_why_not_in`):
- **Wires in no harness can be dragged onto a harness:** its row, its Wires group or one of its looms. A wire whose ends are on no harness's connectors (e.g. W006, K1 → F1, between devices) joins it (manual harness, all its parts), and into the loom if dropped on one. The drop line of section 112 shows where.
- **Refused, with the reason in a message:**
  - **ends in two harnesses** (W012): "its ends are on connectors of different harnesses: X7 (Engine Harness), X6 (Dashboard Harness) — it continues through a sheet port (2 parts). One wire belongs to one harness. Put both connectors in the same harness (Properties → Assigned to), or join the harnesses through a pair of inline connectors."
  - **connectors in another harness** (a wire set to "not in a harness" by hand, dropped elsewhere): "its connectors are in Engine Harness — … Drop it on Engine Harness …".
- A wire of one harness is still not dragged into another harness: its connectors are there.

**Tests:** 2 more in `tests/test_wire_names.py`:
- a wire in no harness dropped on a harness row joins it;
- dropped on another harness than its connectors', it is refused with the reason;
- a wire between two harnesses is explained, naming both ends and their harnesses, and not moved.

Replayed on a copy of the user's demo: W006 joins the Engine Harness, and W012 gets the message above. Suite: 449 passing.

Hand-test item J8.

---

## 114. Device Tree: Placement Rows Show the Connector, the Sheet in Brackets

**Request (user, 2026-10-14):** a connector's further placements (child rows in the Device Tree) were named after their sheet ("Engine Harness (harness sheet)"). The sheet in brackets is wanted, but the row stands for the parent connector, so that has to show.

**Now:** the child row reads **"X1 (Engine Harness)"**: the parent's designation, its sheet in brackets. The icon still tells a harness sheet from a logical sheet, and the tooltip says it in words ("X1 placed on Engine Harness (harness sheet)"). Double-click still jumps to that placement (section 85).

**Tests:** the two Device Tree placement tests in `test_harness_sheet.py` expect the new text. Suite: 449 passing.

---

## 115. Connecting Ports Takes the Connection's Net; a Port Drop-Down

**Report (user, 2026-10-14):** on the 8a demo the sheet port TO_Indicators connects W024 across two sheets (one wire ID, the same wire properties), but after one port was renamed to match the other, the **net names stayed different**. Also asked: a drop-down when adding a port, to match existing ports or type a new name.

**Cause:** matching ports join their wires (section 79), but each port kept its own net name: Power & Signals **KL30_Ind**, Lighting **TO_Indicators** (its net followed its port name). The design rules reported PORT_NET on both sheets.

**Now:**
- **Port dialog** (`SheetPortDialog(…, sheet_id, port_id)`):
  - the **port name is an editable drop-down** of the ports on the other sheets (tooltips: their net and sheets); choosing one connects to it, and a new name makes a new port;
  - a line below says "Connects to Power & Signals — net KL30_Ind." or "A new port …";
  - an **empty net name is the connection's net** (the matching ports', else the port name), shown in the placeholder.
- **Connecting takes the connection's net:** renaming a lone port to match others (net left empty) gives it their net; its wire's net is renamed to it on that sheet (`rename_net`).
- **Matching ports stay in step** (`MainWindow._align_ports`, after placing or editing a port): if a connected port's net was typed, the matching ports on the other sheets take it. Their wire's net is renamed there, or only the port's net name if it is on no wire; a clash is reported.
- **Mending out-of-step files** like the user's: opening either port's dialog and clicking OK makes both name one net. Replayed on a copy of the demo from both sides: KL30_Ind on both sheets, no PORT_NET left.

**Tests:** 4 more in `tests/test_ports_junctions.py`:
- the drop-down listing the other sheets' ports, "Connects to …" and a new port;
- connecting by renaming taking the connection's net (no PORT_NET);
- out-of-step ports mended from the side with a typed net;
- a new matching port with its own net bringing the other along.

Removing the adoption or the alignment each fails tests. Suite: 453 passing.

Hand-test items P26–P28 in `Test Lists/Gaps before Phase 7 - Hand Test List.md`.

---

## 116. Moving a Sheet Port Keeps Its Wire ID

**Reported (Phase 8a demo):** moving the port TL on Power & Signals made the wire's ID W061 count up on its wire label while dragging. After switching sheets and back it showed W061 again. Moving the matching TL port on Lighting did not do this.

**Cause:** when a drag ends, `MainWindow._on_selection_moved` stored the wire points that followed the port and then worked out nets and wire IDs (`_sync_wires`). The port's own new position was saved only afterwards (its `move_finished`). In between, the port was still at its old spot, and that spot was no longer on the wire (`port_joined_groups` looks for a port anywhere on a wire's path). The port-joined wire split for a moment, so the moved part got a new wire number (shown on its label), and a later sync joined it back to W061 without redrawing the label. Each drag also used up a number from the project counter. It only showed on one side because, on a split, the first part keeps the number.

**Now:** `_on_selection_moved` saves the moved sheet ports together with their wires, before `_sync_wires`. Replayed on a copy of the demo, three drags on each sheet: W061 throughout, the counter unchanged.

**Test:** `test_moving_a_port_keeps_its_wire_id` in `tests/test_ports_junctions.py` drags a port twice with mouse events, off the line of its wire's last leg (along the leg, the old spot stays on the wire and nothing splits). It checks the wire number and the counter stay the same. Without the fix, two numbers are used up and the test fails. Suite: 454 passing.

Hand-test item P29 in `Test Lists/Gaps before Phase 7 - Hand Test List.md`.

---

## 117. Sheet Ports on the Connectors' Grid

**Requested:** ports should snap to the same grid as connectors.

**Before:** a port was put on the snap grid only when placed or dropped in empty space. While dragging, it followed the mouse freely. A port on a wire was then pulled back onto the wire end that had followed it, wherever the mouse left it, so it stayed off the grid.

**Now:**
- **Dragging** (alone or in a selection): the port's connection point steps on the sheet's snap grid (`SheetPortItem.itemChange`), the grid connectors' first pins use (Grid Settings). Wire ends on the port follow it onto the grid. Loading a sheet and positions set in code stay exact, as for connectors.
- **Placed or dropped on the middle of a wire** (`MainWindow._port_anchor`): at the nearest grid point along that wire, if the wire runs through one; otherwise where it touches the wire, as before. A loose wire end still takes the port exactly where the end is.
- Ports already off the grid stay where they are until they are moved.

**Tests:** 2 more in `tests/test_ports_junctions.py`: a port dragged by odd pixel steps lands on a 2 mm grid with its wire end; a port dropped near the middle of a wire lands on a grid point along it. Removing either part fails its test. Suite: 456 passing.

Hand-test item P30 in `Test Lists/Gaps before Phase 7 - Hand Test List.md`.

---

## 118. A Sheet Port Carries Its Wire's Net; Port Names Are Not Nets

**Reported (Lighting, 8a demo):** wire W080 from X4:2 had the net Left_Radar. Putting a new port PortRadar on it renamed the net to PortRadar.

**User's rule:** a port takes over its wire's net. Port names and net names may read the same but are never linked: the net is the important value and can span many sheets.

**Cause:** a port with no net of its own named its wire's net by its **port name** (`port_net_name`, `_names_on_net`, the design rules). The port dialog also filled in the port name as the net when nothing else was there. Port nets win over a net typed in Wire Properties, so Left_Radar was replaced. `rename_net` also renamed a port whose name equalled the net.

**Now:**
- **A port carries a net and never names one by its port name.** A port name only says which ports belong together.
- **An empty port on a wire takes a net** (`wire_links._ports_take_nets`, run after the nets are derived, before they are derived again if a wire's net changed):
  - the wire's net when it has a real name (typed in Wire Properties, or from a net label);
  - else the net its matching ports carry (the wire then joins it);
  - else the wire's automatic net (Net12), which makes the two sheets one net.
- **Matching ports follow** (`carry_net_to_matching_ports`): empty ones on other sheets take the net. When it is a real name, so do those carrying only an automatic name (`is_automatic_net_name`: Net + digits), and the automatic net is renamed there. A wire whose net has a real name keeps it.
- **Two real names meeting at matching ports** are not merged: the status bar says "Sheet port … carries net Right_Radar here but Left_Radar on the other sheets", and PORT_NET reports it.
- **A port on no wire carries no net yet**, and PORT_NET ignores it.
- **`rename_net` never renames port names.** It renames the net the ports carry, on every sheet.
- **Port dialog:** the net field shows nothing typed; the placeholder says what an empty field means ("the net of the wire it is put on", "the wire's net, else KL30 (the connection's)", "keeps Left_Radar"). When editing, an empty field takes the connection's net (connecting by renaming, §115), else keeps the port's net. A typed net still renames the net on every sheet.
- **Storage:** schema version 18. Migration 18 gives ports in existing files that have an empty net their port name as net, the net they named before, so nothing changes on opening.

**The user's demo:** PortRadar now carries the net PortRadar (from the old behaviour). Renaming that net to Left_Radar (Wire Properties) keeps the port name PortRadar. Replayed on a copy: the wire is Left_Radar, the port is ("PortRadar", "Left_Radar").

**Tests:** in `tests/test_ports_junctions.py`:
- 5 new:
  - the reported case: the matching port on another sheet joins Left_Radar;
  - a real name winning over an automatic one, from either side;
  - a port placed first taking the wire drawn to it;
  - two real names reported;
  - migration 18.
- 5 updated: renaming a net keeps the port names; a new port on no wire carries no net.

Each part removed fails at least one test. Suite: 461 passing.

Hand-test items P31–P33 in `Test Lists/Gaps before Phase 7 - Hand Test List.md`.

**Follow-up (reported the same day):** Lighting's PortRadar carried Radar_KL30. The matching PortRadar on Power & Signals sat on an open-ended wire (on no pin), and that wire did not take Radar_KL30.

**Two causes:**
- A wire on no pin has no net at all until something names it. Before, the port name did; now an empty port only looked for a wire that already had a net.
- A port passed its net on only when it first took one. Lighting's port had got its net through a net rename instead.

**Now:**
- An empty port on a wire with no net takes the matching ports' net.
- On every sync of its sheet, a port carrying a real name passes it to matching ports that carry none (or only an automatic one).
- On a sheet that is not open, a wire with no net under such a port is named directly (`carry_net_to_matching_ports`), as deriving that sheet would.

Replayed on a copy of the user's working copy: after one sync on Lighting, Power & Signals' port and wire are Radar_KL30, with no PORT warnings.

3 more tests (a loose wire placed second, placed first plus a later rename, and a port with a typed net passing it on); removing each part fails at least one. Suite: 464 passing. Hand-test item P34.

---

## 119. Decided: Sheet Zones and Port Cross-References

**Not built yet.** The user wants port names that can be automatic, from the sheet's "section", as in many electrical CAD tools.

**Decided (2026-10-14):**
- **The port name stays the link** between ports (solution 1). Next to each port the program shows, automatically, where its matching ports are: a cross-reference such as "→ Power & Signals / B4". This is how EPLAN interruption points work: they connect by name, with the target shown beside them.
- **The location is a zone of the sheet frame** (option a): columns (1, 2, 3 …) and rows (A, B, C …) printed on the sheet border; a port's zone is where its connection point lies.

**Rejected:** automatic port names with a stored pair (solution 2), and the vehicle sections or a per-sheet function code as the source.

**To work out when it is built:**
- the frame's zone count per sheet size (or settable per sheet);
- the cross-reference text format;
- whether ports can take an automatic name from their zone (e.g. "Lighting.B4") as a suggestion in the dialog;
- updating the references when sheets are renamed, reordered or ports moved;
- whether net labels and connectors (e.g. contacts of one device on several sheets) get the same cross-references.

This touches sheet behaviour (frame, sizes, printing / PDF export), so it is planned as its own step.

**Port look and zones, decided (2026-10-14, answers a–k):** built in two steps, zones first.
- **Step 1, sheet frame with zones** (on screen and in print / PDF):
  - columns 1, 2, 3 … and rows A, B, C … on the border, the count fixed per sheet size (e.g. A3: 8 × 6), settable later (a);
  - the frame strip lies inside the page edge; anything under it the user moves (b);
  - on harness sheets too (c).
- **Step 2, the port's new look:**
  - a fixed symbol (only the direction changes it);
  - the net name always above the wire, next to where the wire leaves the port (i); with a vertical wire beside it, reading bottom to top (j);
  - on the far side, per port (e), **either** the partners' zones **or** the port name (f);
  - zones as sheet number + zone ("2.B4"), with "Power & Signals / B4" on hover (d); every partner listed ("2.B4, 5.C1", g); with no partner, the port name in grey (h).
- **Net labels get no cross-references** (k): sheets are joined with ports, and labels name wires. Kept as a possible option later.
- **Sheet numbers** (decided after a–k):
  - each sheet gets a number the user sets, free text (e.g. 1, A_01, 01_A1, 01_A2), kept when sheets are reordered;
  - a bulk **Renumber Sheets…** works like Rename / Renumber for wires (pattern, start, step, preview), because sheets are often numbered A_01 or 01_A1, 01_A2 …;
  - the number is what a port's zone reference shows ("01_A1.B4").
- **A new port shows the zone by default**; ports already in a file keep showing their port name.

---

## 120. Sheet Frame with Zones; Sheet Numbers

Step 1 of §119 (the port's new look is step 2).

**Sheet frame** (`app/utils/sheet_zones.py`, no Qt; drawn by `SheetScene._draw_frame` in the background, so a scene rendered for print or PDF has it too):
- a frame line 5 mm inside the page edge, a 5 mm label strip inside it, the drawing area within; the grid is drawn only in the drawing area;
- **zones:** columns 1, 2, 3 … (numbered along the top), rows A, B, C … (lettered left and right), a short line between zones; the letters I and O are left out (ISO 5457), after Z come AA, AB …;
- **count per page size:** about one zone per 50 mm, an even number, at least 2 (ISO 5457): A4 portrait 4 × 6, A3 landscape 8 × 6, A1 12 × 16, a 2 m × 0.8 m harness table 40 × 16;
- `Frame.zone_of(x, y)` → "B4" (row + column); a point in the strip or off the page counts as the nearest zone;
- bottom strip, right: the sheet number and name in bold ("3  Power & Signals").
- On logical and harness sheets alike. Anything drawn under the strip stays; the user moves it.

**Sheet numbers** (`app/database/sheet_numbers.py`; `sheets.number`, schema version 19):
- free text up to 20 characters (1, A_01, 01_A1 …), unique in the project ignoring case; empty is allowed (the sheet is then known by its name);
- kept when sheets are reordered;
- shown before the name in the Sheet tree and in the frame;
- **a new sheet** gets the next number after the last numbered sheet's in the tree: its last digits counted on, keeping their width (01_A2 → 01_A3, A_01 → A_02, A_09 → A_10); without digits a 2 is added (A → A2); always a free one. The New Sheet dialog has a "Sheet number" field filled with it, and refuses a number in use;
- **right-click a sheet → Sheet Number…:** a number in use is refused and asked again;
- **Renumber Sheets… / Renumber n Sheets…** (right-click; all sheets, or the selected ones): the Rename / Renumber dialog (§111) with a sheets kind:
  - in the Sheet tree's order, rows dragged to reorder;
  - pattern prefix empty, digits 1 (1, 2, 3 …; prefix "01_A" gives 01_A1 …);
  - no order options;
  - a number another sheet keeps is red and blocks Renumber; swaps are fine.
- **SHEET_NUMBER_DUPLICATE** (warning, on each sheet concerned): only possible in files put together outside the program.
- **Migration 19:** existing sheets get 1, 2, 3 … in the Sheet tree's order.

There is no Sheet Properties dialog yet: the number is set in the New Sheet dialog and from the Sheet tree.

**Tests:** 12 in `tests/test_sheet_frame.py`:
- zone counts, zone_of, and the row letters;
- the frame rendered (frame line, drawing area edge, zone tick, no grid outside);
- numbering on, uniqueness and clearing;
- Sheet Number… from the tree (refused, asked again, the frame follows);
- Renumber Sheets (order, dragging, clashes) and from the tree;
- the New Sheet dialog;
- the design rule;
- migration 19.

Removing each part fails a test. One test updated: the Sheet tree's row text now starts with the number. Suite: 476 passing.

Hand-test list: `Test Lists/Sheet Frame and Numbers - Hand Test List.md`.

---

## 121. The Sheet Port's New Look: Net Above the Wire, Zones of Matching Ports

Step 2 of §119 (decisions a–k there).

**Look** (`SheetPortItem`, both appearance styles):
- **a fixed symbol** at the wire's end: classic, the purple arrow, 6 × 3.5 mm; refined, a 6 × 3 mm outline whose pointed end(s) show the direction (out: away from the wire, in: towards it, both). Only the direction changes it; no text inside.
- **the net it carries above the wire**, right next to where the wire leaves the port, in the net label colour (nothing while it carries no net).
- **on the far side**, per port, either:
  - **the zones of its matching ports** on the other sheets: sheet number + zone ("3.F8"; the sheet's name if it has no number), every one listed ("3.F8, 4.B2"), in the Sheet tree's order; or
  - **its port name** (bold).
  - With no matching port, the port name in grey.
- **Hover:** "Sheet port …", "Net: …", "→ Power & Signals / F8" per matching port (or "No matching port on another sheet").
- **Upright text:** turned 90° … 270°, the texts are given a half turn about their own centres, and the net name is placed on the other side of the axis, so it is above a horizontal wire and left of a vertical one; vertical text reads bottom to top.

**Where it is set** (`SheetPortData.shows`: `'zone'` / `'name'`; `net_labels.port_shows`, schema version 20):
- in the port dialog ("Shows: Zones of the matching ports / Port name"); a new port shows the zones;
- right-click a port → Show Port Name / Show Zones of Matching Ports;
- migration 20: ports already in a file show their port name.

**Kept current** (`net_queries.port_references(port)`, `MainWindow._refresh_port_references`): on loading a sheet, after every wire sync on the open sheet, and when sheet numbers change (on all open sheets). The other visible sheets are rebuilt after a change (§101), so a port moved on one sheet updates its partners' zones on the others.

Rendered on a copy of the 8a demo: Power & Signals' ports show 4.E1 / 4.F1 (Lighting); Lighting's, turned 180°, show 3.E8 / 3.F8, with the net above the wire on the right; ports turned 90° and 270° read bottom to top.

**Tests:** 6 in `tests/test_ports_junctions.py`:
- zones shown, stored, the tooltip, and switched to the name per port;
- references following a moved partner and a renumbered sheet;
- a port with no partner, and the right-click choice stored;
- the net name above the wire, also turned 180°;
- the dialog's choice;
- migration 20.

1 test updated (`test_appearance`: the outline, not the whole port with its texts, is slimmer than the classic arrow). Removing each part fails a test. Suite: 482 passing.

Hand-test items P1–P6 in `Test Lists/Sheet Frame and Numbers - Hand Test List.md`.

---

## 122. Selected Ports Switched Together; the Connection Point Marked

**Requested:**
- switch zones / names on the selected ports at once;
- mark a port's connection point before a wire is connected ("in" and "out" ports looked the same on their own);
- ports shorter and a bit wider (built in §123).

**Now:**
- **Right-click one of several selected ports** → "Show Zones of Matching Ports (n Ports)" / "Show Port Names (n Ports)" (`SheetScene.set_ports_shows`). An entry is greyed out when all already show that. The status bar says how many changed. One port: the single toggle as before.
- **A port no wire reaches** has a small open circle (r 0.6 mm) at its connection point, in both styles (`SheetPortItem.set_on_wire`, set in `MainWindow._refresh_port_references` from the wires on the sheet). The pointed or flat end at the circle shows in or out. The circle goes once a wire reaches it.

**Noticed, not changed:** the classic arrow draws "both" like "out" (it always did; refined points both ends). To be settled with the new shape.

**Tests:** 2 in `tests/test_ports_junctions.py` (three ports, one already on names: 1 of 2 changed and stored; a lone port marked, unmarked once a wire is drawn to it). Removing each part fails its test. Suite: 484 passing.

Hand-test items P7–P8 in `Test Lists/Sheet Frame and Numbers - Hand Test List.md`.

---

## 123. The Port Symbol: a Small Triangle

**Requested:** ports shorter and a bit wider. The user's example (`Images/port.png`, EPLAN interruption points) shows a small grey triangle with its tip at the wire, the net above the wire ("#655") and the reference on the far side ("/1.M22").

**Now** (`SheetPortItem._r_outline`, both styles):
- a 4 × 3.5 mm symbol (was 6 × 3, classic 6 × 3.5);
- **in:** a triangle pointing at the wire (as in the example);
- **out:** pointing away from it;
- **both:** a diamond. This also settles §122's note: classic drew "both" like "out".
- **Colours:** refined, light grey (`port_fill` #E5E7EB) with a dark outline; classic, its purple.
- The texts and the open circle of §122 stay where they were, relative to the symbol.

Rendered on a copy of the 8a demo in both styles.

**Tests:** 1 updated (`test_appearance`: the three shapes' exact points, 4 × 3.5 mm). Suite: 484 passing.

**Not changed:** the reference format stays "3.F8"; EPLAN writes "/3.F8".

Hand-test item P9 in `Test Lists/Sheet Frame and Numbers - Hand Test List.md`.

---

## 124. The Port Symbol: 2 × 2 mm with a 1 mm Lead

**Chosen by the user** from renders of three sizes (`Images/port_sizes_refined.png`, `_classic.png`: 3.5 × 4, 2 × 1, 2 × 2 mm high × long): **2 × 2 mm, plus a 1 mm black line where the wire connects.**

**Now** (`SheetPortItem`):
- from the connection point, a 1 mm lead as thick as a wire (0.35 mm), in the style's text colour (near black);
- then the 2 × 2 mm triangle (in: pointing at the wire; out: away; both: a diamond);
- the far text starts past both (3 mm);
- the open circle of a port with no wire is 0.8 mm across (was 1.2), to suit the smaller symbol.

Renders: `Images/port_lead_2x2.png` (both styles) and `Images/port_lead_2x2_closeup.png`.

**Tests:** 1 updated (`test_appearance`: the triangle's points past the 1 mm lead, 2 × 2 mm, the far text past both). Suite: 484 passing.

Hand-test item P9 updated.

**Then (same day):** the lead extended by 1 mm, to **2 mm** (`_LEAD_MM`); the triangle now spans 2 … 4 mm from the connection point, the far text starts past 4 mm.

---

## 125. Decided: Symbol Layouts in the Library; a Symbol Drawing Editor Later

*Decided here; level A built in section 129.*

**Request (2026-10-14):** sheet ports and connector symbols have text around them, as symbols do in the popular CAD programs, which let symbols be edited in a drawing environment of their own. The user wants to change such layouts themselves, rather than asking for a fix each time. Example: connector X4 shows its part number "DT04-2P" below the symbol and the designation "X4" above.

**Starting point:**
- Symbols are not drawings; the program draws them in code (`PlacementItem`). A connector is a column of pin stubs from its pin count, with an open half-circle (female) or a bar (male). A device is a box; a splice a dot. Sheet ports and net labels have their own items.
- The library can store a DXF per symbol slot (`symbols.dxf_data`), but it is not drawn yet (deferred to Phase 9).
- Placements store no text positions of their own, only a size override.

**Three levels were discussed:**
- **A. text layout:** where a symbol's texts go (position, size, alignment, shown or not), the shape still generated;
- **B. A + shape settings:** pin spacing, stub length, gender-mark size, the device box's minimum size;
- **C. a symbol drawing editor:** see below.

**Decided:**
1. **Named layouts per symbol type, in the library:**
   - Types: connector, device, splice, sheet port, net label. Examples: "Connector – Standard", "Connector – Compact", "Port – Zone right".
   - One layout per type is that type's **default**, used by every part of the type unless the part names another.
   - In the Database Editor, a part's page gets a **"Symbol layout" drop-down**: the default, or another layout of its type already in the library. A one-off look is made as a new named layout first, then chosen.
   - A layout used by many parts changes all of them.
2. **Text first (A).** Shape settings (B) move pins, and wires attach to pins: a change would move every pin of the part on every sheet. The wires would follow, but a pin pitch off the snap grid makes wiring awkward, and a whole library can be got wrong at once. B is added later only if the user finds it needed.
3. **Where:** Database Editor → **Library → Symbol Layouts…**:
   - a list of layouts per type, each with a preview of a sample symbol (e.g. a 4-pin connector);
   - each text dragged where it should be, with its size, alignment and whether it is shown;
   - texts per type:
     - connector: designation, part number / name, pin numbers;
     - device: designation, name;
     - splice: designation;
     - sheet port: net name, zones / port name;
     - net label: name, wire info;
   - New layout, Duplicate, Rename, Delete (not one in use, not a type's last), Set as Default.
4. **Existing placements follow right away**, on every open sheet, when a layout or a part's choice changes. Dragging one text of one placement on the sheet (a per-placement override) is not part of this; it can come later.
5. **Existing projects** get a "Standard" layout per type that draws exactly today's look, so nothing changes until a layout is edited.
6. **Storage (planned):** layouts in the library (a table of layouts: type, name, default flag, the texts' placements as JSON); a part's choice on the component (NULL = its type's default). They travel with Library → Import / Export Library like the components. Text placements are relative to the symbol's own frame, e.g. "above the first pin, left-aligned, 2.5 mm", so they fit connectors of any pin count.

**C — a symbol drawing editor, recorded for later (with devices in 8c and Phase 9):** a separate window with a mm grid where a symbol is drawn by hand, like EPLAN's symbol editor or AutoCAD's block editor:
- **drawing tools:** line, polyline, rectangle, circle, arc, text; layers; grid snap;
- **connection points** where wires attach, each numbered to the part's pin (cavity 1, 2 …) and with a wire direction; checked that every pin has one;
- **text placeholders:** designation, part number, pin numbers, any attribute of the part — the same placeholders as the layouts of A, which carry over;
- **several symbols per part** (e.g. a relay's coil and its contacts on different sheets), on the existing symbol slots / multi-part components;
- **DXF import and export** (manufacturer or company symbols, kept as files).

Why later:
- Connectors work well generated (a column of pins of any count); devices need drawn symbols (relay, fuse, ECU outline; IEC 60617 style).
- Drawing these symbols on sheets and writing DXF exports (Phase 9) share the same geometry code, so it is built once, together.
- It is the largest single piece of work so far.

**Order:** A (Symbol Layouts) is the next build when the user asks; then 8b (HV connectors), then 8c; C with devices / Phase 9.

---

## 126. Decided: Net Labels Only Show Their Net; Joining by Name Asks First

*Decided here; built in section 128 (with Cut Net Here and Separate from Net). Settles D6 of `docs/Terminology.md`.*

**Starting point (2026-10-14):** a net label is one kind of object in two states.
- **Naming** (L, a name typed or picked in "Place Net Label"): the label names its wire's net, and every wire with a label of that name, on any sheet, is the same net (spec §8.1). It joins silently.
- **Showing** (L with the name left empty, or placed by the Wire Type tool): the label shows the net's current name in italics and joins nothing. Typing into it renames the net (`rename_net`, §115 onwards).
- Wire Properties renames a net; a name another net already has on a sheet where the net is is refused ("give them net labels with the same name"), but the same name on another sheet joins silently.
- The "Place Net Label" hint says "Same name on this sheet = electrically connected"; it is any sheet.

The user's understanding was that every label only shows its net; the naming state had gone unnoticed (picking the wire's own name changes nothing visible). That is the risk: a label can join two nets without anyone noticing.

**Decided:**
1. **A net label only shows its net** — the net's current name and the wire info. It never names or joins anything. Rename the net and every label on it follows. The italic "showing" look goes; every label is a showing label.
2. **Nets are named deliberately:** in Wire Properties, or by typing into one of the net's labels (which renames the net, as a showing label does today). Placing a label (L) asks for nothing; it drops a label on the wire.
3. **Same name = same net, on any sheet, stays the rule** (spec §8.1). Joining is never silent: when the name typed (Wire Properties or a label) already belongs to another net, on this sheet or any other, the program asks "GND already exists (sheets 2 and 5) — connect this wire to GND?". Yes joins them (one net, as today); No changes nothing. Same sheet and other sheets behave the same (no more refusal on the same sheet).
4. **Rejected alternative:** names never join and only wires, splices and sheet ports connect across sheets. A GND or VBAT used on 20 sheets would need port pairs for every link.
5. **Existing projects:** each label with its own name becomes a showing label; the net it sits on keeps that name as a given name, so nets joined by labels today stay joined and keep their names. Needs a migration (schema version 21).
6. **Sheet ports are unchanged** (§118: a port name only pairs ports). A net name typed in the port dialog does **not** ask "connect?" (decided the same day): it keeps today's behaviour and renames the net on every sheet, joining a net of that name if one exists. A port is itself a deliberate connection between sheets, and the net is typed in the port's own dialog. The question is only for Wire Properties and typing into a label.
7. **Later, optional:** a DRC note for nets joined by name only between sheets, with no sheet port showing it ("VBAT is joined by name only between sheets 1 and 3").

8. **Italics mark an automatic name** (decided the same day): a label on a net called Net7 shows it in italics, a given name (VBAT) upright, so a net still waiting for a real name stands out.

**For the build:** conflicting-label warnings (`wire_links`) go away with the naming state.

## 127. Glossary Decisions in the UI: Item / Instance Wording, Pin Type List, ID Tag, Orphaned in Grey

Builds the UI follow-ups of the glossary decisions settled on 2026-10-14 (`docs/Terminology.md` D1, D2, D11, D16, D17). Display text and one colour only: no schema change, no behaviour change. The code keeps its own names (`component_instances`, `placements`, sub-type `label`).

**D1 — "component", not "part"** ("part" stays only in *part number*):
- Accessory Properties: "Part:" → **"Component:"**. Splitter note: "One component per configuration…".
- Manufacturing exports, Connector Pin Table and Unconnected Pins: column "Part" → **"Component"** (it shows the connector's part number, or its name). An empty BOM worksheet says "No components."
- Error "That part is not a harness accessory." → "That component …".
- Pieces of a split segment are **sub-segments** everywhere: the segment tooltip ("— sub-segment of S1 (600 mm)"), its properties note ("Sub-segment of S1 …: the other sub-segment is adjusted …"), the status after splitting ("type the lengths of both sub-segments"), two harness errors, and Project Settings → Sub-segment lengths.
- A port-joined wire's pieces get no noun (D5): the Device Tree tooltip, Wire Properties' wire ID and the wrong-harness message say "continues (on another sheet) through a sheet port", without the count of parts.

**D2 — item and instance** (code *instance* = UI item, code *placement* = UI instance):
- Device Tree item menu: "Show all placements…" → **"Show all instances…"**; "Delete instance…" → **"Delete item…"**; several selected: "Delete 2 items…". The question: "Delete this item and ALL its instances?" (title "Delete Items"). The list popup: "Instances" / "This item is placed on:" / "No instances on any sheet."
- Mixed selection note: "Select only wires, only items or only accessories, to act on several".
- Deleting from a sheet: "Deleted 2 instances — items kept in the Device Tree." (singular: "Deleted 1 instance — item kept …").
- Properties panel boxes: **"Item Properties"** and **"Instances"**.
- Navigate with nothing drawn: "This item has no instances on any sheet yet." Errors: "That item no longer exists.", "Item X1 cannot belong to both …".

**D11 — Pin type is a fixed list.** The Pin Table's Type cell is a drop-down (signal, power, shield, ground) like the Terminal Group cell. Before, it was free text and anything else silently became "signal" on save. A stored unknown value shows as "signal". **Gender** got the same treatment (asked for the same day): a drop-down per row (unspecified, male, female) instead of free text, where a typo such as "Male" silently became `unspecified` and was then drawn with the connector's default gender (else female), so the connector would not snap onto its counterpart. A new **"Gender for selected pins"** row (above the Terminal Group one) sets the gender of the selected rows at once; gender stays per pin for hybrid housings (glossary D4). The hint reads "Double-click a pin number or name to edit."

**D16 — the Label accessory is the ID Tag.** Library category, accessory name in BOM, Device Tree and tooltips, the placing prompt ("ID Tag" / "Text printed on the ID tag:") and Accessory Properties ("Printed text:"). Stored sub-type stays `label`, so existing files need no migration. Library *components* the user named "Label …" keep their names.

**D17 — orphaned items in grey italics.** The Device Tree drew orphaned items in `#CC6600`, next to HV `#F07800`. Orphaned now uses the unplaced grey (`#888888`) in italics, with the tooltip "Orphaned: all its instances were deleted — place it again or delete the item." `#CC6600` stays, renamed `_COLOR_AMBER`, for the two other things that used it: the Unassigned group and a splice whose BOM class cannot be decided. Orange in the Device Tree now means HV only. Snap markers on the canvas stay orange (only while drawing).

**Tests:** `tests/test_terminology_ui.py` (new: pin type and gender drop-downs, Gender for selected pins, ID Tag, orphaned look, menu and dialog wording, status message, Properties panel titles); `test_exports.py` checks the "Component" columns; wording updated in `test_splices.py` and `test_workflow_requests.py`.

**Hand-test list:** `Test Lists/Glossary Wording - Hand Test List.md`.

## 128. Net Labels Only Show Their Net (Built); Cut Net Here, Separate from Net

Builds §126 (glossary D6). Schema version **21**.

### Decided while building (the user, 2026-10-14)

Once a name lives on the net and not on a label, two things §126 left open had to be settled:
1. **A wire cut in two** (Delete This Leg, or a connector moved away) **stays one net**: both pieces keep the name. Usually the gap is redrawn. To really split the net there is a separate command, **Cut Net Here**, on the same right-click menu.
2. **Pieces joined only by their name** (from "connect? Yes", or from labels before the migration) are separated with **Separate from Net** on the right-click menu. Renaming never asks "whole net or only this piece?".

### What changed

- **Labels only show.** `recompute_sheet_nets` no longer takes label names. Nets are formed by pins, splices, junctions and the nets sheet ports carry (`ports_on_wires`, was `labels_on_wires`). A label on a wire that touches no pin still makes the wire get a connection and an automatic net, so there is something to show. `create_net_label` / `update_net_label` no longer create nets. Labels are always stored with an empty name.
- **Placing a label (L)** asks for nothing (the "Place Net Label" dialog and its "same name on this sheet" hint are gone). A label on no wire shows "?", and the status bar says so.
- **Typing into a label** (double-click, or right-click → Rename Net…) renames the net of the wire under it (`_on_label_renamed`), on every sheet, with the sheet ports carrying it. A label on no wire says so.
- **"Connect?"** (`windows/net_naming.rename_net_asking`, used by labels and Wire Properties): `rename_net` raises `NetNameTaken` when another net with wires has the name on *any* sheet (before, only a clash on the net's own sheets was checked, and it was refused). The question reads "GND already exists (sheets 2 and 5) — connect this wire to GND?", with sheets given by number, else by name. **No** changes nothing, and Wire Properties stays open. **Yes** calls `rename_net(..., join=True)`: on sheets where the other net is, the wires move onto it. On the others the net takes the name. An automatic net that is joined becomes a given one.
- **Sheet ports are unchanged** (§126, 6): `_edit_port`, `_align_ports` and `carry_net_to_matching_ports` join with `join=True`, silently.
- **A real name stays with every piece** (`recompute_sheet_nets`): a group of wires with no port keeps a real name (`user`, or `label` = carried by a port) that one of its wires has, even if another group on the sheet has it too. That is what "same name = same net" on one sheet means now. Automatic names are still one group each (a cut-off piece of Net3 gets a new automatic name). Wires with different real names that get connected (a wire drawn between them) take the first, with the warning "Wires joined into one net had different names: A, B. Using 'A' — rename the net if that is wrong." A port-given name is now kept when the port is deleted.
- **Pieces of a net** (`net_queries.net_pieces`): the connection groups of a net, worked out from the database alone. Joins are pins, splice ports, junctions, ports carrying the net on one sheet, and matching ports between sheets. A given name is searched on every sheet, an automatic one on its own sheet.
- **Cut Net Here** (right-click a wire leg; enabled where Delete This Leg is): deletes the leg (`_remove_wire_legs`), then every piece on the far side that is still on the net gets a new automatic name (`give_new_automatic_net`). The cut wire keeps the net. Status: "Net FEED cut — this side is FEED, the other side Net7." When the sides are still connected (another path, splice, junction or port): "…is still one net". A far piece that continues through a sheet port stays on the net, and the status says so.
- **Separate from Net** (right-click a wire; shown only when its net has more than one piece, `SheetScene._net_in_pieces`): the wire's piece gets a new automatic name. It is refused when the piece continues through a sheet port with matching ports ("give the port another net (Edit Port…), or separate it on the other sheet too"). A port of its own on the piece (no partners) gets its net cleared, so it takes the new one.
- **Italics** now mark an automatic name (`name_source = 'auto'`, passed to `NetLabelItem.set_wire_info`), and a given name is upright (§126, 8). `NetLabelItem.follows_net` and `set_net_name` are gone.
- **Migration 21:** nets named by a label of the same name on their sheet go from `label` to `user`, and every label's own name is cleared. Nets joined by labels stay joined (the groups already share the net row) and keep their names. Nets named only by ports stay `label`. A label whose name disagreed with its net (the old "different labels" warning) now shows the net's name.
- **Demo script** (`build_demo_project.py`): labels only show. IGN_FEED, BATT_+ and GND are named as in Wire Properties, and the second GND wire joins by name (as "connect? Yes").

**Not built** (§126, 7): the optional DRC note for nets joined by name only between sheets.

**Tests:** new `tests/test_net_labels_show.py` covers placing without a dialog, the italic look, a label on no wire, Delete This Leg keeping one net, Cut Net Here (named, automatic, still connected) and Separate from Net. Also new: `test_ports_junctions.py::test_separate_from_net_stops_at_a_sheet_port` and `test_migrations.py::test_migration_21_labels_only_show_their_net`. Tests of the old label behaviour were rewritten: "connect?" No/Yes from a label and from Wire Properties on one sheet and across sheets, wires with different names joined by a pin warn, and labels show "?" off a wire.

**Hand-test list:** `Test Lists/Net Labels Show Only - Hand Test List.md`.

## 129. Symbol Layouts (Built)

Builds level A of §125: where a symbol's texts go, named per symbol type, in the library. Schema version **22**.

### The model

- **A text's style** (`symbol_layouts.TextStyle`): shown, `dx` / `dy` (mm, in the symbol's own frame: they turn and mirror with it), `size` (a factor of the standard size, 25–400 %), `align` ("" = standard, or left / center / right).
- **Relative to today's place** (`canvas/text_layout.styled_rect`): every text keeps its standard rect and alignment, as drawn before. The style is applied on top. The text grows about its **anchor** (where its standard alignment puts it, e.g. the middle of a connector's designation, on the symbol's top edge). The alignment says which end of the text sits at the anchor, and then it moves by dx / dy. A Standard layout (no changes) therefore draws exactly what was drawn before, for any pin count and in both styles. This is how §125's "relative to the symbol's own frame" was built.
- **Texts per type** (`SYMBOL_TYPES`):
  - connector: designation, part number / name, pin numbers (one style for all of them);
  - device: designation, name;
  - splice: designation (from the corner with the fewest wires, as before);
  - sheet port: net name, zones / port name;
  - net label: net name, wire info.
- **Storage:** table `symbol_layouts` (type, name unique per type case-insensitively, `is_default`, `texts` JSON holding only changed texts). `components.symbol_layout_id` holds the choice (NULL = the type's default; `ON DELETE SET NULL`). **Migration 22** adds the column. Every open, new or old project gets a Standard default per type when a type has none (`seed_standard_layouts`, run from `Database._apply_schema`).
- **Rules:** a component chooses only a layout of its own symbol type (connectors → connector, splices → splice, everything else placed as a box → device). A layout in use, or a type's last, cannot be deleted. Deleting the default passes it to Standard, else to the first. Sheet ports and net labels always use their type's default (they are not components).
- **Drawing:** `layout_for(type, component_id)` reads from a cache that is rebuilt per database connection and cleared by every write. `PlacementItem._standard_texts()` lists each text's standard rect, flags, font and colour, and `_texts()` applies the styles. Paint, `boundingRect` and `shape` (the click area) use them. A resized text is drawn with a large font scaled to its mm size. Unchanged ones keep the old integer pixel fonts, so Standard is identical to before.
  - **Sheet port:** dx runs along the wire (away from the connection point) and dy across it. When the port is turned upright (90°–270°), dy is mirrored, so "negative = the net name's side" holds at any rotation.
  - **Net label, refined style:** name and wire info each have their own style. The info still follows the name and the label columns (§93). One shared backing while the info stays beside the name.
  - **Net label, classic style:** the box moves and scales with the name's style. The wire info (the type line) is only shown or hidden.
  - **Harness sheets** are not affected: connector nodes there are drawn by the harness editor.

### The UI

- **Database Editor → Library → Symbol Layouts…** (`symbol_layouts_dialog.py`):
  - **Left:** the layouts per type ("★ default", "(n components)"), with New…, Duplicate…, Rename…, Delete and Set as Default.
  - **Right:** a preview of a sample symbol (a 4-pin connector, an ECU box, a splice on a wire, a port with zone 3.F8, a label on a wire) drawn by the real symbol items with the edited layout (`layout_override`). A dashed handle sits on each text (dotted when hidden). Dragging a handle moves the text.
  - **Form for the chosen text:** Shown, Move right (X), Move down (Y), Size %, Alignment (Standard / Left end / Centred / Right end at the anchor), and Reset This Text.
  - **Saving:** every change is saved at once. `layouts_changed` (coalesced, 150 ms) makes the open sheets redraw (`refresh_current_sheet`, which also rebuilds the other visible sheets since the database changed). Other open sheets redraw when shown.
- **A component's page** gets a **Symbol layout** drop-down for connectors, devices and splices: "Default (Standard)", then the type's layouts. A choice applies at once.
- **Library → Export / Import:** the seed file gains an optional `symbol_layouts` list and a component's optional `symbol_layout` (by name). On import, a layout of the same type and name is skipped. An imported default becomes the project's default only while the project's own is an unchanged Standard. A component's layout is set by name when the project has it. Older seed files import as before.

**Not built (later, if needed):** moving one text of one placement only, shape settings (level B), and a choice of what the connector's second text shows (part number vs name; it shows the component name, as before).

**Tests:** new `tests/test_symbol_layouts.py` covers the placement math, value ranges, Standard per type, create / duplicate / rename / default / delete rules, a component's choice, Standard identical to before, connectors / ports / labels following, a resized text painting, an open sheet following a change, export / import, the dialog and the drop-down. Also `test_migrations.py::test_migration_22_symbol_layouts`. Checked by eye: the 8a demo (copy) rendered with Standard and with a changed connector layout, and the dialog for each type.

**Hand-test list:** `Test Lists/Symbol Layouts - Hand Test List.md`.

## 130. Symbol Layouts: Texts Placed from an Anchor

**Reported (user, 2026-10-15, `Images/SymbolLayouts.png`):** after the part number was moved above the designation in the connector layout, every connector showed it somewhere else. On the 2-pin connectors it was above the designation, on X7 (4 pins) between the designation and the pins, and on X3 (8 pins) in the middle of the pins.

**Cause:** §129 measured every move from the text's standard place. The part number's standard place is under the last pin, so the same move started from a different height on every pin count. The preview's 4-pin sample did not show it.

**Fix:**
- **Anchors:** a connector's or device's designation and name are placed from an **anchor**, a point of the symbol's body: top, middle or bottom, each left, centre or right (`TextStyle.anchor`, `ANCHORED_TEXTS`). X is measured from the anchor to the text's aligned end, and Y to the text's top. A text above a connector therefore stays the same distance above every connector, of any pin count, and inside or around a device box of any size.
- **Other texts** move from their standard place as before: pin numbers (per pin), splice, sheet port and net label texts. Their shapes do not change size.
- **In the editor:**
  - **Dragging** anchors the text to the body's top, middle or bottom, whichever is nearest. Left, centre or right follows the text's alignment, so a centred designation goes from the centre (`text_layout.rebase`).
  - **"Placed from"** lets you pick another anchor. The text stays where it is, measured from the new point. "Its standard place" puts it back there.
  - **Resizing** a text that lies above its anchor makes it grow upwards, its bottom staying put.
- **Layouts made before this fix:** opening the layout in Symbol Layouts… anchors the moved texts where they appeared on the preview's sample, the symbol they were placed on, and saves them. On the user's demo (copy) with the name moved about 21 mm up, every connector afterwards shows the name the same distance from its top.

**Tests** (`test_symbol_layouts.py`):
- a name anchored above the top sits at the same height on 2-, 4-, 8- and 12-pin connectors;
- rebasing keeps the text in place, for the nearest anchor and a chosen one;
- opening a layout anchors old moves;
- "Placed from" keeps the text in place;
- a text above its anchor grows upwards.

## 131. Phase 8b — Decisions Recorded in Advance

*Decided here; built in section 132.* HV connectors (spec §18, Appendix A; §107). An HV connector is already a library type (sub-type `hv_connector`), and its cavities are already orange in the wiring tables. It is placed, wired and drawn like any connector. 8b adds what it is made of and how it is checked.

### Decisions (the user, 2026-10-15; "as suggested" unless noted)

1. **Parts Assembly Table**, kept on the HV connector in the library. Its parts are **rows**, not separate library components, so the library does not fill with clamps and seals that are never placed. A row has:
   - a **role**: housing, HV terminal, shield clamp, shield ring, rear seal / grommet, primary seal, CPA, TPA, HVIL, EMC shell, cover / cap, backshell, assembly bolts;
   - a part number, a description and a quantity;
   - **per connector** or **per used cavity**;
   - an **assembly step** number;
   - a **note** (torque, tool).
2. **Shared rows within a series** (the user: HV connectors of one series share most of their parts). Both ways:
   - **Based on:** an HV connector can name a **base connector**. Its table then shows the base's rows (marked "from base") plus its own. Its own row can **replace** a base row of the same role (e.g. another housing) or **hide** one. Changing the base changes every connector based on it. A base cannot be deleted while connectors are based on it.
   - **Copy rows from…:** copies another connector's rows into this one once. They can then be edited freely.
3. **BOM:** every row is a BOM line in the harness BOM. A **per connector** quantity is multiplied by the number of such connectors in the harness. A **per used cavity** quantity is multiplied by the number of wired cavities, e.g. primary seals and HV terminals.
4. **Exports:** the Manufacturing workbook gets an **HV Assembly** sheet. It lists each HV connector of the harness and its steps in order, with torque and tools.
5. **HVIL pins:** a new **pin type, HVIL**, in the Pin Table, next to signal, power, ground and shield (glossary D11). No separate attribute.
6. **Checks (DRC):**
   - an **HV wire on a cavity of an LV connector** is an error;
   - an **LV wire on a cavity of an HV connector** is an error, except on an **HVIL** pin;
   - an **HV connector without a Parts Assembly Table** is a warning.
7. **Also from the spec (§18):** voltage class B/C, IP rating, shield continuity, assembly torque and tools, post-assembly test voltage and insulation resistance, as HV connector attributes.
8. **No ⚡ anywhere** (§107): HV is orange.
   - harness sheets: an orange outline on HV connector nodes;
   - Device Tree: the connector icon in orange;
   - logical sheets: the existing orange ticks.

## 132. Phase 8b — HV Connectors (Built)

Built to the decisions of §131. Schema version **23**.

- **Correction:** "Connector (HV)" was defined (sub-type `hv_connector`) but not offered in the Database Editor. `LIBRARY_TYPES` took only the Phase 2 and 7 types and cables, so an HV connector could not be created there, and one from a seed file had no matching type in the edit dialog. It is offered now.
- **Data:**
  - **Rows:** `hv_assembly_rows` holds the role, part number, description, quantity, `per` (connector / cavity), step, note, and `replaces_row_id`, an own row in place of a base row.
  - **Hidden rows:** `hv_assembly_hidden` holds the base rows a connector hides.
  - **Base:** `components.base_component_id` (migration 23). Bases can be chained, and `set_base` refuses itself, a non-HV connector and loops.
- **`hv_assembly.table(component, hidden_too)`:** the rows a connector shows, in step order. The base's rows, minus those it replaces or hides, are marked `from base` with the name of the component they belong to, then its own rows. `copy_rows_from` copies another connector's table, as that connector shows it, into own rows once. `check_delete` refuses to delete a base in use (Component Browser → Delete).
- **HV attributes** (component dialog, "HV connector" box, Connector (HV) only): voltage class B / C, shield continuity, assembly torque (Nm), assembly tools, post-assembly test voltage (V), insulation resistance (MΩ). IP rating is the connector's existing field.
- **Assembly tab** on an HV connector's page:
  - **Based on:** a drop-down of the other HV connectors, and **Copy Rows From…**.
  - **Table:** Step, Role, Part number, Description, Qty, Per, Note, From. Base rows are grey, hidden ones struck through "(hidden)", and own rows that replace one say what they replace.
  - **Buttons:** Add Row…, Edit… (own), Replace… (base row → an own row in its place), Hide / Show (base), Remove (own). The row dialog is `hv_assembly_row_dialog.py`.
- **BOM:** a category **HV assembly parts** after Connectors. Each row of each HV connector of the harness adds its quantity: per connector ×1, per used cavity × the connector's wired cavities. The pieces read "X10 (HVC-2P, 2 used cavities)". Rows with the same part number add up.
- **Manufacturing export:** an **HV Assembly** sheet after Unconnected Pins (Connector, Component, Step, Role, Part number, Description, Qty, Note). It is always present; with no HV connector it says so.
- **Pin type HVIL** (`hvil`) in the Pin Table's Type drop-down.
- **Checks** (`hv_drc`, logical sheets; a wire without a wire type is not judged):
  - **HV_ON_LV** (error): an HV wire (wire type voltage class HV / "-HV", or a conductor of an HV cable) on a cavity of an LV connector.
  - **LV_ON_HV** (error): an LV wire on a cavity of an HV connector that is not an HVIL pin.
  - **HV_NO_ASSEMBLY** (warning): an HV connector placed on the sheet whose table is empty.
- **Orange, no ⚡:** HV connector nodes on harness sheets have an orange outline, a little wider (`HarnessNodeData.hv`). In the Device Tree the connector icon is drawn orange (`theme.tree_icon(..., ink=)`). The classic style has no icons, so there the name is orange. Logical sheets keep the existing orange ticks.
- **Library Export / Import:** an HV connector's entry carries `hv_assembly`: its base by name, its own rows, and what they replace and hide, by role and part number. On import, bases and plain rows go first, then replacing rows and hidden ones, so a base may come later in the file.

**Tests:** new `tests/test_hv_connectors.py` (13) covers rows from base and own, a change to the base reaching others, replace / hide / show, chains and refused loops, delete refused for a base, copy once, rows only on HV connectors, BOM quantities per connector and per used cavity, the export sheet, HV_ON_LV / LV_ON_HV / HVIL allowed, HV_NO_ASSEMBLY, library round trip with the base after the connector, the harness node's HV flag, the Assembly tab, and the dialog's HV fields. Also `test_migrations.py::test_migration_23_base_connector`; the export tests count the new sheet. Checked by eye: the Assembly tab, the dialog's HV box and an HV node beside an LV one.

**Hand-test list:** `Test Lists/Phase 8b - Hand Test List.md`.

**Demo, and a fix found making it (2026-10-19):**
- **The demo:** `Phase 8/testProject/Phase8bDemo.dhelms`. At the user's request it is made **from their Phase8aDemo**, with their own sheets, harnesses and items (e.g. HV.X14, Test Harness V02), by `scripts/add_phase8b_demo.py`. That script copies the 8a demo, which itself is never changed, renames the project "Phase 8b Demo", adds the HVC-280 series and WIRE-35mm²-OR-HV to the library, and puts the 8b examples on a new sheet **"HV 8b"** with a new harness **"HV Harness 8b"** and its harness sheet. It refuses if a name or designation is already taken. Checked: all of the 8a demo's sheets, items, wires, nets and labels are unchanged in the 8b demo. The from-scratch demo (`build_demo_project.py`) carries the same 8b content on its sheet "HV"; its default output is now `Phase8bDemoScripted.dhelms`. The first 8b demo, built from scratch, was replaced the same day before it had been opened.
  - **Library:** an HV series. HVC-280-SERIES holds the shared table (housing, HV terminal and seal per used cavity, shield ring, HVIL bridge, CPA, cap) and HV attributes. HVC-280-2P-F is based on it, with its own housing replacing the base's and the cap hidden. HVC-280-2P-M is based on it, with its own pin terminal replacing the base's and a backshell added. HVC-630-2P copied F's rows once. HVC-1P-NEW has no table.
  - **Sheet "HV":** X30 / X31 are the F / M pair (pins HV+, HV−, HVIL), with C002's conductors on pins 1–2 and an LV wire on the HVIL pins (allowed).
  - **On purpose:** X32 (LV) has an HV wire WIRE-35mm²-OR-HV (HV_ON_LV), and X34 (HVC-1P-NEW) has no table (HV_NO_ASSEMBLY).
  - Before, the 8a demo's X30 / X31 were LV connectors on an HV cable, which 8b's check now refuses.
- **Fix:** "per used cavity" counted every wired cavity, so a wired HVIL pin added an HV terminal and seal. An HVIL cavity takes an ordinary LV terminal from its Terminal Group, so HVIL pins are no longer counted (`hv_assembly.used_cavities`, which the BOM now uses too). Test: `test_hvil_cavities_are_not_counted_per_used_cavity`.

## 133. A Harness Sheet Showing Another Harness: a Clear Refusal; Rebinding an Empty Sheet

**Reported (user, 2026-10-15):** X14 and X15, newly placed on a logical sheet and assigned to Test Harness, could not be put on the harness sheet "Test Harness". The message was "X14 belongs to Test Harness. A connector can only be in one harness."

**Cause** (found in the open working copy, read only): the sheet called "Test Harness" was bound to **Body Harness**. Test Harness, created later, had no harness sheet. A sheet's name is free text, and renaming a sheet does not change the harness it shows. The refusal was right, but it did not say which harness the sheet shows, and the sheet could not be rebound: Assign Harness… only took sheets with no harness at all.

**Fix:**
- **The refusal** names both harnesses and the way out (`harness_queries._other_harness`, for connectors and splices): "X14 belongs to Test Harness, but this sheet ('Test Harness') shows Body Harness. A connector can only be in one harness: make a harness sheet for Test Harness (New Sheet → Harness), or, while this sheet is empty, Sheet → Assign Harness…". When the item's harness has a sheet, it names that sheet instead.
- **Sheet → Assign Harness…** now also takes a bound harness sheet with **nothing drawn on it yet** (no nodes, segments, accessories or wiring tables; `sheet_is_empty`). It offers the harnesses without a sheet, and the question says which harness the sheet shows now. A sheet with something on it keeps its harness (refused, and the menu entry is off).

**Tests** (`test_harness_sheet.py`): the reported case (message, then rebinding the empty sheet and placing X9 there), rebinding refused once something is drawn, and the menu entry on and off.

## 134. Moving Items to Another Harness; Rename / Delete Harness; Split Wire Here — Decisions Recorded in Advance

*Decided here; built in section 135.*

**Request (user, 2026-10-15):** rename a harness, which in practice means moving everything in it to another one, and move a few connectors from one harness to another. In the user's earlier tools: select connectors (one or several) on a logical sheet or in the device tree, then choose in the properties where they go.

**Starting point:**
- "Assigned to" (Properties panel) moves one item at a time.
- Wires follow their connectors' harness automatically.
- A harness can be renamed in the database, but not from the UI. There is no Delete Harness.
- A moved connector's node stays behind on the old harness sheet, a leftover nothing cleans up.

### Decisions (the user, 2026-10-15)

1. **Strict moves.** The user: when moving connectors to another harness, usually the net names stay in the old harness, with an interface connector between the two, so the wires are cut first. Wires not needed are deleted. An item (connector or splice) moves to another harness **only if every wire it has ends**:
   - **loose** (an open end);
   - **on a connector or splice moving with it;**
   - **on a connector already in the target harness** (the wire then lies inside it);
   - **on a device** (devices are in no harness; the wire goes with its connector).

   Any other wire **refuses the move**, listing each wire and the way out, e.g. "W007 (X14:2 → X3:1) runs to X3 in Body Harness — cut it (Split Wire Here) or select X3 too". A splice counts like a connector. A wire joined through sheet ports is one physical wire: its ends are checked on every sheet.
2. **Not on the old harness sheet** (the user). An item still drawn on its old harness's harness sheet **refuses the move**: delete it from that sheet first, since it has to be placed on the new harness's sheet anyway. Instances on **logical sheets do not** refuse it.
3. **Split Wire Here** (right-click a wire): cuts the wire at the clicked point, leaving a small gap with two loose ends. Both pieces keep the net and the wire's properties, and the second gets a wire ID of its own, as with Delete This Leg. It works on any leg, so a straight wire such as X10 → SP1 can be cut too. Delete This Leg and Cut Net Here (§128) stay as they are.
4. **Ways to move** (all the same move, under rules 1–2):
   - the Properties panel with **several items selected** on a logical sheet or in the Device Tree: "3 items selected" with one "Assigned to" for all ("— several —" while they differ), then Apply;
   - Device Tree → right-click the selection → **Move to Harness ▸**;
   - **dragging** items onto a harness in the Device Tree.
5. **Before a move**, a confirmation lists the wires going along, and the wire IDs taken in the target harness, which get the next free ID. Moved wires leave their loom, since looms belong to one harness.
6. **Rename Harness…** (Device Tree → right-click a harness): only the name changes; everything stays. It also offers to rename the harness's sheet, so a sheet's name does not hide which harness it shows (§133).
7. **Move Everything to Harness…** (right-click a harness): the same move for all its connectors and splices, under the same rules. With its harness sheet still showing connectors it is refused; to keep the drawing under another name, Rename Harness is the way.
8. **Delete Harness** (right-click a harness): only an empty one, with no connectors, splices or wires.
9. **Split Wires Along a Line** (the user: for moving a connector with 20–30 pins; chosen over splitting a fixed distance from a connector). It is a tool on logical sheets. Drag a line across wires like a knife: every wire it crosses is split where it crosses, as Split Wire Here does (a small gap, same net and properties, the second piece a new wire ID). The status bar says how many wires were split. The cut lies where the user draws it, e.g. across the bundle leaving X14, so the loose ends line up for an interface connector.

## 135. Moving Items Between Harnesses; Split Wire Here; Rename / Delete Harness (Built)

Built to the decisions of §134. No schema change.

- **`database/harness_moves.py`:**
  - `check_move(items, section, harness)` returns a `MovePlan`. Only connectors and splices whose harness changes are checked. Devices and items already there just take the assignment.
  - **Rule 2:** their nodes on a harness sheet of another harness are listed (`on_sheet`).
  - **Rule 1:** each physical wire (port-joined parts included) touching a moving item is checked at its pin ends. An end on a moving item, a device, or an item already in the target harness is fine; any other end refuses the move with the wire's ID, its ends and where the other item is. Loose ends are not pin ends, so they are fine.
  - **The rest of the plan:** the wires going along, those leaving a loom, and hand-given IDs another wire of the target already has (`renamed`, falling back to W012).
  - **`apply_move`:** sets the items' assignment, takes the moved wires out of their looms, sets them back to following their connectors (a harness given by hand is dropped), and removes the clashing given IDs. `harness_items`, `rename_harness` (optionally its sheet too) and `delete_harness` (refused while it has items or wires put in it by hand, or its sheet has something drawn; its empty sheet then shows no harness) complete it.
- **`MainWindow.move_items`** is the one entry for every way of moving. A refusal shows the plan's text: what is on which sheet, which wires and the way out (Split Wire Here, Split Wires Along a Line, or move the other item too). With wires going along it asks first, listing them, the IDs falling back and the loom count. The status bar says how many items and wires moved. The Device Tree and open sheets reload.
- **Properties panel:**
  - **Several items selected** (on a logical sheet, or in the Device Tree with Cmd/Shift-click): "n items selected", the designations, Designation and Location off, and one "Assigned to". It shows "— several —" while they differ, and Apply then changes nothing.
  - **One item:** a changed "Assigned to" also goes through `move_items`, so the rules hold there too. Designation and Location are saved as before.
- **Device Tree:**
  - **Move to Harness ▸** on an item and on several items. It lists the harnesses, without the one all of them are already in.
  - **Dragging** item rows (an item or its instance rows) onto a harness, or anywhere in its branch.
  - **Harness rows** get Rename Harness…, Move Everything to Harness ▸ and Delete Harness, besides New Wire Loom, Rename Wires and Rename Cables. Group rows keep only those three.
- **Split Wire Here** (wire right-click, any leg; `net_queries.split_wire_gap`): a 2 mm gap (`SPLIT_GAP_MM`) centred on the clicked point, kept clear of the wire's ends. The first part keeps the row and connection, and the second gets a copy of its properties and a new wire ID. A given net name stays with both pieces (§128). An automatic one (Net7) is one piece's only, so the other gets a new automatic name, as Delete This Leg does.
- **Split Wires Along a Line** (Draw → Split Wires Along a Line, key **K**; `SceneMode.KNIFE`): drag a line, shown dashed red while dragging. Every wire it crosses is split at each crossing (`split_wires_along`, a corner counted once, from the far end back). The status bar says how many wires were split. Esc leaves the tool.

**Tests:** new `tests/test_harness_moves.py` (14) covers:
- a refused move naming the wire and X1;
- items moving together with their wires (the confirmation);
- refused while on the old harness sheet and fine once deleted there, logical sheets not counting;
- open ends and an item in the target harness allowed;
- a given ID falling back and a loom left;
- Split Wire Here on a straight wire (gap, two IDs, same properties) and along a line;
- the Properties panel for several items and for one;
- a drop in the Device Tree;
- Rename Harness with its sheet;
- Move Everything, then Delete; Delete refused while the sheet has something;
- the knife tool.

The multi-item menu test now expects Move to Harness.

**Hand-test list:** `Test Lists/Harness Moves - Hand Test List.md`.

## 136. Phase 8c-1 — Busbars and Infrastructure (Decided and Built)

Phase 8c is built in three steps: **8c-1** busbars with Infrastructure (glossary D8), **8c-2** stored mating, **8c-3** device configurations 1–5 (D13) with cable assemblies. Schema version **24**.

### Decisions (the user, 2026-10-19: "accept all")

1. **Busbar:** a library type (prefix BB). Its **holes are its pins**, each with a **stud size** (M6, M8 …). It has a current rating, material and cross-section. Wires end on it with ring terminals.
2. **Infrastructure (D8):** a Device Tree group at the top level holding the busbars, sub-grouped by the vehicle section they are mounted in. A busbar is assigned to a section, never to a harness. The Infrastructure BOM lists the busbars, plus the devices as before.
3. **Drawing:** a bar with its holes on logical sheets; a reference node on harness sheets, as devices have.
4. **Harness BOM:** per busbar, **"Also in harness BOM: <harness>"** (the spec's "optional busbar in harness BOM"), off by default.
5. **Checks:** the total current of the wires on a hole above the busbar's rating, and a wire on a hole without a ring terminal, are warnings.

### Built

- **Library:**
  - **The Busbar type** (it was defined, but not offered) is in `LIBRARY_TYPES`. A new busbar's page asks for its number of holes, stud size for new holes, current rating, material and cross-section, and its holes are made when it is created (`generate_busbar_holes`: "Hole n", pin type power).
  - **`pins.stud_size`** (migration 24, `ComponentPin.stud_size`) goes through every pin read and write and the library export / import. In a busbar's Pin Table the Gender column becomes **Stud** (a drop-down, `STUD_SIZES` M4–M16), with **Stud for selected holes**, and the first two columns read Hole # / Hole Name.
- **Drawing** (`PlacementItem.is_busbar`): a copper-coloured rounded bar, 8 mm per hole and 5 mm high, with a white circle per hole. Wires attach at the hole centres. The designation is above the bar and the name to the right of it, clear of wires leaving the holes; both follow the device symbol layout, with anchors (§129–130). There is no resize handle. Harness sheets already had busbar references (§54).
- **Assignment:**
  - **Placing and Properties:** the placing dialog and the Properties panel offer a busbar only sections (`populate_assignment_combo(..., harnesses_too=False)`).
  - **Moving:** a move into a harness is refused ("BB1 is a busbar: it belongs to a vehicle section, not a harness …"; `harness_moves.check_move`).
  - **Also in harness BOM:** the Properties panel has the choice for busbars (`component_instances.bom_harness_id`, migration 24; `busbars.set_bom_harness`).
- **Device Tree:** a top-level **Infrastructure** group, expanded at first load, with one row per section that has busbars ("Battery Box (2)") and the busbars under it. Busbars no longer show under their section row.
- **BOMs** (`report_queries`):
  - **New categories:** **Busbars** and **Devices** come first.
  - **Infrastructure and Section BOMs:** busbars under Busbars, devices under Devices. A busbar in no section is noted.
  - **Harness BOM:** busbars whose "Also in harness BOM" is the harness, as "BB2 (delivered with this harness)".
- **Checks** (`busbars.busbar_drc`, logical sheets, for busbars placed there):
  - **BUSBAR_CURRENT:** a hole's wires together carry more than the rating (design current per wire).
  - **BUSBAR_TERMINAL:** a wire end on a hole whose terminal is not a ring terminal (sub-type ring), or has none.

**Demo:** `Phase 8/testProject/Phase8cDemo.dhelms`, made from the tester's Phase8bDemo by `scripts/add_phase8c_demo.py`. That script copies the 8b demo, which is never changed, and refuses if a name or designation is taken. Checked: all 14 sheets, 24 items, 39 wires and 35 labels of the 8b demo are unchanged.
- **Library:**
  - **BB-CU-6H:** 6 holes, 250 A. Holes 1–5 are M8 with the Terminal Group BUSBAR-RINGS-M8; hole 6 is M10 without one.
  - **Also added:** BB-CU-2H-M6, two ring terminals, the power connector TE-POWER-2P and WIRE-25mm²-RD.
- **Section and harness:** a section "Battery Box" with BB1 and BB2. BB2 is "Also in harness BOM: Power Harness 8c".
- **Sheet "Busbars 8c":**
  - BB1 hole 1 / 2 → X40 at 80 A each, with ring terminals chosen automatically.
  - On purpose, hole 3 → X41:1 and X41:2 at 150 A each (BUSBAR_CURRENT: 300 A on 250 A).
  - On purpose, a wire on hole 6 with no ring terminal (BUSBAR_TERMINAL).
- **Harness sheet "Power Harness 8c":** BB1 as a reference, a breakout point, X40, X41.

**Tests:** new `tests/test_busbars.py` (9) covers holes with stud sizes, the Pin Table's Stud column, the bar's geometry, never in a harness, the Infrastructure / harness BOMs, both checks, the Infrastructure group in the Device Tree, the Properties panel for a busbar, and stud sizes through the library export. Also `test_migrations.py::test_migration_24_busbar_columns`. Checked by eye: the demo's "Busbars 8c" sheet.

**Hand-test list:** `Test Lists/Phase 8c-1 - Hand Test List.md`.

---

## 137. Phase 8c-2 — Mating, and Busbar Holes, Rating and Ring Size (Decided and Built)

Schema version **25**. Two parts: stored mating (8c-2), and three busbar details of spec §4.2 that 8c-1 left out, found while reading the spec for 8c-2.

### Decisions (the user, 2026-10-19)

**Mating.** My first proposal (a pair stored on the items, a "Mates with" field in Properties, cross-references) was replaced by the user's idea:

1. **The library decides which connectors may mate.** For DT06-2S you choose DT04-2P; on a logical sheet DT06-2S then cannot be snapped onto a 2-pin Molex or anything else.
2. **Connectors are mated when they are physically snapped together on a logical sheet**, and only then. Nothing else is saved about a pair by hand.
3. **Nets pass through a mated pair**, pin by pin, as if joined by a wire. When both sides have names the user gave and they differ, snapping asks "connect?" (as joining by name, §126); No = no snap. Automatic names join silently.
4. *(cross-references, Device Tree / harness sheet / export display)* — **left open**, the user decides later.
5. **Older projects:** pairs already drawn snapped together are added to their components' lists, so they stay mated.
6. **The pair's names** no longer lie on top of each other (§53's known issue): each on its own connector's side.
7. **Moving between harnesses (§134):** a pair does not block a move; a pair inside one harness is allowed.
8. **Asked and answered:**
   - **A.** A connector with an empty Mates with list snaps onto nothing; the mating system attribute is information only.
   - **B.** The picker offers only connectors with the same pin numbers (gender not checked: hybrid housings).
   - **C.** A snapped pair the library no longer lists is a check (MATING_NOT_ALLOWED), not pulled apart.
9. **Unmating** (the user asked how): drag one connector away, or right-click → **Unmate from X2**, which moves it 10 mm straight back. Wires are not changed; automatic nets split again; a name the user gave stays shared (one net by name) until Separate from Net — the status bar says so, no question on every drag.

**Busbars** (spec §4.2, "add the busbar things"):
- **Hole table:** each hole's **position from the end** (mm) and **purpose**. With every position given, the holes are drawn where they are, scaled to the bar.
- **Calculated current rating** from cross-section and material, open air or enclosed (× factor, 0.8 default), derated for the project's ambient temperature; the datasheet rating, when entered, is used instead. The page shows "Calculated: 310 A (enclosed, 85 °C)".
- **Ring size check** BUSBAR_RING_SIZE: a ring terminal's inner diameter smaller than the stud, or more than 1 mm larger, is a warning.

### Built — mating

- **Library** (`database/matings.py`): `component_mates` (one row per pair, `component_a < component_b`); `mates_of`, `allowed`, `candidates` (connectors with the same pin numbers, not listed yet), `add_mate` (refuses itself, non-connectors, other pin numbers), `remove_mate`. A connector's page in the Database Editor has a **Mating** tab ("Mating (1)"): the list, **Add…** (a pick list of the candidates) and **Remove**. The seed library lists DT06-2S ↔ DT04-2P; library export / import carries `mates_with` by name.
- **The snap** (`PlacementItem._snap_to_counterpart`): the faces must meet as before (`faces_meet`: same pin numbers, facing, male on female); the mating system no longer counts, the Mates with list does. A connector that fits but is not listed does not snap; `refused_by` names it and the status bar says "X12 does not snap onto X10: MX-4S has no Mates with list — Database Editor → the connector's Mating tab" (or "does not list DT04-4P under Mates with").
- **Mated pairs** (`canvas/matings.py`): `refresh_matings(scene)` runs at the start of every wire sync (`sync_wire_links`), works out which connectors are drawn snapped together (`snapped_pairs`), marks them (`PlacementItem.set_mated_with`) and stores them per sheet (`connector_matings`, placement pairs, cascade on delete). Its notes go to the status bar: "X11 mated with X10." / "X11 unmated from X10. 1 net still shares a name across them (CAN_H) — Separate from Net splits it."
- **Nets:** `matings.pin_aliases()` maps each mated pin's join key to one shared key; `_Joins` uses it in `recompute_sheet_nets` and `net_pieces`, so the wires on X10:1 and X11:1 are one net, and come apart again when the pair does.
- **"Connect?":** on release, before the move is stored — the scene asks `mating_check` before it reports a moved selection (`MoveSession` reports wires before the items report their moves), and `_on_placement_moved` asks for a connector dragged unselected. `MainWindow._new_mating_ok` lists the pins whose given names differ ("pin 1: CAN_HIGH → CAN_H"): **Connect** renames each to the counterpart's name (`rename_net(join=True)`); **Don't Mate** undoes the drag (`MoveSession.cancel()`: items, wires, labels, junctions back) and says "X51 not mated with X50: the nets stay apart."
- **Unmate:** right-click a mated connector → **Unmate from X10** (`SheetScene.unmate_requested` → `MainWindow._unmate`): 10 mm straight back along its faces' direction (`UNMATE_DISTANCE_MM`).
- **Names:** a mated connector's name stands on its own side of the faces, kept 1 mm off them (standard layout; a symbol layout with an anchor still places it).
- **Check** `MATING_NOT_ALLOWED` (`matings.mating_drc`, in `run_basic_drc`).
- **Upgrade:** migration 25 sets `matings_from_sheets`; on opening, `scan_project_matings()` finds the pairs drawn snapped together on every logical sheet (items built off-screen), stores them and adds them to the lists, once.

### Built — busbars

- `pins.position_mm` (NULL = not given) and `pins.purpose` (migration 25, `ComponentPin`, every pin read and write, library export / import). The busbar Pin Table has the columns **Position from end (mm)** and **Purpose** (a position that is not a number, or negative, is refused). `busbar_hole_xs`: holes by position, scaled to the bar's drawn length, to 0.5 mm, unless two would come closer than 3 mm (then evenly).
- **Rating** (`busbars.calculated_rating`, `rating_of`, `calculated_text`): a table of one bare copper bar in open air (35 °C ambient, 30 K rise, typical DIN 43671 values by cross-section, interpolated), × (rise / 30 K)^0.61 for the bar's max. temperature (default **105 °C**) over the project's ambient, × 0.78 for aluminium, × the enclosed factor when enclosed. New attributes `mounting`, `enclosed_factor`, `max_temperature_c`; a new busbar's datasheet rating starts at 0 ("— use the calculated rating"). The busbar page shows the calculated value live; the Info tab shows the rating used and where from. BUSBAR_CURRENT uses `rating_of` and says "(…, calculated)" when it is.
- **BUSBAR_RING_SIZE** (`ring_fit_problem`, `RING_PLAY_MM` = 1 mm): "W123 on busbar BB1 hole 4: its ring terminal RING-M8-16to25mm² (8.4 mm) is too small for the M10 stud."

**Demo:** `Phase 8/testProject/Phase8c2Demo.dhelms`, made from the tester's Phase8cDemo (unchanged; it already held a wire the tester drew, BB2 hole 2 → BB1 hole 4, which is kept) by `scripts/add_phase8c2_demo.py`:
- **Mates with:** DT04-2P ↔ DT06-2S, DT04-4P ↔ DT06-4S (new), HVC-280-2P-F ↔ HVC-280-2P-M; TE-MCP-2P lists nothing.
- **Sheet "Mating 8c-2":** X50 / X51 apart (X50: CAN_H, CAN_L; X51: CAN_HIGH, CAN_L — snapping asks "connect?"), X52 / X53 drawn mated (one net per pin through them), X55 / X54 (TE-MCP-2P does not snap).
- **Busbars:** BB-CU-6H's holes at 15 / 45 / 75 / 105 / 135 / 200 mm with purposes; hole 4 is M10 with a new wire whose M8 ring is too small; BB-CU-2H-M6 uses its calculated rating, enclosed.

**Tests:** new `tests/test_matings.py` (9): the lists and their rules, the Mating tab, only a listed counterpart snaps (both refusal messages), nets through a pair and apart again (Unmate), names apart, given names shared after unmating, "connect?" with Don't Mate (put back, stored back) and Connect, MATING_NOT_ALLOWED, the upgrade scan (once), lists through library export / import and the seed file. `tests/test_busbars.py` +4: positions and purposes (Pin Table, drawing, export), the calculation, the checks with a calculated rating and ring sizes, the busbar page. `test_migrations.py::test_migration_25_hole_positions_and_mating`. The Phase 5 snap tests list their pairs now. Checked by eye: the demo's "Mating 8c-2" and "Busbars 8c" sheets.

**Hand-test list:** `Test Lists/Phase 8c-2 - Hand Test List.md`.

---

## 138. Nets and Wire Properties in the Properties Panel (Decided and Built)

**The user (2026-10-19):** "when a connector/connectors is/are selected, can I also have the pin numbers with their net name? It would be much easier to change the net names like that", and "when multiple wires are selected on a logical sheet I need to be able to change those wire net names as well and also wire properties."

### Decisions (proposed, "A and B as suggested, build it")
1. **Pins and Nets** in the Properties panel for the selected item(s): Pin, Name, Net, Wires; several items in one table ("X10:1"). Typing into a Net cell renames that net as everywhere else (every sheet; a name another net has asks "connect?", §126). A pin with no wire has no net to name.
2. **Selected wires** (one or several, logical sheets): a Wires page — Wire, Net, From, To, the nets renamed the same way; their properties for all at once (wire type, expected current, terminals Keep / Automatic, harness, loom), "— several —" where they differ, Apply changes only what was changed. Wire ID and length stay in Wire Properties… (one wire).
3. **A.** A net cell applies at once, on Enter (a rename may need to ask), not with the Apply button.
4. **B.** **Same Net for All…**: all selected wires onto one net in one step, with one question.

### Built
- `database/net_editing.py`: `pin_nets` (pins of the items in designation order — a splice's ports, else its component's; the net of its wires on the open sheet first, else another sheet; a mated pin with no wire takes its counterpart's, §137, "via X53:1"), `wire_nets`, `nets_to_join` (what changes, and the sheets where another net has the name) and `join_nets` (each net renamed to the name with join).
- `windows/panels/net_tables.py`: `NetTable` (the Net column editable where a net exists; the rename runs after the editor closes, through `rename_net_asking`; refused or No → the old name back), `PinsBox`, `WiresPage` (`_same_net`, `apply`: per wire, `apply_wire_properties` with its manual terminals kept unless Automatic, `set_wire_harness` — not for wires ending in different harnesses — and `set_wire_loom` when they share one harness; Strict enforcement skips a wire and names it; a conductor keeps its cable's type; a drop-down left as shown counts as Keep).
- **Properties panel:** the Pins and Nets box under Instances; page 2 the Wires page (`show_wires`); signals `nets_changed` (the main window redraws the open sheet and the tables), `wires_changed` (types go through sheet ports, wires sync), `wire_properties_requested`. `MainWindow._on_scene_selection`: only wires selected on a logical sheet → the Wires page.

**Width** (the user: the panel had a minimum width now): the Wires page made it 506 px wide — its Terminals drop-down text and no scroll area. Now the page is in a scroll area like the item page, drop-downs shrink to their minimum contents (`AdjustToMinimumContentsLengthWithIcon`), form rows wrap their labels above the fields, Terminals reads Keep / Automatic (the rest in its tooltip), and below 300 px the pin table leaves out Name (its tooltip on the pin) and the wire table To. The panel's minimum is about 100 px again; no text needed it wider.

**Tests:** new `tests/test_properties_nets.py` (6): pins with nets and renaming, "connect?" No / Yes, several items and pins without wires, selected wires and renaming, Same Net for All (one question), properties for several wires (kept when left, set when changed). Checked by eye: the panel with X50 + X51 and with four wires selected in the Phase 8c-2 demo.

**Hand-test list:** `Test Lists/Properties Panel Nets - Hand Test List.md`.

---

## 139. Phase 8c-3 — Device Configurations and Cable Assemblies (Decided)

Spec §4.1 (devices, five configurations, Appendix B), §4.10 (cable assemblies), §4.3 (mating connector: "standalone or cable assembly end — the device does not distinguish"); glossary D13. Decided by the user on 2026-10-19 (my suggestions where marked); **not built yet**.

### Devices
1. **Built-in connectors** are **separate connector components the device refers to** (the user), drawn as **their own symbols tied to the device** (the user), and **nested under the device** in the Device Tree (the user). Designated inside the device, **A1-X1** (IEC 81346 `-` product aspect; `.` stays the module prefix separator, EMS.K1) — suggested, accepted.
2. **Attached cable** (suggested, accepted): defined on the device in the library — cable type, fixed length, end: a connector component or flying leads. Placing the device places its end connector too, as its own item nested under the device; the cable's conductors are drawn pre-wired from the device to it, distinct (e.g. grey, double line) and locked (not moved or deleted on their own). On harness sheets the cable is not routed through harness segments: a locked segment from the device's reference node to its end connector, its length with a lock ("🔒 500"), not typed over; the harness starts at the mating connector. The cable and its end connector belong to the device's part number — in no harness BOM; the harness-side mating connector is in the harness BOM.
3. **A device can have an attached cable with or without a connector, and connectors that are part of it, together** (the user) — Appendix B's 4 and 5. **Several attached cables** are allowed, each with or without an end connector, alongside built-in connectors (confirmed by the user, 2026-10-19). The configuration number follows from what the device has.
4. **Flying leads** are loose ends, **like wires that are not connected to anything** (the user).

### Cable assemblies (suggested, accepted)
5. **Library type "Cable assembly":** part number, cable type, fixed length, **End A** / **End B** (each a connector component or flying leads), an internal wiring table (End A pin → End B pin, conductor colour).
6. **On a logical sheet:** placed as one item (W5) whose ends are their own connector symbols, nested under it (W5 ▸ End A, End B); the internal conductors pre-wired, distinct and locked — its wiring cannot be edited.
7. **Belongs to a harness or stands on its own** (the user). In a harness: routed through segments like a cable; its length is locked from the library, and a check warns when the route differs ("W5 is 1500 mm, its route is 1720 mm"). On its own: not on harness sheets; in the Infrastructure BOM under a new **Cable assemblies** category. One BOM line; its conductors are not separate lines.

### Mating (suggested, accepted)
8. Built-in device connectors and assembly ends are ordinary connector components: the Mates with lists and the snap of §137 apply unchanged (a harness connector X10 snapped onto the ECU's A1-X1; nets pass through).
9. **Wiring straight to a device connector's pins** is allowed; **DEVICE_UNMATED** warns when a device connector has wires but no mated counterpart (the harness BOM is missing its connector). *(Withdrawn 2026-11-10, §146: such a wire is refused.)*

### Device assemblies (the user's case, 2026-10-19)
The user: a device with several attached cables — one ending in a connector, one with open ends — and built-in connectors is ordered on its own; the connector for the open-end cable is ordered separately, and the device plus that connector is then an **assembly**, which must show in the drawings, the library and the back end.

10. **Device assembly**, a library entry (the user: library, not per project): it refers to the device and says, for each open-end cable, which connector is fitted and which lead goes into which cavity; terminals and seals come from that connector's Terminal Groups. Placing it places the device with the connector fitted.
11. **Drawings:** the fitted connector drawn like an attached cable's end connector, marked **fitted** (a separate part); nested under the device in the Device Tree; on harness sheets the same locked segment as the other attached cable.
12. **Who assembles it** (the user: b): a separate assembly step (in-house or a supplier), not the harness maker. Its parts — the device, the fitted connector, its terminals and seals — are listed in the **section / Infrastructure BOM** as separate order lines grouped under the assembly ("A1 assembly: …"), with an assembly sheet in the exports, like the HV Assembly sheet.
13. **Internal part number** (the user): the assembly gets its own internal part number — and **every component in the library can have one**, beside the manufacturer's part number. Built first, in §140.

---

## 140. Internal Part Numbers (Decided and Built)

Schema version **26**. The first step of 8c-3 (§139, 13): it does not depend on the rest.

### Decisions (the user, 2026-10-19: "do as suggested")
- An optional **Internal part number** on every library component (General tab), beside the manufacturer's part number.
- **Unique** in the library when given (a duplicate is refused with a message); **typed by hand** — no automatic numbering: that will come from an **external ERP system** later.
- Shown in the library list and on the component's page, and as a column in the BOMs and exports; carried by library export / import.
- **Later (not decided further):** the user would like a plugin to **import a library from / export the library to an ERP system**. The internal part number is the key for that.

### Built
- `components.internal_part_number` (migration 26, `TEXT NOT NULL DEFAULT ''`) with a unique index ignoring case on the non-empty ones (`idx_components_internal_pn`). `Component.internal_part_number`; `create_component` / `update_component` trim it and raise `InternalPartNumberTaken` ("The internal part number DH-0001 is already used by ECU."); `internal_part_number_owner(number, exclude_id)`.
- **Component dialog:** "Internal part number:" under Part number; checked before saving, like the name.
- **Library:** the list shows it after the name ("ECU  [Bosch]  0 261 …  · DH-0001"), its tooltip has a line for it, and the search finds it; the Info tab shows it.
- **BOMs:** `BomLine.internal_part_number`, filled for lines of library components (by name and part number) when the lines are collected; the BOM tab and the BOM exports (Excel, CSV, PDF) have an **Internal P/N** column after Name.
- **Library export / import:** `internal_part_number` per component; on import, one already used in the project is left out, and the import summary lists it ("Internal part number left out (already used by another component): ECU (DH-0001)").

**Tests:** new `tests/test_internal_part_number.py` (5): unique ignoring case and optional, the dialog's check, BOM line and export column, the library list and search, export / import with a clash. `test_migrations.py::test_migration_26_internal_part_number`; the export tests and two older migration tests follow the new column and index.

**Hand-test list:** `Test Lists/Internal Part Number - Hand Test List.md`.

---

## 141. Phase 8c-3 — Devices, Cable Assemblies and Device Assemblies (Built)

The decisions of §139, built (schema version **27**). Phase 8 is complete.

### Library
- **Definitions** (`models/device_parts.py`) live in the component's attributes, with component ids: a **device**'s `builtin_connectors` (slot → connector) and `attached_cables` (slot, library cable, fixed length, end connector + its slot or flying leads, per conductor the device pin and end pin); a **cable assembly** (`cable_assembly`, prefix W): cable, length, `end_a_id` / `end_b_id` (connector or flying leads), per conductor its End A / End B pins; a **device assembly** (`device_assembly`, prefix A): `device_id` and per open-end cable the fitted connector, its slot and conductor → cavity. Both assembly types are offered in the Database Editor.
- **Configuration** (Appendix B) follows from what a device has (`configuration`, `configuration_text`): "1" built-in only … "4 and 5" — shown on the Parts tab and in the Device Tree's tooltip.
- **Parts tab and dialog** (`component_detail_panel` → `dialogs/parts_dialog.py`): built-in connectors and attached cables with a conductor table (device pin / end pin drop-downs); the cable assembly's cable, length, ends and conductors; the device assembly's device, fitted connectors per open-end cable and cavities. Checked on save: slots given and used once, a cable and a length per cable, and no slot shared between a device and a fitted connector of its assemblies (found by the tests: A2-X3 would have been made twice).
- **Library files** write the parts by name (`to_portable`) and resolve them on import (`from_portable`, `seed_importer._resolve_parts`). A component used as a part cannot be deleted (`component_queries.parts_users`).

### In the project
- **Parts are child items** (`component_instances.parent_instance_id`, `part_slot`, `part_role` builtin / cable_end / fitted / assembly_end): designated inside their item (A1-X1, W5-X1), in its section or harness, renamed and reassigned with it (`update_instance`); a device placed as a device assembly keeps the device as its component and the assembly in `assembly_component_id`.
- **Placing** (`canvas/parts_placing.py`, `place_parts` from `MainWindow._on_component_placed`): the parts' symbols beside the device (built-in connectors, end connectors, fitted ones), a cable assembly as its two ends (End A mirrored, End B 70 mm on) with no symbol of its own; each attached cable's / the assembly's conductors drawn pin to pin or to a loose end, owned by the item (`wire_connections.owner_instance_id`) and grouped as one owned cable named A1-W1 / W5 with its marker. Only what is missing is made; `placing_problem` refuses an assembly without its cable / device.
- **Pre-wired conductors** are drawn as a grey double line and are **locked**: not deleted, split (Split Wire Here, knife), cut by a deleted leg, leg-dragged or extended; their right-click menu offers Wire Properties and says whose they are. They move whole with their item (`MoveSession`); a wire drawn from a flying lead's loose end is a wire of its own, joined by a junction.
- **Tied:** dragging a device moves its parts along (unselected; `MoveSession.tied`); a part can still be moved alone. Deleting the item deletes its parts and conductors (`delete_instance`, `delete_owned_wires`); deleting the device's instance on a sheet takes its parts' instances and conductors there.
- **Device Tree:** parts nested under their item ("A1-X1 … (built-in)", "(cable end)", "(fitted)", End A / End B), a device assembly's name after the device, "Cable Assemblies" in a harness; owned conductors and cables are not listed as wires / cables.
- **Harness moves:** a part alone is refused ("W5-X1 is part of W5: move that instead"); an item's parts are checked and moved with it.

### Harness sheets, checks, BOMs, exports
- **A device's cable on a harness sheet** (`harness_queries.device_cables`, `HarnessEditor._build_device_cables`): a grey dashed line "A1-W1 🔒 500 mm" from the device's reference node to the harness connector its end connector mates with — not a segment, not typed over. Such a device is a placeable reference of the harness.
- **ASSEMBLY_LENGTH:** a cable assembly whose route differs from its fixed length by more than 5 mm (`ASSEMBLY_TOLERANCE_MM`).
- **DEVICE_UNMATED** (`matings.device_unmated_drc`): a device's connector with wires drawn to it but no mated counterpart.
- **Fitted** connectors read "MX-2S · fitted" on the sheet.
- **BOMs:** a cable assembly is one line in **Cable assemblies** (the harness BOM, or the Infrastructure / Section BOM when in no harness); its ends, conductors, terminals and seals are not counted apart. A device's own cables and connectors are in no BOM. A device assembly is a line in **Device assemblies**, and its parts — the device, fitted connectors, their terminals and seals — order lines in **Device assembly parts**, each piece "for A2 (PUMP-KIT)". The Wire List leaves pre-wired conductors out.
- **Exports:** the Infrastructure workbook has a **Device Assemblies** sheet: per assembly ("A2  PUMP-KIT  (DH-0042)") what goes into it.

**Demo:** `Phase 8/testProject/Phase8c3Demo.dhelms`, made from the tester's Phase8c2Demo (unchanged) by `scripts/add_phase8c3_demo.py`: PUMP-CTRL (built-in X1, cable W1 500 mm to DT06-2S, cable W2 300 mm with flying leads — configuration 4 and 5), PUMP-KIT (DH-0100: TE-MCP-2P fitted to W2 as X3), CA-DT-1500 (DH-0200), harness "Pump Harness 8c-3" with its sheet. Sheet "Devices 8c-3": A10 as PUMP-KIT with X60 snapped onto A10-X1 and X61 onto A10-X2 (wires on to X62 / X63); A11, a plain PUMP-CTRL with a wire straight to A11-X1 (DEVICE_UNMATED on purpose); W20 (CA-DT-1500) routed 1720 mm (ASSEMBLY_LENGTH on purpose); A10's cable as a locked line on the harness sheet.

**Tests:** new `tests/test_device_parts.py` (13): configuration numbers; placing with parts (designations, sections, owned conductors and cables, renaming); locks (split, leg, knife, delete; a wire from a lead's end joined by a junction); parts moving with their device; deleting the item / its instance; the Device Tree; a cable assembly (parts, no symbol, BOM line, ends / wires not counted, ASSEMBLY_LENGTH, ends not moved alone); one on its own in the Infrastructure BOM; a device assembly (fitted ends, "fitted", BOM categories, export sheet); DEVICE_UNMATED and the device cable on a harness sheet; the Parts dialog (next slot, a missing connector refused, leads kept) and parts_users; definitions through library export / import. `test_migrations.py::test_migration_27_parts_and_pre_wired`; an older migration test follows the new column. Checked by eye: the demo's sheets and the Device Tree.

**Hand-test list:** `Test Lists/Phase 8c-3 - Hand Test List.md`.

---

## 142. A Device's Box: Pin Layout, Built-in Connectors on the Border, Eight Grips (Decided and Built)

Schema version **28**.

**The user (2026-10-19), on the A10 example:** the device should be resizable; the pin squares (where its cables start) should move from one side of the border to another; the built-in connector's vertical line should sit on the device's border; the attached cables should show under their device in the Device Tree, and Cmd+click should lead there. Asked to explain the options in more detail first (a short multiple-choice was not enough), the user decided:

1. **The built-in connector sits on the border** — not a cable's end connector: the drawing must not suggest that is part of the housing.
2. **Pin layout:** a default in the library, set when the component is created; once placed, each drawing can change its own.
3. **Eight grips**, like a drawing program: any edge or corner.
4. **The attached cables with their conductors** under their device in the Device Tree.

### Built
- **Pin layout** (`placements.pin_layout_json`, migration 28; `PlacementItem._compute_pin_points`): each pin's place is this drawing's (side and mm along it), else the library's side for it (pins of a side spread evenly in pin order), else its old x / y offset, else the first half left, the rest right. The library's sides: `pin_sides` in the component's attributes — the **Side** column of a device's Pin Table (left / right / top / bottom); the Parts dialog puts a device's own pins on the left when it gets built-in connectors.
- **Dragging a pin square** moves it along the border and round the corners; dropped on another pin it goes back. Made easier (the user, same day): it is picked up from a 4 × 4 mm area around it, without selecting the device first (pressing it selects the device), the one under the mouse is drawn larger and blue, and it lands on the sheet's **wire grid** along its side (`PlacementItem._pin_spot`; the 0.5 mm step only where the grid point would be past the corner), so wires drawn on the grid meet it. The whole layout is then this drawing's (`pin_layout_changed` → `MainWindow._on_pin_layout_changed`); its wires follow. Right-click the device → **Reset Pin Layout** for the library's again.
- **Eight grips** (`_grip_rects`, `_resize_to`): corners and edge middles, each with its cursor; the opposite edges stay where they are on the sheet (rotated boxes too), sizes on 0.5 mm. Resizing stores the size and the new position.
- **Built-in connectors on the border** (`canvas/parts_layout.py`): the spine on the box's edge, facing out — mirrored on the left edge, turned on the top / bottom, whatever the device's rotation. Its spot (side, mm of its middle) is the device's placement's (`pin_layout_json` "parts"); by default down the right edge in slot order, and a new device's box is made tall enough for them. Dragged alone it slides along the border and round the corners (`PlacementItem.border_spot`); it follows when the device is resized, rotated or flipped; turned alone it goes back. Drawings from before are seated when the sheet opens. Its designation and name start at the spine and run outward, off the box.
- **Pre-wired conductors' legs can be dragged** to tidy their route after a pin or the box changed; delete, cut and split stay refused.
- **Device Tree:** under a device (and a cable assembly) its cables — "A10-W1  CABLE-2C-0.5mm²  500 mm" — with their conductors ("1 · W017 …"); Cmd+click a conductor on the sheet selects its row.

**Demo:** the existing Phase8c3Demo (the tester may have it open) is not replaced: its A10-X1 would move onto the border when opened. A new `Phase 8/testProject/Phase8c3bDemo.dhelms`, made from Phase8c2Demo by the same script (PUMP-CTRL's own pins on the left), has A10-X1 on A10's border with X60 snapped on, and A11's deliberate wire leaving A11-X1 outward.

**Tests:** new `tests/test_device_layout.py` (7): layout by side / drawn / nearest spot; eight grips with the opposite edge fixed; the built-in connector on the border (box grown, outward texts, dragged round onto the bottom edge with real mouse events, following a resize); seated on opening; dragging a pin square (layout stored, conductor following, refused onto another pin, Reset); the Pin Table's Side column; cables with conductors in the tree and Cmd+click. `test_migrations.py::test_migration_28_pin_layout`.

**Hand-test list:** `Test Lists/Device Box Layout - Hand Test List.md`.

---

## 143. Roadmap Changed: Operations and Undo, Then AI Integration (MCP), Then Drawing Output (Decided)

*Discussion — no code changes.*

**The user (2026-11-08)** asked what comes after Phase 8, then whether an MCP server for working with AI would make sense, and when. After the options were explained: **AI editing is important, because AI will do most of the work on a complex project.** Decided:

1. **New order:** operations and undo (new Phase 9), AI integration through MCP (new Phase 10), then the old Phases 9–12 as 11–14. Undo leaves the old Phase 12.
2. **The phases are renumbered** (table below). Sections before this one keep the old numbers.
3. **Before 9a starts,** the two most recent hand-test lists are done — Device Box Layout and Phase 8c-3 — so there is a known-good state to compare against after the refactor.

### Why this order
- **What MCP is here:** a small server that offers Dendrite's queries and edits as "tools" to any AI client (Claude Desktop, Claude Code and others). The AI then answers from the project's real data and edits through the program's rules, instead of guessing from screenshots. It needs no API key or chat window inside the app; a built-in chat panel using the Claude API could come later on top of the same tools.
- **Reading is cheap, writing is not.** The queries live apart from the UI (`app/database/`), so read tools mostly wrap them. An AI that changes the project needs, first: a way to take a change back (undo — until now only Close without saving, which also throws away the user's own work); every edit as one named, reversible operation that checks its inputs; and a review of what changed.
- **Undo and the AI's write tools are the same work.** Undo needs every edit as an operation that can apply and reverse itself; the AI's write tools call exactly those operations. Every phase built before this layer adds more edit paths that would have to be converted later, so it comes first.
- **Where the writes are today (2026-11-08):** about 200 SQL write lines in 20 files under `app/database/`; outside it only `canvas/matings.py`, `canvas/parts_placing.py`, `windows/dialogs/pin_table_dialog.py` and one file in `models/`. The operation layer is a refactor around existing functions, not a rewrite.
- **Drawing output moves back** because the title block, revisions and the symbol drawing editor add new kinds of edits; built after the operation layer, they are operations from the start. The cost: formal PDF / DXF drawings come later. If they are needed for a customer sooner, that is the one reason to bring the old Phase 9 forward again.
- **Multi-user stays after AI:** an AI agent is effectively a second user, and Phase 12's locking and version history will make that safer still, but the change set (10b) covers one user with one AI first.

### Phase 9 — Operations and Undo (outline; details decided when it starts)
- **9a — Operation layer.** Every edit is a named operation — e.g. `PlaceComponent`, `DrawWire`, `RenameWire`, `MateConnectors`, `MoveToHarness` — that checks its inputs, applies the change and records how to reverse it. The UI calls operations instead of the query functions directly, so the AI cannot break a rule the UI enforces (unique wire IDs, strict snap, HV checks, harness moves…).
- **Questions become parameters.** Where the UI asks today ("connect?" before joining by name or snapping, refusals and confirmations when moving between harnesses), the operation takes the answer as a parameter or returns a refusal with a readable reason. No dialog may open in the middle of an AI request.
- **9b — Undo / redo** on top: per session, 100 steps by default (from the old Phase 12), several operations grouped into one step — one drag, one dialog's Save, one AI request.
- To decide at 9's start: what counts as one step for drags and multi-item edits, whether Save keeps the history, how undo shows in the Edit menu.

### Phase 10 — AI Integration (MCP) (outline)
- **10a — Read and point.** The MCP server runs inside the app and reads the live working copy (requests handed to the Qt GUI thread). Tools: project, harnesses, sheets, items, nets, wire list, segments and lengths, BOMs, manufacturing data, the DRC, library search (components, Mates with lists, terminal groups). A **show** tool selects and zooms to items on the canvas. To decide: whether the server can also open a project without the window (an AI working on a closed project).
- **10b — Write.** The write tools are the Phase 9 operations. Each AI request is a **change set**: a panel lists what was added, changed or removed; the user keeps it or undoes it as one step. The DRC runs after each change set and its findings go back to the AI.
- **10c — Placing what the AI creates.** An AI is good at "connect ECU pin 12 to X3:2", not at choosing coordinates. Options, for the user to decide at 10c: (A) an **unplaced list** — AI-made items wait in the Device Tree and the user drags them in (safe, the user draws); (B) **automatic placement** next to what they connect to, the user tidies (faster, rough); (C) **both** — automatic on sheets the AI creates, the unplaced list on sheets the user has already arranged.
- **10d — Library from datasheets.** "Create DT04-6P from this PDF": components, pins, Mates with lists and terminal groups written through operations. Ties in with the ERP import / export idea (§140).

### Renumbering

| Old | New | Content |
|---|---|---|
| — | 9 | Operations and Undo |
| — | 10 | AI Integration (MCP) |
| 9 | 11 | Title Block, Print, DXF; symbol drawing editor, multi-part symbols (D10) |
| 10 | 12 | Multi-User and Network Database |
| 11 | 13 | Module System |
| 12 | 9 (undo) and 14 (shortcuts, profiles, performance) | Polish |

Updated with this section: §28, `docs/CLAUDE.md`, `README.md`, `docs/Terminology.md`. In earlier sections "Phase 9" (symbol editor, DXF drawing) means the new Phase 11, "Phase 10" the new 12, "Phase 11" the new 13, and "Phase 12" undo (new 9) or shortcuts (new 14).

### Before 9a: the hand tests to finish
- `Test Lists/Device Box Layout - Hand Test List.md` — 12 checks (G1–G2, P1–P3, B1–B3, W1, T1–T2), on `Phase 8/testProject/Phase8c3bDemo.dhelms`.
- `Test Lists/Phase 8c-3 - Hand Test List.md` — 19 checks (L1–L4, P1–P6, D1–D4, H1–H5), on `Phase 8/testProject/Phase8c3Demo.dhelms`.

The other lists stay welcome but do not hold 9a back. Still open, unchanged: glossary D9, 8c-2 point 7 (showing mated pairs elsewhere), the ERP plugin.

---

## 144. Device Box Hand-Test Fixes: Wires Leave the Box Outward; Resizing Moves Only the Dragged Edges

**Hand test (user, 2026-11-08), `Test Lists/Device Box Layout - Hand Test List.md`:** everything works except
- **P1:** wires on a pin square moved to another side "sometimes stay underneath the component and do not follow". The end did follow, but `move_end` rubber-banded the route, so the wire ran across the box (or along its edge) from the new side — it looked as if it had stayed where it was.
- **G2:** resizing from a top grip moved the built-in connector and the pin squares with the top edge: their spots are measured from the box's top / left, and pins spread by the library's Side are spread over the new height.

### Fixed
- **A wire leaves a device box outward** (`utils/wire_geometry.py`: `runs_through_box`, `route_to_box_pin`; `PlacementItem.box_exits`; used in `wire_links.follow_pins`). When a pin's wire end follows it and the rubber-banded route would cross or lie on the box, or not leave the pin straight out of its side, the wire is rerouted instead: the part of it well away from the box is kept, and the rest goes the shortest way with the fewest corners round the box (clearance: the wire grid, at least 2.5 mm; corners on the grid), the last leg straight out of the pin's side. A route that does not touch the box stays as before; with no way round (the other end on the same box) the old route is kept.
- **Resizing moves only the dragged edges** (`PlacementItem._freeze_layout`, `_resize_to`; saved in `MainWindow._on_placement_resized`). At a grip's press every pin's and built-in connector's spot is taken as it is drawn; while dragging, the spots on the edges not dragged are shifted so they keep their place on the sheet, and the box cannot shrink past them (a built-in connector's half length counts). The drawing therefore gets its own pin layout on its first resize — pins are no longer spread over the new size; Reset Pin Layout gives the library's layout again, spread over the box as it is.

### Second round (same day): Phase8c3bDemo, A10 → A10-X3 after moving pins across and back
The user's saved demo showed both conductors to A10-X3 with lines doubling back over themselves and a slanted leg. Rebuilt in a scratch copy and replayed:
- **The real cause of "does not follow":** pressing a pin square of a *selected* device also started the sheet's move-the-selection session (`SheetScene._maybe_start_move` skipped it for a resize, not for a pin drag). On release, for a device with parts (A10: its parts are tied to it) the session reported a move, `_on_selection_moved` re-linked every wire to the pin under its end — the pin had already moved, so the conductor came off A10 — and only then did `follow_pins` run, with nothing left to follow. Now no move session while a pin square is dragged.
- **Detours piled up:** the router kept the wire up to its last point not right at the box, so an earlier detour round the box was kept and a new one added each time. Now the wire is kept only from its other end up to where it first comes within a detour's reach of the box (clearance + grid), and U-turns on one line are removed (`_drop_spikes`): moving a pin back gives the first route again.
- **A pin square dropped onto a built-in connector** (its span on that side, plus 1 mm) goes back, like onto another pin; it had linked the conductor to A10-X1's pin (`PlacementItem._builtin_spans`).
- **A part's texts over a pin square** (A10-X1's, on A10's top edge) took the click; a part now passes the press on when its device has a pin square there.

Demo: `Phase 8/testProject/Phase8c3cDemo.dhelms`, a fresh build from Phase8c2Demo (the tester's Phase8c3bDemo keeps its saved state). Hand-test list: R4, R5 added.

### Third round (same day): pin circles
R1–R5 passed. The user: a pin under A10-X1's text label is still hard to pick up (minor — the connector can be moved aside and put back), and the pin squares look almost the same as the resize grips. Changed:
- **Pins are drawn as circles** (1.2 mm; the one under the mouse or being dragged larger and blue); the eight resize grips stay squares. User-facing word: **pin circle**.
- **Lit through a part's texts:** hovering over a part where its device has a pin circle lights that pin up and shows the move cursor (`PlacementItem._light_device_pin`), so it is clear the press will pick the pin up.

### Phase 8c-3 hand test, L and P (same day)
- **L4:** deleting TE-MCP-2P asked "Delete …? This cannot be undone." first; the refusal (a part of PUMP-KIT) came only after Yes. Now the reasons a component cannot be deleted (HV base §131, part of a device or assembly §141) are checked first and said straight away (`component_browser_panel.delete_refusal`). Re-test: R1 in the 8c-3 list.
- **D4 (checked while writing it out in detail):** Move to Harness on a part alone (W20-X1) said "is part of W20" under the heading "Wires running to items that stay — cut them first", together with W20's own pre-wired conductors as wires to cut (they cannot be cut). Now reasons that an item cannot go at all — a part (§141), a busbar (§136) — are `MovePlan.blocked` and said alone; the other checks are skipped for them.
- **P4 remark, open:** on a newly placed A2 the flying leads of A2-W2 end where they were drawn (straight out of the pins); their legs can be dragged, their loose ends cannot be moved or put onto a pin. How a flying lead is connected to a connector placed later (X16) — to be decided by the user.

**Tests:** 7 new in `tests/test_device_layout.py` (suite 625) — the router (round the box, straight out, on the grid, None from the box), a pin dragged onto the other side with its wire going round, resizing from the top grip with real mouse events (pins and A1-X1 stay, the box stops at them); no move session during a pin drag; back and forth without piled detours; not onto a built-in connector; a part's texts over a pin square. Ruff, Pyright clean.

**Hand-test list:** R1–R3 added to the Device Box Layout list.

---

## 145. Connectors Fitted on Flying Leads on the Sheet (Decided)

*Discussion — no code changes yet.*

**The question (hand test 8c-3, P4, 2026-11-08):** on a newly placed A2 (PUMP-CTRL) the flying leads of A2-W2 end where they were drawn; how are they connected to a connector placed later (X16)? Today a lead's leg can be dragged, its loose end cannot be moved, and the only way is a wire drawn from the loose end (a junction). Options explained: A keep it so; B the loose end movable, not onto pins; C the loose end dropped onto a connector pin. The user chose **C** and corrected it: the connector is not a harness connector — **it becomes part of the device**, nested under it and named with its prefix, in no harness. The user also noted that the fitted A10-X3 (TE-MCP-2P) can be deleted alone, which is right: a fitted connector may have to be replaced.

### Already decided (§139, §141) and kept
A connector fitted on a device's leads belongs to the device: nested under it in the Device Tree, designated inside it, in no harness and no harness BOM; the harness starts at the connector that mates with it, the leads are a locked line on the harness sheet ("A10-W2 🔒 300 mm" — no length check needed); its terminals and seals come from its Terminal Groups and are listed under **Device assembly parts** in the Infrastructure / Section BOM; it moves with the device.

### Decided (the user, 2026-11-08)
1. **A flying lead's loose end can be dragged** — anywhere to tidy, or **onto a connector pin**: the lead then ends in that connector, which becomes a **fitted part of the device** (`part_role` fitted), nested under it.
2. **Naming:** the connector keeps its own number with the device's prefix — X16 → **A10-X16**. If the device already uses that slot (its own parts or its assemblies'), it gets **the next free one** (lowest free number, as the Parts dialog does).
3. **Which connector can take a lead:** only one that is not a part of another item and has no harness wires on its pins. A connector assigned to a harness leaves it and takes the device's section.
4. **Leads of one attached cable may go into several connectors** (e.g. W2's lead 1 into A10-X16, lead 2 into A10-X17). Consequence: the library's Device Assembly — today one fitted connector per open-end cable — must allow a connector per lead (conductor → connector slot and cavity).
5. **An assembly made on the sheet (option c):** allowed straight away; a check warns "A10: assembly not in the library" until **Save as Device Assembly…** (right-click the device) stores it as a library Device Assembly with its name and internal P/N — the device then becomes that assembly. Until then its parts are listed under Device assembly parts without an internal P/N. (§139 point 10 — assemblies are library entries — stays the goal; this is the way there from the sheet.)
6. **Deleting a fitted connector (option a):** a device placed as an assembly (A10 as PUMP-KIT) becomes **the plain device again** (PUMP-CTRL); the status bar says "A10 is now PUMP-CTRL — PUMP-KIT's X3 was removed"; its leads end loose. Fitting another connector then follows point 5.
7. **Mating stays as it is:** a harness connector snaps onto A10-X16 like onto A10-X3 (Mates with lists, §137).
8. **Extension wires are part of the device too** (the user, same day): when a lead has to be lengthened, the wire drawn from its loose end to the fitted connector belongs to the device (in no harness, not in the harness BOM or Wire List), like the connector.

Proposed with point 8 — **confirmed by the user, 2026-11-10 ("all as proposed")**:
- **When a wire is an extension:** it runs from a lead's loose end (directly, not through other wires) to a connector fitted to the same device — or to a free connector, which then becomes fitted (points 1–3). A wire from a loose end to anything else (a harness connector, a splice, other wires) stays a harness wire, joined by a junction, as today.
- **Editable, not locked:** the user drew it, so it can be moved, split and deleted like any wire; it is listed under the device's cable in the Device Tree ("A10-W2 · 1 + extension").
- **Its length is typed** (Wire Properties), as for jumpers: until then "Default — verify", and a check warns. Logical sheets have no lengths, and the device's leads are not routed on harness sheets.
- **The joint:** the junction at the loose end can be **Replace with Splice** (§76); a splice there is a device assembly part. Without one, no part is listed for the joint.
- **Save as Device Assembly** (point 5) stores the extensions with it: per lead its extension's wire type and length.

- **With §146** (no wire into a device's own connector): an extension is the one exception — a wire from a lead's loose end to a connector fitted to the same device is let through.

**Built 2026-11-10: §148.**

## 146. No Wire into a Device's Own Connector

**Decided 2026-11-10** (the user, at hand test D3 of the Phase 8c-3 list: "I do not understand how a wire can go from the back of a connector A11-X1 when that connector is part of A11"). §139 point 9 allowed wiring straight to a device connector's pins as a shortcut, with DEVICE_UNMATED warning that the mating connector was missing. Offered: (a) keep that, or (b) refuse such wires. **The user chose (b):** the drawing shows what is built — a harness connector is snapped onto the device's connector first, and the wires go to that one. §139 point 9 is withdrawn.

**The rule:** no wire may be drawn into a connector that is part of another item — a device's built-in connector, its cable's end connector, a connector fitted to its flying leads, and (the same thing physically) a cable assembly's end connector. Only the item's own pre-wired conductors end there.

**Built:**
- **Drawing is refused**, with the reason in the status bar: "Not drawn there: A11-X1 is the built-in connector of A11 — a wire cannot go into it. Snap a mating connector onto it and draw the wire to that one." Starting a wire on such a pin is refused at the first click, ending one there at the click that would finish it (the wire tool keeps drawing, as for a wire on top of another). `matings.part_connector` / `part_connector_refusal`, `wire_links.part_connector_refusal` (called from `new_wire_refusal`, and again in `MainWindow._on_wire_drawn` so nothing gets past the tool).
- **DEVICE_PIN_WIRED** (error; `matings.device_pin_wired_drc`) replaces DEVICE_UNMATED: a part connector on the sheet with a wire in it that its item does not own — names the wires ("A11-X1 (built-in connector of A11) has W012 drawn into it: …"). It finds the wires of **older drawings** (they are kept, not removed) and those that got onto a pin when something was **moved** (a wire end or leg dragged there, a connector moved onto a loose end) — moves are not refused, the check reports them.
- A device connector with nothing mated has no wires any more, so there is nothing left for DEVICE_UNMATED to warn about; the rule is gone.

**With §145 (built in §148):** an extension wire from a lead's loose end to a connector fitted to the same device is owned by the device, so the check passes it, and drawing one is not refused.

**The demo:** Phase8c3Demo / Phase8c3cDemo keep the wire drawn straight to A11-X1 — now the example of an older drawing for DEVICE_PIN_WIRED (hand test D3 rewritten).

**Tests:** `test_device_parts.py::test_no_wire_into_a_devices_connector_and_its_cable_on_harness_sheets` (refused from the tool and from `wire_drawn`, started or ended there; one moved onto the pin found as an error). 625 pass; Ruff and Pyright clean.

## 147. Phase 9: Undo and Redo — the Database Records Every Change

**Started 2026-11-10** — the user: "I will test later. First commit then Phase 9" (the open 8c-3 hand tests D3, H1–H5, R1 follow; §143 point 3 no longer holds 9 back). Commit `fbcfbc5` holds everything up to §146.

### Decided (the user accepted all five proposals, 2026-11-10)
1. **How an edit is taken back.** Offered: (A) every operation carries its own hand-written reverse — about 150 of them, and a reverse that forgets one side effect (a renumbered wire, a re-derived net, a dropped splice port) leaves the project subtly wrong; (B) the database records the reverse itself and the window redraws from the project after Undo; (C) a copy of the whole project per step — slow and large. **Chosen: (B).** Nothing can be forgotten, and every edit written later (§145, title block, the AI's) is undoable from the day it exists. The cost: after Undo the open sheets are redrawn whole.
2. **One step is one user action:** one drag (with everything that follows it), one finished wire, one dialog closed with Save / OK, one menu command, one paste; typing in the Properties panel is one step per field. Later, one AI request is one step.
3. **Save keeps the history:** after Save, Undo still goes back past the save point, and the project shows as unsaved again. The history ends when the project is closed. 100 steps.
4. **Edit menu:** "Undo Draw Wire" / "Redo Move" with Ctrl+Z / Ctrl+Shift+Z (Cmd on a Mac), and a **History** list that goes back or forward several steps at once (later the place for an AI's change set).
5. **The library is in the same history** as the drawing: a drawing edit often depends on a library edit made just before it.

### Built
- **`app/database/undo.py` — the recorder.** When a project's working copy is opened, temporary triggers are put on every project table (not `app_settings`: window and view settings are not edits). For each row added, changed or removed they write the SQL that reverses it into a temporary log (`undo_log`, in memory) under the current step number. Temporary means: only on the working copy's connection — **the .dhelms file and the schema are unchanged** (still version 28). `recursive_triggers` is on so that `INSERT OR REPLACE` logs the row it replaces; rows removed by `ON DELETE CASCADE` are logged like any other.
- **Undo** runs a step's SQL latest first, with foreign keys checked at the end (rows come back child before parent); what that changes is logged as a new step, which is the **redo**. A new edit clears what could be redone. Past 100 steps the oldest is dropped.
- **Steps.** `undo.step("Draw Wire")` / the `@named("…")` decorator name what the user did; a change made outside any named step still becomes a step, called "Edit" — nothing escapes the history. A step is closed when the event that wrote to the project has been handled (`db.on_write` → a zero-length timer in the main window → `undo.mark()`), so one drag that runs several handlers is one step, and a dialog opened from a named handler belongs to it.
- **Upkeep is not a step** (`undo.background()`): re-deriving wire attachments and nets while a sheet is drawn, the mating scan on opening, saving. Its changes ride with the step before it and are re-derived when the sheets are redrawn; it never clears what can be redone. Opening sheets and leaving the program idle add no steps (checked on Phase8c3cDemo with the event loop running).
- **The window** (`MainWindow`): Edit → Undo / Redo with the step's name, Edit → History (redo steps above "— now —", undo steps below; choosing one goes there); the status bar says "Undone: Move". Afterwards `_redraw_from_project` reads everything again: the sheet list, tab names, open sheets (the active one and the other visible ones now, hidden tabs when shown; a tab whose sheet is gone again closes), the Device Tree, Properties (cleared), and the Project Navigator and Database Editor if open. A wire half drawn is given up first.
- **Names so far:** the main window's handlers (New / Rename / Delete Sheet, Draw Wire, Place Item, Move, Resize, Move Pin, Rotate / Flip, Delete, Unmate, Cut Net Here, Separate from Net, Replace with Splice, Wire Properties, Move to Harness, Rename / Delete Harness, Split Wire, … ), the Database Editor's (Add / Edit / Delete Component, Pin Table, Import Library, Symbol Layouts, Import Symbol), and — named after the panel wrote — Edit Properties, Edit Wire, Edit Net, Delete Item, Edit Harness Sheet. Anything else reads "Edit".
- **Unsaved mark:** unchanged (`total_changes`): any undo or redo marks the project unsaved, also when it lands exactly on the saved state.

### Not built yet — the rest of 9a
Undo did not need it, the AI's write tools (10b) do: **operations as callable functions** with checked parameters, where today's dialogs and confirmations ("connect?", harness-move refusals) become parameters or readable refusals, so that no dialog opens in the middle of an AI request. With (B) these no longer carry a reverse — they only need a name and their checks. Best built together with 10b, tool by tool, against what the AI actually has to do.

Also open: finer step names from the panels ("Rename W012" instead of "Edit Wire"); a History panel instead of the menu, if the list proves too short on space.

### History panel, what a step changed, Enter applies (the user, 2026-11-10)
After the hand test the user asked for the steps in a panel under Properties, if possible with what was changed next to each ("which wire, connector, name"), and for Enter in a text box to apply.

- **History panel** (`windows/panels/history_panel.py`), a dock below Properties (Edit → Show History Panel): the steps, the latest on top; undone steps stay above it in grey italics; the last row is "Project opened". The row of the project's present state is bold. Clicking a row makes it the present state — everything above it is undone, or a grey row and those below it redone. Edit → History (the menu) stays.
- **What a step changed** — "Move — A10", "Edit Properties — X99", "Draw Wire — W012", "Delete Sheet — Body". No handler had to be touched: the triggers also log, per changed row, a **kind** and its **name** (`undo._LABELS`: items by designation — placements and harness nodes by their item's; wires by wire ID; sheets, components, cables, nets, harnesses, sections by name). A step is described by one kind: the one its name is about (`_KIND_WORDS`: "Rename Net" → the net), else the first of item, wire, cable, sheet, component, … that it touched. Within the kind, rows **added or removed** are named before rows merely changed (a new wire re-links others); a renamed row is said once, by its last name; a device's parts (A10-X1) are said with the device; three names, then "+4". A wire drawn between pins gets its ID a moment after its line, so the text is read from the log when shown (fixed once a step has been undone). A loose wire has no ID and shows none.
- **Enter applies** in the Properties panel: Designation and Location note (as Apply Changes), and Load current on the wires page (as its Apply button).

**Tests:** new `tests/test_undo.py` (8, with the two below): every kind of change comes back (cascade, replace, blob, quote); step names, nesting, an empty step is none, view settings are not edits, a new edit clears redo, the 100-step limit; upkeep rides with the last step; in the window: place a device with its parts, draw a wire, drag, delete — undone and redone one by one and three at once, the database identical at every point and the sheet showing it; saving keeps the history, showing sheets adds no steps; a closed project has none. 631 pass; Ruff and Pyright clean.

**Hand test list:** `Test Lists/Phase 9 Undo - Hand Test List.md`.

**Hand test (user, 2026-11-10):** B1–B6, H1–H6, P1–P7 pass. Two findings, both fixed: (H3) no unsaved mark was visible — on a Mac Qt shows only the dot in the close button, so the title now also says "— Edited" (`_refresh_modified`); (P1) a designation applied in the Properties panel did not show on the sheet until something redrew it (older than Phase 9) — `_on_instance_updated` now refreshes the placement items whose designation changed (the item's parts too), the labels and cable markers. P8 and S1 were rewritten (P8 was unclear; S1: the selection box is Shift+drag, which the user had not found). Re-tests R1, R2 added. Test: `test_a_designation_changed_in_properties_shows_on_the_sheet_and_is_undone`. Second round the same day: P8, S1, R1, R2 pass (the user's note on R2 about a text box not highlighting did not recur). For the panel, the details and Enter: section N of the list; test `test_the_history_names_the_wire_that_was_drawn_or_deleted`, and the panel's rows and clicks in the place / draw / move / delete test. Demo for the list: `Phase 9/testProject/Phase9UndoDemo.dhelms`, a copy of Phase8c3cDemo.

## 148. Connectors Fitted on Flying Leads on the Sheet (Built)

**Built 2026-11-10** (the user: "do 145 first", before Phase 10a), as decided in §145 with the extension-wire rules the user confirmed ("all as proposed"). Schema version 29.

### On the sheet
- **A wire's loose end can be dragged** (select the wire, press on its loose end, drag; `move_session.EndDrag`): it follows the pointer, snapping to pins, the rest of the wire re-routed at right angles. It works for any wire's loose end, and for a flying lead's — whose legs could already be dragged (§142) but whose end could not. An end joined to another wire by a junction stays put. The canvas no longer pans when the press is on a selected wire's loose end (`SheetCanvas._starts_left_pan`).
- **Dropped onto a connector pin, a flying lead fits that connector to its device** (`MainWindow._on_wire_end_moved`, `wire_links.lead_fit_plan`, `database/lead_fitting.py`): the connector becomes a part (`part_role` fitted), nested under the device, renamed X16 → **A10-X16**, out of its harness, into the device's section; the status bar says "X16 is now A10-X16, fitted to A10's leads (part of A10, in no harness)." If the device already uses the slot — its own parts, its library parts, or a slot in any of its device assemblies — it gets the lowest free X number (`lead_fitting.free_slot`).
- **Refused, with the reason:** a connector that is part of another item ("A2-X1 is part of A2"), one with harness wires on its pins, a cavity already taken, a device without flying leads, something that is not a connector. A refused drop puts the end back.
- **Several connectors per cable:** each lead goes where it is dropped (lead 1 into A10-X16, lead 2 into A10-X17).
- **History:** "Connect Lead — A2-W2 1 → A2-X16:1" (`undo.describe`, new: an action can say what its step changed).

### Extensions (§145 point 8 and the confirmed proposals)
- A wire drawn (or moved) from a lead's loose end — directly, or from the splice the lead ends on — to a pin of a connector fitted to the same device (or a free connector, which is then fitted) is an **extension** (`wire_connections.extension`, `wire_links.mark_extensions`, run with every wire sync): owned by the device like its leads (`owner_instance_id`), so it is in no harness, not in the Wire List or a harness BOM, and the one wire allowed into a part connector (§146). It is **not locked** (`WireSegmentData.locked` is false for it): moved, split and deleted like any wire. A wire that stops being one (its end moved elsewhere) is an ordinary wire again.
- It is joined to the lead by a junction at the loose end (as before). **Replace with Splice** there makes the splice the device's **joint**: a part of it (`part_role` joint, A10-S1), in no harness, listed under Device assembly parts (`lead_fitting.joint_of_lead`).
- **Its length is typed** in Wire Properties; until then check **EXTENSION_LENGTH** warns ("W012 extends a lead of A10, but its length is not typed (Wire Properties): Default — verify.").
- In the Device Tree under the device's cable: "1 BK + extension · W012".

### What the device is, from the drawing
- `lead_fitting.actual_assembly`: per fitted connector and cable, which lead goes into which cavity — directly or through its extension (matched by net) — and which leads are extended (wire type, length).
- After every edit (`MainWindow._after_wire_sync` → `_reconcile_lead_assemblies`, not while sheets are only redrawn) the device is the library device assembly its drawing matches — **by what is fitted where, not by slot name** (A11-X70 counts as PUMP-KIT's X3: `Fitted.structure`). Compared: the connector part, the cable, the lead in each cavity, which leads are extended; not compared: the slot name, an extension's wire type and length (the user kept this on 2026-11-10; one case per test in `tests/test_assembly_matching.py`, hand tests M1–M7). Otherwise it is the plain device: "A2 is now PUMP-KIT (a device assembly in the library)." / "A10 is now PUMP-CTRL — PUMP-KIT's X3 was removed." Deleting a wire or a wire leg adds the note to its message ("Deleted 1 item.  A11 is now PUMP-CTRL — it no longer matches PUMP-EXT.": `MainWindow._lead_note`).
- **ASSEMBLY_NOT_IN_LIBRARY** (warning): a device with fitted connectors that matches no library assembly — "right-click A2 → Save as Device Assembly…". Until then the BOM lists it under Device assemblies as "PUMP-CTRL + fitted (not in the library)", without an internal P/N, with its parts under Device assembly parts (also on the export's Device Assemblies sheet).
- **Save as Device Assembly…** (right-click the device; a dialog for its name, suggested "PUMP-CTRL-KIT", and internal P/N): stores the drawing as a library device assembly — fitted connectors with their slots and cavities, and per extended lead the extension's wire type and length — and the device becomes it. Placing that assembly again draws the extensions too (with their lengths, joined by junctions).
- **Deleting a fitted connector** (or a joint) on the sheet, when it has no other instance, removes it from the device: the item is deleted, its leads end loose, and the device becomes what is left — "Removed A2-X3 from the device: its leads end loose.  A2 is now PUMP-CTRL — PUMP-KIT's X3 was removed."

### The library
- **Device assembly → Parts:** one row per fitted connector (Cable, Connector, Slot) with **Add / Remove**, so one cable's leads can go into several connectors; the cavities table shows the selected row's cable. Refused on Save: a lead into two connectors. Extensions saved from the sheet are kept (shown "+ extension 450 mm"). `Fitted.extensions` in the attributes; library export / import carries them by wire-type name.
- Placing an assembly with several connectors on one cable places each and runs each lead into its own (`parts_placing._place_device_parts`).

### BOM
Device assembly parts now also list the joint splice and each extension ("extension of a lead of A10 (450 mm) — for A10 (PUMP-KIT)", flagged while its length is not typed); terminals and seals are counted for cavities reached through an extension too.

**Demo:** `Phase 9/testProject/Phase145Demo.dhelms` (project "Phase 9 Lead Fitting Demo"), made by `scripts/add_lead_fitting_demo.py` from Phase8c3cDemo (unchanged): sheet "Devices 8c-3" has A2 with its loose leads A2-W2 next to the free DT04-2P X16 (the hand-test case of §145), and A11 with two free TE-MCP-2P, X70 and X71, beside its leads.

**Tests:** new `tests/test_lead_fitting.py` (6): a loose end dropped with the mouse fits the connector (renamed, out of its harness, its symbol relabelled), the second lead, "not in the library", the BOM, Save as Device Assembly, undo; refusals (another item's part, harness wires) and the next free slot, and matching PUMP-KIT whatever the slot is called; an extension (owned, not locked, junction, EXTENSION_LENGTH, not in the Wire List, in the BOM, saved with the assembly and drawn again when it is placed); deleting a fitted connector turns PUMP-KIT back into PUMP-CTRL, two connectors on one cable; a joint splice; the Parts dialog with two connectors on one cable. `test_migrations.py::test_migration_29_extensions`. 640 pass; Ruff and Pyright clean. Checked on a copy of the demo with the event loop running.

**Hand test list:** `Test Lists/Lead Fitting - Hand Test List.md`.

---

## 149. Phase 10a — AI Reads and Shows the Open Project (Decided)

*Discussion — no code changes.*

**The user (2026-11-10)** said "Start 10a", then, after the questions below were explained: "Dont build anything for now." Section 143 had left open whether the server can open a closed project; the rest came up when the server was planned in detail. Decided:

1. **Clients: Claude Code for now.** Dendrite runs the MCP server itself and listens on a local address (`http://127.0.0.1:<port>/mcp`, the Streamable HTTP transport), which Claude Code connects to directly. Only the running app has the unsaved edits (the file changes on Save), so the server cannot be a separate program reading the `.dhelms`. **A companion program** — a small stdio relay for clients that start their servers as a program, such as Claude Desktop — **comes later, if another AI client is needed.**
2. **On by default, protected by a key; one-time setup.** While Dendrite runs it listens on 127.0.0.1 only (never the network). Every request needs a secret key that Dendrite makes up by itself; requests from a web page (an `Origin` header) are refused. So other programs on the computer and websites in the browser cannot read the project; Claude Code can, because the setup command carries the key. **Tools → Connect Claude Code…** shows that command (`claude mcp add --transport http … --header "Authorization: Bearer …"`) ready to copy — pasted into a terminal once, after which Claude Code connects by itself whenever Dendrite runs, nothing to switch on. The same window has an Off switch (per computer, not per project), the port, and the AI's recent requests ("10:42 run_drc — Devices 8c-3"); the status bar shows when Claude Code is connected. It says in one line that what the AI reads is sent to its provider. (First proposed as off by default with a switch; the user accepted the revision "on by default with the automatic key".)
3. **The open project only.** No project open: every tool answers "No project is open in Dendrite." Reading closed files (comparing projects, an older revision) is **a separate phase later** — it brings a second working copy, a file also open in the window, and schema upgrades on open.
4. **The tools, read-only, in the UI's words** (item, instance, component — §127, `docs/Terminology.md`):
   - `get_project` — name, file, unsaved changes, sheets (logical and harness, with numbers), harnesses, vehicle sections, counts.
   - `get_view` — the active sheet and the selection ("what is this?").
   - `list_items` / `get_item` — items by type, harness, text; one item's component, pins with nets and wires, where it is drawn, its parts (fitted, cables, joint), mated pair, assembly.
   - `list_nets` / `get_net` — a net's pins, wires and sheets.
   - `wire_list`, `harness_segments` (segments, typed lengths, wires per segment, accessories), `bom` (harness, section, Infrastructure — the Project Navigator's lines), `manufacturing` (per harness: pin table, connections, unconnected pins, unassigned terminals, design rules — the export's sheets).
   - `run_drc` — one sheet or all: rule, severity, message, items.
   - `search_library` / `get_component` — components by text and type, with pins, Mates with lists, terminal groups, device parts and assemblies.
   - `show` (decision 5).
   Long answers come in pages. Each call runs on the Qt GUI thread (handed over from the server's thread), so it sees one consistent state.
5. **`show(["X16", "W012", "Net CAN_H"])`** switches to the sheet they are drawn on (opening its tab), selects them and zooms to fit; on several sheets it takes the first and names the others in its answer. Never an undo step (a selection is not an edit). Refused while the user is busy on the canvas (drawing a wire, dragging): "the user is busy on the canvas".
6. **The official `mcp` Python package** (2.3.0 on 2026-11-10), pinned to one version and upgraded only on purpose — not a protocol implementation of our own. It follows MCP's revisions for us and already has what later steps want: progress, asking the user during a request (10b, instead of a dialog — §143), notices to the AI (project changed), the standard sign-in for a network server (Phase 12), and stdio for the companion program. Its ten or so dependencies weigh little next to PySide6. Our tool definitions stay in our own list, apart from the transport.

**Built 2026-11-10** (the user: "Build 10a."): §150.

---

## 150. Phase 10a — Claude Code Reads and Shows the Open Project (Built)

**Built 2026-11-10** as decided in §149.

**The server** (`app/ai_access/`, named so because `python app/main.py` puts `app/` on the import path, where a package called `mcp` would hide the real one):
- `server.py` — `AiAccessServer`: the official `mcp` package 2.3.0 (`MCPServer`, Streamable HTTP, stateless, JSON answers), served by uvicorn on a thread of its own from a socket Dendrite binds itself on 127.0.0.1 (a port in use is found at once: "port 47321 is in use by another program"). An ASGI guard before the MCP app refuses a missing or wrong key with 401 ("Dendrite: wrong or missing key …"); the package's transport security refuses any Origin header with 403 (allowed origins: none) and Host headers other than 127.0.0.1 / localhost. Settings in the preferences section `AIAccess` (per computer): `enabled` (default on), `port` (47321), `key` (`secrets.token_urlsafe(32)`, made on first use; New Key… makes another). `claude_command()` = `claude mcp add --transport http --scope user dendrite http://127.0.0.1:<port>/mcp --header "Authorization: Bearer <key>"`. Server instructions tell the AI the UI's words (item / instance / component, logical vs harness sheets, nets by name, wire IDs per harness, "X1:2").
- `gui_call.py` — `GuiCaller`: a queued signal hands each call to the Qt GUI thread; the server's thread waits on a `concurrent.futures.Future` (60 s, then "Dendrite did not answer in time (a dialog may be open there)."). A `ToolRefusal` goes back as the tool's error text; any other exception as "Dendrite could not answer: …" (logged), the session goes on.
- `tools.py` — the read tools, plain functions on the GUI thread: `get_project`, `get_view`, `list_items`, `get_item`, `list_nets`, `get_net`, `wire_list`, `harness_segments`, `bom`, `manufacturing`, `run_drc`, `search_library`, `get_component` (and `show`, in the window). They wrap the existing queries (`report_queries`, `manufacturing_queries`, `net_editing.pin_nets`, `run_basic_drc`, `device_parts`, `matings`); lists are paged (`offset` / `limit`, default 200, `next_offset`); a sheet is found by name or number, a harness / item / net / component by name ignoring case, and a miss names what there is ('No harness "Nope". Harnesses: "Body".'). Wire numbering that a read triggers runs in `undo.background()`. All tools carry the read-only hint.
- Every request is logged (time, tool, what it asked, a refusal) — the last 50, in the Connect window.

**The window:**
- **Tools → Connect Claude Code…** (`dialogs/ai_access_dialog.py`, not modal, so it can stay open and `show` is not refused because of it): the command with Copy Command, the tick "Let Claude Code read the open project (on this computer)", the port, New Key…, the state line, Recent requests, and the line about Anthropic.
- **Status bar:** "AI access on" while the server runs, "Claude Code connected" for 10 minutes after a request, "AI access: off" with the reason when it could not start; hidden when switched off.
- `MainWindow.start_ai_access()` is called by `app/main.py` only — tests and scripts that build a window start no server. The server stops when the window closes.
- **`MainWindow.ai_show(names)`**: designations (exact, then ignoring case), wire IDs, "Net <name>" or a bare net name; refused while `SheetScene.busy()` (a mouse button down, a move session, a dragged leg or loose end, the knife, a selection box, a wire with its first point placed) or while a modal dialog is open. Selects through `_show_on_logical_sheet` (the Project Navigator's show), then zooms to the selection but not closer than a 160 × 100 mm view. Answer: `sheet`, `shown`, `not_drawn`, `also_on` (other sheets per name), `not_found`; status bar "Shown for Claude Code: X16."

**Found while building — reading marked the project as edited:** `undo.background()` writes the history's own step counter (`undo_state`), and `ProjectModel.is_dirty` compared `total_changes`, so any upkeep — an AI read, also opening another sheet — could put "— Edited" in the title with nothing changed. Now the history's own writes go through `UndoHistory._own`, counted in `own_changes`, and `ProjectModel._changes()` leaves them out.

**Checked with Claude Code itself** (2.1.322, `claude -p --strict-mcp-config --mcp-config <file>` on a copy of Phase145Demo, without touching the user's Claude Code setup): it connected with the key, called `get_project`, `get_item`, `show`, answered "Phase 9 Lead Fitting Demo, 19 sheets … A10 is PUMP-CTRL, device assembly PUMP-KIT … X16 selected, Dendrite switched to Devices 8c-3", and Dendrite had switched from Power & Signals and selected X16.

**Dependencies:** `requirements.txt` pins `mcp==2.3.0` and what it needs (starlette, uvicorn, pydantic, httpx2, anyio, sse-starlette, jsonschema, PyJWT, cryptography …); `typing_extensions` 4.16.0.

**Tests:** new `tests/test_ai_access.py` (11): project, view, items and paging; nets, Wire List, BOMs, manufacturing, DRC; library (device, device assembly, Mates with); refusals with reasons, no project; reading is no undo step and leaves the project unsaved-changes-free; `show` switches sheets, selects, is no edit, nets, nothing found; refused while busy; fitted leads seen by the AI; the server through the package's own client (14 tools, a refusal as an error, `show`, the log, the status bar) and raw requests (no key / wrong key 401, a web page's Origin 403, also a localhost one); switched off and a taken port; the Connect window (switch, new key). 658 pass; Ruff and Pyright clean.

**Demo:** `Phase 10/testProject/Phase10aDemo.dhelms` (project "Phase 10a AI Access Demo"), made by `scripts/add_phase10a_demo.py` from Phase 9's Phase145Demo (unchanged) with only the name changed — a known project to check Claude Code's answers against (19 sheets; A10 PUMP-CTRL as PUMP-KIT; X16 on Devices 8c-3; CAN_H on HV_01 and Mating 8c-2). The script refuses to overwrite an existing demo.

**Hand test list:** `Test Lists/Phase 10a AI Access - Hand Test List.md` (C1–C4, Q1–Q8, S1–S3, N1–N2, O1–O3), on Phase10aDemo.

**Next:** 10b (write tools from the operations, change sets) when the user says so; a stdio companion for other AI clients and reading closed files stay for later (§149).

---

## 151. Hand Test 10a: Show on a Harness Sheet; Open Project in New Window (Built)

**The hand test (2026-11-11)** of `Test Lists/Phase 10a AI Access - Hand Test List.md`: C1–C4, Q1–Q8, S1–S3, N1–N2, O1–O2 passed; O3 not done. Notes:
- **S1:** asked to show an item on its harness sheet, Claude Code said `show` always opens the item's main (logical) sheet. True: §150's `show` used only placements on logical sheets.
- **O1:** after Dendrite was switched off and on (or restarted), Claude Code reconnected only after `/mcp`. That is Claude Code's behaviour — a server it found unreachable is marked failed and not retried by itself; Dendrite's server is stateless and needs nothing. Explained; the user did not want a hint in the Connect window ("I understand how it works now").
- **O3:** a second Dendrite could not be started — the first one holds the terminal it was started from. Led to the request below.

**The user:** "Yes do S1 now" (both proposals: a sheet named by the AI, and the sheet the user is on preferred), and: "add in the File menu … Open Project in New Window? So I can open another project in a new window from an already opened project."

**Built:**
- **`show(names, sheet="")`** (`MainWindow.ai_show`): `sheet` is a sheet's name or number, or "harness" / "harness sheet" — the harness sheet of their harness (of several, the first one they are drawn on). A harness sheet shows as the Project Navigator does (`_show_on_harness_sheet`): a connector's node, a wire's segments, an unrouted wire's connectors. Without `sheet`: the sheet the user is on when they are drawn there — a harness sheet too — else their logical sheet, as before. "Drawn on" now counts harness nodes and, for a wire, its harness sheet when it is routed there or its connectors are (the Navigator's `_drawn_on_harness_sheet`). Zooming works on harness sheets too. Refusals: "No harness sheet to show them on: they are in no harness." / "… their harness has no harness sheet." / 'No sheet "Nope". Sheets: …'. The tool's description tells the AI about `sheet`.
- **File → Open Project in New Window…** (Ctrl+Shift+O): the chosen project opens in a new Dendrite program of its own (`QProcess.startDetached(sys.executable, [app/main.py, "--new-window", path])`), because the program holds one project at a time — one working copy, one database connection, one undo history (`db`, `project`, `undo` are the program's). Each window has its own Save, Undo and "— Edited"; closing one leaves the other. The project open in this window is refused ("… is open in this window already."). `app/main.py` takes a project file on the command line (`project_from_args`) and opens it instead of the start window (`MainWindow.open_at_start`); with `--new-window` the window is set off by 40 px from the saved position. A second Dendrite finds the AI port taken, so its AI access is off (§150) and Claude Code keeps reading the first.
- Not guarded (as before with two programs): the same file opened in two Dendrites through the other one's Open — the last Save wins. A file lock comes with Phase 12 (multi-user).

**Tests:** `tests/test_ai_access.py` + 2 (13): show on the harness sheet (node selected, also_on), staying on the harness sheet the user is on, a sheet by name, refusals; Open Project in New Window (the command it starts, the window keeps its project, the same project refused, command-line parsing, the menu entry and shortcut). Checked for real: a Dendrite started with a project opened a second one through `open_in_new_window`; the second opened its project (its recent list) and the first kept its project and its AI access. 660 pass; Ruff and Pyright clean.

**Hand test list:** the same list, new S4–S7 (harness sheet, staying there, a wire's segments, a named sheet) and W1–W3; O3 now starts the second Dendrite through W1.

---

## 152. Phase 10b — Claude Code Changes the Project (Decided and Built)

**The user (2026-11-11):** "Start 10b", then, after six questions were explained: "All as proposed and build."

### Decided
1. **What Claude Code may change in 10b — what exists already:** items (designation, location note, harness or vehicle section under the Move to Harness rules, delete); wires (wire type, wire ID, expected current, terminals, harness, loom, a jumper's length, delete); nets (rename, join, Separate from Net); segment lengths on harness sheets; harnesses and vehicle sections (create, rename). Placing new items and drawing wires stay for 10c ("where new things go"), library components from datasheets for 10d.
2. **Applied at once, reviewed afterwards.** A change shows on the canvas immediately; the **Claude Code Changes** panel lists each change set (added, changed, removed); it is kept by carrying on, or undone as one step. Undo goes back in order: a change set is undone on its own only while it is the latest step — an older one with everything after it ("Undo Back to Here…", which lists what else goes). Claude Code's own permission prompt before a tool comes on top.
3. **One tool call = one change set:** one tool `edit(title, changes)`, the changes applied in order, **all or nothing** — a refused change takes back the ones before it, and the answer says which change and why. (Not: grouping by time; not one tool per kind of change.)
4. **Where the window would ask, the refusal says how to say yes:** "CAN_L is the name of another net …: renaming joins CAN_H to it. Ask the user; send join: true to connect them." Claude Code asks in the chat and sends the change again. No dialog during a request (§143).
5. **Never:** saving, opening or closing projects, deleting sheets, library changes. Refused while the user is busy on the canvas or has a dialog open (as `show`). Deleting items and wires is allowed — red in the panel, undone like the rest. A second switch, **"Let Claude Code change the project"**, on by default.
6. **After each change set** the answer has the rule check's new findings and the totals, not every old warning again; the panel shows the new findings too.

The rest of 9a goes with it: every change goes through the function the window uses for that edit; checks that lived in the window move into shared functions, so the window and Claude Code follow one rule.

### Built
- **`app/database/operations.py`** — the operations, Qt-free: `rename_item`, `set_item`, `assign_items`, `delete_item`, `set_wire`, `delete_wire`, `rename_net`, `join_nets`, `separate_from_net`, `set_segment_length`, `create_harness`, `rename_harness`, `create_vehicle_section`, `rename_vehicle_section`. Each finds things by the names the user sees (items by designation, wires by wire ID or "Body/W012" when two harnesses use the ID — the refusal lists the choices, nets / harnesses / sections / components by name ignoring case), checks, calls the window's own functions (`update_instance`, `harness_moves.check_move` / `apply_move`, `apply_wire_properties` with the Strict-enforcement preview, `set_wire_harness`, `set_wire_loom`, `set_jumper_length`, `set_wire_name`, `rename_net` / `NetNameTaken`, `join_nets`, `set_segment_length`, `rename_harness` …) and returns `Change(kind, text)` lines ("Renamed X16 → X26"). `OperationRefused` carries the reason. `apply(change)` checks the operation and its parameters ("rename_item(item, new_designation): missing new_designation"). A part (A10-X1) is refused with its owner ("… part of A10: delete A10 instead"); a device's pre-wired lead as before (`LOCKED_WIRE_TEXT`).
- **Moved out of the window (9a):** `operations.check_designation` — not empty, no spaces, not another item's (ignoring case), not a part — now also used by the **Properties panel**, which until now stored any designation, even a duplicate; `net_editing.separate_from_net(connection_id)` — the rule of right-click → Separate from Net, which the window now calls. Harness and section names are checked for duplicates (`check_new_name`).
- **`UndoHistory.discard_pending()`** — takes back the step in progress without an undo step or redo (a refused change set); if the project was saved before, it is marked saved again.
- **`MainWindow.ai_edit(title, changes)`** — closes the user's step, runs the changes inside `undo.step("Claude Code #n: <title>")` (detail: the first change "+n"), on a refusal discards and answers "Change 2 (rename_item) refused: X6 is the designation of another item. Nothing was changed.", else redraws everything (`_redraw_from_project`), runs the rule check on every sheet and answers `changes`, `drc` (`errors`, `warnings`, `new_findings`, `reworded_findings`) and how to undo. **New findings:** more findings of a rule on a sheet than before; a finding that only reads differently (a list of names with a renamed item in it) is counted as reworded, not listed.
- **The Claude Code Changes panel** (`panels/ai_changes_panel.py`), a tab beside History, shown with the first change set (Edit → Show Claude Code Changes Panel): the change sets, latest on top — title, time, kept / "undone — Edit → Redo brings it back" / no longer in the history (from the undo names) — with their lines (added green, removed red) and new findings (amber); **Undo** on the latest, **Undo Back to Here…** on an older one (asks, listing the later steps). Emptied when a project is opened or closed.
- **Server:** the tool `edit` (destructive hint; its description lists every operation's signature and first doc line, from `operations`), the setting `write_enabled` (preferences `AIAccess`, default on) with the second tick in the Connect window; refused when off: "Changing the project is switched off in Dendrite (Tools → Connect Claude Code…)." The server instructions say that edit never saves and to ask the user before join / confirm.
- **Checked with Claude Code itself** (`claude -p`, a temporary `--mcp-config`, a copy of the demo): asked to rename X16 to X26 and set W134's current to 4 A in one change set, it called `edit` once; Dendrite showed "Claude Code #1: Spare plug and current — Renamed X16 → X26 +1" in the History and both lines in the panel; Claude Code reported "nothing new" in the rule check (one finding reworded, totals 2 errors / 98 warnings) and how to undo.

**Demo:** `Phase 10/testProject/Phase10bDemo.dhelms` ("Phase 10b AI Editing Demo"), by `scripts/add_phase10b_demo.py` from Phase145Demo (unchanged), so the 10a test file stays as the tester left it.

**Tests:** new `tests/test_ai_edit.py` (10): a change set of six changes is one undo step (texts, panel, undone together); all or nothing (the first change taken back, no step, the saved state kept) and bad operations / parameters; join and confirm as parameters; wires (type, current, ID, harness none / automatic, a non-jumper's length refused, delete); parts refused, a device renamed with its parts, delete and undo; segment lengths and Separate from Net's refusal; new versus reworded findings; busy, and the Properties panel's duplicate check; Undo Back to Here; `edit` through the server (listed, its description, destructive hint) and the switch. `test_ai_access` now expects 15 tools. 670 pass; Ruff and Pyright clean.

**Hand test list:** `Test Lists/Phase 10b AI Editing - Hand Test List.md` (K1–K8, Q1–Q2, R1–R4, U1–U4).

**Also fixed (the user's OK):** four delete confirmations still said "This cannot be undone." — Delete Items (Device Tree), Delete Sheet, Delete Component, Delete Terminal Group — although undo covers them since §147; they now say "Edit → Undo brings it back." ("them" for several items).

**Next:** 10c — placing what Claude Code creates (the A / B / C choice of §143) — when the user says so.

---

## 153. Phase 10c — Where Claude Code's New Items Go (Decided)

*Discussion — no code changes.*

**The user (2026-11-11):** "Start 10c", then, after five questions were explained: "All as proposed." Not built yet. The deciding fact: in Dendrite a wire is drawn between pins on a sheet, so an item that is not placed cannot be connected.

1. **Placed automatically, next to what it connects to (§143's option B).** Claude Code's new item goes into free space near the items it will be wired to, on the grid, never on top of anything, and its wires are drawn in the same change set. The layout is rough; the user tidies it by dragging; the change set is reviewed and undone as one step (§152). Not chosen: A — an unplaced list in the Device Tree, the user places each item (two rounds per item: created, placed by the user, then wired); C — B on sheets Claude Code creates, A on the user's arranged sheets (A's two rounds exactly where items are added to an existing schematic).
2. **What Claude Code may create in 10c:** items from the library (connectors, devices, splices, device and cable assemblies), with a vehicle section or harness and a designation (4); wires between two pins on the same logical sheet, routed automatically (3); connections across sheets as a pair of sheet ports with a matching name, one on each sheet; new logical sheets. **Later:** drawing on harness sheets (connector nodes, breakouts, segments — physical layout with placement questions of its own; segment lengths can be typed since 10b); library components (10d).
3. **No clean path for a wire: refused.** The automatic route tries a few right-angle paths that avoid item boxes and other wires, under the overlap rule hand-drawn wires follow (`utils/wire_rules.py`). If none works, the change is refused with the reason ("no path from X80:1 to A10:3 without crossing over W134 — move X80 or connect through sheet ports"), and the change set is not made (all or nothing). Not chosen: drawing it anyway, flagged WIRE_OVERLAP.
4. **Designations:** Claude Code may give one — checked as any (`operations.check_designation`: not empty, no spaces, not another item's) — else the next free one is taken, as when placing by hand (`auto_designate`: X80, X81 …).
5. **Finding what was added:** double-click a line in the Claude Code Changes panel ("Placed X80 (DT04-2P) on Devices 8c-3") and Dendrite shows it — the same show as Claude Code's (§151). Not chosen: a mark on the canvas (a dashed outline until moved), which would need something stored in the project file.

**Built 2026-11-11** (the user: "Build 10c"): §154.

---

## 154. Phase 10c — Claude Code Places Items and Draws Wires (Built)

**Built 2026-11-11** as decided in §153.

**`app/windows/ai_drawing.py`** — the drawing operations, which need a sheet's drawing (item sizes, pin positions, wires), so they take the window and open the sheet they work on; the window's own paths do the work, so the place tool's and the wire tool's rules hold:
- **`place_item(component, sheet, designation?, near?, harness?, vehicle_section?)`** — connectors, devices, splices, busbars, device and cable assemblies; logical sheets only ("… is a harness sheet: … drawing on harness sheets comes later"). The designation is checked (`check_designation`) or the next free one (`auto_designate`). The item is placed **off the page first** through `MainWindow._put_on_sheet` (split out of the place tool's `_on_component_placed`, which keeps the dialog) — so a device's parts and cables are made and laid out as by hand — then its footprint (instances and owned wires) is measured and everything is **moved into free space**: the nearest spot right of the `near` items (left only when the right is full), else from the top left; on a 5 mm grid, a 3 mm clearance, inside the frame's drawing area, not over the sheet label; never over items, wire legs, net labels, sheet ports or junctions. No room → "No free space on S for X17 (DT04-2P, 36 × 23 mm) — make room, or place it on another sheet."
- **`connect(from_pin, to_pin)`** — "X80:1" to "A10:3", both on one logical sheet (else: "… are not on one sheet — use connect_across_sheets"); connected already → nothing. The route: out of each pin by a 5 mm stub — a device box's pin out of its side (`box_exits`), a connector's out of its wire side (in its own coordinates, turned with it), a splice's toward the other end — then an L, a Z through a middle line, or an L / Z after a longer stub (past a cable bundle beside the pin, round a box). A candidate is dropped if it doubles back on itself, crosses a drawn symbol (`_obstacle`: a connector's spine and stubs, a box, a splice dot — not label bands), or crosses its own items' bodies (the items connected and the devices they are part of, stubs included). Of the rest the best reads: length, bends, crossings (8), item labels (15), running on top of or close beside another wire (10 + 3 per mm). It must pass the wire tool's own check (`wire_links.new_wire_refusal`: no wire on top of another against the rule, §146's part connectors) and is drawn through `MainWindow._on_wire_drawn`. No clean path → "No clean path from X80:2 to A10:4 on Devices 8c-3 (Not drawn there: it would lie on top of W147 …). Move an item to make room, or connect through sheet ports."
- **`connect_across_sheets(from_pin, to_pin, port_name?)`** — a pair of sheet ports with one name (given, or "A10.3-X1.2"; not one in use, no ":"), each placed in free space near its pin (out of the wire side first, then around it) with a wire from the pin; the matching ports join the nets (§118).
- **`create_sheet(name, page_size?)`** — a new logical sheet, landscape, added to the Sheets list.
- **`$n`** — the item placed by change n of the same change set ("$1:2" is its pin 2; `resolve_placed`): Claude Code cannot know the next free designation before the set runs — in the check with Claude Code it wrote "$1" by itself, which was then refused; now it works.

**The window:** `MainWindow.ai_edit` applies each change through `ai_drawing.apply` (drawing here, the rest in `operations`) and keeps what `place_item` placed for `$n`. `operations.Change` has `show` — the names its line shows: **double-click a line in the Claude Code Changes panel** and Dendrite shows it (`ai_show`). The `edit` tool lists the drawing operations with the others and explains `near` and `$n`.

**Checked by hand on copies of the demo** (rendered sheets): connectors placed beside A10 and A11 and wired to their pins round the boxes and cables; a PUMP-KIT with its parts in free space; a new sheet with two connectors wired straight; sheet ports beside the pins showing each other's zones. Fixed on the way: a connector's wire side was taken from its label band (a wire left "downwards"); a built-in connector counted as an obstacle at its own device's pins; a route could go out and straight back through its own item (the stub was lost when two collinear legs were merged); the first routes ran inside a cable's bundle or through labels (now weighed).
**Checked with Claude Code itself** (`claude -p`, a temporary `--mcp-config`, a copy of the demo): "add a DT04-2P beside A10 and wire its pins 1 and 2 to A10's pins 3 and 4, then show it" — one change set "Claude Code #1: Spare plug for A10 — Placed X100 … +2" with both wires, X100 shown selected; asked again for A11 it used "$1" by itself.

**Demo:** `Phase 10/testProject/Phase10cDemo.dhelms` ("Phase 10c AI Drawing Demo"), by `scripts/add_phase10c_demo.py` from Phase145Demo (unchanged).

**Tests:** new `tests/test_ai_drawing.py` (10): placed beside what it connects to, never on top, inside the frame, undone; designations (given, duplicate refused), a library entry that cannot be placed, a harness sheet, an item not on the sheet; a device assembly with its parts and a cable assembly; connect (the wire, nothing when connected already, pin syntax, a pin that does not exist); no clean path refused (nothing drawn); across sheets (two ports, one net; refusals for one sheet / not one sheet; a duplicate sheet name); no free space refused (nothing kept); double-click in the panel shows it; the edit tool lists the drawing operations; `$n` (and refusals for a change ahead or one that placed nothing). 680 pass; Ruff and Pyright clean.

**Hand test list:** `Test Lists/Phase 10c AI Drawing - Hand Test List.md` (P1–P5, W1–W3, S1–S2, U1–U2).

**Next:** 10d — library components from datasheets — when the user says so; drawing on harness sheets later (§153).

---

## 155. Phase 10d — Claude Code Adds to the Library from Datasheets (Decided and Built)

**The user (2026-11-11):** "Start 10d", then "All as proposed except 6. Expand on 6." After 6 was explained, the user proposed its answer: "a second tick but it only lets Claude Code add new components into the library, then … a sub-tick that lets Claude Code change already existing components" — accepted, then "record and build 10d".

### Decided
1. **Claude Code reads the datasheet** (a PDF, an image or a web page — it can already), Dendrite checks and stores what it sends, as a change set (§152). Dendrite does not read PDFs. **A datasheet link** on the component — a file path or web address, shown as a link in the Database Editor; the PDF is not copied into the project.
2. **What Claude Code may create:** connectors (pins with number, name, gender, pin type, terminal group; part number, manufacturer, description), terminals, wires, cables, accessories and splices with their Database Editor fields, terminal groups (terminals by mm² range, seals by wire diameter, cavity plug), Mates with (both ways), devices with their pins. **Later:** a device's built-in connectors and attached cables, device and cable assemblies (set up in the Parts dialog, they need their parts first), busbars. Symbols are not needed (drawn from the pins; drawn symbols with Phase 11).
3. **Existing components may be changed under the Database Editor's rules** — a pin with wires is not removed, a component in use is not deleted, names and internal part numbers stay unique — reviewed and undone like the rest (subject to 6).
4. **What the datasheet does not say is left empty and said:** Claude Code never invents a value or a part number; the change's line lists it ("not in the datasheet: terminal group").
5. **Names** follow §36 (a connector, terminal or wire by its part number, a device by its function); Dendrite refuses only a taken name, and a component that exists is changed, not created again. **Internal part numbers** (§140) only when the user gives one.
6. **Two switches for the library** (the user's design; Tools → Connect Claude Code…): **"Let Claude Code add new components to the library"** (on by default) and, under it, **"…and change components that are already there"** (off by default; greyed while adding is off). Adding covers new components and terminal groups — also a new connector mating with one already there, or a new group using terminals already there; what the same change set made stays "new" for the rest of it. Everything that existed before the change set needs the second tick — changing, deleting, relinking; refused otherwise ("DT04-2P exists already, and changing existing components is switched off … Tell the user what you would change."). The reason it is separate: a drawing change stays where it is, a library change reaches every item made from the component (terminals worked out again for every DT04-2P, a renamed pin on every sheet, Mates with changing mated nets); so **the line of a change to a component in use says how far it reaches** ("— used by 12 items (W20-X1, X10, …)"). Not chosen: one switch for drawing and library; a question per change to a component in use (D) — a standing setting is simpler, and maps onto Phase 12's permissions.

### Built
- **`app/database/library_operations.py`** (Qt-free): `create_component(type, name, part_number?, manufacturer?, description?, datasheet?, internal_part_number?, attributes?, pins?, not_given?)` — the type by its Database Editor label or key ("connector", "Connector (HV)", "ring terminal", "corrugated sleeve", "multi-core cable" …; assemblies, busbars and cores refused with the list of types); attributes checked against the type's fields (as on its page; cable and accessory fields from `models/cable.py` / `models/accessory.py`, HV connector fields from `hv_assembly.HV_FIELDS`; an unknown field is refused with the field list; kinds number / text / yes-no / choice; cable conductors as a list); pins checked (no duplicates, gender and pin type from the Pin Table's lists, a terminal group by name); a connector without pins gets `num_cavities` numbered ones, a connector's gender goes onto its pins; a taken name, part number (same type) or internal part number refused. `set_component`, `set_pins` (by number; added pins; `remove_others` never removes a pin with wires), `delete_component` (`component_queries.delete_refusal`), `create_terminal_group` (optionally on `connectors`' pins), `set_terminal_group` (lists replace), `assign_terminal_group` (all pins or listed), `add_mate` / `remove_mate` (`matings.add_mate`'s checks). `reach()` for the line. Registered in `operations.OPERATIONS`.
- **`app/database/op_base.py`** — `OperationRefused`, `Change`, and `LibraryPolicy` / `LIBRARY` (what this change set may do, what it created), shared by `operations` and `library_operations` (either can be imported first). `MainWindow.ai_edit(…, library_add, library_change)` starts and ends the policy around each change set.
- **Moved out of the window (9a):** `component_queries.delete_refusal` (was in the Database Editor's browser panel) — now also refuses a component **items are made from** ("12 items are made from it (…) — delete or change those first"), which until now was not checked before deleting.
- **Datasheet link:** `attributes["datasheet"]`; the component dialog's General tab has "Datasheet:" (kept beside the type's own attributes on Save); the Database Editor's page shows it as a link that opens the file or address; `get_component` returns it.
- **Server:** settings `library_add_enabled` (default on) / `library_change_enabled` (default off, and only with adding); the two ticks in the Connect window (the second indented, greyed without the first); the `edit` tool's description lists the library operations with the rules (never invent; `not_given`; datasheet link; §36 names; internal P/N only from the user; change, don't recreate).
- **Checked with Claude Code itself** (`claude -p`, a temporary `--mcp-config`, a copy of the demo, a made-up datasheet file with no contact information): it read the file, searched the library first, and made one change set — "New connector TST-4P, 4 pins, Testco — not in the datasheet: terminal group (contacts and seals in separate contact catalogue)", the same for TST-4S, "Mates with: TST-4P ↔ TST-4S" — and stored the file as the datasheet link.

**A consequence to know:** a component Claude Code added in an earlier change set counts as existing; putting a terminal group on it later needs the second tick (hand test L5) — asked in one request, it is all new (L6).

**Demo:** `Phase 10/testProject/Phase10dDemo.dhelms` ("Phase 10d AI Library Demo", by `scripts/add_phase10d_demo.py` from Phase145Demo, unchanged) and `Phase 10/testProject/TST-datasheet.md` (a made-up two-connector datasheet, marked as test data).

**Tests:** new `tests/test_ai_library.py` (8): a connector family from a datasheet (two connectors, Mates with, a terminal group with seals and cavity plug on both; the datasheet link, genders, groups; undone as one step); other types (wire, cable with conductors, ring terminal, sleeve, device with pins) and the checks (unknown field, type not offered, taken name / part number, choices, duplicate pin, a mate with a device); adding and changing separately (changing refused by default; what the set made changes freely; a new connector mating an old one adds; adding off); the reach on a change to a component in use, deleting it refused, a pin with wires not removed; the shared delete check; the switches in the Connect window; the datasheet link in the Database Editor; the edit tool's description. 688 pass; Ruff and Pyright clean.

**Hand test list:** `Test Lists/Phase 10d AI Library - Hand Test List.md` (S1, L1–L6, C1–C5, D1–D2).

**Phase 10 complete** (§149–§155). Later, as decided: a stdio companion for other AI clients, reading closed files, drawing on harness sheets, device parts and assemblies from datasheets.

## 156. Phase 11 — Title Block, Revisions, PDF, DXF (Decided)

**The user (2026-11-12):** "2. B with 11d would be good, every company has its own frame. A sets a default one which is great. Also in general, every sheet size must be in landscape mode … 5. Is it possible to include in the PDF export the functionality of jumping from sheet to sheet with sheet ports? All else as proposed." Builds on §23 (title block, revisions, PDF, DXF) and §125 C (symbol editor). Nothing built yet.

1. **Five steps,** each built, tested and committed before the next: **11a** frame and title block → **11b** revisions → **11c** PDF and printing → **11d** DXF export (and the company frame) → **11e** symbol editor and multi-part symbols (glossary D10; decided in detail when it starts). *(Changed 2026-11-15, §163: 11e is built before 11d; multi-part symbols dropped.)*
2. **Title block.** **11a: one standard title block** as the default — bottom right, inside the frame with its zones (§120), laid out along ISO 7200: logo, company, project name and number, customer, vehicle type, sheet title, sheet number and count ("3 / 19"), revision, scale ("1:1" / "not to scale"), dates, drawn by / checked by / approved by, the standard. It sizes itself to the page, A4 to harness tables. "No frame" stays a sheet option for draft work. **11d: a company's own frame from a DXF file** with placeholders such as `{PROJECT_NAME}` that Dendrite fills (every company has its own frame). No layout editor for the title block.
3. **Every new sheet is landscape** (the user; new rule). The standard sizes are offered as landscape (A4 = 297 × 210 …), in the New Sheet dialog as in Claude Code's `create_sheet` (§153, already landscape). Until now a sheet made by hand from a standard size was portrait (A4 = 210 × 297). **Existing portrait sheets stay as they are** (the user: "Leave existing sheets as they are and the rule is for new sheets"). **A sheet can only be turned while it is empty** (the user: "you can not rotate a sheet if it has any kind of item placed on it") — so a portrait sheet's content first moves to another sheet (moving items between sheets: asked for by the user the same day, to be decided as its own step; §9 has the principle). **A custom size typed taller than wide is swapped** (800 × 300 for a typed 300 × 800), and the dialog says so ("Sheets are landscape: created as 800 × 300 mm"); not refused. **Make Landscape** (sheet properties) works only on an empty sheet, else "Sheet 3 has 14 items — move them to another sheet first" (§157).
4. **Drawn by:** a name per computer under Preferences, filled in for sheets the user creates or changes; checked by and approved by are typed. (User accounts: Phase 12.)
5. **Revisions:** **each sheet** carries its own revision. **Release Revision…** (one sheet, or all changed sheets) records revision, date, name and change description in the sheet's revision table; the next edit marks the sheet "changed since B". **Locking after release is a setting, off by default.** Letters by default (A, B, C …; I, O, Q, S, X, Z skipped as in ASME Y14.35), numbers as a project setting. On release the sheet's PDF is written to the project's Exports folder as the record — from 11c; in 11b the release is only recorded.
6. **PDF from the drawing itself:** Qt renders the scene into a vector PDF (no grid, selection, minimap); text stays text; printing uses the same code. The drawing package is cover page, sheet index, the sheets, then the report sheets (BOMs, Wire List) joined on with **`pypdf`** (new package).
7. **Links in the PDF** (the user's question — yes): **a sheet port is clickable and jumps to its partner port** on the other sheet's page, shown where the partner is. Also: the sheet index lines jump to their sheets, and the PDF has bookmarks (one per sheet and report) for the reader's side panel. Made by `pypdf` after rendering, from the ports' positions. Only in a package that contains both sheets; a single-sheet PDF and tiled 1:1 output have no port links. A port with no partner is not a link.
8. **DXF export as §23:** layers SYMBOLS, WIRES, NET_LABELS … (logical) and SEGMENTS, CONNECTORS, SPLICES … (harness); logical sheets in mm, not to scale; harness sheets 1:1; DXF R2018; `ezdxf` (installed). Export only — no import of sheets.
9. **Claude Code** may fill title block fields (as operations, in change sets). It may not release revisions and writes no files.

## 157. Moving Items Between Sheets (Decided)

*Discussion — no code changes.*

**The user (2026-11-12):** "…the option to move items from one sheet to another sheet, usually this works by selecting whatever you want to move and then drag it to a new sheet that is already created and that sheet opens or switches to it if it is already open and then you drop the components there. If a collision is detected upon the drop then the items stay in their original place on the original sheet." After the write-up: "All as recommended. Including 5. with the proposed addition." A step of its own **before 11a** (as §145/§148 stood between Phases 9 and 10); it is also what empties a portrait sheet so it can be turned (§156 point 3). §9 has the principle; until now there was no move, and no copy / paste, between sheets.

1. **Logical sheet to logical sheet only.** Onto or off a harness sheet is refused with the reason in the status bar (a harness sheet shows one harness; moving items to another harness keeps its commands, §134).
2. **What moves:** everything selectable on a logical sheet — connectors, devices, splices, busbars, wires, junctions, net labels, sheet ports, cable markers. **Units come along whole,** and the status bar says so ("X12 moved with its mated connector X13"): a mated pair (§137); a device with its built-in connectors, attached cables and flying leads (§141, §148); a net label or junction with its wire. Not chosen: refusing until the whole unit is selected.
3. **A wire with one end moving and one staying is bridged by a pair of sheet ports** (10c's code). Its path on the old sheet stays as drawn and ends in a port where the moved pin was; on the new sheet a short stub runs from the pin to the matching port. Net, wire ID, wire type, Wire List and BOM are unchanged (a wire through matching ports is one physical wire, §102). The drop says how many ("20 sheet port pairs added"). A wire with both ends in the selection moves as drawn. A port moved onto its partner's sheet stays a port, connected as before (no automatic wire). Not chosen: B — refusing unless the selection takes the wires' other ends along (makes splitting a full sheet impossible); C — deleting crossing wires.
4. **Two ways, one mechanism.** **Drag:** the selection onto the target sheet's tab or its row in the Sheet tree; after a short pause the sheet comes to the front (opens if closed); on the canvas the items follow the cursor as outlines; drop. In split view straight from pane to pane. Esc cancels, everything stays. **Command:** right-click → **Move to Sheet ▸** (the logical sheets); the sheet opens with the outlines on the cursor, one click places them. Not now: cut and paste (it brings copy / paste — new items, new designations).
5. **The drop:** the arrangement is kept (relative positions, on the grid). **A collision cancels the move** (the user's rule): everything stays on the original sheet, the status bar gives the reason ("Not moved: K1 would lie on A10"). A collision is: an item's box on another item's box; anything outside the sheet's frame; a moved wire on a wire already there against the overlap rule (§96). **The outlines are red while over a collision** (accepted addition).
6. **Untouched** (§9): designation, harness, vehicle section, nets, wire IDs, the Device Tree row, the node on a harness sheet. Port zone references ("3.F8") update by themselves.
7. **One undo step** for the whole move with its port pairs, restoring both sheets. **An operation from the start:** `move_to_sheet(items, sheet, near?)` — Claude Code moves items in a change set; placed in free space as in 10c, refused if there is no room.

## 158. Moving Items Between Sheets (Built)

**The user (2026-11-12):** "Build 157." Built as decided in §157; what the decisions left open is said here.

- **`app/database/sheet_moves.py`** (Qt-free): `plan_move(sheet, placement / segment / label / port / junction ids)` → `SheetMovePlan` (what goes along, the bridges, notes, what stays and why); `target_refusal(plan, sheet)`; `apply_move(plan, sheet, dx, dy)`.
  - **Units:** an item with the device it is part of and that device's other parts (also a cable assembly's two ends — their conductors are pre-wired and are never cut), and mated partners, repeated until nothing more joins. The status bar says who came along.
  - **Which wires move whole:** a wire may move when no end is on a pin of an item that stays and each end on a junction has another such wire through that junction; of those, the ones reached from a *pulled* wire — selected (directly, or by a selected label / port / junction on it), pre-wired to a moving device, or with an end on a moving pin — through shared junctions. So a wire from a moving pin to a loose end or to a sheet port moves whole with its port; a branch on a moving wire with a loose far end goes along; a selected wire held by items that stay, stays ("W012 stays: it is connected to X5 and X6").
  - **Bridges:** a wire that stays, with one end on a moving pin or on a junction that moves. Port on the old sheet at the wire's end (its path untouched), turned the way the wire arrives; on the new sheet a 10 mm stub from the pin, the way the wire left it, to the matching port. Port name = item.pin ("K1.86"; the wire's ID at a junction; "-2" … when taken); both ports carry the wire's net. The stub is a second `wire_connection` of the same physical wire (`wires.py`: one wire ID, type, harness), and takes over that end's pin and terminal (a manual terminal choice stays). **The part with the wire's From pin keeps the wire's own record,** the other gets a copy — so From and To do not swap in the Wire List. A cable conductor's stub is a conductor of the same cable.
  - **Nets** belong to a sheet in the database: a moved wire's net is the net of the same name on the new sheet (made with the same origin if it is not there) — a name is one net on any sheet.
  - **Refused:** a harness sheet at either end; an item already drawn on the target; a junction joining a moving and a staying wire where neither ends ("move both, or delete the junction first"); a pre-wired conductor that would be cut.
  - Labels and ports on a moving wire, junctions with a moving wire through them and a cable's marker (all its wires on the sheet moving) go along. Mated pairs keep their stored pairing (`connector_matings.sheet_id`).
- **`app/windows/sheet_carry.py`:** `selection_plan(scene)`, `shapes_of` (item bodies, ports, wire lines, the new stubs and ports), `collision` (an item's body or a port on an item's body; anything outside the frame's drawing area; a moved wire leg more than 0.5 mm along a wire already there), `CarryOutline` (blue / red), `SheetCarry` (follows the cursor in grid steps; `drop`, `cancel`), `move_now` (one undo step "Move to Sheet — K1 from Power to Signals — 2 sheet port pairs added"; both sheets redrawn, so pin links and nets are derived as after any edit; the moved items selected), `sheet_under` (the tab, Sheet tree row or other area under the cursor).
  - **While carrying, the carry sees every mouse and key event of the program** (an application event filter): a drag's button is still down and its events go to the sheet the drag started on. A drag: release in the target's drawing drops, anywhere else cancels. The command: a left click in the drawing drops, a right click or a click elsewhere cancels; the middle button and the wheel still pan and zoom. Esc cancels (it arrives as the Select tool's shortcut first).
  - **A drag becomes a carry** (`MainWindow._watch_drag`, on the mouse moves of a dragging sheet): outside its own drawing, over a tab or a Sheet tree row for 450 ms, or over another area's drawing at once. The dragged items go back to where the drag began (`MoveSession.cancel`, the grab released first so nothing snaps on the way back) — nothing is stored for the drag itself.
  - **After a cancel the target sheet stays in front** (the red outline was there; the status bar says why).
- **Menus:** `SheetScene.move_to_sheet_menu` / `choose_move_to_sheet` → `move_to_sheet_requested`; "Move to Sheet ▸" in the right-click menus of items (a plain item now has a menu), wires, net labels and sheet ports; **Edit → Move Selection to Sheet ▸**. An item right-clicked while not selected becomes the selection.
- **Claude Code:** `move_to_sheet(items, sheet, near?)` in `ai_drawing.WINDOW_OPERATIONS` — items by designation, all on one logical sheet; placed in free space on the target (beside `near`, items on the target), checked with the same `collision`; refused without room. Its line in the Changes panel: "Moved A10, … from Devices 8c-3 to Moved Items — 6 sheet port pairs added. X60 goes along with its mated connector A10-X1. …". `ai_edit` is refused while the user is carrying.

**Checked on a copy of the demo** (moving X50, A10 with its unit, A1): the physical wires (ID, from, to, type, net, harness) are identical before and after; three undos restore everything. The rule check lists per sheet, so findings of moved items appear under the new sheet, NOT_IN_HARNESS lists are split by sheet, and a finding about a bridged wire (over capacity) is listed on both sheets it is drawn on — as for any port-joined wire.

**Hand-test fix (the user, 2026-11-12):** "when you have sheet by sheet mode and you drag from one to the other one, the items do not appear, you have to close the sheet in order for them to appear." With both sheets visible, the source was redrawn inside `_sync_views`, which also counted the active target as up to date — it kept its old drawing. `move_now` now redraws both views itself (`_build_view`), then activates the target. Test: `test_side_by_side_both_drawings_show_the_move` (what the two views show, also after undo).

**Not built here:** Make Landscape and landscape new sheets (§156 point 3, with 11a); copy / paste.

**Demo:** `Phase 11/testProject/SheetMoveDemo.dhelms` ("Sheet Move Demo", by `scripts/add_sheet_move_demo.py` from Phase145Demo, with an empty logical sheet "Moved Items").

**Tests:** new `tests/test_sheet_moves.py` (18): both ends moving → the wire moves whole, ID kept, one undo step; one end staying → a port pair, the drawn path untouched, one physical wire with the same ID and net on both sheets; a device from one of its parts; where it cannot go; a collision or a drop outside the frame cancels, free space drops; a drag put back; a branch bridged at its junction, and the branch's item alone; a held wire stays; labels and loose wires; a mated pair; wire on wire; the menus; the hover; mouse and key events through the carry; **a whole drag through the window** (press, over the tab, the pause, release in the other sheet, then an ordinary drag there); Claude Code's operation; side by side. 706 tests, Ruff and Pyright clean.

**Hand test list:** `Test Lists/Move to Sheet - Hand Test List.md` (D1–D8, C1–C4, B1–B5, U1–U3, A1–A2).

## 159. Phase 11a — Frame and Title Block (Decided and Built)

**The user (2026-11-12):** "Start 11a." After seven points were explained: "All as recommended except 5. Leave the title block off on existing sheets." Builds on §156.

### Decided
1. **The standard title block:** 180 × 40 mm, bottom right corner of the drawing area, touching the frame. Top: logo | company, project no. / project, customer, vehicle. Bottom left: Drawn, Checked, Approved (name, date each), Standard. Bottom right: Title; Scale, Rev., Sheet. Empty boxes stay, with their caption, to be signed by hand. The sheet number and name move from the frame's bottom strip into the block (the strip label stays where no block is shown). Drawn date = the day the sheet was made unless typed; checked and approved dates are typed. The revision table: 11b.
2. **Editing: one dialog** — double-click the title block, or Sheet → Title Block…: "This sheet" and "Project"; the project fields also in Project Settings. Not chosen: typing into the boxes on the sheet (a project field changed on one sheet changes every sheet, unseen); only in settings dialogs.
3. **Always 180 mm wide,** on a 10 m harness table too (ISO 7200; right for a 1:1 plot). Not chosen: scaled with the sheet; scaled with the sheet's text size.
4. **The same block on every size,** A4 included; nothing is placed on it. Not chosen: a compact block for A4.
5. **Off on existing sheets** (the user's choice, against the recommendation to draw it on top and report): a sheet made before 11a shows no title block until it is switched on for it; new sheets show it.
6. **Two ticks per sheet:** "Show the title block on this sheet" and "Show the frame and its zones" (off for draft work; zone references keep working).
7. **Landscape** as §156: new sheets landscape, a custom size typed taller than wide swapped with a note, Make Landscape on an empty sheet.

### Built
- **Schema version 30** (`_migrate_to_30`): `sheets.show_title_block` (0 on existing sheets; `project.create_sheet` sets 1), `show_frame` (1), `drawn_date`, `checked_date`, `approved_date`. The other fields existed since Phase 1 (`sheets.title`, `drawn_by`, `checked_by`, `approved_by`, `revision`; `project_info.project_number`, `customer`, `vehicle_type`, `applicable_standard`); the company and logo are the exports' (`project_settings` company_name, company_logo_png).
- **`app/database/title_block.py`** (Qt-free): the layout (`cells(values)` — 21 boxes that fill the block exactly; `block_rect`), `values(sheet)` (title = the sheet's name unless typed; scale "1:1" on a harness sheet drawn to scale, else "NTS"; sheet = its number, the caption "Sheet (3 of 19)" from the Sheet tree's order), `sheet_fields` / `project_fields` / `set_sheet_fields` / `set_project_fields` (trimmed, at most 80 characters), `shown` / `set_shown`, `under_block`, `is_empty` / `make_landscape`. The PDF and DXF output (11c, 11d) draw from the same cells.
- **`SheetScene`:** `set_title_block(cells, logo, show_frame)`, `title_block_rect()`, `_draw_title_block` (captions 1.6 mm, values 2.8 mm, the title 3.6 mm bold; a text too long for its box is drawn smaller, never cut); the frame's lines and zone labels only with `show_frame`; a double-click on the block where no item lies → `title_block_requested`.
- **Window:** `_show_title_block(scene)` when a scene is made and when its sheet becomes active (so "3 of 19" follows sheets added or deleted), `_refresh_title_blocks` after the dialog, Project Settings, renames and renumbering; **Sheet → Title Block…**, **Sheet → Make Landscape** (enabled on a portrait sheet) and the same in the Sheet tree's right-click menu; **Edit → Preferences…** (macOS: the application menu) with "Your name".
- **`dialogs/title_block_dialog.py`:** `TitleBlockDialog` (the sheet's fields and two ticks, the project's fields and logo), `PreferencesDialog`. Switching the block on over drawn items moves nothing: the status bar names what it covers.
- **Drawn by:** `utils/settings.user_name()`; written when a sheet is created. **Not built: filling it in on a sheet you change** (§156 said "create or change") — it would add a write to every first edit of a sheet and overwrite nothing useful; the dialog offers your name as the placeholder when the field is empty. To decide with 11b, where a release records who released.
- **Nothing on the block:** Claude Code's placing counts it as occupied (`ai_drawing._occupied`); Move to Sheet's outlines are red on it ("X6 would lie on the title block"). A drag by hand is not stopped; the rule check says **TITLE_BLOCK** (warning, every kind of sheet): "X90 lies under the title block — move it clear of it, or switch the title block off".
- **Landscape:** the New Sheet dialog offers every size landscape under its own name (A4 = 297 × 210) and swaps a custom size ("Sheets are landscape: created as 800 × 300 mm."); `title_block.make_landscape` refuses a sheet with anything on it ("… has 14 items — move them to another sheet first").
- **Claude Code:** `set_title_block(sheet, title?, drawn_by?, drawn_date?, checked_by?, checked_date?, approved_by?, approved_date?)` and `set_project_fields(company?, project_number?, customer?, vehicle_type?, standard?)` in `operations.OPERATIONS`; `get_project` returns `title_block_fields`. No release, no files (§156).

**Demo:** `Phase 11/testProject/Phase11aDemo.dhelms` ("Phase 11a Title Block Demo", by `scripts/add_phase11a_demo.py` from Phase145Demo): its 19 sheets are from before, so none shows a title block; "Architecture" and "Sheet 11" are empty portrait sheets.

**Tests:** new `tests/test_title_block.py` (8): the block's place and boxes; a new sheet's values; a version 29 file upgraded, the block off; the dialog and the double-click; nothing put on the block (Move to Sheet, Claude Code's placing, TITLE_BLOCK); landscape sizes and the swap; Make Landscape with undo; Claude Code's two operations. 714 tests, Ruff and Pyright clean.

**Hand test list:** `Test Lists/Phase 11a Title Block - Hand Test List.md` (T1–T7, E1–E4, L1–L4, A1–A2).

## 160. Phase 11b — Revisions (Decided and Built)

**The user (2026-11-13):** "Start 11b", then questions (a wire type changed on another sheet through a port; is the numbering automatic; what it looks like after 10 or 20 revisions; can the user set his own numbering), then "I would like a fully free pattern editor but keep the one you proposed as default. Also I am leaning more to option B regarding what counts as a change", then "All as proposed except: add zone references to count towards changes … can you make a setting per project so the user can set what counts towards a revision?" Builds on §156 point 5.

### Decided
1. **A draft has no letter:** the Rev. box shows "–" until the first release, which is the scheme's first revision (A). Every sheet said "A" from the day it was made without ever being released: all become drafts on upgrade.
2. **Revision table** above the title block, the same width: Rev., Date, Change, Released by. **The last five**, growing upward (changed by §161: always a header and three rows, the last three); all in Revision History. It counts as part of the title block (nothing placed on it) and is only drawn where the title block is shown.
3. **Changed = what the sheet shows differs from what was released** (option B, the user's choice over "only what is drawn on that sheet"): whatever caused it — an edit on the sheet, a wire type or net changed on another sheet (through ports or not), an item renamed in the Device Tree, a library change. Putting it back (undo or by hand) clears it, and Dendrite can say what changed. Shown as "B ●" in the Rev. box and a dot in the Sheet tree, with the list in the tooltip.
   **What counts is a project setting** (the user's request): always the drawing; on by default — wires (type, ID, net), item designations, library (component name, part number, pins), the sheet's own fields with its name and number, **zone references on sheet ports** (the user: on), text size and symbol layout; off by default — the project's title block fields (project name, company, customer, logo …) and the sheet count ("3 of 19"). A changed tick takes effect at once.
4. **Release Revision…:** the active sheet ticked, the other drafts and changed sheets listed to tick; one description (required; "First release" proposed for a draft) and "Released by" (the name from Preferences) for all; the next revision proposed automatically and editable. An unchanged released sheet cannot be released. A release is one undo step. **Saving never releases.**
5. **Locking** — project setting "Lock released sheets", off by default. On: the drawing of a released sheet is refused changes ("… is released as B and locked: Sheet → Start Next Revision to change it") until **Start Next Revision**; it keeps its revision until released again. Not chosen: asking "start revision C?" on the first edit.
6. **Numbering:** the default is letters without I O Q S X Z (ASME Y14.35), then AA: the 10th release is K, the 20th Y, the 21st AA. **A free pattern editor** (the user's request), per project: stages in order, each a pattern — text with the counters {L}, {LL}, {N}, {NN}, {NNN}, each with a start value — or a list typed by hand; two (or three) counters give a minor / major change at release; a live preview of the first 25; "use for new projects" on this computer. The proposed revision can be overtyped; the next proposal carries on from it where it fits the stage's pattern. A revision is used once per sheet. Changing the scheme affects future releases only.
7. **Drawn by stays who created the sheet** (open since §159); who changed it later is the revision table's "Released by".

### Built
- **Schema version 31** (`_migrate_to_31`): table `sheet_revisions` (sheet, revision, released_on, released_by, description, stage, counters_json, snapshot_json), `sheets.revision_open`; `sheets.revision` '' = draft, and every existing sheet's is set to ''.
- **`app/database/revision_scheme.py`** (pure): `Stage` (name, pattern, starts, values), `Scheme`; `check`, `first`, `render`, `step(stage, counters, level)`, `levels`, `match` (a typed revision back to counters), `preview`, `parse_list`. Letters count without a zero (… Y, AA), like spreadsheet columns.
- **`app/database/revisions.py`** (Qt-free): `snapshot(sheet)` — everything the sheet shows as {thing: [its name, {aspect: [kind, value]}]}: items (position, turn, size, pin layout; designation; component, part number, pins; symbol layout), wires (path; wire ID, type, net), labels, ports (place, name, direction; net; zone reference; text size), junctions, cable markers, the sheet's and the project's fields, the sheet count; harness sheets: nodes (with the wires on their connector, as the wiring tables show them), segments with lengths, accessories, wiring tables. `differences(old, new, counts)` → "W012: wire type FLRY 0.5 → FLRY 0.75", "X6 moved", "K3 added". `status(sheet)` (revision, changed, changes, locked; cached per change of the project), `propose`, `release` (stores the snapshot with the new revision in place), `history`, `table_rows`, `table_height`, `start_next`, `lock_refusal`, `releasable`, `scheme` / `set_scheme`, `count_settings` / `set_count_settings`, `locking` / `set_locking`. Zone references are read once per change for all ports (`_port_zones`).
- **On the sheet:** `title_block.values` shows `status.shown`; `SheetScene.set_revisions(rows, lock_reason)`, `_draw_revision_table`; `title_block_rect()` now includes the table (so do `title_block.under_block`, Claude Code's placing and Move to Sheet).
- **Following edits:** `MainWindow._follow_revisions` on the window's half-second timer, when the project has changed and nobody is dragging: the open sheets' Rev. boxes and the Sheet tree's marks (`SheetListPanel.set_revision_marks`; the row's tooltip says "Changed since B:" with the list).
- **Locking in the drawing** (`SheetScene.lock_reason`): a click only selects, nothing is dragged; no tools, no keys that edit, no double-click edits; the right-click menu offers Start Next Revision. Also refused: the Title Block dialog, Make Landscape, Move to Sheet from or to the sheet, and Claude Code's drawing operations and `set_title_block` on it. Changes made elsewhere that show on the sheet are not stopped — they mark it changed.
- **`dialogs/revision_dialogs.py`:** `ReleaseDialog` (sheets with ticks, "Released as" editable, stage and step choices when the scheme has them, the changes of the selected sheet), `HistoryDialog`, `RevisionSettingsDialog` (tabs Numbering — stages, pattern or list, start values, the legend, the first 25 or why the pattern is refused; What Counts as a Change; Locking). **Sheet menu:** Release Revision… (Ctrl+Shift+R), Revision History…, Start Next Revision, Revision Settings….
- **Claude Code:** does not release (§156); `get_project` gives each sheet's revision ("draft" or the letter). Its edits mark sheets changed like anyone's.
- **PDF record on release:** with 11c (§156).

**Demo:** `Phase 11/testProject/Phase11bDemo.dhelms` ("Phase 11b Revisions Demo", by `scripts/add_phase11b_demo.py` from Phase145Demo): all sheets drafts.

**Tests:** new `tests/test_revisions.py` (12): the default letters (10th K, 20th Y, 21st AA); patterns, two counters, matching; lists and refusals; draft → release, saving does not release; changed and put back, through the window with undo; **the wire type changed on another sheet through a port marks both sheets, and a moved port's zone reference marks its partner's sheet** (off when unticked); the count settings; stages, a typed revision, the last five rows; the Release, History and Settings dialogs; locking and Start Next Revision; a version 30 file's sheets become drafts. Test upkeep: the drag test waits for the sheet to come forward instead of a fixed time. 726 tests, Ruff and Pyright clean.

**Hand test list:** `Test Lists/Phase 11b Revisions - Hand Test List.md` (R1–R7, C1–C6, N1–N5, L1–L4; S1–S4 from §161).

## 161. Title Block Layout: the Bottom Strip (Decided and Built)

**The user (2026-11-13):** "Can you make another arrangement of the title block and revision table to show them on the bottom part of the sheet with the height of 2 cm. Put the logo in the middle." After a sketch and four questions: "All as recommended."

### Decided
1. **A second layout, chosen per project** ("Title block layout": Standard — ISO 7200, bottom right; or Bottom strip — 20 mm), so every sheet looks the same. Not chosen: per sheet.
2. **The strip:** 20 mm high along the bottom of the drawing area, the logo exactly in the middle. Left half: the revision table (Rev., Date, Change, Released by) and the project fields (company; project with its number; customer · vehicle). Right half: title and standard; Drawn / Checked / Approved with dates; Scale, Rev. and Sheet in the right corner. Change and Title take the room left over, so the logo stays centred. Text: captions 1.4 mm, values 2.2 mm, the title 3.0 mm.
3. **The last three revisions under a header row** (four 5 mm rows); all in Revision History. Not chosen: four without a header.
4. **Full width up to A0's width, 1189 mm;** wider sheets (harness tables) have a 1189 mm strip at the bottom right, the logo in its middle. Not chosen: the full width of a 10 m table.
5. Revision table on the left, title block on the right (as sketched).

### Built
- **`title_block.py`:** `STANDARD` / `STRIP`, `LAYOUTS`; `layout()` / `set_layout()` (project setting `title_block_layout`); `layout_on(width, height, chosen)` — **a drawing area narrower than 250 mm (an old A4 portrait sheet, 190 mm) keeps the standard layout**, since the strip's fixed columns need about 206 mm; `block_rect(width, height, chosen)`; `cells(values, layout, width, revision_rows)` → `_strip_cells` (the revision rows are cells of the strip, filled from the top, the last three); `sheet_cells(sheet, rows)`. `Cell` carries its text sizes (`caption_mm`, `value_mm`). `under_block` uses the sheet's layout.
- **Scene / window:** `SheetScene.set_title_block(…, layout)`, `title_block_layout`; the standard layout's revision table only with the standard layout (`_show_title_block`). Placing, Move to Sheet and TITLE_BLOCK use `title_block_rect()` as before, so they follow the strip.
- **Choosing it:** Sheet → Revision Settings… → Title Block Layout (as proposed), and "Layout:" in the Title Block dialog's project part.
- **Revisions:** the layout is one of the project fields in the snapshot — not a change by default.
- **Found on the way:** caches keyed on the connection's `id()` and its change count could, with a new project's connection at the old one's address, return the old project's revision status (a test failed when run after another). `DatabaseManager.generation` counts the connections opened; `revisions` and `wires.custom_wire_names` key on it.

**Follow-up (the user, same day):** "on the bottom strip layout the rev. table is shown by default, but on the ISO layout the rev. table is not shown until the sheet is released?" — so: the strip's table was a fixed part of it, the ISO table grew with each release (and a release could then cover what was drawn above the block). Decided: **the ISO table is always shown, a header and three empty rows (24 mm), filled from the top, the last three releases** — the user: "as recommended but with 3 empty rows" (recommended: five rows, 36 mm). This replaces §160 point 2's "the last five, growing upward". `revisions.TABLE_ROWS = 3`, `table_height()` is always 24 mm; the scene draws the empty rows and counts the table into `title_block_rect()` from the start.

**Tests:** `tests/test_title_block.py` +2: the strip fills its band with the logo in the middle on 400, 277 and 1189 mm; the last three rows; harness tables and the A4 portrait fallback; a project switched to the strip in Revision Settings and back in the Title Block dialog, with placing and TITLE_BLOCK on the strip.

**Hand test list:** `Test Lists/Phase 11b Revisions - Hand Test List.md` (S1–S4 added).

---

## 162. Phase 11c — PDF, Printing and Release Outputs (Decided and Built)

*Discussion — no code changes.* Builds on §156 points 6–7 (vector PDF from the scene, package with cover / index / reports via `pypdf`, clickable sheet ports, bookmarks; Claude Code writes no files) and §23 (print and plot output).

**The user (2026-11-14):** "Start 11c." After nine points: "8. Add an option to turn off save upon release for individual sheets. Most of the workflow will be to work on sheets and release them in the projects and then usually at the end of a working day you release the entire project as a version. Also sometimes there is a release of just a part of the schematics needed as part of a service manual and every harness sheet is released also as a separate PDF with its other files like BoM, cable list, etc. 5. I have exported harnesses from different SW in pdf that are 1,5m x 8m and were 1:1 scale and they printed fine. Basically every export out of standard sizes (A4 to A0) must have an option to be exported in 1:1 scale even if it is more than 5m. There must be a way. All else as recommended." After the follow-up: "All as recommended."

### Decided
1. **Menus:** File → **Export PDF… (Cmd+Shift+E)** and File → **Print… (Cmd+P)**, beside Export Reports… (Cmd+E). One dialog; it ends with Export, or with Print… and then the system print dialog.
2. **The dialog:** **This sheet** / **Chosen sheets** (one PDF, port links between them) / **Package** (the ticked sheets plus cover, sheet index and reports). Default folder **Exports** next to the project; names "‹Project› – Drawing Package – ‹date›.pdf", "‹Project› – ‹sheet number› ‹sheet title› – ‹date›.pdf".
3. **Cover** (A4 landscape): logo, company, project name and number, customer, vehicle type, standard, "Drawing Package", the export date, and a count ("19 sheets · 3 reports · 15 released, 3 changed since release, 1 draft"); a project version's cover says "Version 3". **Sheet index:** No., Title, Type (logical / harness), Size, Rev., Rev. date, Status, grouped under the sheet folders; then the reports with their first page; every line a link; bookmarks nested like the folders.
4. **Reports in a package:** the Export Reports ticks (per harness BOM and / or Manufacturing; Infrastructure), by default BOM for every harness plus Infrastructure; the pages as exported today (A4 landscape, logo header, "page x of y"). Not chosen: a title block strip on report pages.
5. **Page size and scale.** **A sheet of a standard size** (A4–A0, US Letter, Tabloid, ANSI D, ANSI E) comes out on that paper size — which is its 1:1. **Every other sheet** (custom sizes: harness tables, and custom-size logical sheets too) has a drop-down: **1:1 at sheet size** (the default, **at any length** — the user prints 1.5 × 8 m PDFs from other software), **Fit to page** (a review copy) or **1:1 tiles** (A4 by default, or A3; 10 mm overlap, corner marks, a tile name such as B3, and a map page showing where each tile goes). Every 1:1 page or tile carries a **100 mm check bar**, so a printer that scaled the page shows it before wires are cut.
   - **Pages longer than 5.08 m (200 in):** written with the PDF **UserUnit** (PDF 1.6): the page is stored at a fraction of its size with "1 unit = n points", so it keeps its true size in readers that honour the standard. The 200 in limit is Adobe's (Acrobat / Reader, the most common reader at customers and print shops), not the format's. A reader that ignores UserUnit would show the page scaled down — the check bar shows that. The hand test compares UserUnit with a plain real-size page on the user's own viewer and printer; if a sample PDF from the other software arrives, its method is checked and followed. Not chosen: scaling a long sheet down to 5.08 m.
6. **Not printed at 1:1:** the title block's Scale cell stays what the drawing is; the frame margin says "Printed at 24 % — do not measure". Not chosen: changing the Scale cell.
7. **Unreleased content:** besides the Rev. cell ("–", "B ●"), a small red line in the frame's bottom margin, left of the sheet number: "NOT RELEASED" (a draft) or "CHANGED SINCE B — NOT RELEASED"; a tick in the dialog leaves it off. Not chosen: a diagonal watermark.
8. **Release outputs:**
   - **8a — releasing one sheet:** project setting **"Write a PDF when releasing a single sheet"**, **off by default** (sheets are released often during the day), with the same tick in the Release dialog for each release. File "Exports/Released/‹Project› – ‹number› ‹title› – Rev B.pdf", one sheet, no port links.
   - **8b — project versions (new):** **Project → Release Project Version…** gives the project its own version (V1, V2 … from the pattern editor, a pattern of its own), releases every changed and draft sheet at that moment (one shared description, editable per sheet as in the Release dialog; unchanged sheets keep their revision), records a **baseline** (V3 = sheet 1 rev C, sheet 2 rev B, H1 rev D …) shown in a **Project History** dialog, and writes the chosen outputs (package PDF; each harness's file set) into **Exports/Released/V3 – ‹date›/**. The sheets' title blocks do not show the project version; the cover and index do.
   - **8c — per-harness file sets and publications:** a harness's file set is a folder "‹Project› – H1 Main Harness/" with the harness sheet's PDF (1:1 / fit / tiles as in point 5) and its BOM, Wire List and (ticked) Manufacturing in the chosen formats (PDF / Excel / CSV), from the existing report export; a tick joins the PDF reports onto the drawing as one PDF. **Named publications:** the Export PDF dialog's ticked sheets and options can be saved under a name ("Service manual – lighting") in the project and made again in one click — an export of the sheets as they stand, never a release (point 7 marks what is not released). Not chosen: a publication that also releases.
   - **When the record is written:** a release's PDFs are drawn at the moment of release (the sheet as released), kept in a temporary folder and moved to Exports/Released **on Save**; closing without saving discards them with the release. Not chosen: writing at once (a "Rev B" PDF of a release that was never saved), or saving before every release.
9. **Printing and what is on the page:** grid, selection, hover, minimap and drag outlines are left out; everything else as drawn (amber "length not set" too); the current appearance (Refined / Classic). Print… draws the sheets straight to the printer as vectors with the same code as the PDF — Fit to paper or 1:1 tiles on the printer's paper — and a package's report pages from their PDF; a **Black and white** tick draws all lines black.

### Built — part 1: PDF export and printing (2026-11-14)

**The user:** "Build." 11c is built in three parts, each tested before the next: **1** PDF export and printing (here), **2** the package (cover, index, reports, port links, bookmarks, publications), **3** release outputs (single-sheet PDF on release, project versions, file sets, written on Save).

- **`app/exports/sheet_pages.py`** (Qt-free): `PAPERS` (A4–A0, US Letter, Tabloid, ANSI D / E), `paper_of` / `is_standard` / `size_text`; `plan(w, h, mode, paper)` → `Page`s — `SIZE` (paper = sheet), `FIT` (landscape paper for a landscape sheet, 8 mm margin, centred; may enlarge), `TILES` (a `"map"` page, then tiles); `tile_grid` turns the paper whichever way needs fewer tiles (12 mm margin, 10 mm overlap, steps of content − overlap); `tile_name` (row letter + column number, AA after Z), `Page.neighbours`, `registration_marks` (the middle of each shared overlap, at ¼ and ¾ along it: the same sheet points on both tiles); `user_unit(w, h)` = 1 within 5080 mm, else the whole factor that brings the longer side within. `paper` is a name or a printer's (w, h).
- **`app/exports/sheet_pdf.py`:** `SheetJob` (scene, label, mode, paper, release note), `Options` (black and white, long pages, title), `release_note(sheet)` from `revisions.status`; `draw_page` — `scene.render` into the page's target, then the margin: the check bar on every page printed at 100 % (ten 10 mm blocks, "check: this bar is 100 mm"), else "Printed at 24 % — do not measure"; the release note right, red. On a sheet at its size the notes sit in its own 5 mm margin below the frame; fitted, just under the drawing. Tiles: corner marks, dashed overlap lines, crosses, the tile name and "row B of 5, column 3 of 8 · A4 · overlap 10 mm", arrows to the neighbours; the map: the whole sheet with the tiles outlined and named. `write_pdf` (QPdfWriter, 1200 dpi, a page size per page, written to a temporary file then moved; long pages at 1/k with **pypdf** adding `/UserUnit k` and the header `%PDF-1.6`); `print_jobs` (QPrinter, full page; fit / tiles planned on the printer's paper, a sheet at its size on paper of its size). Pages are set as a standard paper turned when they are one, so printers take their own paper.
- **Black and white:** `MonoPainter` (a QPainter subclass — PySide hands the same Python painter to the items' `paint`, so `setPen` / `setBrush` / `fillRect` / `fillPath` / `drawImage` are caught): lines black unless invisible or very light (lightness > 0.85: knock-outs such as a pre-wired conductor's core stay white), fills white when light (> 0.6) or faint, else black; images grey. Qt's own shape / line / text items paint in C++, so `_MonoItems` swaps their pens for the moment.
- **`SheetScene.printed()`:** signals blocked; selection cleared, hover cleared, rubber band hidden, no grid, `printing` (no page border), white background — all put back after. The window hears no selection change.
- **Window:** File → **Export PDF…** (Ctrl+Shift+E) and **Print…** (QKeySequence.Print), `open_sheet_output`, `print_scenes(ids)` (an open sheet's scene, rebuilt when behind; else a view built for the moment through `_build_view(background=True)` and dropped), `output_sheets(picks, opts, mark, path | printer)`.
- **`dialogs/sheet_output_dialog.py`:** This sheet / Chosen sheets (real check boxes in the table; "This sheet" ticks only the open sheet and greys the others), columns No., Title, Size, Rev., Output (a drop-down only for non-standard sizes; every sheet when printing, Fit to paper by default); Fit to page on A4–A0 (A3), tiles on A4 / A3 (A4); "Pages longer than 5.08 m" (enabled only when such a page is ticked); the two ticks; folder (Exports); summary with the page count and file name ("‹Project› – ‹number›  ‹name› – ‹date›.pdf", or "‹Project› – n Sheets – ‹date›.pdf"); Replace?; Open PDF / Open Folder. Choices remembered in preferences `SheetOutput`.
- **Not in part 1:** the Package choice, port links and bookmarks (part 2) — "Chosen sheets" makes one PDF without links for now.
- **Found while checking the pages by eye:** QtPdf (Chrome's PDF engine) shows a UserUnit page at 1/k of its size — so the hand test compares UserUnit and real size in the user's own viewers and plotter (L2–L4) before one is made the only way.
- **Demo:** `scripts/add_phase11c_demo.py` → `Phase 11/testProject/Phase11cDemo` (from Phase145Demo: title block on wherever nothing lies under it, company fields, "Power & Signals" released A, "Lighting" A and changed, a new 8000 × 1500 mm harness sheet "Dashboard Harness"). `pypdf==6.21.4` added to requirements.

**Tests:** new `tests/test_sheet_pdf.py` (11): papers and sizes; fit; tiles overlap, cover the sheet, neighbours and shared crosses; UserUnit factors; a sheet at its size keeps its text (pypdf extraction) and says NOT RELEASED until released; printing leaves the selection and the window alone; a closed sheet and harness tiles in one PDF (no tab left open); an 8 m sheet true size both ways, and fitted; black and white (no coloured pixel when rendered; the colour rules); the print path on A4; the dialog (picks, outputs, file name, export). 739 tests, Ruff and Pyright clean.

**Hand test list:** `Test Lists/Phase 11c-1 PDF and Printing - Hand Test List.md` (E1–E8, F1–F2, T1–T5, L1–L4, M1–M2, P1–P3).

### Built — part 2: the package, port links, bookmarks, publications (2026-11-14)

**The user:** "Start next part" (part 1 pushed as a46a4b2; its hand tests still open).

- **`app/exports/package.py`:** `write(jobs, path, opts, spec)` — the order is cover, index, sheets, reports. The **pages follow the Sheet tree** (`sheet_tree`, `in_tree_order`: folders and sheets by their shared order, folder by folder), so pages, index and bookmarks agree even where a project's stored order does not. The cover and the index are drawn by the sheets' painter as `sheet_pdf.ExtraPage`s (`_paint` now takes front and back pages), so they share the sheets' font and black-and-white handling; the reports are written by the existing `writers.write_pdf` into a temporary folder and joined on with pypdf, which also adds the links, the bookmarks, the title and — when a page has a UserUnit — the 1.6 header.
  - **Cover** (A4 landscape): logo, company, project name, the title ("Drawing Package", or a publication's name), "Version n" (for part 3), project number / customer / vehicle type / standard, "Exported ‹date›", and the count ("20 sheets · 11 reports · 1 released, 1 changed since release, 18 drafts"; a state with none is left out).
  - **Sheet index:** No., Title (the title block's title, else the sheet's name), Type, Size, Rev., Rev. date (the last release), Status (Draft / Released / Changed since B), Page; folder lines bold, their sheets indented; then "Reports" with each report's page count. 28 lines a page, "Sheet Index — page 1 of 2" when it runs on. Every sheet and report line is a link.
  - **Sheet ports as links** (`port_links`): each `SheetPortItem` drawn on a page → the first matching port (same port name, Sheet tree order) on another sheet **of this PDF**; a port whose partner is not in the PDF is no link. The link shows the partner's page; on a page longer than 600 mm, a 420 × 297 mm part round the port (`/FitR`); on tiles, the tile the port is on. The tile map carries no links.
  - **Bookmarks:** Cover, Sheet Index, the folders with their sheets, Reports with each report; the bookmark panel opens with the file.
  - **Printing a package** (`print_package`): cover and index as vectors, the sheets as before, the reports' pages as 300 dpi pictures of their PDF (QtPdf).
- **Chosen sheets — one PDF** now goes through the same code without cover, index or reports: port links and bookmarks. One sheet alone is written as in part 1.
- **`app/exports/publications.py`:** `Publication` — what (this / chosen / package), the sheets with their Output, the papers, long pages, the two ticks, cover, index, the report ticks. Saved ones are JSON in the project setting `publications` (so they are saved with the project and undo like any change); `present` leaves out sheets and harnesses deleted since. A package as first offered: every sheet, BOM for every harness, Infrastructure (point 4).
- **Dialog:** a third choice **Package — with cover, sheet index and reports** (ticks every sheet the first time it is chosen; a **Package** box beside Pages: Cover page, Sheet index, the harnesses (All Harnesses / None) and Infrastructure, BOM / Manufacturing, "Include what each BOM line counts"); at the top **Publication:** (none — the choices below) / the saved ones, **Save As…**, **Delete**. Choosing one sets the dialog to it; a publication saved from "This sheet" is kept as that sheet. The file is "‹Project› – Drawing Package – ‹date›.pdf" or "‹Project› – ‹publication› – ‹date›.pdf". Print… has the package, not the publications.
- **File → Export Publication → ‹name›** (`MainWindow.export_publication`): the saved publication's PDF into Exports, from the sheets as they stand; asks before replacing; Open PDF / Open Folder.
- **Demo:** `scripts/add_phase11c2_demo.py` → `Phase 11/testProject/Phase11c2Demo` (the part 1 demo built afresh, with the publication "Service manual – lighting": Power & Signals, Lighting, Lighting Harness, cover, index, the Lighting Harness BOM).

**Tests:** new `tests/test_package_pdf.py` (10): port links there and back, on the port, none without the partner; bookmarks nested; the pages follow the tree; a link into a large sheet shows the part round the port, into tiles the right tile; the package's cover, index, reports, bookmarks and index links; a package with only an index, a version on the cover; a long index over two pages and a UserUnit page kept; printing a package; publications saved, replaced, deleted, pruned; the dialog (package, save, choose again, File menu); a publication saved in the dialog is one undo step, "Edit Publications", and marks the project as edited. 749 tests, Ruff and Pyright clean.

**Hand test list:** `Test Lists/Phase 11c-2 Package and Publications - Hand Test List.md` (K1–K7, I1–I4, B1–B2, N1–N6, R1–R2).

### Built — part 3: release outputs, project versions, file sets (2026-11-14)

**The user:** "Start part 3" (part 2 pushed as 930d2c3; the hand tests of parts 1 and 2 still open — so both long-page methods are kept, and a release's PDFs use the one last chosen in Export PDF…).

- **Schema version 32** (`_migrate_to_32`): table `project_versions` (version, released_on, released_by, description, counters_json, baseline_json).
- **Written on Save — `app/exports/release_outbox.py`** (Qt-free, one `outbox` for the open project): a release's files are drawn at once into a temporary folder (`place`, `add`) and moved to **Exports/Released** by `ProjectModel.save_project` (`deliver`; replaces a file or folder of the same name; what cannot be written is kept for the next save and said). Each entry names its release (the `sheet_revisions` / `project_versions` row and its revision / version): an entry whose release is no longer in the project — **undone** — is not written; it is kept in case the release is redone and dropped when the next release starts (`prune`). Closing the project clears the outbox, so **closing without saving discards the files with the release**; the Close question says how many files that is.
- **8a — a released sheet's PDF:** `revisions.release_pdf` / `set_release_pdf` (project setting `release_sheet_pdf`, off by default) in Sheet → Revision Settings… → **Release Outputs**; the Release dialog's tick **"Write a PDF of each released sheet — into Exports/Released when the project is saved"** starts as the setting says. `MainWindow.draw_release_pdfs`: one PDF per released sheet, the sheet as released (no margin note), at its size — "‹Project› – ‹number›  ‹name› – Rev B.pdf". The status bar says how many PDFs wait for the save, and after the save what was written.
- **8b — project versions — `app/database/project_versions.py`** (Qt-free): the numbering is one pattern of the revision scheme's kind (project setting `version_scheme`, default `V{N}`; two counters give a major / minor step), edited on the Release Outputs tab with a preview; a typed version carries the numbering on where it fits. `to_release` (drafts and changed sheets, Sheet tree order), `release(description, released_by, version, sheet_revisions, level)` — everything is checked first, then each sheet is released with the version's description and the version is stored with its **baseline** (every sheet's number, name, revision, and whether it was released with this version); `history`, `current`, `propose`.
  - **Project menu (new):** **Release Project Version…** (`ProjectVersionDialog`: the version, proposed and editable; every sheet — due ones with an editable "Released as", unchanged ones grey; what changed on the selected sheet; description (required), released by; **Written for this version:** the drawing package, a file set for each harness with its options) and **Project History…** (`ProjectHistoryDialog`: the versions, newest first, with "17 of 20" sheets released; the selected one's baseline; Open Folder). One undo step, "Release Project Version".
  - **Outputs** (`MainWindow.draw_version_outputs`) into "Exports/Released/‹V3› – ‹date›/": "‹Project› – Drawing Package – V3.pdf" — every sheet at its size, cover, sheet index, BOM for every harness, Infrastructure — and the harness folders. The cover says **"Project version V3"** and "Released ‹date›" (not "Exported"), the index's top line the version too; the sheets' title blocks do not. A version with no output ticked records the baseline only.
- **8c — file sets — `app/exports/fileset.py`:** `FileSet` (formats PDF / Excel / CSV, Manufacturing, join, how a harness sheet of no standard size comes out: at sheet size / fit A3 / tiles A4), `planned`, `write` → folder "‹Project› – ‹Harness›" with "… – Harness Sheet – ‹date›.pdf" and the reports as Export Reports names them; **joined:** "‹Project› – ‹Harness› – ‹date›.pdf", the drawing then the PDF reports with bookmarks (through `package.write`), other formats beside it. A harness without a harness sheet gets its reports alone. **File → Export Harness File Sets…** (`FileSetDialog`, into Exports; asks before replacing; the ticks are remembered on this computer) and Release Project Version use the same `FileSetOptions`.
- **Demo:** `scripts/add_phase11c3_demo.py` → `Phase 11/testProject/Phase11c3Demo` ("Phase 11c Release Demo": the part 2 demo built afresh; no version yet).
- **Measured on the demo:** a version of 20 sheets with the package and ten file sets (51 files) is drawn in about 17 s.
- **Left as it is:** a release saved and then undone leaves its file in Exports/Released (the folder is a record of what was saved at the time); file sets carry the date, not the version, in their file names (the version is their folder).

**Tests:** new `tests/test_release_outputs.py` (11): a version releases drafts and changed sheets, keeps the others, records and stores the baseline, refuses a used version or revision, carries on from a typed version; the version pattern with two counters; a version 31 file gets the table; a released sheet's PDF waits for the save and is the sheet as released; undone → not written, redone → written; closing without saving discards; the Release dialog's tick follows the setting, the Release Outputs tab; a file set separate, joined, in tiles, CSV, without a harness sheet; the File Sets dialog; Release Project Version through its dialog — package (cover, index, no margin notes) and file sets on Save, Project History, a version undone before the save; a version without outputs. 760 tests, Ruff and Pyright clean.

**Hand test list:** `Test Lists/Phase 11c-3 Release Outputs - Hand Test List.md` (S1–S6, V1–V12, F1–F6, C1–C2).

---

## 163. Phase 11e — Connector and Device Views, Symbol Editor (Decided and Built)

*Discussion — no code changes.* Builds on §125 C (a symbol drawing editor, recorded for later), §139–§145 (devices with built-in connectors, attached cables, flying leads), §155 (Claude Code adds to the library) and §156 (Phase 11 in five steps).

**How it came about (2026-11-15).** The 11d proposal (DXF export and a company frame from DXF, kept in `MD files claude/Phase 11d Proposal - DXF Export and Company Frame.txt`) was explained in detail. The user: "In my experience I have never exported a DXF for a customer, nor have I imported one. The decision must have come from this: I use a built in DXF editor in the SW I worked in only to create symbols for connector views for harness sheets. Symbols of items used on logical sheets were also drawn in the DXF editor of that SW." DXF export had come from the first overview's list of open areas (§17, item 7) and §23; §156 point 8 passed with "all else as proposed". The user: "Leave 11d as it was, just build 11e before 11d." The old software's editor is not to be copied: "that feature worked like shit … I want to achieve something better and intuitive." After the follow-ups: "All as recommended except …" (Claude Code automation, every device in the editor), then "I agree on everything", then "As recommended" (3D preview).

### Decided
1. **Order:** **11e before 11d**; 11d stays as proposed (DXF export, company frame). 11e in **three parts**, each hand-tested before the next — **11e-1** views from STEP, the harness block's top view, view instances, the 3D Model panel, Claude Code's view and device-parts tools; **11e-2** the symbol editor, drawn device symbols, the starter set, the guided New Device flow, Claude Code drawing symbols; (11e-3 left free for hand-test findings).
2. **Nothing changes until chosen.** A part without views or a drawn symbol looks exactly as today; existing projects open unchanged. Connectors on logical sheets (generated pin column) and the device box (§142: eight grips, draggable pins) keep working as now.
3. **Views (fixed pictures).** A connector **or device** gets views from its manufacturer's STEP model: **Top, Bottom, Pin side, Cable side, Side (left / right)**. Pictures only — every piece of information stays in the wiring table ("all info is shown in the table and I like how it works now"). No cavity numbering.
   - **Import from STEP…** on a new **Views** tab of the part's library page: Dendrite draws the model flat from six directions (OpenCASCADE, the engine alone, ~225 MB; Apache licence); the user names each picture (Top and Pin side required for connectors; others kept if named, or "Not needed"), turns it in 90° steps or mirrors it; **hidden lines left out**; lines shorter than 0.1 mm dropped. Rename, Delete, **Copy views from…** (the same housing under another part number). Tested 2026-11-15 on `STEP samples/c-dt04-4p-a-3d.stp` (DT04-4P): clean views, the moulded cavity numbers come through, 1–4 s per view.
   - **Kept in the library:** the views and a **3D display model** (a mesh; DT04-4P ≈ 19 000 triangles, 380 KB) — **not** the STEP file, and not a link to it; different views mean importing the STEP again. Both travel with Library → Import / Export Library.
   - The Phase 4 **Symbols** tab and **Import Symbol (DXF)** dialog (`symbols.dxf_data`, never drawn) are replaced.
4. **Harness sheet — the block shows the top view.** It keeps its function (the segment ends at it, lengths are measured to it, select / move / delete as now); only its look changes. The segment meets the picture at the **middle of its cable-side edge** (marked at import). **The picture turns with its segment**, cable end along the segment; right-click **Flip** shows the other face. **Real size** times the sheet's Text Size factor. "X1" above it, the part name below, as on the block. A device's reference box shows the device's top view the same way, its attached cable starting at the cable-side edge. Without a top view: the rectangle as today.
5. **Harness sheet — the pin side view is a second instance** of the connector (the user: "one of the reasons why items … have instances is because I can show a pin side view next to the top down view as a separate instance on the harness sheet"): right-click the connector → **Show Pin Side View** (also Cable Side if imported); beside the block with a dashed leader line, like a wiring table; caption "X1 – pin side"; resized freely with a corner handle; a child row "X1 (H1 pin side)" in the Device Tree; deleting it never deletes X1; X1 counted once in the BOM; not part of the routing; one of each view per harness sheet; harness sheets only.
6. **3D Model panel** on the right, under Properties: clicking an item (sheet, Device Tree, Component Browser) shows its part's 3D model; drag to turn, wheel to zoom, Fit, buttons for the named views; empty with "No 3D model — import a STEP file on the part's Views tab". Qt's own 3D display (installed with PySide6).
7. **The symbol editor (11e-2)** — Dendrite's own, not a "DXF editor"; symbols stored in Dendrite's own format, **DXF and STEP only as ways in**:
   - line, polyline, rectangle, circle, arc, text, fill; select, move, copy, turn, mirror, undo; mm grid with snap; **Import DXF…** as a starting drawing;
   - **three kinds of points:** **pins** (relay 30, 85 …: name, the direction the wire leaves), **built-in connector spots** (slot, facing) and **cable pins** (where an attached cable's conductors start); a **checklist** of everything the part needs placed, ticked off as placed — a symbol can be saved unfinished but not used;
   - **fields** filled on the sheet: designation, part number, component name, any attribute;
   - lines in the **standard symbol colour** by default (Refined / Classic, dark theme), a fixed colour per line possible;
   - also used to correct imported views (and in 11d to draw the company frame).
8. **Drawn device symbols — the same editor for every device** (the user: "essentially the same interface for every device … you position the connector and the pins that represent the cables as you position the pins for the KL30, KL87"):
   - **Library entries of their own** (Library → Symbols…), **shared** by many parts; a part chooses *Box, as today* or *Drawn: [symbol]*. Pins matched **by name**, built-in connectors **by slot**, with a table to fix differences (symbol 30 → part pin 3). Every pin of the part must have a place on the symbol.
   - **No border** unless drawn; **pins and connector spots fixed** where drawn (not draggable per drawing, unlike the box).
   - **A built-in connector is drawn as today** (generated pin column, mating, wires, Device Tree) with its spine on the drawn spot; **attached cables' conductors** start at the cable pins, grey and locked; fitting a connector on a loose end (§145) as now.
   - **Resized in steps** — only the sizes at which every pin lands on the sheet's wire grid (pins 5 mm apart on a 2.5 mm grid: 50 / 100 / 150 / 200 %); the user: "keeping pins on the grid is what is important". Connector symbols keep their normal size; only their spots move. Placed devices follow a changed symbol at once (as layouts, §129); wire ends move with their pins.
9. **No multi-part devices** (the user: "Devices always keep all their contacts on one sheet … it is less confusing"). Glossary **D10 multi-part components is dropped**; symbol slots go.
10. **Starter set** (11e-2), drawn by Claude in IEC 60617 style with DIN 72552 numbers, ordinary library symbols to copy and change: relays 4-pin and 5-pin changeover, fuse, diode, resistor, switch NO / NC, push button, lamp, LED, motor, horn / buzzer, solenoid, ground (31), battery.
11. **Guided New Device flow** (11e-2): General → Pins → Built-in connectors → Attached cables → Views → Symbol on one window with Back / Next; **New…** beside a missing connector or cable type (with Import from STEP); Views and Symbol may be skipped.
12. **Claude Code automates the library work** (the user: "the automation of drawing symbols and importing step files is much needed to do a boring job. In fact creating library items should be mostly automated"):
    - **11e-1:** import views from a STEP file (Dendrite sends the six pictures; Claude Code names, turns and mirrors them), copy views, batch import ("every connector in STEP samples/", matched by part number), and a new **device-parts tool** (built-in connectors, attached cables with conductors) — so "add the EWP-50 pump from this datasheet and STEP" makes connectors, cable types, the device, its parts and views in one change set.
    - **11e-2:** draw and change symbols, choose a symbol for a part (with the pin table).
    - Reviewed in the Changes panel with pictures; one undo step (§152). **Library ticks (§155):** views or a symbol for a part that has none count as **adding** (on by default); replacing existing ones as **changing** (off by default). Reading a STEP file is allowed; Claude Code still writes no files.
13. **Dropped in the discussion:** marking an item as test / placeholder (the user: "Forget the marking of a device"). The free Text tool for sheet notes is left to 11d (its ANNOTATIONS layer).

### Built — part 1: views from STEP, the harness block's top view, the 3D Model panel (2026-11-15)
Schema version **33**.
- **`app/cad/`** — `step_reader.py` (OCP only, `cadquery-ocp-novtk==8.0.1.1.0` + `cadquery-ocp-proxy`, pinned: STEP read, hidden-line projection from ±X ±Y ±Z with `HLRBRep_Algo` — visible, smooth and outline edges, polylines by `GCPnts_TangentialDeflection`, y down; mesh by `BRepMesh_IncrementalMesh`, per face so edges stay sharp), `step_worker.py` (its own process: `python -m app.cad.step_worker in.stp out.json`, "progress n of what" lines; an engine fault comes back as an error, never a crash), `step_run.py` (the command; a cache by the file's contents in the temp folder, so Claude Code's step_views and import_views draw a file once; `run` for Claude Code and tests), `view_geometry.py` (pure: turn / mirror, the stored picture from (0, 0), its 3D look / up, `attach_point` — the middle of the cable-side edge, from the Cable side view's direction or the opposite of the Pin side's; encode / decode). The DT04-4P: six views and 14 248 triangles in about 3.5 s.
- **Library** (`database/part_views.py`; tables `component_views` — per view its lines (zlib JSON), size, look / up, attach, source — and `component_models` — the mesh, zlib float32 / uint32, not the STEP file): `import_step` replaces a part's views and model as named (connector: Top and Pin side required; device: Top), `rename_view`, `delete_view`, `copy_views`, `to_portable` / `from_portable` (Library → Export / Import Library carry them; a part already there without views takes the file's). The **Views tab** (`component_detail_panel`, connectors and devices only; thumbnails, Import from STEP…, Rename…, Delete, Copy Views from…) replaces the Phase 4 Symbols tab; `dialogs/symbol_import_dialog.py` is gone (the `symbols` table stays, unused). **Import Views from STEP** (`dialogs/step_import_dialog.py`): the worker under a progress bar (QProcess), six cards with a name drop-down and ↺ ↻ ⇋; refusals before importing. Database Editor actions are named undo steps.
- **Harness sheets** (`harness_nodes.view_flip`, table `harness_view_items`): `HarnessNodeItem.set_top_view` draws the part's top view instead of the box (connectors and device references), its attach point on the node, turned so the cable side faces the node's segment (`HarnessEditor._direction_of`: its first segment, else a device's cable to its connector), turned again while a node is dragged (`_turn_views_near`); `view_transform` (attach → node, Flip = mirror across the segment line). Texts above / below the picture's bounding box. **`canvas/items/view_item.py` `ViewItem`**: the pin side / cable side view beside its connector, like a wiring table (drag, corner handle 25–2000 %, dashed leader that follows the node and the leader-lines toggle); right-click on a connector Show / Hide Pin Side View, Show / Hide Cable Side View, Flip View; Delete hides a view only. Device Tree child rows "X7  (Engine Harness pin side)" (`part_views.view_items_of_instance`), double-click selects it (`MainWindow._navigate_to_placement` kind "view").
- **3D Model panel** (`windows/panels/model_panel.py`, `model_view.qml`; dock "3D Model" under Properties, View → Show 3D Model Panel; the old "Connector Preview" stub is gone): Qt Quick 3D with a Python `QQuick3DGeometry` (`ModelGeometry`, centred, normals per face vertex), `OrbitCameraController`; first a three-quarter view from above the top view, buttons per named view (`look_rotation` from the stored look / up) and Fit. Follows `PropertiesPanel.shown_instance` and the Database Editor's component list (`MainWindow.show_model_of_component`); "no 3D model — import a STEP file …"; "cannot be shown here" where Qt Quick 3D is not available.
- **Claude Code**: read tool **`step_views(step_file)`** (the worker off the GUI thread, then a text and six PNG pictures, numbered as `import_views` takes them); operations **`import_views(component, step_file, views)`** ({picture 1–6, name, turn 0/90/180/270, mirror}), **`copy_views`**, **`set_device_parts(device, builtin_connectors, attached_cables)`** (slots once, pins and end pins checked, refused for a device already used by items — those go through Parts…); `get_component` lists a part's views and `model_3d`. Views for a part with none count as adding, replacing as changing (§155 ticks).
- **Demo:** `scripts/add_phase11e1_demo.py` → `Phase 11/testProject/Phase11e1Demo.dhelms` (from the 11c part 3 project, built afresh): DT04-4P with views from the user's `STEP samples/c-dt04-4p-a-3d.stp` (Top = picture 3 turned once, Pin side = 5, Cable side = 6) — X7, X8, X62 show it; X7's pin side view shown.
- **Tests:** new `tests/test_part_views.py` (13; a STEP model made in the test with OCP): geometry and attach point; six views and a mesh; a non-STEP file refused; import rules, rename / delete / copy, portable form; library export / import; the top view along its segment, turning when the far node moves, Flip; the pin side view (once, Device Tree row, resize, delete keeps the connector, undo); a part without views unchanged; Claude Code import / copy / policy refusals, step_views pictures, set_device_parts and its refusals; the 3D Model panel; a version 32 file. `test_ai_access` lists step_views. Suite 773.

**Hand test list:** `Test Lists/Phase 11e-1 Views from STEP - Hand Test List.md` (H1–H9, L1–L9, M1–M5, C1–C3).

### Built — part 2a: drawn symbols, the symbol editor, the starter set (2026-11-15)
Schema version **34**. Part 2 is built in two halves, each hand-tested: **2a** (this) the editor, drawn symbols on devices, the starter set and Claude Code's symbol tools; **2b** correcting views in the editor, Import DXF into it, the guided New Device flow, pictures in the Changes panel.
- **The symbol** (`models/symbol.py`, pure): shapes line / polyline (closed) / rect / circle / arc (degrees clockwise) / text, each with optional width, fixed colour, fill (body / solid); texts hold fields ({DESIGNATION}, {PART_NUMBER}, {COMPONENT}, {MANUFACTURER}, any attribute); **pins** {name, x, y, dir, show} and **spots** {slot, x, y, facing}. A **cable pin is a pin** — the device pin an attached cable starts at (the checklist says so) — so the editor has two kinds of points, not three. `clean` (checks everything), `moved` / `turned` / `mirrored`, `pin_assignment` (the pin table first, then by name), `check` (every pin and built-in connector placed, a {DESIGNATION} field), `resolved` (bounds at (0, 0), pins by part pin number, spots by slot), `allowed_scales` (25 … 400 %; those at which every pin's distance from the first is a multiple of the wire grid; 100 % always).
- **Library** (`database/drawn_symbols.py`; table `drawn_symbols`, `components.drawn_symbol_id`, attribute `symbol_pin_map`): create / save / rename / duplicate / delete (refused while used), `use` (devices only; refused with the list of what has no place), `misfits`, `for_component` (the resolved symbol with its field values, or None), `box_like` (the start for Draw…: a box with the part's pins left, its built-in connectors' spots right, the designation above — complete as it stands), `add_starter_set`, portable form. **A part that does not fit its symbol is drawn as the box — never with a pin missing.** Library files carry the symbols and each device's choice.
- **Starter set** (`database/starter_symbols.py`, 15): relays 4-pin and 5-pin changeover (30, 85, 86, 87, 87a), fuse, resistor, diode, LED, switch NO / NC, push button, lamp, motor, horn, solenoid, ground (31), battery; pins on a 5 mm grid (2.5 mm where small). Added by Library → Symbols… → Add Starter Set (not into existing projects by themselves).
- **On the sheet** (`PlacementItem`): `is_drawn` — `_compute_drawn_geometry` / `_paint_drawn` (`canvas/symbol_drawing.py`: shapes at the symbol's scale with constant line widths, texts scaled, pin dots and names); no layout texts (the symbol's own fields); `_resizable()` false, so no grips and no pin dragging; `box_exits` gives each pin's drawn direction; `symbol_scale` is the drawing's (`pin_layout["scale"]`), `set_symbol_scale` keeps the first pin in place; right-click **Size ▸** lists `allowed_scales()` (`SheetScene._size_menu`, `MainWindow._set_symbol_scale`, undo step "Resize Symbol"). Built-in connectors: `parts_layout.drawn_pose` puts the connector's spine middle on its spot, facing as drawn; dragged alone it stays there.
- **Editor** (`windows/symbol_editor.py`): tools Select, Line, Polyline, Rectangle, Circle, Arc, Text, Field, Pin, Connector Spot; drawing grid 0.5 mm, pin grid 2.5 / 5 / 1.25 / 0.5 mm; move by dragging (a selection with a pin moves on the pin grid), Properties (double-click / right-click), Turn 90° (R), Mirror (M) about a point on the pin grid, Duplicate (shapes only), Delete, its own undo / redo (snapshots), wheel zoom, Fit; the checklist "To place for ‹part›" (pins — "cable W1 starts here" — built-in connectors, the designation field) and "Complete — it can be used" / "Not complete yet"; Save asks when incomplete; Esc ends a tool, Enter ends a polyline, neither closes or saves.
- **Dialogs** (`dialogs/symbols_dialog.py`): **Library → Symbols…** (pictures; New…, Edit…, Duplicate…, Rename…, Delete, Add Starter Set; pins and users of the chosen one) and **Symbol Pins** (symbol pin → part pin; OK only when every pin has its place). A device's page has **Symbol:** (Box, as today / a symbol), **Pins…**, **Edit…** (asks first when other parts share it), **Draw…** (`box_like`, then chosen if complete). All undo steps.
- **Claude Code:** read tool **`get_symbol(name?)`** (the list, or one symbol's data with a picture); operations **`create_symbol`**, **`set_symbol`** (changing: off by default), **`use_symbol(device, symbol | "box", pin_map?)`** (a device without a symbol: adding); `get_component` shows a device's symbol and what it misses.
- **Demo:** `scripts/add_phase11e2_demo.py` → `Phase 11/testProject/Phase11e2Demo.dhelms` (the 11e-1 demo afresh): starter set, RELAY-5P and FUSE-10A drawn, RELAY-NUM (pins 1 … 5) and PUMP-CTRL boxes, sheet "Symbols 11e" with K1, F1, K2.
- **Tests:** new `tests/test_drawn_symbols.py` (12): the data check; turn / mirror / fields; fit by name and by the pin table; the sizes on the grid (every starter symbol); the library (use, refusals, misfits, box_like); library files; a device drawn on a sheet (fixed pins, exits, Size, stored, back to the box); a built-in connector on its spot; the editor (checklist, line tool, turn on the pin grid, undo, save); the dialogs and the device page; Claude Code (create / use / get_symbol picture / refusals / set_symbol); a version 33 file. Suite 785.

**Hand test list:** `Test Lists/Phase 11e-2a Drawn Symbols - Hand Test List.md` (S1–S6, L1–L4, E1–E6, P1–P9, C1–C3).

### Built — part 2b: correcting views, Import DXF, the New Device flow, pictures (2026-11-15)
No schema change (34).
- **Correcting a view:** Views tab → **Edit…** (or double-click) opens the editor in view mode (`SymbolEditor(view=True)`: only the line tools; the side panel says how many lines and the size). `part_views.view_as_drawing` gives the lines as polylines and, for a top view, its attach point as the pin **"segment"** (moved by dragging, its direction by double-click, never deleted); `symbol_drawing.flattened` turns what was drawn back into lines (curves flattened 100 × finer than Qt does for pixels — a circle is not an octagon); `part_views.save_view_drawing` stores them from (0, 0) again with the new size and attach point. Undo step "Edit View"; open sheets follow.
- **Import DXF…** in the editor (`cad/dxf_import.py`, ezdxf, no Qt): LINE, LWPOLYLINE / POLYLINE, ELLIPSE, SPLINE (as polylines), CIRCLE, ARC (DXF counter-clockwise y up → clockwise y down), TEXT / MTEXT, INSERT taken apart; hatches, dimensions, images … counted and named; inch drawings × 25.4; y turned down; moved to (0, 0); at most 5000 shapes. The shapes come in selected, one undo step; a view takes no texts.
- **Library → New Device…** (`dialogs/new_device_dialog.py`): one window, steps General → Pins → Built-in connectors → Attached cables → Views → Symbol on the left, Back / Next / Finish. **Each step shows what the device has so far and opens the existing dialog** (ComponentDialog, PinTableDialog, PartsDialog, Import from STEP, the Symbol drop-down and Draw…) — the dialogs are not rebuilt as pages, so the rules stay the same; New Connector… / New Cable Type… make a missing part in place. The device exists from step 1 (the later steps can also be done on its page); the whole flow is **one undo step** "New Device".
- **Pictures in the Changes panel** (`op_base.Change.picture` = ("symbol", name) | ("views", part name); `ai_changes_panel.change_icon`): import_views, copy_views, create_symbol, set_symbol and use_symbol lines show the part's first view or the symbol, 64 px, drawn from the library when the panel shows them.
- **Tests:** `tests/test_drawn_symbols.py` + 5 (17): a DXF made with ezdxf (kinds, the arc's angles, closed polyline, block, hatch skipped, a bad file); importing it into the editor and undoing; a view corrected (line deleted, segment point kept and moved, a circle stored finely, an empty view refused); the New Device flow (no step before the device, the summaries, the symbol list); the pictures. Suite 790.

**Hand test list:** `Test Lists/Phase 11e-2b Views, DXF and New Device - Hand Test List.md` (V1–V5, D1–D4, N1–N9, C1). **Phase 11e complete** (hand tests open); next 11d.

---

## 164. Phase 11d — The Company Frame, Drawn in the Editor (Decided; Part 1 Built)

*Discussion — no code changes.* Builds on §156 point 2 (a company's own frame with 11d), §159 / §161 (the standard title block and the bottom strip), §163 (the symbol editor) and the proposal `MD files claude/Phase 11d Proposal - DXF Export and Company Frame.txt` (12 points, never answered: the user had asked for 11e first).

**The user (2026-11-15):** after the revised plan — the frame drawn in the editor instead of imported from a DXF with placeholders; 11d-1 the company frame, 11d-2 the DXF export — "Start 11d-1, I am still not sure about 11d-2."

### Decided
1. **Two parts.** **11d-1: the company frame** — built now. **11d-2: DXF export — open**: not decided, not built (the user has never exported or imported a DXF; proposal points 1–6 stand as the plan if it is wanted).
2. **A company frame is drawn in the editor** (a third mode beside symbols and views), not imported with placeholders: the same line tools, a **Field** tool with the title block's values, **Import DXF…** as a starting point for a frame that arrives as a file. Not chosen: DXF import with `{KEY}` texts written by a CAD department as the only way.
3. **What a company frame holds** (proposal point 7, option C): a **title block** drawing (required), placed in the bottom right corner of the drawing area on every sheet size; and, optionally, a **border** per paper size (A4 … A0) — the frame line with the company's zones — which replaces Dendrite's border on sheets of that size. Sheets of other sizes (harness tables) keep Dendrite's border with the company's title block.
4. **Zones** (point 8): a border says how many columns and rows it has and where its drawing area is; port references ("3.F8") and "nothing under the title block" follow them. Typed, starting from Dendrite's own rule.
5. **Fields** (point 9): the title block's values — company, project, project number, customer, vehicle type, standard, title, sheet, sheet of, sheet count, revision, scale, sheet size, drawn / checked / approved by and their dates, status, print date, and the revision table's rows `{REV1}` `{REV1_DATE}` `{REV1_CHANGE}` `{REV1_BY}` … (1 = the latest). A text can be given a width it must fit: longer values are squeezed to 60 %, then cut with "…". The logo: drawn into the frame, or a rectangle marked as the logo's place.
6. **Where it lives** (point 11, option C): in the project (it travels with the file), chosen as a third title block layout — *Standard / Bottom strip / Company frame* — for every sheet that shows a title block; Preferences can hold a default frame that new projects start with.
7. **Outputs:** on screen, in PDF and print (and in the DXF export, should 11d-2 be built).
8. **Claude Code:** no new tools; the fields it fills today fill the frame.

### Built — part 1: the company frame (2026-11-16)
Schema version **35**.
- **`database/company_frames.py`** (Qt-free; table `company_frames`, project settings `title_block_layout` = "company" and `company_frame_id`): a frame = a **block** drawing (symbol shapes, kept from (0, 0)) and **borders** per paper size key ("420x297": drawing in page mm, columns, rows, drawing area). create (the block starts as `standard_block()`), rename, duplicate, delete (a project using it goes back to Standard), `save_block`, `set_border` (refused when the drawing area is outside the page or smaller than the block), `remove_border`; `chosen()` / `use`; **`frame_of(w, h)`** — the sheet frame with the company border's zones where there is one (`sheet_zones.Frame.area`), else Dendrite's — now used by the scene, `net_queries` port references and `revisions`; `block_rect` (bottom right of that drawing area); `field_values(sheet)` (the title block's values, sheet size, status, print date, `REV1…REV8` with `_DATE` / `_CHANGE` / `_BY`, 1 = the latest); `known_field` / `unknown_fields`; `standard_block()` (the ISO 7200 block and a three-row revision table as a drawing, 180 × 64 mm) and `standard_border(w, h)` (Dendrite's frame as a drawing) to start from; portable form; **the default for new projects** in Preferences (`set_default`, `apply_default` from `ProjectModel.new_project`).
- **`title_block.py`:** layout `COMPANY`; `layout()` is "company" only while the chosen frame exists; `layout_choices()` / `layout_choice()` (keys "standard", "strip", "company:<id>") for the two choosers (Sheet → Title Block…, Revision Settings); `set_layout("company:<id>")`; `block_rect` and `sheet_cells` (no cells: drawn from the frame).
- **The model** (`models/symbol.py`): a text's `mw` (the width it must fit), a rect's `logo`. `symbol_drawing.fitted` / `paint_text(max_width)`: squeezed sideways down to 60 %, then cut with "…".
- **The scene:** `set_title_block(…, company)` — `company_frame` = {block, border, values}; `_draw_company` paints a drawing with the fields filled and the logo in its rectangle; the block instead of the cells, the border instead of the generated frame (where the sheet's size has one; frame / title block still switchable per sheet); `title_block_rect` and `frame` follow. PDF and print come from the scene.
- **The editor's frame mode** (`SymbolEditor(frame=True)`): no Pin / Connector Spot; the Field tool and the text dialog offer the frame's fields; "Fits into"; a rectangle's "The project's logo goes into this rectangle"; the side panel lists the fields used, unknown ones first in red; Save asks about unknown fields; room for a whole page, zoom out to 0.3 px / mm; Import DXF… as for symbols.
- **Project → Company Frames…** (`dialogs/company_frames_dialog.py`): New…, Duplicate…, Rename…, Delete, Import… / Export… (.dhframe), Edit Title Block…, Add Border… (A4 … A0 landscape, starting from Dendrite's frame, then the Zones dialog), Edit Border…, Zones…, Remove Border, Use for This Project / Stop Using, Default for New Projects. Undo steps; the open sheets and their port references follow.
- **Left for later:** the DXF export (11d-2, not decided); borders for sizes other than A4 … A0; a frame's own portrait borders.
- **Demo:** `scripts/add_phase11d1_demo.py` → `Phase 11/testProject/Phase11d1Demo.dhelms` (the 11e-2 demo afresh): frame "ACME" (the standard block with a company line above, an A3 border with 10 × 6 zones), not in use yet.
- **Tests:** new `tests/test_company_frames.py` (8): the standard drawings; a frame in the project (block rect, values, a block of its own, unknown fields, a border's zones and refusals, back to the built-in layouts, delete); the sheet draws it (and the block's edge is painted; block off, border on); a text fitting its width; the default for new projects and the portable form; the editor's frame mode and the dialog (use, borders, zones, import); the layout choosers; a version 34 file. Suite 798.

**Hand test list:** `Test Lists/Phase 11d-1 Company Frame - Hand Test List.md` (U1–U9, E1–E7, B1–B4, F1–F3).

### Custom fields, and borders for any page size (2026-11-16)
Schema version **36**. **The user**, on the limits of part 1: "7. Add custom fields." and "if I can create custom borders and title blocks per sheet size, why can't I create a border for A3 portrait or a 1.5 m × 7 m custom harness sheet?" — there was no reason: a border is stored for one exact size, only the dialog's list was short. (Answered too: the Bottom strip layout stays; a company frame is a third layout beside it. One title block per frame serves every size; only borders are per size.)
- **Custom fields** (`company_frames.CustomField`, `custom_fields` / `set_custom_fields`, `custom_values` / `set_custom_values`, `all_fields`; project settings `custom_fields`, `custom_field_values`; `sheets.custom_fields_json`): a name (capital letters, digits, _; not one of Dendrite's own), a label, and **a value per sheet** (a drawing number) or one for the project (a department). `field_values` and `known_field` include them; the frame editor's Field list ends with them. Sheet → Title Block… has a **Custom fields** box with their values and **Define Fields…** (`CustomFieldsDialog`).
- **Borders for any page size:** `border_sizes()` — the standard papers landscape and portrait, and every size a sheet of the project has; `size_label`, `key_size`; Add Border… lists them, the borders list shows any size. A drawing may now be up to 20 m (`models/symbol.py`), the editor zooms out to 0.03 px / mm. A border still fits exactly one size.
- **Tests:** `tests/test_company_frames.py` + 3 (11): custom fields (names, refusals, per sheet / project, the dialogs, the editor's list), a border for 7000 × 1500 and A3 portrait, a version 35 file. Hand tests C1–C3, S1–S2 added to the list.

## 165. Hand-Test Fixes for 11a and 11b (Built 2026-11-16)

**The user** worked through the 11a Title Block and 11b Revisions lists (2026-11-16).
- **Release Revision had no visible tick boxes** (11b R2, N5: "I can not tick to mark more sheets"). The sheet column used a table cell's own check mark — the only one in Dendrite — and macOS 27 does not draw it. Now an ordinary tick box (`QCheckBox`) in each row with the sheet's name as its text; ticking selects the row, so its changes are shown. (An "&" in a sheet's name is doubled for the box, which would otherwise take it as a shortcut marker.) `ReleaseDialog.set_checked` / `checked` unchanged.
- **Project Settings listed wires in the History panel** (11b C5). After the dialog Dendrite re-checks every wire (limits, lengths); the step read its description from those rows. The dialog now collects what was changed (`changed_words`, compared with what its boxes showed when it opened, so a default written down for the first time is not named) and the step says it: "Project Settings — project number, customer".
- **Renaming an item from the Device Tree** (11b C2): it could not be done (the list was wrong). **The user:** "add rename from Device tree yes." — right-click an item → **Rename…** (`DeviceTreePanel.item_rename_requested` → `MainWindow._rename_item`): the Properties panel's rule (`check_designation`), one undo step "Rename Item — X6 → X60", the sheets and the Properties panel follow.
- **A long title** (11a T5): the box stops at 80 characters, as decided in §159; an 80-character title is drawn at about 2.4 mm (instead of 3.6) and fits. **The user** chose to keep 80; the Title Block dialog says so under the box.
- **A sign that a sheet is locked** (11b L1; **the user:** "Dont use some cartoonish pad lock. Use something in line of how connectors symbols look like in the device tree."): `theme.tree_icon` kind `locked` — a lock in the icons' thin line style, alone (drawn inside the sheet's outline it was a blob at 16 px, and the two kinds of sheet looked alike). `SheetListPanel.set_locked(ids)` swaps the row's icon (the Classic look, which has no drawn icons, adds "(locked)"); `SheetPane.set_locked(view, on)` puts the lock on the tab and a line into its tooltip; both from `MainWindow._show_revision_marks`.
- **Tests:** `tests/test_revisions.py` + 4: the tick boxes, the Project Settings step's text, the lock sign, the rename. Retests R2b, N5b, C2b, L1b, C5b added to the 11b list, T5b to the 11a list.
- **Retested by the user, 2026-11-16:** all passed; the 11b list is complete, the 11a list but for A1–A2 (Claude Code, skipped). Open wish (R2b): a change text per sheet when several are released at once — not decided.

## 166. Release Revision: a Change Text per Sheet (Decided and Built 2026-11-16)

**The user** (hand test 11b R2b): "When multiple sheets are ticked to be released I can only write one change that goes to all the sheets … Often it would be the same change but sometimes it will be different changes." Options put: (1) a Change column filled from the box below and overtyped per sheet, (2) only the column, (3) as it is. **Decided: 1** ("As recommended").

### Built
- **`ReleaseDialog`:** the list has a **Change** column (the count column is now "No. of changes"). What is typed in the "Change:" box below goes into every **ticked** row not typed in by hand (unticked rows stay empty — the user, hand test R8: "it should appear only in the selected sheets") — as "Released as" does; a row's cell overtyped keeps its own text (emptied: it follows the box again); at most 200 characters. Release writes each ticked sheet's own text; a ticked sheet without one is refused ("… : say what changed"). `set_change(sheet_id, text)`, `changes()` for tests. Nothing changes for one sheet or the same text for all.
- **Tests:** `tests/test_revisions.py` + 1. Hand test R8 added to the 11b list.

## 167. Hand-Test Results for 11c-1: the Export's File Name (Built 2026-11-16)

**The user** worked through the 11c-1 PDF and Printing list (2026-11-16; T4 not done, L4 and P3 skipped).
- **E3 — "I like the auto generated name for the export, but I need to be able to change it if needed."** `SheetOutputDialog` has a **File name:** box under the folder: the proposed name (`proposed_name()`, as before) follows the choices until the user types; a typed name stays (made file-name safe, ".pdf" added), **Automatic** or emptying the box brings the proposal back; not remembered between openings. `file_path()` uses it; `set_file_name` for tests. Export Publication (the menu) keeps its automatic name.
- **L2 / L3 — long pages in Skim** (tested on a 10 m × 1 m sheet): the UserUnit file is shown as 5 m × 0.5 m (half size, like Chrome and QtPdf), the real-size file as 10 m × 1 m. Both show the whole harness. The plotter test (L4) is still open; it decides the default.
- **F1 / F2** — the user's note "Exports as a 1:1 harness" on a passed test: not reproduced (a copy of the demo gives one A3 page at 20 %, one A0 page at 59 %); the user: the note was left by mistake, the tests passed.
- **Tests:** `tests/test_sheet_pdf.py` + 1. Hand test E7 added.
- **Retested 2026-11-16:** E7 passed. The 11c-2 list (package, port links, bookmarks, publications) was worked through the same day with no findings; N2 and N6 passed in a second go — the 11c-2 list is complete.

## 168. Phase 11f — The Mac App and Its Disk Image (Built 2026-11-18)

**The user:** "Can Dendrite be packaged as .dmg so I can install it? I have a project to do and I want to test it in the real world." Nothing in a project file changes; this is how Dendrite is delivered. Choices made without asking, as the usual ones for a first build on one's own Mac: PyInstaller (the most used, works with PySide6 and the OpenCASCADE package); signed on this Mac only ("ad-hoc"), no Apple Developer ID; Apple Silicon only (this Mac). Added beyond the request, because an installed Mac program is expected to do it: a double-clicked .dhelms file opens in Dendrite.

### Built
- **`scripts/build_mac_app.sh`** → `dist/Dendrite HELMS.app` and `dist/Dendrite-HELMS-<version>.dmg` (the app and an Applications shortcut to drag it onto; about 280 MB, the app about 700 MB installed, most of it Qt and OpenCASCADE; about 3 minutes). The recipe is `packaging/DendriteHELMS.spec`: every `app` module (many are imported only when used), the seed library, the 3D view's QML file, reportlab's fonts, the whole `OCP` package, uvicorn for AI access; pytest, Ruff, Pyright left out. `requirements-build.txt` pins PyInstaller. `build/` and `dist/` are not committed.
- **`app/utils/installed.py`:** `is_installed()`, `program_command(...)`, `step_worker_command(...)`, `save_folder()`. The installed app has no separate Python, so it starts *itself* for its helpers: **the STEP reader** is `Dendrite HELMS --step-worker <model> <result>` (handled at the top of `app/main.py`, before Qt is loaded), **Open Project in New Window** starts the app again with `--new-window`. Export Component Library's save box starts in Documents, not inside the app.
- **Finder:** `app/main.py` `FinderFiles` catches macOS's file-open message (that is how a double-click arrives, not as a file name on the command line). Before the window is ready the file waits and opens instead of the start window; later `MainWindow.open_from_finder`: here when no project is open (the start window closes), in a new window when another project is open, this window to the front when it is that project. The app's Info.plist declares .dhelms (`com.dendritehelms.project`) with the icon.
- **Icon:** `scripts/make_app_icon.py` → `resources/AppIcon.icns`: a trunk branching to four connectors on a dark blue tile.
- **Preferences and recent projects** are the same for the installed app and `python app/main.py` (the same macOS preference file). A project saved by a newer Dendrite is refused by an older app with a message (migrations, unchanged); the file is not touched — rebuild the app after updating.
- **Checked:** the built app read a STEP sample as the STEP reader (6 views, 3D model) and ran off screen with a copy of the 11e-2 demo without errors. **Tests:** `tests/test_mac_app.py` (7): the commands from source and installed, main.py as the STEP reader, Finder files waiting and going to the window, the three cases of `open_from_finder`. **Hand test list:** `Test Lists/Phase 11f Mac App - Hand Test List.md`.
- **Found in use, 2026-11-18** (the user: "Why cant I tick 'change components that are alredy there' once a claude session is connected to dendrite?"): in Tools → Connect Claude Code…, that box was indented with a style-sheet margin. With the Mac look the margin moved only the *clickable* area 22 px to the right — the box stayed drawn at the left edge, so a click on the box did nothing and only a click on its words ticked it (the user's preferences showed it had been switched on). Nothing to do with Claude Code being connected. Now indented by space beside it in the layout; `test_the_switches_in_the_connect_window` checks that every box in the window answers a click on the box itself and has no style sheet. Hand test W9.

## 169. Phase 11g — Claude Code Rearranges Sheets; Test Contacts (Decided and Built 2026-11-18)

*Builds on §149–§155 (Claude Code reads and changes the project; §153: new items placed automatically, no clean path refused; §152: deleting sheets not offered), §137 (mating pin for pin, the Mates with list), §141 (a device's parts are child items).*

**Where it came from:** `Dendrite_MCP_fixes.md`, written by the Claude Code session that drew the E30 cluster tach bench test (`E30_Cluster.dhelms`, sheet "Tach bench test") through the MCP tools on 2026-11-18; the user: "Read Dendrite_MCP_fixes.md. Feedback from a project." Every claim in it was checked against the code and holds. Answers: "4. and 5. are now decided", "1. 2. 3. as recommended", and for 6 "All as recommended".

**Fixed straight away (the file's item 3, a data loss):** `library_operations.set_pins` overwrote a pin's name, gender and type with defaults when only one of them was sent ("KL1 engine speed (tach in)" became "Pin 7" when only genders were sent). Now an existing pin keeps every field not named in its dict; `null` or `""` resets one. Test: `test_set_pins_changes_only_what_is_sent`.

### Part 1 — rearranging a sheet without starting over
1. **Moving placed items: a "move items" operation (A).** The place in the user's terms: a frame zone ("B7"), columns ("7–8", with rows optional), beside an item ("right of A2", gap; left / above / below), a sheet position, or a shift. The items move as one block with their families (a device's parts, mated pairs), keep their layout, snap to the grid; refused when the target overlaps anything, naming it. `place_item` takes the same place. Not chosen: B, positions and shifts only. Later: align and distribute.
2. **Wires when items move: keep the connections, draw only the lines again (A).** Wire IDs, nets, net names and wire properties never change. The moved items' wires are routed again automatically; a separate re-route operation for a sheet, wires or items' wires; also after a symbol change moves pins (`use_symbol`, `set_symbol`). A wire with no clean path is left as a move by hand leaves it and named in the answer and the rule check (WIRE_OVERLAP) — **this relaxes §153 point 3 for wires that exist; a new wire from `connect` is still refused without a clean path.** Not chosen: B, one stuck wire cancels the change set.
3. **Seeing the sheet: a picture and positions (A).** A sheet (or zones of it) as an image, as `step_views` returns; each item's box in sheet mm and its zones, and where each connector pin is drawn, in `get_item` / `list_items`. Not chosen: B, positions only.
5. **A built-in connector that is not drawn.** **The user:** "C2 is correct to be part of the instrument cluster just like C1, it just does not have to be placed on the logical sheet, it still needs to be under the Device in the device tree." So the library part stays as it is; the refusal of `set_device_parts` on a placed device stays (the earlier options — the library change reaching placed items, or the library alone — dropped). For Claude Code: **remove from sheet** (an item's drawing off a sheet, the item stays, grey in the Device Tree, in the BOM), **place again** (an item on no sheet, at a place as in 1), and **leave out when placing** ("place E30-INSTRUMENT-CLUSTER, leave out C2"). By hand, deleting a part's symbol alone and Device Tree → Place on current sheet should already do this — to be checked while building.

### Part 2 — mating, test contacts, smaller items
4a. **"Mate" and "unmate" operations** for ordinary connectors: what the drag does (snap, the Mates with list checked, nets through the pair).
4. **Test contacts.** **The user:** "a special library part named Test leads that can have different miss matched pins in its cavities becasue for testing 'everythign is allowed' … mates with every connector in the library … Maybe it would make sens that the test leads pins move independently on the logical sheet? This would give the ability to Dendrite to export a BoM for test harnesses"; then: "Under the term 'test leads' I ment individual test pins(molex, faston, etc.) or aligator clips, or banana jacks … They dont have to have a length assigned in the library." And: "I would still be able to draw a harness that in this case is a test harness and export it as a drawing and as a BOM?"
   - 4.1 **A library part is one kind of test contact** (part number, manufacturer, description; no length). Placing asks "How many?": 4 gives a set TP1 with contacts TP1.1–TP1.4, each its own small symbol moved on its own. Mixed kinds: two sets. Not chosen: a fixed set as one part.
   - 4.2 **A contact goes on any pin of any connector** (built-in ones too), any gender, any number — nothing checked; its tip snaps onto the pin and the nets join (the pin table mated connectors use). A contact on no pin: a note in the rule check. Not chosen for now: a device's own pins.
   - 4.3 **Assigned to a harness like any item:** in its Device Tree, on its harness sheet (the wire's end drawn as the contact, labelled where it goes on, "TP1.2 → A2-C1:7"; the length is the segment's, as for any wire), in its drawing and BOM (a "Test contacts" section) and wire list. Contacts in no harness: a "Test material" list. A harness without test contacts looks as today. Not chosen: never in a harness BOM.
   - 4.4 **Named "test contact"** in Dendrite and the glossary. Not chosen: test lead (suggests a wire with a length), test pin.
   - 4.5 **Designation letters TP** (test point); a library part can set its own.
   - Not a rewrite: connectors, mating and Mates with lists stay as they are; a new kind of item built from a parent with child parts (§141) and pin-to-pin net joining (§137). Needs a new file version.
6. **Smaller items:** 6a a "no clean path" refusal names what blocks it ("every route crosses Q1 or runs along W004"); 6b renumber wires for Claude Code, by the Rename Wires dialog's rules (pattern, order, unique per harness, conductors kept); 6c the "no free space" message says why (a box of n pins without a drawn symbol) and what helps (a drawn symbol, a bigger page, leaving out built-in connectors); 6d **Claude Code may delete an empty sheet** only (refused naming what is on it; §152's reason kept). Later: 6e waypoints for `connect`. Dropped: 6f keeping a net's name after its wires are drawn again (2 makes it unnecessary).

**Order:** Part 1 (1, 2, 3, 5), hand test; then Part 2 (4a, 4, 6).

### Built — 11g-1, part 1 (2026-11-18)
- **`app/windows/ai_layout.py`** (new; registers its operations in `ai_drawing.WINDOW_OPERATIONS` when loaded):
  - **`move_items(items, to, reroute?)`** — `to`: `{"zone": "B7"}` (the group's top left 3 mm inside the zone), `{"columns": 7 | "7-8" | [7, 8], "rows"?: "A-D"}` (**the least shift that brings the group inside**, refused when it is wider / taller), `{"right_of" | "left_of" | "above" | "below": item, "gap_mm"? (15), "align"? centre | top | bottom | left | right}`, `{"x_mm", "y_mm"}` (the group's top left), `{"dx_mm", "dy_mm"}`; one kind per move (`offset_for`). What moves: each item's device (`_root`), the device's parts, mated partners and theirs (`_unit`, `matings.sheet_pairs`), as one block; the offset rounded to the snap grid. Refused when a moved body would leave the frame, lie on the title block, or overlap another item, a wire not ending on it, a net label or a sheet port — all named (`_move_refusal`). Done with the window's own `MoveSession` (as dragging: wires with both ends moving keep their shape, the others stretch) and `_on_selection_moved`; then the stretched wires are routed again (`reroute` "moved"), or every wire ("all"), or none.
  - **`reroute_wires(sheet? | wires? | items?)`** and `_reroute`: each wire drawn again pin to pin with `ai_drawing._route` (shortest first, each new route an obstacle for the next; the wires being re-routed are taken out of the way first); only the points change (`update_wire_segment_points`), so wire IDs, nets, names and properties stay. Left as they were and named: no clean path, a wire ending on a sheet port / junction / loose end, a wire carrying a junction, a cable conductor; an item's own pre-wired leads are skipped silently. Net labels on a re-routed wire go onto its longest leg that runs their way, a little in from its start (`_label_spot`).
  - **After `use_symbol` / `set_symbol`** (`ai_drawing.SYMBOL_CHANGES`): on every unlocked logical sheet with such a device, the wire ends follow the pins (`_follow_pins`) and the wires on its pins are routed again (`reroute_after_symbol_change`); the change's line says so.
  - **`remove_from_sheet(items, sheet)`** — the window's `_delete_placements`: a device with its parts, a built-in connector alone stays its device's part (grey in the Device Tree, in the BOM); refused when wires end on it (named); mated partners left are named. **`place_again(item, sheet, to?, near?)`** — an item drawn nowhere; a part goes back onto its device's border (`parts_placing.place_parts`, which places the parts not drawn anywhere).
  - **`place_item(…, to?, leave_out?)`** — `to` as move_items; `leave_out` names built-in connector slots ("C2" or "A9-C2"): placed, then taken off again, still parts.
  - **Reading:** `layout_on` / `layout_of` — per logical sheet each item's body box in sheet mm, its zones ("B7–E8") and, for connectors and devices, every pin's position, from scenes built as for printing (`MainWindow.print_scenes`, so the user's open sheet does not change); **`get_item` has `layout`** (with pins), **`list_items` has `layout`** (box and zones). **`get_sheet_image(sheet, zones?, items?, width_px?)`** (new read tool) — the sheet, a zone range or the area around items, rendered as printed, with the area in mm and mm per pixel.
- **The edit tool's text** has a paragraph on rearranging ("never delete and redraw items or wires to tidy a sheet").
- **Found on the way — a PySide6 6.10.2 fault:** `item.parentItem()` on a top-level item of a scene hands the item to Python, which deletes it as soon as nothing refers to it — calling it in a loop over `scene.items()` emptied the sheet (13 items → 1). `ai_drawing._occupied` did that for labels, ports and junctions when Claude Code placed an item (unnoticed, since the sheet is rebuilt after). Now by type only; no `parentItem()` on scene items anywhere in `app/`. Test: `test_looking_for_free_space_leaves_the_drawing_alone`.
- **Checked on copies:** the 10c demo's "Power & Signals" (X3 and X7 into columns 7–8, K1 to zone D3; a move beside F1 refused because F1's wire and label are there — nets and wire IDs unchanged; pictures looked at); the new demo's whole hand-test flow.
- **Demo:** `scripts/add_phase11g1_demo.py` → `Phase 11/testProject/Phase11g1Demo.dhelms`: the 10a project with a crowded sheet "Bench test" (A20 CLUSTER-DEMO with built-in C2 over its pins 4–6, G20, R20, R21, Q20, X20; W147–W153; G20:+ to A20:4 finds no clean path until C2 is taken off).
- **Tests:** new `tests/test_ai_layout.py` (10): a zone keeps the wire; columns and rows, beside, a shift; refusals; a part moves its device; re-route keeps names and leaves a stuck wire; take off and place again; leave out and place into a zone; positions and pictures; wires follow a symbol change; free-space search leaves the drawing alone. `test_ai_drawing` / `test_ai_access` list the new operations and tool. **Hand test list:** `Test Lists/Phase 11g-1 Rearranging with Claude Code - Hand Test List.md`.

### Built — 11g-2, part 2 (2026-11-18)
**The user:** "I will test later, start part 2 of 169". Built in two steps.

**2a — smaller items and mating** (all in `app/windows/ai_layout.py` / `ai_drawing.py`):
- **6a** `ai_drawing._route` keeps what stopped each candidate route (item bodies by designation, the wire it would lie on); `_blockers` names the most frequent among the shortest routes: "No clean path from G20:+ to A20:4 on Bench test: the shortest routes are blocked by A20-C2." A route back through the wire's own end item is not named; a sibling part of the same device is (the E30 case: C2 over the cluster's pins).
- **6c** `_no_room`: a device with no drawn symbol says it is drawn as a box of n pins and what helps (a drawn symbol, a bigger page, leave_out); others "making room (move_items), or another sheet".
- **6b** `renumber_wires(harness? | sheet? | wires?, start?, prefix?, digits?, order?)` with the Rename Wires dialog's pure functions (`rename_ids_dialog.wire_items / order_items / pattern_names / clashes`, `wires.rename_wires`); own IDs and conductors keep theirs unless named; no start: 1, or the next free number in the harness.
- **6d** `delete_sheet(sheet)` — only with nothing on it (items, harness nodes, wires, labels / ports, junctions, segments) and never released; the window's `_delete_sheet` (one undo step). The edit tool's "not possible" line says so.
- **4a** `mate_items(connector, onto, join?)`: a built-in connector stays and the other moves; Mates with checked (`matings.allowed`), same pin set, the moving one turned or mirrored until `faces_meet`, refused when the place is taken (`_move_refusal`, the counterpart's unit ignored) or when test contacts sit in either connector's cavities; names that differ are refused unless join (each takes the name on `onto`, as the drag's "Connect"). The move is the shared `_shift` (as dragging; stretched wires routed again). `unmate_items(connector)` pulls the free side 10 mm straight back (`UNMATE_DISTANCE_MM`).

**2b — test contacts** (schema version **37**):
- **Library:** `component_type "test_contact"` (`models/component.py` `CTYPE_TEST_CONTACT`, label "Test Contact", in `LIBRARY_TYPES`); designation prefix TP (`instance._DEFAULT_PREFIXES`); one pin "1". Database Editor: a Test Contact page (prefix, a note); Claude Code: `create_component` type "test contact".
- **`app/database/contacts.py`** (no Qt): `make_contacts(parent, n)` — children TP1.1 … (part_role "contact", part_slot "1"…, the set's section / harness); `contacts_of`, `sheet_links` / `set_sheet_links`, `linked_pins`, `where_on` ("A2-C1:7"), `loose_contacts`, `loose_contact_drc` (**TEST_CONTACT_LOOSE**, warning), `test_material`. **Table `test_contact_links`** (sheet, contact placement, target placement, target pin) — `_migrate_to_37`.
- **Placing:** the place dialog asks **How many?** (1–99, 4 to start; `InstanceDialog.contact_count`); the set has no symbol of its own (as a cable assembly: `_put_on_sheet` → `parts_placing._place_test_contacts`, a column 8 mm apart).
- **Drawing:** `PlacementItem.is_test_contact` — a 6 mm lead from its pin (round, where the wire goes) to an arrow tip; designation above, "→ A2-C1:7" below (`contact_on`). Dragged, the tip snaps onto the nearest connector face it points into (`_snap_contact`, any connector, pin, gender). **`app/canvas/contact_links.py`** works out the links from the drawing with the matings (`wire_links.sync_wire_links`), stores them, notes "TP1.1 on X20:2." / "… off its pin.".
- **Nets:** `matings.pin_aliases` joins each contact's pin with the pin it sits on.
- **Lists:** harness BOM category **"Test contacts"** (`report_queries._test_contacts`, pieces "TP1.2 → A2-C1:7"); **`test_material_bom()`** — the Project Navigator's BOM choice "Test material — test contacts in no harness" (only when there are some), a "Test Material" worksheet in the Infrastructure workbook, Claude Code's bom kind "test material". Wire ends read "TP1.2 (on A2-C1:7)" (`wire_type_queries._end_labels`).
- **Harness sheets:** contacts (not the set) are offered and placed like connectors (`placeable_connectors`, `add_connector_node`), drawn by `HarnessNodeItem` as a lead with its tip and "→ A2-C1:7" (or "… — on no pin"); HARNESS_CONN says "Test contact TP1.1 is in this harness but not on its sheet."
- **Claude Code:** `place_item(…, count?)` for a set ("Placed TP1 (MX-064-TP) on S: 2 contacts TP1.1–TP1.2"); **`put_contact(contact, pin)`** — turned to point into the cavity (pointing left: mirrored, so its texts stay readable), refused on a mated connector ("… its cavities are taken"). Moving: a contact moves alone (`ai_layout._root`), contacts sitting on a connector go with it (`_unit`).
- **Found on the way:** the module was first named `test_contacts.py`, and the test run collected it as tests — renamed `contacts.py` / `contact_links.py`. A contact turned 180° drew its texts upside down — `put_contact` mirrors instead.
- **Checked:** the whole hand-test flow on copies of the demo (texts copied into the list, pictures looked at); `file-upgrade-checker`: 43 project copies open at version 37; `screenshot-checker`: the Test Contact page, contacts on the sheet, the harness node and the Test material BOM as expected — two fixes from it: a contact's texts now sit at its wire end, clear of the connector's pin numbers, and the BOM's Name column widens when a line is opened (pieces "TP1.1 → A20-C2:1" were cut off). Full suite 840 passed, Ruff and Pyright clean.
- **Demo:** `scripts/add_phase11g2_demo.py` → `Phase 11/testProject/Phase11g2Demo.dhelms` (the rearrange demo + X21 CL-AUX-4F mating A20-C2, test contact parts MX-064-TP and CROC-RD, a set TP1 of four, harness TH1 with its empty sheet, an empty sheet "Spare").
- **Tests:** `tests/test_ai_layout.py` + 5 (mate / unmate, renumber, delete an empty sheet, blockers, no room), new `tests/test_test_contacts.py` (10). **Hand test list:** `Test Lists/Phase 11g-2 Test Contacts and Mating - Hand Test List.md`.
- **Item 8 of the feedback file (added to it later, the user: "Check again, there is more in Dendrite_MCP_fixes.md"):** `connect` could not wire to a splice — a splice has no pins until a wire drawn onto its dot makes a port, so 11 of 13 wires on the user's new bench sheet could not be drawn. Now `ai_drawing._pin` takes "S1" or "S1:<anything>" for a splice and `_end_hit` makes a new port at the free attach point facing the other end (the four on the axes first), as a hand-drawn wire gets one; `connect_across_sheets` too. A splice wire leaves the dot the way its port lies (`_exit`; a corner port the one of its two ways nearer the other end), so wires on neighbouring ports do not lie on top of each other. **Not refused past the part's max_port_count** (the file suggested it): as for wires drawn by hand, that is a rating the rule check reports ("Splice SP20: 4 wires, rated for 3."); only a splice with all 8 attach points used is refused. Test: `test_connect_to_a_splice` (three wires, one net, re-route keeps IDs and net). Hand tests C1–C3.
- **Items 9 and 10 (added to the file later; the user: "Check Dendrite_MCP_fixes.md"):**
  - **9a** `delete_wire` then `connect` in one change set failed ("No wire_segment with id …"): the open sheet still showed the deleted wire. `ai_drawing.apply` now draws the open sheet again after the operations that change what it shows (`DRAWING_CHANGES`: delete_wire, delete_item, separate_from_net, join_nets, rename_net, set_wire, rename_item, assign_items). Test `test_delete_a_wire_then_connect_in_one_change_set`.
  - **9b** small loops when a pin and a splice are close and in line: the 5 mm stubs crossed. `_routes` shrinks a stub to half the gap it points across, and two ends in line facing each other get the straight line first. Also, `_move_refusal` now compares drawn symbols only (`_obstacle`, as the router does), not the room kept for labels — a splice 10 mm from a pin was refused as an overlap. Test `test_close_and_in_line_goes_straight`.
  - **9c** a re-routed wire kept leaving its splice from the port where it was first drawn: `turn_splice_port` (with `splice_queries.move_port`) moves the port to the free attach point facing the other end before routing; its number and wire stay. Test `test_a_splice_port_turns_with_its_wire`.
  - **10** **`label_wires(sheet? | wires? | nets?, info?)`** — a show-only label (empty name, as the Wire Type tool drops: it shows the wire's net, and with info its wire ID and type) on each wire without one, on its longest leg a little in from the start (`_label_spot`), turned on a vertical leg; wires with a label are skipped and counted. **No "naming" option** (the file suggested one): since §126 a label only shows its net — renaming is rename_net. Lining labels up in columns (Align Labels) left for later. Test `test_label_wires`. Hand tests C4–C6.
  - **Not built, the user's choice (asked):** drawing typed wires in their colour; no terminal-group warning on device pins and splice ports.

## 170. Phase 11h — Wire Colours on the Sheet; Device Pins Without Terminals (Decided and Built 2026-11-18)

*From item 10 of `Dendrite_MCP_fixes.md` ("Related, in the same area"), put to the user as two choices.* **The user:** "All as recommended."

1. **Drawing wires in their colour: a View menu switch "Wire Colours", off to start with (A).** On, a wire with a wire type that has a colour (BN, RD, WH …) is drawn in that colour, with a thin dark edge so white and yellow stay visible; printing and PDF follow the switch. Nothing changes until it is switched on. Not chosen: B always in colour (existing sheets would change), C as it was.
2. **"No Terminal Group" warnings: splice ports never warn; a device gets a library tick "Wires end on its pins without terminals" (A).** Ticked (soldered, screwed, PCB parts), its pins do not ask for a terminal group; unticked devices (a fuse box with ring-terminal studs) still warn. Not chosen: B no warning on any device pin (a missing ring terminal on a stud would go unnoticed), C as it was.

### Built (2026-11-18)
- **Wire colours:** `app/canvas/wire_colours.py` — `CODES` (IEC 60757 two-letter codes; words such as "red" too; "GNYE" its first colour), `colour_of`, `enabled` / `set_enabled` (`app_settings("Appearance")`, key wire_colours), `apply(scene)` gives each `WireItem` its type's colour (`set_colour`), called when a logical sheet is built and after wires sync (a type changed). `WireItem.paint`: the colour inside a dark edge, only where it would otherwise be the plain wire colour (selection, hover, overlap red, harness conflict, HV keep theirs). View → **Wire Colours** (`MainWindow._toggle_wire_colours`, all open logical sheets). Prints and PDFs draw the same scenes, so they follow.
- **Without terminals:** device attribute `no_terminals` — the component dialog's Device page "Wires end on its pins without terminals", Claude Code's `set_component` field; `wire_type_queries._no_terminals` skips the Terminal Group check for such a device's pins and for test contacts (splice ports were skipped already).
- **Found on the way — data loss:** saving a device in the component dialog **replaced** its attributes with the four the page shows, so its built-in connectors and attached cables (§141) were deleted. The device, connector, splice and terminal pages now merge into the existing attributes.
- **Tests:** new `tests/test_wire_colours.py` (4): colour codes, colours only when switched on and kept when the sheet is drawn again, the tick, saving a device keeps its parts. Hand tests D1–D4 in the Test Contacts and Mating list.

## 171. Phase 11i — Test Contacts Drawn with Connector Pin Ends (Decided and Built 2026-11-18)

**The user:** "I would like to have normal female an male pin symbols for the test points the same as in normal connectors but still be distinguishable form the normal connectors." After three choices were explained: "As recommended."

1. **The symbol: a connector's pin end with a test-point mark instead of the spine (A).** The mating end exactly as a connector cavity's — a half-circle for female, a bar for male — so a female test contact on a male pin looks like a mated pair; no spine and no pin number, but a small open diamond (the usual test-point sign) where the wire attaches. Not chosen: B a one-pin connector with a dashed spine (easy to miss, reads as a real connector), C the pin end in a dashed box (room, busy).
2. **Colour: violet as well (A)** — used nowhere else (HV orange, overlap red, harness conflict magenta); the diamond still tells it apart in black-and-white prints. Not chosen: B black, the diamond alone.
3. **Gender: a choice on the Test Contact page — female, male, unspecified (A).** Unspecified keeps the arrow tip (clips, probes). Drawn only, never checked: a female test pin on a female cavity still snaps (§169: for testing everything is allowed). Not chosen: B always female.
Harness sheets, prints and PDFs use the same symbol.

### Built (2026-11-18)
`PlacementItem.contact_gender` (its pin's gender, else the part's attribute "gender") and `_paint_contact`: the lead from an open diamond (`_CONTACT_DIAMOND_MM`, where the wire attaches) to a connector's female half-circle (`_FEMALE_CAP_RADIUS`) or male bar (`_MALE_CAP_LENGTH` / `_MALE_CAP_WIDTH_MM`) with its tip on the mating face, in `_TEST_VIOLET` (#7A3DB8); unspecified: the arrow tip. The texts sit a little further off the lead, clear of the diamond. `HarnessNodeItem` draws the same on harness sheets. The Test Contact page has **Gender:** (Female / Male / Unspecified (clip, probe)); Claude Code's create_component / set_component take "gender". Demo rebuilt (it was made this session): MX-064-TP female, a new BANANA-4M male with a set TP2 of two, CROC-RD unspecified. Checked by pictures: a female test pin on A20-C2's male pin and a male banana plug in X20's female cavity look like mated pairs. Test `test_drawn_with_a_connector_pin_end`. Hand tests A12–A13.


## 172. Phase 11j — Built-in Connector Pin Names Inside the Device (Decided 2026-11-18)

**Where it came from:** `Dendrite_improvements.md`, written by the Claude Code session drawing the E30 cluster tach bench test: the ESP32 board A1's built-in headers A1-H1 / A1-H2 and the cluster's A2-C1 show only pin numbers on the sheet — "H2:5 means nothing at the bench; IO23 does." **The user:** "All as recommended. This would be phase 11i or?" — 11i is §171, so this is **11j**.

1. **Where: just inside the device's box, beside each pin (A)** — left-aligned at a left edge, right-aligned at a right edge, turned at the top and bottom; the outside stays free for wires, mated connectors and test contacts. Not chosen: B outside on the stub (collides with mates and test contacts).
2. **Switch: a tick per device in the library, "Show built-in connector pin names", off to start with (A)** — existing projects unchanged until ticked; Claude Code can set it. Not chosen: B one View menu switch, C both.
3. **Names that do not fit: cut with "…" at the box's middle, the full names in the tooltip (A)** — the box keeps its size, nothing moves; dragging the box wider gives the names more room. Not chosen: B the box grows to the longest name (placed devices, their connectors and wires would move).
4. **Devices with a drawn symbol: the same rule (A)** — names on the inward side of each built-in connector's spot. Not chosen: B box devices only.
Decided without asking: a pin without a name, or named only "Pin n", shows nothing; text 2 mm as a drawn symbol's pin names (`PIN_NAME_MM`); prints and PDFs follow (same scenes). Harness sheets do not apply: a device there is a reference box without pins. No file version change.

### Built (2026-11-18)
`PlacementItem.set_inner_names` / `_pin_names` / `_inner_width` / `_inner_name_rects` / `_paint_inner_names`: on a built-in connector (part_role builtin), each named pin's name in 2 mm text (`_INNER_NAME_MM`) on the inward side of its spine, ending 1.6 mm from it (clear of the box's pin circles) (`AlignRight` in the connector's own drawing, so it reads from the border inward on either edge — `_draw_text` keeps mirrored text readable; turned with the connector at the top and bottom), elided with "…" to the distance from the spine to the device box's centre; the connector's tooltip lists the full names; `boundingRect` includes them. `parts_layout.apply_inner_names(scene)` sets each built-in connector from its device's attribute **`show_builtin_pin_names`**, when a logical sheet is built. Device page tick "Show built-in connector pin names"; Claude Code's set_component field. Also: editing a component in the Database Editor now redraws the open sheet (`refresh_current_sheet`), so a tick or a gender shows at once. Checked by pictures (right and left edge, names cut at the middle). Demo `scripts/add_phase11j_demo.py` → `Phase 11/testProject/Phase11jDemo.dhelms` (A20-C2's pins named GND, IO23 TACH OUT, +12V KL15 SWITCHED SUPPLY, Pin 4; not ticked). Test `test_built_in_connector_pin_names_inside_the_device`. **Hand test list:** `Test Lists/Phase 11j Built-in Pin Names - Hand Test List.md`.

**Phase 11f–11i (2026-11-18):** the user: "Mark all of todays changes as part of Phase 11." and then "Do it as Phase 11f and onward." — **11f** the Mac app (§168), **11g** Claude Code rearranges sheets, mates, test contacts (§169: **11g-1** part 1, **11g-2** part 2 with items 8–10 of the feedback file), **11h** wire colours and devices without terminals (§170), **11i** test contacts drawn with connector pin ends (§171), **11j** built-in connector pin names inside the device (§172). Demo projects in `Phase 11/testProject/`: Phase11fDemo, Phase11fDemo2, Phase11g1Demo, Phase11g2Demo (scripts add_phase11g1_demo.py, add_phase11g2_demo.py); lists "Phase 11f …", "Phase 11g-1 …", "Phase 11g-2 …".

## 173. Phase 11k — Claude Code Deletes, Moves and Lines Up Labels; Pins Without a Gender (Decided 2026-11-19)

**Where it came from:** `Dendrite_MCP_fixes.md` section 11 (2026-11-18, the E30 cluster tach bench test): `delete_wire` on W005 and W010 left their net labels on the sheet as "?", and Claude Code could not delete or move a label; `label_wires` put labels on short vertical legs (S2 → R2:1, R2:2 → S1) over the splice's name and the next wire's label; ESP32-C5-DEVKIT-H1/H2, made with pin gender not given, was drawn with female cups. **The user:** "All as recommended, one thing to add if possible is for claude to align the labels somehow with some rule." — and for the added point: "As recommended."

1. **Labels on a wire Claude Code deletes: deleted with it (A)** — `delete_wire`, and `delete_item` for the cable conductors it removes; only a label that is then on no wire running its way (one still on another wire along the same leg stays); the change says "Deleted wire W005 and its label"; undo brings both back. Deleting by hand is unchanged (the "?" shows at once and can be dragged onto the new wire). Not chosen: B refused until confirm: true; C as before.
2. **`delete_labels(sheet, orphaned? | wires? | nets?)`** — the labels on no wire, on the wires named, or showing the nets named (decided without options).
3. **Both (C):** **`label_wires` picks a free spot** — clear of other labels, item names, splices and ports, on a leg long enough for the text, a lying label preferred — and **`relabel: true`** moves the labels already on the chosen wires by the same rule; **`move_label(wire, sheet?, label?, leg?, at?)`** puts a label at a spot along its own wire (leg "longest" or its number from the wire's start, at 0–1 along it), turned with the leg; it always stays on its wire. Labels placed by hand move only when Claude is asked to. Not chosen: A or B alone.
4. **A pin without a gender (neither the pin nor its connector has one): a plain line end (A)** — the stub thin to its end, no cup and no bar; such a pin mates with any pin when snapped; the same on every sheet, print and PDF. Existing projects: connectors with no gender anywhere look different (a correction); a connector with a gender on its Connector page keeps it, and the page no longer shows "female" for a connector that has none. Not chosen: B behind a View switch; C keep female.
5. **Lining labels up: labels on wires running side by side form one column (A)** — after `label_wires` / `relabel`, labels on parallel legs one above the other (or side by side, for vertical ones), close together as §93's columns count it, slide along their own wires to one shared x (vertical: y) that all of them can reach, clear of item names, near where the wires start; the §93 column forms (names on one line, the wire info in a second column). A wire that cannot reach it keeps its own spot. **`align_labels(wires, sheet?, to?)`** lines up the labels on the wires named — to the label on `to` (like right-click → Align n Labels to This One) or, without `to`, by the same rule. Not chosen: B a fixed distance from the pin (wires from different connectors would not line up; short wires crowd); C only align_labels.

No file version change.

### Built (2026-11-19)
- **`app/windows/ai_labels.py`** (new; `label_wires` moved here from ai_layout, registered in `ai_drawing.WINDOW_OPERATIONS` when ai_layout loads it):
  - `label_wires(sheet? | wires? | nets?, info?, relabel?)`: new labels are placed by `place_freely`. Each label takes its best spot from `_spots`, which samples every leg at 0.5 mm and scores a spot by whether the text fits on the leg, then its overlap, then whether it crosses another wire, whether it lies flat, and how far it is from the wire's start. The chosen spot must keep the label on its own wire. `line_up` (the column rule) runs after placing.
  - **What counts as in the way:**
    - a label's text, not its tick across the wire (`_text_box`; otherwise labels on wires 4 mm apart stagger);
    - an item's drawn symbol plus 3 mm and each text it shows plus 1 mm (`_item_boxes`), not the item's whole outline, whose empty room kept the column 20 mm off;
    - sheet ports.
  - `move_label(wire, sheet?, label?, leg?, at?)`; `align_labels(wires, sheet?, to?)` (with to, `SheetScene.align_labels` as the right-click menu; without, `line_up`); `delete_labels(sheet, orphaned? | wires? | nets?)`.
- **`net_queries.labels_only_on(segment_ids)`** (Qt-free): finds labels on those wires and on no other wire running their way there. `operations.delete_wire` and `delete_item` (for its cable conductors) delete them; the change text adds "and its label". Deleting by hand is unchanged.
- **Gender:**
  - `PlacementItem._pin_gender` gives "unspecified" when neither the pin nor the connector has a gender; it is drawn as a plain line to the mating face.
  - `faces_meet` refuses only male on male and female on female.
  - `mate_items` explains a refusal by gender only in those two cases.
  - The Connector page shows "unspecified" for a connector without the attribute.
  - Existing demo connectors all have a gender, so they look the same.
- **Checked in pictures:** the demo sheet before and after label_wires and relabel (one column, clear of X80's pin numbers, the hand label moved in), delete_labels orphaned, a male header mated onto one without a gender, delete_wire with its label. The `screenshot-checker` confirmed the plain ends, the cups and bars, the column and the mate.
- **Tests:**
  - in `test_ai_layout.py`: `test_labels_go_on_free_spots_and_line_up`, `test_relabel_and_move_label`, `test_delete_wire_takes_its_label_and_delete_labels`, `test_align_labels`;
  - in `test_placement_item_render.py`: `test_unspecified_gender_with_no_default_stays_unspecified` (replaces "falls back to female"), `test_a_pin_without_a_gender_mates_with_any`;
  - the edit tool lists the new signatures.
- **Demo:** `scripts/add_phase11k_demo.py` → `Phase 11/testProject/Phase11kDemo.dhelms`, sheet "Labels 11k".
- **Hand test list:** `Test Lists/Phase 11k Labels and Pins Without a Gender - Hand Test List.md`.

## 174. Phase 11l — A Data Menu; Symbol Layouts as a Tab of the Database Editor (Decided 2026-11-19)

**Asked (user, 2026-11-19):** "Database edditor together with the project navigator should be selectable form the main manu strip where File, Edit, View etc. are located. I know there is a keyboard shortcut but for someone that uses a mouse it will be much appreciated. Plan for a tool strip with icons (same style like the ones from the device tree but bigger) later on above the sheets and bellow the programs top window border." — "When the databse is opened, the items in the menu bar should be accesable in the same area as the Components, Terminal Groups, Module Library." — and, about connector designations not lining up with the part number (`scr_connectorText.png`), a request for solutions.

Before this, both windows were the last two items of View, and the Database Editor's own **Library** menu showed in the Mac menu bar only while its window was in front.

**Answers (user, 2026-11-19):** "1. As proposed but I dont like the "Window" name, there must be another term that combines the Database Editor and the Project Navigator. 2. B. Is better. … It is better to live inside the database eddiotr because then I have to move one window to see what is behind it but if I have one more window opened on top of the database editor then I have two windows open and blocking what is behind them. 3. Do nothing, I will try to align it as you proposed". The menu's name, asked separately: **Data**.

### Decided

1. **A Data menu.** It is the last menu: File, Edit, View, Draw, Sheet, Project, Tools, **Data**. It holds **Database Editor** (Cmd+D) and **Project Navigator** (Shift+Cmd+P). Both leave View; their shortcuts are unchanged. Not chosen: a "Window" menu (the user disliked the name); the two items at the top of View; Browse, Lists, Library as names.
2. **Symbol Layouts is a fourth tab of the Database Editor:** Components, Terminal Groups, Module Library, **Symbol Layouts**. The other Library menu items (New Device…, Symbols…, Import Library…, Export Library…) become buttons at the right of the tab row, so nothing needs the Mac menu bar. The Library menu stays as well; its Symbol Layouts… opens the tab. Not chosen: buttons only, with Symbol Layouts staying a separate window (two windows on top of each other block more of the sheet).
   - **Undo:** the window was one undo step for all it changed. In the tab, each change is its own named step ("Symbol Layout"), and the tab reads the layouts again after Undo / Redo.
3. **Designation and part number lining up: nothing is built.** The cause was explained: a designation "Centred on the anchor" keeps its middle in place while the name keeps its end, so their edges meet for one designation width only; and the preview shows a free-standing connector, not one built into a device (§142), whose standard texts start at the pin line and are mirrored on a device's left side. The user lines the texts up with the same alignment, anchor and X. Not chosen (can be raised later): a preview with real texts and a built-in sample, a separate layout kind for built-in connectors, a "keep in line with the designation" tick box.

### Planned, not built

- **An icon strip** under the window's title bar, above the sheets: icons drawn like the Device Tree's, larger. The Database Editor and the Project Navigator would be its first icons; what else goes on it needs its own short discussion.

No file version change.

### Built (2026-11-19)

- **Data menu** (`MainWindow._build_menus`): the last menu, "Data", with Database Editor (Ctrl+D) and Project Navigator (Ctrl+Shift+P), each with a tooltip; the two items and the separator above them left View.
- **The tab:** `app/windows/dialogs/symbol_layouts_dialog.py` moved to `app/windows/panels/symbol_layouts_panel.py`; `SymbolLayoutsDialog(QDialog)` became `SymbolLayoutsPanel(QWidget)`, without the Close button. It reads the project when first shown (`reload()`, `loaded`), each time its tab is chosen (a component's choice on the Components tab changes the counts), and after undo / redo (`DatabaseEditorWindow.reload_all`). When the layout shown was undone away, the first layout is shown.
- **Undo:** every save in the tab (a text moved or changed, a layout made, duplicated, renamed, deleted or made default, old moves anchored on opening) is its own step "Symbol Layout" (`undo.step`), closed by the window once the click or key press is over. Before, the window was one step "Symbol Layouts" for all of it.
- **Database Editor:** the fourth tab "Symbol Layouts"; at the right of the tab row a corner widget with New Device…, Symbols…, Import… and Export… (tooltips); the Library menu keeps its items, and its Symbol Layouts… now switches to the tab. The Components page's Symbol layout tooltip says "Layouts are made in the Symbol Layouts tab."
- **Tests:** new `tests/test_data_menu.py` (the Data menu and its shortcuts, View without them, both windows open; the four tabs and the four buttons, the tab read when shown; two changes are two undo steps, Undo takes back the last and the tab shows it); `tests/test_symbol_layouts.py` uses the panel.
- **Hand-test lists:** the open lists (11e-1, 11e-2a, 11f, 11g-2, 11j, 11k) now say "Data → Database Editor" / "Data → Project Navigator". New list: `Test Lists/Phase 11l Data Menu and Symbol Layouts Tab - Hand Test List.md`. No demo project of its own: any demo serves (the list uses Phase11kDemo).

### Added after the first look (user, 2026-11-19)

**Asked:** "I managed to align the Designation and the PN of a connector, what I am missing is to select them both and move them togeter once they are aligned. Also make New Device, Symbols, Import, Export look exacty like Components, Terminal groups, etc. now they dont look uniform." (`scr_Database01.png`: the four were ordinary push buttons beside the Mac's segmented tabs.)

- **Several texts chosen in the preview:** Cmd-click adds or takes away a text, and a box drawn round texts (from an empty spot) chooses them (`_Preview` rubber band, `SymbolLayoutsPanel._chosen`, `handle_pressed`, `_on_selection`). Dragging one of them moves all, as **one** undo step (`move_texts`); they stay chosen afterwards. The arrow keys move the chosen texts by 0.5 mm, with Shift by 0.1 mm (`nudge`; each press is a step). The form shows the text clicked; Right (X) / Down (Y) there still change only that one.
- **The buttons drawn as tabs:** `ActionTabBar(QTabBar)` in `database_editor.py`, with no tab ever shown chosen: the style draws each as a tab segment (checked with the native Mac style), and a click runs its action (`clicked(index)`) without changing the page. 8 px from the window's edge.
- **Tests** (`tests/test_data_menu.py`): two chosen texts move together as one step, stay chosen, move with an arrow key, and Undo puts both back; the buttons are a tab bar, and clicking Import… asks for the file without changing the page.

### Added — the editor comes back to the front (2026-11-24)

**Found (user):** "When I open the DBE (database editor) and click a device and then click eddit … when I click save or cancel it closes the database editor." — it went behind the main window ("Ahh yes it goes to the back"). On a Mac, closing a window the editor opened brought the main window forward. **Decided (user): "A. would be nice to have"** — the editor comes back after every window it opens; not chosen: Edit as a page inside the editor.
- **Built:** `DatabaseEditorWindow` watches the application while shown (`eventFilter`, installed in `showEvent`, removed in `closeEvent`): when a dialog whose parent chain leads to the editor hides (Edit…, Pin Table, Parts, Symbols, New Device, Import from STEP, file and message boxes …), `come_back` raises it and gives it the focus, with the same component still chosen.
- **Test:** `test_the_editor_comes_back_after_its_own_windows_close`.

### Added — the library list starts collapsed (2026-11-24)

**Asked (user):** "When the database is opened, every item type ex. Device, Connector, Wire etc. is expanded, can you make it colapsed by default?"
- **Built:** `ComponentBrowserPanel` — the type groups (and Terminals, Harness Accessories) start collapsed; a group the user opens or closes is remembered for the session (`_opened`, `_remember`), so it stays so when the list is rebuilt (each time the editor is shown, after Undo); a search opens the groups with matches, clearing it returns to the user's groups; a component chosen or added opens its group (`_open_to`).
- **Test:** `test_the_library_list_starts_collapsed`.

---

## 175. Phase 11m — Component Values on Devices, the Sheet and the BOM (Decided 2026-11-23)

**Asked (user's notes, 2026-11-23):** `Dendrite_improvements.md` §2, found while drawing the E30 cluster tach bench test: "on 'Tach bench test' the resistors R1 and R2 are drawn with the RESISTOR symbol and their designation only. Nothing on the drawing says which one is 1 kΩ and which is 2.2 kΩ. Q1 has the same problem: the transistor type (e.g. 2N3904) is not shown." Wanted: a value field and an optional rating on the component, a per-item override, the value drawn beside the designation with a "show value" switch, a BOM column so two values are never one line, the same in print and PDF. `Dendrite_MCP_fixes.md` §13: the same in Claude Code's tools.

Before this, a value lived only in the part's name (`RESISTOR-2K2`) and description; the BOM joins items by part number, else by name, so a generic RESISTOR used at two values would be one line. Drawn symbols (§163) already fill text fields ({DESIGNATION}, {PART_NUMBER}, any attribute).

**Answer (user, 2026-11-23):** "1-7 as recommended. Leave 8 for later."

### Decided

1. **Kept on the library part, with an override on the item.** A device part has a Value; every item made from it shows it, unless the item has its own (Properties shows the part's value in grey until typed over; cleared = the part's again). Not chosen: on the part only (one part per value); on the item only.
2. **Two plain text fields, Value and Rating** ("2.2 kΩ", "1/4 W"; Q1: "2N3904"; F1: "10 A", "32 V"), kept as typed. Rating is overridden on the item the same way. Not chosen: a number with a unit (fails for a transistor type); Value only.
3. **Devices only.** Connectors, wires, splices and the rest do not get the fields.
4. **Drawn under the designation, on every symbol, without editing it.** A drawn symbol without a {VALUE} field writes the value right under its {DESIGNATION} text, same height and alignment; a symbol with a {VALUE} field puts it there instead. {RATING} is drawn only where a symbol has the field. The generated device box shows it under the designation as well, through a new device layout text "Value" in Symbol Layouts (moved or hidden like Name). Existing sheets look the same until a value is typed. Not chosen: only where a symbol has a {VALUE} field.
5. **Shown whenever there is one; a "Show value" tick on the item** hides it on that item. Not chosen (can come later): a switch per sheet.
6. **The BOM gets Value and Rating columns, and different values are different lines** (also in the Excel and PDF exports). Not chosen: the value appended to the description.
7. **Claude Code:** `get_component`, `get_item`, `list_items` return value and rating; creating and changing a part takes `value` and `rating`; `set_item` takes `value` / `rating` overrides (and the show tick); `bom` shows them. Claude Code fills values of existing parts only when asked; nothing is filled by itself.

Also decided (not asked): the value text has the designation's height; the Device Tree shows the value after the part name; what is typed is kept exactly ("ohm" is not turned into Ω); file version 38.

### Left for later

- **`Dendrite_MCP_fixes.md` §12** (taking devices out of a harness: "no harness", refusing devices, NOT_IN_HARNESS on built-in connectors) — point 8 of the discussion, "leave 8 for later".
- A per-sheet switch to hide values.

### Built (2026-11-23)

Schema version **38**.
- **Storage:** a part's value and rating are its attributes `value` / `rating` (no new component columns, so they travel with Library → Import / Export and fill a drawn symbol's `{VALUE}` / `{RATING}` like any attribute). An item's own: `component_instances.value` / `rating` (NULL = the part's) and `show_value` (1). `_migrate_to_38` adds the three columns.
- **`app/database/item_values.py`** (no Qt): `ItemValue` (part / own value and rating, `show`; `value`, `rating`, `shown`), `part_values`, `resolve`, `of_item`, `by_item`, `set_item` (empty = the part's again; `NotADevice` for anything but a device: "X1 is a connector: only devices have a value.").
- **On the sheet:** `PlacementData.value` (as drawn: "" when none or hidden) and `rating`, loaded with the sheet and set on a newly placed item; `PlacementItem.set_value`. A drawn symbol: `models.symbol.with_value` adds a `{VALUE}` text one line under the `{DESIGNATION}` text, same height and alignment, when the symbol has no `{VALUE}` field; **a designation standing above the drawing moves up one line and the value takes its place**, so the value never runs into the drawing (the starter resistor, diode … all have their designation above). `FIELDS` gains Value and Rating, so the editor's Field tool offers them. The generated box: a text `value` under the designation, at its height, not bold; the name moves down. **A small box has no room for a third line:** the name then goes just under the box, uncut (found by the screenshot check: in a 10 mm box the name sat on the border). Device layouts get a text "Value" (anchored, like Name); the Symbol Layouts preview shows "12 V".
- **Properties panel:** Value, Rating (the part's in grey when empty) and Show value, for one device; Apply / Enter stores them in the step "Edit Properties"; the sheet and the Device Tree follow at once. `InstanceData.value`: the Device Tree row "R2  RESISTOR-2K2  2.2 kΩ".
- **Database Editor:** Value and Rating under Designation prefix on a device's page (merged into the attributes, as §170 requires).
- **BOM:** `BomLine.value` / `rating`; lines are joined by part number (else name), value and rating — the section / Infrastructure device lines and a device assembly's device. `Bom.has_values`: only then the Value and Rating columns (after Name) — in the Project Navigator (columns 2–3 hidden otherwise) and the exports (`build.bom_columns`, `line_cells`, `piece_cells`; Qty column 6). A BOM without values keeps its columns exactly.
- **Released sheets:** `revisions.snapshot` adds an item's drawn value as "value" (category "items", now "Item designations renamed, and devices' values") only when it has one, so sheets released before are not marked changed.
- **Claude Code:** `get_component` value / rating; `get_item` value / rating ("(this item's own; the component's: …)"), `value_shown: false`; `list_items` value / rating; `bom` lines carry them; `create_component` / `set_component` take attributes `value` / `rating`; `set_item(value?, rating?, show_value?)` with Changes lines "R4: value “22 kΩ” (its own)"; the edit tool's description has a paragraph on values.
- **Tests:** new `tests/test_component_values.py` (12): the value under the designation (above / beside / own field / none); part value, item override, cleared, hidden, refused for a connector; the component dialog keeps them and the other attributes; a drawn symbol shows the value, hidden shows none; without values nothing changes; the box with the value, a tall box keeps the name inside, a small one puts it under; Properties (grey values, one undo step, Device Tree, a connector has no rows); BOM lines by value, columns only with values, the Navigator hides them; Claude Code reads, sets, clears, hides, refuses; a released sheet sees a changed value; a version 37 file opens.
- **Demo:** `scripts/add_phase11m_demo.py` → `Phase 11/testProject/Phase11mDemo.dhelms` (the 11k demo afresh): sheet "Values 11m" with R1 RESISTOR-1K (1 kΩ), R2 RESISTOR-2K2 (2.2 kΩ), R3 / R4 the generic RESISTOR with their own 4.7 kΩ / 10 kΩ, R5 RESISTOR-1K hidden, Q1 TRANSISTOR-NPN (2N3904, a box); section "Bench 11m".
- **Checks:** the suite, Ruff and Pyright clean; every demo project opens at version 38; pictures of the sheet and the BOM checked.

**Hand test list:** `Test Lists/Phase 11m Component Values - Hand Test List.md` (S1–S6, P1–P6, L1–L5, B1–B3, R1–R3, C1–C4).

---

## 176. Phase 11n — Test Points on Device Pins; Devices in Harnesses; Claude Code Fixes (Decided 2026-11-23)

**Asked (user's notes, 2026-11-23):** `Dendrite_improvements.md` §3 — test contacts on a device's own pins: "`put_contact TP3.1 → R2:1` was refused: 'R2 is not a connector: only connectors mate'" (the workaround gave R1, R2, Q1, G1 nine 1-pin built-in connectors that are not real parts); §4 — built-in connectors drawn small on a drawn symbol; `Dendrite_MCP_fixes.md` §14 — 14a `set_device_parts` refused on a placed device (again), 14b no way to turn an item, 14c `delete_wire` left labels behind next to a splice, 14d the overlap refusal does not name the label, 14e NOT_IN_HARNESS lists built-in connectors (= §12c); and §12, taken up again (left for later in §175).

**Answers (user, 2026-11-23):**
- "Yes, 3 will solve most of the problems, and yes I still want claude code not to change position on a built-in connectors that belong to devices. 4 and 14a are not needed as I see it."
- "1. On a device pin can only sit a direct wire or a test point. 2-4 as recommended." — and, on test points on pins that already have wires: "99% of the time when claude is asked to place test points on pins on a device that already has wires on it is because: 1. Schematics are sketched with wires directly from devices becasue a human checks the logic, then when it comes the time to produce the harness (in the alredy oppend project that is a test harness) then all wires from devices need to somehow connecto to that component, and in preliminary stages of development that means adding a test point like a female molex pin so it can connect to the pin in the real world and so it can be drawn on the harness sheet."
- "Point 1. Yes. Include 14c. Expand on 14e and 12." — "14e. I understand and I agree. 12a as recommended." — on 12b: "devices like A1 and A2 should not go into harnesses but a resistor or a transistor can be part of a harness. So can this be selected when creating a new device in the database? and also ticked later when the device is alredy created?" — on its four points and the split: "All as recommended."
- On 14d: asked whether it changes labels; it does not (a "?" label stays neutral and can be put on another wire; only the refusal's text changes).

### Decided — part 11n-1

1. **Test points on device pins (improvements §3).** A test contact's tip sits on **any device pin**: a drawn symbol's pin, a generated box's pin, a supply post. **A device pin holds wires or a test contact, never both.**
   - On a pin **without** a wire: the contact sits in line with the pin, pointing into it, where a wire would leave.
   - On a pin **with** wires: the contact is **inserted** — it takes the pin, and every wire that ended on the pin moves to the contact's wire end, keeping its wire ID, net, wire type, colour and harness; only its first leg is routed again. One undo step.
   - Drawing a wire to a device pin that has a test contact is refused: "draw it to the test point instead".
2. **Every device pin** (not only drawn symbols).
3. **By hand as well:** dragging a contact near a device pin snaps it on (and inserts it on a wired pin), as on a connector pin; Claude Code's `put_contact` does the same.
4. **Turning items from Claude Code (14b):** `rotate` 0 / 90 / 180 / 270 and `mirror` on `place_item`, `place_again` and `move_items`. A built-in connector still never moves on its own; it turns with its device.
5. **14c:** Claude Code's `delete_wire` takes the wire's labels along, as §173 decided — also on short legs next to a splice. Deleting a wire by hand still leaves its label as "?".
6. **14d:** the overlap refusal names each label by what it shows, its wire and its frame zone: "the net label "TACH" on W012 (zone C4)", "a net label on no wire (zone C4) — delete_labels with orphaned: true removes it". Labels behave as before.
7. **14e (= §12c):** NOT_IN_HARNESS skips connectors that belong to a device (built-in, an attached cable's end, fitted on a device assembly).
8. **12a:** `assign_items(items, harness: "none")` takes items out of their harness (they become Unassigned; `vehicle_section` as before); the Device Tree's Move to Harness ▸ gets "(no harness)".

### Decided — part 11n-2 (after 11n-1's hand test)

9. **"Can be part of a harness"** — a tick on the device's library page (so also in New Device…'s General step, and changeable later with Edit…), **off by default**; Claude Code sets it when creating or changing a component. Unticking while items of the part are in a harness is refused, naming them. Not chosen: a choice per item.
10. **Only ticked devices go into a harness**, under the harness move rules (their wires come along, asked first). An unticked device is refused, like a busbar: "A1 is a device that is not part of harnesses … Use a vehicle section." An unticked device already in a harness (older projects) is warned about by the rule check and not moved by itself.
11. **The harness BOM lists a device in the harness** under Devices, with its value and rating (§175); it is then in no vehicle section's BOM.
12. **The harness sheet draws it as a device is drawn today, but as part of that harness:** a box where segments end (an in-line part has a segment on each side), lengths measured to it as to a connector. Not chosen (can come later): an in-line look like a splice.

### Not built (the user's decision)

- **Improvements §4** — built-in connectors drawn small on a drawn symbol: "not needed" (§3 removes the 1-pin workaround connectors).
- **MCP 14a** — Claude Code changing a placed device's built-in connectors: the refusal stays (§169 point 5; "I still want claude code not to change position on a built-in connectors that belong to devices"); they are changed by hand in the Database Editor (Parts…).

### Built — part 11n-1 (2026-11-23)

No file version change (38).
- **Test points on device pins:** `PlacementItem.takes_contacts` (connectors, and devices) and `contact_faces()` (a connector's mating faces; a device's pin points with the way a wire leaves them, from `box_exits` — box and drawn symbol alike); `_snap_contact` and `contact_links.links_on` use them, so a contact snaps onto and links to a device pin by hand and by Claude Code (`ai_layout._contact_target`, `put_contact` "R2:1"). Links are stored as before (`test_contact_links`: target placement + pin), and nets pass through them as before (`matings.pin_aliases`).
- **The insert:** `contact_links.take_wires(scene)`, run in every wire sync right after the contact links (`wire_links.sync_wire_links`): a wire still ending on a device pin with a contact on it moves its end to the contact's wire end (`_moved_end`: the first leg shortened when it ran out through the contact, else an elbow), the same wire record; then the pins are linked as usual. A device's own (locked) conductor is left; `put_contact` refuses such a pin. Claude Code's `put_contact` routes the moved wires again and says "W012 moved onto TP3.1". Status bar: "TP3.1 on R2:1: its wires now start at TP3.1."
- **No new wire to such a pin:** `wire_links.contact_pin_refusal` in `new_wire_refusal`: "Not drawn there: R11:2 has a test point (TP10.4) — a device pin takes a wire or a test point, not both. Draw the wire to TP10.4 instead."
- **The pin's net:** `net_editing.pin_nets` — a pin with no wire and a contact on it takes the contact's net ("via TP3.1" in Pins and Nets; `get_item` `net_through_test_contact`).
- **Turning (14b):** `ai_layout.check_turn`, `turn` (R / Y as by hand, `_on_placement_transformed`: built-in connectors stay on the border, wires follow); `place_item` / `place_again` turn the item off the page before it is measured; `move_items(to?, rotate?, mirror?)` turns each item where it is first (with only rotate / mirror: turned in place) and routes the wires on its pins again. A built-in connector named alone is refused ("turns with its device"); named in move_items, its device turns.
- **14c:** `net_queries.labels_only_on` / `_label_on` — a label is on a wire whose leg it touches, whichever way the leg runs, as `wire_links.wire_under_label` sees it (before: only legs running the label's way, so a horizontal label on a short vertical leg was left behind). Labels by hand unchanged.
- **14d:** `ai_layout._label_words` (with `NetLabelItem.wire_id` / `shown_net`): "the net label "TACH" on W012 (zone C4)", "a net label on no wire (zone C4) — delete_labels with orphaned: true removes it".
- **14e:** NOT_IN_HARNESS skips connectors with a parent item (`ci.parent_instance_id IS NULL`).
- **12a:** `assign_items(harness: "none")` (also "no harness") takes the items that are in a harness out (Unassigned); the Device Tree's Move to Harness ▸ "(no harness)" when an item is in a harness.
- **Claude Code's description** of the edit tool names device pins, the insert, rotate / mirror and harness "none".
- **Tests:** new `tests/test_device_pin_contacts.py` (10): a contact on a free device pin (net through it); on a wired pin (the same wire moves, same net, one undo step); no new wire to it; dragging snaps onto a device pin; a pin with a device's own conductor refused; turning (place, turn in place with mirror, refusals, a device turned by its connector); a horizontal label on a vertical leg goes with its wire; the refusal names a label on no wire; NOT_IN_HARNESS without built-in connectors; harness "none" and "(no harness)".
- **Demo:** `scripts/add_phase11n1_demo.py` → `Phase 11/testProject/Phase11n1Demo.dhelms` (the 11m demo afresh): sheet "Test points 11n" — R10, R11 (turned 90°), Q10 sketched straight to X90 (in TH1); TP10.1 on R10:1 with its wire moved onto it, TP10.2–TP10.4 loose.

**Hand test list:** `Test Lists/Phase 11n-1 Test Contacts on Device Pins - Hand Test List.md` (renamed from "Test Points", §180) (T1–T9, C1–C6, H1–H2). Part 11n-2 (devices in harnesses) after it.

### Hand-test fix (2026-11-23)

**Found (user, in E30_Cluster):** "When you click way out of the test points it still selects it. Are there borders around items?" — A test contact's clickable area was its whole bounding rect, including its two text bands (the designation's 18.6 mm and the "→ pin" line's 22.6 mm, whatever the text's length); a box's name moved under it (§175) has a 34 mm band. **Fixed:** `PlacementItem.shape()` for test contacts, boxes and busbars is the drawing plus the texts as measured (`_measured`, as connectors have had since the label-band fix); drawn symbols already measured theirs. Test: `test_a_test_contact_is_hit_only_on_its_drawing_and_texts`.

**Found next (user):** "Click and drag of the test points is totaly broken. I moved a test point and it only goes up or down, the wire doesnt follow" — and, hovering a free test point: "the mouse icon changes from two diagonal arrows, to normal mouse icon, to a coordinate system icon." Cause: a test contact counted as a generated device box (`_resizable()`), so it had the box's eight resize grips (they covered nearly all of its 6 × 2.4 mm lead) and its wire end was a box pin that could be dragged along its side (§142). Present since §169; the measured click area above took away the text bands that had still moved it. **Decided (user):** "it shoudl behave like a connector when it comes to moveing it on the sheet." **Fixed:** `_resizable()` excludes test contacts — no grips, no pin dragging; a press anywhere on it moves it and its wire follows. `box_exits()` still gives its wire end's outward direction (routing unchanged). Test: `test_a_free_test_contact_moves_like_a_connector` (no grips or pin under the mouse; a real drag moves it both ways, unresized, wire following). Not done (offered, not chosen): test points drawn above the device they sit on; test points moving with their device.

### Decided — test points are a special kind of connector (2026-11-23)

**How it came about.** Asked whether test points have a symbol layout of their own: they have none, and silently draw with the **Device** layout (anything not a connector or splice falls to it). The user: "Interesting, I treat test points more like connectors not devices." — "I want to know how the program treats a test point. It needs to treat it like a connector not like a device. Or a special kind of connector. What is your oppinion on that?" The review found three places where a test point still behaves like a device: the text layout, moving items to another harness (a wire to a test point neither holds a connector back nor comes along, so a wire could end up between two harnesses), and the Manufacturing workbook's Connector Pin Table (test points left out). Opinion given: a special kind of connector — a one-cavity connector that mates onto any pin, placed in sets. The user: "Ok, this makes sense now." On the second text: "The second text showing the pin it sits on is not needed. It needs to show the part number or the pin used for that test contact. If no pin is selected then it shows nothing. It needs to be off by deafault with an option to show it." — "2. B. I select multiple and tick or untick. 1.B. The pin chosen for the test contact." — asked whether TP1.1 can have a Molex terminal and TP1.2 a Faston: yes — "1B, all else as recommended."

**Decided** (kept as its own library type "Test contact"; every connector rule that should apply learns to include it — not chosen: a connector sub-type, which would need exceptions in most connector rules and changes existing files):
13. **Text layout:** test points draw with the **Connector** layout (their designation in the connector's Designation place, the second text in the Part number / name place); a test contact's library page gets the **Symbol layout** drop-down with the connector layouts. Device layout changes no longer touch them.
14. **Moving items to another harness:** a wire to a test point counts like a wire to a connector (it holds a connector back or comes along, asked first).
15. **Manufacturing workbook:** the Connector Pin Table lists test points, with the pin each sits on.
16. **The second text** no longer shows the pin it sits on ("→ R10:1" goes; that stays in Properties, the wire list and Claude Code's tools). It shows the **pin chosen for the test point** — its part number — and nothing when none is chosen. **Off by default;** a **"Show pin"** tick in Properties, for one or several selected test points at once.
17. **The pin is chosen on the test point:** a **"Pin"** drop-down in Properties (any terminal in the library; several selected test points at once), wire or no wire — so TP1.1 can have a Molex pin and TP1.2 a Faston. **The wire-size check** also looks at it and warns when the chosen pin does not fit its wire's cross-section. Not chosen: the pin from the wire end's terminal (it needs a wire first).
18. **BOM:** a chosen pin is counted under **Terminals** in the harness BOM (in the test material list for sets in no harness).
19. **No pin chosen: no warning** (clips, probes and banana plugs need none).
20. **What stays special:** snapping onto any pin with no Mates with list, sets TP1.1 …, the BOM group "Test contacts", test material, test points on device pins (point 1).

**Storage (planned):** per test point, the chosen pin and the Show pin tick in `component_instances` — file version **39**; older files open with no pin and the tick off.

### Built — points 13–20 (2026-11-23)

Schema version **39** (`component_instances.pin_terminal_id`, `show_pin`; `_migrate_to_39`).
- **`app/database/contacts.py`:** `pin_of`, `set_pin` (several at once; refused for anything not a test contact, or a pin that is not a terminal), `pin_words` (part number, else name), `shown_pin`, `pin_fit` (the pin's cross-section range against the wire's).
- **Drawing:** `PlacementData.pin_text` (loaded with the sheet, only when shown); a test contact's second text is that pin, or nothing — the "→ R10:1" text is gone from the logical sheet (where it sits stays in Properties' Pins and Nets, the wire list, `get_item` `sits_on`; the harness sheet's node keeps its "→ X6:2" line, not part of this decision). `symbol_layouts.symbol_type_of("test_contact")` = "connector"; the test contact's library page shows the Symbol layout drop-down.
- **Properties:** "Pin:" (— none —, every terminal "name (part number)", "— several —" when the selected ones differ) and "Show pin" (partly ticked when they differ), for one or several test contacts; Apply keeps what is "several". With several items selected, Apply re-assigns them only when "Assigned to" was changed (it re-assigned always — with test contacts, parts of a set, that opened a refusal).
- **Harness moves:** `harness_moves._MOVING_TYPES` includes test contacts — a wire to one holds a connector back or comes along, as for a connector.
- **Manufacturing:** `_connectors` also lists test contacts (`contact`); `pin_table` rows "on R10:1" / "on no pin", Terminal = the chosen pin, "no wire" when it has none; `unassigned` does not report a test contact without a pin (`PinRow.contact`).
- **Wire-size check:** `get_connection_violations` — a test contact's chosen pin that does not take the wire: "to end TP1.1: its pin FASTON-6.3 takes 1.5–2.5 mm², not 0.5 mm²". No pin: no warning.
- **BOM:** `_test_contacts` adds the chosen pin under Terminals ("TP1.1 (test contact)"), in a harness BOM and the test material list.
- **Released sheets:** `revisions.snapshot` adds "pin" when shown; the "items" tick reads "Item designations renamed, devices' values and test points' pins".
- **Claude Code:** `set_item(pin?, show_pin?)` (a terminal by name or part number, "" = none); `get_item` `sits_on`, `pin`, `pin_shown`; the edit tool's description.
- **Tests:** new `tests/test_contact_pins.py` (8): the Connector layout; the second text (off by default, part number, name, none, refused for a connector); Properties for several at once ("— several —", partly ticked kept); the wire-size check; BOM and Connector Pin Table; a wire to a test point holds a connector back; Claude Code; a version 38 file opens. `tests/test_test_contacts.py`: moving a set into a harness now asks about its wires (confirm).
- **Demo:** `scripts/add_phase11n1b_demo.py` → `Phase 11/testProject/Phase11n1bDemo.dhelms` (the 11n-1 demo afresh): terminals MX-064-F (1-1234567-1, 0.35–0.75 mm²) and FASTON-6.3-F (no part number, 1.5–2.5 mm²); TP10.1 MX-064-F shown, TP10.2 FASTON-6.3-F shown, TP10.3 MX-064-F hidden, TP10.4 none.
- **Found by the picture check:** the demo's default Connector layout (edited in an earlier hand test) lifts a connector's designation 8.96 mm above its top; test points following it get the same, so TP10.3's designation lies on TP10.2's lead (stacked 8 mm apart). The user's E30 project's default "Standard 02" moves designations 5.8 mm up and 9.3 mm left. Offered: B — a test contact on "Default" keeps its own plain look and follows a connector layout only when one is chosen on its page. **The user: "Keep it as decided for now"** — test points follow the default Connector layout; a "Test point" connector layout chosen on the test contacts' pages gives them their own look.

### Changed — a layout kind of their own (2026-11-23)

**Asked (user):** "Ok, make a new symbol layout that only applies to test contacts." — chosen: a new layout kind in the program (not only a connector layout in a project file). This replaces point 13's text layout part: test points no longer follow the Connector layout; everything else of "a special kind of connector" stays.
- **Built:** `symbol_layouts.SYMBOL_TYPES["test_contact"]` = "Test contact" with the texts **Designation** and **Pin** (key "name"), both placed from a point of the lead (`ANCHORED_TEXTS`); `symbol_type_of("test_contact")` = "test_contact". Every project gets its Standard test contact layout when opened (`seed_standard_layouts`), which draws the plain look (designation above the wire end, pin below) — no file version change. A test contact's library page lists only test contact layouts; a connector layout chosen there before is ignored (the type's default is used). The Symbol Layouts tab's preview shows TP1.1 with a pin "1-1234567-1" and a hint.
- **Test:** `test_test_points_have_a_layout_kind_of_their_own` (a Standard per project; a connector layout no longer moves test point texts; a test contact layout can be chosen, a connector layout refused).

### Changed — test points turn with their segment on a harness sheet (2026-11-23)

**Asked (user):** "I have placed TP1 and TP3 on a harness sheet, but I cant rotate them or mirror them with x and y as on the logical sheet. Is that only for the test contacts or for every connector?" — R / X / Y work on logical sheets only, for every item; on a harness sheet a connector's top view turns with its segment by itself (§163), but a test point was always drawn lying to the right. Offered: A — test points turn with their segment like a top view; B — R / X / Y for them on harness sheets; C — both. **The user: "As recommended"** (A).
- **Built:** `HarnessNodeItem.set_contact_direction` / `_contact_way` / `_contact_lead_rect` (7 mm lead, `_CONTACT_LEAD_MM`): the diamond — where the wire comes in — at the node, the lead pointing away from its segment (`HarnessEditor._direction_of`), turned again when a node at either end moves (`_turn_views_near`, `set_view_direction`); designation above and "→ pin" below, level — or, on a lead pointing up or down, both beside it (the picture check found the designation on a segment coming from above). No Flip View for test points: the lead is the same seen from either face, so mirroring would change nothing. Before, the drawing was centred on the node; now the segment ends at the diamond.
- **Test:** `test_on_a_harness_sheet_a_test_point_turns_with_its_segment`.

### Changed — a set on a harness sheet stands for its test points (2026-11-24)

**Asked (user, E30_Cluster):** "Why there are no wires running through segments on the current opened project? Also tables are emply on the harness sheets for the test contacts." — Found: the harness sheet held the sets (TP1 … TP6, placed by dragging from the Device Tree), the wires end on the test points (TP1.2 …), and a set has no pins: every wire was "TP1.2 not on the harness sheet", every table empty. Offered: A — only test points on harness sheets, sets refused; B — a set stands for its test points. **The user: "B."**
- **Built:** `harness_queries.set_nodes` — a test point with no node of its own routes to its set's node (`compute_routes`); the HARNESS_CONN check does not ask for test points whose set is there; the placing list offers sets too. `wiring_table_queries._contact_rows`: a set's table has one row per test point without its own node ("TP1.2", "on A2-C1:7", its wire, its chosen pin as the terminal); a single test point's table the same for itself. A test point placed on its own takes its wires from the set node. A set is drawn as a box (a single test point as its lead).
- **Test:** `test_a_set_on_a_harness_sheet_stands_for_its_test_points`.

---

## 177. Harness Sheets: Turning Items by Hand, per Sheet (Decided and Built 2026-11-23)

**Asked (user, 2026-11-23):** "What will take to have an option per harness sheet of automatic orientation when a segment is drawn and to use R, X and Y?" — after §176 made test points turn with their segment on harness sheets, as connectors' top views do (§163). On harness sheets R / X / Y do nothing today, for any item.

**Answer (user, 2026-11-23):** "All as recommended but I dont want to build it today. Note it for later."

### Decided

1. **A switch per harness sheet:** Sheet → **Orient Items by Hand** (a tick). Off = automatic, as today (items face their segments). On = items stay as turned by hand. Not chosen: one setting for the project; a choice per item.
2. **Switching to "by hand":** every item keeps the look it has at that moment; switching back to automatic makes them face their segments again, and the hand turns are kept for the next switch. Not chosen: everything starting upright.
3. **What turns:** connectors and devices shown by their top view, and test points. Not plain connector boxes (their text stays level; a box turned looks the same), splices and breakout points (they sit on the segment). Not chosen: also the pin / cable side view instances; also plain boxes.
4. **Mirroring:** Y and X mirror the picture across that axis; right-click Flip View (other face) stays (mirroring left / right is what it does). R turns 90° clockwise. Each press one undo step; Rotate / Mirror on the right-click menu too. Not chosen: R only.

### What it takes (planned)

- Storage: the sheet's switch (`sheets`), each node's turn and mirror (`harness_nodes`) — file version 40 (the version after the one in use when built).
- `SheetScene`'s R / X / Y on a harness sheet set to "by hand" (today only logical-sheet items answer); `HarnessNodeItem` draws the top view (`view_transform`) and a test point's lead (`_contact_way`) at the stored turn instead of the automatic one.
- Tests, the file-upgrade check, a picture check, a demo, a hand-test list, docs, an app rebuild.

### Built (2026-11-23)

**Asked (user):** "Build as much as you can from 177, 178 and 179. Take into accound how many usage i have left in this session."

Schema version **40** (`sheets.orient_by_hand`, `harness_nodes.hand_angle`; `_migrate_to_40`).
- `harness_queries.orient_by_hand` / `set_orient_by_hand` / `set_hand_angle`; `HarnessNodeData.hand_angle`.
- `HarnessEditor`: `_direction_of` gives the hand angle on a sheet set to "by hand" (else `_auto_direction`, the segment's way); `turnable` (top views, test points); `set_by_hand` (one undo step; switched on, every turnable item without a hand angle keeps its present look); `turn_selected` (R +90° clockwise, Y mirrors left / right, X top / bottom — a mirror also flips the top view to its other face; one step "Rotate" / "Mirror"; on an automatic sheet it only says how to switch); right-click Rotate / Mirror Left / Right / Mirror Top / Bottom on a "by hand" sheet.
- `SheetScene._handle_transform_key` hands R / X / Y to the harness editor on a harness sheet.
- Sheet → **Orient Items by Hand** (checkable, harness sheets only, `MainWindow._set_orient_by_hand`).
- **Tests:** `tests/test_harness_by_hand.py` (switching keeps the look; R, X, Y and one undo step; a hand turn stays when the segment moves; off faces the segment, on again restores the hand turn; a version 39 file opens).
- No demo of its own: any project with a harness sheet serves (the hand-test list uses Phase11n1bDemo).

---

## 178. The Tool Strip (Decided 2026-11-23; the Main Window's Strip Built)

*Builds on §174 "Planned, not built": an icon strip under the window's title bar.* **Asked (user, 2026-11-19):** "Plan for a tool strip with icons (same style like the ones from the device tree but bigger) later on above the sheets and bellow the programs top window border." Taken up 2026-11-23 ("I mentoned something about a toolbar once." — "Yes" to the discussion). Before this: no toolbar; commands in the menus, drawing tools on one-letter keys; Device Tree icons are 16 px line drawings, drawn in the Refined look only.

**Answers (user, 2026-11-23):** "All as recommended plus i like it to be customizable like you mentioned in 5. C." — then, on how customizing works and a Database Editor strip: "All as recomended for the project tool strip. Also all as recommened for the database tool strip but this will be build later."

### Decided — the main window's tool strip

1. **Five groups:** File (New, Open, Save) | Edit (Undo, Redo) | the open sheet's drawing tools | Sheet (Run Design Rule Check, Export PDF) | Data (Database Editor, Project Navigator). Not chosen: a short strip; almost everything.
2. **The drawing tools follow the open sheet:** logical — Select, Wire, Net Label, Sheet Port, Place Component, Wire Type, Split Wires; harness — Select, Segment, Breakout Point, Place Connector, Splice, Accessory. Not chosen: both sets, half greyed.
3. **Icon only,** in the Device Tree's line style, 24 px; the tooltip gives the name and key ("Wire (W)"); drawn in both Refined and Classic. Not chosen: icon with name; a choice by right-click.
4. **A drawing tool's button stays pressed while the tool is on** (pops up with Esc / Select); the key and the Draw menu press the same button.
5. **Fixed under the title bar; View → Show Tool Strip** (on by default) — **and customizable** (the user added 5 C):
   - right-click the strip → **Customize Tool Strip…** (also in View): available commands from every menu, grouped by menu, on the left; the strip's buttons in order on the right; Add, Remove, ▲▼ (or drag), Add Separator, **Reset to Standard** (the set of point 1); right-click a button → Remove from Tool Strip;
   - **C1:** saved **per user** (preferences) — the same strip in every project. Not chosen: per project.
   - **C2:** a command without a drawn icon shows its **short name as a text button** ([Release]); icons are drawn for the standard set and about 20 common commands (Print, Release Revision, Export Reports, Find, Zoom to Fit …). Not chosen: only commands with icons.
   - **C3:** the drawing tools only **as one block** ("Drawing tools of the sheet"), moved or removed as a whole. Not chosen: single tools.
   Not chosen: a movable / floating strip.

### Decided — the Database Editor

6. **No strip in the Database Editor now** (its main commands sit together beside the tabs since §174); **one is to be built later** — its contents to be confirmed then. The option described: New Component, New Device, Edit, Edit Pin Table, Edit Parts, Delete | Undo, Redo | Symbols, Import Library, Export Library, the tab-row buttons moving onto it, customizable the same way.

### When

Not built yet: the user decides when the main window's strip is built; the Database Editor's strip comes after it.

### Built — the main window's strip (2026-11-23)

- **`app/windows/tool_strip.py`:** `ToolStrip(QToolBar)` (fixed, 24 px, icon only), one proxy action per button following its menu command (enabled, text — Undo's "Undo Move — A10" —, key in the tooltip "Wire (W)"); the drawing block shows only the open sheet's tools (a proxy is hidden while its command is disabled) and the active tool's button stays pressed (`tool_pressed`, from `MainWindow._on_mode_changed` / `_mode_acts`). `commands(menubar)`: every menu command as "Menu/Text" — submenus found as the bar's QMenu children (**`QAction.menu()` with PySide6 6.10 deleted the submenu**), each command keeping its first id (`strip_id` property). `STANDARD` (point 1); `saved_items` / `save_items` (preferences "ToolStrip/items", per user). Icons (`icon`, drawn at 48 px in the palette's text colour, both looks): the standard set and Print, Release Revision, Export Reports; others are text buttons. Right-click: Remove from Tool Strip, Customize Tool Strip…, Hide Tool Strip. **`CustomizeDialog`**: the available commands by menu (the drawing tools as one block), the strip in order (drag or ▲▼), Add, Remove, Add Separator, Reset to Standard.
- **`MainWindow._build_tool_strip`**, View → **Show Tool Strip** (kept, "ToolStrip/shown") and **Customize Tool Strip…**.
- **Tests:** `tests/test_tool_strip.py` (the standard groups, every standard button drawn, the sheet's tools swap, a pressed tool, a text button, Customize / Reset to Standard, Remove, Show Tool Strip kept).
- **Not built (decided for later):** the Database Editor's strip (point 6).

### Added — Shift selecting on harness sheets (2026-11-23)

**Asked (user):** "Shit left click selects items on the logical sheet adn they can be moved as one. That is not present on the harness sheets right?" — "sorry, yes I ment shift plus drag with left click". Found: on harness sheets Shift did nothing special and there was no box (only Qt's Cmd+click added to the selection); dragging a selection already moved all selected nodes, their tables and pictures. **Decided (user): "As recommended"** — Shift works as on logical sheets.
- **Built:** `SheetScene.mousePressEvent` on a harness sheet in Select: Shift+click adds / removes the item under the mouse; Shift+left-drag on empty space draws the box; `_finish_band` selects every selectable item fully inside it there (nodes, segments, tables, pictures, accessories). Cmd+click still works.
- **Test:** `test_shift_selects_on_a_harness_sheet` (a box, Shift+click out, a drag moves the selection, the rest stays).

---

## 179. Settings Export / Import and Project Templates (Decided and Built 2026-11-23)

**Asked (user, 2026-11-23):** "there are a lot of preferences/settings that can change as the user preferes. Would it make sense to have a "settings export" that can later be exported and imported to new projects or ex. sent to other people."

**What exists (2026-11-23):** three kinds of settings — **personal preferences** on the computer (name for "Drawn by", Refined / Classic, View switches, window layout, recent files, the Claude Code connection key; later the tool strip, §178); **project standards** in each project file (grids, text size, wire-type checking, ambient temperature, BOM length unit, wire end allowance, default jumper length, revision pattern and counts, locking, release outputs, project version pattern, title block layout, company frame, logo and name, custom title-block fields, saved publications); the **library**, already carried by Library → Import / Export Library. Never settings: project content, wire-number counters, values filled into title blocks.

**Answer (user, 2026-11-23):** "1. A and C.; 2. and 3. As recommended."

### Decided

1. **Both a settings file and project templates:**
   - **A — a "Dendrite settings" file** (e.g. `ACME harness standards.dhsettings`): File → **Export Settings…** with ticks for **Project standards**, **Company frame, logo and custom fields**, **Personal preferences**; File → **Import Settings…** shows what the file holds and what it would change ("Wire grid 2.5 → 2.0 mm"), the groups to apply ticked; changes to the project are one undo step. For sending to colleagues and bringing existing projects to a standard.
   - **C — project templates:** File → **Save as Template…** keeps an empty project with its standards, company frame and library; New Project → **From Template…** starts a project from one. For starting new projects.
   Not chosen: two separate files (personal / project).
2. **The library stays out of the settings file** — it is carried by Import / Export Library, with its own rules for components that already exist. (A template does carry its library: it is a whole empty project.)
3. **Personal preferences may be imported, never the name or the Claude Code connection key** — the key works like a password and is never written into an exported file at all.

### Left for when it is built

- What else a template keeps (empty sheets with their sizes and title block fields? harnesses and vehicle sections by name?), where templates are kept (a folder of their own, chosen in Preferences?), and whether a template can be updated from a project.
- The file format: readable text (JSON), with Dendrite's version in it, so a newer file opened in an older Dendrite says so.

### Built (2026-11-23)

- **`app/utils/settings_file.py`:** `export(path, groups)` (".dhsettings", JSON: `dendrite_settings` format 1, the file version, the groups), `read` (`SettingsFileError` for anything else, or a newer format), `changes` (per group, in words: "Wire grid (mm): 2.5 → 2.0", "Company frame ACME A3: added"), `apply`. **standards** = every project setting but the company keys, counters (next wire / cable number), per-sheet values and internal upgrade marks; **company** = company name, logo, title block layout, custom fields, the company frames (replaced by name, else added) and the chosen one (by name); **personal** = the preference sections (look, main window, Database Editor, Navigator, revisions, sheet output, file sets, tool strip, company frame editor) — never "User" (the name) or "AIAccess" (the key); window geometry (bytes) is left out.
- **Templates:** `make_template(source, target, name)` copies the saved project and keeps only the library tables, symbol layouts, drawn symbols, views, HV assembly rows, company frames and project settings (counters removed); `new_from_template` copies a template under a new name. Decided while building (left open in the decision): a template keeps **no** sheets, harnesses or vehicle sections; templates are kept wherever the user saves them (no folder of their own yet); a new project from a template gets one logical sheet.
- **File menu:** Export Settings…, Import Settings… (a window with the groups ticked — personal off — and what each would change; one undo step "Import Settings"), Save as Template… (asks to save first), New Project from Template….
- **Tests:** `tests/test_settings_file.py` (a round trip between two projects; never the key, the name or counters; groups applied only when ticked; a non-settings file refused; a template keeps the library and standards and loses items, sheets and counters; a project from it opens).

---

## 180. Test Contacts Get the Letters TC (Decided 2026-11-24)

*Keeps §169 point 4.4 (the name "test contact"); changes 4.5 (the letters TP).*

**Asked (user, 2026-11-24):** "The test contact items are marked as TP or test point in the sheets in the project. On which name was decided officialy?" — the official name is "test contact" (§169 4.4), TP the designation letters "(test point)" (4.5); on-screen texts written in 11n and after said "test point" against the glossary. Then: "I think also the designation needs to change otherwise it is confusing." Offered: A — keep "test contact", letters TC; B — keep TP and rename the type "test point". The user first chose B ("B. Rename the type to "test point""); asked whether the stored type should be renamed too, the advice was no (a file version, old library files, ~25 program files, nothing visible); then **"Ok i revert the decision, make A insted of B."**

### Decided

1. **The name stays "test contact"; the designation letters become TC** (TC1, TC1.1 …) for new test contact parts and the sets placed from them. Not chosen: renaming the type "test point".
2. **What exists keeps its letters** (point 2 not answered by the user; the recommended option, as it changes nothing in existing projects until chosen): parts that store "TP" keep making TP sets until their letters are changed on their Test Contact page; existing TP1 … stay TP1 (Device Tree → Rename…, or Claude Code on request, renames a set and its contacts). Not chosen: renaming everything when a file opens.
3. **On-screen texts say "test contact"** — the ones written as "test point" (the device-pin refusal, Properties tooltips, Orient Items by Hand, the Symbol Layouts hint, the revision tick), and the hand-test lists and docs.
4. Nothing in files changes (no file version).

### Built (2026-11-24)

- Default letters TC: `instance._DEFAULT_PREFIXES["test_contact"]`, `library_operations._FIELDS` (Claude Code's create_component), the Test Contact page's placeholder and empty-field fallback. Texts: the device-pin refusal ("…has a test contact (TP10.4) — a device pin takes a wire or a test contact, not both…"), the Pin / Show pin tooltips, Orient Items by Hand, the Symbol Layouts hint, the revision tick ("…devices' values and test contacts' pins"), Claude Code's edit description (sets TC1 …, older projects TP1). The hand-test lists 11n-1 and 11o, the glossary and `docs/CLAUDE.md` say "test contact".
- **Test:** `test_new_test_contact_parts_and_sets_use_tc` (a new part gives TC; a part storing TP keeps it); `test_no_new_wire_to_a_pin_with_a_test_point` checks the new refusal text.

---

## 181. Wiring Tables for Splices; Claude Code Places Wiring Tables (Decided 2026-11-24)

*Builds on §83 (connector wiring tables: "connectors only, not device references or splices") and §63 (splices: a port per wire, one net, a diamond on the segment).*

**Asked (user, 2026-11-24):** "On harness sheets, add an option to add a wiring table for splices, just like for connectors." Answered: **"1.A.; 2.A.; 3.A.; 4.B."**

### Decided

1. **The connector table, with blanks (A).** The same columns as a connector's table; the Cavity column holds the splice's port number, Pin Name and Terminal stay empty (a splice port has neither). Not chosen: columns of its own with a Side column (the sub-segment a wire leaves by) and a total line (cross-section sum, BOM item / consumable).
2. **Lines by port number (A)** — 1, 2, 3 in the order the wires were drawn onto the splice. Not chosen: grouped by side.
3. **Placed and handled exactly as for connectors (A):** right-click the splice → Place Wiring Table / Remove Wiring Table; one per splice, above-right of it; dragged, scaled with the corner grip, the dashed leader line (and its View switch), Columns…, Reset Size, Delete. Nothing new stored (file version stays 40). Not chosen: a command placing a table for every splice at once.
4. **Claude Code places and removes wiring tables (B)** — for connectors and splices, on the item's harness sheet.

### Built (2026-11-24)

- **`wiring_table_queries`:** `place_table` takes connector and splice nodes ("Wiring tables are for connectors and splices."; "This splice already has a wiring table."). `wiring_rows` for a splice reads its ports (`splice_queries.get_ports`, by port number): Cavity = the port number; Pin Name empty (ports are stored as "Port 1 …", which says no more than the Cavity column); Terminal empty. Lengths, colours, nets and targets as for a connector. The pin table in the manufacturing workbook still lists connectors only.
- **Harness sheet:** the splice's right-click menu offers Place / Remove Wiring Table above Remove Splice from Segment; the table is placed, moved, scaled, given columns and removed by the connector code. When a segment end moves and the splice slides along, its table's leader follows (`_on_node_moved`). Removing the splice from its segment removes its node and so its table (the existing cascade).
- **Claude Code:** `place_wiring_table(item, x_mm?, y_mm?)` (beside the item, where the menu puts it, unless x_mm / y_mm give the top left) and `remove_wiring_table(item)`; refused for an item not on a harness sheet, an item that is not a connector or splice, a second table, half a position, or no table to remove. Mentioned in the edit tool's description.
- **Tests:** `tests/test_splice_wiring_tables.py` (rows per port, one table per splice and none on a breakout, the cascade, placing from the editor and the leader following, Claude Code placing / refusing / removing). Demo `scripts/add_phase11p_demo.py` → `Phase 11/testProject/Phase11pDemo.dhelms` (a copy of Phase7cDemo: SP1 on Lighting Harness). Hand-test list `Test Lists/Phase 11p Splice Wiring Tables - Hand Test List.md`.

---

## 182. Markups: Shapes and Text on Sheets (Decided 2026-11-26)

*Takes up the free Text tool put off in §169 point 13 (then left to 11d's ANNOTATIONS layer); builds on §178 (the tool strip) and the symbol editor's drawing tools (§163, 11e-2a).*

**Asked (user, 2026-11-24):** "How will you go about on adding some basic drawing tools that will be used on logical and harness sheets? For ex. 1. Drawing basic shapes like circle, square, line, arrow for manual highlighting and pointing out things on the sheets. 2. Adding text to sheets. All have to be movable on every part of the sheet, different colors to pick as well. Part of the tool strip." Answered (2026-11-26): **"All as recommended."**

**Markup** = a shape or text drawn on a sheet that is not part of the electrical design. One kind of sheet item for logical and harness sheets.

### Decided

1. **Tools (A):** Line, Arrow, Rectangle, Circle (stretched: an oblong / oval) and Text. Not chosen now: revision cloud and callout (can come later).
2. **Colours and styles (A):** a fixed set of 8 colours — red, orange, yellow, green, blue, violet, black, grey; line thin / medium / thick, solid or dashed; fill none or a light see-through fill. A colour button on the tool strip shows the current colour, sets it for the next markups and recolours the selected ones. Not chosen: any colour through a picker.
3. **Fixed to the sheet (A):** a markup stays where it is put; when an item moves, its markups do not follow. Not chosen: an arrow head attached to an item.
4. **Printed and exported like the rest (A),** with a per-sheet switch View → Markups; hidden markups are not printed. Black-and-white printing turns colours black and light fills white (the existing rule). Not chosen: a "review only" tick per markup; never printed.
5. **Released sheets (A):** a markup added, changed or removed counts as a change, with its own tick under "What counts as a change" (Project Settings), on by default. Not chosen: never counting.
6. **Tool strip and menu (A):** a "Markup" group of separate buttons — Line, Arrow, Rectangle, Circle, Text — and the colour button; the same under Draw → Markup ▸; no one-letter keys. Not chosen: one button with a drop-down.
7. **Claude Code (B):** in part 1 it reads markups (texts as notes on the sheet); part 2, after part 1's hand test, it adds and removes them. Not chosen: reading only.

### Details (proposed with the discussion, not objected to)

- Dragged anywhere on the page (over the title block, outside the frame), snapped to the snap grid; Shift + drag selects them with items and moves them together.
- Grips: a line / arrow at both ends; a rectangle / circle 8 grips. Shift while drawing: lines in 45° steps, a true square, a true circle.
- Text: click to place, type; Enter a new line, a click elsewhere finishes; double-click edits; sizes 2.5 / 3.5 / 5 / 7 / 10 mm, Bold; R turns it 90°.
- Right-click: Colour ▸, Line ▸, Fill ▸, Text Size ▸, Bring to Front / Send to Back, Delete. Drawn on top of everything. Each action one undo step ("Draw Arrow", "Move Markup" …).
- A new table: file version 41.

### Parts

- **Part 1:** points 1–6 on both sheet types, the tool strip, printing; Claude Code reads them.
- **Part 2:** Claude Code adds and removes markups.

### Built — part 1 (2026-11-26)

- **Storage (schema 41):** table `sheet_markups` (sheet, kind line / arrow / rect / ellipse / text, two points, colour and line by name, dashed, fill, text, text height, bold, angle, z) and `sheets.show_markups` (1). `app/database/markup_queries.py` (Qt-free): `COLOURS` (the eight), `WIDTHS` (thin 0.25, medium 0.5, thick 1.0 mm), `TEXT_SIZES`; `get_markups`, `add` (on top), `update`, `move`, `delete`, `to_front` / `to_back`, `shown` / `set_shown`; `Markup.words` ("Red arrow", 'Red text "…"').
- **On the sheet** (`canvas/items/markup_item.py`, `MarkupItem`): drawn above every other item (z 100+); the item's position is the first point; only the outline is clickable (a box around X10 leaves X10 clickable; a filled box too — its fill is for looking), a text all over; snapped to the snap grid when dragged; grips while selected (both ends of a line / arrow; eight around a box), Shift while reshaping keeps 45° / square; arrow head a filled triangle sized by the line; dashes 2.5 / 1.5 mm at any width; light fill = the colour at 20 %. Text: Arial, `text_mm` = the capitals' height, several lines, turned by `angle`.
- **The layer** (`canvas/markups.py`, `MarkupLayer`, one per `SheetScene` as `scene.markups`): `load` (called by `MainWindow._build_view` for both sheet types, so undo / redo, printing and PDF see them; the harness editor's own reloads leave them), the tool (`SceneMode.MARKUP`, `kind`): press / drag / release, a drag under 1 mm keeps nothing, the tool stays on until Esc; text typed in place (`_TextEditor`, a `QGraphicsTextItem`: keys go to it, not to the tool keys; Enter a new line; a click elsewhere or Esc finishes; an emptied text is deleted), `edit_text` (double-click), `store_moved` (after every left release in Select: one step with the drag, so items and markups dragged together are one undo step; a markup grabbed with items selected starts the window's `MoveSession`, so their wires follow), `nudge` (arrow keys, logical sheets), `delete_selected` (Delete, both sheet types), `turn_selected` (R: texts 90°), `restyle`, `set_colour`, `stack`, `menu` (right-click: Colour ▸, Line ▸ Thin / Medium / Thick, Dashed, Fill ▸ None / Light Fill, Text Size ▸ 2.5 … 10 mm, Bold, Edit Text, Turn 90°, Bring to Front, Send to Back, Delete). Steps: "Draw Line / Arrow / Rectangle / Circle / Text", "Move Markup", "Resize Markup", "Edit Text", "Turn Text", "Recolour Markup", "Change Markup Line / Fill", "Change Text Size", "Bring Markup to Front", "Send Markup to Back", "Delete Markup", "Show / Hide Markups". The Shift + drag box takes markups on logical sheets too.
- **Window:** Draw → Markup ▸ Line, Arrow, Rectangle, Circle, Text, Colour ▸ (the eight, with swatches) — on both sheet types; View → Markups (per sheet, `_toggle_markups`); drawing while hidden shows them again (status bar says so). The current colour is a preference (`Markups/colour`, carried in a settings file's personal group); choosing one recolours the selected markups, also from the right-click menu.
- **Tool strip:** a block `@markup` after the drawing tools in the standard strip — five buttons (pressed while that tool is on) and the colour button (a filled square of the current colour, its menu the Colour ▸ menu). A strip customized before gets the block once, after the drawing tools (`markup_offered`); removed, it stays away. Customize lists "Markup tools and colour (one block)".
- **Released sheets:** `revisions.COUNTS["markups"]` ("Markups: shapes and text drawn on the sheet, and whether they are shown", on); snapshot entries `markup:<id>` (position, look, text) and "markups shown", only when the sheet has markups, so earlier releases are unchanged; a markup added or removed counts only while the tick is on.
- **Claude Code reads them:** `get_project` sheets carry `markups` (`notes`: the texts, `shapes`: "Green circle" …, `hidden`); `get_view` names a selected markup. Adding and removing them is part 2.
- **Decided while building:** the filled area of a box is not clickable (point 3's "fixed to the sheet" boxes would otherwise cover what they highlight); a shape's tool stays on after each shape (as the wire tool), Esc ends it.
- **Tests:** `tests/test_markups.py` (storage and refusals; a version 40 file opens; drawing as one undo step, undo / redo; Shift 45° / square; typing, editing, emptying a text; typing keys not starting tools; moving, snapping, reshaping, nudging; clicks through a box's inside; restyle, colour, turn, delete; View → Markups per sheet; on a harness sheet; the selection box and a real drag with an item; the tool strip group and colour button; a customized strip getting the group once; released sheets; Claude Code reading). Demo `scripts/add_phase11q_demo.py` → `Phase 11/testProject/Phase11qDemo.dhelms`. Hand-test list `Test Lists/Phase 11q Markups - Hand Test List.md`.

---

## 183. Publishing on GitHub under the AGPLv3 (Decided 2026-11-30)

**Asked (user, 2026-11-30):** "I just like to shift a bit on to publishing this project on github. 1. I like to licence it under AGPLv3. 2. I like you to check the code and everything that is on guthub and strip it from anything personal connected to me, I dont want to leak any of may personal info online or passwords. 3. Update the readme if needed. Propose before you act." After the check and the proposal: **"I am ok with [my account] as pusher. All as recommended. Will you also build the About windows before creating the fresh repository?"** (yes).

**The check:** every tracked file and every older version in the history (1,360 objects; zip archives and Excel files opened). No passwords, keys or tokens anywhere. Personal details: the author name and email on all 32 commits; the GitHub username in older README / docs versions; the user's name as "Drawn by" on sheets of six demo projects; an example name in the title block dialog; a home-folder path in hand-test list 10a; claude.ai session links in 27 commit messages. Not personal: a TE Connectivity STEP model (their copyright), old code copies.

### Decided

1. **A fresh start:** the cleaned files become the first commit of a new repository `dendrite-helms/dendrite-helms`; the present one is renamed `dendrite-helms-private` and stays private as the archive of the history. The new one is created private, looked over by the user, and made public by the user. Not chosen: rewriting the 32 commits; publishing as is.
2. **"Dendrite HELMS contributors"** on commits (this project only) and in the copyright line, with an address that leads nowhere. Not chosen: a pseudonym; the real name.
3. **Pushes from the user's own account** (the user's account shows as the pusher; the user's choice). Not chosen: a second neutral account; renaming the account.
4. **AGPL-3.0-or-later:** the official text as `LICENSE`, an `SPDX-License-Identifier: AGPL-3.0-or-later` line at the top of each source file, and a **Help → About Dendrite HELMS** window (name, version, licence, no warranty, the source address) — built before the repository is created. Not chosen: AGPL-3.0-only; the licence file alone.
5. **Personal details removed:** "Drawn by" emptied on the six demo projects (the user's yes to changing those files), the dialog's example name "e.g. J. Smith", the path written as `~/.claude.json`. Public commits carry no claude.ai session links.
6. **Left out of the repository** (kept in the user's folder, ignored by git): the TE STEP model (the Mac app test skips without it; the 11e demo needs a STEP file of the user's own) and the old code copies (`dendrite-helms/`, and in Phase 0–4 everything but the test projects).
7. **README:** a public project in development, the phase list brought up to date, a plain `git clone`, the licence section, issues open to anyone, contributions under the same licence.

### Built (2026-11-30)

- **Personal details:** "Drawn by" emptied (and the files compacted, so the old text is gone from their free space) in Phase11fDemo, Phase11fDemo2, Phase11kDemo, Phase11mDemo, Phase11n1Demo, Phase11n1bDemo and their .json; the title block dialog's example "e.g. J. Smith"; hand-test list 10a "~/.claude.json". A scan of everything going into the new repository finds no name, email, username or home path.
- **Licence:** `LICENSE` (the official text from gnu.org); `# SPDX-License-Identifier: AGPL-3.0-or-later` at the top of every `.py`, `.sh`, `.spec` and `.qml` file (after a `#!` line); `tests/test_about.py` fails when a source file lacks it.
- **Help → About Dendrite HELMS** (`app/windows/dialogs/about_dialog.py`; on the Mac in the app menu): name, subtitle, version and file version, "Copyright © 2026 Dendrite HELMS contributors", the AGPL notice (free software, no warranty), the source address, the libraries it is built on; **Licence…** shows the full text (`LICENSE` beside the program; the Mac app carries it), else opens the licence's web page. **Help → Source Code on GitHub.** The Help menu comes after Data, so Data (the last menu since §174) is now the last but one, as Help is last in every program.
- **Left out of git** (`.gitignore`, the files stay in the folder): `STEP samples/`, `dendrite-helms/`, the early code in Phase 0–4, an empty stray file `Phase`, and `*.bak`.
- **README:** status, installation with `git clone` (no GitHub sign-in), testers, the phase list to 11q, the layout, schema 41, §1–§183, the tech stack, the licence and contributing.

---

## 184. A Logo for Dendrite HELMS (Decided 2026-11-30)

*Before the repository is made public (§183). Builds on the app icon of §168 (`scripts/make_app_icon.py`: a navy tile, a harness trunk branching like a dendrite, orange connector housings).*

**Asked (user, 2026-11-30):** "Ok before I publish I would like a logo for the Dendrite." Offered: drawn as SVG (vector), five points. Answered: **"As recommended."**

### Decided

1. **One family for everything (A):** the symbol is the app icon, the GitHub organisation picture and the About window's icon; the symbol with the name is the README header and GitHub's link preview. The app icon is redrawn from it. Not chosen: GitHub and README only.
2. **The idea (A): the harness as a dendrite** — a refined form of today's icon: one trunk splitting into branches, each ending in a connector. Drafted beside it in round 1: a neuron (B), the letter D drawn as a harness (C), a ship's helm (D).
3. **Colours (A):** today's navy, wires in orange and light blue. Not chosen: standard wire colours; one colour (a one-colour version is made anyway for print).
4. **The name (A):** "Dendrite" bold with "HELMS" in spaced capitals beneath. Not chosen: one line; the symbol alone.
5. **Two rounds (A):** four rough drafts (one per idea) on one page, small and large, light and dark; the user picks; 2–3 refined variants of that one; then the final files (`resources/logo/`, README header, the app icon regenerated; the organisation picture and link preview uploaded by the user).

**Round 1** (four drafts): the user chose **A** ("A is good."). **Round 2** (A1 refined, A2 colour-coded wires, A3 forking twice): **"A3 with coloured wires."**

### Built (2026-11-30)

- **The symbol (A3, replaced by L3 below):** a white trunk splits at a splice into two white bundles; each forks into an orange and a blue wire ending in a white connector; on the navy tile (gradient #1f4e79 → #0e2a44, the Mac icon grid: 824 of 1024, corner 185).
- **`scripts/make_logo.py`** writes `resources/logo/`: `dendrite-symbol.svg` / `.png` (1024), `dendrite-symbol-mono.svg` (navy, no tile) and `-mono-white.svg`, `dendrite-logo.svg` / `-dark.svg` (the symbol, "Dendrite" in Roboto Bold and "HELMS" in spaced Roboto Medium — Roboto is Apache 2.0 — as outlines, so no font is needed to show them), `github-avatar.png` (500 × 500) and `github-social-preview.png` (1280 × 640, on a background darker than the tile, with "Wire harness design — from the schematic to the manufacturing documents"). The drafts stay in `resources/logo/drafts/` (ignored by git).
- **`scripts/make_app_icon.py`** now makes `resources/AppIcon.icns` from `dendrite-symbol.svg`; the About window shows it.
- **README:** the logo at the top (the dark version when GitHub is dark).
- **Tests:** `tests/test_logo.py` (every file there and readable, the name as outlines, the picture sizes, the README and the icon script using them).
- **For the user on GitHub:** the organisation picture (`github-avatar.png`: organisation → Settings → Profile picture) and the repository's link preview (`github-social-preview.png`: repository → Settings → General → Social preview) — GitHub has no way for a program to set these.

### Changed the same day: L3, a line-icon symbol, replaces A3

**Asked (user, 2026-11-30):** "Try one more logo that is more in line with the icons in the device tree and the tool strip? Just propose it here do not build it in the app yet." Drafted L (sideways, one ink colour, straight lines with round ends, dots at the forks, outlined connectors — the tool strip's 48-unit grid and stroke). Then: "Make the main branch go from the bottom up an then split it further on the left and right side." (L2), "add blue colour as well for the wires." (L3), and **"L3 becomes default. Build."**

- **The symbol (L3):** a trunk rising from the bottom splits left and right at a dot; each side splits again at a dot into an inner wire up (orange) and an outer wire to the side (blue), each ending in an outlined connector turned along it. The trunk and branches are one ink colour: white on the navy tile and on dark backgrounds, navy on light ones; on light backgrounds the blue is deeper (#2a8bd0 instead of #5bc0eb) to stand out on white.
- **`scripts/make_logo.py`** draws it (`mark(ink, inner, outer)` on the 48 grid): the app icon tile (the same navy gradient and Mac grid; the mark at 74 %), the one-colour symbols (no tile), the logo with the name (the mark without a tile, in the name's colour), the avatar and the link preview. File names are unchanged, so the README, the icon script and the tests stay as they were.
- **A3** is kept in `resources/logo/drafts/a3_final/` (its files and app icon), out of git.

---

## 185. Downloads, Automatic Builds and an Outlook Beyond Vehicles (Decided 2026-11-30)

*Before the repository is made public (§183).*

**Asked (user, 2026-11-30):** "1. Does it make sense to include how to compile and install the SW on macOS, Linux and Windows?; 2. Does it make sense to include in the redme that the plan is to add also support for industrial schematics and harnessing, for example for PLCs and so on and for construction electrical distributions(buildings, houses, factories etc.)? ; 3. How to set up "sponsor" button?" After the options: **"1. B. and C., for C. create warnings that these are automatic builds and need to be tested. 2. As recommended; 3. Should I do "sponsor me" later or should I set it up before the project goes public? …"** (answered: later is fine; one file and one setting, any time).

### Decided

1. **Downloads on GitHub's Releases page (B):** the Mac app (.dmg) built and tried by the maintainer, attached to each release. **And automatic builds (C):** GitHub builds the app for macOS, Windows and Linux when a version is tagged; each download, the release text and the README say plainly that these are **automatic builds, not tested by hand**, and ask for reports. Installing from the source stays in the README for all three. Not chosen: leaving it as it is.
2. **An outlook beyond vehicles in the README (recommended):** industrial control (PLC I/O lists, terminal strips, cabinet layouts) and building installations (distribution boards, single-line diagrams, cable sizing, voltage drop) as **ideas for later, not planned in detail**, inviting interested people to open an issue. Not chosen: leaving it out; promising it as a plan.
3. **Sponsor button: later.** `.github/FUNDING.yml` and the Sponsorships switch whenever the user has a sponsor account (GitHub Sponsors for the organisation, else Liberapay as "Dendrite HELMS"). Noted with it: before the first outside contribution is merged, decide whether to keep dual licensing possible (a contributor agreement), since contributions come in under the AGPL.

### Built (2026-11-30)

- **`.github/workflows/release-builds.yml`:** on a tag `v*` (and by hand, "Run workflow", without a release) GitHub builds on macOS (`macos-latest`, Apple Silicon; `macos-14` was retired), Windows and Ubuntu 22.04 with Python 3.12 and `requirements-build.txt`: the Mac .dmg through `scripts/build_mac_app.sh` (`PY=python AUTOMATIC_BUILD=1`: the disk image also holds "READ ME FIRST - AUTOMATIC BUILD.txt"), the Windows and Linux program folder through the PyInstaller recipe, packed as .zip / .tar.gz with `AUTOMATIC-BUILD.txt` and `LICENSE.txt`. All are named `Dendrite-HELMS-<version>-<system>-AUTOMATIC-BUILD.*`. A last job creates a **draft** release with `packaging/RELEASE-NOTES.md` (or adds to an existing one) and uploads them; the maintainer adds the Mac .dmg built and tried by hand (`Dendrite-HELMS-<version>-macos-arm64.dmg`) and publishes the release.
- **The recipe** (`packaging/DendriteHELMS.spec`) makes the .app only on a Mac and gives the Windows program `resources/AppIcon.ico`, which `scripts/make_app_icon.py` now writes too (Pillow; the .icns only where `iconutil` exists).
- **README:** a Downloads section (the table, the warning, unsigned programs, Linux libraries), "Beyond vehicles" after the Roadmap, testers pointed to the automatic builds.
- **Not tried yet:** the workflow itself runs on GitHub only; its first run (the tag `v0.1.0`) shows whether the Windows and Linux builds succeed — they are marked untested either way.
- **Tests:** `tests/test_release_builds.py`.

---

## 186. The Dendrite Guide: Getting Started, User Guide, Help Menu (Decided 2026-12-02)

*Builds on `docs/Terminology.md` ("the groundwork for the How-to guide") and the Help menu of §183.*

**Asked (user, 2026-12-02):** "Can you propose to me how would a guide for using dendrite be like? Needs to be accessable from the menu at the top at any time, also an user guide up there with examples will be nice to have." Answered: **"All as recommended."**

### Decided

1. **Four parts (A):** **Getting Started** — a tutorial of about ten steps building a small trailer lighting harness from an empty project to the BOM; the **User Guide** — reference by topic (projects and sheets, the library, drawing and wiring, nets and labels, harness sheets, outputs, revisions, Claude Code, preferences); the **Glossary** (from `docs/Terminology.md`); **Keyboard Shortcuts**. Not chosen: reference and glossary only.
2. **Pages in the repository, `docs/guide/` (A),** shown in a Help window in the app (contents, page, search, back / forward; offline, matching the installed version) and readable on GitHub as they are. Not chosen: in the app only; a separate website.
3. **The Help menu (A):** Getting Started, User Guide (F1), Keyboard Shortcuts, Glossary, Open Example Project ▸ (Trailer Lighting (tutorial), Full demo), Report a Problem… (a new GitHub issue with the version and system filled in), Source Code on GitHub, About. **F1 opens the page for where the user is** (a harness sheet → harness sheets, the Database Editor → the library, the Wire tool → drawing wires). Not chosen: F1 always the start page.
4. **Examples (A):** a "Trailer Lighting" project shipped with the app; Open Example Project opens a copy; Getting Started follows it, chapters end with "Try it". The guide's pictures are made automatically from it by a script, so they are made again when the look changes. Not chosen: screenshots by hand.
5. **Writing and keeping it current (A):** Claude drafts each page from the design log, the glossary and the program; the user reviews chapter by chapter; [PLANNED] items stay out. **Every build part from now on also updates its guide page** (added to "Each part ends with" in CLAUDE.md). Not chosen: written once, updated on request.
6. **English (A).** Not chosen: kept ready for translation.
7. **Parts:** part 1 — the Help window and menu, Getting Started with the example, the glossary, keyboard shortcuts, Report a Problem; part 2 — the User Guide chapters, reviewed one by one, with the automatic pictures; part 3 — F1 opening the page for where the user is.

### Built — part 1 (2026-12-02)

- **Pages (`docs/guide/`):** `README.md` (the start page — GitHub shows it for the folder), `getting-started.md` (ten steps: new project, Import the starter library, a logical sheet, the harness, X1–X4 placed and assigned, SP1, eleven wires, wire types, the harness sheet with segments, lengths and the splice, wiring tables and the BOM; every menu, button and window name checked against the program), `glossary.md` and `shortcuts.md` — both **generated** by `scripts/make_guide_pages.py`: the glossary from `docs/Terminology.md` sections 1–10 without [PLANNED] / [DECISION] entries, § references and D-numbers; the shortcuts from the menus' keys and the sheets' tool keys (Qt's standard keys said in words). `tests/test_guide.py` fails when they are out of date.
- **The example (`resources/examples/Trailer Lighting.dhelms`)**, made by `scripts/make_example_project.py` from the starter library through Claude Code's operations (the harness sheet with `harness_queries`): X1 DTM04-8PA mirrored, X2 / X3 DT04-4P, X4 DT04-2P, SP1; seven signal wires WIRE-1.0mm²-RD with nets IND_L … PLATE, four grounds WIRE-1.5mm²-BK through SP1 (GND); harness "Trailer"; S1 2500 (SP1 at 2100), S2 / S3 900, S4 300; wiring tables on X1 and SP1. **"Drawn by" is cleared** — new sheets take this computer's user name, and a shipped file must carry nobody's. `resources/examples/Full Demo.dhelms` is the 11n-1b demo.
- **Pictures (`docs/guide/images/gs-*.png`)** by `scripts/make_guide_pictures.py` from a copy of the example: the Database Editor with DT04-4P chosen, both sheets as they print, the BOM.
- **The guide window** (`app/windows/help_window.py`, `GuideWindow`): contents (`PAGES`), the page (a `QTextBrowser` reading the Markdown; links between pages stay in the window, web links open the browser), Back / Forward, and a search over every page (page › heading and the line; a click opens the page at the text). One window.
- **The Help menu:** Getting Started, User Guide (F1 — the start page; part 3 makes it follow where you are), Keyboard Shortcuts, Glossary, Open Example Project ▸ (a save box for the copy, starting in Documents; then it opens), Report a Problem… (`problem_report_url`: the bug form with the system, its version and "Dendrite HELMS 0.1.0" filled in), Source Code on GitHub, About Dendrite HELMS.
- **Packaging:** the spec carries `docs/guide/` and `resources/examples/`.
- **Glossary:** Guide, Example project, Report a Problem…; the README points to the guide.

### Built — part 2, chapter 1 (2026-12-03)

**Asked (user, 2026-12-03):** "Continue to part 2" (before the 11s hand test; the user's choice). Chapters are written and reviewed one at a time, in the order of point 1.

- **`docs/guide/user-guide.md`:** the User Guide's own page, listing the written chapters (and naming the ones to come); linked from the start page; in the guide window's contents with its chapters indented under it (`PAGES`).
- **Chapter 1, `projects-and-sheets.md`:** the main window; the start window; new / open / open in new window / close; saving and the working copy (undo survives a save; the `.json` beside the file; the `.vN.bak` of an upgraded file); Project Settings; templates and settings files; logical against harness sheets; New Sheet; the Sheets panel (folders, numbers, delete keeps items as orphaned); tabs and split view (Cmd+click finds an item in the other areas); moving around a sheet; grid and text size; the title block and frame. Ends with **Try it** in a copy of the example. Every name checked against the program; two first-draft errors corrected before writing it down (a plain click does not find an item in the other areas, Cmd+click does; Sheets, Device Tree and Properties cannot be closed).
- **Pictures:** `ug-main-window.png`, `ug-new-sheet.png`, `ug-split-view.png` by `scripts/make_guide_pictures.py`, which now runs on **fresh preferences** (`DHELMS_SETTINGS_DIR` in a temporary folder): the pictures never show this computer's name, recent projects or window layout, and the user's own preferences are not changed by the script.
- **Getting Started, step 2:** says that the starter library also brings three sample harnesses (Engine / Body / Dashboard Harness) and four vehicle sections, which stay empty (found while making the New Sheet picture). Whether the starter library should keep them was asked: **decided A, keep them** (user, 2026-12-03: "A"; not chosen: B without the sample harnesses, C without harnesses and sections). Getting Started keeps its note.
- **Test:** every chapter is in the contents and on the User Guide page and ends with "## Try it".

### Built — part 2, chapter 2 (2026-12-03)

**Asked (user, 2026-12-03):** "Ok, continue." (after chapter 1, before reviewing it).

- **Chapter 2, `the-library.md`:** the library belongs to the project (Import / Export, templates, the starter library); the Database Editor (tabs, the buttons at the top right, search by name or part number, a component's page and its tabs); the words name / part number / internal part number / prefix / datasheet; placing; the component types with their prefixes; making a component (General and Attributes, Edit, Delete refused while used, naming, never an invented part number); pins and the Pin Table; terminal groups (terminal per cross-section, seal per outer diameter, cavity plug; the BOM's orange line without one; a hand-chosen terminal kept); Mates with; devices (value and rating, no terminals, built-in connectors and attached cables, symbols, New Device…); views and 3D models; symbol layouts; a pointer to Claude Code. The Module Library tab (a placeholder) is left out. **Try it:** a terminal TERM-DT-SIZE16 (0.5–1.5 mm², no part number — the guide says to copy it from the datasheet) and the group "DT size 16" on DT04-4P's pins; tried in a copy first: the BOM then has 8 × TERM-DT-SIZE16 and the orange line keeps only X1 and X4. Found while trying it: a group put on pins whose wires already exist is applied when the sheet is refreshed (the pin table's Save does that), not by `set_pins_terminal_group` alone.
- **Pictures:** `ug-terminal-group.png`, `ug-pin-table.png` (made last in `make_guide_pictures.py`, because they change the copy).
- **Chapter 1 corrected:** buttons are named without "+" (the Refined look shows none); the terminal group and pin table windows close with **Save**.
- **Test:** the Try it's result (8 terminals; only X1 and X4 without).

### Built — part 2, chapter 3 (2026-12-03)

**Asked (user, 2026-12-03):** "Yes, continue."

- **Chapter 3, `drawing-and-wiring.md`:** component / item / instance; placing (the Place window: Designation, Assigned to, Location note, How many? for test contacts); harnesses and sections (the Device Tree's buttons, the one-harness rules, moving to another harness and when it is refused); selecting, moving, turning, mirroring, deleting (an item without instances stays, in grey italics, Place on current sheet); undo, redo and the History panel; drawing wires (pin → corners → pin, double-click for a loose end, Shift / Shift+Option / Tab / Esc, the snapping order, the View switches, wires never join by touching, the overlap rule); changing wires (leg / whole wire, select first then drag, click again to step through, the right-click menu, K, wire IDs never reused, Rename Wires…); wire types (T, Wire Properties' fields, only typed wires in the Device Tree, enforcement); splices and junctions (Replace with Splice…); cables; mating and unmating; devices with built-in connectors, attached cables, flying leads and fitted connectors, pin layout; Move to Sheet; markups. Net names, labels and sheet ports are left to chapter 4. Corrected against the program while checking: Esc in the Wire tool drops the wire and ends the tool; a leg is dragged only after it is selected.
- **Pictures:** `ug-place.png` (the Place window for a DT06-2S), `ug-wire-properties.png` (W011, PLATE, 2800 mm through S1a + S1b + S4).
- **Try it:** Wire Properties of X1:7 → X4:1 (expected current), Split Wire Here and Undo, R four times on X4, a text markup, the History panel.

### Built — part 2, chapter 4 (2026-12-03)

**Asked (user, 2026-12-03):** "Continue on next chapter"

- **Chapter 4, `nets-and-labels.md`:** what makes a net (and what does not: touching, crossing); automatic names (italic, never across sheets) against given names (one net everywhere, also by name alone); four ways to name a net; joining by name asks first; Same Net for All…; net labels (L, the wire info "W005 · 1.0mm²-RD", never connecting, the right-click menu, lined-up info); sheet ports (P, the Place Sheet Port window, matching ports make one wire, a port name is not a net name, the Net name box joins without asking, direction is only a shape, Shows, the right-click menu, grey without a match, Move to Sheet makes them); Delete This Leg, Cut Net Here, Separate from Net; the Nets tab and Pins and Nets.
- **Picture:** `ug-nets.png` (the Project Navigator's Nets tab).
- **Try it:** a label, renaming IND_L to IND_LEFT, renaming to GND and answering No, a new sheet "Rear lamps" with X3 moved to it, Go to Matching Port, the wire list unchanged. Step 4 tried on a copy first (Claude Code's move_to_sheet, the same move): 4 sheet port pairs, 11 wires before and after with the same lengths.

### Built — part 2, chapter 5 (2026-12-03)

**Asked (user, 2026-12-03):** "Continue."

- **Chapter 5, `harness-sheets.md`:** a harness sheet never connects, it routes; making one (one per harness, A1–A4 not to scale, custom at 1:1, Assign Harness…); the tools I/P, S, B, X, A; connectors and device references (from the logical sheets, "joins this harness", the Device Tree dot, top views and Show Pin side View, Orient Items by Hand, Remove from Harness Sheet); segments and breakout points (the S chains, Esc); lengths and routes (incomplete, unrouted, 1:1 adjusting, Use Drawn Length, Scale Check); splices on segments (Splice Position, sub-segments, Set Length of S1 (whole)…, Enforce / Warn); jumpers (default 200 mm, the loop's menu); accessories (span, point, splitter, Accessory Properties…, the bundle check); wiring tables (Columns…, leader lines); the Wire List, Segments and BOM tabs. Corrected while checking: only top views and test contacts face their segments by themselves.
- **Picture:** `ug-segments.png` (the Segments tab); the chapter reuses `gs-harness.png`.
- **Try it:** S4 to 500 (X1 → X4 3000 mm), a CONDUIT-NW13-PA6 along S1 (tried on a copy: applied length 2250 mm, in the BOM under Accessories, no bundle note), a wiring table on X2 with Columns…, Clear Length on S2 and Undo.

### Built — part 2, chapter 6 (2026-12-03)

**Asked (user, 2026-12-03):** "continue to chapter 6"

- **Chapter 6, `outputs.md`:** the Project Navigator's tabs (Export… on BOM, Wire List, Segments); the BOM (harness, section, infrastructure, test material; categories; pieces; amber notes; length unit, wire end allowance, splice threshold; value, rating, internal P/N); the design rule check (Sheet menu, the Warnings tab's ▶ Run DRC, rule codes); Export Reports (BOM and Manufacturing workbooks, Infrastructure, the three formats, the pieces, the Exports folder, the company header); Export PDF and Print (this sheet, chosen, package; links and bookmarks; standard sizes, 1:1 at sheet size, fit, tiles; the check bar; not-released marks; black and white; long pages; publications); harness file sets. Releases, versions and Exports/Released are left to the Revisions chapter.
- **Picture:** `ug-export-pdf.png` (Package chosen; the folder field set to a neutral `~/Documents/Trailer Lighting/Exports`, not the temporary folder of the copy).
- **Try it:** the BOM's pieces, a wire end allowance of 20 mm, ▶ Run DRC, Export Reports to Excel, a package PDF saved as the publication "Customer copy".

### Built — part 2, chapter 7 (2026-12-03)

**Asked (user, 2026-12-03):** "Continue to chapter 7"

- **Chapter 7, `revisions.md`:** draft / released / changed (the dot, whatever caused it, the tooltip, undo clears it; what counts as a change); Release Revision (ticks, Released as, Change and per-sheet changes, Released by, the PDF tick, Release; the revision table and Revision History; written when saved); numbering (the default without I O Q S X Z, stages, patterns and counters, two counters giving a minor or major step, the new-project default); locking and Start Next Revision; project versions (what they release, the package and file sets, Exports/Released/V1 – ‹date›, Project History with the baseline and Open Folder, the version pattern).
- **Picture:** `ug-release.png` (both sheets of the example ticked, released as A, "First issue").
- **Try it:** release both sheets (A), move X4 ("A ●"), undo, move again and release V1 (only the logical sheet, as B), Project History. Tried on a copy first; a test now checks it (the change reads "X4 moved"; V1's baseline: Trailer lighting B released, Trailer harness A unchanged).

### Built — part 2, chapter 8 (2026-12-03)

**Asked (user, 2026-12-03):** "continue"

- **Chapter 8, `claude-code.md`:** what Claude Code is (a separate program with its own Anthropic account; Dendrite works without it); connecting once (Tools → Connect Claude Code…, Copy Command, the key kept private, New Key…, the four switches, Port, Recent requests, the status bar words, the note that what it reads goes to Anthropic, several windows); reading and showing (no undo step, no edited mark); change sets (all or nothing, one undo step, never saves, asks in the chat, gets the new findings; what it can change, in groups); the Claude Code Changes panel (colours, Undo, Undo Back to Here…, double-click).
- **Picture:** `ug-claude-changes.png`: one change set made through `win.ai_edit` in the copy (S4 500 mm, PLATE → PLATE_LAMP). **No picture of the Connect window:** it shows the key inside the command, and a picture of it in a public repository would look like a published credential even for a throwaway key.
- **Try it** (for those who use Claude Code): a question about lengths, "show me the splice", one change set of two changes, Undo in the panel. Claude Code's wording varies, so the guide says the answer "should be" the six 3400 mm wires.

### Built — part 2, chapter 9, and part 2 complete (2026-12-03)

**Asked (user, 2026-12-03):** "continue"

- **Chapter 9, `preferences.md`:** what is kept on this computer against in the project (a table; per-sheet View switches kept with the sheet); Your name (Drawn by, offered as Released by, never in a settings file); Appearance (Refined, Classic) and what the colours mean; the tool strip and Customize Tool Strip… (Add →, ← Remove, ▲ ▼, Add Separator, Reset to Standard); the remembered View switches (Scale Check is not remembered — corrected while checking); company frames (Project → Company Frames…: New, Duplicate, Rename, Delete, Import / Export .dhframe, Edit Title Block… with fields, borders and zones, Use for This Project, Default for New Projects; custom fields); settings files and templates.
- **Picture:** `ug-tool-strip.png`.
- **Try it:** your name in a new sheet's Drawn by (with the note that a shared project carries it in the sheets you drew), Classic and back, Wire Colours, Customize Tool Strip and Reset to Standard.
- **Part 2 complete:** the User Guide has its nine chapters (`user-guide.md`; `PAGES` in `help_window.py`), 17 pictures made by `scripts/make_guide_pictures.py`, and tests for the chapters (listed, linked, ending with Try it) and for three Try it results (The Library, Revisions; the example's moves). Part 3 (F1 opening the page for where you are) follows after the hand tests.

### Part 3 decided: F1 opens the guide where you are (2026-12-03)

**Asked (user, 2026-12-03):** "Present 3 again before you start building." Five points were presented; answered **"Build part 3"**, taken as all as recommended (no other choice was given).

1. **How closely F1 follows (A):** the active window, the open sheet's type, the tool that is on, and the window's tab — one table: no project → Getting Started; a logical sheet → Drawing and Wiring (Wire tool → Drawing wires; L / P → Nets and Labels' Net labels / Sheet ports; T → Wire types; K → Changing wires; Markup → Markups; placing → Placing items); a harness sheet → Harness Sheets (S / B → Segments and breakout points; X → Splices on segments; A → Accessories; I / P → Connectors and device references); the Database Editor → The Library (Terminal Groups tab → Terminal groups; Symbol Layouts → Symbol layouts); the Project Navigator → Outputs (BOM → The BOM; Warnings → Design rule check; Nets → Nets and Labels' Finding nets; Segments → Harness Sheets' Lists of lengths). Not chosen: B the window and sheet type only; C also what is selected.
2. **Windows that block the program (A):** Release Revision, Wire Properties … are left out for now: F1 does nothing there (the guide could not be used until the window closed). Not chosen: B open the page when the window closes.
3. **The right place (A):** the page scrolls to the section's heading; Back returns. Not chosen: B the page's top.
4. **Help → User Guide (A):** opens the User Guide page with its chapters; F1 opens the page for where you are. Not chosen: B the start page.
5. **A second key (A):** F1 and Cmd+? (the Mac's help key) both work. Not chosen: B F1 only.

Decided without asking: the table lives in `help_window.py`, and a test fails when a heading it points to is renamed. The key needs a menu command to live in: **Help → Help Here** (F1), so the menu shows the key.

### Built — part 3 (2026-12-03)

- **`help_window.CONTEXT`** (where → page, heading) and **`place_of(active, main)`**: the Guide window → the User Guide page; the Database Editor by its tab; the Project Navigator by its tab; no project; no sheet (Projects and Sheets › Sheets); the open sheet's type and its tool (`SceneMode`), the Markup tool on either sheet type. **`GuideWindow.go_to_heading`**: the heading's block (a Markdown heading, `headingLevel() > 0`) gets the cursor and is scrolled to the top (again once the window has laid the page out); `open_page(…, heading=)`, `show_page(…, heading=)`.
- **Help menu:** Getting Started, **User Guide** (now the User Guide page), **Help Here** (F1 and the system's help key — Cmd+? on a Mac; an application shortcut, so it works from the Database Editor and the Project Navigator too, and Qt keeps it from boxes that block the windows), Keyboard Shortcuts, Glossary …. `MainWindow.help_here()`.
- **Guide:** the start page, the User Guide page and the README say what F1 does; Keyboard Shortcuts (regenerated) lists "F1, or Cmd+? on a Mac — Help Here"; glossary entry **Help Here**. CLAUDE.md: a new tool or window also gets its F1 entry.
- **Tests:** every CONTEXT heading is a heading of its page; F1 by place (no project, logical, Wire tool, harness sheet with the Segment tool — opening Harness Sheets at "Segments and breakout points" —, the Database Editor's Terminal Groups tab, the Navigator's BOM tab, the guide itself); the Help menu's order and keys.
- **Found by the screenshot check:** the first F1 of a session opened the page at its top — the guide window was scrolled before it was shown and laid out. Now `show_page` shows the window first, and `go_to_heading` scrolls again after the layout (at once, on the next turn of the event loop, and after 60 ms), each time measuring the heading anew and only while the same page is shown.

**Released as 0.1.1 (2026-12-03):** "I will release this time without hand test v0.1.1." `APP_VERSION` 0.1.1; the release notes say what is new and that this version was not tried by hand (the maintainer's Mac app row no longer says "tried"); tag v0.1.1 → the automatic builds' draft release.

## 187. Split Wire Here Beside the Line; a Crosshair (Decided and Built 2026-12-16)

**Reported (user, 2026-12-16):** "It does not work reliably, when a wire is clcked or a wire segment sometimes it splits the wire and sometimes it does not." **Asked:** "is it possible to add a cross that follows the mouse pointer? It is easier to work if I have that because you can see if components are aligned. Needs to be toggalable of course." Findings and options were presented first; answered **"All as recommended."**

### Found

A wire can be right-clicked up to 1 mm to either side of its line (`WireItem.shape`), but `split_wire_gap` accepted only a point within 0.05 mm of it. Depending on the zoom, 5 % to 33 % of the places where the menu offered Split Wire Here worked. The message was wrong as well: "Too near the wire's end", while a click exactly on the line was never refused, however near the end.

### Decided

1. **Split Wire Here splits at the point of the wire nearest the click,** on the leg clicked. The message says what is really wrong.
2. **The crosshair's size (A):** thin lines across the whole sheet window. Not chosen: B a short cross round the pointer.
3. **Its place (A):** the nearest snap grid point, so a pin on the grid lies exactly on the line. Not chosen: B exactly at the pointer.
4. **Switching it (A):** View → Crosshair, the key **C** and a tool strip button; off to start with, remembered on this computer. Not chosen: B the menu only.
5. **Where (A):** logical and harness sheets. Not chosen: B logical sheets only.

Never printed or exported. While an item is dragged, the cross follows the pointer, not the item's pins. Decided without asking: with the Wire tool on it stands on the **wire** snap grid, where the click would land; a tool strip customized earlier gets the button once (as with the markup tools, §182), and removed, it stays away.

### Built

- **Split:** `net_queries.split_wire_gap` takes the nearest leg and the nearest point on it, up to `SPLIT_REACH_MM` (1.5 mm) away; the knife (K) uses the same function and is unchanged.
- **Crosshair:** `app/canvas/crosshair.py` (`Crosshair` per `SheetCanvas`; preference `MainWindow/crosshair`), drawn in the view's `drawForeground`, so the scene — printing, PDF, sheet pictures — never has it; a move redraws only the two lines' strips. `SheetCanvas.crosshair_key` (C; a letter while a text markup is typed), `MainWindow._toggle_crosshair`.
- **Tool strip:** `CROSSHAIR` in `STANDARD`, after the markup tools; the button of any command that is a switch is now pressed while it is on.
- **Two older faults found on the way, fixed (the user, 2026-12-16):** while a text markup was typed, the view took F (fit page), G (grid) and Space (pan) instead of the text — `SheetCanvas.keyPressEvent` now passes every key on while `markups.editing`; and the markup tools removed from a tool strip never customized before came back — `save_items` now notes that they were offered.
- **No schema change, no demo project of its own:** the hand test uses Help → Open Example Project. List: `Test Lists/Phase 11t Split Wire and Crosshair - Hand Test List.md`.
- **Tests:** `tests/test_crosshair.py`; in `tests/test_harness_moves.py` a right-click 0.06, 0.3 and 0.9 mm beside the line, and the leg taken near a corner.

## 188. The Crosshair's Colour and Thickness (Decided and Built 2026-12-16)

**Asked (user, 2026-12-16):** "Can you add an option to modify the colour and thickness of the crosshair?" Options were presented first; answered **"As recommended"**.

1. **Colours (A):** Standard (as in §187: the look's selection colour, so it follows View → Appearance) and the eight markup colours. Not chosen: B a free colour picker.
2. **Thickness (A):** Thin, Medium, Thick — 1, 2 and 3 pixels on the screen, the same at every zoom. Not chosen: B millimetres, which would grow with the zoom and cover a pin.
3. **Where (A):** View → Crosshair Look ▸ Colour ▸ / Thickness ▸. Not chosen: B the Preferences window.

Starts as it was (Standard, Thin); remembered on this computer for all sheets; the lines stay slightly see-through.

**Built:** `crosshair.COLOURS`, `WIDTHS`, `save_look`, `hex_colour`, `Crosshair.read_look` (preferences `MainWindow/crosshair_colour`, `crosshair_width`); `MainWindow._build_crosshair_look`, `set_crosshair_look`, `_show_crosshair_look` (also on a change of Appearance). With the crosshair off, the status bar says that C shows it. No schema change. Tests in `tests/test_crosshair.py`; hand tests L1–L5 in the 11t list.

**Hand test of §187 and §188 (user, 2026-12-16):** "what was added today works." (Reported as a whole; the list is not marked test by test.)

**Released as 0.1.2 (2026-12-16):** "This is a new release. Commit and push." `APP_VERSION` 0.1.2; the release notes name the crosshair and the fixes; tag v0.1.2 → the automatic builds' draft release, the maintainer's Mac app added by hand.

---

*Last updated: 2026-12-16*
*Status: Phase 4 complete (section 44). Project files are schema-versioned and migrated on open (section 45; schema version 28). **Phase 5 complete** (sections 46–53). **Phase 6 complete:** 6a (sections 54–62, 64–74), 6b (63) and 6c (83: jumper lengths and loop symbol, connector wiring tables; 84: view toggles for loops and table leader lines). Gaps closed before Phase 7 (sections 75–79): Ruff/Pyright clean, sheet ports join nets and carry wire types, deliberate junctions with Replace with Splice. **Device Tree layout per §27** (section 80): groups, wire IDs, port-joined wires as one physical wire, looms. Projects are edited in a working copy and saved explicitly (section 73). **Phase 7a** (section 94): harness accessories. **Phase 7b** (section 98): BOMs, wire list and segment report in the Project Navigator. Sheet tabs and split view (sections 101–102). **Phase 7c** (sections 105–106): Excel / CSV / PDF exports — BOM and Manufacturing workbooks per harness, Infrastructure. **Phase 7 complete.** **Phase 8a** (sections 107, 109): multi-core and HV cables. Sheet ports carry nets, never name them (section 118); sheet zones and port cross-references decided (section 119); built: sheet frame with zones, sheet numbers (section 120), the port's new look with zone references (sections 121–124). Symbol Layouts in the library decided (section 125), built (section 129; schema version 22). Net labels only show their net, joining by name asks first: decided (section 126), built with Cut Net Here and Separate from Net (section 128; schema version 21). Glossary decisions D1, D2, D11, D16, D17 built in the UI (section 127): item / instance wording, pin type drop-down, ID Tag, orphaned in grey italics. **Phase 8b** (sections 131–132; schema version 23): HV connectors — Parts Assembly Table with base connectors, BOM lines, HV Assembly export, HVIL pins, HV checks. Moving items between harnesses, Rename / Delete Harness, Split Wire Here and Split Wires Along a Line: decided (section 134), built (section 135). **Phase 8c-1** (section 136): busbars and Infrastructure (glossary D8). **Phase 8c-2** (section 137; schema version 25): mating — Mates with lists, mated while snapped together, nets through the pair, Unmate — and busbar hole positions, calculated rating, ring size check. Nets and wire properties in the Properties panel (section 138). 8c-3 decided (section 139; D13): internal part numbers (section 140), devices with built-in connectors and attached cables, cable assemblies and device assemblies built (section 141). A device's box: pin layout, built-in connectors on the border, eight grips (section 142; schema version 28). **Phase 8 complete.** Roadmap changed (section 143): next is **Phase 9 — Operations and Undo**, after the Device Box Layout and Phase 8c-3 hand tests; then Phase 10 — AI Integration (MCP); title block, print and DXF (the old Phase 9) is now Phase 11. No wire into a device's own connector (section 146): refused when drawn, DEVICE_PIN_WIRED replaces DEVICE_UNMATED. **Phase 9** started (section 147): Undo / Redo built — the database records every change, one user action is one step, Save keeps the history; the callable operations for the AI's write tools follow with Phase 10b. Connectors fitted on flying leads on the sheet (section 145 decided, section 148 built; schema version 29): a lead's loose end dragged onto a connector, extensions, Save as Device Assembly. Phase 10a decided (section 149): Claude Code reads and shows the open project through an MCP server inside Dendrite (official `mcp` package, local only, with a key, one-time setup); built (section 150): Tools → Connect Claude Code…, 13 read tools and show; reading no longer marks the project as edited. Hand-test fixes (section 151): show on a harness sheet or a named sheet; File → Open Project in New Window. **Phase 10b** decided and built (section 152): Claude Code changes the project through operations — one edit is one change set, all or nothing, one undo step, reviewed in the Claude Code Changes panel; questions come back as join / confirm parameters; new rule-check findings go back to it. Phase 10c decided (section 153): new items placed automatically beside what they connect to, wires routed automatically or refused, cross-sheet connections as sheet port pairs, new logical sheets; built (section 154). **Phase 10d** decided and built (section 155): components, pins, terminal groups and Mates with from datasheets Claude Code reads, a datasheet link, adding and changing existing components switched separately. **Phase 10 complete.** **Phase 11** decided (section 156): five steps 11a–11e; a standard ISO 7200 title block, a company frame from DXF with 11d; every sheet landscape; revisions per sheet; PDF from the drawing with clickable sheet ports; DXF export as section 23. Not built yet. **Moving items between logical sheets** decided (section 157) and built (section 158): drag onto a tab, a Sheet tree row or another area, or Move to Sheet; outlines on the cursor, red on a collision, which cancels the move; wires to items that stay bridged by sheet port pairs — the same physical wire; one undo step; Claude Code's `move_to_sheet`. **Phase 11a** decided and built (section 159; schema version 30): the standard title block (180 × 40 mm, ISO 7200) from the project's and the sheet's fields, edited in one dialog, shown on new sheets and off on sheets from before; frame and zones switchable per sheet; new sheets landscape, Make Landscape on an empty sheet; Claude Code fills the fields. **Phase 11b** decided and built (section 160; schema version 31): a draft shows "–"; Release Revision with the revision table (the last five); a released sheet is changed when what it shows differs from its release, whatever caused it, with a project setting for what counts; free numbering patterns with stages; locking with Start Next Revision. A second title block layout, the 20 mm bottom strip with the logo in the middle, chosen per project (section 161). **Phase 11c** decided (section 162): part 1 built — Export PDF and Print (at sheet size, fitted, 1:1 tiles, long pages); part 2 built — the drawing package (cover, sheet index, reports), sheet ports as links, bookmarks, named publications; part 3 built (schema version 32) — a released sheet's PDF, project versions with a baseline and Project History, harness file sets, all written to Exports/Released on Save. **Phase 11c complete** (hand tests open). **11e before 11d** (section 163; schema version 34): **built — Phase 11e complete, hand tests open** (2a: drawn symbols for devices, the symbol editor, 15 starter symbols; 2b: correcting views, Import DXF, the New Device flow); **11d part 1 built** (section 164; schema version 36): company frames drawn in the editor, custom fields, borders for any page size — a title block with fields, borders per paper size with their own zones, a third title block layout; 11d part 2 (DXF export) not decided — connector and device views from STEP (the harness block shows the top view, the pin side view as a second instance), a 3D Model panel, then Dendrite's own symbol editor for every device (pins, built-in connector spots, cable pins; resized in steps on the grid), a starter set, a guided New Device flow, Claude Code importing views and drawing symbols; no multi-part devices (D10 dropped). 11d (DXF export, company frame) after it.*
