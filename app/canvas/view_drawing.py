# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — drawing a part's view with Qt (Phase 11e, design log §163).

A view is polylines in mm (app/cad/view_geometry). `view_path` turns them
into one QPainterPath (an item keeps its own while it is shown);
`paint_view` draws it fitted into a rectangle; `view_image` makes a small
picture of it (thumbnails, and the pictures Claude Code looks at).
"""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen

from app.cad import view_geometry as vg


def view_path(lines: vg.Lines) -> QPainterPath:
    path = QPainterPath()
    for line in lines:
        if len(line) < 4:
            continue
        path.moveTo(QPointF(line[0], line[1]))
        for i in range(2, len(line) - 1, 2):
            path.lineTo(QPointF(line[i], line[i + 1]))
    return path


def fit(w: float, h: float, rect: QRectF, margin: float = 0.0) -> tuple[float, float, float]:
    """Scale and offset that fit a w × h picture into rect, centred."""
    avail_w, avail_h = rect.width() - 2 * margin, rect.height() - 2 * margin
    if w <= 0 or h <= 0 or avail_w <= 0 or avail_h <= 0:
        return 1.0, rect.x(), rect.y()
    k = min(avail_w / w, avail_h / h)
    return k, rect.x() + (rect.width() - w * k) / 2, rect.y() + (rect.height() - h * k) / 2


def paint_view(painter: QPainter, lines: vg.Lines | QPainterPath, w: float, h: float, rect: QRectF,
               colour: QColor, width_px: float = 1.0, margin: float = 4.0) -> None:
    """Draw a view (its lines, or its path made before) fitted into rect, with a cosmetic pen."""
    path = lines if isinstance(lines, QPainterPath) else view_path(lines)
    k, ox, oy = fit(w, h, rect, margin)
    painter.save()
    painter.translate(ox, oy)
    painter.scale(k, k)
    pen = QPen(colour, width_px)
    pen.setCosmetic(True)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawPath(path)
    painter.restore()


def view_image(lines: vg.Lines, w: float, h: float, size: int = 320, caption: str = "") -> QImage:
    """A white picture of a view (black lines), with an optional caption at the top."""
    top = 22 if caption else 0
    img = QImage(size, size + top, QImage.Format.Format_ARGB32)
    img.fill(QColor("white"))
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    if caption:
        f = p.font()
        f.setPixelSize(14)
        p.setFont(f)
        p.setPen(QColor("black"))
        p.drawText(QRectF(6, 2, size - 12, top), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, caption)
    paint_view(p, lines, w, h, QRectF(0, top, size, size), QColor("black"), 1.0, 12)
    p.end()
    return img
