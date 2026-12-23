"""Effects: free functions called from inside a handler (`toast("Saved")`).

During a handler, the session keeps that event's list of effects in a ContextVar. Screen effects
(toast, dialog, theme) go out in the same batch as the patches; actions (thread, timer, file dialog) run
after the state is written. If the handler raises, all of it is discarded along with the draft.

With several windows (`open_window`), screen effects (toast, dialogs, copy, focus, scroll, set_title, window)
go to the window the event came from; the theme applies to all.
"""

from __future__ import annotations

import os
import re
from collections.abc import Callable, Hashable, Iterable, Mapping, Sequence
from contextlib import suppress
from contextvars import ContextVar
from dataclasses import dataclass, field
from itertools import count
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal
from urllib.parse import urlsplit

from ..l10n import Locale, pick
from ..labels.labels import Label
from ..media import Url
from ..tree import UNSET, Callback, Node, current_builder

if TYPE_CHECKING:
    from ..session import Session
    from ..uploads import Uploads

type Handler = Callable[..., Any]
type MediaUrl = Callable[[str | os.PathLike[str]], str]
type Tone = Literal["default", "success", "warning", "destructive", "info"]
MAIN = "main"  # the name of the main window


@dataclass
class Effects:
    """What a handler asked for: screen patches and actions to run after the state is written."""

    patches: list[list[Any]] = field(default_factory=list)
    actions: list[Callable[[Session], None]] = field(default_factory=list)
    pages: tuple[str, ...] = ()  # the app's pages, so `navigate` rejects an unknown name right away
    page: str | None = None  # the page at the start of the handler, for `current_page()`
    window: str = MAIN  # the window the event came from: screen effects go to it
    windows: frozenset[str] = frozenset({MAIN})  # the windows open at the start of the handler, for `window_open()`
    media: MediaUrl | None = None  # `Session.media_url`, for `media_url()`
    uploads: Uploads | None = None  # the files `--web` received (`read=True`), for `release_upload()`
    tree: Node | None = None  # what that window shows, for a component that checks an event against others on screen


@dataclass(frozen=True)
class Frame:
    """The window whose view is being built: name, title, whether it is frameless and which windows are open."""

    name: str
    title: str
    frameless: bool
    windows: frozenset[str]
    media: MediaUrl | None = None


_current: ContextVar[Effects] = ContextVar("ardor_effects")
_route: ContextVar[tuple[str, Handler] | None] = ContextVar(
    "ardor_route", default=None
)  # (name, view) of the current page
_frame: ContextVar[Frame | None] = ContextVar("ardor_frame", default=None)
BACK = -1
FORWARD = 1
_task_ids = count(1)
_URL = re.compile(r"^[a-z][a-z0-9+.-]*://", re.IGNORECASE)


def _sink(name: str) -> Effects:
    sink = _current.get(None)
    if sink is None:
        raise RuntimeError(f"{name}() only works inside a handler (a State method or a callback)")
    return sink


# ---------------------------------------------------------------- screen


def toast(
    text: str,
    *,
    tone: Tone = "default",
    description: str | None = None,
    duration: float = 4.0,
    action: tuple[str, Handler] | None = None,
) -> None:
    """Temporary notice in the window corner. `action=("Undo", Notes.restore)` adds a button: a click runs the
    handler (no arguments, like any handler) and closes the toast."""
    props = {"text": text, "tone": tone, "description": description, "duration": duration}
    sink = _sink("toast")
    if action is None:
        sink.patches.append(["toast", props])
        return
    if not (
        isinstance(action, tuple)
        and len(action) == 2
        and isinstance(action[0], str)
        and action[0]
        and callable(action[1])
    ):
        raise ValueError('toast: action is a ("label", handler) pair')
    label, handler = action
    sink.actions.append(lambda session: session.run_in_page("toast", {**props, "action": label}, Callback(handler)))


def set_theme(mode: Literal["light", "dark", "system"]) -> None:
    """Light, dark or the system one (which changes along with the system)."""

    def apply(session: Session) -> None:
        session.set_theme(mode)
        session.app.prefs.remember_theme(mode)

    _sink("set_theme").actions.append(apply)


def set_locale(locale: Locale | str, labels: Mapping[str, Label] | None = None) -> None:
    """Change the language, formats and time zone of the app: the page mounts again with the view run anew. `labels`
    replaces the app's `App(labels=...)` for the new language; left out, the app's stay. With `App(store=...)` the
    locale's name is saved and used at the next start; `labels` are not saved."""
    loc = Locale.of(locale)
    _sink("set_locale").actions.append(lambda session: session.set_locale(loc, labels))


