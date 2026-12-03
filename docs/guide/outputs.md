# Outputs

Everything Dendrite produces comes from the same project: the **BOM** and
the other lists in the Project Navigator, the **design rule check**, the
**reports** as Excel, CSV or PDF, and the **sheets** as PDF or on paper. They
are always up to date with the drawing; nothing has to be refreshed by hand.

*Cmd* means **Cmd** on a Mac and **Ctrl** on Windows and Linux.

---

## The Project Navigator

**Data → Project Navigator** (Cmd+Shift+P) holds the project's lists, each on a
tab:

| Tab | What it lists |
|---|---|
| **Nets** | Every net with its wires (see [Nets and Labels](nets-and-labels.md#finding-nets)) |
| **Warnings** | The design rule check |
| **BOM** | What to buy, per harness, section or for the whole infrastructure |
| **Wire List** | Every physical wire with its ends, type, length, capacity and voltage drop |
| **Segments** | Each harness's segments with their lengths and wires (see [Harness Sheets](harness-sheets.md#lists-of-lengths)) |

Double-click a line on the Nets or BOM tab to show it on its sheet. The
**Export…** button on the BOM, Wire List and Segments tabs writes that list
straight to a file.

## The BOM

Choose what the BOM is for under **BOM:**

- **Harness — …**: everything one harness is built from.
- **Section — …**: the devices and busbars of one vehicle section.
- **Infrastructure — all devices**: every device and busbar of the project.
- **Test material**: test contacts that belong to no harness.

The lines are grouped by part number into categories: Busbars, Devices,
Connectors, HV assembly parts, Splices, Wires, Cables, Terminals, Seals,
Cavity plugs, Accessories and Consumables. Open a line to see what it counts:
under 3.2 m of WIRE-1.5mm²-BK are the pieces W001 2100 mm, W002 1300 mm ….

- **An amber note** on a line says what could not be counted: "+ 2 wires
  without length", "18 wire ends without a terminal".
- **Wires** are counted by length, in the **BOM length unit** of **File →
  Project Settings…** (mm, cm or m). **Wire end allowance** there adds extra
  length per wire end (for stripping and crimping) to the BOM only.
- **Splices** on 10 mm² of wire or less are **consumables**, counted at the
  bottom. Bigger ones are BOM lines. The limit is the **Splice BOM threshold**
  in Project Settings.
- Devices show their **Value** and **Rating**, and components their
  **Internal P/N**, in columns of their own.

![The BOM of harness Trailer](images/gs-bom.png)

## Design rule check

**Sheet → Run Design Rule Check** (Cmd+Shift+D) checks the open sheet and
lists what it finds. The **Warnings** tab of the Project Navigator checks the
whole project: click **▶ Run DRC**, and each finding is listed with its
**Severity**, **Rule** and **Message**. It updates as you work.

The findings are things like a wire type that does not fit its terminal, a
wire whose route has no length, a sheet port without a match, a splice over
its rating, or a conduit too small for its bundle. Each has a short rule
code (WIRE, SEG_LENGTH, PORT_UNMATCHED …) so that findings of one kind can be
found together.

## Export Reports

**File → Export Reports…** (Cmd+E) writes the reports as files:

- **Workbooks for each harness** (tick the harnesses, or **All Harnesses**):
  - **BOM** (for purchasing): Components and Wire List.
  - **Manufacturing** (for building): Wire List, Connector Pin Table,
    Unconnected Pins, Unassigned, Connections, Design Rules and Segments.
- **Infrastructure**: all devices, with a worksheet per section.
- **Format:** **Excel (.xlsx)**, **CSV** (for European Excel: semicolons and
  decimal commas), or **PDF**.
- **Include what each BOM line counts** adds the pieces (W001 950 mm, X1:1 …)
  under each line.
- **Folder:** an **Exports** folder next to the project file, unless you
  choose another.

Each harness gets files of its own. The company name and logo from **File →
Project Settings…** are in each report's header.

## Export PDF and Print

**File → Export PDF…** (Cmd+Shift+E) and **File → Print…** (Cmd+P) open the
same window. The sheets come out as they are drawn: without the grid,
selection or highlights, with the text kept as text.

![The Export PDF window](images/ug-export-pdf.png)

**Sheets:**

- **This sheet**.
- **Chosen sheets — one PDF**: tick them, or **All**.
- **Package — with cover, sheet index and reports**: the drawing package.
  Tick **Cover page**, **Sheet index**, and the **reports after the sheets**:
  **BOM** and **Manufacturing** for each harness, and **Infrastructure**.

In a PDF of several sheets, every **sheet port is a link** to its matching
port: a click shows that sheet. **Bookmarks** list the sheets, in the folders
of the Sheets panel.

**Pages:** a sheet of a standard size (A4–A0, US Letter, Tabloid, ANSI D and
E) comes out on that paper. Any other size, like a long 1:1 harness board,
can come out:

- **1:1 at sheet size**: one long page.
- **Fit to page**: a review copy, scaled onto A4–A0 (**Fit to page on:**).
  The page says "Printed at 24 % — do not measure".
- **1:1 tiles**: cut into A4 or A3 pages at true size (**1:1 tiles on:**).
  Each tile is named by row and column (B3), overlaps its neighbours by 10 mm
  and has alignment crosses. A tile map comes first.

Every page printed at 1:1 has a 100 mm **check bar**: measure it to be sure
the printer did not scale the page.

- **Mark sheets that are not released** prints NOT RELEASED in red in the
  margin of every sheet that is not released as it stands.
- **Black and white** prints all lines black.
- **Pages longer than 5.08 m:** two ways to write such a page, because PDF
  viewers differ. The window explains both.

**Publications:** set up the sheets and choices once, then click **Save As…**
next to **Publication:** and give it a name ("Customer copy"). Choose it again
from the **Publication** list, or make the PDF in one step from **File →
Export Publication**. A publication is the sheets as they stand at the
moment you export them. It is never a release.

## Harness file sets

**File → Export Harness File Sets…** makes a folder for each ticked harness,
with everything a harness maker needs: the harness sheet's PDF and the
harness's BOM with its Wire List, plus the **Manufacturing workbook** if
ticked. Choose **Reports as:** PDF, Excel and / or CSV. **Join the PDF reports
onto the drawing** makes one PDF per harness instead. A harness sheet of no
standard size comes out at sheet size, fitted or in tiles, as you choose.

Releasing a project version writes the file sets as well (covered in the
Revisions chapter).

---

## Try it

In a copy of the Trailer Lighting example:

1. **Data → Project Navigator → BOM**, **BOM:** Harness — Trailer. Open the
   line WIRE-1.5mm²-BK to see its four pieces.
2. **File → Project Settings…**: set **Wire end allowance** to **20** mm and
   click OK. In the BOM, each wire is now 40 mm longer (20 mm at each end).
   The Wire List still shows the lengths from the harness sheet.
3. On the **Warnings** tab, click **▶ Run DRC**. The findings include the
   pins without a terminal group, which [The Library](the-library.md#try-it)
   chapter shows how to fix.
4. **File → Export Reports…**: tick **BOM** and **Manufacturing**, choose
   **Excel**, and click Export. Open the files from the **Exports** folder
   next to your project.
5. **File → Export PDF…**: choose **Package**, tick **Cover page**, **Sheet
   index** and **BOM for each harness**, and click **Export**. Then click **Save As…**
   next to **Publication:** and name it "Customer copy". Next time, **File →
   Export Publication → Customer copy** makes the same PDF in one step.
