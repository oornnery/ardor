"""Sortable in the native window: drag, keyboard, nested containers, and the content of the items left alone.

uv run pytest -m native tests/sortable/test_native.py
"""

import multiprocessing
import os
import sys

import pytest
from native_sortable import child

HAS_DISPLAY = bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")) or sys.platform != "linux"
pytestmark = [pytest.mark.native, pytest.mark.skipif(not HAS_DISPLAY, reason="needs a display")]


def run(scenario: str) -> None:
    context = multiprocessing.get_context("spawn")
    queue = context.Queue()
    process = context.Process(target=child, args=(scenario, queue))
    process.start()
    try:
        result = queue.get(timeout=120)
    finally:
        process.join(timeout=30)
    assert result["ok"], result.get("error", "") + "\n" + result.get("trace", "")


def test_a_grip_drags_between_containers_into_an_empty_and_a_nested_one_never_into_itself():
    run("sortable-drag")


def test_the_content_of_an_item_never_starts_a_drag():
    run("sortable-content")


def test_the_keyboard_moves_an_item_says_each_step_and_keeps_the_focus():
    run("sortable-keyboard")


def test_kanban_and_the_flow_editor_keep_working_on_the_shared_parts():
    run("shared-parts")
