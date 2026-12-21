"""DataView timeline, form and chart views in the native window.

uv run pytest -m native tests/test_dataview_views_native.py
"""

import multiprocessing
import os
import sys

import pytest
from native_dataview_views import child

HAS_DISPLAY = bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")) or sys.platform != "linux"
pytestmark = [pytest.mark.native, pytest.mark.skipif(not HAS_DISPLAY, reason="needs a display")]


def run(scenario: str) -> dict:
    context = multiprocessing.get_context("spawn")
    queue = context.Queue()
    process = context.Process(target=child, args=(scenario, queue))
    process.start()
    try:
        result = queue.get(timeout=120)
    finally:
        process.join(timeout=30)
    assert result["ok"], result.get("error", "") + "\n" + result.get("trace", "")
    return result


def test_dragging_a_timeline_bar_and_its_edge_writes_the_date_fields():
    run("timeline-drag")


def test_form_submit_checks_the_required_field_then_adds_a_typed_row_and_clears():
    run("form-submit")


def test_clicking_a_chart_mark_adds_a_filter_chip_and_the_chip_removes_it():
    run("chart-pick")
