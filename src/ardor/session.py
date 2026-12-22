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
import os
import queue
import threading
import traceback
from collections.abc import Callable, Coroutine, Generator, Hashable, Mapping, Sequence
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, field
from functools import cache
from itertools import count
from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol

from . import desktop, media
from .effects.effects import BACK, FORWARD, MAIN, Effects, Frame, _current, _frame, _route
from .l10n import L10n, Locale, activate, using
from .labels.labels import Label, check_keys
from .state import State, field_names, find_path, read_path, write_path
from .terminals import Streams, Terminals
from .tree import UNSET, Args, Callback, Node, build, diff, iter_nodes

if TYPE_CHECKING:
    from .app import App

log = logging.getLogger("ardor")
JS_ERROR_MAX = 4000  # characters of a page error that go to the log
_STOP = object()
DIALOG_WORKERS = 2  # threads for file dialogs, apart from the background() pool: busy tasks never delay a dialog


class Transport(Protocol):
    native: bool  # system window: `frameless` only works with it

    def send(self, message: dict[str, Any]) -> None: ...
    def window(self, action: str, arg: Any) -> None: ...
    def file_dialog(self, kind: str, options: dict[str, Any]) -> Any: ...
    def open_window(self, session: Session, name: str, options: dict[str, Any]) -> Transport: ...
    def close(self) -> None: ...
    def open_path(self, path: str, *, reveal: bool) -> None: ...
    def media_url(self, path: Path) -> str: ...
    def notify(self, session: Session, note: desktop.Notice, on_click: Callable[..., Any] | None) -> None: ...
    def set_tray(self, session: Session, tray: desktop.Tray, items: tuple[desktop.TrayEntry, ...]) -> None: ...


@dataclass(eq=False)
class Screen:
    """An open window: its view, its transport and what was mounted in it (the state is the session's)."""

    name: str
    view: Callable[..., Any]
    transport: Transport
    title: str
    frameless: bool = False
    tree: Node | None = None
    handlers: dict[int | str, dict[str, Callback]] = field(default_factory=dict)
    data_nodes: dict[int, Node] = field(default_factory=dict)
    echo_nodes: dict[int, Node] = field(default_factory=dict)  # nodes with an `echo` event, by id
    lazy_cache: dict[Any, Node] = field(default_factory=dict)
    tables: dict[int, tuple[Any, int]] = field(default_factory=dict)  # tree.TableRows by id
    rows_kept: list[Any] = field(default_factory=list)


@cache
def _positional_count(fn: Callable[..., Any]) -> int:
    """How many positional arguments the handler takes (decides whether it receives the event value)."""
    try:
        params = inspect.signature(fn).parameters.values()
    except TypeError, ValueError:
        return 2
    if any(p.kind is p.VAR_POSITIONAL for p in params):
        return 99
    return sum(p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD) and p.default is p.empty for p in params)


def _owner(fn: Callable[..., Any]) -> type | None:
    """The class where the handler was defined (`Settings.toggle` → Settings), to find the right sub-state."""
    qualname = getattr(fn, "__qualname__", "")
    module = inspect.getmodule(fn)
    if "." not in qualname or module is None or "<locals>" in qualname:
        return None  # shortcut: handlers defined inside functions run on the root
    obj: Any = module
    for part in qualname.split(".")[:-1]:
        obj = getattr(obj, part, None)
    return obj if isinstance(obj, type) and issubclass(obj, State) else None


def _rebase_into(draft: State, current: State) -> None:
    """Copy the current state into the draft, keeping the sub-drafts the handler still holds."""
    for name in field_names(current):
        value = current.__dict__[name]
        mine = draft.__dict__.get(name)
        if isinstance(mine, State) and not mine.is_frozen and isinstance(value, State):
            _rebase_into(mine, value)
        else:
            draft.__dict__[name] = value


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


