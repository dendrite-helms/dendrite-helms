# Nets and Labels

A **net** is everything that is electrically one point: the pins, wires and
splice ports that carry the same signal. In the trailer example, the four
ground wires and splice SP1 are one net, **GND**. This chapter covers how nets
are formed, how they get their names, and how net labels and sheet ports show
them.

*Cmd* means **Cmd** on a Mac and **Ctrl** on Windows and Linux.

---

## What makes a net

Wires are **one net** when they:

- share a pin,
- end on the same splice,
- meet at a junction (a wire ended on the middle of another),
- run through two mated connectors, pin by pin,
- are joined through matching sheet ports, or
- carry the same net name you gave them.

Wires that only touch, cross or run alongside each other are **not** joined.

## Net names

Every net has a name:

- An **automatic** name (Net1, Net2 …) until you give it one. Automatic names
  are shown in *italics* and never join anything across sheets.
- A **name you give** (VBAT, GND, IND_L), shown upright. A given name is the
  same net everywhere it appears: on every sheet, and on one sheet too. Two
  wires that are not connected but carry the name GND are one net.

**To give a net a name**, do one of these:

- double-click one of its **net labels** and type the name,
- right-click a label → **Rename Net…**,
- type it under **Net** in **Wire Properties…**,
- select wires and type in the **Net** column of the **Properties** panel.

The new name is used on every sheet at once.

**Joining by name asks first.** If another net already has the name, Dendrite
asks, for example: "GND already exists (Trailer lighting) — connect this wire
to GND?" **Yes** joins the two nets into one. **No** changes nothing.

**Several wires at once:** select them on the sheet. The **Properties** panel
lists them with their nets, and **Same Net for All…** puts them all on one net,
with one question.

## Net labels

A **net label** (**L**, Draw → Net Label) is text on a wire that shows its
net's name. Next to the name it shows the wire's **info**: its ID and type,
such as `W005 · 1.0mm²-RD`.

- **Placing:** press **L** and click on a wire. Dendrite asks nothing: the
  label shows the net the wire is on. A label on no wire shows "?".
- **A label never connects anything.** It only shows the name. Rename the net
  and every label on it follows.
- **Right-click a label** for **Rename Net…**, **Rotate (horizontal /
  vertical)** (or **R**), **Text Size ▸**, **Wire Info ▸ Show / Hide**,
  **Align … Labels to This One** (with several selected) and **Delete Label**.
- Labels stacked on wires that run side by side line up their wire info by
  themselves.

## Sheet ports: wires that continue on another sheet

A **sheet port** (**P**, Draw → Sheet Port) is where a wire leaves one sheet
and continues on another, like an off-page connector.

- **Place one** by pressing **P** and clicking on a wire's loose end, or on a
  wire. The **Place Sheet Port** window asks for:
  - **Port name**: choose a port on another sheet, or type a new name,
  - **Net name** (optional),
  - **Direction**: bidir, in or out,
  - **Shows**: what it displays.
- **Ports with the same name** on different sheets are **matching ports**. The
  wire runs through them: the two drawn pieces are **one wire**, with one ID,
  one type, one length and one line in the wire list.
- **The port name is not a net name.** It only says which ports belong
  together. The net the port carries comes from its wire and is shown above
  it. A net name typed into the port's **Net name** box is the one exception:
  it renames the net and joins a net of that name without asking.
- **Direction** is only the shape: a triangle in or out, or a diamond for
  both. Nothing checks it.
- **Shows:** on its far side, a port shows either the **zones of its matching
  ports** ("2.D6" means sheet 2, zone D6) or its **port name**.

**Right-click a port** for:

- **Go to Matching Port on "…"**: opens that sheet at the port.
- **Edit Port…** and **Rename and Disconnect…**: renaming through Edit keeps
  the matching ports connected; **Rename and Disconnect…** renames only this
  one.
- **Show Port Name** or **Show Zones of Matching Ports**.
- **Rotate** (or **R**) and **Delete Port**.

A port without a match on another sheet is drawn in grey.

**Moving items to another sheet** makes the ports for you: a wire from a
moved item to one that stays is continued through a new pair of ports named
after the pin (see [Drawing and Wiring](drawing-and-wiring.md#moving-items-to-another-sheet)).

## Cutting and separating nets

- **Delete This Leg** (right-click a wire) cuts the wire in two. Both pieces
  stay on the net, to be drawn again.
- **Cut Net Here** (right-click a wire leg) deletes that leg, and the far side
  becomes a net of its own with a new automatic name. The side you cut keeps
  the name. If the two sides are still connected some other way, they stay
  one net.
- **Separate from Net** (right-click a wire, offered only when its net is in
  pieces held together by a name alone): the wire and everything connected
  to it get a new automatic name of their own.

## Finding nets

**Data → Project Navigator** (Cmd+Shift+P) → **Nets** lists every net with its
wires underneath: the sheet, from and to, wire type, harness, length,
terminals, current and any issues. **Filter nets…** narrows the list.
Double-click a net or a wire to show it on its sheet.

![The Nets tab: each net with its wires](images/ug-nets.png)

Select an item on a sheet, and the **Properties** panel lists its pins with
their nets (**Pins and Nets**).

---

## Try it

In a copy of the Trailer Lighting example, on the sheet "Trailer lighting":

1. Press **L** and click on any wire. The new label shows the wire's net. Press **Esc**.
2. Double-click the label **IND_L** (on the wire from X1:1 to X2:1) and type
   **IND_LEFT**. Every IND_L label now reads IND_LEFT. Check under **Data →
   Project Navigator → Nets**.
3. Double-click the same label again and type **GND**. Dendrite asks whether
   to connect this wire to GND. Click **No**: nothing changes.
4. Make a new logical sheet, "Rear lamps" (**Sheet → New Sheet…**). Back on
   "Trailer lighting", select **X3**, right-click → **Move to Sheet ▸ Rear
   lamps**, and click on the new sheet. X3's wires now continue through sheet
   ports on both sheets.
5. Right-click one of the new ports → **Go to Matching Port on "Trailer
   lighting"**. Open the **Wire List** in the Project Navigator: X3's wires are
   still one line each, with the same length as before.
