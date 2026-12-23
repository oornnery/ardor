"""FlowSteps in the native window: moving, renaming, adding and removing steps, each undone and redone.

uv run pytest -m native tests/flow/test_native.py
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


def test_steps_are_moved_renamed_added_and_removed_and_each_change_is_undone_and_redone():
    run("steps-edit")


def test_a_change_python_refuses_goes_back_and_leaves_the_history():
    run("steps-refused")


def test_open_menu_and_confirmed_history_survive_changes():
    run("steps-history")
