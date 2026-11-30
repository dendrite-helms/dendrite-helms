# SPDX-License-Identifier: AGPL-3.0-or-later
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest

from app.utils import wire_calc as wc


def test_base_ampacity_exact_table_entry():
    assert wc.base_ampacity_a(1.5) == pytest.approx(22.0)
    assert wc.base_ampacity_a(2.5) == pytest.approx(30.0)


def test_base_ampacity_interpolates_between_entries():
    val = wc.base_ampacity_a(2.0)  # halfway between 1.5(22A) and 2.5(30A)
    assert 22.0 < val < 30.0
    assert val == pytest.approx(26.0)


def test_base_ampacity_clamps_outside_table_range():
    assert wc.base_ampacity_a(0.1) == wc.base_ampacity_a(0.35)
    assert wc.base_ampacity_a(1000.0) == wc.base_ampacity_a(50.0)


def test_derating_factor_below_reference_is_full_or_more():
    # ambient at the 30C reference => factor of 1.0
    assert wc.temperature_derating_factor(30.0, 105.0) == pytest.approx(1.0)


def test_derating_factor_drops_as_ambient_rises():
    f_hot = wc.temperature_derating_factor(85.0, 105.0)
    f_mild = wc.temperature_derating_factor(50.0, 105.0)
    assert 0.0 < f_hot < f_mild < 1.0


def test_derating_factor_zero_at_or_above_insulation_rating():
    assert wc.temperature_derating_factor(105.0, 105.0) == 0.0
    assert wc.temperature_derating_factor(120.0, 105.0) == 0.0


def test_current_capacity_is_derated_base_ampacity():
    base = wc.base_ampacity_a(2.5)
    capacity = wc.current_capacity_a(2.5, ambient_c=85.0, insulation_rating_c=105.0)
    assert 0 < capacity < base


def test_voltage_drop_scales_with_length_and_current():
    v_short = wc.voltage_drop_v(1.5, length_mm=1000, current_a=5.0)
    v_long = wc.voltage_drop_v(1.5, length_mm=2000, current_a=5.0)
    assert v_long == pytest.approx(v_short * 2)

    v_more_current = wc.voltage_drop_v(1.5, length_mm=1000, current_a=10.0)
    assert v_more_current == pytest.approx(v_short * 2)


def test_voltage_drop_zero_for_zero_cross_section():
    assert wc.voltage_drop_v(0.0, length_mm=1000, current_a=5.0) == 0.0


def test_is_within_capacity():
    # 2.5mm^2 at 85C ambient / 105C rated wire has a modest derated capacity
    capacity = wc.current_capacity_a(2.5, ambient_c=85.0, insulation_rating_c=105.0)
    assert wc.is_within_capacity(2.5, capacity - 0.01, ambient_c=85.0, insulation_rating_c=105.0)
    assert not wc.is_within_capacity(2.5, capacity + 0.01, ambient_c=85.0, insulation_rating_c=105.0)