def _attach(draft: State, path: tuple[str | int, ...], target: State) -> None:
    """Put the async handler's sub-draft inside the root draft (which `_Steps` commits at each `await`)."""
    node = draft
    for name in path[:-1]:
        node = getattr(node, str(name))  # reading a frozen sub-state from a draft already makes it a draft
    node.__dict__[str(path[-1])] = target


@dataclass(eq=False)
class _ItemLink:
    """Async handler of a list item (tuple): the item's draft, where it is and the last committed version.

    A tuple holds no draft, so the item is written back to the path at each `await` and found again afterwards
    by identity (another event may have touched the list in between).
    """

    path: tuple[str | int, ...]
    target: State
    last: State
    size: int  # of the list the item is in

    def follow(self, draft: State) -> None:
        """After the `await`: find the item again, or raise if it left the list."""
        if (path := find_path(draft, self.last)) is not None:
            self.path = path
            return
        try:  # replaced by another event: what is in the same place counts, if the list kept its size
            items, item = read_path(draft, self.path[:-1]), read_path(draft, self.path)
        except IndexError, KeyError, AttributeError:
            items, item = (), None
        if len(items) != self.size or type(item) is not type(self.last):
            raise LookupError(f"{type(self.last).__name__}: the async handler's item is no longer in the state")
        _rebase_into(self.target, item)
        self.last = item


