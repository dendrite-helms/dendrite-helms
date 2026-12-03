# Claude Code

**Claude Code** is Anthropic's AI assistant that works in a terminal. Once it
is connected, it can **read** the open project, **point at** items on the
sheets, and, if you allow it, **change** the project. You ask in plain words:
"Which wires of the Trailer harness are longer than 3 m?", "Put X5 next to
X4 and wire it like X4", "Add the TE 1-1418477-1 from this datasheet". Each
change it makes is listed for you to review, and one Undo takes it back.

Claude Code is a separate program with its own Anthropic account. Dendrite
works without it.

*Cmd* means **Cmd** on a Mac and **Ctrl** on Windows and Linux.

---

## Connecting, once

1. Install Claude Code (see Anthropic's documentation) and sign in.
2. In Dendrite, **Tools → Connect Claude Code…**.
3. Click **Copy Command**, paste it into a terminal and press Enter. That's
   all; Claude Code connects by itself from then on. If Claude Code was
   already running, start it again.

The command contains a **key**: keep it to yourself. Dendrite only answers
programs on this computer that have the key. **New Key…** makes another
(the old command then stops working).

The same window has the switches:

- **Let Claude Code read the open project (on this computer)**: the main
  switch.
- **Let Claude Code change the project (you review and undo each change
  set)**.
- **Let Claude Code add new components to the library**, and under it
  **…and change components that are already there** (off at first, because a
  change to a component reaches every item made from it).

It also shows the **Port** and the **Recent requests**. The status bar shows
**AI access on**, **Claude Code connected** (it read the project in the last
10 minutes), or **AI access: off**.

What Claude Code reads from the project is sent to Anthropic, as with any
work you do in Claude Code.

**Several Dendrite windows:** Claude Code reads the window that was started
first. The others show **AI access: off**.

## Reading and pointing

Claude Code reads the project as it is, including edits you have not saved:
the items and their pins, the nets, the wire list, the harness segments, the
BOM, the manufacturing tables, the design rule check and the library. Reading
changes nothing: it adds no undo step and does not mark the project as
edited.

Ask it to **show** something ("show me the ground wires"), and Dendrite
switches to the sheet, selects the items and zooms to them.

## Changes: change sets

When Claude Code changes the project, everything it does for one request is
one **change set**:

- **All or nothing:** if one change in the set is not allowed, the ones
  before it are taken back too, and Claude Code is told why.
- **One undo step,** named "Claude Code #3: ‹what it did›".
- **It never saves.** Saving stays with you.
- Where Dendrite would ask you ("connect these nets?"), Claude Code asks you
  in the chat first.
- Claude Code also gets the design rule check's new findings, so it can
  fix what it caused.

**What it can change**, among other things:

- names of items, nets, harnesses and sections; wire properties; segment
  lengths; the title block fields
- placing items beside what they connect to, and drawing wires between pins
  (refused when there is no clean path)
- connections across sheets as sheet port pairs; new sheets; moving items to
  another sheet or harness; rearranging and lining up a sheet
- net labels, wiring tables, renumbering wires; deleting items and wires
- mating connectors and placing test contacts
- in the library: new components with their pins, terminal groups, mating
  lists, views from STEP files and drawn symbols, from a datasheet you give
  it. What the datasheet does not say is left empty and listed.

## The Claude Code Changes panel

The **Claude Code Changes** panel (a tab beside History; **Edit → Claude
Code Changes**) lists the change sets, newest on top. Each shows what it
**added** (green), **changed**, **removed** (red), and the rule check's **new
findings** (amber), and whether it is kept or undone.

![The Claude Code Changes panel after one change set](images/ug-claude-changes.png)

- **Undo** takes the newest change set back.
- **Undo Back to Here…** takes back an older one together with everything
  after it, because undo goes back in order.
- Double-click a line to show what it added on the sheet.

Change sets are ordinary undo steps, so **Edit → Undo** and the History
panel work on them too.

---

## Try it

If you use Claude Code, connect it (above), open a copy of the Trailer
Lighting example, and ask Claude Code:

1. "Which wires of harness Trailer are longer than 3 m?" The answer should
   be the six signal wires of 3400 mm. Claude Code words its answers itself,
   so yours may read differently.
2. "Show me the splice." Dendrite shows SP1 on its sheet.
3. "Set segment S4 to 500 mm and rename net PLATE to PLATE_LAMP." The
   Claude Code Changes panel lists both changes as one change set.
4. Click **Undo** in the panel: both changes are taken back together.
