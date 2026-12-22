"""`capture` in the real offscreen window: Qt WebEngine cannot start twice in one process, so each photo forks.

uv run pytest -m native tests/capture/test_native.py
"""

import multiprocessing
import os
import sys
from pathlib import Path
from typing import Any

import pytest

from ardor import App, Button, State, Text
from ardor.testing import capture

HAS_DISPLAY = bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")) or sys.platform != "linux"
pytestmark = [pytest.mark.native, pytest.mark.skipif(not HAS_DISPLAY, reason="needs a display")]


class Count(State):
    n: int = 0

    def add(self) -> None:
        self.n += 1


def view(s: Count):
    yield Text(f"n={s.n}")
    yield Button("Add", on_click=Count.add)


def child(folder: str, queue: Any) -> None:
    """A fresh process, like a user's script: two captures one after the other."""
    app = App(Count(), view, size=(400, 300))
    capture(app, Path(folder, "a.png"))
    capture(app, Path(folder, "b.png"), before=lambda t: t.click("Add"))
    queue.put("done")


def test_two_captures_in_one_process_save_two_pngs(tmp_path: Path) -> None:
    context = multiprocessing.get_context("spawn")
    queue = context.Queue()
    process = context.Process(target=child, args=(str(tmp_path), queue))
    process.start()
    process.join(timeout=120)
    assert process.exitcode == 0
    assert queue.get(timeout=5) == "done"
    for name in ("a.png", "b.png"):
        assert (tmp_path / name).read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
