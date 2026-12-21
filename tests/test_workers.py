"""The `background()` pool size is `App(workers=...)`, and file dialogs have a pool of their own."""

from __future__ import annotations

import threading
import time

import pytest

from ardor import App, Button, State, background, open_file
from ardor.app import WORKERS
from ardor.testing import Tester

release = threading.Event()


def block() -> None:
    release.wait(5)


class Busy(State):
    started: int = 0
    picked: tuple[str, ...] = ()

    def saturate(self) -> None:
        for i in range(WORKERS):
            background(block, key=i)

    def choose(self) -> None:
        open_file(Busy.chosen)

    def chosen(self, paths: tuple[str, ...]) -> None:
        self.picked = tuple(paths)


def view(s: Busy):
    yield Button("Saturate", on_click=Busy.saturate)
    yield Button("Choose", on_click=Busy.choose)


def press(t: Tester, label: str) -> None:
    t.session.event(t.find(label).id, "click")
    t.session.drain()


def test_a_dialog_answer_runs_while_the_background_pool_is_full() -> None:
    release.clear()
    t = Tester(App(Busy(), view))
    t.transport.file_answers.append(("/data/a.txt",))
    try:
        press(t, "Saturate")
        press(t, "Choose")
        deadline = time.monotonic() + 3
        while not t.state.picked and time.monotonic() < deadline:
            time.sleep(0.01)
        assert t.state.picked == ("/data/a.txt",)
        assert t.session.pending >= WORKERS  # the saturating tasks are still running
    finally:
        release.set()
        t.settle()


def test_workers_sets_the_size_of_the_background_pool() -> None:
    t = Tester(App(Busy(), view, workers=7))
    assert t.session.executor._max_workers == 7
    t.close()


def test_workers_defaults_to_the_named_constant() -> None:
    assert App(Busy(), view).workers == WORKERS


@pytest.mark.parametrize("bad", [0, -1, True, 2.5])
def test_workers_must_be_a_positive_number(bad: int) -> None:
    with pytest.raises(ValueError, match="workers"):
        App(Busy(), view, workers=bad)
