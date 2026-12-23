"""`Tester`: runs the whole app without a window, clicks, types and checks the state and what would go to the screen.

```python
t = Tester(App(Dash(), view))
t.click("Add")                    # by text or by key=
t.type("name", "srv-01")          # changes the value of an Input with key="name"
assert t.state.hosts[-1].name == "srv-01"
assert t.toasts == ["Saved"]
t.click("Inspector")             # a handler that calls open_window("inspector")
t.window("inspector").texts()     # the same app seen through the other window
t.settle()                        # waits for every background task; an action waits 1 s for them (`EVENT_TASKS_S`)
```
"""

from __future__ import annotations

import copy
import os
import sys
import time
import traceback
from collections.abc import Callable
from pathlib import Path
from typing import Any, cast

from . import desktop
from .app import App, ThemeMode, _normalize_key
from .components.overlay import MenuCheck, MenuItem, MenuLabel, MenuSeparator, MenuSub
from .effects.effects import MAIN
from .session import Session
from .state import State
from .tree import Node, iter_nodes

SETTLE_STEP_S = 0.01
SETTLE_LIMIT_S = 5.0
EVENT_TASKS_S = 1.0  # an event waits this long for background tasks; one still running then is endless or slow


class FakeTransport:
    """Keeps the messages instead of sending them to a browser. Pretends to be the native window (`native`)."""

    native = True

    def __init__(self, on_close: Callable[[], None] | None = None) -> None:
        self.messages: list[dict[str, Any]] = []
        self.closed = False
        self.file_answers: list[Any] = []
        self.on_close = on_close  # extra window: tells the session, like pywebview's `closed` event
        self.notifications: list[tuple[desktop.Notice, Callable[..., Any] | None]] = []  # what `notify` asked for
        self.dismissed: list[str] = []  # the keys `dismiss_notification` asked for
        self.notifications_available = True  # False: the "system" refuses, so `notify` falls back to a toast
        self.tray: desktop.Tray | None = None
        self.tray_items: tuple[desktop.TrayEntry, ...] = ()
        self.tray_builds = 0  # how many times the menu was handed over (it changes only when the items do)

    def send(self, message: dict[str, Any]) -> None:
        self.messages.append(message)

    def window(self, action: str, arg: Any) -> None:
        self.messages.append({"op": "window", "action": action, "arg": arg})

    def file_dialog(self, kind: str, options: dict[str, Any]) -> Any:
        return self.file_answers.pop(0) if self.file_answers else None

    def open_path(self, path: str, *, reveal: bool) -> None:
        self.messages.append({"op": "open_path", "path": path, "reveal": reveal})

    def open_url(self, url: str) -> None:
        self.messages.append({"op": "open_url", "url": url})

    def export_page(self, path: str) -> None:
        self.messages.append({"op": "export_page", "path": path})

    def media_url(self, path: Path) -> str:
        return path.as_uri()

    def notify(self, session: Session, note: desktop.Notice, on_click: Callable[..., Any] | None) -> None:
        if self.notifications_available:
            self.notifications.append((note, on_click))
            desktop.report(session, note, "system")
        else:
            desktop.notice_fallback(session, note)

    def dismiss_notice(self, session: Session, key: str) -> None:
        self.dismissed.append(key)

    def set_tray(self, session: Session, tray: desktop.Tray, items: tuple[desktop.TrayEntry, ...]) -> None:
        self.tray, self.tray_items = tray, items
        self.tray_builds += 1

    def open_window(self, session: Session, name: str, options: dict[str, Any]) -> FakeTransport:
        """Another fake window; its "page" is ready at once, as a native window's would be."""
        self.messages.append({"op": "open_window", "name": name, **options})
        session.ready(name)
        transport = FakeTransport()
        transport.on_close = lambda: session.window_closed(name, transport)
        return transport

    def close(self) -> None:
        self.closed = True
        if self.on_close is not None:
            self.on_close()


