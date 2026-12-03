# Harness Sheets

A **harness sheet** shows one harness as it is built: its connectors, the
**segments** of the bundle between them with their lengths, the splices on
the segments, and the accessories along them. From it, Dendrite works out
every wire's length.

A harness sheet **never makes connections**. It routes the wires you drew on
the logical sheets. To connect something, draw the wire on a logical sheet;
the harness sheet then routes it.

*Cmd* means **Cmd** on a Mac and **Ctrl** on Windows and Linux.

---

## Making a harness sheet

**Sheet → New Sheet…** with **Sheet type** Harness, and choose the
**Harness** (one that has no sheet yet, or **New harness…**). Each harness has
one harness sheet. A harness sheet keeps its harness even when you rename the
sheet.

Choose the page size:

- **A1–A4: not to scale.** Draw the harness as it is clearest, and type the
  lengths.
- **A custom size: drawn at 1:1.** The drawing is the real size, for a
  harness board, and can be checked against the typed lengths.

**Sheet → Assign Harness…** binds a harness sheet that has none (or has
nothing drawn on it yet) to a harness without a sheet.

![The trailer harness: X1 on the left, SP1 on S1, the branches to the lamps, wiring tables](images/gs-harness.png)

## The tools

| Key | Tool | What it does |
|---|---|---|
| **I** or **P** | Place Connector / Device Reference | Puts a connector of this harness on the sheet |
| **S** | Harness Segment | Draws the bundle from node to node |
| **B** | Breakout Point | A point where the bundle splits |
| **X** | Place Splice on Segment | Puts a splice of this harness on a segment |
| **A** | Place Accessory | Conduit, sleeve, tape, clamp, grommet, ID tag, splitter |

They are also in the **Draw** menu and on the tool strip. **Esc** ends a tool.

## Connectors and device references

Press **I** (or **P**). The list offers this harness's connectors that are not
on the sheet yet, and the devices its wires end on. Choose one and click
where it goes.

- Connectors come from the logical sheets. Place a connector there first,
  then put it on the harness sheet. A connector that is on no harness yet
  shows "(joins this harness)": placing it here puts it in this harness.
- A **device reference** is a device that wires of this harness end on, drawn
  as a dashed grey box marked "(ref)". It is not part of the harness or its
  BOM, and it can be on several harness sheets.
- In the Device Tree, a dot on a connector's icon shows whether it is on its
  harness sheet: **green** means it is, **blue** means not yet.
