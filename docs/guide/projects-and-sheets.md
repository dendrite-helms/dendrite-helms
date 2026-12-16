# Projects and Sheets

A **project** is one `.dhelms` file: everything about one vehicle, machine or
product: its library, sheets, harnesses, wires, revisions and settings. A
project is made of **sheets**, the drawings you work on.

*Cmd* means **Cmd** on a Mac and **Ctrl** on Windows and Linux.

---

## The main window

![The main window: the Sheets panel, the open sheets as tabs, the Properties panel](images/ug-main-window.png)

- **The menus** at the top: File, Edit, View, Draw, Sheet, Project, Tools,
  Data and Help.
- **The tool strip** below them: the drawing tools of the active sheet. They
  are also in the **Draw** menu, and each has a one-letter key (see
  [Keyboard Shortcuts](shortcuts.md)).
- **Left:** the **Sheets** panel and the **Device Tree**, as two tabs.
  The Sheets panel lists the sheets; the Device Tree lists the harnesses and
  what is in them.
- **Middle:** the open sheets, each in a tab.
- **Right:** **Properties** (what is selected), and **History** (the undo steps).

Panels can be dragged to another side, or pulled out as windows of their
own. History is shown and hidden from the **Edit** menu.

## Projects

### The start window

When Dendrite starts, it shows the **recent projects**. Double-click one to
open it, or choose **Open Other…**, **New Project…** or **Continue without a
Project**. Untick **Show this window when Dendrite starts** if you would rather
not see it; **File → Start Window…** brings it back.

### New, open, close

| What | Where |
|---|---|
| A new, empty project | **File → New Project…** (Cmd+N): **Project name** and **Save location** |
| Open a project | **File → Open Project…** (Cmd+O), **File → Open Recent**, or double-click the file in Finder |
| A second project beside this one | **File → Open Project in New Window…** (Cmd+Shift+O) |
| Close it | **File → Close Project** |

One window holds one project. A second project opens in a window of its own,
with its own Save and Undo, so the two never mix.

A new project starts empty: no sheets and an empty library. Every project
keeps its own library, so a project file always carries everything it needs
and opens the same on another computer. Fill it with **Import…** in the
Database Editor (see [Getting Started](getting-started.md), step 2), or start
from a template (below).

### Saving: the working copy

You edit a **working copy** of the project, not the file itself. Every change
goes into the working copy at once, but the `.dhelms` file only changes when
you choose **File → Save** (Cmd+S).

- The window title marks a project with unsaved changes.
- Closing with unsaved changes asks **Save**, **Don't Save** or **Cancel**.
  Don't Save leaves the file as it was at the last save.
- **Undo survives saving.** Saving is not an undo step, and Edit → Undo still
  takes back what you did before the save, until the project is closed.

Save also writes a small `.json` file beside the project with its name and
sheet list, for teams that keep projects in version control. You can ignore it.

**Older project files:** a project from an older Dendrite is upgraded when it
opens. A backup of the old file is kept beside it, named for example
`Trailer.dhelms.v40.bak`.

### Project settings

**File → Project Settings…** holds what applies to the whole project:

- **Project name**: shown in the window title and on every export. The file
  keeps its own file name.
- **Company** name and **Logo**, for exported BOMs and reports.
- **Title block** fields shown on every sheet: **Project number**,
  **Customer**, **Vehicle type**, **Standard**.
- **Wire type enforcement**: how strictly wire problems (no wire type, a
  terminal out of range, over capacity) are treated.
- **Ambient temperature**: used to derate the wires' current capacity.
- **Splice BOM threshold**, **Sub-segment lengths**, **Default jumper
  length**, **Wire end allowance** and **BOM length unit**: how lengths and
  splices are counted in the BOM. The window explains each one.

### Templates and settings files

If your projects start the same way (your library, your company's title block
and your standards), make a **template** once:

1. Set up a project the way new projects should start, and save it.
2. **File → Save as Template…** writes a copy with the library, the standards
   and the company frames, but no sheets, items or wires.
3. For a new project: **File → New Project from Template…**. Choose the
   template, then where the new project goes. It opens with one empty sheet.

To share only the settings (no library) with a colleague or another project,
use **File → Export Settings…** and **File → Import Settings…**. A
`.dhsettings` file carries any of three groups: **Project standards**,
**Company frame, logo and custom fields**, and **Personal preferences**.
Before it changes anything, Import shows what the file would change. The
whole import is one undo step.

## Sheets

There are two kinds of sheet:

| | Logical sheet | Harness sheet |
|---|---|---|
| What it shows | The schematic: what connects to what | One harness as it is built: its branches with lengths |
| How many | As many as you like | One per harness |
| Makes connections | Yes: wires are drawn here | Never: it routes the wires drawn on logical sheets |
| Page | A-sizes and custom sizes | A1–A4 not to scale (lengths are typed), or a custom size at 1:1 |

### A new sheet

**Sheet → New Sheet…** (Cmd+Shift+N), or the **New Sheet** button at the top of the
Sheets panel.

![The New Sheet window](images/ug-new-sheet.png)

- **Sheet name**: shown in the tab, the Sheets panel and the title block.
- **Sheet number**: Dendrite suggests the next one. Any text works (1, A_01,
  01_A1), as long as no other sheet has it. It is shown in the Sheets panel, in
  the frame and in the zone references of sheet ports.
