# Phase 11s — The Guide (Part 1) - Hand Test List

Built on 2026-12-02 (design log §186, part 1). Covered here:
- the Help menu
- the guide window: contents, links, search, Back / Forward
- Getting Started (the trailer lighting tutorial) followed by hand
- Open Example Project
- Report a Problem

Part 2 (the User Guide chapters) and part 3 (F1 opening the guide where you
are) were added later, as sections at the end.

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

Install the new app (dist/Dendrite-HELMS-0.1.0.dmg, Replace). No demo file is
needed: the guide brings its own example. Section T takes about half an hour.

===========================================================================
M. THE HELP MENU AND THE GUIDE WINDOW
===========================================================================

[ ] M1  Open the Help menu.
        Expected: Getting Started, User Guide, Help Here (F1), Keyboard
        Shortcuts, Glossary, then Open Example Project ▸, then Report a Problem…, Source Code on
        GitHub. On the Mac, About Dendrite HELMS sits in the app menu.
        Note: →

[ ] M2  Help → User Guide.
        Expected: the guide window opens at the User Guide page, with the
        contents on the left (Start, Getting Started, User Guide and its
        chapters, Keyboard Shortcuts, Glossary). (Changed with part 3: F1 now
        opens the page for where you are — section F.)
        Note: →

[ ] M3  Click through the contents, and a link inside a page (for example
        "Glossary" on the start page). Then use ◀ Back and Forward ▶.
        Expected: pages open in the window; Back and Forward retrace them.
        Note: →

[ ] M4  Type "splice" in "Search the guide…".
        Expected: a list of places (page › heading, and the line). Clicking one
        opens that page at the word. Typing nonsense shows "Nothing found.";
        clearing the box brings the contents back.
        Note: →

[ ] M5  Look at Getting Started's pictures and the Glossary.
        Expected: four pictures (library, logical sheet, harness sheet, BOM)
        show what the program shows. The glossary reads well, with no "§"
        references and nothing marked as planned.
        Note: →

===========================================================================
T. GETTING STARTED, BY HAND
===========================================================================

[ ] T1  Follow Getting Started from step 1 to step 10, in a new project.
        Expected: every menu, button and window it names is where it says, and
        the result looks like its pictures. Note any step that was unclear,
        wrong or missing — with the step number.
        Note: →

[ ] T2  In step 9, after the lengths: check one wire's length (Wire List tab
        of the Project Navigator).
        Expected: X1 → X2 is 3400 mm (2500 + 900), as the guide says.
        Note: →

===========================================================================
E. EXAMPLES AND REPORTS
===========================================================================

[ ] E1  Help → Open Example Project → Trailer Lighting (tutorial).
        Expected: a save box (starting in Documents) for the copy; after Save
        the copy opens with the sheets "Trailer lighting" and "Trailer
        harness"; the status bar says the example itself stays as it is.
        Note: →

[ ] E2  Change something in the copy and save it; open the example again.
        Expected: the example comes as it was, without your change.
        Note: →

[ ] E3  Help → Open Example Project → Full demo (everything).
        Expected: a copy of the large demo opens.
        Note: →

[ ] E4  Help → Report a Problem….
        Expected: GitHub's problem report opens in your browser, with "macOS",
        your macOS version and "Dendrite HELMS 0.1.0" already filled in.
        Note: →

===========================================================================
U. USER GUIDE, CHAPTER 1: PROJECTS AND SHEETS (added 2026-12-03)
===========================================================================

[ ] U1  Help → User Guide (F1), then "User Guide" in the contents.
        Expected: the User Guide page lists chapter 1, Projects and Sheets;
        the contents show "1. Projects and Sheets" indented under User Guide.
        Note: →

[ ] U2  Read chapter 1 from top to bottom.
        Expected: it reads clearly, and it matches the program. Note anything
        missing, wrong or unclear, with the heading it is under. Is the
        length right, or should it be shorter?
        Note: →

[ ] U3  Look at its three pictures (main window, New Sheet, split view).
        Expected: they show what the program shows, without anybody's name.
        Note: →

[ ] U4  Do "Try it" at the end of the chapter.
        Expected: every step works as written (the folder, Left | Right,
        Cmd+click X2 found on the harness sheet, Checked by kept after
        saving and opening again).
        Note: →