class TrayProbe:
    """The tray as the `Tester` sees it: the menu entries, the left click and a menu pick. Nothing is shown."""

    def __init__(self, tester: Tester[Any]) -> None:
        self._t = tester

    @property
    def tooltip(self) -> str | None:
        return self._t.transport.tray.tooltip if self._t.transport.tray else None

    @property
    def entries(self) -> tuple[desktop.TrayEntry, ...]:
        return self._t.transport.tray_items

    @property
    def items(self) -> list[str]:
        """The menu's texts, in order; `"-"` is a separator."""
        return ["-" if isinstance(e, MenuSeparator) else e.text for e in self.entries]

    def click(self) -> None:
        """Left click on the icon: the tray's `on_click`, or the window coming back."""
        desktop.tray_clicked(self._t.session)
        self._t.settle(EVENT_TASKS_S)

    def pick(self, label: str) -> None:
        """Choose the menu item with this text (also inside a submenu); a check item flips."""
        entry = _find_entry(self.entries, label)
        if getattr(entry, "disabled", False):
            raise LookupError(f"tray item {label!r} is disabled")
        desktop.tray_picked(self._t.session, entry)
        self._t.settle(EVENT_TASKS_S)


def _find_entry(entries: tuple[Any, ...], label: str) -> Any:
    for entry in entries:
        if isinstance(entry, MenuSub):
            try:
                return _find_entry(tuple(entry.items), label)
            except LookupError:
                continue
        if isinstance(entry, (MenuItem, MenuCheck, MenuLabel)) and entry.text == label:
            return entry
    raise LookupError(f"no tray item {label!r}")


