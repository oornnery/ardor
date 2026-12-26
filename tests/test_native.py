"""End to end in the native window: the renderer JS, the bridge and Python together.

uv run pytest -m native               # without showing on screen (headless)
ARDOR_SHOW=1 uv run pytest -m native  # with the windows visible
"""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

DRIVER = Path(__file__).resolve().parent / "native_driver.py"
HAS_DISPLAY = bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")) or sys.platform != "linux"
MAX_P95_MS = 50  # the spike measured ~10 ms; above that something really regressed

LINUX = sys.platform == "linux"
pytestmark = [pytest.mark.native, pytest.mark.skipif(not HAS_DISPLAY, reason="needs a display")]


def run(scenario: str, driver: Path = DRIVER) -> dict:
    done = subprocess.run(  # noqa: S603  runs the project's own driver
        [sys.executable, str(driver), scenario], capture_output=True, text=True, timeout=120, check=False
    )
    lines = [line for line in done.stdout.splitlines() if line.startswith("{")]
    assert lines, f"the driver did not answer:\n{done.stdout[-2000:]}\n{done.stderr[-2000:]}"
    result = json.loads(lines[-1])
    assert result["ok"], result.get("error", "") + "\n" + result.get("trace", "")
    return result


@pytest.mark.parametrize("scenario", ["todo", "debounce", "dashboard", "gallery-layout", "gallery-inputs"])
def test_scenario(scenario):
    run(scenario)


@pytest.mark.parametrize("scenario", ["bench-counter", "bench-dashboard"])
def test_click_to_screen_latency(scenario):
    result = run(scenario)
    print(f"\n{scenario}: p50 {result['p50_ms']} ms, p95 {result['p95_ms']} ms")
    assert result["p95_ms"] < MAX_P95_MS


def test_fast_typing_keeps_text_order_and_caret_at_the_end():
    result = run("typing")
    for burst in result["runs"]:
        print(f"\ntecla a cada {burst['gap_ms']} ms: {burst['stale_writes']} escritas antigas no campo")


@pytest.mark.skipif(not LINUX, reason="measures the process memory through /proc")
@pytest.mark.parametrize("scenario", ["mem-counter", "mem-list"])
def test_memory_and_dom_stay_flat_over_thousands_of_events(scenario):
    result = run(scenario)
    print(f"\n{scenario}: {result['events']} eventos, crescimento {result['growth']}")


def test_every_showcase_page_renders_without_js_errors_and_starts_at_the_top():
    assert run("showcase-pages")["pages"] > 100


@pytest.mark.skipif(
    not LINUX, reason="simulates the drag by writing to the Qt state; WebView2 and WKWebView take another path"
)
def test_file_drop_delivers_real_paths_through_the_native_bridge():
    run("filedrop")


@pytest.mark.skipif(not LINUX, reason="checks through Qt that the second window is born hidden")
def test_second_window_is_headless_shares_state_and_closes_by_its_titlebar():
    run("windows")


def test_dialog_popover_and_removed_nodes_leave_animated_and_come_back():
    run("motion")


def test_whiteboard_sends_changes_not_the_board_and_the_page_draws_the_png():
    from ardor import shapes_to_svg
    from ardor.showcase.pages.board.samples import DRAWING

    size = re.search(r'width="([\d.]+)" height="([\d.]+)"', shapes_to_svg(DRAWING))
    assert size
    width, height = (float(n) for n in size.groups())
    assert run("whiteboard")["png"] == [round(width * 2), round(height * 2)]


def test_chart_pick_reaches_python_and_the_chart_saves_as_a_png_and_an_svg():
    assert run("chart-export")["png"] == [960, 544]


def test_terminal_shows_output_sends_keys_and_resize_and_survives_a_rebuild():
    assert run("terminal")["flood_s"] < 15


def test_markdown_live_view_walks_every_line_selects_all_and_announces_a_task():
    run("md-live")


def test_code_editor_types_saves_marks_completes_and_keeps_caret_and_undo_through_the_echo():
    run("code-editor")


def test_code_editor_colours_each_part_of_a_toml_file_in_both_themes():
    run("code-toml")


def test_code_editor_suggests_on_its_own_takes_vim_keys_and_colours_every_language():
    print(run("code-options"))