def set_keys(keys: Mapping[str, Handler]) -> None:
    """Replace the `App(keys=...)` shortcuts for this session (the menu's stay). `set_keys({})` clears them."""
    from ..app import _keymap  # here, not at the top: app imports this module

    bound = _keymap(keys)
    _sink("set_keys").actions.append(lambda session: session.set_keys(bound))


def copy(text: str) -> None:
    """Copy to the clipboard."""
    _sink("copy").patches.append(["copy", text])


def focus(key: str | int) -> None:
    """Focus the component with this `key=`."""
    _sink("focus").patches.append(["focus", key])


def scroll_to(key: str | int) -> None:
    """Scroll to the component with this `key=`."""
    _sink("scroll_to").patches.append(["scroll", key])


# ---------------------------------------------------------------- pages


def navigate(page: str | int) -> None:
    """Switch page (`App(pages=...)`): `navigate("orders")`; `navigate(-1)` goes back and `navigate(1)` forward."""
    sink = _sink("navigate")
    if page not in (BACK, FORWARD) and page not in sink.pages:
        known = ", ".join(sink.pages) or "the app has no pages="
        raise ValueError(f"navigate({page!r}): unknown page ({known})")
    sink.actions.append(lambda session: session.go(page))


def go(state: Any, page: str | int) -> None:
    """Internal handler for the `to=` of navigation components (`NavItem(to="orders")`)."""
    navigate(page)


def go_url(state: Any, url: str) -> None:
    """Internal handler for the `href=` of menu items."""
    open_url(url)


def screen_tree() -> Node | None:
    """In a handler or a `clean`: the tree the window of the event shows."""
    sink = _current.get(None)
    return sink.tree if sink else None


def current_page() -> str:
    """Name of the current page, in the view or in a handler of an app with `pages=`. In a handler, it is the page
    from before any `navigate` made in it."""
    route = _route.get()
    if route is not None:
        return route[0]
    sink = _current.get(None)
    if sink is None or sink.page is None:
        raise RuntimeError("current_page() only works in an App with pages=")
    return sink.page


def is_current(to: str | None) -> bool:
    """Is `to` the current page? (the automatic `active` of items with `to=`)."""
    return to is not None and current_page() == to


def Outlet() -> Any:  # noqa: N802 - used like a component
    """Where the current page goes inside the `layout` of `App(pages=..., layout=...)`: `yield Outlet()`."""
    route = _route.get()
    if route is None:
        raise RuntimeError("Outlet() only works in the layout of an App with pages=")
    return route[1](current_builder().state)


# ---------------------------------------------------------------- ready-made prompts


def confirm(
    message: str,
    on_yes: Handler,
    *,
    value: Any = UNSET,
    on_no: Handler | None = None,
    title: str | None = None,
    yes: str | None = None,
    no: str | None = None,
    destructive: bool = False,
) -> None:
    """Yes/no question. The answer calls `on_yes` (or `on_no`) like a regular handler, with `value=`."""
    yes, no = pick(yes, "dialog.confirm"), pick(no, "common.cancel")
    _sink("confirm").actions.append(
        lambda session: session.open_dialog(
            "confirm",
            {"title": title, "message": message, "yes": yes, "no": no, "destructive": destructive},
            {"yes": (on_yes, value), "no": (on_no, value)},
        )
    )


def prompt(
    message: str,
    on_submit: Handler,
    *,
    value: Any = UNSET,
    title: str | None = None,
    initial: str = "",
    placeholder: str = "",
    ok: str | None = None,
    cancel: str | None = None,
) -> None:
    """Ask for text. `on_submit(state, text)`; with `value=`, `on_submit(state, value, text)`."""
    ok, cancel = pick(ok, "common.ok"), pick(cancel, "common.cancel")
    _sink("prompt").actions.append(
        lambda session: session.open_dialog(
            "prompt",
            {
                "title": title,
                "message": message,
                "initial": initial,
                "placeholder": placeholder,
                "yes": ok,
                "no": cancel,
            },
            {"yes": (on_submit, value), "no": (None, UNSET)},
        )
    )


def choose(
    message: str,
    options: Sequence[str],
    on_pick: Handler,
    *,
    value: Any = UNSET,
    title: str | None = None,
    cancel: str | None = None,
) -> None:
    """Ask for an option from the list. `on_pick(state, option)`; with `value=`, `on_pick(state, value, option)`.
    Esc cancels."""
    cancel = pick(cancel, "common.cancel")
    _sink("choose").actions.append(
        lambda session: session.open_dialog(
            "choose",
            {"title": title, "message": message, "options": list(options), "no": cancel},
            {"yes": (on_pick, value), "no": (None, UNSET)},
        )
    )


def alert(message: str, *, title: str | None = None, ok: str | None = None) -> None:
    """Notice that needs a click to close."""
    ok = pick(ok, "common.ok")
    _sink("alert").actions.append(
        lambda session: session.open_dialog("alert", {"title": title, "message": message, "yes": ok}, {})
    )


