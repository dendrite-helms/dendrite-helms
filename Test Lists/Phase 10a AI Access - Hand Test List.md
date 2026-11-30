# Phase 10a AI Access — Hand Test List

Covers Claude Code reading the project open in Dendrite and pointing at
things on its canvas: the one-time setup (Tools → Connect Claude Code…), the
read tools, `show`, the Off switch, the key, and what happens with no project
or a second Dendrite. Design log sections 149 and 150.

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

The program needs the MCP package: in the project folder run once
`venv/bin/pip install -r requirements.txt` (already done on this computer).
Start Dendrite as usual and open Phase 10/testProject/Phase10aDemo.dhelms
(project "Phase 10a AI Access Demo": the Lead Fitting demo under a new
name). Claude Code is used in a terminal, in any folder.
Nothing here changes the project; close without saving if asked.

===========================================================================
C. CONNECTING (once)
===========================================================================

[x] C1  Look at the status bar, right side.
        Expected: green "AI access on".
        Note: →

[x] C2  Tools → Connect Claude Code…
        Expected: a window (not blocking Dendrite) with the command
        `claude mcp add --transport http --scope user dendrite
        http://127.0.0.1:47321/mcp --header "Authorization: Bearer …"`, the
        tick "Let Claude Code read the open project" on, "On — Claude Code
        connects to http://127.0.0.1:47321/mcp", Recent requests "(none yet)".
        Note: →

[x] C3  Copy Command, paste it into a terminal, Enter.
        Expected: Claude Code says it added the HTTP server "dendrite".
        Then `claude mcp list`: dendrite, http://127.0.0.1:47321/mcp, shown
        as connected (while Dendrite runs).
        Note: → Added HTTP MCP server dendrite with URL: http://127.0.0.1:47321/mcp to user config
                Headers: {
                    "Authorization": "[REDACTED]"
                }
                File modified: ~/.claude.json

[x] C4  Start `claude` in a terminal and type /mcp.
        Expected: dendrite connected, 14 tools (get_project … show).
        Note: →

===========================================================================
Q. CLAUDE CODE READS THE PROJECT
===========================================================================

Ask in Claude Code; it may ask you to allow each tool the first time.

[x] Q1  "What project is open in Dendrite, and which sheets does it have?"
        Expected: "Phase 10a AI Access Demo", its 19 sheets. In Dendrite
        the status bar turns "Claude Code connected"; the Connect window's
        Recent requests lists "… get_project".
        Note: →

[x] Q2  Unsaved edits: in Dendrite rename an item (e.g. X16 → X26) without
        saving, then ask "Is there an X26 in the project?"
        Expected: yes — it reads the open project, not the file. (Undo the
        rename afterwards.)
        Note: →

[x] Q3  "What is A10 made of — which connectors are part of it, and which
        device assembly is it?"
        Expected: PUMP-CTRL with A10-X1 (built-in), A10-X2 (cable end),
        A10-X3 (fitted); device assembly PUMP-KIT.
        Note: →

[x] Q4  "Run the design rule check on the sheet Devices 8c-3 and explain
        the error."
        Expected: the same findings as Sheet → Run Design Rule Check (one
        error DEVICE_PIN_WIRED about A11-X1, warnings).
        Note: →

[x] Q5  "Which wires in Test Harness V02 have no length, and why?"
        Expected: an answer from the Wire List (length source per wire).
        Note: →

[x] Q6  "What does DT04-2P mate with, and which terminals fit it?"
        Expected: DT06-2S; terminal group DT-SZ16-CONTACTS with its
        terminals, seals and cavity plug.
        Note: →

[x] Q7  Select X16 on the canvas, then ask "What have I selected in
        Dendrite?"
        Expected: X16 (from get_view), with what it is if Claude Code reads
        on.
        Note: →

[x] Q8  After Q1–Q7: look at Dendrite's title bar and Edit → Undo.
        Expected: no "— Edited" from the reading, no new undo steps.
        Note: →

