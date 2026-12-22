"""An action does not wait for a background task that never ends; `settle()` still waits for every task."""

import time

import pytest

from ardor import App, Button, State, background
from ardor.effects.effects import deliver
from ardor.testing import Tester


class Feed(State):
    ticks: int = 0
    done: bool = False

    def tick(self, _: int) -> None:
        self.ticks += 1

    def start(self) -> None:
        background(forever, on_progress=Feed.tick)

    def start_short(self) -> None:
        background(short, on_done=Feed.finish)

    def finish(self, _: str) -> None:
        self.done = True


    def pass_on(self) -> None:
        deliver(Feed.slow_finish, "ok")

    def slow_finish(self, _: str) -> None:
        time.sleep(0.05)  # still running when the queue is already empty
        self.done = True


def forever():
    while True:
        time.sleep(0.01)
        yield 1


def short() -> str:
    time.sleep(0.1)
    return "ok"


def view(s: Feed):
    yield Button("Start", on_click=Feed.start)
    yield Button("Short", on_click=Feed.start_short)
    yield Button("Pass on", on_click=Feed.pass_on)


@pytest.fixture
def tester():
    t = Tester(App(Feed(), view))
    yield t
    for key in list(t.session.tasks):  # an endless task would keep the interpreter from exiting
        t.session.cancel_task(key)
    t.close()


def test_click_returns_while_a_generator_never_ends(tester):
    tester.click("Start")
    assert tester.state.ticks > 0


def test_click_still_waits_for_a_task_that_finishes(tester):
    tester.click("Short")
    assert tester.state.done


def test_click_waits_for_a_handler_another_handler_passed_on(tester):
    tester.click("Pass on")
    assert tester.state.done


def test_settle_without_arguments_waits_for_every_task(tester, monkeypatch):
    monkeypatch.setattr("ardor.testing.SETTLE_LIMIT_S", 0.3)
    monkeypatch.setattr("ardor.testing.EVENT_TASKS_S", 0.05)
    tester.click("Start")
    with pytest.raises(TimeoutError):
        tester.settle()