class Tester[S: State]:
    __test__ = False  # the name starts with "Test", but this is not a pytest test class

    def __init__(self, app: App[S]) -> None:
        self.transport = FakeTransport()
        self.session = Session(app, self.transport)
        self.name = MAIN  # the window this Tester reads and fires events on
        self.session.ready()
        self.settle(EVENT_TASKS_S)

    def window(self, name: str) -> Tester[S]:
        """The same app seen through another open window (`open_window`): its `find`, `click`, `texts`, `toasts`.
        `close()` on it closes the window like the frame's X."""
        screen = self.session.screens.get(name)
        if screen is None:
            raise LookupError(f"window {name!r} is not open (open: {', '.join(self.session.screens)})")
        other = copy.copy(self)
        other.name, other.transport = name, cast("FakeTransport", screen.transport)
        return other

    @property
    def windows(self) -> list[str]:
        """The open windows, the main one first."""
        return list(self.session.screens)

    # ------------------------------------------------------------ reading

    @property
    def state(self) -> S:
        return cast("S", self.session.state)

    @property
    def page(self) -> str | None:
        """The current page (`App(pages=...)`); `None` in an app with `view=`."""
        return self.session.page

    @property
    def tree(self) -> Node:
        screen = self.session.screens.get(self.name)
        if screen is None or screen.tree is None:
            raise RuntimeError(f"the view of window {self.name!r} did not mount (or the window closed); check the log")
        return screen.tree

    @property
    def patches(self) -> list[list[Any]]:
        return [p for m in self.transport.messages if m["op"] == "patch" for p in m["patches"]]

    @property
    def toasts(self) -> list[str]:
        return [p[1]["text"] for p in self.patches if p[0] == "toast"]

    @property
    def opened(self) -> list[tuple[str, str]]:
        """What `open_path`/`reveal_path` asked for, as `("open" | "reveal", path)`; nothing is really opened."""
        asked = [m for m in self.transport.messages if m["op"] == "open_path"]
        return [("reveal" if m["reveal"] else "open", m["path"]) for m in asked]

    @property
    def urls(self) -> list[str]:
        """The addresses `open_url` asked for; nothing is really opened."""
        return [m["url"] for m in self.transport.messages if m["op"] == "open_url"]

    @property
    def exports(self) -> list[str]:
        """The paths `export_page` asked for; no picture is really taken."""
        return [m["path"] for m in self.transport.messages if m["op"] == "export_page"]

    @property
    def notifications(self) -> list[tuple[str, str]]:
        """What `notify` asked the system for, as `(title, text)`; nothing is really shown."""
        return [(note.title, note.text) for note, _ in self.transport.notifications]

    @property
    def dismissed_notifications(self) -> list[str]:
        """The keys `dismiss_notification` was called with."""
        return list(self.transport.dismissed)

    def click_notification(self, index: int = -1, action: str | None = None) -> None:
        """Click a notification (the last one by default): its `on_click` handler runs, or that of the button with the
        label `action`."""
        note, handler = self.transport.notifications[index]
        if action is not None:
            handler = dict(note.actions).get(action)
            if handler is None:
                raise LookupError(f"no button {action!r} (has: {[label for label, _ in note.actions]})")
        click = desktop.click_handler(self.session, handler)
        if click is not None:
            click()
        self.settle(EVENT_TASKS_S)

    @property
    def tray(self) -> TrayProbe:
        """The system tray (`App(tray=...)`), for `.items`, `.click()` and `.pick("Label")`."""
        if self.transport.tray is None:
            raise LookupError("the app has no tray (App(tray=Tray(...)))")
        return TrayProbe(self)

    @property
    def dialogs(self) -> list[dict[str, Any]]:
        return [p[1] for p in self.patches if p[0] == "dialog"]

    def click_toast_action(self) -> None:
        """Click the button of the last toast that has one (`toast(..., action=)`)."""
        toast = next(p[1] for p in reversed(self.patches) if p[0] == "toast" and "action" in p[1])
        self.session.event(toast["id"], "done", None, self.name)
        self.settle(EVENT_TASKS_S)

    def find(self, target: str | int) -> Node:
        """The node with this `key=`, or the first whose text (or label) is exactly this."""
        nodes = list(iter_nodes(self.tree))
        for node in reversed(nodes):  # iter_nodes goes from the end to the start; reversed gives screen order
            if node.key == target:
                return node
        for node in reversed(nodes):
            if target in (node.props.get("text"), node.props.get("label"), node.props.get("title")):
                return node
        raise LookupError(f"no component with key or text {target!r}")

    def texts(self) -> list[str]:
        """All the texts on screen, in order."""
        return [n.props["text"] for n in reversed(list(iter_nodes(self.tree))) if isinstance(n.props.get("text"), str)]

    # ------------------------------------------------------------ actions

    def send(self, target: str | int | Node, name: str, data: Any = None) -> None:
        node = target if isinstance(target, Node) else self.find(target)
        if name not in node.events:
            raise LookupError(f"{node!r} has no event {name!r} (has: {sorted(node.events)})")
        self.session.event(node.id, name, data, self.name)
        self.settle(EVENT_TASKS_S)

    def click(self, target: str | int) -> None:
        self.send(target, "click")

    def type(self, target: str | int, text: str) -> None:
        self.send(target, "change", text)

    def change(self, target: str | int, value: Any) -> None:
        self.send(target, "change", value)

    def drop(self, target: str | int, paths: list[str]) -> None:
        """Drop files on a `FileDrop` area (what the native transport does with the real path)."""
        node = self.find(target)
        self.session.drop(node.id, paths, self.name)
        self.settle(EVENT_TASKS_S)

    def navigate(self, page: str | int) -> None:
        """Go to a page (`-1` goes back); an unknown page raises, like the handler's `navigate`."""
        self.session.submit(self.session.go, page).result()
        self.settle(EVENT_TASKS_S)

    def answer(self, reply: str = "yes", data: Any = None) -> None:
        """Answer the last dialog (`confirm`, `prompt`, `choose`): "yes" or "no"; `data` is the text or the option."""
        dialog = self.dialogs[-1]
        self.session.event(dialog["id"], reply, data, self.name)
        self.settle(EVENT_TASKS_S)

    def press(self, combo: str) -> None:
        """Press a shortcut of `keys=` or the menu: "Ctrl+K", "ctrl+k" and "Cmd+K" all work (as the page sends it)."""
        self.session.event("app", "key", _normalize_key(combo), self.name)
        self.settle(EVENT_TASKS_S)

    def settle(self, tasks_s: float | None = None) -> None:
        """Wait for the event queue and the background tasks (background, async) to finish; `TimeoutError` after 5 s.

        `tasks_s` ends the wait for the tasks after that many seconds once the queue is idle: a task that is still
        running (a generator that never ends, a long poll) stays running. `click`, `type` and the other actions
        wait like that (`EVENT_TASKS_S`); call `settle()` yourself to wait for every task.
        """
        start = time.monotonic()
        while (now := time.monotonic()) < start + SETTLE_LIMIT_S:
            self.session.drain()
            if self.session.idle() and (not self.session.pending or (tasks_s is not None and now - start >= tasks_s)):
                return
            time.sleep(SETTLE_STEP_S)
        raise TimeoutError(f"the app did not settle in {SETTLE_LIMIT_S:.0f} s (pending tasks: {self.session.pending})")

    def try_close(self) -> bool:
        """Ask to close the window like the X: `False` if `on_close` called `keep_open()` (the app stays open)."""
        kept = self.session.close()
        self.settle(EVENT_TASKS_S)
        return kept

    def close(self) -> None:
        """Stop the app; on a Tester of another window (`window(name)`), close only that window, like the frame's X."""
        if self.name != MAIN:
            self.transport.close()
            self.settle(EVENT_TASKS_S)
            return
        self.session.stop()


