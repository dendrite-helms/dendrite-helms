# Phase 10d AI Library — Hand Test List

Covers Claude Code adding to the project's library from datasheets:
components with their pins, terminal groups, Mates with, the datasheet link,
what the datasheet leaves out, and the two switches — adding new components,
and changing ones that are already there. Design log section 155.

---------------------------------------------------------------------------
HOW TO MARK
---------------------------------------------------------------------------

    [x]  works as described
    [!]  does NOT work, or behaves differently — please add a note
    [-]  skipped / not tested
    [ ]  not done yet

Write what you noticed after "Note: →". Mention the test ID when reporting.

---------------------------------------------------------------------------
BEFORE YOU START
---------------------------------------------------------------------------

Open Phase 10/testProject/Phase10dDemo.dhelms (project "Phase 10d AI Library
Demo": the same project as the other Phase 10 demos, under its own name).
Phase 10/testProject/TST-datasheet.md is a made-up datasheet for the test
(two connectors, no contact information). For L4 have a real datasheet PDF
of a connector or terminal you use at hand. Claude Code is connected as in
the 10a list; allow "edit" and reading files when it asks. Close without
saving at the end.

===========================================================================
S. SWITCHES
===========================================================================

[ ] S1  Tools → Connect Claude Code…
        Expected: under "Let Claude Code change the project" two more ticks:
        "Let Claude Code add new components to the library" (on) and,
        indented, "…and change components that are already there" (off).
        Untick "add": the indented one greys out. Tick "add" again.
        Note: →

===========================================================================
L. FROM A DATASHEET
===========================================================================

[ ] L1  Ask: "Read Phase 10/testProject/TST-datasheet.md (full path) and add
        the connectors it describes to the Dendrite library."
        Expected: one change set: "New connector TST-4P, 4 pins, Testco —
        not in the datasheet: terminal group …", the same for TST-4S, and
        "Mates with: TST-4P ↔ TST-4S". Claude Code does not invent contacts
        or seals.
        Note: →

[ ] L2  Database Editor (View → Open Database Editor, Ctrl+D): TST-4P.
        Expected: 4 pins, male; Mates with TST-4S; "Datasheet:" with a link
        — clicking it opens the file.
        Note: →

[ ] L3  Undo the change set (panel or Edit → Undo).
        Expected: TST-4P and TST-4S are gone from the Database Editor.
        Redo: back.
        Note: →

[ ] L4  With a real datasheet: "Read <your PDF> and add <the part> to the
        Dendrite library."
        Expected: the component with the values the PDF gives (compare a
        few); anything the PDF does not give is listed as "not in the
        datasheet", not made up; the datasheet link is the PDF's path.
        Note: →

[ ] L5  Now (L1's connectors are there): "Make a terminal group TST-4 for
        TST-4P and TST-4S with TERM-DT-SZ16-0.5to1.0mm² for 0.5–1.0 mm²."
        Expected: refused — TST-4P exists already (it was added in an
        earlier change set) and changing existing components is switched
        off. That is the rule: only what the same change set makes counts
        as new.
        Note: →

[ ] L6  Undo L1's change set. Ask in one go: "Read the TST datasheet, add
        its connectors, and give both a terminal group TST-4 with
        TERM-DT-SZ16-0.5to1.0mm² for 0.5–1.0 mm²."
        Expected: one change set: both connectors, Mates with, "New
        terminal group TST-4 …" and the group on all pins of both (their
        page in the Database Editor shows it) — allowed with the default
        switches, because all of it is new.
        Note: →

===========================================================================
C. EXISTING COMPONENTS
===========================================================================

[ ] C1  "Change the description of DT04-2P to '2-way DT receptacle'."
        Expected: refused — DT04-2P exists already and changing existing
        components is switched off; Claude Code tells you what it wanted to
        change.
        Note: →

[ ] C2  Tick "…and change components that are already there", ask again.
        Expected: done; the panel line ends "— used by 12 items (W20-X1,
        X10, …)".
        Note: →

[ ] C3  "Delete DT04-2P from the library."
        Expected: refused — 12 items are made from it.
        Note: →

[ ] C4  "Add DT04-2P to the library."
        Expected: refused — it exists already (change it instead).
        Note: →

[ ] C5  Untick "add new components", ask for any new component.
        Expected: refused — adding to the library is switched off; reading
        (search_library, get_component) still works. Tick it again.
        Note: →

===========================================================================
D. THE DATABASE EDITOR ITSELF
===========================================================================

[ ] D1  Edit a component: the General tab has a "Datasheet:" field. Type a
        file path or web address, Save.
        Expected: its page shows the link; clicking opens it.
        Note: →

[ ] D2  Right-click a component that is placed (e.g. DT04-2P) → Delete….
        Expected: "… cannot be deleted: 12 items are made from it (…) —
        delete or change those first." (Before 10d this was not checked.)
        Note: →
