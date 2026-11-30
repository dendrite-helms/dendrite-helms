# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — placing a symbol's text by its symbol layout (design log §129).

Every text has a standard place: a rect and alignment flags, as the symbol
drew it before layouts existed. A TextStyle moves, sizes and re-aligns it:

- size: the rect grows or shrinks about the text's anchor, so a designation
  standing on the symbol's top edge stays standing on it;
- align: which end of the text sits at the anchor — the anchor is where the
  standard alignment puts the text (its left end, middle or right end);
- dx, dy: then moved, in the symbol's own frame.

With an anchor (a point of the symbol's body, TextStyle.anchor) a text is
placed from that point instead: its aligned end at anchor x + dx, its top at
anchor y + dy. So it keeps its distance from that edge whatever the body's
size — a name above a connector stays above every connector, of any pin
count. rebase() works out the anchor and offsets for where a text is now.
"""

from __future__ import annotations

from dataclasses import replace

from PySide6.QtCore import QPointF, QRectF, Qt

from app.database.symbol_layouts import TextStyle

_A = Qt.AlignmentFlag
_H_FLAGS = {"left": _A.AlignLeft, "center": _A.AlignHCenter, "right": _A.AlignRight}
# anchor → (vertical, horizontal) point of the body
_POINTS = {"top-left": ("top", "left"), "top": ("top", "center"), "top-right": ("top", "right"),
           "left": ("middle", "left"), "center": ("middle", "center"), "right": ("middle", "right"),
           "bottom-left": ("bottom", "left"), "bottom": ("bottom", "center"),
           "bottom-right": ("bottom", "right")}


def h_align(flags) -> str:
    if flags & _A.AlignRight:
        return "right"
    if flags & _A.AlignHCenter:
        return "center"
    return "left"


def with_h_align(flags: Qt.AlignmentFlag, align: str) -> Qt.AlignmentFlag:
    for f in _H_FLAGS.values():
        flags = flags & ~f
    return flags | _H_FLAGS[align]


def anchor_point(body: QRectF, anchor: str) -> QPointF:
    vertical, horizontal = _POINTS[anchor]
    x = {"left": body.left(), "center": body.center().x(), "right": body.right()}[horizontal]
    y = {"top": body.top(), "middle": body.center().y(), "bottom": body.bottom()}[vertical]
    return QPointF(x, y)


def _aligned_x(rect: QRectF, side: str) -> float:
    return {"left": rect.left(), "center": rect.center().x(), "right": rect.right()}[side]


def styled_rect(rect: QRectF, flags: Qt.AlignmentFlag, style: TextStyle,
                body: QRectF | None = None) -> tuple[QRectF, Qt.AlignmentFlag]:
    """The rect and flags a text is drawn with under its style (see the module notes)."""
    if style.is_standard:
        return QRectF(rect), flags
    k = style.size
    w, h = rect.width() * k, rect.height() * k
    std = h_align(flags)
    new = style.align or std
    if style.anchor and body is not None:
        p = anchor_point(body, style.anchor)
        px = p.x() + style.dx
        x = {"left": px, "center": px - w / 2, "right": px - w}[new]
        return QRectF(x, p.y() + style.dy, w, h), with_h_align(flags, new)
    anchor = _aligned_x(rect, std)
    x = {"left": anchor, "center": anchor - w / 2, "right": anchor - w}[new]
    if flags & _A.AlignBottom:
        y = rect.bottom() - h
    elif flags & _A.AlignVCenter:
        y = rect.center().y() - h / 2
    else:
        y = rect.top()
    return QRectF(x + style.dx, y + style.dy, w, h), with_h_align(flags, new)


def rebase(style: TextStyle, rect: QRectF, flags: Qt.AlignmentFlag, body: QRectF,
           anchor: str | None = None) -> TextStyle:
    """
    The style with an anchor (the given one, else: the body's top, middle or
    bottom, whichever is nearest the text, on the side of its alignment — a
    centred text from the centre) and the offsets that keep the text exactly
    where it is drawn now (rect, flags: as styled_rect gave them).
    """
    side = h_align(flags)
    px = _aligned_x(rect, side)
    if not anchor:
        cy = rect.center().y()
        vertical = min((("top", body.top()), ("middle", body.center().y()), ("bottom", body.bottom())),
                       key=lambda v: abs(v[1] - cy))[0]
        anchor = next(a for a, point in _POINTS.items() if point == (vertical, side))
    p = anchor_point(body, anchor)
    return replace(style, anchor=anchor, align=side, dx=round(px - p.x(), 2), dy=round(rect.top() - p.y(), 2))


def text_box(rect: QRectF, flags, text_w: float) -> QRectF:
    """Where a text of width text_w actually lies in its rect, by its alignment."""
    w = min(text_w, rect.width())
    side = h_align(flags)
    x = rect.left() if side == "left" else rect.right() - w if side == "right" else rect.center().x() - w / 2
    return QRectF(x, rect.top(), w, rect.height())
