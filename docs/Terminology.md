# Dendrite HELMS — Terminology

The words the program uses, what each one means, and where to find it.
This is the groundwork for the How-to guide.

**Markers**
- **[DECISION]**: the term can't be explained cleanly yet, because a design
  decision is missing or the program uses more than one word for it. Each one
  points to a numbered question in *Open decisions* at the end.
- **[PLANNED]**: decided but not built yet. The guide should leave it out or
  mark it as "coming".
- **(§n)**: the section of `docs/design-log.md` with the full reasoning.

*Last updated: 2026-10-19 (design log up to §136, schema version 24).*

---

## 1. The program and its files

- **Dendrite HELMS / Dendrite**: the full name and the short name.
  *Harness, Electrical Logic Manager and Simulations.* A tool for designing
  wire harnesses, from the schematic to manufacturing documents.
- **Project**: one design, such as a vehicle's whole electrical system. It is
  stored in one file.
- **Project file (`.dhelms`)**: holds the sheets, the items, the wires and
  the project's own **library**. A `.json` snapshot is written next to it on
  Save.
- **Working copy**: opening a project makes a temporary copy, and all edits go
  into that copy. The `.dhelms` file changes only on **Save** (Cmd+S). Close
  without saving throws the edits away. The window title shows a dot or `*`
  while there are unsaved changes. (§73)
