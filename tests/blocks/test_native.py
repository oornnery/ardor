"""BlockEditor in the native window: whole-block selection and its clipboard, the new block types, the change events.

uv run pytest -m native tests/blocks/test_native.py
"""

import multiprocessing
import os
import sys

import pytest
from native_blocks import child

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


def test_esc_and_shift_arrow_select_whole_blocks_and_ctrl_a_twice_selects_all():
    run("selection")


def test_duplicate_gets_new_ids_and_copy_cut_paste_carry_markdown_and_blocks():
    run("duplicate-copy-paste")


def test_a_picture_and_a_file_that_were_cut_come_back_with_their_address():
    run("cut-keeps-addresses")


def test_pasted_json_that_is_not_valid_adds_nothing():
    run("paste-refuses-bad-json")


def test_alt_arrow_moves_the_selected_blocks_together():
    run("group-move")


def test_shift_click_rectangle_handle_menu_and_group_drag_work_on_the_selection():
    run("mouse-and-menu")


def test_focus_shows_only_the_block_and_its_children_with_a_way_back():
    run("focus-on-a-block")


def test_block_goto_opens_the_toggle_above_scrolls_to_the_block_and_focuses_it():
    run("goto-a-block")


def test_the_page_list_never_shows_the_id_and_does_not_scroll_sideways():
    run("page-list-hides-ids")


def test_every_new_type_draws_and_a_file_card_opens_through_the_app():
    run("new-types")


def test_one_letter_in_a_2000_block_document_is_one_small_event():
    result = run("typing-in-a-big-document")
    assert result["events"] == 1
    assert result["event_bytes"] < 200


def test_markdown_copied_by_the_page_is_what_python_writes():
    result = run("markdown-mirror")
    assert result["chars"] > 500


def test_ctrl_k_opens_the_link_prompt_and_does_not_reach_the_palette_from_either_editor():
    run("ctrl-k")


def test_an_app_shortcut_wins_over_the_editors_own_binding_of_the_same_keys():
    run("app-key-wins")


def test_an_app_entry_in_the_handle_menu_follows_a_separator_and_reports_its_block():
    run("app-menu-entry")


def test_an_app_entry_for_several_blocks_reports_every_selected_id_in_order():
    run("app-group-entry")


def test_an_app_button_over_selected_text_reports_the_piece_of_the_text():
    run("app-text-entry")


def test_an_app_entry_in_the_slash_list_clears_the_search_and_reports_its_block():
    run("app-slash-entry")


def test_arrow_down_between_blocks_keeps_the_cursor_column():
    run("arrow-keeps-the-column")


def test_typed_text_stays_when_the_editor_is_rebuilt():
    run("rebuild-keeps-typed-text")


def test_ctrl_z_goes_back_over_text_and_blocks_and_python_follows():
    run("undo")


def test_undo_brings_a_view_back_with_its_component_but_not_from_another_document():
    run("undo-view")


def test_a_view_keeps_its_own_events_and_stays_through_a_rebuild_and_a_move_until_it_is_deleted():
    run("embedded-view")


def test_a_pasted_web_page_becomes_blocks_in_one_change_and_one_undo_step():
    run("paste-html")


def test_a_pasted_piece_of_a_line_keeps_its_marks_and_lines_of_text_become_paragraphs():
    run("paste-inline")


def test_nothing_of_a_hostile_page_runs_loads_or_stays_but_its_text():
    run("paste-hostile")


def test_a_paste_past_the_limits_is_cut_with_a_notice():
    run("paste-limits")


def test_lines_pasted_in_a_synced_copy_become_blocks_under_it():
    run("paste-synced")


def test_a_paste_or_a_duplicate_never_makes_a_document_python_refuses():
    run("paste-synced-edges")


def test_a_pasted_link_to_an_unknown_page_or_person_stays_as_text():
    run("paste-links")


def test_a_paste_in_a_read_only_editor_changes_nothing():
    run("paste-readonly")


def test_a_spreadsheet_range_fills_the_cells_of_a_table():
    run("paste-cells")


def test_an_app_that_changes_the_document_keeps_what_is_being_typed():
    run("app-change-while-typing")


def test_a_change_the_app_did_not_keep_is_not_sent_again():
    run("app-refuses-typing")


def test_a_button_in_the_document_and_a_shortcut_run_after_the_text_typed_before_them():
    run("typing-before-events")


def test_a_block_the_app_removes_stays_out_and_the_text_typed_in_the_others_stays():
    run("app-removes-while-typing")


def test_a_block_the_app_adds_stays_with_the_ones_made_at_that_moment():
    run("app-adds-while-writing")


def test_the_undo_history_survives_a_document_of_the_app():
    run("undo-after-app-change")


def test_text_typed_in_a_synced_copy_stays_when_the_app_changes_the_source():
    run("source-change-while-typing")


def test_a_move_and_a_removal_taken_back_stay_when_the_app_changes_the_document():
    run("app-changes-while-moving")


def test_the_page_and_python_merge_a_change_in_the_same_way():
    run("merge-agrees")


def test_text_sent_from_a_synced_copy_stays_when_the_app_changes_the_source_first():
    run("source-change-after-sending")


def test_each_change_carries_the_document_as_it_was():
    run("change-as-it-was")
