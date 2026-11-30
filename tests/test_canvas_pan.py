# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Left-drag panning: in Select mode, dragging with the left button on empty
canvas (or on a wire, which cannot be dragged) moves the view; dragging a
component still moves the component; a plain click still selects / clears
the selection, a pan leaves it alone; drawing tools keep their clicks. Real
mouse events, headless.
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QTransform
from PySide6.QtTest import QTest

from app.canvas.sheet_scene import SceneMode

from test_wire_pin_links import (  # noqa: F401  (fixtures)
    _connect_x1_x2, _placement_item, qapp, win,
)

_L = Qt.MouseButton.LeftButton
_NO = Qt.KeyboardModifier.NoModifier


def _zoomed_view(win, centre: QPointF):
    view = win._canvas
    view.resize(800, 600)
    view.show()
    view.setTransform(QTransform.fromScale(8, 8))   # zoomed in: the page scrolls
    view.centerOn(centre)
    return view


def _drag(view, start: QPoint, delta: QPoint, steps: int = 6) -> None:
    vp = view.viewport()
    QTest.mousePress(vp, _L, _NO, start)
    for k in range(1, steps + 1):
        QTest.mouseMove(vp, start + QPoint(delta.x() * k // steps, delta.y() * k // steps))
    QTest.mouseRelease(vp, _L, _NO, start + delta)


def _scroll(view) -> tuple[int, int]:
    return view.horizontalScrollBar().value(), view.verticalScrollBar().value()


def test_left_drag_on_empty_canvas_pans(win):
    view = _zoomed_view(win, QPointF(60, 120))   # well below the components
    x1 = _placement_item(win, win.ids["X1"])
    x1.setSelected(True)
    before, x1_pos = _scroll(view), x1.pos()
    _drag(view, QPoint(400, 300), QPoint(-120, -80))
    after = _scroll(view)
    assert (after[0] - before[0], after[1] - before[1]) == (120, 80), "view follows the hand"
    assert x1.pos() == x1_pos, "nothing on the sheet moved"
    assert x1.isSelected(), "a pan keeps the selection (section 89)"
    QTest.mouseClick(view.viewport(), _L, _NO, QPoint(400, 300))
    assert not x1.isSelected(), "a plain click on empty canvas still clears it"


def test_left_drag_on_component_moves_it_not_the_view(win):
    x1 = _placement_item(win, win.ids["X1"])
    grab = x1.mapToScene(x1.shape().boundingRect().center())
    view = _zoomed_view(win, grab)
    before, x1_pos = _scroll(view), QPointF(x1.pos())
    _drag(view, view.mapFromScene(grab), QPoint(80, 0))
    assert _scroll(view) == before
    assert x1.pos().x() > x1_pos.x() + 5


def test_click_on_wire_selects_and_drag_from_wire_pans(win):
    wire, _ = _connect_x1_x2(win)
    p0, p1 = wire.segment.points[0], wire.segment.points[1]
    on_wire = QPointF((p0.x + p1.x) / 2, (p0.y + p1.y) / 2)
    view = _zoomed_view(win, on_wire)
    at = view.mapFromScene(on_wire)
    QTest.mouseClick(view.viewport(), _L, _NO, at)
    assert wire.isSelected(), "a plain click selects the wire"
    # A drag starting on an unselected wire pans; on its selected leg it moves the leg (§96).
    win._scene.clearSelection()
    before = _scroll(view)
    _drag(view, at, QPoint(0, -60))
    assert _scroll(view)[1] - before[1] == 60
    assert wire.segment.points[0] == p0, "the wire itself did not move"


def test_drawing_tool_keeps_left_button(win):
    view = _zoomed_view(win, QPointF(60, 120))
    win._scene.set_mode(SceneMode.WIRE)
    before = _scroll(view)
    _drag(view, QPoint(400, 300), QPoint(-120, -80))
    assert _scroll(view) == before, "no panning while a drawing tool is active"
    assert win._scene._wire_tool.is_active, "the press started a wire"