- A connector whose part has **views** (see [The
  Library](the-library.md#views-and-3d-models)) shows its top view.
  Right-click it → **Show Pin side View** adds the pin side view beside it.
- Top views and test contacts turn by themselves to face their segments. To
  turn them by hand with **R**, **Y** and **X** instead, tick **Sheet → Orient
  Items by Hand**.
- Right-click a connector → **Remove from Harness Sheet** takes it off the
  sheet. It stays in the harness and on the logical sheets.

## Segments and breakout points

Press **S** and click from node to node:

1. Click **X1**, then a spot on empty space: a **breakout point** (BP1) appears
   there, and the segment S1 runs from X1 to it.
2. Click **X2**: the segment S2 runs from BP1 to X2.
3. **Esc** ends that chain, and the tool stays on. Start the next chain at
   **BP1**. **Esc** twice puts the tool away.

A segment is a straight piece of the bundle (S1, S2 …), and every wire routed
through it runs along it. Its line gets thicker the more wires it carries. A
**breakout point** (BP1 …) is only where the bundle splits: it has no
electrical meaning and no BOM line. **B** places one on its own; clicked on a
segment, it splits that segment in two.

Drag connectors and breakout points to rearrange the drawing. The segments
follow.

## Lengths

**Double-click a segment** (or right-click → **Set Length…**) and type its
length in mm. A segment without a length is drawn dashed amber.

**Every wire's length is the sum of the segments it runs through.** Dendrite
finds each wire's **route**, the path between the connectors at its two ends,
by itself. In the example, X1 → X2 runs through S1 (2500) and S2 (900), so it
is 3400 mm.

- A wire's route can be **incomplete** (a segment on it has no length) or
  **unrouted** (one end is not on the sheet, or there is no path to it). Wire
  Properties and the wire list say which.
- **On a 1:1 sheet,** the length window also asks how to adjust the drawing:
  move the far end (and what hangs off it), move the near end, or keep the
  drawing as it is. Right-click → **Use Drawn Length (… mm)** takes the length
  from the drawing. **View → Scale Check (1:1 harness sheets)** colours each
  segment green when it is drawn to its length (±1 mm) and red when not.
- **Right-click a segment** for **Set Length…**, **Clear Length** and **Delete
  Segment**.

## Splices on segments

A splice sits **on** a segment; it does not branch the bundle. Press **X**,
choose the splice, and click on the segment. If the segment has a length,
**Splice Position** asks how far along it is: type the **Distance** and choose
**from** which end.

The splice divides the segment into **sub-segments**, so S1 becomes S1a and
S1b. Right-click a sub-segment → **Set Length of S1 (whole)…** changes the
whole segment. **File → Project Settings… → Sub-segment lengths** decides
whether the sub-segments must always add up to the whole (**Enforce**) or may
be typed freely, with a check that warns when they don't (**Warn**).

Right-click a splice → **Remove Splice from Segment**.

## Jumpers

A **jumper** is a wire with both ends on one connector. It runs through no
segment, so it is drawn as a small loop on the connector, with a **default
length** (200 mm unless changed in Project Settings) shown in amber as
"Default — verify". Right-click the loop → **Set Jumper Length…**, **Confirm
Default Length** or **Reset to Default Length**. **View → Jumper Loops
(harness sheets)** hides the loops.

## Accessories

Press **A** and choose the accessory from the library:

- **Conduit, corrugated sleeve, tape:** click where it starts on a segment and
  where it ends. It can run across breakout points. **Esc** after the first
  click drops the start point.
- **Clamp, grommet, ID tag:** click their position on a segment.
- **TPU splitter (Y, T, 3-axis):** click a breakout point that has exactly
  three branches.

Accessories are drawn as see-through bands, small symbols and badges. Right-
click one → **Accessory Properties…** for where it runs, its **applied
length** (for tape including the overlap and layers), its distance from a
node, or an ID tag's **Printed text**. They are counted in the harness's BOM.

Dendrite estimates the bundle's diameter from the wires' outer diameters and
checks that it fits the conduit.

## Wiring tables

Right-click a connector or splice → **Place Wiring Table**. The table lists a
row per cavity (for a splice, per port): the wire, its colour and
cross-section, the net, where it goes, its length and the terminal. It stays
up to date by itself. Drag it where you want it. A dashed **leader line**
links it to its connector; **View → Wiring Table Leader Lines (harness
sheets)** hides them.

Right-click a table for **Columns…** (which columns it shows), **Reset Size
(100 %)** and **Remove Wiring Table**.

## Lists of lengths

**Data → Project Navigator** has the lists that come from the harness sheet:

- **Wire List:** every wire with its ends, type, length and where the length
  comes from, its current capacity and voltage drop.
- **Segments:** every segment with its ends, its length and the wires through
  it.
- **BOM:** the wires by length, the terminals, seals, splices and accessories.

![The Segments tab: S1a and S1b (S1, divided by SP1), S2 to S4, with their wires](images/ug-segments.png)

These are covered with the exports in the Outputs chapter.

---

## Try it

In a copy of the Trailer Lighting example, on the sheet "Trailer harness":

1. Double-click **S4** (BP1 – X4) and change its length from 300 to **500**.
   Open **Data → Project Navigator → Wire List**: the wire X1:7 → X4:1 is now
   3000 mm (2500 + 500).
2. Press **A** and choose **CONDUIT-NW13-PA6**. Click on S1 close to X1, then
   close to BP1. The conduit is drawn along S1, across SP1. Right-click it →
   **Accessory Properties…** to see its applied length. The BOM lists it
   under **Accessories**.
3. Right-click **X2** → **Place Wiring Table**. Drag the table beside X2,
   then right-click it → **Columns…** and untick a column you don't need.
4. Right-click the segment **S2** → **Clear Length**. It turns dashed amber,
   and the wires to X2 have no length in the Wire List. **Edit → Undo** brings
   the length back.