- **Undo / Redo**: Edit → Undo takes back one **step** — one user action
  (a drag, a finished wire, a dialog's Save, a menu command), named in the
  menu ("Undo Draw Wire"). Edit → History goes back or forward several
  steps. Covers the drawing and the library; kept across Save, gone when
  the project is closed; 100 steps. (§147)
- **History panel**: the steps of the undo history below Properties, the
  latest on top, each with what it changed ("Move — A10"). Undone steps
  stay on top in grey; the bold row is the project's present state;
  clicking a row goes there; "Project opened" undoes everything. (§147)
- **Backup on upgrade (`.dhelms.vN.bak`)**: when a project file from an older
  version is opened, the program first writes a copy of it next to the file,
  then upgrades the file. (§45)
- **Datasheet** (a component's General tab): the file path or web address of
  the datasheet it was taken from, shown as a link on its page in the
  Database Editor. Claude Code fills it when it adds a component from a
  datasheet; what the datasheet does not give is left empty and listed
  ("not in the datasheet: …"). (§155)
- **Start Window**: the list of recent projects shown at startup (File → Start
  Window…). (§88)
- **Open Project in New Window** (File, Ctrl+Shift+O): opens another project
  beside the one already open, in a window of its own. Each window is a
  separate Dendrite with its own Save, Undo and unsaved-changes mark; on
  macOS the Dock shows each one. Claude Code reads the window that started
  first; the others show **AI access: off**. (§151)
- **Exports folder**: the default folder for exports, an `Exports` folder next
  to the project file. (§106)
- **Guide** (Help menu): the user guide in a window of its own — Getting
  Started (a tutorial building a trailer lighting harness), the User Guide
  (one chapter per topic, each ending with "Try it"), Keyboard Shortcuts and
  this Glossary, with a search.
- **Help Here** (Help menu, **F1**, or **Cmd+?** on a Mac): the guide at the
  page and section for where you are — the window, its tab, the sheet's type
  and the tool that is on (the Wire tool → Drawing wires). Not from a window
  that blocks the others, such as Release Revision. The same pages are in `docs/guide/` on
  GitHub. (§186)
- **Example project** (Help → Open Example Project): a copy of an example
  (Trailer Lighting — the Getting Started result — or the full demo), saved
  where you choose and opened; the example itself stays as it is. (§186)
- **Report a Problem…** (Help menu): opens a new problem report on GitHub with
  the Dendrite version and the system filled in. (§186)

## 2. Windows and panels

- **Project Window (main window)**: the sheets, the Sheet tree, the Device
  Tree, the Properties panel and the menus.
- **Data menu**: the main window's last menu, holding the **Database Editor**
  and the **Project Navigator**. (§174)
- **Database Editor** (Data menu, Ctrl+D): the component **library** of the
  open project, in the tabs Components, Terminal Groups, Module Library and
  Symbol Layouts; New Device…, Symbols…, Import… and Export… are buttons at the
  right of the tabs. You create and edit components, pins, Terminal Groups and
  symbols here, then click "Place on Sheet".
- **Project Navigator** (Data menu, Ctrl+Shift+P): a separate window with the report tabs
  **Nets**, **Warnings** (DRC), **BOM**, **Wire List** and **Segments**, plus
  Export buttons.
- **Sheet tree (Sheets panel)**: every sheet, in folders. Open sheets are
  marked "•", and the active sheet is bold.
- **Device Tree**: everything placed in the project, organised by vehicle
  section and by harness (see §6 of this file).
- **Properties panel**: the selected item's designation, component,
  *Assigned to*, *Location note* (the **Item Properties** box) and its
  **Instances**. You edit them and click Apply Changes. (§138:)
  - **Pins and Nets**: the selected item's (or items') pins with their nets
    and wires ("X10:1" when several are selected). Double-click a net and
    type a name: the net is renamed on every sheet at once, Enter — no
    Apply; a name another net has asks "connect?". A pin with no wire shows
    "—" (a net needs a wire); a mated pin shows "via X53:1".
  - **Wires page** (wires selected on a logical sheet): the wires with their
    net, from and to; nets renamed the same way. **Same Net for All…** puts
    them all on one net with one question. **Properties for all N wires**:
    wire type, expected current, terminals (Keep / Automatic), harness,
    loom — "— several —" where they differ, and **Apply to N Wires** changes
    only what you changed. A conductor keeps its cable's wire type. One
    wire: **Wire Properties…** for everything else (wire ID, length).
- **Sheet tab**: each open sheet is a tab. Closing a tab only closes the view;
  nothing is deleted. (§102)
- **Area / Sheet Layout**: the drawing space can be split into One Sheet,
  Left | Right, Top / Bottom or Four Quadrants (View → Sheet Layout). The
  **active area** is the one clicked last, outlined in blue. Menus and tools
  act on it.
- **Show Found Items in** (View): when you jump to an item, either **All
  Visible Areas** select it too, or only the target sheet does.
- **Mode label**: the badge at the bottom right that shows the active tool
  (SELECT, WIRE, SEGMENT …).
- **Status bar**: hints, results and the reasons something was refused. Many
  "why" answers appear only here.
- **Minimap / Rulers**: the overview in the corner of a sheet, and the mm
  scales along its edges.
- **Connect Claude Code…** (Tools menu): the one-time command that lets
  **Claude Code** read the open project (including unsaved edits) and point
  at items, wires and nets on the canvas (**show**: Dendrite switches to the
  sheet, selects and zooms — the sheet you are on if they are drawn there,
  a sheet Claude Code names, or their harness sheet when asked, §151), and
  change the project (a **change set**, below) — the second tick **Let
  Claude Code change the project** switches that off. Dendrite listens
  only on this computer and only for programs that have its **key**, which is
  part of the command; **New Key…** makes another. The same window has the
  Off switch, the port and the **Recent requests**. Status bar: **AI access
  on** / **Claude Code connected** (it read the project in the last 10
  minutes) / **AI access: off** (could not start, e.g. the port is in use).
  Reading is not an edit: no undo step, no "— Edited". (§149, §150)
  Two more ticks for the library (§155): **Let Claude Code add new
  components to the library** (on) and, under it, **…and change components
  that are already there** (off) — a change to a component reaches every
  item made from it, so its line in the Changes panel says "used by N
  items".
- **Change set**: what Claude Code changes for one request — renames, wire
  properties, segment lengths, items moved between harnesses, deletions,
  new items placed in free space beside what they connect to, wires drawn
  between pins (refused when there is no clean path), sheet port pairs
  across sheets, new sheets (§154) —
  all made or none (a change it may not make takes back the ones before it,
  and Claude Code is told why). One undo step, "Claude Code #3: <title>".
  Where Dendrite would ask you ("connect these nets?", "move the wires
  along?"), Claude Code asks you in the chat first. It never saves. (§152)
- **Claude Code Changes panel** (a tab beside History; Edit → Show Claude
  Code Changes Panel): the change sets, latest on top, each with what it
  added (green), changed, removed (red) and the rule check's new findings
  (amber); kept / undone. **Undo** takes the latest back; **Undo Back to
  Here…** an older one together with every step after it (undo goes back in
  order). Double-click a line to show what it added. (§152, §154)

## 3. The library (Database Editor)

- **Library**: the components available to the project. It is stored inside
  the project file, not shared between projects (until Phase 12).
  **Library → Import Library… / Export Library…** moves components between
  projects as JSON. The program ships with a **seed library**
  (`seeds/components.json`) of demo components. (§35, §44)
- **Component**: one catalogue item in the library, such as a connector
  housing, a wire type, a terminal or a conduit. It is stored once and used
  many times. Always called *component*, never *part*; only **part number**
  keeps the word (decided, D1).
  - **Name**: the internal library key, unique in the project. It follows the
    naming style guide (e.g. `WIRE-1.5mm²-RD`, `DT04-2P`, `FUSE-10A-STD`).
    (§36)
  - **Part number**: the manufacturer's catalogue number, copied from the
    datasheet and never invented. BOM lines are grouped by it.
  - **Component type / sub-type**: what kind of component it is. The types
    are below.
- **Device**: a box-like unit such as an ECU, relay, fuse, sensor, lamp or
  motor. It sits in a **vehicle section**, not in a harness. On sheets it is
  drawn as a box. Default prefix **A**.
- **Connector (LV)**: a connector housing, the end of a harness. It belongs to
  exactly one harness. It is drawn as a column of pin stubs. Default prefix
  **X**.
- **Connector (HV)**: a high-voltage connector, a library type of its own.
  It is placed and wired like any connector; it has HV attributes (voltage
  class B/C, shield continuity, assembly torque and tools, post-assembly test
  voltage, insulation resistance, IP rating) and a **Parts Assembly Table**.
  HV is shown in **orange**, never with a ⚡ symbol: an orange outline on its
  harness-sheet node, an orange icon in the Device Tree, orange cavities in
  wiring tables. (§18, §107, §131, §132)
  - **Parts Assembly Table** (its page → **Assembly**): the parts an HV
    connector is made of, as rows: role (housing, HV terminal, shield clamp,
    shield ring, seals, CPA, TPA, HVIL, EMC shell, cover, backshell, bolts),
    part number, description, quantity **per connector** or **per used
    cavity** (its wired cavities, not its HVIL pins — they take an LV
    terminal), assembly step and a note (torque, tool).
    Each row is a line of the harness BOM (**HV assembly parts**); the
    Manufacturing export lists the steps (**HV Assembly** sheet).
  - **Base connector** (**Based on**): an HV connector of the same series
    whose rows another one shows too, in grey ("from base"). A base row can
    be **replaced** by another part or **hidden**; a change to the base
    reaches every connector based on it; a base cannot be deleted while
    used. **Copy Rows From…** copies another connector's rows once.
  - **HV checks**: an HV wire on an LV connector, or an LV wire on an HV
    connector's cavity that is not an HVIL pin, is an error; an HV connector
    without a Parts Assembly Table is a warning.
- **Pin**: a numbered connection point of any component — connector, device
  or splice — with a pin number, pin name and gender. Wires are drawn to pins
  ("X1 pin 3"). A device's screw terminals are pins too ("relay pin 30").
- **Cavity**: a numbered position in a connector housing, where a terminal
  sits. A connector's pins are its cavities: pin 3 and cavity 3 are the same
  position. The guide says *cavity* when it talks about the housing (wiring
  tables, cavity plugs, seals, manufacturing exports) and *pin* everywhere
  else. (D3)
- **Pin Table**: the dialog where a component's pins are listed, numbered,
  named, given a gender, a **pin type** and a **Terminal Group**. Gender and
  pin type are drop-downs; **Gender for selected pins** and **Terminal Group
  for selected pins** set many rows at once. (§127)
- **Pin type**: the pin's job: **signal** (default), **power**, **ground**,
  **shield** or **HVIL** (the interlock pins of an HV connector — the only
  cavities of an HV connector that may take LV wires). Only HVIL is used by
  a check so far. (D11, §131)
- **Gender (male / female)**: the gender of a pin's contact. A female cavity
  is drawn as an open half-circle and a male one as a short thick bar. Two
  connectors can only mate if their genders are opposite. A pin whose gender
  is **not given** (neither on the pin nor on its connector) is drawn as a
  plain line end and mates with any pin (§173). In prose, a male
  contact is a **pin contact** and a female one a **socket contact**. Gender
  belongs to contacts only: a connector is never "male" or "female". (D4)
- **Plug / receptacle**: the two halves of a mating connector pair, named by
  their housing. Watch out: a **plug holds female (socket) contacts** and a
  **receptacle holds male (pin) contacts**, the opposite of what many people
  expect. Deutsch DT06 is a plug, DT04 a receptacle; the naming guide's `P`
  stands for plug. (D4)
- **Mating face / back of the connector**: the stub ends are the mating face,
  where the counterpart connector meets it. Wires attach at the **back**, on
  the spine. (§52)
- **Mating system**: a connector attribute such as "DT". Information only
  since §137: which connectors snap together is the **Mates with** list.
- **Mates with** (a connector's page → **Mating** tab): the connectors this
  one may mate with, decided in the library (DT06-2S mates with DT04-2P).
  Adding one lists it both ways. Only connectors with the **same pin
  numbers** can be listed; gender is not checked (hybrid housings). A
  connector with an empty list snaps onto nothing. Library export / import
  carries the lists (`mates_with`). (§137)
- **Internal part number**: the company's own part number for a library
  component (General tab), beside the manufacturer's **part number**.
  Optional; unique in the library ignoring case (a duplicate is refused);
  typed by hand — numbering is left to an ERP system. Shown in the library
  list (and found by its search) and as the **Internal P/N** column of the
  BOMs and exports; a device assembly gets one too. (§140)
- **Tool strip**: the row of icons under the title bar (§178): File, Edit, the
  open sheet's drawing tools, the markup tools, the Crosshair, Rule Check and
  Export PDF, Database Editor and Project Navigator; a drawing tool's button
  stays pressed while it is on.
  **Customize Tool Strip…** picks and orders the buttons (kept per user);
  View → Show Tool Strip hides it.
- **Settings file** (`.dhsettings`): project standards, the company frame /
  logo / custom fields and personal preferences, exported and imported with
  File → Export / Import Settings… (§179); never the user's name or the
  Claude Code key. **Template**: an empty project with a library, standards
  and company frames (File → Save as Template…, New Project from
  Template…).
- **Orient Items by Hand** (Sheet menu, harness sheets): top views and test
  points stay as turned with R (90°), Y and X (mirror) instead of facing
  their segments (§177).
- **Value** and **Rating**: what a device is, written as on a drawing —
  Value "2.2 kΩ", "2N3904", "10 A"; Rating "1/4 W", "32 V" — kept exactly as
  typed, on the device's library page. Devices only. Every item made from
  the component shows its value **under its designation** on the sheet (a
  drawn symbol's **{VALUE}** field puts it elsewhere; the rating is drawn
  only where a symbol has a **{RATING}** field). An item can have its **own
  value** (Properties; empty = the component's again, shown in grey) and a
  **Show value** tick that hides it on that item. The BOM has **Value** and
  **Rating** columns when a line has one; different values are different
  lines. (§175)
- **Terminal**: a crimp contact or end fitting pressed onto a wire end.
  Sub-types: **Signal Terminal, Power Terminal, Ferrule, Ring Terminal, Fork
  Terminal**. Each has a wire cross-section range. Default prefix **T**.
  *Terminal* means only this crimped component, never a connection point
  (catalogues often say *contact*). (D3)
- **Terminal Group**: a named rule set that is attached to cavities in the Pin
  Table. It says which terminal fits which wire cross-section, which **seal**
  fits which wire outer diameter, and which **cavity plug** closes an empty
  cavity. With it, terminals are chosen automatically. (§40, §47)
- **Seal (wire seal)**: a rubber seal per wire in a sealed cavity. It is
  chosen by the wire's **outer diameter** from the Terminal Group.
- **Cavity plug**: a blind plug for an unused cavity. It is counted in the BOM
  for empty cavities whose group has one.
- **Wire (component) = Wire type**: a single-core wire specification:
  cross-section (mm²), colour, insulation, outer Ø, voltage and temperature
  rating. A drawn wire's **wire type** is the **Wire** component it is made
  from, just as X1 is made from DT04-2P. (D15)
- **Colour codes**: ISO 6722 two-letter codes (BK, RD, BU, GN, YL …). `GN/YL`
  is the earth colour; `GN-YL` is green with a yellow tracer. (§36)
- **Multi-Core Cable / HV Cable**: a cable with several conductors in one
  jacket, with a **conductor table** (number, colour, mm²), shield, jacket and
  outer Ø. HV cables have extra shield, jacket and safety fields, and are
  orange. Default ID **C001**. (§109)
- **Cable Conductor (core)**: the wire type of one conductor inside a cable,
  named `CORE-…`. It is made automatically when a wire is assigned to a cable,
  and is not offered as a normal wire type.
- **Splice (component)**: a crimp or solder joint that joins several wires
  into one net. The library component has a **maximum total cross-section** and a
  **maximum port count**. Default prefix **SP**.
- **Harness accessory**: a physical piece placed along a harness on the harness
  sheet:
  - **Span accessories** (they have a start and an end): **Conduit**,
    **Corrugated Sleeve**, **Tape**.
  - **Point accessories** (they sit at one spot): **Clamp**, **Grommet**,
    **ID Tag** (a printed tag on the real harness, e.g. "X7 FEED"). (D16,
    §127)
  - **TPU Splitter Y / T / 3-Axis**: a 3D-printed piece at a breakout point
    that joins the conduits of three branches. One library component per
    configuration; the part number encodes it (`SPL-Y-16-16-20`). (§16, §94)
- **Symbol**: how a component is drawn on a sheet. Today the program
  generates it: connectors as pin columns, devices as boxes, splices as dots.
  A device can instead use a **drawn symbol**
  (§163). Symbol slots (several symbols per part) are dropped: a device keeps
  all its contacts on one sheet. (D10)
- **View (of a part)** (built, §163 part 1): a fixed picture of a
  connector or device seen from one side — **Top, Bottom, Pin side, Cable
  side, Side** — made from the manufacturer's STEP model (Views tab →
  Import from STEP…). On a harness sheet the connector's block shows its
  **top view**; the **pin side view** is a second instance of the connector
  beside it. The library also keeps a **3D model** of the part for the
  **3D Model** panel. (§163)
- **Drawn symbol** (built, §163 part 2a): a symbol drawn in the
  **symbol editor** (Library → Symbols…), shared by many parts: lines, texts,
  fields ({DESIGNATION} …) and points — **pins** (a **cable pin** is the pin
  an attached cable starts at) and **built-in connector spots**. Pins are fixed where drawn; resized
  only in steps that keep every pin on the grid. A part chooses *Box, as
  today* or a drawn symbol. (§163)
- **Symbol layout**: a named layout of a symbol's texts, per symbol type
  (connector, device, splice, sheet port, net label): for each text whether
  it is shown, how far it is moved (mm), its size (%) and its alignment.
  Only the texts move; the symbol itself is still generated. Made in the
  Database Editor's **Symbol Layouts** tab (§174). One layout per type is
  its **default**; a component can choose another on its page (**Symbol
  layout** drop-down); sheet ports and net labels use their type's default.
  Every project starts with **Standard** (nothing changed). The open sheets
  follow a change at once. (§125, §129)
  - **Anchor (Placed from)**: the point of the symbol a connector's or
    device's designation and name are placed from — its top, middle or bottom,
    each left, centre or right. X is from the anchor, Y to the text's top, so
    the text keeps its distance from that edge on connectors of any pin
    count and boxes of any size. Dragging a text picks the nearest point.
    Other texts (pin numbers, splice, port and label texts) move from their
    standard place. The alignment says which end of the text sits at the
    anchor. (§130)
- **Symbol editor** (built, §163 part 2a): Dendrite's own window for
  drawing symbols and correcting views (Views tab → Edit…), with Import DXF…
  as a starting point. (§163)
- **Busbar**: fixed copper vehicle infrastructure, a library type of its own
  (prefix **BB**). Its **holes** are its pins (Hole 1, 2 …), each with a
  **stud size** (M6, M8 …; the Pin Table's **Stud** column for a busbar). It
  has a current rating, material and cross-section. Drawn on logical sheets
  as a copper-coloured bar with its holes; on harness sheets it is a
  reference node. It belongs to a vehicle section, never to a harness. Wires
  end on its holes with **ring terminals** (give the holes a Terminal Group
  of ring terminals and they are chosen automatically). Checks: the wires on
  a hole carrying more current than the busbar is rated for, and a wire on a
  hole without a ring terminal, are warnings. (§136)
- **Test contact**: a library type of its own (designation letters **TC** —
  TC1, TC1.1 …; **TP** in parts and projects made before 2026-11-24, kept
  until renamed, §180) for
  a test pin, Faston, alligator clip or banana jack: one contact, no length.
  Placed as a **set**: Dendrite asks **How many?** and makes the set TP1 (no
  symbol of its own) with its contacts **TP1.1, TP1.2 …**, each drawn in
  violet as a lead from an open diamond (where the wire attaches) to a
  connector's female half-circle or male bar, by its **Gender** (an arrow
  tip when unspecified: clips, probes), and moved on its own (§171). A contact's tip snaps
  onto **any pin of any connector** (any gender, any number: for testing
  everything is allowed) and its wire joins that pin's net; the pin it sits
  on is shown under it ("→ A2-C1:7"). A set in a harness is in that
  harness's BOM under **Test contacts** and on its harness sheet; sets in no
  harness are the project's **test material**. Not called "test lead" (that
  suggests a wire with a length). Check: a contact on no pin is a warning
  (TEST_CONTACT_LOOSE). (§169) A contact also goes on a **device's own pin**
  (a resistor lead, a transistor's base, a supply post), in line with the
  pin. **A device pin holds wires or a test contact, never both:** a contact
  put on a wired device pin is **inserted** — the pin's wires move onto the
  contact's diamond, keeping their wire ID, net and type — and a new wire to
  such a pin is refused ("draw the wire to the test point instead"). The
  pin then shows its net "via TP3.1". (§176) A test contact is treated as
  a **special kind of connector**: it draws its texts with the **Connector**
  layout, moves like a connector, holds a connector back when moving
  harnesses, and is listed in the Connector Pin Table. Its **Pin** — the
  terminal used for it (a Molex pin, a Faston …), chosen in Properties for
  one or several test points at once — is counted under Terminals in the
  BOM and checked against its wire's size; **Show pin** (off by default)
  writes the pin's part number under it. The pin it sits on is no longer
  written on the logical sheet. Its texts have a **layout kind of their
  own**, **Test contact** (Designation, Pin), in the Symbol Layouts tab —
  connector and device layouts do not move them. (§176)
  - **Hole position and purpose** (Pin Table, busbars): each hole's
    **position from the end** (mm) and what it is for ("Main +"). With every
    hole's position given, the holes are drawn where they are, scaled to the
    bar. (§137)
  - **Calculated rating**: from the cross-section and material (copper;
    aluminium × 0.78), **open air** or **enclosed** (× the enclosed factor,
    0.8), at the project's ambient temperature with the bar no hotter than
    its **max. temperature** (105 °C). A **datasheet rating**, when entered,
    is used instead. The busbar page shows "Calculated: 214 A (open air,
    85 °C)". (§137)
  - **Ring size check** (BUSBAR_RING_SIZE): a ring terminal's inner
    diameter must fit the hole's stud — not smaller than it, at most 1 mm
    larger (an M8 ring, 8.4 mm, fits M8; on M10 it is too small). (§137)
- **Cable assembly** (library type, prefix W): a factory-made cable with
  fixed ends, bought as one part number with a fixed length. Its **Parts**:
  the library cable, the length, **End A** / **End B** (a connector or
  flying leads) and which pin each conductor goes to. Placed as one item
  (W5) with no symbol of its own: its ends are their own connector symbols
  (W5-X1 End A, W5-X2 End B), its conductors drawn already and locked. In a
  harness it is routed through segments like a cable and is one BOM line
  (**Cable assemblies**); on its own it is in the Infrastructure BOM. Its
  ends mate like any connector. Check **ASSEMBLY_LENGTH**: its route differs
  from its length by more than 5 mm. (§139, §141)
- **Device assembly** (library type): a device plus the connector(s) fitted
  to its open-end attached cables, ordered as separate parts and put
  together in a separate assembly step. Its **Parts**: the device, and the
  connectors fitted to its open-end cables — one or several per cable —
  each with its slot and the cavity of each conductor going into it (and
  a lead's extension, when it was saved from the sheet).
  Placed as the device (the Device Tree shows "[PUMP-KIT]" after it), the
  fitted connector drawn with "· fitted". In the section / Infrastructure
  BOM: a line under **Device assemblies**, and its parts — the device, the
  fitted connectors, their terminals and seals — under **Device assembly
  parts** ("for A2 (PUMP-KIT)"); the Infrastructure export has a **Device
  Assemblies** sheet. It has its own internal part number. (§139, §141)
- **Fitting a connector on the sheet**: select a flying lead, drag its
  loose end onto a pin of a free connector — the connector becomes a
  **fitted** part of the device (X16 → **A10-X16**, the next free number
  if the device uses X16 already), in no harness. One cable's leads may go
  into several connectors. The device is then the **device assembly** of
  the library that has the same connectors fitted the same way, or the
  plain device with the check **ASSEMBLY_NOT_IN_LIBRARY** until
  **Save as Device Assembly…** (right-click the device). Deleting a fitted
  connector removes it from the device; its leads end loose. (§145, §148)
- **Extension** (of a flying lead): a wire drawn from a lead's loose end to
  a connector fitted to the same device. Part of the device — in no
  harness, not in the Wire List — but edited like any wire; its length is
  typed (check **EXTENSION_LENGTH** until then). A splice put at the joint
  (Replace with Splice) is the device's **joint** (A10-S1). (§145, §148)
- **Parts** (a device's, cable assembly's or device assembly's page → the
  **Parts** tab → Edit Parts…): what it is made of; see *Device
  configuration*, *Cable assembly*, *Device assembly*. A component used as a
  part cannot be deleted. (§141)
- **Device configuration 1–5**: how a device connects:
  **built-in connectors** (separate connector components the device refers
  to, drawn as their own symbols tied to the device, nested under it in the
  Device Tree, designated inside it: **A1-X1**), an **attached cable**
  (fixed length, ending in a connector or in **flying leads** — loose wire
  ends, like wires connected to nothing), or both; a device can have
  several attached cables. The number follows from what the device has (its
  Parts tab, the Device Tree's tooltip): 1 built-in connectors; 2 / 3 an
  attached cable ending in a connector / flying leads; 4 / 5 the same with
  built-in connectors; "4 and 5" with both kinds of cable. Placing the
  device places its parts too, nested under it in the Device Tree and moved
  with it. A built-in connector sits with its vertical line on the device's
  border, facing out; drag it to slide it along the border and round the
  corners; it follows when the box is resized or turned. Under the device
  in the Device Tree also its attached cables with their conductors (Cmd+click
  a conductor on the sheet to find it). (Appendix B, §139, §141, §142)
- **Pin layout** (a device's box): where its pins sit on the border. The
  library's default is each pin's **Side** (the device's Pin Table: left,
  right, top, bottom; new pins: the first half left, the rest right). In a
  drawing, drag a pin circle (no need to select the device first; the one
  under the mouse is drawn larger and blue — also under a built-in
  connector's texts; the square handles are the resize grips) along the border to another
  spot or side — it lands on the sheet's wire grid, and that drawing then
  has its own layout; right-click
  → **Reset Pin Layout** for the library's again. (§142)
- **Resize grips** (a selected device): eight — the corners and the middle
  of each edge; the opposite edges stay put. (§142)
- **Attached cable**: defined on the device in the library (its Parts: slot
  W1, library cable, fixed length, an end connector with its slot or flying
  leads, each conductor's device pin and end pin). Placing the device places
  its end connector too; the conductors are drawn pre-wired and locked, as
  one cable named A1-W1. On a harness sheet, once the end connector is mated
  with a harness connector, a dashed line "A1-W1 🔒 500 mm" from the
  device's reference to that connector — not a segment, not routed through
  the harness. It and its end connector are part of the device's part
  number, in no BOM. (§139, §141)
- **Pre-wired conductor**: a conductor of an attached cable or a cable
  assembly, drawn with it as a grey double line. Locked: not deleted, cut
  or split on its own (right-click says whose it is) — move or delete its
  item; its legs can be dragged to tidy its route (§142). A wire drawn from a flying lead's loose end is joined to
  it by a junction. Not in the Wire List. (§141)
- **DEVICE_PIN_WIRED**: a wire drawn into a connector that is part of a
  device or a cable assembly (built-in, cable end, fitted, assembly end).
  Drawing one is refused — snap a mating connector on and wire to that;
  the check (an error) finds those of older drawings and those moved onto
  a pin. Replaces DEVICE_UNMATED. (§146)

## 4. Organising the project

- **Vehicle section**: a physical area of the vehicle (Engine Bay, Dashboard,
  Door – Driver …). **Devices** are filed under sections. A harness does
  **not** belong to a section, because it runs through several. (§47)
- **Harness**: everything built and delivered as one piece: its connectors
  and splices, every wire and cable between them, the terminals, seals and
  cavity plugs in its connectors, and its looms and accessories. The
  **devices** it plugs into are not part of it; they belong to a vehicle
  section and appear on the harness sheet only as references. It has its own
  BOM and its own harness sheet. Rules: **one connector, one harness**; **one
  wire, one harness**; **one harness sheet per harness**. (D14)
- **Assigned to**: the single choice on an item: a vehicle section **or** a
  harness, never both. (§44) With several items selected (on a logical
  sheet or in the Device Tree) the Properties panel shows one "Assigned to"
  for all ("— several —" while they differ). (§134, §135)
- **Moving to another harness**: "Assigned to", Device Tree → right-click
  → **Move to Harness ▸**, or dragging items onto a harness. It is refused
  while an item is still drawn on its old harness sheet (delete it there
  first; logical sheets don't count), or while one of its wires runs to an
  item that stays behind (cut it first, or move that item too). Open ends,
  devices, items moving along and items already in the target harness are
  fine. Before a move, the wires going along are listed; moved wires leave
  their loom, and an ID another wire of the target has falls back to the
  automatic one. (§134, §135)
- **Split Wire Here** (right-click a wire): a small gap where you clicked; two
  wires with the same net and properties, the second a new wire ID. Works on
  a straight wire too. **Split Wires Along a Line** (Draw, **K**): drag a
  line across wires; each is split where the line crosses it. (§134, §135,
  §187)
- **Rename Harness…**, **Move Everything to Harness ▸**, **Delete Harness**
  (right-click a harness in the Device Tree): renaming changes only the name
  (and, if you like, its harness sheet's); Move Everything moves all its
  items under the rules above; Delete only an empty harness. (§134, §135)
- **Unassigned**: the Device Tree group for items not yet filed under a
  section or a harness.
- **Infrastructure** (D8): the Device Tree group for fixed vehicle
  infrastructure — the busbars, sub-grouped by the vehicle section they are
  mounted in (they are not listed under the section itself). The
  **Infrastructure BOM** lists the busbars and all devices. (§136)
- **Also in harness BOM** (a busbar's Properties): a busbar delivered with a
  harness is listed in that harness's BOM too, under Busbars. (§136)
- **Component → item → instance** (decided, D2). Example: the library holds
  the connector DT04-2P once (the **component**). Placing it creates **X1**
  (an **item**) and its first **instance** (a drawing of X1 on that sheet).
  Drawing X1 on the harness sheet adds a second instance, but it is still one
  X1, counted once in the BOM. Placing DT04-2P again creates **X2**, a second
  item of the same component.
- **Item**: one real thing in the design, such as connector X1, device A3 or
  splice SP2. It has its own **designation**, *Assigned to*, location note
  and BOM line, stored once. It lives in the Device Tree and exists even when
  it is drawn nowhere. Deleting an item in the Device Tree removes it and all
  its instances.
- **Instance (of an item)**: one drawing of an item on a sheet. An item can
  have several, on logical sheets and as a node on its harness sheet. Every
  instance shows the same item data. **Deleting an instance never deletes the
  item.**
  - **Main instance**: the instance that a double-click on the item in the
    Device Tree jumps to, normally the first one, on the schematic. It is
    just a drawing: deleting it keeps the item, and another instance becomes
    the main one.
  - **Child row**: each further instance, listed under the item in the
    Device Tree as "X1 (Engine Harness)". The item's own row stands for the
    main instance.
- **Multi-part component**: one item shown as several instances on different
  sheets, each showing some of its pins. **Dropped** (§163): every instance
  shows all pins of its item. (D10)
- **Item states**:
  - **unplaced item**: not drawn on any sheet yet;
  - **normal**: has at least one instance;
  - **orphaned item**: all its instances were deleted. It is shown in grey
    italics (D17) and still counted in the BOM. Draw it again with Device
    Tree → right-click → *Place on current sheet*, which keeps its
    designation.
- **Not items**: wires, cables, looms, net labels, sheet ports, junctions,
  breakout points, segments and accessories. They are drawn objects with
  their own IDs, not items with instances.
- **Designation (reference designation)**: the item's ID, following
  IEC 81346 (X = connector, A = device, SP = splice, T = terminal,
  W = wire, BB = busbar). It is suggested automatically and can be edited.
  A component can set its own prefix. **[DECISION D9]**
- **Location note**: free text on an item, e.g. "Engine bay, left side".
- **Words in the code and design log**: the code, the database and
  `design-log.md` keep the old words. There, **instance** (table
  `component_instances`, "master instance") means the **item**, and
  **placement** (table `placements`, "main placement") means the
  **instance**. Translate when writing user-facing text.
- **Sheet**: one drawing page, either a **logical sheet** or a **harness
  sheet**. Its page size is A4–A1 or custom.
- **Sheet number**: free text set by the user (1, A_01, 01_A1 …), unique in
  the project. It is shown in the Sheet tree, in the frame and in port
  references. **Renumber Sheets…** renumbers several sheets with a pattern.
  (§120)
- **Sheet folder**: a group in the Sheet tree, and folders can be nested. It
  is only for organising and has no effect on nets or reports. A folder
  becomes a **module** only when it is marked as one. (D12)
- **Sheet frame / zones**: the border printed on every sheet, with columns
  1, 2, 3 … and rows A, B, C … (no I and no O). A **zone** such as "B4" names
  a place on the sheet. (§120) It can be switched off per sheet for draft
  work (Sheet → Title Block…); zone references keep working. (§159)
- **Title block**: the table in the bottom right corner of a sheet, 180 × 40
  mm on every sheet size (ISO 7200). (§156, §159)
  - **Project fields**, the same on every sheet: logo, company, project
    (its name), project number, customer, vehicle type, standard.
  - **Sheet fields**: title (the sheet's name unless one is typed), drawn /
    checked / approved by with a date each, scale ("1:1" on a harness sheet
    drawn to scale, else "NTS" — not to scale), revision, and the sheet
    number with its place in the project ("3 of 19").
  - **Edit:** double-click the title block, or Sheet → Title Block…. The
    project fields are also in File → Project Settings….
  - **Drawn by** is filled in on a sheet you create, from **Your name** in
    Preferences (kept on your computer, not in the project).
  - **Layout**, per project (Revision Settings or the Title Block dialog):
    **Standard** (as above, the revision table standing on it, 24 mm) or **Bottom
    strip** — 20 mm high along the bottom of the sheet, the logo in the
    middle, the last three revisions in its left half; at most 1189 mm long
    (harness tables: at the bottom right). An old A4 portrait sheet keeps
    the standard block. (§161)
  - **Shown or not**, per sheet. New sheets show it; sheets made before
    title blocks existed show none until it is switched on. Nothing can be
    put where it is; the check **TITLE_BLOCK** lists what lies under it.
- **Revision**: each sheet has its own. (§156, §160)
  - **Draft**: a sheet that was never released; its Rev. box shows "–".
  - **Release Revision…** (Sheet menu) gives a sheet its next revision and
    records the date, who released it and what changed. Several sheets can
    be released at once with one description. **Saving never releases.**
  - **Changed**: a released sheet whose drawing no longer matches what was
    released — whatever caused it, on any sheet or panel (a wire type
    changed on another sheet, an item renamed in the Device Tree, a library
    change). Shown as a dot: "B ●" in the title block and beside the sheet
    in the Sheet tree; the tooltip and the Release dialog list what changed.
    Putting things back (undo, or by hand) clears it.
  - **What counts as a change** is a project setting (Sheet → Revision
    Settings…): the drawing always; wires, item names, library, the sheet's
    own fields, zone references and text sizes by default; the project's
    title block fields and the sheet count by default not.
  - **Revision table**: on the title block, a header and three rows, there
    from the start and filled from the top — the last three releases. All
    of them: Sheet → Revision History…. (§161)
  - **Revision numbering**: by default A, B, C … without I O Q S X Z, then
    AA. A project can set its own in Revision Settings: **stages** used in
    order (e.g. Prototype, then Series), each with a **pattern** — text
    with counters `{L}` `{LL}` `{N}` `{NN}` `{NNN}`, such as `P{N}` or
    `{L}.{N}` — or a list typed by hand. With two counters a release is a
    **minor change** (A.3) or a **major change** (B.1). The proposed
    revision can be overtyped at release; a sheet uses a revision once.
  - **Lock released sheets** (off by default): when on, nothing can be
    changed on a released sheet's drawing until **Start Next Revision**;
    it keeps its revision until released again.
- **Landscape**: every new sheet is wider than tall; a custom size typed
  taller than wide is swapped. An older portrait sheet stays as it is.
  **Make Landscape** (Sheet menu, or right-click the sheet in the Sheet
  tree) turns it, but only while nothing is drawn on it — move its items to
  another sheet first. (§156)
- **Grid**: the **visible grid** (default 2 mm, with a darker line every
  10th), the **snap grid** that components, labels, ports and harness nodes
  snap to (0.5 mm), and the **wire snap grid** for wire points (by default
  the same as the snap grid). Set per project or per sheet in Sheet → Grid
  Settings…. (§59, §70)
- **Crosshair** (View → Crosshair, **C**, or the tool strip): two thin lines
  across the sheet's window that follow the pointer on the snap grid (with the
  Wire tool on: the wire snap grid), to see whether items line up. Off to start
  with, remembered on this computer; never printed or exported. **Crosshair
  Look** (View) sets the colour — **Standard**, which follows the Appearance, or
  a markup colour — and the thickness: Thin, Medium or Thick (1, 2 or 3 pixels on
  the screen at every zoom). (§187, §188)

## 5. Logical sheets (the schematic)

- **Logical sheet**: the schematic, the **source of truth** for what connects
  to what. It has no lengths and no geometry of the real harness.
- **Wire**: a line drawn with the **Wire tool (W)** between pins, ports,
  splices or loose ends. Each wire has a **wire ID**, can have a **wire type**,
  and belongs to one harness or to none.
- **Leg**: one straight piece of a wire between two corners. A single click
  selects a leg and a double-click selects the whole wire. Delete on a middle
  leg splits the wire in two. (§69, §73)
- **Wire end / loose end**: a wire end that is on no pin, port or splice. You
  can snap to loose ends (orange square) to continue a wire.
- **Angled leg**: hold Shift to draw a leg to the nearest grid point at any
  angle, or Shift+Option for 5° steps. (§67, §72)
- **Net**: everything that is electrically one node. Wires form one net when
  they share a pin, end on a splice, meet at a junction, have the same net
  name, or are joined through matching sheet ports. Wires that only touch,
  cross or run alongside are **not** joined.
- **Net name**: either an **automatic** name (Net1, Net2 …, never joining
  across sheets) or a name you give the net: in Wire Properties, or by typing
  into one of its net labels. A named net is the same net on every sheet
  where the name appears, and on one sheet too: two separate wires with the
  same name are one net. Giving a net a name another net already has asks
  first: "GND already exists (sheets 2 and 5) — connect this wire to GND?";
  No changes nothing. A net typed in a sheet port's box is the exception: it
  joins without asking. (§126, §128)
- **Pieces of a net**: the parts of a net that are not connected by any wire,
  pin, splice, junction or sheet port, only by their shared name. Cutting a
  wire in two (Delete This Leg) leaves both pieces on the net, to be redrawn.
  (§128)
- **Cut Net Here** (right-click a wire leg): deletes the leg like Delete This
  Leg, and the far side becomes a net of its own with a new automatic name.
  The wire you cut keeps the net. If the two sides are still connected some
  other way, they stay one net. (§128)
- **Separate from Net** (right-click a wire; offered only when its net is in
  more than one piece): the wire and everything connected to it get a new
  automatic name of their own. Not for a piece that continues through a
  sheet port. (§128)
- **Net label (L)**: text on a wire that shows its net's current name, plus
  the **wire info** (wire ID and type) beside it. It never connects anything:
  rename the net and every label on it follows. Typing into a label renames
  the net. Labels can be rotated (R), aligned and sized. Placing one (L)
  asks for nothing; one on no wire shows "?". (D6, §128) Claude Code puts
  labels on free spots of their wires and lines up those on wires running
  side by side; a wire it deletes takes its labels along (§173).
  An *italic* name is an automatic one (Net7), not yet given a real name; a
  given name (VBAT) is upright.
  - **Label column**: labels stacked on wires that line up their wire info
    automatically. (§93)
- **Junction**: a dot where a wire was deliberately ended on the middle of
  another wire (orange circle while drawing). It joins the nets. It is a
  drawing object only, so the harness needs a splice there (**Replace with
  Splice…**). (§76)
- **Sheet port (P)**: the symbol where a wire leaves one sheet and continues on
  another (an "off-page connector").
  - **Port name**: only says which ports belong together. Ports with the same
    name on different sheets are **matching ports**. A port name is never a
    net name.
  - **Net (of a port)**: the net it carries, taken from its wire. The net is
    shown above the wire. A net name typed in the port's box renames the net
    on every sheet, and joins a net of that name without asking (§126).
  - **Direction (in / out / both)**: only the symbol's shape (a triangle in
    or out, a diamond for both). It has no electrical meaning and nothing
    checks it: two "out" ports can be matched. (D7)
  - **Shows**: on its far side, a port shows either the **zones of its
    matching ports** ("3.F8" = sheet 3, zone F8) or its **port name**.
  - **Rename** keeps matching ports connected; **Rename and Disconnect…**
    renames only this one.
- **Port-joined wire (physical wire)**: a wire that continues through sheet
  ports is **one** wire, drawn on several sheets: one ID, one wire type
  (change it on either sheet and both follow), one route and one length, one
  row in the Device Tree and one line in the wire list. Its ends are the pins
  at the far ends, not the ports. The drawn pieces have no name of their own:
  say where it is drawn, e.g. "W012 on sheet Lighting". (D5)
- **Wire ID**: W001, W002 … It is given automatically from a project counter
  and never reused. It can be renamed by hand (Wire Properties, Rename
  Wire…), and must be unique **within a harness**. **Rename / Renumber
  Wires…** renumbers with a pattern. Behind it, every wire has a hidden
  internal number. (§80, §110, §111)
- **Wire type**: the library wire a drawn wire is made of. It is applied with
  the **Wire Type tool (T)** by clicking wires, or in Wire Properties. It
  follows through matching ports.
- **Wire Properties**: the dialog for a wire's ID, net name, wire type,
  expected current, terminals per end, harness, loom and (for jumpers)
  length. It opens from the right-click menu or Edit → Wire Properties….
- **Expected current**: the design load in A, compared with the wire's
  current capacity.
- **Terminal assignment**: each wire end on a connector cavity gets a
  terminal. It is **Automatic** (from the cavity's Terminal Group and the
  wire's mm²) or a **manual override**. Overrides are logged.
- **Wire type enforcement: Off / Warn / Strict** (Project Settings): what
  happens when a wire type does not fit a terminal or is overloaded. Warn
  shows warnings; Strict refuses the change and withholds harness lengths
  while any wire of the harness has no type. The default is Warn.
- **Jumper wire**: a wire with both ends on the same connector. It runs
  through no segment, so it gets the default length (200 mm, "Default —
  verify", amber) until a length is typed. (§83)
- **Splice (on a logical sheet)**: a dot with up to 8 slots. Each wire drawn
  onto it gets its own **port**, and all its ports are one net. (§63)
- **Cable (on a logical sheet)**: draw the wires, select them, then right-click
  → **Assign to Cable…**. Each wire becomes a **conductor** and keeps its wire
  ID. A **cable marker** (an oval across the wires with "C001 CABLE-…") shows
  they belong together. (§109)
- **Mating (snap)**: dragging a connector face-to-face onto its counterpart
  snaps them together if the library lists them for each other (**Mates
  with**), the pin numbers match and the genders are opposite (a pin
  without a gender fits any, §173). One that
  fits but is not listed does not snap; the status bar says why. (§53, §137)
- **Mated**: two connectors are mated while they are drawn **snapped
  together on a logical sheet**, and only then — drawn apart means not
  mated. Nothing else is set by hand. (§137)
  - **Nets pass through a mated pair**, pin by pin, as if joined by a wire
    (X1:1 and X2:1 are one net). When both sides have names you gave and
    they differ, snapping asks **"connect?"** first: **Connect** gives each
    the counterpart's name, **Don't Mate** puts the connector back.
  - **Unmate**: drag one connector away, or right-click it → **Unmate from
    X2** (it moves 10 mm straight back). Wires are not changed. Automatic
    names (Net1…) split again by themselves; a name you gave stays shared —
    one net by name — until **Separate from Net**; the status bar says so.
  - A mated pair's component names stand each on its own side of the faces.
  - Check **MATING_NOT_ALLOWED**: connectors snapped together that the
    library no longer lists for each other (they are not pulled apart).
  - Older projects: connectors already drawn snapped together are added to
    each other's Mates with lists once, when the project is first opened.
- **Snapping order while drawing**: pin (green circle) → sheet port → loose
  wire end (orange square) → wire middle (orange circle, makes a junction) →
  grid. Wire-end and wire-middle snapping can be switched off under View.
- **Wire overlap rule**: two wires may lie on top of each other only if they
  share an end on one side and go to different pins on the other. Otherwise
  the drawing is refused, or after a move the wires are marked red. (§96)
- **Move to Sheet**: moving what is selected from one logical sheet to
  another. Only where it is drawn changes — the item, its designation,
  harness, nets and wire IDs stay. (§157, §158)
  - **Two ways:** drag the selection onto the other sheet's tab or its row
    in the Sheet tree and hold — the sheet comes to the front — then drop it
    in the drawing (in split view: straight into the other area); or
    right-click → **Move to Sheet ▸** (also Edit → Move Selection to Sheet)
    and click where it should go. Esc cancels.
  - **Outlines:** on the way the items are shown as outlines on the cursor,
    blue where they can be dropped, **red** where they would collide: an
    item on another item, anything outside the sheet's frame, a moved wire
    on top of a wire already there. Dropping on red cancels the move —
    everything stays on its sheet.
  - **What goes along:** a device with its built-in connectors, attached
    cables and fitted connectors; a mated pair; wires between moving items;
    loose wires, net labels and sheet ports on wires that move. A selected
    wire held by an item that stays, stays.
  - **Bridged wire:** a wire from a moving item to one that stays keeps its
    drawn path and ends in a new sheet port where the pin was; on the new
    sheet a short stub runs from the pin to the matching port. It is still
    one port-joined wire: the same ID, wire type, net and wire list line.
    The port pair is named after the pin ("K1.86").
  - Logical sheets only: a harness sheet shows what is in its harness
    (**Move to Harness** changes that).

## 6. Device Tree

- **Groups under each harness**: **Connectors**, **Splices**, **Other**,
  **Wires** (looms first, then standalone wires), **Multi-Core Cables**
  (conductors nested) and **Accessories**.
- **Wires not in a harness**: wires (with a type) whose ends are on no
  harness's connectors, or on two different harnesses (shown magenta).
- **Only typed wires are listed**: a wire without a wire type does not appear
  in the Device Tree.
- **Loom**: a named group of wires of one harness that run together. It is
  only for organising: no part number, no BOM line, and not drawn on sheets.
  Wires can be dragged into looms. (§27, §80)
- **Cross-navigation / highlight**: Cmd/Ctrl+click an item on a sheet to
  highlight it in **yellow** in the Device Tree. Double-click a row to jump to
  the item on its sheet. Escape (**Clear Highlight**) ends it.
- **Harness-sheet dot**: on a connector's icon, **green** = on its harness
  sheet, **blue** = not yet.
- **Splice text** "[2 mm² — Consumable]": the splice's total cross-section and
  its BOM class.

## 7. Harness sheets (the physical harness)

- **Harness sheet**: the physical layout of **one** harness: nodes, segments,
  lengths and accessories. It **never** creates electrical connections; it
  only routes the wires from the logical sheets. The harness it shows is
  bound to it, whatever the sheet is called (renaming the sheet does not
  change it). **Sheet → Assign Harness…** binds a sheet with no harness, or
  one with nothing drawn on it yet, to a harness that has no sheet. (§133)
- **1:1 sheet vs not to scale**: a harness sheet is either true scale on a
  custom size or harness-table size, or not to scale on A1–A4. Lengths are
  always typed.
- **Scale check** (View): on 1:1 sheets, colours each segment green if it is
  drawn to its typed length (±1 mm) and red if not.
- **Node**: a point where segments meet. It can be a connector, a device
  reference, a breakout point or a splice.
- **Connector node**: an instance of a connector item from the logical sheets, drawn as a
  box. Placing it on the sheet puts it in this harness.
- **Device reference**: a device that wires of this harness end on, drawn as a
  dashed grey box marked "(ref)". It is **not** part of the harness or its
  BOM, and can appear on several harness sheets.
- **Breakout point (B)**: a point where the bundle physically splits into
  branches (BP1, BP2 …). It has no electrical meaning and no BOM line.
- **Segment (S)**: a straight bundle section between two nodes (S1, S2 …),
  carrying every wire routed through it. Its line gets thicker with more
  wires. Not to be confused with a wire **leg**.
- **Segment length**: typed by the engineer. "Not set" is drawn dashed amber.
  On 1:1 sheets, typing a length can move the drawing at the end you choose.
  (§58)
- **Splice (on a harness sheet)**: an instance of the same splice item as on the logical sheet,
  drawn as a diamond **on** a segment. It does not branch the bundle; it
  splits the segment into **sub-segments** (S1 → S1a + S1b). The **Splice
  Position** dialog sets its distance along the segment.
- **Sub-segment lengths: Enforce / Warn** (Project Settings): whether the
  sub-segments must add up to the whole segment.
- **Route**: the path of segments a wire runs along, between the nodes of its
  two ends. It is found automatically.
- **Route status**: **ok**, **incomplete** (a segment has no length),
  **unrouted** (an end is not on the sheet, or there is no path),
  **jumper**, **blocked** (Strict mode with untyped wires).
- **Wire length**: the sum of the typed segment lengths on its route. For a
  jumper it is the typed or default length.
- **Length source**: **Segments**, **Manual** (a typed jumper length), or
  **Default — verify**.
- **Jumper loop**: a small loop drawn on a connector box for each jumper, with
  its length. It can be switched off per sheet (View → Jumper Loops).
- **Markup**: a shape or text drawn on a sheet that is not part of the
  electrical design — Line, Arrow, Rectangle, Circle (stretched: an oval) or
  Text, in one of eight colours (Draw → Markup, the tool strip's Markup
  group). It stays where it is put, prints with the sheet, and can be hidden
  per sheet (View → Markups). (§182)
- **Connector wiring table**: a live table next to a connector on the harness
  sheet (right-click → Place Wiring Table), with a row per cavity: wire
  colour, mm², net, target, length, terminal. It is linked to its connector
  by a dashed **leader line**, which can be switched off per sheet. (§83)
  A **splice** takes the same table (§181): a line per port, the port number
  in the Cavity column, Pin Name and Terminal empty.
- **Placing accessories (A)**: a conduit, sleeve or tape from a start click to
  an end click, also across breakout points. A clamp, grommet or label at one
  point. A splitter on a breakout point with exactly 3 branches. They are
  drawn as translucent bands, small symbols and badges.
- **Applied length**: the length an accessory actually covers: the segment
  lengths along its path minus its start and end offsets. For tape: × (1 +
  overlap/100) × layers.
- **Bundle diameter**: estimated as 1.25 × √Σd² of the wires' (or cables')
  outer diameters, and checked against the conduit's inner Ø.

## 8. Reports, checks and exports

- **DRC (Design Rule Check)**: the list of warnings and errors (Sheet → Run
  Design Rule Check, or the Navigator's Warnings tab). Each finding has a
  **rule code**. The main ones:
  - wiring: `WIRE` (wire type vs terminal or current), `WIRE_OVERLAP`,
    `WIRE_DUPLICATE`, `WIRE_ON_WIRE`, `TEE`;
  - harness: `HARNESS` (ends in two harnesses), `NOT_IN_HARNESS`,
    `WIRE_ID_DUPLICATE`, `CABLE_ID_DUPLICATE`;
  - ports: `PORT_OPEN`, `PORT_UNMATCHED`, `PORT_NET`, `PORT_WIRE_TYPE`,
    `DUP_PORT`;
  - splices: `SPLICE_RATING`, `SPLICE_PORTS`, `SPLICE_BOM`;
  - harness sheet: `HARNESS_SHEET`, `SEG_LENGTH`, `SEG_LOOP`,
    `HARNESS_CONN`, `HARNESS_SPLICE`, `WIRE_ROUTE`, `SUBSEG_SUM`,
    `JUMPER_LENGTH`;
  - cables: `CABLE_ROUTE`, `CABLE_HARNESS`;
  - accessories: `ACC_CONDUIT_SIZE`, `ACC_WIRE_OD`, `ACC_SPLITTER_PORT`,
    `ACC_LENGTH`, `ACC_PATH`, `ACC_POSITION`;
  - sheets: `SHEET_NUMBER_DUPLICATE`.
- **Net List** (Navigator → Nets): every net with its wires: from/to, type,
  terminals, current, length, harness, issues.
- **BOM (Bill of Materials)**: what to buy. Lines are grouped by part number
  in categories: Busbars, Devices, Connectors, HV assembly parts, Splices,
  Wires, Cables, Terminals, Seals, Cavity plugs, Accessories, Consumables.
  - **Harness BOM**, **Section BOM** (the busbars and devices of one
    section), **Infrastructure BOM** (all busbars and devices; D8, §136).
  - **BOM line / piece**: a line is the total (e.g. 3.2 m of WIRE-1.5mm²-RD);
    the **pieces** nested under it are what it counts (W001 · 1300 mm …).
  - **Amber line**: something is missing, e.g. "+ 2 wires without length".
- **Consumable**: a splice on wire of **10 mm² total or less** (the **splice
  BOM threshold**, a project setting). It is counted at the bottom of the BOM
  instead of as a line of its own. Above 10 mm² a splice is a BOM item.
- **Wire end allowance**: extra mm per wire end for stripping and crimping,
  added to BOM lengths only (default 0).
- **Wire List**: one row per physical wire: ID, net, harness, from/to, kind,
  type, mm², colour, length and source, **current capacity**, expected current,
  **voltage drop** (one way), cable / conductor.
- **Current capacity**: how many amps a wire can carry, derated for the
  project's **ambient temperature** (default 85 °C).
- **Segment report** (Navigator → Segments): per segment, its nodes, length,
  wire count and the wires in it.
- **Export Reports…** (Cmd+E): writes Excel, CSV (semicolon, decimal comma) or
  PDF:
  - **BOM workbook** (for purchasing): Components and Wire List;
  - **Manufacturing workbook** (for building): Wire List, Connector Pin Table,
    Unconnected Pins, Unassigned, Connections, Design Rules, Segments;
  - **Infrastructure workbook**: All Devices and one sheet per section.
  - Separate files per harness. The company name and logo come from Project
    Settings.
- **Export PDF…** (Cmd+Shift+E) and **Print…** (Cmd+P): sheets on paper, as
  drawn (no grid, selection or hover), text kept as text. One dialog:
  **This sheet**, **Chosen sheets** (one PDF) or **Package**. (§162)
  - In a PDF of several sheets every **sheet port is a link** to its matching
    port on another sheet of that PDF (a click shows that sheet; on a large
    sheet, the part round the port), and **bookmarks** list the sheets, nested
    like the sheet folders. The pages follow the Sheet tree.
  - **Package** (the **drawing package**): the sheets with, as ticked, a
    **Cover page** (A4 landscape: logo, company, project, project number,
    customer, vehicle type, standard, the date, "20 sheets · 11 reports · 1
    released, 1 changed since release, 18 drafts"), a **Sheet index** (No.,
    Title, Type, Size, Rev., Rev. date, Status, Page — under the sheet
    folders, then the reports; every line a link) and the **reports** after
    the sheets (BOM and / or Manufacturing per ticked harness, Infrastructure;
    as Export Reports writes them). File "‹Project› – Drawing Package –
    ‹date›.pdf".
  - **Publication**: the dialog's sheets and choices saved in the project
    under a name ("Service manual – lighting") with **Save As…**; chosen
    again in the dialog's **Publication** list, or made in one step from
    **File → Export Publication**. An export of the sheets as they stand,
    never a release. File "‹Project› – ‹name› – ‹date›.pdf".
  - **Standard size** (A4–A0, US Letter, Tabloid, ANSI D, ANSI E): the sheet
    comes out on that paper. Any other size has the **Output** choice:
    **1:1 at sheet size** (any length), **Fit to page** (a review copy, on A4–A0)
    or **1:1 tiles**. When printing, every sheet has the choice (Fit to paper by
    default) and fit / tiles use the printer's paper.
  - **1:1 tiles**: the sheet cut into A4 or A3 pages at true size, named by row
    and column (**B3**), each overlapping its right and lower neighbour by
    10 mm, with **alignment crosses** in the overlaps, corner marks and arrows
    to the neighbours; a **tile map** page first shows where each goes.
  - **Check bar**: a 100 mm bar on every page printed at 1:1 — measure it to be
    sure the printer did not scale the page.
  - "**Printed at 24 % — do not measure**": on a page not printed at 1:1; the
    title block's Scale box still says what the drawing is.
  - **NOT RELEASED** / **CHANGED SINCE B — NOT RELEASED**: red, in the margin of
    a sheet that is not released as it stands (a tick turns it off).
  - **Black and white**: all lines and text black, fills white or black.
  - **Pages longer than 5.08 m** (200 in, Adobe's page limit): **UserUnit**
    (the PDF standard: true size in Acrobat; some viewers show it smaller) or
    **Real size** (true size in Preview, browsers and most plotter software;
    Acrobat refuses it).
- **Release outputs** (§162 point 8): the files a release writes into
  **Exports/Released** next to the project. They are drawn at the moment of
  release and written **when the project is saved**; closing without saving
  discards them with the release, and a release undone before the save
  writes nothing.
  - **Released PDF**: one sheet as released, "‹Project› – ‹number› ‹name› –
    Rev B.pdf" — when the Release dialog's tick **Write a PDF of each
    released sheet** is on. Whether it starts ticked is the project setting
    **Write a PDF when releasing a single sheet** (Sheet → Revision
    Settings… → **Release Outputs**; off by default).
  - **Project version** (V1, V2 …; **Project → Release Project Version…**):
    the project as a whole at one moment. Every draft and changed sheet is
    released with its next revision; unchanged sheets keep theirs. Numbered
    by a pattern of its own (Release Outputs tab; `V{N}` by default). The
    sheets' title blocks do not show it; the package's cover and sheet index
    do ("Project version V3").
  - **Baseline**: every sheet's revision at a project version (V3 = sheet 1
    rev C, sheet 2 rev B …), shown in **Project → Project History…** with
    "released" (with this version) or "unchanged".
  - A version's files: folder "Exports/Released/V3 – ‹date›" with the
    drawing package "‹Project› – Drawing Package – V3.pdf" and a file set
    for each harness, as ticked.
- **File set** (of a harness; **File → Export Harness File Sets…**, and
  with a project version): a folder "‹Project› – ‹Harness›" holding the
  harness sheet's PDF ("… – Harness Sheet – ‹date›.pdf"; a sheet of no
  standard size at sheet size, fitted or in tiles) and the harness's
  **BOM** (with its Wire List) and — ticked — **Manufacturing** reports as
  PDF, Excel and / or CSV. **Join the PDF reports onto the drawing** makes
  one PDF per harness, "‹Project› – ‹Harness› – ‹date›.pdf".

## 9. Settings and appearance

- **Project Settings** (File → Project Settings…, stored in the project):
  project name, wire type enforcement, ambient temperature, default jumper
  length, splice BOM threshold, sub-segment lengths, wire end allowance, BOM
  length unit, company name and logo.
- **Grid Settings** (Sheet menu): see *Grid*.
- **Preferences** (stored on this computer, for all projects): appearance,
  snapping options, sheet layout, Show Found Items in, recent projects.
- **Appearance: Refined / Classic** (View → Appearance): **Refined** is the
  current look and the default; **Classic** is the original look.
- **Text Size**: per project, per sheet (Sheet → Text Size…) and per label or
  port (right-click). It scales labels, ports and harness-sheet texts, not
  wires or symbols. (§92)

## 10. What the colours mean

These are the same in both appearance styles.

| Colour | Meaning |
|---|---|
| **Amber** (dashed) | missing or unverified: length not set, "Default — verify", BOM note, unknown splice class; the Device Tree's Unassigned group |
| **Green / red** segment | scale check: drawn to length / not drawn to length |
| **Red** wires | wires on top of each other against the rule |
| **Magenta** | a wire whose ends are in two different harnesses |
| **Orange** | HV (cables, connectors) — no ⚡ symbol |
| **Yellow** row | Device Tree highlight from Cmd/Ctrl+click |
| **Grey** | unplaced item; unused cavity; port without a match; in italics: orphaned item (D17) |
| **Italic** label | the net has only an automatic name (Net7) |
| **Green circle / orange square / orange circle** | snap target while drawing: pin / loose wire end / wire middle |

Orange means only HV (D17); the snap markers stay orange, as they show only
while drawing.

## 11. Planned terms (not built yet)

- **ERP import / export** **[PLANNED, not decided]**: a plugin to import the
  library from, or export it to, an ERP system, keyed by the internal part
  number. (§140)
- **Module (.emod)** **[PLANNED Phase 13]**: a sheet folder marked for reuse
  (right-click → **Make Module…**, shown with a module icon). It has a
  prefix, its sheet ports are its connections to the rest of the project,
  and it can be exported and imported into other projects. Imported
  designations and nets get the prefix (EMS.K1, EMS.GND). (D12)
- **Company frame** (built, §164): a company's own **title block** — drawn in
  the editor, with fields such as {PROJECT} and {REVISION} — and, per paper
  size, its own **border** with its zones. Made in Project → Company Frames…;
  a project uses one as its title block layout.
- **DXF export** **[NOT DECIDED — Phase 11d part 2]** (§164).
- **Network database, users (Viewer / Engineer / Admin), sheet locking,
  version history** **[PLANNED Phase 12]**.
- **Operations for AI** **[PLANNED with Phase 10b]**: every edit as a
  callable function with checked inputs, no dialogs. (Undo / Redo itself is
  built, §147.)
- **Claude Code drawing on harness sheets**, and **device parts and
  assemblies from datasheets** **[PLANNED, later]**. (§153, §155)
- **Keyboard shortcut profiles** **[PLANNED Phase 14]**.

---

## Open decisions

These are questions to settle before the How-to guide can explain the term
in one way. Each one has a suggestion, for you to accept or change.

**D1 — "Component" or "part"? — DECIDED (2026-10-14): component.** A
library item is a **component** everywhere: in the UI, the guide and the
docs. "Part" survives only in **part number** (the manufacturer's catalogue
number). Built (§127): "Part:" in the accessory dialog and the "Part"
column of the pin table exports say **Component**; "part" for other things
is gone from the UI: the pieces of a port-joined wire get no noun (D5), the
pieces of a split segment are **sub-segments**.

**D2 — Names for the things in the project — DECIDED (2026-10-14).**
**Component** (DT04-2P in the library) → **item** (X1 in the Device Tree) →
**instance** (each drawing of X1 on a sheet), with the **main instance** as
the one a double-click on X1 jumps to. The main instance is just a drawing:
deleting it keeps X1. "Master instance", "main instance" (for X1) and
"placement" are no longer user-facing words. Built (§127): "Delete item…",
"Show all instances…", "Item Properties", "Deleted 2 instances — items kept
in the Device Tree", and the like. The code keeps its names (see *Words in
the code and design log* in §4).

**D3 — Pin vs cavity, terminal vs contact — DECIDED (2026-10-14).** **Pin**
is any connection point of any component (devices' screw terminals included);
**cavity** is used when talking about a connector housing, and a connector's
pins are its cavities (same number). **Terminal** means only the crimped
component from the library, not "contact". This matches the program today
(Pin Table, wiring table "Cavity", "Cavity plug"), so no labels change.

**D4 — Gender wording — DECIDED (2026-10-14).** **Male / female** is said
only of contacts (set per pin, as today); in prose they are **pin contacts**
and **socket contacts**. A connector as a whole is a **plug** or a
**receptacle**, never a "male / female connector". The guide says once that
a plug holds female contacts and a receptacle male ones (Deutsch: DT06 plug,
DT04 receptacle; naming guide `P` = plug). The program has no connector
gender wording today, so no labels change.

**D5 — The pieces of a port-joined wire — DECIDED (2026-10-14): no noun.**
The guide speaks of the wire and where it is drawn ("W012 is drawn on two
sheets", "W012 on sheet Lighting"), so it reads as one wire. Not "part"
(D1), "section" (vehicle section), "piece" (BOM piece), "leg", "segment" or
"span", which all mean something else. The code and design log keep
"parts" (`physical_wire_of`).

**D6 — The two kinds of net label — DECIDED (2026-10-14): one kind, it
only shows.** A **net label** shows its net's current name and never
connects anything. Nets are named deliberately (Wire Properties, or typing
into a label, which renames the net). Same name = same net on any sheet
stays the rule, but giving a net a name another net already has asks
"connect?" first. "Wire tag" is not used (it means a printed marker on a real
wire). Built (design log §126 decisions, §128): a wire cut in two stays one
net; **Cut Net Here** and **Separate from Net** split a net on purpose.

**D7 — Does port direction mean anything? — DECIDED (2026-10-14): no.** In /
out / both only chooses the drawn symbol. DRC does not check it. This is how
the program works today, so nothing changes.

**D8 — What is "Infrastructure"? — DECIDED (2026-10-19), built in 8c-1
(§136).** A Device Tree group of its own: the busbars, sub-grouped by the
vehicle section they are in. Busbars belong to a section, never a harness;
devices stay under their sections. The Infrastructure BOM lists the busbars
and the devices.

**D9 — "Level" and the IEC 81346 aspects.** The first requirements asked for
auto-naming with "Designation, **Level**, Location". Only a free *Location
note* exists, and designations use only the product aspect (X1, A3), without
`=` function or `+` location prefixes. Is *Level* still wanted? Should the
guide mention `=` and `+` designations?

**D10 — Multi-part components and symbol slots — DROPPED (2026-11-15, §163):**
the user keeps every device's contacts on one sheet ("it is less confusing").
*Before:* **DECIDED (2026-10-14): wait
for Phase 9 (now Phase 11, §143).** Multi-part comes with the symbol editor, when each slot has
its own drawing; an instance does not choose a slot before then (on the
generated box symbol it would only hide pins, to be redone later). Until
then the guide says: an instance shows all pins of its item; showing only
some (multi-part symbols) is **[PLANNED Phase 11]**.

**D11 — Pin type — DECIDED (2026-10-14): keep it, it is the pin's job.**
**Signal** (default), **power**, **ground** or **shield**. For now it is
information only: set in the Pin Table's Type column and shown in the
component details when not signal; no check, report or export uses it.
Later it gives checks something to go on (e.g. a ground pin and a power pin
on one net, a shield pin not joined to a cable shield); each such check is
decided on its own. The Pin Table's Type cell is a drop-down (§127), so a
typo can no longer silently turn into "signal".

**D12 — Sheet folders vs modules — DECIDED (2026-10-14): only a folder
marked as a module.** Most folders only tidy sheets. A module needs more: a
prefix (EMS), a boundary (its sheet ports are its connections), later a
version. Marking: right-click a folder → **Make Module…**, set the prefix;
the folder gets a module icon. The guide says: a **folder** organises
sheets; a **module** is a folder marked for reuse. **[PLANNED Phase 13]**

**D13 — Device "device_config" — DECIDED (2026-10-14: wait for 8c; 2026-10-19:
§139).** Built-in connectors are separate connector components the device
refers to, drawn as their own symbols tied to the device and nested under it
in the Device Tree; an attached cable ends in a connector or flying leads; a
device can have both. The configuration number follows from what the device
has (Appendix B). Built in §141.

**D14 — Harness as a unit — DECIDED (2026-10-14).** A **harness** is
everything built and delivered as one piece: its connectors and splices,
every wire and cable between them, the terminals, seals and cavity plugs in
its connectors, and its looms and accessories. The **devices** it plugs into
are not part of it; they belong to a vehicle section and appear on the
harness sheet only as references. This is how the program works today
(harness BOM included), so nothing changes. Whether cable assemblies belong
to a harness is decided in 8c.

**D15 — "Wire" in the library vs "wire type" in the project — DECIDED
(2026-10-14): keep both words.** Every library category names the physical
thing (Connector, Terminal, **Wire**), and the BOM lists them under
**Wires**. The guide says once: a drawn wire's **wire type** is the **Wire**
component from the library it is made from (as X1 is made from DT04-2P).
No labels change.

**D16 — "Label" means two things — DECIDED (2026-10-14): the accessory
becomes "ID Tag".** "Label" in the guide then always means a **net label**.
Not "Marker Sleeve": it clashes with the **cable marker** (a drawn mark, not
a part) and names only one physical form (flags and wrap-around labels are
tags too). Built (§127), display text only: the library category, the
accessory name in the BOM and Device Tree, the text prompt ("Text printed on
the ID tag:") and "Printed text:" in its properties. The stored type stays
`label`, so no schema migration.

**D17 — Orange means two things — DECIDED (2026-10-14): orphaned becomes
grey italics.** Orphaned (`#CC6600`) and HV (`#F07800`) are nearly the same
in the Device Tree. An orphaned item, like an unplaced one, is on no sheet,
so it takes grey; italics tell it from unplaced. Tooltip: "Orphaned: all its
instances were deleted — place it again or delete the item." Not amber
(that means missing / verify, and is too close to orange). Snap markers stay
orange (only while drawing). Orange now means HV only. Built (§127); the
Unassigned group and a splice of unknown BOM class keep the same amber.
