# Phase 11f — The Mac App (.dmg) — Hand Test List

Dendrite HELMS installed as an ordinary Mac program from a disk image: in
Applications and the Dock, and opening a `.dhelms` file with a double-click
in Finder. The program itself is the same as `python app/main.py`; this list
checks what is different when it is installed (design log §168). Not covered:
installing on another Mac, Windows.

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

- The disk image: `dist/Dendrite-HELMS-0.1.0.dmg` in the program folder.
- Two new demo projects in `Phase 11/testProject/`: **Phase11fDemo.dhelms**
  (project name "Mac App Demo") and **Phase11fDemo2.dhelms** ("Mac App Demo 2").
  Both are copies of the 11e-2 demo: DT04-4P with views and a 3D model, the
  relay and fuse symbols on the sheet "Symbols 11e".
- **Bring a STEP file of your own** (a connector of your real project) that
  you have **not** imported into Dendrite before — Dendrite remembers STEP
  files it has read, and a remembered one would not test the installed app.
- Quit any Dendrite started from the terminal first.

===========================================================================
I. INSTALLING AND STARTING
===========================================================================

[ ] I1  Double-click Dendrite-HELMS-0.1.0.dmg in Finder.
        Expected: a window with "Dendrite HELMS" (the icon: a branching
        harness with orange connectors on dark blue) and an "Applications"
        folder shortcut. Drag Dendrite HELMS onto Applications.
        Note: →

[ ] I2  Eject the disk image. Start Dendrite HELMS from Applications (or
        Launchpad / Spotlight).
        Expected: it starts with no warning from macOS; the icon is in the
        Dock; the start window shows your recent projects (the same list as
        the terminal version).
        Note: →

[ ] I3  Right-click the Dock icon → Options → Keep in Dock. Quit, start it
        from the Dock.
        Expected: it starts again. How long does it take to start, compared
        with `python app/main.py`?
        Note: →

===========================================================================
F. OPENING FROM FINDER
===========================================================================

[ ] F1  Quit Dendrite. In Finder, double-click Phase11fDemo.dhelms.
        Expected: Dendrite starts and opens "Mac App Demo" straight away —
        no start window.
        Note: →

[ ] F2  Close the project (File → Close Project), File → Start Window… so
        the start window is open. Double-click Phase11fDemo.dhelms in Finder.
        Expected: the start window closes and "Mac App Demo" opens.
        Note: →

[ ] F3  With "Mac App Demo" open, double-click Phase11fDemo2.dhelms in Finder.
        Expected: a second Dendrite window opens with "Mac App Demo 2";
        the first window still has "Mac App Demo".
        Note: →

[ ] F4  Bring the "Mac App Demo 2" window to the front, then double-click
        Phase11fDemo.dhelms in Finder again.
        Question: what happens — does the window that has Mac App Demo come
        to the front, or does a third window open? (With two Dendrites
        running, macOS chooses which one gets the file. Note what you see
        and whether it is a nuisance.)
        Note: →

[ ] F5  In Finder, select Phase11fDemo.dhelms and press Cmd+I (Get Info).
        Expected: "Kind: Dendrite HELMS Project", "Open with: Dendrite HELMS".
        Does the file show the Dendrite icon? (Finder can take a minute,
        or a log out, to show new icons.)
        Note: →

===========================================================================
W. WORKING IN THE INSTALLED APP
===========================================================================

[ ] W1  In "Mac App Demo": File → Open Project in New Window…, choose
        Phase11fDemo2.dhelms.
        Expected: a second window with "Mac App Demo 2", as from the terminal.
        Note: →

[ ] W2  Data → Database Editor (Cmd+D), select DT04-4P. The 3D Model panel
        (right, under Properties) shows the connector; drag to turn it.
        Expected: the model is drawn and turns.
        Note: →

[ ] W3  Select a connector without views (e.g. DT06-4S), Views tab →
        Import from STEP…, choose **your own STEP file** (see Before you start).
        Expected: a progress bar ("Reading the model", "Drawing view 1 of 6" …),
        then the views to choose from — as in the terminal version.
        Note: →

[ ] W4  File → Export PDF… for the sheet "Symbols 11e", open the PDF.
        Expected: the sheet with its frame, title block and texts; the
        letters look as in a PDF from the terminal version.
        Note: →

[ ] W5  File → Export Reports…, export the BOM, open it in Excel / Numbers.
        Expected: the workbook opens with its sheets filled.
        Note: →

[ ] W6  In the Database Editor: Library → Export Library….
        Expected: the save box starts in your Documents folder (not inside
        the app).
        Note: →

[ ] W7  Make a change, File → Save, quit, start again from the Dock and open
        the project from the start window's recent list.
        Expected: the change is there.
        Note: →

[ ] W8  (If you use Claude Code with Dendrite) Tools → Connect Claude Code…
        Expected: as from the terminal; Claude Code can read the open project.
        Note: →

[ ] W9  (Added 2026-11-18, after the fix.) Tools → Connect Claude Code….
        Click on the small box itself (not its words) in front of
        "…and change components that are already there", twice.
        Expected: the tick appears and goes again; the box is drawn indented
        under "Let Claude Code add new components to the library".
        Note: →

===========================================================================
R. REAL WORK
===========================================================================

[ ] R1  Use the installed app for your project for a while. Anything that
        works from the terminal but not in the installed app, or is slower?
        Note: →

---------------------------------------------------------------------------
GENERAL REMARKS
---------------------------------------------------------------------------

After updating the code, the app has to be built and installed again
(`scripts/build_mac_app.sh`) — see the README, "macOS: as an installed app".

Note: →