# ---------------------------------------------------------------- work outside the handler


def background(
    fn: Callable[..., Any],
    *args: Any,
    on_done: Handler | None = None,
    on_error: Handler | None = None,
    on_progress: Handler | None = None,
    key: Hashable | None = None,
) -> Hashable:
    """Run `fn(*args)` in a thread. The result comes back in `on_done(state, result)`.

    If `fn` is a generator, each `yield` reaches `on_progress(state, value)` and the `return` reaches `on_done`.
    An error reaches `on_error(state, exception)`; without it, it shows up as an app error.

    Returns the task key (the given `key=`, or a number) for `cancel(key)`. Reusing a key replaces the task.
    """
    key = next(_task_ids) if key is None else key
    _sink("background").actions.append(
        lambda session: session.run_background(fn, args, on_done, on_error, on_progress, key)
    )
    return key


def cancel(key: Hashable) -> None:
    """Cancel a `background` task. If queued, it never starts. If running, a thread cannot be killed:
    it finishes on its own, but the result, error and progress are discarded (`on_done` does not run);
    a generator stops at the next `yield`. An `async def` handler that called `cancellable(key)` is cancelled too."""
    _sink("cancel").actions.append(lambda session: session.cancel_task(key))


def every(seconds: float, handler: Handler) -> None:
    """Call `handler(state)` every `seconds`. Calling again with the same handler changes the interval."""
    _sink("every").actions.append(lambda session: session.set_timer(handler, seconds))


def stop_every(handler: Handler) -> None:
    """Stop that handler's timer."""
    _sink("stop_every").actions.append(lambda session: session.set_timer(handler, None))


# ---------------------------------------------------------------- window and system


def open_file(on_pick: Handler, *, types: tuple[str, ...] = (), multiple: bool = False) -> None:
    """Native open dialog. `on_pick(state, paths)` receives a tuple of paths."""
    _sink("open_file").actions.append(
        lambda session: session.file_dialog("open", on_pick, {"file_types": types, "allow_multiple": multiple})
    )


def deliver(on_pick: Handler, value: Any) -> None:
    """Call `on_pick(state, value)` right after this handler, as if it came from a dialog (finds the sub-state)."""

    def later(session: Session) -> None:
        session.submit(session.apply_handler, on_pick, value)

    _sink("deliver").actions.append(later)


def save_file(on_pick: Handler, *, name: str = "", types: tuple[str, ...] = ()) -> None:
    """Native save dialog. `on_pick(state, path)` writes the file at `path`.

    In web mode `path` is a temporary file that becomes a browser download when the handler ends, so the handler
    (sync or async) must finish the write itself: a write handed to `background()` is not downloaded.
    """
    _sink("save_file").actions.append(
        lambda session: session.file_dialog("save", on_pick, {"save_filename": name, "file_types": types})
    )


def export_page(path: str | os.PathLike[str], *, on_done: Handler | None = None) -> None:
    """Save a PNG of the page of the window the event came from, at `path` (pair it with `save_file` to let the
    user choose). Native mode only: `--web` raises `NotImplementedError` (the server cannot rasterise the browser's
    page). `on_done(state, path)` runs once the file is written; a failure to take the picture is shown as an
    error. PNG only: the Windows and macOS web views have no one-call PDF."""
    target = Path(path).expanduser().resolve()
    if target.suffix.lower() != ".png":
        raise ValueError(f"export_page({os.fspath(path)!r}): the file must end in .png")

    def run(session: Session) -> None:
        session.screen.transport.export_page(str(target))
        if on_done is not None:
            session.submit(session.apply_handler, on_done, str(target))

    _sink("export_page").actions.append(run)


def pick_folder(on_pick: Handler) -> None:
    """Native pick-folder dialog. `on_pick(state, path)`."""
    _sink("pick_folder").actions.append(lambda session: session.file_dialog("folder", on_pick, {}))


def set_title(title: str) -> None:
    """Change the title of the window the event came from."""
    _sink("set_title").actions.append(lambda session: session.screen.transport.window("set_title", title))


def window(
    action: Literal[
        "minimize", "maximize", "restore", "toggle_maximize", "focus", "fullscreen", "on_top", "off_top", "hide", "show"
    ],
) -> None:
    """Control the window the event came from (native mode only). `"hide"` takes it off the screen without closing it;
    `"show"` brings it back (from a timer or a shortcut, as a hidden window gets no clicks)."""
    _sink("window").actions.append(lambda session: session.screen.transport.window(action, None))


def focus_window() -> None:
    """Bring the window the event came from to the front (restores it if minimized). Native mode only."""
    window("focus")


