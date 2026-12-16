# Drawing and Wiring

A **logical sheet** is the schematic: it says what connects to what. This
chapter covers placing connectors, devices and splices, drawing the wires
between them, and giving the wires their types. Net names, net labels and
sheet ports are covered in Nets and Labels; the physical harness with its
lengths is covered in Harness Sheets.

*Cmd* means **Cmd** on a Mac and **Ctrl** on Windows and Linux.

---

## Components, items and instances

- The **component** is the catalogue entry in the library: DT04-4P.
- An **item** is one real thing in the vehicle, made from a component: **X2**,
  the left lamp's plug. Each item has its own **designation** (X2), unique in
  the project.
- An **instance** is one drawing of an item. X2 drawn on the logical sheet and
  X2 drawn on the harness sheet are two instances of one item, and the BOM
  counts it once.

## Placing items

In the Database Editor (**Data → Database Editor**, Cmd+D), choose a component
and click **▼ Place on Sheet**, then click on the sheet. On a logical sheet,
**I** (Place Component) opens the Database Editor for this.

The **Place** window asks for:

![The Place window for a new connector, X5](images/ug-place.png)

- **Designation**: suggested from the component's prefix (X5, A3, SP2), and
  can be changed.
- **Assigned to**: a **harness** or a **vehicle section**, never both.
  Connectors and splices belong to a harness. Devices sit in a vehicle section
  (Engine Bay, Dashboard …), because a harness only plugs into them.
- **Location note**: where it is in the vehicle ("engine bay, left side"),
  if you like.
- **How many?**: test contacts only, for how many contacts the set has.

Both can be changed later in the **Properties** panel.

**Harnesses and sections** are made in the **Device Tree** with the
**Harness** and **Section** buttons above the tree. The rules are: one
connector belongs to one harness, one wire belongs to one harness, and each
harness has one harness sheet.

**Moving an item to another harness:** change **Assigned to** in Properties,
or right-click it in the Device Tree → **Move to Harness ▸**, or drag it onto
the harness. Dendrite refuses while the item is still drawn on its old
harness sheet, or while one of its wires runs to an item that stays behind. A
message says which.

## Selecting, moving and turning

| To | Do this |
|---|---|
| Select | Click. **Shift+click** adds to the selection; **Shift+drag** selects with a box |
| Move | Drag, or the **arrow keys** (one grid step) |
| Turn 90° | **R** |
| Mirror left / right | **Y** |
| Mirror top / bottom | **X** |
| Delete from the sheet | **Delete** or **Backspace** |
| Find it elsewhere | **Cmd+click**: the Device Tree and the other open sheets show it |

The **Properties** panel shows what is selected: the item's designation,
**Assigned to**, location note and, for devices, the value.

Deleting the last instance of an item does not delete the item. It stays in
the Device Tree in grey italics. Right-click it there → **Place on current
sheet** to draw it again.

**Undo:** **Edit → Undo** (Cmd+Z) takes back one step; **Edit → Redo** brings
it back. The **History** panel lists every step since the project was
opened, newest on top: click a row to go back to that point, and click a grey
row to go forward again. Saving keeps the history.

## Drawing wires

Press **W** (Draw → Wire).

1. Click on a **pin** to start. A green circle shows the pin you will hit.
2. Click on empty space for each **corner**.
3. Click on the **pin** at the other end. The wire ends there, and the tool
   stays on for the next wire.
4. **Esc** ends the tool.

To end a wire in empty space, as a **loose end**, double-click.

| While drawing | Does |
|---|---|
| **Shift** | A straight leg to the nearest grid point at any angle |
| **Shift+Option** | The same, in 5° steps |
| **Tab** | Switches between going horizontal or vertical first |
| **Esc** | Drops the wire being drawn and ends the tool |

**What a wire snaps to**, in this order:

1. a **pin** (green circle),
2. a **sheet port**,
3. a **loose wire end** (orange square), to continue that wire,
4. the **middle of a wire** (orange circle), which makes a **junction**,
5. the grid.

Snapping to wire ends and to wire middles can be switched off under **View →
Snap to Wire Ends** and **View → Snap to Wire Middles (T-junctions)**.

**Wires never join by touching.** Two wires that only cross or run alongside
each other stay separate. Two wires may lie on top of each other only when
they share an end on one side and go to different pins on the other.
Otherwise Dendrite refuses the drawing, or marks the wires red after a move.

## Changing wires

- **Click** a wire to select one **leg** (a straight piece between two
  corners). **Double-click** to select the whole wire.
- **Move a leg:** click it first, then drag it sideways. Its neighbours
  stretch to follow. A drag on a wire that is not selected moves the view
  instead.
- Where wires lie on top of each other, **click again** to step through
  them.
- **Right-click** a wire for:
  - **Wire Properties…**
  - **Delete This Leg**: cuts the wire in two at that leg
  - **Split Wire Here**: a small gap where you clicked, giving two wires with the
    same net and properties; the second gets a new wire ID
  - **Delete Wire**
  - **Assign to Cable…**, **Cut Net Here** and **Separate from Net**, which
    are covered in their own sections and in Nets and Labels
- **Split Wires Along a Line** (**K**): drag a line across several wires, and
  each is split where the line crosses it.