def test_pdf_view_draws_pages_selects_text_marks_highlights_goes_to_a_page_and_reports_a_bad_file():
    assert run("pdf-view")["canvases_at_end"] <= 6


def test_send_reaches_the_receive_of_a_component_without_touching_the_tree():
    run("push")


def test_chat_append_grows_a_tail_that_keeps_the_selection_and_ends_in_one_markdown_render():
    run("chat-stream")


@pytest.mark.skipif(not LINUX, reason="this scenario counts D-Bus calls (Linux)")
def test_tray_menu_runs_handlers_and_notify_never_reaches_the_desktop_when_headless():
    result = run("desktop")
    print(f"\nbandeja disponivel no offscreen: {result['tray_available']}")
    assert result["dbus_sent"] == 0


@pytest.mark.skipif(not LINUX, reason="the test reads the PNG with Qt")
def test_export_page_writes_a_png_of_the_window_with_the_page_size_and_not_blank():
    run("export-page")


@pytest.mark.parametrize("scenario", ["close-hides", "close-quit", "close-asks"])
def test_on_close_and_quit_app_never_freeze_the_window(scenario):
    run(scenario)


@pytest.mark.parametrize("app", ["keep", "tray", "wave"])
def test_a_smoke_run_ends_with_an_app_that_does_not_just_close(app):
    run(app, DRIVER.with_name("native_close.py"))


def test_open_popover_follows_its_trigger_when_the_layout_moves_it_and_stops_looping_when_closed():
    run("popover-follow")


def test_showcase_stepper_finishes_with_every_step_done():
    run("showcase-stepper")


def test_showcase_table_row_click_patches_only_the_text_that_changed():
    result = run("showcase-table")
    print(f"\ntable click: {result['messages']} message(s), {result['bytes']} bytes")


def test_app_shell_turns_its_sidebar_into_a_drawer_in_a_narrow_window():
    run("shell-narrow")


def test_bottom_nav_touch_drag_and_dialog_of_a_phone():
    run("bottom-nav")


def test_showcase_frame_menu_and_history():
    run("showcase-frame")


@pytest.mark.skipif(sys.platform == "win32", reason="the showcase shell is POSIX only")
def test_showcase_terminal_runs_a_real_shell():
    run("showcase-shell")


def test_page_formats_numbers_money_dates_and_times_like_python_in_every_preset_and_zone():
    assert run("l10n")["cases"] > 1000


def test_flush_chat_centres_its_column_and_custom_actions_hide_until_hover():
    run("look-page")


def test_ctrl_u_and_highlight_write_marks_and_the_create_row_inserts_the_new_link():
    run("look-blocks")


def test_a_suggestion_path_shows_muted_in_the_page_list():
    run("look-path")


QT_KEYS = pytest.mark.skipif(sys.platform != "linux", reason="presses the keys through Qt")


@QT_KEYS
def test_enter_in_a_prompt_answers_with_the_text():
    run("prompt-enter")


@QT_KEYS
def test_enter_on_a_shape_keeps_its_text_and_the_bars_of_a_small_board_stay_apart():
    run("board-keys")


def test_a_text_the_app_sets_makes_the_text_area_grow():
    run("text-area-grows")


def test_a_text_area_grows_at_once_with_the_animations_of_the_system_off(monkeypatch: pytest.MonkeyPatch):
    flags = os.environ.get("QTWEBENGINE_CHROMIUM_FLAGS", "")
    monkeypatch.setenv("QTWEBENGINE_CHROMIUM_FLAGS", f"{flags} --force-prefers-reduced-motion")
    run("text-area-grows")


def test_a_click_right_after_typing_in_a_debounced_field_runs_with_the_text():
    run("debounce-click")


def test_what_the_user_does_on_a_board_stays_when_the_app_changes_the_shapes():
    run("board-app-changes")


def test_a_change_of_a_board_gives_the_same_shapes_on_the_page_and_in_python():
    run("board-merge-agrees")


def test_a_connector_the_page_draws_is_no_edit_and_a_shape_the_app_renames_comes_once():
    run("board-app-values")


def test_a_board_tells_the_app_its_selection_its_view_and_an_open_edit():
    run("board-tells")


def test_a_shape_whose_send_fails_goes_with_the_next_change():
    run("board-send-fails")