[ ] U5  Getting Started, step 2: import the starter library in a new project
        and open the Device Tree.
        Expected: Engine Harness, Body Harness and Dashboard Harness are
        there, as the step now says. Should the starter library bring them at
        all? Note your answer.
        (Answered in the chat 2026-12-03: keep them.)
        Note: →

===========================================================================
B. USER GUIDE, CHAPTER 2: THE LIBRARY (added 2026-12-03)
===========================================================================

[ ] B1  Read chapter 2, The Library, from top to bottom.
        Expected: it reads clearly and matches the program. Note anything
        missing, wrong or unclear, with the heading it is under. Is the
        component types table right for how you work?
        Note: →

[ ] B2  Look at its pictures (the Database Editor, the terminal group, the
        pin table).
        Expected: they show what the program shows.
        Note: →

[ ] B3  Do "Try it" at the end of the chapter, in a copy of the Trailer
        Lighting example.
        Expected: after step 3, the BOM lists 8 × TERM-DT-SIZE16, and the
        orange "wire ends without a terminal" line lists only the wire ends
        on X1 and X4.
        Note: →

===========================================================================
W. USER GUIDE, CHAPTER 3: DRAWING AND WIRING (added 2026-12-03)
===========================================================================

[ ] W1  Read chapter 3, Drawing and Wiring, from top to bottom.
        Expected: it reads clearly and matches how the program behaves when
        you draw. Note anything missing, wrong or unclear, with its heading.
        Note: →

[ ] W2  Look at its pictures (the Place window, Wire Properties).
        Expected: they show what the program shows.
        Note: →

[ ] W3  Do "Try it" at the end of the chapter, in a copy of the Trailer
        Lighting example.
        Expected: every step works as written; after Split Wire Here the
        Device Tree shows the second wire with a new wire ID; Undo joins
        them again; clicking the History row below the markup removes it.
        Note: →

===========================================================================
N. USER GUIDE, CHAPTER 4: NETS AND LABELS (added 2026-12-03)
===========================================================================

[ ] N1  Read chapter 4, Nets and Labels, from top to bottom.
        Expected: it reads clearly and matches the program. Note anything
        missing, wrong or unclear, with its heading.
        Note: →

[ ] N2  Look at its picture (the Nets tab).
        Expected: it shows what the program shows.
        Note: →

[ ] N3  Do "Try it" at the end of the chapter, in a copy of the Trailer
        Lighting example.
        Expected: IND_L becomes IND_LEFT on every label and in the Nets tab;
        renaming to GND asks, and No changes nothing; after moving X3 to
        "Rear lamps" its wires continue through sheet ports, Go to Matching
        Port jumps back, and the Wire List still has 11 wires with the same
        lengths.
        Note: →

===========================================================================
H. USER GUIDE, CHAPTER 5: HARNESS SHEETS (added 2026-12-03)
===========================================================================

[ ] H1  Read chapter 5, Harness Sheets, from top to bottom.
        Expected: it reads clearly and matches how you build a harness
        sheet. Note anything missing, wrong or unclear, with its heading.
        Note: →

[ ] H2  Look at its pictures (the harness sheet, the Segments tab).
        Expected: they show what the program shows.
        Note: →

[ ] H3  Do "Try it" at the end of the chapter, in a copy of the Trailer
        Lighting example.
        Expected: X1 → X4 becomes 3000 mm; the conduit is drawn along S1 and
        listed in the BOM under Accessories; the wiring table on X2 shows
        only the columns you kept; S2 without a length turns dashed amber
        and Undo brings it back.
        Note: →

===========================================================================
O. USER GUIDE, CHAPTER 6: OUTPUTS (added 2026-12-03)
===========================================================================

[ ] O1  Read chapter 6, Outputs, from top to bottom.
        Expected: it reads clearly and matches the program. Note anything
        missing, wrong or unclear, with its heading.
        Note: →

[ ] O2  Look at its pictures (the BOM, the Export PDF window).
        Expected: they show what the program shows.
        Note: →

[ ] O3  Do "Try it" at the end of the chapter, in a copy of the Trailer
        Lighting example.
        Expected: with 20 mm wire end allowance, each wire in the BOM is
        40 mm longer while the Wire List stays the same; the Excel files are
        in the Exports folder next to the project; File → Export Publication
        → Customer copy makes the same package PDF again.
        Note: →

