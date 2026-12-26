"""The session: current state, current tree, event queue and the patch batch.

Transports (native and web) only call `ready`, `event` and `rows`, and receive messages through `transport.send`.
Everything that changes state runs on a single worker thread, one event at a time, in arrival order. `async def`
handlers run on a separate asyncio loop and hand what they changed to the worker thread at each `await`.

Each window (`Screen`) has its own view, transport, tree and handlers; the state is shared.
A state change rebuilds the view of every open window. An event's screen effects go to the window it came from
(`origin`); what does not come from a window (timer, background, menu) goes to the main one.
"""

from __future__ import annotations

import asyncio
import inspect
import logging
import queue
import threading
import traceback
from collections.abc import Callable, Hashable, Sequence
from concurrent.futures import Future, ThreadPoolExecutor
from itertools import count
from typing import TYPE_CHECKING, Any

from .. import desktop
from ..effects.effects import BACK, FORWARD, MAIN, Effects, _current
from ..l10n import activate, using
from ..state import State
from ..terminals import Streams, Terminals
from ..tree import UNSET, Callback, Echo, Node
from .call import Calls, _ItemLink
from .render import Render
from .screen import RowSource, Screen, Transport
from .steps import Async
from .tasks import Tasks

if TYPE_CHECKING:
    from ..app import App

log = logging.getLogger("ardor")
JS_ERROR_MAX = 4000  # characters of a page error that go to the log
_STOP = object()
DIALOG_WORKERS = 2  # threads for file dialogs, apart from the background() pool: busy tasks never delay a dialog


