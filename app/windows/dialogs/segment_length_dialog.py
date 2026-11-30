# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — Segment Length dialog (harness sheets).

Type a segment's length (empty = not set). On a 1:1 sheet the drawing can
follow the new length: the engineer chooses which end moves. Everything on
that end's side of the harness moves with it, so adjusting the last segment
of a branch pushes the branch's connector out instead of shifting the rest
of the harness. The default is the end with fewer nodes beyond it.
"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QButtonGroup, QDialog, QDialogButtonBox, QFormLayout, QGroupBox, QLabel,
    QLineEdit, QRadioButton, QVBoxLayout, QWidget,
)

from app.database import harness_queries as hq
from app.models.harness import HarnessNodeData, HarnessSegmentData
from app.utils.constants import APP_NAME

KEEP_DRAWING = None   # move_end value: leave the drawing as it is


class SegmentLengthDialog(QDialog):
    def __init__(self, seg: HarnessSegmentData, nodes: dict[int, HarnessNodeData],
                 true_scale: bool, parent: QWidget | None = None, note: str = "") -> None:
        super().__init__(parent)
        self.setWindowTitle(f"{APP_NAME} — Segment Length")
        self.setModal(True)
        self.setMinimumWidth(380)
        self._seg = seg
        self.length_mm: float | None = seg.length_mm
        self.move_end: str | None = KEEP_DRAWING

        a, b = nodes[seg.from_node_id], nodes[seg.to_node_id]
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self._length = QLineEdit(f"{seg.length_mm:g}" if seg.length_mm is not None else "")
        self._length.setPlaceholderText("not set")
        self._length.selectAll()
        form.addRow(f"{seg.label}  ({a.display_name} – {b.display_name}), mm:", self._length)
        if true_scale:
            form.addRow("Drawn length:", QLabel(f"{hq.drawn_length(seg, nodes):.1f} mm"))
        layout.addLayout(form)
        if note:
            hint = QLabel(note)
            hint.setStyleSheet("color: grey;")
            layout.addWidget(hint)

        self._group = QButtonGroup(self)
        self._radios: dict[str | None, QRadioButton] = {}
        if true_scale:
            box = QGroupBox("Adjust the drawing to the length")
            v = QVBoxLayout(box)
            from_side, to_side, bridge = hq.segment_sides(seg.id)

            def label(node: HarnessNodeData, side: set[int]) -> str:
                others = len(side) - 1
                if not bridge:
                    return f"Move {node.display_name} only (this segment closes a loop)"
                if others == 0:
                    return f"Move {node.display_name}"
                return f"Move {node.display_name} and the {others} node{'s' if others != 1 else ''} beyond it"
            for key, text in (("to", label(b, to_side)), ("from", label(a, from_side)),
                              (KEEP_DRAWING, "Keep the drawing as it is")):
                r = QRadioButton(text)
                self._radios[key] = r
                self._group.addButton(r)
                v.addWidget(r)
            # Default: the end with less hanging off it (a branch's far end).
            default = "from" if len(from_side) < len(to_side) else "to"
            self._radios[default].setChecked(True)
            layout.addWidget(box)

        self._error = QLabel()
        self._error.setStyleSheet("color: #C62828;")
        self._error.setVisible(False)
        layout.addWidget(self._error)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok
                                   | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def set_move_end(self, key: str | None) -> None:
        self._radios[key].setChecked(True)

    def _chosen_end(self) -> str | None:
        return next((k for k, r in self._radios.items() if r.isChecked()), KEEP_DRAWING)

    def _accept(self) -> None:
        text = self._length.text().strip().replace(",", ".")
        try:
            value = float(text) if text else None
        except ValueError:
            self._show_error(f"'{text}' is not a number.")
            return
        if value is not None and value <= 0:
            self._show_error("A segment length must be greater than 0 mm.")
            return
        self.length_mm = value
        self.move_end = self._chosen_end() if value is not None else KEEP_DRAWING
        self.accept()

    def _show_error(self, msg: str) -> None:
        self._error.setText(msg)
        self._error.setVisible(True)


class SplicePositionDialog(QDialog):
    """Where along a segment a splice sits: its distance from one of the segment's ends."""

    def __init__(self, seg: HarnessSegmentData, from_name: str, to_name: str,
                 suggested_mm: float, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        from PySide6.QtWidgets import QDoubleSpinBox
        self.setWindowTitle(f"{APP_NAME} — Splice Position")
        self.setModal(True)
        self._length = seg.length_mm or 0.0
        self.distance_mm: float = suggested_mm
        self.from_end = True

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(f"{seg.label} ({from_name} – {to_name}) is {self._length:g} mm long."))
        form = QFormLayout()
        self._distance = QDoubleSpinBox()
        self._distance.setRange(0.5, max(0.5, self._length - 0.5))
        self._distance.setDecimals(1)
        self._distance.setSuffix(" mm")
        self._distance.setValue(min(max(suggested_mm, 0.5), max(0.5, self._length - 0.5)))
        form.addRow("Distance:", self._distance)
        layout.addLayout(form)
        self._from_a = QRadioButton(f"from {from_name}")
        self._from_b = QRadioButton(f"from {to_name}")
        self._from_a.setChecked(True)
        group = QButtonGroup(self)
        for r in (self._from_a, self._from_b):
            group.addButton(r)
            layout.addWidget(r)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok
                                   | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def set_from_end(self, from_end: bool) -> None:
        (self._from_a if from_end else self._from_b).setChecked(True)

    def _accept(self) -> None:
        self.distance_mm = self._distance.value()
        self.from_end = self._from_a.isChecked()
        self.accept()