===========================================================================
S. SHOW
===========================================================================

[x] S1  On another sheet, ask "Show me X16 in Dendrite."
        Expected: Dendrite switches to Devices 8c-3, X16 is selected and
        zoomed to; status bar "Shown for Claude Code: X16."
        Note: → When asked to be opened on the harness sheet, it says
        the comman always opens item's main sheet and has no other option.

[x] S2  "Show the net CAN_H." (it is on HV_01 and Mating 8c-2)
        Expected: its wires selected on one of those sheets; Claude Code is
        told the other sheet.
        Note: →

[x] S3  Start drawing a wire (first click placed, not finished), then ask
        Claude Code to show A11.
        Expected: refused — "The user is busy on the canvas …"; nothing
        moves. Finish or cancel the wire, ask again: it works.
        Note: →

--- Added after S1's note (design log §151) ---

[ ] S4  On a logical sheet, ask "Show me X2 on its harness sheet."
        Expected: Dendrite switches to Engine Harness and selects X2's
        connector there, zoomed to it; Claude Code is told X2 is also on
        Power & Signals.
        Note: →

[ ] S5  Stay on Engine Harness and ask "Show me X3." (no sheet named)
        Expected: it stays on Engine Harness and selects X3 there — the
        sheet you are on wins when the item is drawn on it.
        Note: →

[ ] S6  Ask "Show me wire WH003 on its harness sheet."
        Expected: the segments it runs through are selected on Engine
        Harness.
        Note: →

[ ] S7  Ask "Show me X2 on the sheet Power & Signals."
        Expected: that sheet, X2 selected.
        Note: →

===========================================================================
W. OPEN PROJECT IN NEW WINDOW (design log §151)
===========================================================================

[ ] W1  With the demo open: File → Open Project in New Window…
        (Ctrl+Shift+O), choose another project, e.g.
        Phase 9/testProject/Phase9UndoDemo.dhelms.
        Expected: a second Dendrite window opens with that project, set off
        a little from the first; the first keeps its project. (On macOS the
        Dock shows a second Python icon: each window is a program of its
        own.)
        Note: →

[ ] W2  In each window, make a small edit and Undo it.
        Expected: each window has its own Undo and its own "— Edited";
        nothing in one changes the other.
        Note: →

[ ] W3  File → Open Project in New Window… and choose the project that is
        open in this window.
        Expected: "… is open in this window already."; no new window.
        Note: →

===========================================================================
N. NO PROJECT, NO DENDRITE
===========================================================================

[x] N1  File → Close Project, then ask "What project is open?"
        Expected: "No project is open in Dendrite."
        Note: →

[x] N2  Quit Dendrite, then ask again.
        Expected: Claude Code cannot reach the dendrite server (it says
        so; `claude mcp list` shows it failed). Nothing else breaks.
        Note: →

===========================================================================
O. OFF SWITCH, KEY, PORT
===========================================================================

[x] O1  Connect window: untick "Let Claude Code read …".
        Expected: "Off — Claude Code cannot read projects."; the status bar
        label goes; Claude Code cannot connect. Quit and restart Dendrite:
        still off. Tick it again: works again.
        Note: → I need to run /mcp to recconect, is that how it was intended to work? It sys:
                Dendrite is running again: its server is listening on port 47321. This session 
                is still disconnected from it, though, and won't reconnect by itself. 

[x] O2  New Key… → Yes.
        Expected: the command shows a new key; Claude Code's next request is
        refused (wrong key). `claude mcp remove dendrite`, paste the new
        command: works again.
        Note: →

[ ] O3  Start a second Dendrite while the first runs: File → Open Project
        in New Window… (W1).
        Expected: the second's status bar "AI access: off" (tooltip: port
        47321 in use); Claude Code keeps reading the first. In the second,
        the Connect window says to choose another port.
        Note: → I can't start another project because the first one is started in a venv.
