# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Trackpad and mouse wheel on a sheet (design log §108): two-finger scrolling
on a trackpad moves the sheet (up / down, left / right), Shift + scrolling
zooms; a mouse wheel zooms as before.
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtWidgets import QApplication

from app.canvas.sheet_canvas import SheetCanvas

from test_wire_pin_links import qapp, win  # noqa: F401


@pytest.fixture
def canvas(win):
    view = SheetCanvas(win._scene)
    view.resize(700, 500)
    view.show()
    view._apply_zoom(4.0)                    # zoomed in: there is somewhere to scroll to
    QApplication.processEvents()
    yield view
    view.close()


def _wheel(view, pixel=(0, 0), angle=(0, 0), shift=False, phase=Qt.ScrollPhase.ScrollUpdate):
    vp = view.viewport()
    at = QPointF(vp.width() / 2, vp.height() / 2)
    event = QWheelEvent(at, QPointF(vp.mapToGlobal(at.toPoint())), QPoint(*pixel), QPoint(*angle),
                        Qt.MouseButton.NoButton,
                        Qt.KeyboardModifier.ShiftModifier if shift else Qt.KeyboardModifier.NoModifier,
                        phase, False)
    QApplication.sendEvent(vp, event)


def _scroll(view):
    return view.horizontalScrollBar().value(), view.verticalScrollBar().value()


def test_trackpad_scrolling_moves_the_sheet(canvas):
    zoom = canvas.current_scale()
    x0, y0 = _scroll(canvas)
    _wheel(canvas, pixel=(0, -40), angle=(0, -120))         # two fingers up / down
    x1, y1 = _scroll(canvas)
    assert y1 == y0 + 40 and x1 == x0
    _wheel(canvas, pixel=(-30, 0), angle=(-90, 0))          # left / right
    x2, y2 = _scroll(canvas)
    assert x2 == x1 + 30 and y2 == y1
    assert canvas.current_scale() == zoom, "no zoom"


def test_shift_trackpad_zooms_smoothly(canvas):
    zoom = canvas.current_scale()
    _wheel(canvas, pixel=(0, 12), angle=(0, 24), shift=True)
    bigger = canvas.current_scale()
    assert bigger > zoom and bigger < zoom * 1.15, "a small step: in proportion"
    _wheel(canvas, pixel=(24, 0), angle=(48, 0), shift=True)   # Shift may turn it horizontal on macOS
    biggest = canvas.current_scale()
    assert biggest > bigger
    _wheel(canvas, pixel=(0, -24), angle=(0, -48), shift=True)
    assert canvas.current_scale() < biggest, "the other way zooms out"


def test_mouse_wheel_still_zooms(canvas):
    zoom = canvas.current_scale()
    _wheel(canvas, angle=(0, 120), phase=Qt.ScrollPhase.NoScrollPhase)   # one notch: one zoom step
    assert canvas.current_scale() == pytest.approx(zoom * 1.15)
    _wheel(canvas, angle=(0, -120), phase=Qt.ScrollPhase.NoScrollPhase)
    assert canvas.current_scale() == pytest.approx(zoom)
