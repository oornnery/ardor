"""DataView in the native window: the table window and the timeline drag.

uv run pytest -m native tests/dataview/test_native.py
"""

import multiprocessing
import os
import sys

import pytest
from native_dataview import child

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


def test_ten_thousand_rows_draw_a_screenful_and_scrolling_far_paints_fast():
    result = run("window-scroll")
    assert result["scroll_to_painted_ms"] < 500


def test_page_down_and_ctrl_end_cross_the_window_and_keep_the_focused_cell():
    run("window-keys")


def test_a_cell_far_down_is_edited_in_place():
    run("window-edit")


def test_select_all_then_delete_sends_rows_that_were_never_drawn():
    run("window-delete-all")
