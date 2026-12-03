# Getting Started: a Trailer Lighting Harness

In ten steps you build a small harness for a trailer's rear lights, from an
empty project to its bill of materials (BOM):

- **X1** — the trailer's plug, 8 pins
- **X2** and **X3** — the plugs of the left and right rear lamps, 4 pins each
- **X4** — the plug of the number plate lamp, 2 pins
- **SP1** — a splice that joins the four ground wires into one

Everything comes from the **starter library** that ships with Dendrite.
*Cmd* means **Cmd** on a Mac and **Ctrl** on Windows and Linux.

> **Want to see the result first?** **Help → Open Example Project → Trailer
> Lighting** opens a copy of the finished harness.

---

## 1. Create a project

**File → New Project…** (Cmd+N). Type the **Project name** "Trailer Lighting",
choose a **Save location**, and click OK.

A new project is empty: no sheets, and an empty library. Every project keeps
its own library, so a project file always has everything it needs.

## 2. Import the starter library

Open the library: **Data → Database Editor** (Cmd+D). Click **Import…** at the
top right; the file dialog opens at the starter library, `components.json`.
Click **Open**. A box lists what was imported.

![The Database Editor with the starter library; DT04-4P chosen](images/gs-library.png)

The library now has connectors, wires, terminals, a splice and accessories.
Click a group (such as **Connector (LV)**) to open it, and a component to see
its page.

The starter library also brings three sample harnesses (Engine Harness, Body
Harness, Dashboard Harness) and four vehicle sections. They stay empty: ignore
them, or right-click one in the **Device Tree** → **Delete Harness**.

## 3. Add a logical sheet

**Sheet → New Sheet…** (Cmd+Shift+N). **Sheet name:** "Trailer lighting",
**Sheet type:** Logical, **Page size:** A3. Click OK.

A *logical sheet* is the schematic: it says what connects to what. It has no
lengths and no physical layout; those come in step 9.

## 4. Create the harness

In the **Device Tree** (left), click the **Harness** button above the tree and
name the new harness "Trailer".

A *harness* is everything built and delivered as one piece: its connectors,
splices and wires. Each connector belongs to exactly one harness.

## 5. Place the connectors

In the Database Editor, open **Connector (LV)**, choose **DTM04-8PA** and click
**▼ Place on Sheet**. Click on the sheet where X1 should go. In the window that
opens, the **Designation** is already **X1**; set **Assigned to:** Trailer and
click OK.

Place the others the same way:

| Component | Designation | Assigned to |
|---|---|---|
| DT04-4P | X2 (left lamp) | Trailer |
| DT04-4P | X3 (right lamp) | Trailer |
| DT04-2P | X4 (number plate lamp) | Trailer |

Put X1 on the left and X2 – X4 in a column on the right. If X1's wires would
have to go round it to reach the lamps, select X1 and press **Y** to mirror it.

## 6. Place the splice

In the Database Editor, open **Splice**, choose **SPLICE-0.5to2.5mm²-IS**,
click **▼ Place on Sheet** and click between X1 and the lamps. Keep the
designation **SP1** and assign it to Trailer.

A *splice* joins wires permanently (a crimp or a weld). Each wire you draw to
it gets a port of its own, and all its wires are one net.

## 7. Draw the wires

Press **W** for the Wire tool. Click on **X1 pin 1**, then on **X2 pin 1**: the
wire ends on the pin, and the tool stays on for the next one. Draw these seven:

| From | To | What it is |
|---|---|---|
| X1:1 | X2:1 | left indicator |
| X1:2 | X3:1 | right indicator |
| X1:3 | X2:2 | left tail light |
| X1:4 | X3:2 | right tail light |
| X1:5 | X2:3 | left brake light |
| X1:6 | X3:3 | right brake light |
| X1:7 | X4:1 | number plate light |

Then the grounds: click **X1:8**, then click close to the **SP1** dot. Do the
same from **X2:4**, **X3:4** and **X4:2**. Press **Esc** to end the tool.

![The logical sheet: X1, SP1, the lamps and the wires](images/gs-logical.png)

**Bends:** a click on empty space makes a corner. **Mistakes:** **Edit → Undo**
(Cmd+Z) takes back the last step.

## 8. Give the wires their types

Press **T** (Wire Type…). In **Apply which wire type?**, choose
**WIRE-1.0mm²-RD**, then click each of the seven signal wires. Press **Esc**,
press **T** again, choose **WIRE-1.5mm²-BK** and click the four ground wires.

A wire's type gives it its cross-section and colour, which the BOM, the wire
list and the wiring tables use.

**Optional — name the nets:** right-click a wire → **Wire Properties…** and type
a name in **Net:** (IND_L, TAIL_R, GND …). Names make the wire list readable.

## 9. Draw the harness sheet

**Sheet → New Sheet…**: **Sheet name** "Trailer harness", **Sheet type:**
Harness, **Harness:** Trailer. Click OK.

A *harness sheet* is the physical harness. It never creates connections: it
routes the wires you drew in step 7.

1. **Connectors:** press **I** (Place Connector / Device Reference), choose
   **X1** and click on the sheet. Place X2, X3 and X4 the same way, X1 on the
   left and the lamps on the right.
2. **Segments:** press **S**. Click **X1**, then an empty spot towards the
   lamps — a *breakout point* **BP1** appears there — then **X2**. Press
   **Esc** to end that chain (the tool stays on). Start again at **BP1** and
   click **X3**; **Esc**; then **BP1** and **X4**. Press **Esc** twice to put
   the tool away.
3. **Lengths:** double-click a segment and type its length in mm: **S1** (X1 –
   BP1) **2500**, **S2** and **S3** **900**, **S4** **300**.
4. **The splice:** press **X** (Place Splice on Segment), choose **SP1** and
   click on **S1**. In **Splice Position**, type the **Distance** 2100 mm and
   choose **from X1**. S1 is now two parts, S1a and S1b.

![The harness sheet: X1, the splice on S1, the branches to the lamps](images/gs-harness.png)

Every wire's length is now the sum of the segments it runs through:
X1 → X2 is 2500 + 900 = 3400 mm.

## 10. Wiring tables and the BOM

**Wiring tables:** right-click **X1** → **Place Wiring Table**; do the same on
**SP1**. Each table lists the cavities (for the splice: its ports) with the
wire, colour, cross-section, net, where it goes and its length. Drag a table
where you want it.

**The BOM:** **Data → Project Navigator** (Cmd+Shift+P), tab **BOM**, then
**BOM:** Harness — Trailer.

![The BOM of harness Trailer](images/gs-bom.png)

The orange line "wire ends without a terminal" is right: the starter library's
connectors have no terminal groups yet, so Dendrite cannot choose terminals
for them. Terminal groups are set on a connector's page in the Database Editor.

**Outputs:** **File → Export Reports…** (Cmd+E) writes the BOM and the
manufacturing tables as Excel, CSV or PDF; **File → Export PDF…** (Cmd+Shift+E)
prints the sheets. **File → Save** (Cmd+S) saves the project: until then,
your edits live in a working copy.

---

## Next steps

- Compare with the finished example: **Help → Open Example Project → Trailer Lighting**.
- **[Keyboard Shortcuts](shortcuts.md)** — work faster with the one-letter tools.
- **[Glossary](glossary.md)** — the words used above, and many more.
