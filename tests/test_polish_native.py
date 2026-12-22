"""Fixed today, toast action, field sizes and a failing first view in the native window.

uv run pytest -m native tests/test_polish_native.py
"""

import multiprocessing
import os
import sys

import pytest
from native_polish import child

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


def test_the_calendar_marks_the_given_day_as_today():
    run("fixed-today")


def test_the_toast_action_runs_the_handler_and_closes_the_toast():
    run("toast-action")


def test_input_sizes_progress_label_and_capped_column_look_right():
    run("sizes")


def test_a_view_that_fails_on_the_first_render_shows_the_error():
    run("failing-view")
