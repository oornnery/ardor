"""`AudioPlayer` in the real window: `uv run pytest -m native tests/audio` (headless)."""

import multiprocessing
import os
import sys

import pytest

from .native_audio import child

HAS_DISPLAY = bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")) or sys.platform != "linux"
pytestmark = [pytest.mark.native, pytest.mark.skipif(not HAS_DISPLAY, reason="needs a display")]


def test_tracks_seek_and_mute() -> None:
    context = multiprocessing.get_context("spawn")
    queue = context.Queue()
    process = context.Process(target=child, args=(queue,))
    process.start()
    try:
        result = queue.get(timeout=90)
    finally:
        process.join(30)
        process.kill()
    assert result["ok"], result.get("error", "") + "\n" + result.get("trace", "")