def capture(
    app: App[Any],
    path: str | Path,
    *,
    size: tuple[int, int] | None = None,
    page: str | None = None,
    theme: ThemeMode | None = None,
    before: Callable[[Tester[Any]], None] | None = None,
) -> Path:
    """Save a PNG of the app in a given state, in a hidden native window (the same as `--screenshot`).

    `page` opens an app with `pages=` on that page; `theme` and `size` override the app's. `before(tester)` runs
    first on a `Tester` of the app (`t.click`, `t.type`, `t.navigate`...) and the photo shows the state it left
    and the page it ended on. The app itself is not changed. `on_start` runs once: in `before`'s `Tester` when there
    is a `before`, otherwise in the window. The photo is taken of a copy, so inside `before` post to that one:
    `t.session.app.post(handler)`; `app.post` reaches nothing here.

    On Linux each photo runs in a forked child process (Qt WebEngine cannot start twice in one process), so call
    `capture` as often as needed; a child that fails raises `RuntimeError`. The child is a copy of this process:
    threads started here before the call do not run in it.

    `capture(app, "cart.png", before=lambda t: t.click("Add"))`
    """
    from .transport.native import run_native

    shot = copy.copy(app)  # the caller's app keeps its state, size and theme
    if size is not None:
        shot.size = size
    if theme is not None:
        shot.theme = theme
    if page is not None:
        shot.start_at(page)
    if before is not None:
        tester = Tester(shot)
        before(tester)
        tester.settle(EVENT_TASKS_S)
        shot.state, shot.start = tester.state, tester.page
        tester.session.closed = True  # the app's `on_close` is for the real run, not for this rehearsal
        tester.close()
        shot.on_start = None  # it already ran on the Tester: its effects are in the state being photographed
    _in_child(lambda: run_native(shot, screenshot=path))
    return Path(path)


def _in_child(run: Callable[[], object]) -> None:
    """Run `run` in a forked child on Linux. pywebview's Qt backend cannot start twice in one process: Qt WebEngine
    tears down its Chromium context when the first event loop ends, and the second window segfaults on close."""
    if not sys.platform.startswith("linux"):
        run()  # WebView2 and WKWebView: one window per call, in this process
        return
    sys.stdout.flush()
    sys.stderr.flush()
    pid = os.fork()
    if pid == 0:  # the child: never returns into the caller's code
        code = 1
        try:
            run()
            code = 0
        except BaseException:
            traceback.print_exc()
        finally:
            sys.stdout.flush()
            sys.stderr.flush()
            os._exit(code)
    _, status = os.waitpid(pid, 0)
    if (code := os.waitstatus_to_exitcode(status)) != 0:
        raise RuntimeError(f"capture: the window process ended with code {code}")