===========================================================================
R. USER GUIDE, CHAPTER 7: REVISIONS (added 2026-12-03)
===========================================================================

[ ] R1  Read chapter 7, Revisions, from top to bottom.
        Expected: it reads clearly and matches how you release drawings.
        Note anything missing, wrong or unclear, with its heading.
        Note: →

[ ] R2  Look at its picture (the Release Revision window).
        Expected: it shows what the program shows.
        Note: →

[ ] R3  Do "Try it" at the end of the chapter, in a copy of the Trailer
        Lighting example.
        Expected: both sheets show A after the release; moving X4 shows
        "A ●" (and Undo clears it); the project version offers only the
        logical sheet, as B; Project History shows V1 with the logical sheet
        released at B and the harness sheet unchanged at A; Open Folder
        shows the package and the file set.
        Note: →

===========================================================================
C. USER GUIDE, CHAPTER 8: CLAUDE CODE (added 2026-12-03)
===========================================================================

[ ] C1  Read chapter 8, Claude Code, from top to bottom.
        Expected: it reads clearly and matches the Connect Claude Code
        window and the Claude Code Changes panel. Note anything missing,
        wrong or unclear, with its heading.
        Note: →

[ ] C2  Look at its picture (the Claude Code Changes panel).
        Expected: it shows what the program shows.
        Note: →

[ ] C3  If you use Claude Code: do "Try it" at the end of the chapter, in a
        copy of the Trailer Lighting example.
        Expected: Claude Code names the six 3400 mm signal wires; "show me
        the splice" shows SP1; the two changes are one change set in the
        panel, and Undo takes both back.
        Note: →

===========================================================================
P. USER GUIDE, CHAPTER 9: PREFERENCES (added 2026-12-03)
===========================================================================

[ ] P1  Read chapter 9, Preferences, from top to bottom.
        Expected: it reads clearly and matches the program. Note anything
        missing, wrong or unclear, with its heading.
        Note: →

[ ] P2  Look at its picture (Customize Tool Strip).
        Expected: it shows what the program shows.
        Note: →

[ ] P3  Do "Try it" at the end of the chapter, in a copy of the Trailer
        Lighting example.
        Expected: a new sheet's Drawn by shows your name; Classic and
        Refined switch the look; Wire Colours draws the signal wires red and
        the grounds black; Reset to Standard brings the tool strip back.
        Note: →

[ ] P4  The whole User Guide: open Help → User Guide (F1) → User Guide.
        Expected: nine chapters in the contents and on the User Guide page;
        searching for a word (e.g. "terminal group") finds it in several
        chapters.
        Note: →

===========================================================================
F. F1 OPENS THE GUIDE WHERE YOU ARE (part 3, added 2026-12-03)
===========================================================================

Use a copy of the Trailer Lighting example. On a Mac keyboard, F1 may need
the fn key; Cmd+? (Cmd+Shift+/) does the same.

[ ] F1  Open the Help menu.
        Expected: Getting Started, User Guide, Help Here (with F1), Keyboard
        Shortcuts, Glossary … User Guide opens the page with the nine
        chapters.
        Note: →

[ ] F2  On "Trailer lighting", no tool on: press F1. Then press W (Wire
        tool) and press F1 again.
        Expected: first Drawing and Wiring at its top; then the same chapter
        at "Drawing wires".
        Note: →

[ ] F3  On "Trailer harness", press S (Segment tool), then F1. Esc, press
        A (Accessory: choose one, or cancel the list), F1.
        Expected: Harness Sheets at "Segments and breakout points", then at
        "Accessories".
        Note: →

[ ] F4  Open the Database Editor, click its Terminal Groups tab, press F1.
        Then the Project Navigator's BOM tab, F1.
        Expected: The Library at "Terminal groups: terminals chosen for you";
        Outputs at "The BOM".
        Note: →

[ ] F5  Press Cmd+? instead of F1 in one of the places above.
        Expected: the same as F1.
        Note: →

[ ] F6  Open Sheet → Release Revision… and press F1 while it is open.
        Expected: nothing happens (as decided); after closing it, F1 works.
        Note: →

[ ] F7  Close the project (File → Close Project) and press F1.
        Expected: Getting Started.
        Note: →

---------------------------------------------------------------------------
GENERAL REMARKS
---------------------------------------------------------------------------

Note: →
