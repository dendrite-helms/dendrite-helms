# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Tests for PlacementItem's connector pin-stub geometry/gender resolution
and the box-symbol resize override, without doing pixel-level rendering
assertions (that was checked visually — see the Phase 5 conversation).
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest
from PySide6.QtCore import QPointF
from PySide6.QtWidgets import QApplication

from app.models.instance import PlacementData
from app.models.component import ComponentPin
from app.canvas.items.placement_item import PlacementItem, _MIN_W, _MIN_H


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance() or QApplication(sys.argv)
    yield app


def _connector_placement(**overrides) -> PlacementData:
    defaults = dict(
        id=1, instance_id=1, sheet_id=1, component_id=1,
        component_name="Test Connector", component_type="connector",
        designation="X1",
    )
    defaults.update(overrides)
    return PlacementData(**defaults)


def _box_placement(**overrides) -> PlacementData:
    defaults = dict(
        id=2, instance_id=2, sheet_id=1, component_id=2,
        component_name="Test Device", component_type="device",
        designation="A1", symbol_width_mm=12.0, symbol_height_mm=8.0,
    )
    defaults.update(overrides)
    return PlacementData(**defaults)


def test_connector_pins_are_one_column_parallel_and_ordered(qapp):
    pins = [ComponentPin(id=i, component_id=1, pin_number=str(i), gender="female")
            for i in range(1, 5)]
    item = PlacementItem(_connector_placement(), pins=pins, default_gender="female")

    assert item.is_connector
    points = item.pin_points()
    assert len(points) == 4

    xs = {round(p.x, 3) for p in points}
    assert len(xs) == 1  # all stubs parallel — same x (same length/direction)

    # stacked top-to-bottom in pin order: pin 1 first, strictly increasing y
    ys = [p.y for p in points]
    assert ys == sorted(ys)
    assert [p.pin_number for p in points] == ["1", "2", "3", "4"]


def test_explicit_pin_gender_is_used_over_default(qapp):
    pins = [
        ComponentPin(id=10, component_id=1, pin_number="1", gender="female"),
        ComponentPin(id=11, component_id=1, pin_number="2", gender="male"),
    ]
    item = PlacementItem(_connector_placement(), pins=pins, default_gender="female")
    assert item._pin_genders[10] == "female"
    assert item._pin_genders[11] == "male"


def test_unspecified_pin_gender_falls_back_to_connector_default(qapp):
    pins = [ComponentPin(id=20, component_id=1, pin_number="1", gender="unspecified")]
    item = PlacementItem(_connector_placement(), pins=pins, default_gender="male")
    assert item._pin_genders[20] == "male"


def test_unspecified_gender_with_no_default_stays_unspecified(qapp):
    # §173 (E30 bench test: ESP32 headers made with gender not given were drawn with female cups):
    # neither the pin nor its connector has a gender, so it is drawn as a plain line end.
    pins = [ComponentPin(id=30, component_id=1, pin_number="1", gender="unspecified")]
    item = PlacementItem(_connector_placement(), pins=pins, default_gender=None)
    assert item._pin_genders[30] == "unspecified"
    assert item.mating_faces()["1"][2] == "unspecified"


def test_a_pin_without_a_gender_mates_with_any(qapp):
    """§173: no gender given claims none — it fits a male, a female or another such pin; male on male does not."""
    def conn(pid: int, gender: str, x: float, mirror: bool) -> PlacementItem:
        pins = [ComponentPin(id=pid, component_id=1, pin_number="1", gender=gender)]
        item = PlacementItem(_connector_placement(id=pid, instance_id=pid, mirror_x=mirror), pins=pins,
                             default_gender=None)
        item.setPos(QPointF(x, 0))
        return item

    def meet(a: PlacementItem, b: PlacementItem) -> bool:
        tip_a = a.mating_faces()["1"][0]
        tip_b = b.mating_faces()["1"][0]
        return a.faces_meet(b, a.mating_faces(), tip_b - tip_a)

    for g_a, g_b, ok in (("unspecified", "male", True), ("unspecified", "female", True),
                         ("unspecified", "unspecified", True), ("male", "male", False),
                         ("male", "female", True)):
        a, b = conn(1, g_a, 0, False), conn(2, g_b, 40, True)
        assert meet(a, b) is ok, (g_a, g_b)


def test_box_symbol_uses_default_min_size_when_no_override(qapp):
    item = PlacementItem(_box_placement(symbol_width_mm=5.0, symbol_height_mm=3.0), pins=[])
    assert not item.is_connector
    rect = item._body_rect
    assert rect.width() == _MIN_W    # clamped up to the minimum
    assert rect.height() == _MIN_H


def test_box_symbol_respects_size_override(qapp):
    item = PlacementItem(
        _box_placement(width_override_mm=40.0, height_override_mm=25.0), pins=[],
    )
    rect = item._body_rect
    assert rect.width() == 40.0
    assert rect.height() == 25.0


def test_rotate_clockwise_pivots_around_symbol_center(qapp):
    item = PlacementItem(_box_placement(symbol_width_mm=20.0, symbol_height_mm=10.0), pins=[])
    top_left = QPointF(0, 0)  # local top-left corner; body spans (0,0)-(20,10)

    item.rotate_clockwise()
    mapped = item.transform().map(top_left)
    assert (round(mapped.x(), 6), round(mapped.y(), 6)) == (15.0, -5.0)
    assert item.placement_data.rotation == 90.0

    item.rotate_clockwise()
    item.rotate_clockwise()
    item.rotate_clockwise()
    assert item.placement_data.rotation == 0.0  # full turn wraps back to 0


def test_flip_y_axis_mirrors_left_right(qapp):
    item = PlacementItem(_box_placement(symbol_width_mm=20.0, symbol_height_mm=10.0), pins=[])
    top_left = QPointF(0, 0)

    item.flip_y_axis()
    mapped = item.transform().map(top_left)
    assert (round(mapped.x(), 6), round(mapped.y(), 6)) == (20.0, 0.0)  # now at top-right
    assert item.placement_data.mirror_x is True

    item.flip_y_axis()
    assert item.placement_data.mirror_x is False  # toggles back off


def test_flip_x_axis_mirrors_top_bottom(qapp):
    item = PlacementItem(_box_placement(symbol_width_mm=20.0, symbol_height_mm=10.0), pins=[])
    top_left = QPointF(0, 0)

    item.flip_x_axis()
    mapped = item.transform().map(top_left)
    assert (round(mapped.x(), 6), round(mapped.y(), 6)) == (0.0, 10.0)  # now at bottom-left
    assert item.placement_data.mirror_y is True


def test_rotate_and_flip_apply_to_connectors_too(qapp):
    pins = [ComponentPin(id=1, component_id=1, pin_number="1", gender="female")]
    item = PlacementItem(_connector_placement(), pins=pins, default_gender="female")
    item.rotate_clockwise()
    item.flip_y_axis()
    assert item.placement_data.rotation == 90.0
    assert item.placement_data.mirror_x is True