**Wire IDs:** every wire gets the next number, W001, W002 …. A number is never
used twice, even after a wire is deleted. Rename one in Wire Properties, or
renumber a harness's wires with right-click the harness in the Device Tree →
**Rename Wires…**. A wire ID must be unique within its harness.

## Wire types

A wire's **type** is the library wire it is made of (`WIRE-1.0mm²-RD`): its
cross-section, colour, insulation and outer diameter. The BOM, the wiring
tables and the terminal choice depend on it.

- **The Wire Type tool (T):** choose a type in **Apply which wire type?**,
  then click each wire that gets it. **Esc** ends the tool.
- **Wire Properties…** (right-click a wire, or **Edit → Wire Properties…**):
  - **Wire** (its ID), **Net**, **From** and **To**
  - **Wire type**, **Expected current** (in A, compared with what the wire
    can carry), **From terminal** and **To terminal**
  - **Harness** (automatic from its ends, or chosen), **Length** (from the
    harness sheet's segments; typed by hand for a jumper, a wire with both
    ends on one connector) and **Loom**

![Wire Properties of the number plate wire: net PLATE, 2800 mm through S1a, S1b and S4](images/ug-wire-properties.png)

Only wires with a type are listed in the Device Tree, under their harness.

**How strict:** **File → Project Settings… → Wire type enforcement** decides
what happens when a wire's type does not fit its terminal or is overloaded.
**Warn** (the default) shows warnings, **Strict** refuses the change, and
**Off** says nothing.

## Splices and junctions

A **splice** (placed from the library, like a connector) joins wires for good.
Draw each wire to the splice's dot: every wire gets a **port** of its own, and
all of them are one net.

A **junction** is the dot you get when a wire is ended on the middle of
another wire. It joins the two nets on the drawing, but a real harness needs
a splice there. Right-click the junction → **Replace with Splice…** to put a
splice in its place, or **Delete Junction** to remove it.

## Cables

Draw the wires of a multi-core cable as ordinary wires. Then select them,
right-click → **Assign to Cable…**, and choose the cable type. Each wire
becomes a **conductor** of the cable and keeps its wire ID. An oval across
the wires, the **cable marker**, shows that they belong together ("C001
CABLE-…"). **Remove from Cable** takes a wire out again.

## Connectors that mate

Drag a connector face to face onto its counterpart, and it **snaps** to it
when three things are true: the library lists them for each other (**Mates
with**, see [The Library](the-library.md#mating-connectors)), their pin
numbers match, and the genders are opposite. While two connectors are snapped
together they are **mated**, and the nets pass through them pin by pin.

To unmate, drag one away, or right-click it → **Unmate from X…** (it moves
10 mm straight back). The wires stay as they are.

## Devices with connectors and cables

A device with **built-in connectors** (an ECU's headers) is placed as one
item: its connectors come along on its border, and wires are drawn to their
pins. A device with an **attached cable** comes with the cable already drawn
and locked. Drag its legs to tidy its route. When the cable ends in **flying
leads** (loose wire ends), a connector can be fitted on the sheet: select a
lead and drag its loose end onto the connector's pin. Right-click the device
→ **Save as Device Assembly…** then keeps the device and its fitted connectors
as one library part.

A device's box can be resized with its grips, and its pins moved along the
border; right-click → **Reset Pin Layout** puts them back where the library
has them.

## Moving items to another sheet

Select the items, then drag them onto another logical sheet's tab (or its row
in the Sheets panel) and hold until that sheet comes to the front. Drop them
in the drawing. You can also right-click → **Move to Sheet ▸** (or **Edit →
Move Selection to Sheet**) and click where they should go.

On the way, the items show as outlines: blue where they can go, **red** where
they would land on something. Dropping on red cancels the move. A wire from a
moved item to one that stays is continued through a pair of **sheet ports**.
It is still one wire, with the same ID, type and net.

Only where the items are drawn changes. Their designations, harness, nets and
wire IDs stay the same.

## Markups

**Draw → Markup** has **Line**, **Arrow**, **Rectangle**, **Circle** and
**Text**, in the colour chosen under **Colour**, for notes and highlights
that are not part of the design: "check this", an arrow to a pin, a box
around a change. Drag a shape out (hold **Shift** for 45° steps, a true square
or a circle). For a text, click where it goes and type.

Markups stay where you put them and print with the sheet. **View → Markups**
hides them on the sheet you're looking at.

---

## Try it

In a copy of the Trailer Lighting example, on the sheet "Trailer lighting":

1. **Double-click** the wire from **X1:7** to **X4:1** (the number plate light)
   to select the whole wire. Right-click it → **Wire Properties…**: it shows
   the net PLATE, its ends X1:7 and X4:1, and its type. Type **0.5** A as
   **Expected current** and click OK.
2. Right-click the same wire → **Split Wire Here**. There are now two wires
   with a small gap, and the second has a new wire ID. Look in the Device
   Tree under Trailer → Wires. Then **Edit → Undo** (Cmd+Z).
3. Select **X4** and press **R** four times: it turns all the way round, and
   its wires follow.
4. **Draw → Markup → Text**: click beside X4 and type "LED lamp?". Press
   **Esc**.
5. Look at the **History** panel: each step is listed. Click the row below
   your markup to take it back.