def keep_open() -> None:
    """Inside the `App`'s `on_close`: cancel closing the window (to minimize or hide instead of closing).
    `quit_app()` and the main window's `close_window()` really close, without passing through here."""
    _sink("keep_open").actions.append(lambda session: setattr(session, "keep", True))


def media_url(path: str | os.PathLike[str]) -> str:
    """URL a page can load (`Image(media_url(p))`, `<audio src={media_url(p)}>`) for a local file. The file must be
    inside a folder of `App(media=[...])`: otherwise, or with no folders, `ValueError`. Works in a view and in a
    handler. On `--web` the URL carries the run's token and only lasts while the app runs. There is no `Range`
    support: seeking in a long video may not work in the browser."""
    frame, sink = _frame.get(), _current.get(None)
    media = frame.media if frame is not None else sink.media if sink is not None else None
    if media is None:
        raise RuntimeError("media_url() only works in a view or a handler")
    return Url(media(path))


def _existing(name: str, path: str | os.PathLike[str]) -> str:
    text = os.fspath(path)
    if _URL.match(text):
        raise ValueError(f"{name}({text!r}) is a URL; only file or folder paths are allowed")
    resolved = Path(text).expanduser().resolve()
    if not resolved.exists():
        raise ValueError(f"{name}({text!r}): the path does not exist")
    return str(resolved)


def release_upload(path: str | os.PathLike[str]) -> None:
    """Delete a file `--web` received (`read=True`) and give its bytes back to the session quota (`MAX_SESSION_BYTES`).
    Call it from a handler once the app has copied the file. Only a path this run received is accepted, and each once:
    any other (a file of the user, one already released, native mode) raises `ValueError`."""
    uploads = _sink("release_upload").uploads
    if uploads is None:
        raise ValueError("release_upload: this run received no files (only `--web` with `read=True` does)")
    target = uploads.owned(path)
    _sink("release_upload").actions.append(lambda session: uploads.release(target))


def _discard(paths: Iterable[Any]) -> None:
    """Release the received files an input refused; a path that was not received (a real file picked natively) stays."""
    for path in paths if isinstance(paths, Iterable) and not isinstance(paths, str) else ():
        if isinstance(path, str) and path:
            with suppress(ValueError):
                release_upload(path)


def open_path(path: str | os.PathLike[str]) -> None:
    """Open the file or folder with the system default app. The path must exist; a URL is not allowed.
    With `--web` and in the `Tester` nothing is opened (the `Tester` records the request in `opened`)."""
    target = _existing("open_path", path)
    _sink("open_path").actions.append(lambda session: session.screen.transport.open_path(target, reveal=False))


def reveal_path(path: str | os.PathLike[str]) -> None:
    """Show the file or folder in the system file manager (on Linux, opens the containing folder).
    Same rules as `open_path`."""
    target = _existing("reveal_path", path)
    _sink("reveal_path").actions.append(lambda session: session.screen.transport.open_path(target, reveal=True))


def validate_url(url: str) -> None:
    """`ValueError` unless `url` is an `http` or `https` address with a host."""
    parts = urlsplit(url) if isinstance(url, str) and url.isprintable() and " " not in url else None
    if parts is None or parts.scheme.lower() not in ("http", "https") or not parts.hostname:
        raise ValueError(f"{url!r}: only http and https addresses are allowed")


def open_url(url: str) -> None:
    """Open an address in the system browser. Only `http` and `https`: anything else raises `ValueError`.
    With `--web` the page opens it in a new tab (`noopener`; a browser may block it if the click is not recent);
    in the `Tester` nothing is opened (it records the address in `urls`)."""
    validate_url(url)
    _sink("open_url").actions.append(lambda session: session.screen.transport.open_url(url))


def open_window(
    name: str, *, title: str | None = None, size: tuple[int, int] = (800, 600), frameless: bool = False
) -> None:
    """Open the window `name` from `App(windows={...})`, with the same state as the main one. If already open, it comes
    to the front. `frameless=True` removes the system frame (put a `TitleBar` in the view). Native app only."""
    _sink("open_window").actions.append(lambda session: session.open_window(name, title or name, size, frameless))


def close_window(name: str | None = None) -> None:
    """Close the window `name`; without a name, the window the event came from. Closing the main one closes the app."""
    sink = _sink("close_window")
    target = name or sink.window
    sink.actions.append(lambda session: session.close_window(target))


def window_open(name: str) -> bool:
    """Is the window `name` open? Works in the view and in handlers (`"main"` is the main one, always open).
    Closing a window with the frame's X also counts: the view runs again."""
    frame = _frame.get()
    if frame is not None:
        return name in frame.windows
    sink = _current.get(None)
    if sink is None:
        raise RuntimeError("window_open() only works in a view or a handler")
    return name in sink.windows


def quit_app() -> None:
    """Close the app."""
    _sink("quit_app").actions.append(lambda session: session.quit())
