"""A sub-state `async def` handler writes at each `await`, as in the root class."""

import asyncio
import time

from ardor import App, Column, State, Text
from ardor.testing import Tester


class Deep(State):
    done: int = 0


class Job(State):
    steps: int = 0
    deep: Deep = Deep()

    async def run(self) -> None:
        self.steps = 1
        await asyncio.sleep(0.15)
        self.steps += 1
        self.deep.done = self.steps

    async def fail(self) -> None:
        self.steps = 99
        await asyncio.sleep(0)
        raise RuntimeError("falhou")


class Root(State):
    job: Job = Job()
    other: int = 0

    def bump(self) -> None:
        self.other += 1


def view(s: Root):
    with Column():
        yield Text(f"{s.job.steps}/{s.job.deep.done}/{s.other}")


def test_async_handler_in_substate_commits_each_await_and_keeps_other_events():
    t = Tester(App(Root(), view))
    t.session.submit(t.session.apply_handler, Job.run).result()
    time.sleep(0.05)  # the handler is parked at the await
    t.session.submit(t.session.apply_handler, Root.bump).result()
    t.settle()
    assert t.state.job.steps == 2
    assert t.state.job.deep.done == 2  # sub-sub-state too
    assert t.state.other == 1  # the event between the awaits was not lost
    assert t.texts() == ["2/2/1"]
    t.close()


def test_async_handler_error_in_substate_keeps_state_committed_so_far():
    t = Tester(App(Root(), view))
    t.session.submit(t.session.apply_handler, Job.fail).result()
    t.settle()
    assert t.state.job.steps == 99  # written at the await, as in the root
    assert t.toasts  # and the error showed up
    t.close()


class Task(State):
    name: str = ""
    saved: int = 0

    async def save(self) -> None:
        self.saved = 1
        await asyncio.sleep(0.15)
        self.saved += 1

    def rename(self) -> None:
        self.name += "!"


class Board(State):
    tasks: tuple[Task, ...] = (Task(name="a"), Task(name="b"), Task(name="c"))

    def drop_first(self) -> None:
        self.tasks = self.tasks[1:]

    def clear(self) -> None:
        self.tasks = ()


def board_view(s: Board):
    yield Text(" ".join(f"{t.name}{t.saved}" for t in s.tasks))


def run_on_item(change) -> Tester:
    t = Tester(App(Board(), board_view))
    t.session.submit(t.session.apply_handler, t.state.tasks[1].save).result()
    time.sleep(0.05)  # parked at the await, with the first step already written
    assert t.texts() == ["a0 b1 c0"]
    change(t)
    t.settle()
    return t


def test_async_handler_of_a_list_item_commits_each_await():
    t = run_on_item(lambda t: None)
    assert t.texts() == ["a0 b2 c0"]
    t.close()


def test_async_item_handler_follows_the_item_when_the_list_shifts():
    t = run_on_item(lambda t: t.session.submit(t.session.apply_handler, Board.drop_first).result())
    assert t.texts() == ["b2 c0"]  # found by identity, not by index
    t.close()


def test_async_item_handler_keeps_another_event_on_the_same_item():
    t = run_on_item(lambda t: t.session.submit(t.session.apply_handler, t.state.tasks[1].rename).result())
    assert t.texts() == ["a0 b!2 c0"]
    t.close()


def test_async_item_handler_stops_with_an_error_when_the_item_is_gone():
    t = run_on_item(lambda t: t.session.submit(t.session.apply_handler, Board.clear).result())
    assert t.state.tasks == ()
    assert t.toasts
    t.close()