class Session:
    def __init__(self, app: App[Any], transport: Transport) -> None:
        self.app = app
        self.transport = transport
        self.state: State = app.state
        self.page = app.start  # current page (App(pages=...)); None in an app with `view=`
        self.history: list[str] = []
        self.undone: list[str] = []  # pages we went back from: `navigate(1)` redoes them
        self.theme = app.theme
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

    def window_closed(self, name: str) -> None:
        """The window `name` closed (frame X or `close_window`): it leaves the list and the views run again."""
        self.submit(self._forget_window, name)

    def rows(self, node_id: int, start: int, end: int) -> dict[str, Any]:
        with self.lock, using(self.l10n):  # ids never repeat across windows: finding the node in any one is enough
            node = next((s.data_nodes[node_id] for s in self.screens.values() if node_id in s.data_nodes), None)
            if node is None or not hasattr(node, "slice_rows"):
                return {"rows": [], "count": 0}
            return node.slice_rows(start, end)  # ty: ignore[not-callable]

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

    def _show(self, screen: Screen, tree: Node) -> None:
        screen.tree = tree
        config = self.app.page_config(self.theme) | {"title": screen.title}
        config |= {"l10n": self.l10n.to_json()}
        screen.transport.send({"op": "mount", "tree": tree.to_json(), **config})

    def reload(self, app: App[Any], state: State, *, restarted: bool) -> bool:
        """Swap the app (and state) for a reloaded one and rebuild the windows. A broken new view rolls back."""
        main = self.screens[MAIN]
        before = (self.app, self.state, self.page, self.history, main.view, main.tree, main.lazy_cache)
        self.app, self.state, main.view, main.tree, main.lazy_cache = app, state, app.view, None, {}
        self.l10n = app.l10n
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
        tree = self._render_tree(screen)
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
            callback = self.app.keys.get(data) if name == "key" else None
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
            self._apply(callback, data)
        if callback.echo:
            self._echo(screen, node_id, data)

    def _echo(self, screen: Screen, node_id: int | str, sent: Any) -> None:
        """Tell the page what Python holds when it differs from what the page sent. The diff cannot: a clamp that
        lands on the previous state changes nothing there."""
        node = screen.echo_nodes.get(node_id) if isinstance(node_id, int) else None
        shown = node.props.get("value") if node is not None else None
        if shown is not None and (list(shown) if isinstance(shown, tuple) else shown) != sent:
            screen.transport.send({"op": "patch", "patches": [["echo", node_id, "value", shown]]})

    # ------------------------------------------------------------ running a handler

    def _target(self, fn: Callable[..., Any], draft: State) -> tuple[State, tuple[str | int, ...]]:
        """The state the handler runs on: the root, its class's sub-state, or the instance of `item.toggle`."""
        instance = getattr(fn, "__self__", None)
        if isinstance(instance, State):
            if instance is self.state:
                return draft, ()
            path = find_path(draft, instance)  # by identity: the exact item of that list row
            if path is None:
                raise LookupError(
                    f"{getattr(fn, '__qualname__', fn)}: this {type(instance).__name__} is no longer in the state"
                )
        else:
            owner = _owner(fn)
            if owner is None or isinstance(draft, owner):
                return draft, ()
            path = find_path(draft, owner)
            if path is None:
                raise LookupError(f"{getattr(fn, '__qualname__', fn)}: there is no {owner.__name__} in the app state")
        return read_path(draft, path).draft(), path

    def _call(self, callback: Callback, data: Any, draft: State) -> Any:
        fn = getattr(callback.fn, "__func__", callback.fn)
        target, path = self._target(callback.fn, draft)
        args = [] if callback.value is UNSET else [callback.value]
        if data is not UNSET:
            cleaned = callback.clean(data) if callback.clean else data
            args.extend(cleaned if isinstance(cleaned, Args) else [cleaned])
        result = fn(target, *args[: max(_positional_count(fn) - 1, 0)])
        if not path:
            return result
        if inspect.iscoroutine(result):
            if any(isinstance(step, int) for step in path):
                items = read_path(draft, path[:-1])
                self.items[id(draft)] = _ItemLink(path, target, read_path(draft, path), len(items))
            else:
                _attach(draft, path, target)  # the sub-state stays in the root draft: each await commits there
            return result
        write_path(draft, path, (result if isinstance(result, State) else target).freeze())
        return None

    def _apply(self, callback: Callback, data: Any) -> None:
        effects = self._effects()
        draft = self.state.draft()
        token = _current.set(effects)
        try:
            result = self._call(callback, data, draft)
        except Exception as exc:
            self._report(exc)  # draft and effects discarded: the state stays as it was
            return
        finally:
            _current.reset(token)
        if inspect.iscoroutine(result):
            self._start_async(result, draft)  # the body only starts running on the async loop
            return
        self._commit(result.freeze() if isinstance(result, State) else draft.freeze(), effects)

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

    # ------------------------------------------------------------ build and compare

    def _effects(self, window: str | None = None) -> Effects:
        window = window or self.origin
        return Effects(
            pages=tuple(self.app.pages),
            page=self.page,
            window=window,
            windows=frozenset(self.screens),
            media=self.media_url,
            uploads=getattr(self.transport, "uploads", None),
        )

    def media_url(self, path: str | os.PathLike[str]) -> str:
        """The URL the page uses for a file in `App(media=...)`; `ValueError` for any other."""
        return self.transport.media_url(media.resolve(path, self.app.media))

    def _build(self, screen: Screen) -> tuple[Node, Any]:
        route = _route.set((self.page, self.app.pages[self.page]) if self.page is not None else None)
        frame = _frame.set(Frame(screen.name, screen.title, screen.frameless, frozenset(self.screens), self.media_url))
        try:
            return build(screen.view, self.state, screen.lazy_cache, screen.tables)
        finally:
            _frame.reset(frame)
            _route.reset(route)

    def go(self, page: str | int) -> None:
        """Switch page (`navigate`): remember the previous one for `-1` and send only what changed on screen."""
        if page in (BACK, FORWARD):
            source, sink = (self.history, self.undone) if page == BACK else (self.undone, self.history)
            if not source:
                return
            target = source.pop()
            if self.page is not None:
                sink.append(self.page)
        elif page == self.page:
            return
        else:
            target = str(page)
            if target not in self.app.pages:
                raise ValueError(f"navigate({page!r}): unknown page ({', '.join(self.app.pages)})")
            if self.page is not None:
                self.history.append(self.page)
            self.undone.clear()
        self.page = target
        self._refresh()

    def _render_tree(self, screen: Screen) -> Node | None:
        try:
            tree, builder = self._build(screen)
        except Exception as exc:
            self._report(exc)  # the previous screen stays
            return None
        screen.lazy_cache, screen.tables, screen.rows_kept = builder.lazy_next, builder.tables_next, builder.rows_kept
        if screen.tree is None:
            self._assign_all(tree)
        self._index(screen, tree)
        return tree

    def _assign_all(self, tree: Node) -> None:
        for node in iter_nodes(tree):
            node.id = next(self.ids)

    def _rerender(self, screen: Screen) -> list[list[Any]]:
        old = screen.tree
        try:
            tree, builder = self._build(screen)
        except Exception as exc:
            self._report(exc)
            return []
        patches: list[list[Any]] = []
        if old is None:
            self._assign_all(tree)
        else:
            diff(old, tree, self.ids, patches)
        screen.lazy_cache, screen.tables, screen.rows_kept = builder.lazy_next, builder.tables_next, builder.rows_kept
        screen.tree = tree
        self._index(screen, tree)
        return patches

    def _index(self, screen: Screen, tree: Node) -> None:
        screen.handlers = {k: v for k, v in screen.handlers.items() if isinstance(k, str)}  # dialogs stay
        screen.data_nodes, screen.echo_nodes = {}, {}
        for node in iter_nodes(tree):
            if node.events:
                screen.handlers[node.id] = node.events
                if any(callback.echo for callback in node.events.values()):
                    screen.echo_nodes[node.id] = node
            if node.data is not None:
                screen.data_nodes[node.id] = node

    # ------------------------------------------------------------ several windows

    def open_window(self, name: str, title: str, size: tuple[int, int], frameless: bool) -> None:
        """`open_window`: create the window through the transport; it mounts when its page calls `ready`."""
        if name in self.screens:
            self.screens[name].transport.window("focus", None)
            return
        view = self.app.windows.get(name)
        if view is None:
            known = ", ".join(self.app.windows) or "the app has no windows="
            raise ValueError(f"open_window({name!r}): unknown window ({known})")
        options = {"title": title, "size": size, "frameless": frameless, "theme": self.theme}
        transport = self.transport.open_window(self, name, options)
        self.screens[name] = Screen(name, view, transport, title, frameless and transport.native)
        self._refresh()  # `window_open(name)` changed in the other windows

    def close_window(self, name: str) -> None:
        """`close_window`: closing the main window closes the app (and the other windows with it)."""
        if name == MAIN:
            self.quit()
            return
        screen = self.screens.get(name)
        if screen is not None:
            screen.transport.close()
            self._forget_window(name)

    def close_windows(self) -> None:
        """Close the extra windows (the main one closed). Called by the transport, from any thread."""
        self.submit(self._close_extras)

    def _close_extras(self) -> None:
        for name in [n for n in self.screens if n != MAIN]:
            self.close_window(name)

    def _forget_window(self, name: str) -> None:
        if name != MAIN and self.screens.pop(name, None) is not None:
            self._refresh()

    # ------------------------------------------------------------ async

    def _start_async(self, coro: Coroutine[Any, Any, Any], draft: State) -> None:
        if self.loop is None:
            self.loop = asyncio.new_event_loop()
            threading.Thread(target=self.loop.run_forever, name="ardor-async", daemon=True).start()
        self._track(1)
        future = asyncio.run_coroutine_threadsafe(self._drive(coro, draft, self.origin), self.loop)
        future.add_done_callback(lambda _: self._track(-1))

    def _call_in_worker(self, fn: Callable[..., Any], *args: Any) -> Any:
        """Run on the queue thread and wait (from the async loop): keeps one event at a time."""
        return self.submit(fn, *args).result()

    async def _drive(self, coro: Coroutine[Any, Any, Any], draft: State, window: str) -> None:
        try:
            await _Steps(self, coro, draft, window)
        except Exception as exc:
            coro.close()
            self._call_in_worker(self._report, exc)
        finally:
            self.items.pop(id(draft), None)
            self.bases.pop(id(draft), None)
            with self._keys_lock:
                for key in [k for k, task in self.async_tasks.items() if task is asyncio.current_task()]:
                    del self.async_tasks[key]

    def _commit_draft(self, draft: State, effects: Effects) -> None:
        if (base := self.bases.get(id(draft))) is not None and type(base) is type(self.state):
            _keep_others(draft, base, self.state)
        if link := self.items.get(id(draft)):
            link.last = link.target.snapshot()
            write_path(draft, link.path, link.last)
        self._commit(draft.snapshot(), effects)

    def _rebase(self, draft: State) -> None:
        """After the await, the draft reflects the current state (other events may have changed something)."""
        _rebase_into(draft, self.state)
        self.bases[id(draft)] = self.state
        if link := self.items.get(id(draft)):
            link.follow(draft)

    # ------------------------------------------------------------ effects that need the session

    def set_theme(self, mode: str) -> None:
        """The theme applies to all windows."""
        self.theme = mode
        for screen in list(self.screens.values()):
            screen.transport.send({"op": "patch", "patches": [["theme", mode]]})

    def set_locale(self, locale: Locale, labels: Mapping[str, Label] | None = None) -> None:
        """A new locale applies to all windows: the views run again and each page mounts anew."""
        self.l10n = L10n.build(locale, self.app.labels if labels is None else check_keys(labels))
        activate(self.l10n)
        for screen in list(self.screens.values()):
            screen.tree, screen.lazy_cache = None, {}
            if (tree := self._render_tree(screen)) is not None:
                self._show(screen, tree)

    def open_dialog(self, kind: str, props: dict[str, Any], answers: dict[str, tuple[Any, Any]]) -> None:
        dialog_id = f"dialog-{next(self.dialogs)}"
        screen = self.screen
        screen.handlers[dialog_id] = {name: Callback(fn, value) for name, (fn, value) in answers.items()}
        screen.transport.send({"op": "patch", "patches": [["dialog", {"id": dialog_id, "kind": kind, **props}]]})

    def run_in_page(self, op: str, props: dict[str, Any], answer: Callback | None = None) -> None:
        """Gives the page a job (a patch `op`). `answer` handles, once, what the page sends back for it: only the id
        Python made for this job is accepted, as an event named `done`."""
        if answer is not None:
            job_id = f"{op}-{next(self.dialogs)}"
            self.screen.handlers[job_id] = {"done": answer}
            props = {**props, "id": job_id}
        self.screen.transport.send({"op": "patch", "patches": [[op, props]]})

    def run_background(
        self,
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

    def cancel_task(self, key: Any) -> None:
        task = self.tasks.pop(key, None)
        if task is not None:
            task[0].set()
            task[1].cancel()
        self._cancel_async(self.async_tasks.pop(key, None))

    def track_async(self, key: Hashable, task: asyncio.Task[Any]) -> None:
        """`cancellable(key)`: `cancel(key)` will cancel this async handler; another with the key is cancelled now."""
        with self._keys_lock:
            old = self.async_tasks.get(key)
            self.async_tasks[key] = task
        if old is not task:
            self._cancel_async(old)

    def _cancel_async(self, task: asyncio.Task[Any] | None) -> None:
        if task is not None and self.loop is not None:
            self.loop.call_soon_threadsafe(task.cancel)

    def set_timer(self, handler: Callable[..., Any], seconds: float | None) -> None:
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

    def file_dialog(self, kind: str, on_pick: Callable[..., Any], options: dict[str, Any]) -> None:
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
                self.submit(self._apply, Callback(on_pick), result)

        self._track(1)
        self.dialog_executor.submit(ask)

    def _report(self, exc: BaseException) -> None:
        log.error("app error:\n%s", "".join(traceback.format_exception(exc)))
        text = f"{type(exc).__name__}: {exc}" if self.app.dev else "Something went wrong"
        self.screen.transport.send(
            {"op": "patch", "patches": [["toast", {"text": text, "tone": "destructive", "duration": 8}]]}
        )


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
