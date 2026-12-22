"""Effects that need the session: theme, locale, dialogs, page jobs, background tasks, timers, file dialogs."""

from __future__ import annotations

import asyncio
import inspect
import threading
from collections.abc import Callable, Hashable, Mapping
from concurrent.futures import Future
from typing import TYPE_CHECKING, Any

from ..l10n import L10n, Locale, activate
from ..labels.labels import Label, check_keys
from ..tree import UNSET, Callback

if TYPE_CHECKING:
    from .session import Session


class Tasks:
    """The `Session` part that the effects call."""

    def set_theme(self: Session, mode: str) -> None:
        """The theme applies to all windows."""
        self.theme = mode
        for screen in list(self.screens.values()):
            screen.transport.send({"op": "patch", "patches": [["theme", mode]]})

    def set_keys(self: Session, keys: dict[str, Callable[..., Any]]) -> None:
        """New `keys=` shortcuts (the menu's stay) for all windows."""
        self.keys = self.app.menu_keys | keys
        for screen in list(self.screens.values()):
            screen.transport.send({"op": "patch", "patches": [["keys", sorted(self.keys)]]})

    def set_locale(self: Session, locale: Locale, labels: Mapping[str, Label] | None = None) -> None:
        """A new locale applies to all windows: the views run again and each page mounts anew."""
        self.l10n = L10n.build(locale, self.app.labels if labels is None else check_keys(labels))
        activate(self.l10n)
        self.app.prefs.remember_locale(self.l10n.locale)
        for screen in list(self.screens.values()):
            before = screen.tree, screen.lazy_cache
            screen.tree, screen.lazy_cache = None, {}
            if (tree := self._render_tree(screen)) is not None:
                self._show(screen, tree)
            else:  # the view failed (reported): the screen stays mounted as it was
                screen.tree, screen.lazy_cache = before

    def open_dialog(self: Session, kind: str, props: dict[str, Any], answers: dict[str, tuple[Any, Any]]) -> None:
        dialog_id = f"dialog-{next(self.dialogs)}"
        screen = self.screen
        screen.handlers[dialog_id] = {name: Callback(fn, value) for name, (fn, value) in answers.items()}
        screen.transport.send({"op": "patch", "patches": [["dialog", {"id": dialog_id, "kind": kind, **props}]]})

    def run_in_page(self: Session, op: str, props: dict[str, Any], answer: Callback | None = None) -> None:
        """Gives the page a job (a patch `op`). `answer` handles, once, what the page sends back for it: only the id
        Python made for this job is accepted, as an event named `done`."""
        if answer is not None:
            job_id = f"{op}-{next(self.dialogs)}"
            self.screen.handlers[job_id] = {"done": answer}
            props = {**props, "id": job_id}
        self.screen.transport.send({"op": "patch", "patches": [[op, props]]})

    def run_background(
        self: Session,
        fn: Callable[..., Any],
        args: tuple[Any, ...],
        on_done: Callable[..., Any] | None,
        on_error: Callable[..., Any] | None,
        on_progress: Callable[..., Any] | None,
        key: Any,
    ) -> None:
        dropped = threading.Event()  # `cancel(key)`: whatever the task produces from here on is discarded

        def run() -> Any:
            if not inspect.isgeneratorfunction(fn):
                return fn(*args)
            gen = fn(*args)
            while not dropped.is_set():
                try:
                    value = next(gen)
                except StopIteration as stop:
                    return stop.value
                if on_progress is not None and not dropped.is_set():
                    self.submit(self._apply, Callback(on_progress), value)
            gen.close()
            return None

        def done(future: Future[Any]) -> None:
            self._track(-1)
            if self.tasks.get(key, (None,))[0] is dropped:
                self.tasks.pop(key, None)  # cancel() may have removed the key on another thread
            if future.cancelled() or dropped.is_set():
                return
            exc = future.exception()
            if exc is not None:
                if on_error is None:
                    self.submit(self._report, exc)
                else:
                    self.submit(self._apply, Callback(on_error), exc)
            elif on_done is not None:
                self.submit(self._apply, Callback(on_done), future.result())

        self._track(1)
        self.cancel_task(key)
        future = self.executor.submit(run)
        self.tasks[key] = (dropped, future)
        future.add_done_callback(done)

    def cancel_task(self: Session, key: Any) -> None:
        task = self.tasks.pop(key, None)
        if task is not None:
            task[0].set()
            task[1].cancel()
        self._cancel_async(self.async_tasks.pop(key, None))

    def track_async(self: Session, key: Hashable, task: asyncio.Task[Any]) -> None:
        """`cancellable(key)`: `cancel(key)` will cancel this async handler; another with the key is cancelled now."""
        with self._keys_lock:
            old = self.async_tasks.get(key)
            self.async_tasks[key] = task
        if old is not task:
            self._cancel_async(old)

    def _cancel_async(self: Session, task: asyncio.Task[Any] | None) -> None:
        if task is not None and self.loop is not None:
            self.loop.call_soon_threadsafe(task.cancel)

    def set_timer(self: Session, handler: Callable[..., Any], seconds: float | None) -> None:
        old = self.timers.pop(handler, None)
        if old is not None:
            old.set()
        if seconds is None:
            return
        stop = threading.Event()
        self.timers[handler] = stop

        def tick() -> None:
            while not stop.wait(seconds):
                self.submit(self._apply, Callback(handler), UNSET)

        threading.Thread(target=tick, name="ardor-timer", daemon=True).start()

    def file_dialog(self: Session, kind: str, on_pick: Callable[..., Any], options: dict[str, Any]) -> None:
        transport = self.screen.transport  # the dialog opens over the event's window

        def ask() -> None:
            try:
                result = transport.file_dialog(kind, options)
            except NotImplementedError as exc:
                self.submit(self._report, exc)
                return
            finally:
                self._track(-1)
            if result:
                finish = getattr(transport, "dialog_done", None)  # --web: the written file becomes a download
                end = (lambda ok: finish(self, kind, result, ok)) if finish else None
                self.submit(self._apply, Callback(on_pick), result, end)

        self._track(1)
        self.dialog_executor.submit(ask)