class Session(Calls, Async, Render, Tasks):
    """One running app: its state, its windows and the queue every change goes through."""

    def __init__(self, app: App[Any], transport: Transport) -> None:
        self.app = app
        self.transport = transport
        self.state: State = app.state
        self.page = app.start  # current page (App(pages=...)); None in an app with `view=`
        self.history: list[str] = []
        self.undone: list[str] = []  # pages we went back from: `navigate(1)` redoes them
        self.theme = app.theme
        self.keys = app.keys  # `set_keys` changes them for this session
        self.l10n = app.l10n
        self.ids = count(1)  # one counter: ids never repeat across windows
        frameless = app.frameless and transport.native
        self.screens: dict[str, Screen] = {MAIN: Screen(MAIN, app.view, transport, app.title, frameless)}
        self.origin = MAIN  # the window of the event the queue is handling now
        self.dialogs = count(1)
        self.timers: dict[Any, threading.Event] = {}
        self.tasks: dict[Any, tuple[threading.Event, Future[Any]]] = {}  # key → (dropped?, future)
        self.closed = False
        self.terminals = Terminals()  # decoder and recent output of each `Terminal`, by key
        self.streams = Streams()  # the text `chat_append` added to each streaming `ChatMessage`, by key
        self.keep = False  # `on_close` called `keep_open()`
        self.quitting = False  # `quit_app()`: closing counts even with `keep_open()`
        self.tray_items: tuple[desktop.TrayEntry, ...] | None = None  # the tray menu last handed to the transport
        self.tray_on: bool | None = None  # None: no tray asked yet; False: the transport cannot show one
        self.lock = threading.RLock()
        self.jobs: queue.Queue[Any] = queue.Queue()
        self.executor = ThreadPoolExecutor(app.workers, thread_name_prefix="ardor-bg")
        self.dialog_executor = ThreadPoolExecutor(DIALOG_WORKERS, thread_name_prefix="ardor-dialog")
        self.loop: asyncio.AbstractEventLoop | None = None
        self.started = False
        self.items: dict[int, _ItemLink] = {}  # async list-item handlers in progress, by draft
        self.bases: dict[int, State] = {}  # the state each async draft last saw, to keep what other events wrote
        self.async_tasks: dict[Any, asyncio.Task[Any]] = {}  # async handlers that called `cancellable(key)`
        self._keys_lock = threading.Lock()
        self.slots: dict[Any, list[Any]] = {}  # `post(key=)`: handler and value still waiting in the queue
        self.stopped = False
        app._session = self  # `App.post` finds the session here
        self.pending = 0  # tasks outside the queue (background, async, dialogs); the Tester waits for zero
        self._pending_lock = threading.Lock()
        self.worker = threading.Thread(target=self._work, name="ardor-worker", daemon=True)
        self.worker.start()

    @property
    def tree(self) -> Node | None:
        """The tree mounted in the main window."""
        return self.screens[MAIN].tree

    @property
    def screen(self) -> Screen:
        """The window the current event came from (the main one, if it has already closed)."""
        return self.screens.get(self.origin) or self.screens[MAIN]

    # ------------------------------------------------------------ called by the transports (any thread)

    def submit(self, fn: Callable[..., Any], *args: Any) -> Future[Any]:
        future: Future[Any] = Future()
        self.jobs.put((future, fn, args))
        return future

    def ready(self, window: str = MAIN) -> None:
        self.submit(self._mount, window)

    def event(self, node_id: int | str, name: str, data: Any = None, window: str = MAIN) -> None:
        if name == "js_error":  # sent by the page in --dev only; never reaches a handler
            if self.app.dev and isinstance(data, str):
                text = "".join(c for c in data[:JS_ERROR_MAX] if c.isprintable() or c == "\n")  # no terminal escapes
                log.error("page error (%s): %s", window, text)
            return
        self.submit(self._event, node_id, name, data, window)

    def drop(self, node_id: int | str, paths: list[str], window: str = MAIN) -> None:
        """Files dropped on an area (only the native transport knows the path; the page never sends `drop`)."""
        self.submit(self._drop, node_id, paths, window)

    def window_closed(self, name: str, transport: Transport) -> None:
        """The window `name` closed (frame X or `close_window`): it leaves the list and the views run again. With
        `transport`, one that was opened again under the same name stays."""
        self.submit(self._forget_window, name, transport)

    def rows(self, node_id: int, start: int, end: int) -> dict[str, Any]:
        with self.lock, using(self.l10n):  # ids never repeat across windows: finding the node in any one is enough
            node = next((s.data_nodes[node_id] for s in self.screens.values() if node_id in s.data_nodes), None)
            if not isinstance(node, RowSource):
                return {"rows": [], "count": 0}
            return node.slice_rows(start, end)

    def apply_handler(self, fn: Callable[..., Any], data: Any = UNSET, value: Any = UNSET) -> None:
        """Run a handler outside a page event (native menu, timer). Call through the queue: `submit`."""
        self._apply(Callback(fn, value), data)

    def close(self) -> bool:
        """Run `on_close` through the queue and wait for it. The transports call it when closing the window; returning
        False (the handler called `keep_open()`) cancels the close, and `on_close` runs again on the next attempt."""
        if desktop.hide_to_tray(self):
            return False
        if self.closed or self.app.on_close is None:
            return True
        self.keep = False
        self.submit(self.apply_handler, self.app.on_close).result()
        if self.keep and not self.quitting:
            return False
        self.closed = True
        return True

    def quit(self) -> None:
        """Really close the app: the `on_close`'s `keep_open()` does not count."""
        self.quitting = True
        self.transport.close()

    def post(self, handler: Callable[..., Any], value: Any, key: Hashable | None) -> bool:
        """`App.post`, from any thread: queue the handler like a UI event. With `key`, a post still waiting in the
        queue with that key is replaced (it keeps its place in the queue). `False` once the session stopped."""
        if self.stopped:
            return False
        if key is None:
            self.submit(self.apply_handler, handler, UNSET, value)
            return True
        with self._keys_lock:
            slot = self.slots.get(key)
            if slot is not None:
                slot[:] = [handler, value]
                return True
            slot = self.slots[key] = [handler, value]
        self.submit(self._run_slot, key, slot)
        return True

    def _run_slot(self, key: Hashable, slot: list[Any]) -> None:
        with self._keys_lock:
            del self.slots[key]
            handler, value = slot
        self.apply_handler(handler, UNSET, value)

    def stop(self) -> None:
        self.stopped = True
        self.close()
        for flag in self.timers.values():
            flag.set()
        self.jobs.put(_STOP)
        self.executor.shutdown(wait=False, cancel_futures=True)
        self.dialog_executor.shutdown(wait=False, cancel_futures=True)
        if self.loop is not None:
            self.loop.call_soon_threadsafe(self.loop.stop)

    def _track(self, delta: int) -> None:
        with self._pending_lock:
            self.pending += delta

    def drain(self) -> None:
        """Wait for the queue to empty (tests use it to see the result of an event)."""
        self.submit(lambda: None).result()

    # ------------------------------------------------------------ worker thread

    def _work(self) -> None:
        activate(self.l10n)
        while (job := self.jobs.get()) is not _STOP:
            future, fn, args = job
            self.origin = MAIN
            try:
                with self.lock:
                    result = fn(*args)
            except Exception as exc:  # an error must not stop the queue
                self._report(exc)
                future.set_exception(exc)
            else:
                future.set_result(result)
            finally:
                self.jobs.task_done()  # `idle()` counts a job until it ends, not until it leaves the queue

    def idle(self) -> bool:
        """No job waiting or running."""
        return self.jobs.unfinished_tasks == 0

    def _show(self, screen: Screen, tree: Node) -> None:
        screen.tree = tree
        config = self.app.page_config(self.theme) | {"title": screen.title, "keys": sorted(self.keys)}
        config |= {"l10n": self.l10n.to_json()}
        screen.transport.send({"op": "mount", "tree": tree.to_json(), **config})

    def reload(self, app: App[Any], state: State, *, restarted: bool) -> bool:
        """Swap the app (and state) for a reloaded one and rebuild the windows. A broken new view rolls back."""
        main = self.screens[MAIN]
        before = (self.app, self.state, self.page, self.history, main.view, main.tree, main.lazy_cache)
        self.app, self.state, main.view, main.tree, main.lazy_cache = app, state, app.view, None, {}
        self.l10n = app.l10n
        self.keys = app.keys
        app._session = self
        main.title = app.title
        if restarted or self.page not in app.pages:
            self.page, self.history = app.start, []
            self.undone.clear()
        tree = self._render_tree(main)
        if tree is None:  # the view's error already went to the screen
            self.app, self.state, self.page, self.history, main.view, main.tree, main.lazy_cache = before
            return False
        self._show(main, tree)
        for screen in [s for s in self.screens.values() if s is not main]:
            if screen.name not in app.windows:
                self.close_window(screen.name)  # the window left App(windows=...)
                continue
            screen.view, screen.tree, screen.lazy_cache = app.windows[screen.name], None, {}
            if (other := self._render_tree(screen)) is not None:
                self._show(screen, other)
        if restarted and app.on_start is not None:
            self._apply(Callback(app.on_start), UNSET)
        return True

    def notify(self, text: str, description: str | None = None, tone: str = "default") -> None:
        """A toast that does not come from a handler (the library's own notices)."""
        toast = {"text": text, "tone": tone, "description": description, "duration": 8 if tone == "destructive" else 3}
        self.transport.send({"op": "patch", "patches": [["toast", toast]]})

    def _mount(self, window: str = MAIN) -> None:
        screen = self.screens.get(window)
        if screen is None:
            return  # the window closed before the page was ready
        screen.tree, screen.lazy_cache = None, {}
        tree = self._render_tree(screen, first=True)
        if tree is None:
            return
        self._show(screen, tree)
        if window == MAIN and not self.started:
            self.started = True
            desktop.sync_tray(self)
            if self.app.on_start is not None:
                self._apply(Callback(self.app.on_start), UNSET)

    def _drop(self, node_id: int | str, paths: list[str], window: str = MAIN) -> None:
        screen = self.screens.get(window)
        callback = screen.handlers.get(node_id, {}).get("drop") if screen else None
        if callback is not None:
            self.origin = window
            self._apply(callback, list(paths))

    def _event(self, node_id: int | str, name: str, data: Any, window: str = MAIN) -> None:
        screen = self.screens.get(window)
        if name == "drop" or screen is None:
            return  # the page only reports what the browser knows; the file path comes from the transport, via `drop()`
        self.origin = window
        if node_id == "app":
            if name == "nav" and data in (BACK, FORWARD):  # mouse back and forward buttons
                self.go(data)
                return
            callback = self.keys.get(data) if name == "key" else None
            if callback is not None:
                self._apply(Callback(callback), UNSET)
            return
        callback = screen.handlers.get(node_id, {}).get(name)
        if callback is None:
            return
        node = screen.data_nodes.get(node_id) if isinstance(node_id, int) else None
        if node is not None:
            data = node.transform_event(name, data)
        if isinstance(node_id, str):
            screen.handlers.pop(node_id, None)  # dialogs answer only once
        if callback.fn is not None:
            self._apply(callback, data, self._echo_after(screen, node_id, data, callback.echo))

    def _echo_after(self, screen: Screen, node_id: int | str, sent: Any, when: Echo) -> Callable[[bool], None] | None:
        """What runs when the handler ends. An `async def` that ends after a newer event of the field stays quiet."""
        if not when or not isinstance(node_id, int):
            return None
        turn = screen.turns[node_id] = object()

        def ended(_ok: bool) -> None:
            if screen.turns.get(node_id) is turn:
                del screen.turns[node_id]
                self._echo(screen, node_id, sent, when)

        return ended

    def _echo(self, screen: Screen, node_id: int, sent: Any, when: Echo) -> None:
        """Tell the page what Python holds when it differs from what the page sent. The diff cannot: a clamp or a
        refusal that lands on the previous state changes nothing there."""
        node = screen.echo_nodes.get(node_id)
        if node is None:
            return  # it left the screen
        shown = node.props.get(node.held)
        if (list(shown) if isinstance(shown, tuple) else shown) == sent or (when == "leave" and shown == ""):
            return  # a text field with nothing in the state (a search that keeps no text) is not emptied
        patch = ["echo", node_id, node.held, shown, *([True] if when == "leave" else [])]
        screen.transport.send({"op": "patch", "patches": [patch]})

    # ------------------------------------------------------------ running a handler

    def _apply(self, callback: Callback, data: Any, on_end: Callable[[bool], None] | None = None) -> None:
        """Runs a handler. `on_end(ok)` is called when it really ended: after its commit, or, for an `async def`,
        when its last step ran; `ok` is False if it raised or was cancelled."""
        effects = self._effects()
        draft = self.state.draft()
        token = _current.set(effects)
        try:
            result = self._call(callback, data, draft)
        except Exception as exc:
            self._report(exc)  # draft and effects discarded: the state stays as it was
            if on_end:
                on_end(False)
            return
        finally:
            _current.reset(token)
        if inspect.iscoroutine(result):
            self._start_async(result, draft, on_end)  # the body only starts running on the async loop
            return
        self._commit(result.freeze() if isinstance(result, State) else draft.freeze(), effects)
        if on_end:
            on_end(True)

    def _commit(self, new_state: State, effects: Effects) -> None:
        # patches go out before actions: an action that also sends patches (navigate, open_window) starts from the
        # tree already sent, and a failing action does not leave the screen behind the state
        changed = new_state != self.state
        self.state = new_state
        self.origin = effects.window
        self._refresh(effects.patches, render=changed)
        for action in effects.actions:
            action(self)
        if changed:
            desktop.sync_tray(self)

    def _refresh(self, effect_patches: Sequence[list[Any]] = (), *, render: bool = True) -> None:
        """Rebuild the view of each mounted window and send each what changed; effects go to the event's window."""
        target = self.screen
        for screen in list(self.screens.values()):
            patches = self._rerender(screen) if render and screen.tree is not None else []
            if screen is target:
                patches.extend(effect_patches)
            if patches:
                screen.transport.send({"op": "patch", "patches": patches})

    def _error_text(self, exc: BaseException) -> str:
        return f"{type(exc).__name__}: {exc}" if self.app.dev else "Something went wrong"

    def _report(self, exc: BaseException) -> None:
        log.error("app error:\n%s", "".join(traceback.format_exception(exc)))
        text = self._error_text(exc)
        self.screen.transport.send(
            {"op": "patch", "patches": [["toast", {"text": text, "tone": "destructive", "duration": 8}]]}
        )
