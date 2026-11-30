# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — Accessory Properties dialog (double-click an accessory on a
harness sheet).

Span accessories: the distance of its start from the first node and of its
end from the last node (typed exactly; they start as the clicked points),
tape layers, the applied length and quantity. Point accessories: the
distance from either end node of its segment, and a label's text. Splitters:
their breakout point and ports.
"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout, QLabel,
    QLineEdit, QMessageBox, QSpinBox, QVBoxLayout, QWidget,
)

from app.database import accessory_queries as aq
from app.database import harness_queries as hq
from app.models.accessory import (
    ACC_LABEL, ACC_TAPE, KIND_POINT, KIND_SPAN, LABELS, port_diameters,
)
from app.utils.constants import APP_NAME


def _length(segment_id: int) -> float | None:
    seg = hq.get_segment(segment_id)
    return seg.length_mm if seg is not None else None


def _mm_box(value: float | None, maximum: float | None) -> QDoubleSpinBox:
    box = QDoubleSpinBox()
    box.setDecimals(1)
    box.setRange(0.0, maximum if maximum is not None else 100000.0)
    box.setSuffix(" mm")
    box.setValue(value or 0.0)
    return box


class AccessoryDialog(QDialog):
    def __init__(self, placement_id: int, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        p = aq.get_placement(placement_id)
        if p is None:
            raise ValueError("That accessory no longer exists.")
        self._p = p
        self.setWindowTitle(f"{APP_NAME} — Accessory Properties")
        self.setModal(True)
        self.setMinimumWidth(420)
        form = QFormLayout()
        form.addRow("Component:", QLabel(f"{LABELS.get(p.sub_type, p.sub_type)} — {p.component_name}"
                                    + (f"  ({p.part_number})" if p.part_number else "")))
        self._start = self._end = None
        self._layers = None
        self._offset = None
        self._from = None
        self._text = None
        if p.kind == KIND_SPAN:
            nodes = aq.path_nodes(p.path, p.start_node_id) or []
            first = hq.get_node(nodes[0]) if nodes else None
            last = hq.get_node(nodes[-1]) if nodes else None
            form.addRow("Runs along:", QLabel(aq.path_text(p)))
            first_len, last_len = _length(p.path[0]), _length(p.path[-1])
            self._start = _mm_box(aq.start_mm(p), first_len)
            self._end = _mm_box(aq.end_mm(p), last_len)
            self._start.setEnabled(first_len is not None)
            self._end.setEnabled(last_len is not None)
            form.addRow(f"Starts after {first.display_name if first else '?'}:", self._start)
            form.addRow(f"Ends before {last.display_name if last else '?'}:", self._end)
            if p.sub_type == ACC_TAPE:
                self._layers = QSpinBox()
                self._layers.setRange(1, 20)
                self._layers.setValue(p.layers)
                form.addRow("Layers:", self._layers)
            self._length = QLabel()
            form.addRow("Applied length:", self._length)
            for box in (self._start, self._end, self._layers):
                if box is not None:
                    box.valueChanged.connect(self._update_length)
            self._update_length()
            if first_len is None or last_len is None:
                note = QLabel("A segment it starts or ends on has no length yet: its point is kept\n"
                              "as clicked, and becomes a distance once the length is typed.")
                note.setStyleSheet("color: grey;")
                form.addRow(note)
        elif p.kind == KIND_POINT:
            seg = hq.get_segment(p.segment_id or 0)
            form.addRow("On segment:", QLabel(seg.label if seg else "?"))
            self._from = QComboBox()
            if seg is not None:
                for nid in (seg.from_node_id, seg.to_node_id):
                    node = hq.get_node(nid)
                    self._from.addItem(node.display_name if node else "?", nid)
                self._from.setCurrentIndex(max(self._from.findData(p.node_id), 0))
            form.addRow("Measured from:", self._from)
            self._offset = _mm_box(aq.point_mm(p), seg.length_mm if seg else None)
            self._offset.setEnabled(seg is not None and seg.length_mm is not None)
            self._from.currentIndexChanged.connect(self._flip_from)
            form.addRow("Distance:", self._offset)
            if p.sub_type == ACC_LABEL:
                self._text = QLineEdit(p.text)
                form.addRow("Printed text:", self._text)
        else:
            node = hq.get_node(p.node_id or 0)
            form.addRow("At breakout:", QLabel(node.display_name if node else "?"))
            ports = port_diameters(p.attributes)
            form.addRow("Ports (inner Ø):", QLabel(", ".join(f"{d:g} mm" for d in ports) or "—"))
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok
                                   | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(buttons)

    def _flip_from(self) -> None:
        """Measuring from the other end: keep the point, show its distance from there."""
        seg = hq.get_segment(self._p.segment_id or 0)
        if seg is None or seg.length_mm is None or self._offset is None:
            return
        self._offset.setValue(max(seg.length_mm - self._offset.value(), 0.0))

    def _update_length(self) -> None:
        p = self._p
        lengths = [_length(s) for s in p.path]
        if any(v is None for v in lengths) or self._start is None or self._end is None:
            self._length.setText("unknown (a segment has no length)")
            return
        length = sum(lengths) - self._start.value() - self._end.value()   # type: ignore[arg-type]
        text = f"{length:g} mm"
        if p.sub_type == ACC_TAPE and self._layers is not None:
            from app.models.accessory import number
            overlap = number(p.attributes, "overlap_pct") or 0.0
            text += f"   (tape needed: {length * (1 + overlap / 100) * self._layers.value():g} mm)"
        self._length.setText(text if length > 0 else "<span style='color:#BB0000'>start is past the end</span>")

    def _accept(self) -> None:
        p = self._p
        try:
            if p.kind == KIND_SPAN:
                start = self._start.value() if self._start is not None and self._start.isEnabled() else None
                end = self._end.value() if self._end is not None and self._end.isEnabled() else None
                aq.update_span(p.id, start, end, self._layers.value() if self._layers else None)
            elif p.kind == KIND_POINT:
                offset = (self._offset.value() if self._offset is not None and self._offset.isEnabled()
                          else None)
                aq.update_point(p.id, offset, self._text.text().strip() if self._text else None,
                                self._from.currentData() if self._from is not None else None)
        except aq.AccessoryError as exc:
            QMessageBox.warning(self, "Accessory", str(exc))
            return
        self.accept()
