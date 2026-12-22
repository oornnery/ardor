"""Tree in the native window: row actions and menu, moving rows by drag and keyboard, the flush variant.

uv run pytest -m native tests/tree/test_native.py
"""

import multiprocessing
import os
import sys

import pytest
from native_tree import child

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


def test_row_action_shows_on_focus_and_the_context_menu_opens_with_shift_f10():
    run("tree-actions")


def test_rows_move_by_drag_and_alt_arrows_and_never_into_their_own_branch():
    run("tree-move")


def test_flush_rows_match_nav_item_and_drop_the_card():
    run("tree-flush")


def test_a_drop_or_alt_right_into_a_closed_branch_lands_after_its_children():
    run("tree-move-collapsed")


def test_a_drop_or_alt_right_into_an_unloaded_lazy_branch_reports_no_index():
    run("tree-move-lazy")
