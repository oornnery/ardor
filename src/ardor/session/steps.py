"""`async def` handlers: they run on their own asyncio loop and commit the draft at each `await`."""

from __future__ import annotations

import asyncio
import threading
from collections.abc import Callable, Coroutine, Generator
from typing import TYPE_CHECKING, Any

from ..effects.effects import Effects, _current
from ..state import State, field_names, write_path
from .call import _rebase_into

if TYPE_CHECKING:
    from .session import Session


def _keep_others(draft: State, base: State, current: State) -> None:
    """Before an async handler commits: a field it did not write takes what other events wrote since its last await."""
    for name in field_names(current):
        mine, was, now = draft.__dict__.get(name), base.__dict__.get(name), current.__dict__[name]
        if now is was:
            continue
        if isinstance(mine, State) and not mine.is_frozen and isinstance(was, State) and isinstance(now, State):
            _keep_others(mine, was, now)
        elif mine is was or mine == was:
            draft.__dict__[name] = now


class Async:
    """The `Session` part that drives async handlers."""

    def _start_async(
        self: Session, coro: Coroutine[Any, Any, Any], draft: State, on_end: Callable[[bool], None] | None = None
    ) -> None:
        if self.loop is None:
            self.loop = asyncio.new_event_loop()
            threading.Thread(target=self.loop.run_forever, name="ardor-async", daemon=True).start()
        self._track(1)
        future = asyncio.run_coroutine_threadsafe(self._drive(coro, draft, self.origin, on_end), self.loop)
        future.add_done_callback(lambda _: self._track(-1))

    def _call_in_worker(self: Session, fn: Callable[..., Any], *args: Any) -> Any:
        """Run on the queue thread and wait (from the async loop): keeps one event at a time."""
        return self.submit(fn, *args).result()

    async def _drive(
        self: Session,
        coro: Coroutine[Any, Any, Any],
        draft: State,
        window: str,
        on_end: Callable[[bool], None] | None = None,
    ) -> None:
        ok = False
        try:
            await _Steps(self, coro, draft, window)
            ok = True
        except Exception as exc:
            coro.close()
            self._call_in_worker(self._report, exc)
        finally:
            if on_end:
                self.submit(on_end, ok)
            self.items.pop(id(draft), None)
            self.bases.pop(id(draft), None)
            with self._keys_lock:
                for key in [k for k, task in self.async_tasks.items() if task is asyncio.current_task()]:
                    del self.async_tasks[key]

    def _commit_draft(self: Session, draft: State, effects: Effects) -> None:
        if (base := self.bases.get(id(draft))) is not None and type(base) is type(self.state):
            _keep_others(draft, base, self.state)
        if link := self.items.get(id(draft)):
            link.last = link.target.snapshot()
            write_path(draft, link.path, link.last)
        self._commit(draft.snapshot(), effects)

    def _rebase(self: Session, draft: State) -> None:
        """After the await, the draft reflects the current state (other events may have changed something)."""
        _rebase_into(draft, self.state)
        self.bases[id(draft)] = self.state
        if link := self.items.get(id(draft)):
            link.follow(draft)


class _Steps:
    """Run the handler's coroutine inside an asyncio Task and commit the state at each `await`.

    Passes each `yield` of the coroutine on to the Task (futures, sleep and cancellation work as usual); before
    passing it on, commits the draft and shows it on screen; when it returns, the draft reflects the current state.
    """

    def __init__(self, session: Session, coro: Coroutine[Any, Any, Any], draft: State, window: str) -> None:
        self.session, self.coro, self.draft, self.window = session, coro, draft, window

    def __await__(self) -> Generator[Any, Any]:
        session, draft = self.session, self.draft
        value: Any = None
        error: BaseException | None = None
        session._call_in_worker(session._rebase, draft)  # events that ran since the draft was made are not lost
        while True:
            effects = session._effects(self.window)
            token = _current.set(effects)
            try:
                yielded = self.coro.throw(error) if error is not None else self.coro.send(value)
            except StopIteration:
                session._call_in_worker(session._commit_draft, draft, effects)
                return
            except asyncio.CancelledError:  # `cancel(key)`: what a `finally:` wrote is kept, the rest is not run
                session._call_in_worker(session._commit_draft, draft, effects)
                raise
            finally:
                _current.reset(token)
            session._call_in_worker(session._commit_draft, draft, effects)
            value, error = None, None
            try:
                value = yield yielded
            except BaseException as exc:  # cancellation and errors go back into the coroutine
                error = exc
            session._call_in_worker(session._rebase, draft)
