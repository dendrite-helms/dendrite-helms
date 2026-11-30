# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Regression test: drawing a new wire starting from an existing wire's
endpoint must extend that wire (one wire_segments row), not create a
disconnected second one.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest

from app.models.project import ProjectModel
from app.models.net import Point
from app.database import net_queries as nq


@pytest.fixture
def sheet(tmp_path):
    pm = ProjectModel()
    pm.new_project(tmp_path / "wire_extend.dhelms", "Wire Extend Test")
    sheet_id = pm.create_sheet("Sheet 1", "logical", "A4", 210, 297)
    yield sheet_id
    pm.close_project()


def test_extending_from_existing_endpoint_merges_into_one_segment(sheet):
    seg_a, removed = nq.extend_or_create_wire_segment(
        sheet, [Point(0.0, 0.0), Point(50.0, 0.0)]
    )
    assert removed == []

    seg_b, removed = nq.extend_or_create_wire_segment(
        sheet, [Point(50.0, 0.0), Point(50.0, 30.0)]
    )
    assert removed == []
    assert seg_b.id == seg_a.id  # extended the same row, not a new one

    segments = nq.get_wire_segments_for_sheet(sheet)
    assert len(segments) == 1
    pts = [(p.x, p.y) for p in segments[0].points]
    assert pts == [(0.0, 0.0), (50.0, 0.0), (50.0, 30.0)]


def test_extending_from_existing_start_point_prepends(sheet):
    seg_a, _ = nq.extend_or_create_wire_segment(
        sheet, [Point(10.0, 10.0), Point(10.0, 40.0)]
    )
    seg_b, removed = nq.extend_or_create_wire_segment(
        sheet, [Point(10.0, 10.0), Point(-20.0, 10.0)]
    )
    assert removed == []
    assert seg_b.id == seg_a.id

    segments = nq.get_wire_segments_for_sheet(sheet)
    assert len(segments) == 1
    pts = [(p.x, p.y) for p in segments[0].points]
    # A wire has no inherent direction — what matters is that the merged
    # polyline is one continuous, non-jumping path through all three points.
    assert pts == [(10.0, 40.0), (10.0, 10.0), (-20.0, 10.0)]


def test_bridging_two_existing_segments_merges_all_into_one(sheet):
    seg_a, _ = nq.extend_or_create_wire_segment(
        sheet, [Point(0.0, 0.0), Point(20.0, 0.0)]
    )
    seg_b, _ = nq.extend_or_create_wire_segment(
        sheet, [Point(100.0, 0.0), Point(120.0, 0.0)]
    )

    bridge, removed = nq.extend_or_create_wire_segment(
        sheet, [Point(20.0, 0.0), Point(100.0, 0.0)]
    )
    assert set(removed) == {seg_b.id}
    assert bridge.id == seg_a.id

    segments = nq.get_wire_segments_for_sheet(sheet)
    assert len(segments) == 1
    pts = [(p.x, p.y) for p in segments[0].points]
    assert pts == [(0.0, 0.0), (20.0, 0.0), (100.0, 0.0), (120.0, 0.0)]


def test_unrelated_wire_is_not_merged(sheet):
    seg_a, _ = nq.extend_or_create_wire_segment(
        sheet, [Point(0.0, 0.0), Point(20.0, 0.0)]
    )
    seg_b, removed = nq.extend_or_create_wire_segment(
        sheet, [Point(500.0, 500.0), Point(520.0, 500.0)]
    )
    assert removed == []
    assert seg_b.id != seg_a.id

    segments = nq.get_wire_segments_for_sheet(sheet)
    assert len(segments) == 2
