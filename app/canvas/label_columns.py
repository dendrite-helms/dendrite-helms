# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — net labels lined up in columns (refined style).

Labels that sit at the same place across a stack of parallel wires form a
column, and the wire info (W002 · 1.0mm²-RD) of every label in it starts at
one position: just after the longest net name in the column. Each label
still shows only its own info, and a label on its own is unchanged.

A column is:
  horizontal labels — the same x, on wires stacked one above the other;
  vertical labels   — the same y (rotated, reading upwards), on wires side
                      by side;
with the same text size, at most MAX_GAP label heights apart from the next
one in the stack. Labels land on their wire exactly where they are dropped,
so they share an x / y only when lined up on purpose (Align Labels, or the
grid along a vertical wire): the gap can be generous, and wires drawn far
apart (typical for vertical runs) still form a column. Re-worked out after
anything that changes labels (moves, renames, wire info, rotation, text
size, style).
"""

from __future__ import annotations

from app.utils import theme

POS_TOL_MM = 0.01          # "the same x / y"
MAX_GAP = 10.0             # in label heights (at the label's scale): ~32 mm at 100 %
_LABEL_HEIGHT_MM = 3.2     # one line of refined label text, at scale 1
_INFO_GAP_MM = 1.2         # name → info (as in NetLabelItem)


def columns(labels: list) -> list[list]:
    """Groups of two or more labels that form a column (each sorted along the stack)."""
    groups: dict[tuple, list] = {}
    for it in labels:
        if not it.wire_info_text():
            continue                         # nothing to line up
        k = round(it.scale(), 4)
        if it.is_vertical:
            key = ("v", round(it.pos().y() / POS_TOL_MM), k)
        else:
            key = ("h", round(it.pos().x() / POS_TOL_MM), k)
        groups.setdefault(key, []).append(it)
    out: list[list] = []
    for key, members in groups.items():
        vertical = key[0] == "v"
        members.sort(key=lambda it: it.pos().x() if vertical else it.pos().y())
        limit = MAX_GAP * _LABEL_HEIGHT_MM * key[2]
        run = [members[0]]
        for it in members[1:]:
            prev = run[-1]
            gap = (it.pos().x() - prev.pos().x()) if vertical else (it.pos().y() - prev.pos().y())
            if gap <= limit:
                run.append(it)
            else:
                if len(run) > 1:
                    out.append(run)
                run = [it]
        if len(run) > 1:
            out.append(run)
    return out


def relayout(scene) -> None:
    """Line up the wire info of every column of labels on the sheet."""
    from app.canvas.items.net_label_item import NetLabelItem
    labels = [it for it in scene.items() if isinstance(it, NetLabelItem)]
    if not theme.refined():
        for it in labels:
            it.set_info_column(None)
        return
    in_column: set[int] = set()
    for run in columns(labels):
        x = max(it.name_end() for it in run) + _INFO_GAP_MM
        for it in run:
            it.set_info_column(x)
            in_column.add(id(it))
    for it in labels:
        if id(it) not in in_column:
            it.set_info_column(None)
