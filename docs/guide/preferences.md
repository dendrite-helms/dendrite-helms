# Preferences

Dendrite keeps two kinds of settings:

- **On this computer**, for every project you open: your name, the look, the
  tool strip, snapping and how sheets are laid out on screen.
- **In the project**, travelling with the `.dhelms` file: the project
  settings, grid and text sizes, revision numbering and the company frame.

This chapter covers the first kind, plus your company's own title block. The
project's own settings are in [Projects and
Sheets](projects-and-sheets.md#project-settings).

*Cmd* means **Cmd** on a Mac and **Ctrl** on Windows and Linux.

---

## Where each setting lives

| On this computer | In the project |
|---|---|
| **Preferences…**: your name | **File → Project Settings…** |
| **View → Appearance** | **Sheet → Grid Settings…** and **Text Size…** |
| The tool strip | **Sheet → Revision Settings…** |
| **View** switches: snapping, Wire Colours, Sheet Layout, Show Found Items in | The title block's fields and layout |
| The window's panels and sizes, recent projects | **Project → Company Frames…** (the frames the project holds) |
| Defaults for new projects: revision numbering and company frame | The library |

Switches that belong to a sheet, such as **View → Markups**, **Jumper Loops**
and **Wiring Table Leader Lines**, are kept with that sheet.

## Your name

**Preferences…** (the Edit menu; on a Mac, the Dendrite HELMS menu): **Your
name** is written into **Drawn by** on every sheet you create, and offered as
**Released by** when you release. It stays on this computer and never goes
into a settings file.

## Appearance

**View → Appearance:**

- **Refined** (the default): calm slate lines, blue selection, net labels as
  plain text, slim sheet ports, line icons.
- **Classic**: the original look, with blue boxes, green labels, purple ports
  and orange selection.

Only the look changes; the drawings, prints and exports keep their content.

**What the colours mean** is the same in both:

| Colour | Means |
|---|---|
| **Amber** (dashed) | Missing or not checked: a length not set, "Default — verify", a BOM note |
| **Green / red** segment | Scale check: drawn to its length / not |
| **Red** wires | Wires lying on top of each other against the rule |
| **Magenta** | A wire whose ends are in two different harnesses |
| **Orange** | High voltage: HV cables and connectors |
| **Yellow** row | Device Tree highlight after Cmd+click |
| **Grey** | An item on no sheet; an unused cavity; a port without a match; in italics: an item with no drawing left |
| *Italic* label | The net has only an automatic name (Net7) |
| **Green circle / orange square / orange circle** | While drawing: a pin / a loose wire end / the middle of a wire |

## The tool strip

The row of icons under the menus holds File and Edit commands, the drawing
tools of the open sheet, the markup tools, the Crosshair, Rule Check and
Export PDF, the Database Editor and the Project Navigator. A tool's button
stays pressed while the tool is on, the Crosshair's while it is shown.

- **View → Customize Tool Strip…**: choose a command under **Available
  commands** (by menu) and click **Add →**; **← Remove** takes one off; **▲**
  and **▼** put them in order; **Add Separator** adds a divider. **Reset to
  Standard** goes back to the original set.
- **View → Show Tool Strip** hides or shows it.

![Customize Tool Strip: the available commands on the left, the strip's on the right](images/ug-tool-strip.png)

## Drawing and viewing

These **View** switches are remembered on this computer:

- **Snap to Wire Ends** and **Snap to Wire Middles (T-junctions)**: what the
  Wire tool snaps to (see [Drawing and
  Wiring](drawing-and-wiring.md#drawing-wires)).
- **Crosshair** (**C**): thin lines across the sheet that follow the pointer
  (see [Projects and Sheets](projects-and-sheets.md#moving-around-a-sheet)).
  **Crosshair Look** sets their colour and thickness.
- **Wire Colours**: draws each wire in its wire type's colour (BK, RD, WH …)
  on logical sheets, with a thin dark edge. Prints and PDFs follow.
- **Sheet Layout**: one sheet, left and right, top and bottom, or four
  quadrants (see [Projects and Sheets](projects-and-sheets.md#tabs-and-split-view)).
- **Show Found Items in**: whether Cmd+click and the Device Tree find an item
  in **All Visible Areas** or on the **Target Sheet Only**.

**View → Scale Check (1:1 harness sheets)** is not remembered: it is off each
time Dendrite starts.

The start window can be switched off with **Show this window when Dendrite
starts**.

## Your company's title block: company frames

A **company frame** is your company's own title block, drawn in Dendrite's
editor, and, for each paper size, your own border with its zones.

**Project → Company Frames…:**

- **New…**, **Duplicate…**, **Rename…**, **Delete**. **Import…** and
  **Export…** move a frame to a colleague as a `.dhframe` file.
- **Edit Title Block…** opens the frame's title block in the editor. Its texts
  can hold **fields** that Dendrite fills, such as {PROJECT} or {REVISION}.
- **Borders:** **Add Border…** for a paper size (starting from Dendrite's own
  border), **Edit Border…**, **Zones…** and **Remove Border**. A sheet of a
  size without a border of its own keeps Dendrite's.
- **Use for This Project** makes the project's sheets use the frame.
- **Default for New Projects**: new projects on this computer start with a
  copy of this frame.

The title block's **Layout** (in **Sheet → Title Block…** and **Sheet →
Revision Settings… → Title Block Layout**) also lists the project's frames,
beside **Standard** and **Bottom strip**. Your own fields, such as a cost
centre or an approval number, are set up under **Custom fields** in **Sheet →
Title Block…**, and are shown where a company frame has them.

## Taking your settings along

- **File → Export Settings…** and **Import Settings…** carry project
  standards, the company frame, logo and custom fields, and your personal
  preferences in one `.dhsettings` file. Your name and the Claude Code key
  are never in it.
- A **template** (**File → Save as Template…**) starts new projects with
  your library, standards and frames (see [Projects and
  Sheets](projects-and-sheets.md#templates-and-settings-files)).

---

## Try it

In a copy of the Trailer Lighting example:

1. **Preferences…**: type your name. Make a new sheet (**Sheet → New
   Sheet…**) and double-click its title block: **Drawn by** shows your name.
   (Your name stays on your computer; a project you share does carry it in
   the title blocks of the sheets you drew.)
2. **View → Appearance → Classic**, look at the logical sheet, then back to
   **Refined**.
3. Turn on **View → Wire Colours**: the signal wires turn red and the grounds
   black, as their wire types say.
4. **View → Customize Tool Strip…**: take a command off the strip, click OK,
   and see it gone. Open it again and click **Reset to Standard**.
