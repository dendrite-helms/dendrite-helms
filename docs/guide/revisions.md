# Revisions

Every sheet has its own **revision**: A, B, C …. A revision is given only when
you **release** the sheet, and saving never releases. Between releases,
Dendrite keeps track of whether a released sheet still matches what was
released. When the whole project is delivered together, a **project
version** (V1, V2 …) releases every sheet that needs it and writes the
delivery files.

*Cmd* means **Cmd** on a Mac and **Ctrl** on Windows and Linux.

---

## Draft, released, changed

| State | What it means | What you see |
|---|---|---|
| **Draft** | Never released | "–" in the title block's Rev. box |
| **Released** | Matches its last release | "B" |
| **Changed** | Released, but no longer matches what was released | "B ●" in the title block and beside the sheet in the Sheets panel |

**Changed** follows what the sheet shows, whatever caused it: a move on the
sheet, a wire type changed on another sheet, an item renamed in the Device
Tree, a library change. Hover over the sheet in the Sheets panel to see what
changed. Putting things back, by Undo or by hand, clears the dot again.

**What counts as a change** is set in **Sheet → Revision Settings… → What
Counts as a Change**. The drawing always counts. By default, wires, item
names, the library, the sheet's own fields, zone references and text sizes
count too. The project's title block fields and the number of sheets do not.

## Releasing sheets

**Sheet → Release Revision…** (Cmd+Shift+R):

![The Release Revision window: both sheets of the example ticked, released as A](images/ug-release.png)

1. **Tick the sheets** to release. The window offers the drafts and the
   changed sheets.
2. **Released as** proposes each sheet's next revision. You can overtype it,
   but a sheet uses each revision only once.
3. **Change:** what changed, in a few words. It goes into the revision table
   of every ticked sheet; overtype the **Change** cell of one sheet to give it
   a text of its own. Click a sheet to see what changed since its last
   release.
4. **Released by:** your name, from **Preferences…**.
5. **Write a PDF of each released sheet** puts a PDF of each sheet, as
   released, into **Exports/Released** next to the project when you save.
6. Click **Release**.

The release goes into the title block's **revision table**, which shows the
last three releases. **Sheet → Revision History…** lists all of them, with the
date, the change, who released it and the stage.

**A release is written when you save.** Like every change, a release lives in
the working copy until **File → Save**. Closing without saving discards it,
and Undo takes it back.

## Revision numbering

**Sheet → Revision Settings… → Numbering** decides how revisions are counted:

- **The default:** A, B, C … without I, O, Q, S, X and Z, then AA, AB ….
- **Stages:** for example Prototype, then Series, each with its own
  numbering. A stage numbers its revisions either by **A pattern** or by **A
  list typed by hand**.
- **Patterns** are text with counters: `{L}` (A, B …), `{LL}` (AA, AB …), `{N}`
  (1, 2 …), `{NN}` (01, 02 …), `{NNN}` (001 …). `P{N}` gives P1, P2 …. **The
  first 25** shows what the pattern makes.
- **Two counters**, such as `{L}.{N}`, give a choice at release (**Step:**): a
  minor change (A.1 → A.2) or a major change (A.2 → B.1).
- **Use this numbering for new projects on this computer** makes it the
  default for projects you create from now on. **Back to the Default (A, B, C
  …)** undoes your numbering.

## Locking released sheets

**Sheet → Revision Settings… → Locking → Lock released sheets** (off by
default): a released sheet can then not be changed until you choose **Sheet →
Start Next Revision** (or right-click the sheet). The sheet keeps its
revision until it is released again. While locked, a sheet shows a lock in
the Sheets panel, and the status bar says why a change is refused.

Without locking, a released sheet can always be changed. It then shows "B ●"
until it is released again.

## Project versions

A **project version** (V1, V2 …) is the project as a whole at one moment,
for example what goes to the customer or the harness maker.

**Project → Release Project Version…**:

- Every draft and every changed sheet is released with its next revision.
  Unchanged sheets keep theirs.
- **Description** and **Released by**, as for a sheet.
- **Written for this version:** the **drawing package** (every sheet, with
  cover, sheet index, the BOM of each harness and Infrastructure), and **a
  file set for each harness** (see
  [Outputs](outputs.md#harness-file-sets)).
- Click **Release Version**.

When you save, the files go into a folder of their own: **Exports/Released/V1
– ‹date›**. The package's cover and sheet index name the version; the sheets'
title blocks do not.

**Project → Project History…** lists the versions. Choose one to see its
**baseline**: every sheet with its revision at that version, and whether it
was **released** with this version or **unchanged**. **Open Folder** shows
its files.

Versions are numbered by their own pattern, `V{N}` unless changed in
**Sheet → Revision Settings… → Release Outputs**.

---

## Try it

In a copy of the Trailer Lighting example:

1. **Sheet → Release Revision…**: tick both sheets, type the **Change** "First
   issue", and click **Release**. Both title blocks now show revision A.
   **File → Save**.
2. On the logical sheet, move **X4** a little. The title block shows "A ●",
   and so does the sheet in the Sheets panel. Hover over it to see what
   changed.
3. **Edit → Undo**: the dot goes away.
4. Move X4 again, then **Project → Release Project Version…**. It offers only
   the logical sheet, as B. Leave **The drawing package** ticked, type the
   **Description** "To customer", and click **Release Version**. Save.
5. **Project → Project History…**: V1 lists the logical sheet as released at
   B and the harness sheet as unchanged at A. **Open Folder** shows the
   package and the file set.