- **Sheet type**: Logical or Harness. A harness sheet also asks for its
  **Harness**: one that has no sheet yet, or **New harness…**.
- **Page size**: every new sheet is landscape. A custom size taller than wide
  is turned.

### The Sheets panel

Each sheet shows its number, then its name; ≡ marks a logical sheet and 〰 a
harness sheet. A dot • marks the sheets open in tabs, and the active one is
bold. Click a sheet to open it.

Right-click a sheet for **Rename…**, **Sheet Number…**, **Renumber Sheets…**,
**Move to Folder** and **Delete Sheet…**.

- **Folders:** the **Folder** button at the top of the panel, or right-click → **New
  Folder…**. Drag sheets and folders to reorder them or move them into a
  folder. Shift-click or Cmd-click selects several sheets, to move them
  together. New sheets go into the selected folder. Deleting a folder keeps
  its sheets.
- **Renumber Sheets…** gives several sheets new numbers in one go.
- **Deleting a sheet** also removes what was placed on it. Items that are then
  on no sheet stay in the project and show in the Device Tree in grey italics.
  Edit → Undo brings the sheet back.

### Tabs and split view

Every open sheet has a tab. **File → Close Sheet** (Cmd+W) closes the tab
only; nothing is deleted.

To see two or four sheets at once, use **View → Sheet Layout**: **One
Sheet**, **Left | Right**, **Top / Bottom** or **Four Quadrants**. Drag a tab
into another area, or right-click it → **Move to Left** (or Right, Top,
Bottom). In the one-sheet layout that also splits the window.

![Split view: the logical sheet on the left, the harness sheet on the right](images/ug-split-view.png)

**Cmd+click** an item, or click it in the Device Tree, and the other areas
find it too: Cmd+click X1 on the logical sheet and the harness sheet selects
X1 and centres it. **View → Show Found Items in** decides whether this happens
in **All Visible Areas** or on the **Target Sheet Only**.

### Moving around a sheet

| To | Do this |
|---|---|
| Move the sheet | Two-finger scroll on a trackpad; or hold Space and drag; or drag with the middle mouse button |
| Zoom | Mouse wheel; or Shift + two-finger scroll |
| See the whole page | **F** (View → Fit Page to Window) |
| Show or hide the grid | **G** (View → Toggle Grid) |
| Show or hide the crosshair | **C** (View → Crosshair), or its button on the tool strip |

**The crosshair** is two thin lines across the whole sheet window that follow
the mouse pointer, to see whether items line up: put it on a pin of X1 on the
left, and look along the line whether X7 on the right sits on it. It moves in
steps of the snap grid, so a pin on the grid lies exactly on the line; with the
Wire tool on, it shows the grid point where a click would land. While you drag
an item it follows the pointer, not the item's pins: drop the item, then check.
It works on logical and harness sheets, and is never printed or exported.
**View → Crosshair Look** sets its **Colour** (Standard, or one of the eight
markup colours) and its **Thickness** (Thin, Medium, Thick), which stays the
same on screen however far you zoom. Violet or green is easy to tell from the
wires: red and orange mean something on a sheet (see
[Preferences](preferences.md#appearance)).

The small map in the bottom right corner of the sheet shows which part of the page you are
looking at.

### Grid and text size

- **Sheet → Grid Settings…**: the **Visible grid**, the **Snap grid** (where
  items land) and the **Wire snap grid**, as **Project defaults** and for
  **This sheet**. Tick **Use the project defaults** to follow the project.
- **Sheet → Text Size…**: the size of labels, ports and harness names, again
  as a project default and for this sheet.

### The title block and the frame

New sheets have a frame with **zones** (columns 1, 2, 3 … and rows A, B, C …,
like a map) and a **title block** in the bottom right corner. Double-click the
title block, or choose **Sheet → Title Block…**:

- **This sheet:** its **Title** (the sheet's name if left empty), and
  **Drawn by**, **Checked by**, **Approved by**, each with a date. **Drawn by**
  starts with the name set in **Preferences…** (the Edit menu; on a Mac, the
  Dendrite HELMS menu).
- **Show the title block on this sheet** and **Show the frame and its
  zones**: untick them for draft work. Zone references on sheet ports keep
  working.
- **Project — shown on every sheet:** company, project number, customer,
  vehicle type, standard, logo, and the **Layout** of the title block.

Your company's own title block and borders are drawn in **Project → Company
Frames…**. The revision field is filled by **Sheet → Release Revision…**,
covered in the Revisions chapter.

**Make Landscape** (Sheet menu, or right-click the sheet in the Sheets panel)
turns a portrait sheet from an older project, but only while nothing is drawn
on it.

---

## Try it

In a copy of the Trailer Lighting example (**Help → Open Example Project →
Trailer Lighting**):

1. In the Sheets panel, click the **Folder** button and name it "Trailer". Drag both
   sheets into it.
2. Open both sheets, choose **View → Sheet Layout → Left | Right** and drag
   the harness sheet's tab to the right area. **Cmd+click X2** on the logical
   sheet: the harness sheet selects X2 too.
3. Double-click the title block of the logical sheet and type **Checked by**
   with a date. Click OK, then **File → Save**.
4. Close the project, open it again from **File → Open Recent**, and check
   the title block.
