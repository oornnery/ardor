"""A windowed DataView table in the native window: ranges, the top after a filter, row menu, columns, select editor.

uv run pytest -m native tests/grid/test_native.py
"""

import multiprocessing
import os
import sys

import pytest
from native_grid_range import child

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


def test_copy_over_rows_the_page_never_loaded_puts_every_row_on_the_clipboard():
    run("range-copy")


def test_copy_of_more_cells_than_the_cap_copies_nothing_and_says_so():
    run("range-copy-cap")


def test_paste_far_down_reaches_on_change_as_one_change():
    run("range-paste")


def test_backspace_over_a_tall_range_clears_rows_that_were_never_drawn():
    run("range-clear")


def test_space_over_a_tall_range_ticks_checkboxes_of_rows_that_were_never_drawn():
    run("range-toggle")


def test_the_footer_of_a_windowed_grid_stays_under_the_rows_while_they_scroll():
    run("footer-pinned")


def test_a_new_search_scrolls_the_table_back_to_the_first_row():
    run("filter-top")


def test_the_row_menu_of_a_row_far_down_opens_and_deletes_it():
    run("row-menu")


def test_a_moved_column_is_drawn_on_rows_far_down_and_copied_in_its_new_place():
    run("column-reorder")


def test_the_option_picker_of_a_row_far_down_writes_the_choice_to_that_row():
    run("select-editor")
