"""Table in the native window: new rows replace the old ones without an empty frame.

uv run pytest -m native tests/test_table_native.py
"""

import multiprocessing
import os
import sys

import pytest
from native_table import child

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


def test_new_rows_replace_the_old_ones_without_an_empty_frame():
    run("table-refresh")


def test_long_text_gets_an_ellipsis_and_rows_are_as_wide_as_the_columns():
    run("table-wide")
