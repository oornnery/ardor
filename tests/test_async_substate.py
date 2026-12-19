"""Handler `async def` de um sub-estado grava a cada `await`, como na classe raiz."""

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
    time.sleep(0.05)  # o handler está parado no await
    t.session.submit(t.session.apply_handler, Root.bump).result()
    t.settle()
    assert t.state.job.steps == 2
    assert t.state.job.deep.done == 2  # sub-sub-estado também
    assert t.state.other == 1  # o evento entre os awaits não se perdeu
    assert t.texts() == ["2/2/1"]
    t.close()


def test_async_handler_error_in_substate_keeps_state_committed_so_far():
    t = Tester(App(Root(), view))
    t.session.submit(t.session.apply_handler, Job.fail).result()
    t.settle()
    assert t.state.job.steps == 99  # gravado no await, como na raiz
    assert t.toasts  # e o erro apareceu
    t.close()
