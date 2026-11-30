# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — wire current-capacity and voltage-drop calculations.

No ampacity table or derating formula is mandated anywhere in the design
log (only the 85 C default ambient temperature, see project_settings /
Appendix C). The table and formulas below are a reasonable single-core
copper/PVC reference (similar in shape to common automotive/industrial
harness ampacity charts) and are meant as an engineering default — swap
_AMPACITY_TABLE_MM2_AT_30C for a project- or standard-specific table if
one is later mandated.
"""

from __future__ import annotations

import bisect

# cross_section_mm2 -> continuous current rating (A) in free air at 30 C
# ambient, single-core copper conductor, PVC insulation.
_AMPACITY_TABLE_MM2_AT_30C: dict[float, float] = {
    0.35: 9.0,
    0.5:  11.0,
    0.75: 15.0,
    1.0:  17.0,
    1.5:  22.0,
    2.5:  30.0,
    4.0:  40.0,
    6.0:  51.0,
    10.0: 70.0,
    16.0: 94.0,
    25.0: 119.0,
    35.0: 148.0,
    50.0: 180.0,
}

_REFERENCE_AMBIENT_C = 30.0
_COPPER_RESISTIVITY_OHM_MM2_PER_M = 0.0175  # at ~20 C


def base_ampacity_a(cross_section_mm2: float) -> float:
    """
    Ampacity at the 30 C reference ambient for a given conductor
    cross-section, linearly interpolated between table entries (and
    clamped to the table's range).
    """
    sizes = sorted(_AMPACITY_TABLE_MM2_AT_30C)
    if cross_section_mm2 <= sizes[0]:
        return _AMPACITY_TABLE_MM2_AT_30C[sizes[0]]
    if cross_section_mm2 >= sizes[-1]:
        return _AMPACITY_TABLE_MM2_AT_30C[sizes[-1]]

    idx = bisect.bisect_right(sizes, cross_section_mm2) - 1
    lo, hi = sizes[idx], sizes[idx + 1]
    lo_a, hi_a = _AMPACITY_TABLE_MM2_AT_30C[lo], _AMPACITY_TABLE_MM2_AT_30C[hi]
    frac = (cross_section_mm2 - lo) / (hi - lo)
    return lo_a + frac * (hi_a - lo_a)


def temperature_derating_factor(ambient_c: float, insulation_rating_c: float) -> float:
    """
    IEC-60364-5-52-style derating factor for an ambient temperature above
    (or below) the 30 C reference, capped by the wire's own insulation
    temperature rating:

        factor = sqrt((T_insulation - T_ambient) / (T_insulation - T_reference))

    Returns 0.0 (wire cannot carry any current) if ambient meets or
    exceeds the insulation rating.
    """
    if ambient_c >= insulation_rating_c:
        return 0.0
    numerator = insulation_rating_c - ambient_c
    denominator = insulation_rating_c - _REFERENCE_AMBIENT_C
    if denominator <= 0:
        return 0.0
    factor = (numerator / denominator) ** 0.5
    return max(0.0, min(factor, 1.0))


def current_capacity_a(
    cross_section_mm2: float,
    ambient_c: float = 85.0,
    insulation_rating_c: float = 105.0,
) -> float:
    """Derated continuous current capacity (A) for a wire at ambient_c."""
    base = base_ampacity_a(cross_section_mm2)
    factor = temperature_derating_factor(ambient_c, insulation_rating_c)
    return base * factor


def voltage_drop_v(
    cross_section_mm2: float,
    length_mm: float,
    current_a: float,
) -> float:
    """
    Round-trip DC voltage drop (V) for a copper conductor:
        V = 2 * I * rho * L / A
    length_mm is the one-way run length; the factor of 2 accounts for
    the return path.
    """
    if cross_section_mm2 <= 0:
        return 0.0
    length_m = length_mm / 1000.0
    return 2.0 * current_a * _COPPER_RESISTIVITY_OHM_MM2_PER_M * length_m / cross_section_mm2


def wire_voltage_drop_v(cross_section_mm2: float, length_mm: float, current_a: float) -> float:
    """
    Voltage drop (V) along one wire of length_mm carrying current_a: the
    one-way part of voltage_drop_v (the return path is a wire of its own,
    with its own row in the wire list).
    """
    return voltage_drop_v(cross_section_mm2, length_mm, current_a) / 2.0


def is_within_capacity(
    cross_section_mm2: float,
    expected_current_a: float,
    ambient_c: float = 85.0,
    insulation_rating_c: float = 105.0,
) -> bool:
    """True if the wire's derated capacity meets or exceeds the expected load."""
    return current_capacity_a(cross_section_mm2, ambient_c, insulation_rating_c) >= expected_current_a
