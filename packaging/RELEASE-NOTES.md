## What's new in 0.1.2

**A crosshair that follows the mouse pointer**, to see whether items line up: press
**C**, or use **View → Crosshair** or its button on the tool strip. Two thin lines run
across the whole sheet window, in steps of the snap grid, on logical and harness sheets.
**View → Crosshair Look** sets their colour and thickness. They are never printed or
exported.

**Fixed**

- **Split Wire Here** now works wherever you right-click a wire. Before, it often did
  nothing unless the click was exactly on the wire's centre line.
- While you type a **text markup**, the letters F and G and the space now go into the
  text, instead of fitting the page, switching the grid or moving the sheet.
- The **markup tools**, once removed from the tool strip, stay away.

The guide (**Help**, or **F1**) covers the changes. Project files are the same as in
0.1.1. The changes in this version were tried by hand on a Mac.

## Downloads

| File | What it is |
|---|---|
| `Dendrite-HELMS-<version>-macos-arm64.dmg` | **The Mac app, built by the maintainer** (Apple Silicon Macs). Added by hand. |
| `…-macos-arm64-AUTOMATIC-BUILD.dmg` | The Mac app, built automatically by GitHub |
| `…-windows-x64-AUTOMATIC-BUILD.zip` | Windows: unpack, then start `Dendrite HELMS.exe` |
| `…-linux-x64-AUTOMATIC-BUILD.tar.gz` | Linux: unpack, then start `Dendrite HELMS` (needs `libxcb-cursor0 libegl1 libgl1`) |

> **⚠ Automatic builds are not tested by hand.** Files marked `AUTOMATIC-BUILD` were
> built by GitHub from the source code when this version was tagged. Nobody has installed
> or tried them; they may not start, or parts may not work on your system. Windows and
> Linux are not tested regularly yet. The programs are not signed: Windows SmartScreen
> warns on first start ("More info" → "Run anyway"), macOS asks once (System Settings →
> Privacy & Security → "Open Anyway"). Please report what happens, working or not, under
> **Issues**: your system, what you did, what you saw.

Installing from the source code (all systems) is described in the README.

Dendrite HELMS is free software under the GNU Affero General Public License v3 or later,
**without any warranty**.
