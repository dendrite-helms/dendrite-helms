# The Library

The **library** holds the components a project is built from: connector
housings, wire types, terminals, splices, devices, cables and accessories. A
component is stored once and used many times. **DT04-4P** is one component in
the library; X2 and X3 are two **items** made from it.

*Cmd* means **Cmd** on a Mac and **Ctrl** on Windows and Linux.

---

## The library belongs to the project

Every project keeps its own library inside its `.dhelms` file. A project
therefore opens the same on any computer, and a change to the library never
changes another project by surprise.

To bring components from one project to another:

- **Export…** (top right of the Database Editor) writes the project's
  components to a library file (`.json`). **Import…** reads one into another
  project. A component whose name is already in the project is skipped, and
  the box after the import lists what was added and what was skipped.
- A **template** starts new projects with your library already in it (see
  [Projects and Sheets](projects-and-sheets.md#templates-and-settings-files)).
- Dendrite ships with a small **starter library** (the file the Import dialog
  opens at). It is enough for [Getting Started](getting-started.md).

## The Database Editor

**Data → Database Editor** (Cmd+D) opens the library in a window of its own.

![The Database Editor: the groups on the left, DT04-4P's page on the right](images/gs-library.png)

- **The tabs:** **Components** (the library itself), **Terminal Groups** and
  **Symbol Layouts**.
- **Top right:** **New Device…**, **Symbols…**, **Import…** and **Export…**.
  The **Library** menu of the window holds the same.
- **Left:** the components by type, in groups you open and close. **Search
  components…** above them finds a component by its name or part number and
  opens the groups that have a match.
- **Right:** the chosen component's **page**.

### Words on a component's page

| Word | What it is | Example |
|---|---|---|
| **Name** | The library's own key, unique in the project | `WIRE-1.5mm²-BK`, `DT04-4P` |
| **Part number** | The manufacturer's number, copied from the datasheet | `DT04-4P` |
| **Internal part number** | Your company's own number (optional) | `40-1182-07` |
| **Designation prefix** | The letters items get | X → X1, X2 … |
| **Datasheet** | A web address or a file; the page shows it as a link | |

The BOM groups its lines by part number and shows the internal part number in
its own column.

The page has tabs, depending on the type: **Info**, **Pins**, **Views**
(connectors and devices), **Mating** (connectors), **Assembly** (HV
connectors) and **Parts** (devices and assemblies).

### Placing a component

Choose it and click **▼ Place on Sheet**, then click on the sheet. On a
logical sheet, **I** (Place Component) does the same. The new item gets the
next free designation (X5, SP2 …), which you can change in the window that
opens.

## The component types

| Group | What it is | Prefix |
|---|---|---|
| **Connector (LV)** | A connector housing; belongs to one harness | X |
| **Connector (HV)** | A high-voltage connector, with HV data and a Parts Assembly Table; shown in orange | X |
| **Device** | An ECU, relay, fuse, sensor, lamp or motor; drawn as a box or a drawn symbol | A |
| **Wire** | A wire type: cross-section, colour, insulation, outer diameter, ratings | — |
| **Splice** | A crimp or weld joining wires; its maximum total cross-section and port count | SP |
| **Terminals** | Signal and power terminals, ferrules, ring and fork terminals, each for a cross-section range | — |
| **Multi-Core Cable**, **HV Cable** | Several conductors in one jacket, with a conductor table | C |
| **Cable Assembly** | A ready-made cable with fixed ends and length, bought as one part | W |
| **Device Assembly** | A device plus the connectors fitted to its cables | A |
| **Busbar** | Fixed copper with holes, for main power | BB |
| **Test Contact** | A test pin, Faston, clip or banana jack | TC |
| **Harness Accessories** | Conduit, corrugated sleeve, tape, clamp, grommet, ID tag, TPU splitters | — |

Two groups need a word:

- **Cable Conductor (core)** components are made by Dendrite when a wire is
  put into a cable. You don't make them yourself.
- A device sits in a **vehicle section** (Engine Bay, Dashboard …), not in a
  harness. A harness ends at the device's connectors.

## Making a component

**New Component…** below the groups, or right-click a group → **New
Connector (LV)…** (or whichever group it is). The window has two tabs:

- **General:** **Component type**, **Name** (required), **Manufacturer**,
  **Part number**, **Internal part number**, **Description**, **Datasheet**.
- **Attributes:** what that type needs. A connector has its **Number of
  cavities**, **Pitch**, **Gender** and **IP rating**. A wire has its **Cross
  section**, **Insulation**, **Voltage rating**, **Temp. rating**, **Outer
  diameter** and **Color code**. A terminal has its **Min** and **Max cross
  section**, and so on.

A new connector gets its pins from its number of cavities: pins 1, 2, 3 …

To change a component later, open its page and click **Edit…**. Right-click
it in the list for **Edit…**, **Edit Pin Table…** and **Delete…**. Delete is
refused while items are made from the component, and the message names them.

**Naming:** say what it is, in the library's style: `WIRE-1.0mm²-RD`,
`DT04-4P`, `TERM-FE-1.5mm²-BK`. Never invent a part number: copy it from the
datasheet, or leave it empty until you have it.

## Pins

A component's **pins** are where wires attach. On a connector, pin 3 is
cavity 3. **Edit Pin Table…** (on the **Pins** tab, or right-click the
component) lists them, with the columns **Pin #**, **Pin Name**, **Gender**,
**Type** and **Terminal Group**.

- **Gender:** male (a pin contact) or female (a socket contact), or not given.
  Two connectors mate only when their genders are opposite.
- **Type:** signal, power, ground, shield or HVIL.
- To set many rows at once, select them and use **Gender for selected pins**
  or **Terminal Group for selected pins**, then **Apply**.

## Terminal groups: terminals chosen for you

A **terminal group** says which terminal fits which wire in a connector's
cavities:

- which **terminal** for which cross-section range (0.5–1.0 mm²: one
  terminal; 1.0–2.5 mm²: another),
- which **seal** for which wire outer diameter, in sealed cavities,
- which **cavity plug** closes an empty cavity.

Give a connector's pins a terminal group, and Dendrite chooses the terminal,
seal and cavity plug for every wire end on them, from the wire's type. The
BOM, the wiring tables and the manufacturing exports list them. Without a
group, the BOM shows the orange line "wire ends without a terminal", as in
[Getting Started](getting-started.md).

![A terminal group: one terminal for 0.5 – 1.5 mm²](images/ug-terminal-group.png)

Make one on the **Terminal Groups** tab: **New Terminal Group…**, a
**Name**, then **Add Entry** for each terminal with its **Min** and **Max**
cross-section, and **Add Seal** for each seal. **Cavity plug P/N** is the
blind plug's part number. Then open the connector's **Edit Pin Table…**,
select the pins, choose the group under **Terminal Group for selected pins**,
click **Apply**, then **Save**.

![DT04-4P's pin table, with the group on all four pins](images/ug-pin-table.png)

A wire end's terminal can also be chosen by hand: **Wire Properties…** →
**From terminal** / **To terminal**. A terminal chosen by hand stays as it is
when the group changes.

## Mating connectors

A connector's **Mating** tab lists the connectors it **Mates with**: DT06-2S
mates with DT04-2P. Adding one lists it on both pages. Only connectors with
the same pin numbers can be listed. On a logical sheet a connector snaps only
onto the connectors in its list, and the nets carry through the pair.

## Devices

Devices have a few things of their own:

- **Value** and **Rating** ("2.2 kΩ", "1/4 W"), written as on a drawing. The
  value is shown under the designation on the sheet, and both are columns in
  the BOM.
- **Wires end on its pins without terminals**: for devices with screw posts
  or solder pads.
- **Built-in connectors** (an ECU's headers) and **attached cables** (a pump
  with a fixed cable). These are listed on the **Parts** tab.
- **Symbol:** how the device is drawn on logical sheets. **Box, as today** is
  the generated box with its pins. Or choose a **drawn symbol** (a relay, a
  fuse, a switch) and set which pin goes where with **Pins…**. **Draw…** starts
  a new symbol for the part; **Symbols…** (top right) lists all symbols and
  can add a starter set.

**New Device…** (top right) walks through making a device in order:
**General**, **Pins**, **Built-in connectors**, **Attached cables**, **Views**
and **Symbol**, with Back and Next. A connector or cable type that is missing
can be made on the way, and Views and Symbol can be skipped and done later.
The whole walk is one undo step.

## Views and 3D models

A connector or device can carry **views**: flat pictures of the part from the
top, bottom, pin side, cable side and side, made from the manufacturer's STEP
model. On its **Views** tab, **Import from STEP…** makes them, and **Copy
Views from…** takes them from another part with the same housing. On a
harness sheet, the connector then shows its top view, and **View → 3D Model**
shows the part in 3D.

## Symbol layouts

The **Symbol Layouts** tab decides where the texts of each kind of symbol go
(designation, name, pin numbers …): shown or not, how far they are moved,
their size and their alignment. Drag a text in the preview, or type the
values. Every project starts with the layout **Standard**; **Set as Default**
makes another one the default for its kind. A component can choose its own
layout on its page (**Symbol layout**). The open sheets follow at once.

## Claude Code and the library

Claude Code can read a datasheet and add the component, its pins, its
terminal group and its mating list for you, as a change you review before it
is kept. This is covered in the Claude Code chapter.

---

## Try it

In a copy of the Trailer Lighting example, give the lamp plugs X2 and X3
their terminals:

1. **Data → Database Editor** (Cmd+D). Click **New Component…**, choose
   **Component type** Signal Terminal, and type the **Name**
   "TERM-DT-SIZE16". On **Attributes**, set the cross-section range
   **0.5** to **1.5** mm². Click OK. (For a real harness, type the part number
   from your terminal's datasheet.)
2. On the **Terminal Groups** tab, click **New Terminal Group…**. Type the
   name "DT size 16", click **Add Entry**, choose TERM-DT-SIZE16 with
   **0.5** to **1.5** mm², and click **Save**.
3. On the **Components** tab, right-click **DT04-4P** → **Edit Pin Table…**.
   Select all four rows, choose "DT size 16" under **Terminal Group for
   selected pins**, click **Apply**, then **Save**.
4. **Data → Project Navigator** → **BOM**, **BOM:** Harness — Trailer. The
   terminals now include 8 × TERM-DT-SIZE16 (4 each for X2 and X3). The
   orange line names only the wire ends on X1 and X4.
