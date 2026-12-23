"""`App`: ties together the state, the view and the options, and opens the window (or the browser).

```python
App(Dash(), view, title="Pinga", theme="system").run()          # native window, no port
App(Dash(), view).run(web=True)                                  # in the browser, on 127.0.0.1
App(Dash(), view, windows={"inspector": inspector})              # extra windows: open_window("inspector")
```
"""

from __future__ import annotations

import argparse
import inspect
import logging
import os
import sys
from collections.abc import Callable, Hashable, Iterable, Mapping
from dataclasses import dataclass, field
from os import PathLike
from pathlib import Path
from typing import TYPE_CHECKING, Any, ClassVar, Literal, cast, get_args

from . import reload
from .components.overlay import MenuItem, MenuSeparator
from .desktop import Tray
from .effects.effects import MAIN, Outlet
from .l10n import L10n, Locale
from .labels.labels import Label, check_keys
from .media import folders as media_folders
from .state import State
from .store import DATA_FILE, DATA_MAX_BYTES, Prefs
from .theme import contrast_warnings, theme_css
from .tree import UNSET, Node

if TYPE_CHECKING:
    from .session import Session

log = logging.getLogger("ardor")
type Handler = Callable[..., Any]
type ThemeMode = Literal["light", "dark", "system"]
type Density = Literal["default", "compact"]
type ToastPosition = Literal["bottom-right", "bottom-center", "bottom-left", "top-right", "top-center", "top-left"]
WORKERS = 4  # default `App(workers=...)`: threads for `background()` tasks
TOAST_POSITIONS = ("bottom-right", "bottom-center", "bottom-left", "top-right", "top-center", "top-left")


@dataclass(frozen=True)
class Menu:
    """Native window menu, with the same items as the in-page menus:

    `Menu("File", [MenuItem("Open", Dash.open, shortcut="ctrl+o"), MenuSeparator(), Menu("Recent", [...])])`.
    An item's `shortcut` also becomes an app shortcut (pywebview does not bind shortcuts to menu items).
    """

    label: str
    items: tuple[MenuItem | MenuSeparator | Menu, ...] = field(default_factory=tuple)

    def __init__(self, label: str, items: Iterable[MenuItem | MenuSeparator | Menu] = ()) -> None:
        object.__setattr__(self, "label", label)
        object.__setattr__(self, "items", tuple(items))


def _menu_keys(items: Iterable[MenuItem | MenuSeparator | Menu]) -> dict[str, Handler]:
    keys: dict[str, Handler] = {}
    for item in items:
        if isinstance(item, Menu):
            keys |= _menu_keys(item.items)
        elif isinstance(item, MenuItem) and item.shortcut and item.on_click and item.value is UNSET:
            keys[_normalize_key(item.shortcut)] = item.on_click
    return keys


class JsComponent(Node):
    """Component with its own JS. The module registers the kind in the renderer:

    ```js
    UI.kind("chart", { create(node, ui) { ... return el }, update(el, prop, value, node) { ... return true } })
    ```

    ```python
    class Chart(JsComponent):
        kind = "chart"
        script = "chart.js"   # relative to the class file
        style = "chart.css"   # optional
    ```

    The spec may also have `receive(el, name, data)`: it runs for `send(key, name, data)` (an effect, called in a
    handler) when the component was built with that `key=`. It is the way to push something that changes too fast for
    a prop, without touching the `State` or the tree. A gauge that animates to a value::

    ```js
    UI.kind("gauge", {
      leaf: true,
      create() {
        const el = UI.h("div", "gauge")
        el.append(UI.h("div", "gauge-bar"))      // CSS: .gauge-bar { transition: width 0.4s }
        return el
      },
      receive(el, name, data) {
        if (name === "to") el.firstChild.style.width = `${data}%`
      },
    })
    ```

    ```python
    yield Gauge(key="cpu")          # in the view
    send("cpu", "to", 80)           # in a handler: no State change, no tree diff
    ```

    A key with no component on screen, or a component without `receive`, is ignored (a console warning with `--dev`).
    """

    script: ClassVar[str | None] = None
    style: ClassVar[str | None] = None
    registry: ClassVar[list[type[JsComponent]]] = []

    def __init_subclass__(cls, **kwargs: Any) -> None:
        super().__init_subclass__(**kwargs)
        JsComponent.registry.append(cls)

    @classmethod
    def assets(cls) -> tuple[str, str]:
        base = Path(inspect.getfile(cls)).resolve().parent
        js = (base / cls.script).read_text(encoding="utf-8") if cls.script else ""
        css = (base / cls.style).read_text(encoding="utf-8") if cls.style else ""
        return js, css


def _load(item: str, base: Path) -> str:
    """One css=/js= item: a file path (relative to the app script) or the code itself."""
    candidate = base / item
    if "\n" not in item and len(item) < 260 and candidate.suffix in {".css", ".js"}:
        return candidate.read_text(encoding="utf-8")
    return item


class App[S: State]:
    """The app: a `State`, a view (or `pages=`) and the options of the window.

    `store="name"` keeps the user's choices between runs in `prefs.json` in their config folder (Linux
    `$XDG_CONFIG_HOME` or `~/.config/name/`, macOS `~/Library/Application Support/name/`, Windows
    `%APPDATA%\\name\\`): the theme mode set with `set_theme` (it wins over `theme=` at the next start; `--theme`
    still wins over both), the preset locale set with `set_locale` (it wins over `locale=`; custom `labels` are not
    saved) and the values the app saves with `app.prefs.set("key", value)` and reads with
    `app.prefs.get("key", default)` (JSON values only, at most 256 KiB in all). The file is written through a temp
    file and `os.replace`; a broken, oversized or unreadable one is ignored and logged as a warning. `name` is a
    plain name: no path separators, not made of dots; a `pathlib.Path` is the folder itself, used as given.
    `app.data` is the same for bigger app data (results, series) in `data.json`, up to 16 MiB; it has no theme or
    locale. With `store=None` (the default) nothing is written and `app.prefs` and `app.data` only live in memory.
    """

    def __init__(
        self,
        state: S,
        view: Callable[[S], Any] | None = None,
        *,
        pages: Mapping[str, Callable[[S], Any]] | None = None,
        layout: Callable[[S], Any] | None = None,
        start: str | None = None,
        windows: Mapping[str, Callable[[S], Any]] | None = None,
        title: str = "ardor",
        theme: ThemeMode = "system",
        density: Density = "default",
        locale: Locale | str = "en",
        labels: Mapping[str, Label] | None = None,
        toast_position: ToastPosition = "bottom-right",
        tokens: Mapping[str, str] | None = None,
        tokens_dark: Mapping[str, str] | None = None,
        css: Iterable[str] = (),
        js: Iterable[str] = (),
        keys: Mapping[str, Handler] | None = None,
        menu: Iterable[Menu] = (),
        on_start: Handler | None = None,
        on_close: Handler | None = None,
        confirm_close: bool = False,
        tray: Tray | None = None,
        close_to_tray: bool = False,
        icon: str | PathLike[str] | None = None,
        size: tuple[int, int] = (1100, 720),
        min_size: tuple[int, int] = (480, 360),
        frameless: bool = False,
        dev: bool = False,
        media: Iterable[str | PathLike[str]] = (),
        workers: int = WORKERS,
        store: str | os.PathLike[str] | None = None,
    ) -> None:
        view = _main_view(state, view, pages, layout, start)
        self.pages = dict(pages or {})
        self.start = _start_page(self.pages, start)
        self.windows = _window_views(windows)
        self.state = state
        self.view = cast("Callable[[S], Any]", view)
        self.title = title
        self.prefs = Prefs(store)
        self.data = Prefs(store, file=DATA_FILE, max_bytes=DATA_MAX_BYTES)
        self.theme = self.prefs.theme or theme  # what the user chose last wins over the app's default
        if toast_position not in TOAST_POSITIONS:
            raise ValueError(f"toast_position must be one of {TOAST_POSITIONS}, got {toast_position!r}")
        self.density = density
        self.labels = check_keys(labels or {})  # the app's own text for the library's labels
        # `locale`: a `Locale` or a preset name such as "pt-BR"; the one the user chose last wins
        self.l10n = L10n.build(self.prefs.locale or locale, self.labels)
        self.toast_position = toast_position  # the corner for `toast(...)`
        self.tokens = dict(tokens or {})
        self.tokens_dark = dict(tokens_dark or {})
        self.base = _app_dir(layout or next(iter(self.pages.values()), view))
        self.css = [_load(c, self.base) for c in css]
        self.js = [_load(j, self.base) for j in js]
        self.menu = tuple(menu)
        self.menu_keys = _menu_keys(self.menu)
        self.keys = self.menu_keys | _keymap(keys or {})
        self.on_start = on_start
        self.on_close = on_close  # runs when the window closes (native), when the server stops (web) and in the Tester;
        # the handler calls `keep_open()` to keep the window open (native)
        # the window waits for it: keep it short and hand slow work (a network stop) to a thread, or the window freezes
        self.confirm_close = confirm_close  # native only: the system asks before closing the window
        if tray is not None and not isinstance(tray, Tray):
            raise TypeError(f"tray= takes a Tray, got {tray!r}")
        self.tray = tray  # the system tray icon (Linux with Qt only); see `Tray`
        # the window and taskbar icon: .ico on Windows, .png elsewhere (Qt also reads .svg); None keeps the default
        self.icon = _icon_path(icon)
        self.close_to_tray = close_to_tray  # the window's X hides it while the tray is up; `quit_app()` really quits
        self.size = size
        self.min_size = min_size
        self.frameless = frameless  # native only: no system frame; the view adds a TitleBar
        self.dev = dev
        _check_workers(workers)
        self.workers = workers  # threads of the `background()` pool; file dialogs have their own
        self.media = media_folders(media)  # the folders `media_url()` may serve
        self._session: Session | None = None  # the running session (`post` needs it); the transports create it
        self._theme_css = theme_css(self.tokens, self.tokens_dark)
        for warning in contrast_warnings(self.tokens, self.tokens_dark):
            log.warning(warning)

    def start_at(self, page: str) -> None:
        """Make `page` the one the app opens on (`App(pages=...)`); an unknown name raises `ValueError`."""
        if page not in self.pages:
            raise ValueError(f"{page!r} is not a page ({', '.join(self.pages) or 'this app has no pages='})")
        self.start = page

    def page_config(self, theme: str) -> dict[str, Any]:
        """What goes with the tree on mount: theme, user CSS and JS, shortcuts."""
        js_parts, css_parts = list(self.js), list(self.css)
        for component in JsComponent.registry:
            script, style = component.assets()
            js_parts.insert(0, script)
            css_parts.insert(0, style)
        return {
            "theme": theme,
            "density": self.density,
            "toast_position": self.toast_position,
            "tokens": self._theme_css,
            "css": [c for c in css_parts if c],
            "js": [j for j in js_parts if j],
            "keys": sorted(self.keys),
            "title": self.title,
            "dev": self.dev,
        }

    def post(self, handler: Handler, value: Any = UNSET, key: Hashable | None = None) -> bool:
        """Call `handler` as if a UI event had fired it, from any thread (or another asyncio loop): a thread of
        yours, a core with its own loop, a callback of a library. `handler` is a `State` method, sync or async, like
        `on_click=`; with `value` it gets it as the first argument. It runs on the worker with a draft, in the order the
        posts arrived (per calling thread, first in first out), effects (`toast`, `send`...) work in it and the view
        updates. Works in the window, with `--web` and in the `Tester` (call `settle()` to wait for it).

        Never blocks: the queue has no limit, so a producer faster than the handlers grows it (use `key`).
        Returns `True` when the post was queued and `False` when the app is not running yet (`run()` has not started)
        or has already stopped; nothing is raised. Several windows share one state, so a post is one call.
        An error in the handler is shown as an app error and the state stays as it was.

        With `key`, a post with that key that is still waiting in the queue is replaced by this one (handler and
        value); it keeps its place in the queue. Use it for high-rate progress: `app.post(Job.tokens, n, key="tokens")`
        runs the handler once per busy moment, with the latest value.
        """
        if not callable(handler):
            raise TypeError(f"post: handler must be callable, got {handler!r}")
        session = self._session
        return session.post(handler, value, key) if session is not None else False

    @property
    def tray_on(self) -> bool:
        """Is the tray icon there? `False` before `run()` and where nothing can show one (`--web`, macOS, a desktop
        without a tray): keep the window in reach then."""
        return self._session is not None and bool(self._session.tray_on)

    def run(
        self,
        *,
        web: bool | None = None,
        port: int = 0,
        smoke: float | None = None,
        headless: bool | None = None,
        screenshot: str | Path | None = None,
    ) -> S:
        """Open the app and return the final state. (On Android the system keeps the app going: `run` returns at once,
        with the state of that moment.)

        On the command line: `--web`, `--port N`, `--dev`, `--smoke SECONDS` (open, wait and close),
        `--headless` (window not shown; with `--web`, the browser is not opened), `--screenshot FILE.png`
        (implies headless: saves a PNG of `size` and closes; native mode only) and `--size WxH`
        (overrides `size`, for photos); `--theme light|dark|system` (overrides `theme`, in every mode, so a photo
        can be taken in either theme); `--page NAME` starts an app with `pages=` on that page (an unknown name raises
        `ValueError`). For a photo of any state, see `ardor.testing.capture`.
        """
        if reload.capture(self):  # reloading (--dev): the reloader only wants this app, not another window
            return self.state
        args = _parse_args()
        web = args.web if web is None else web
        self.dev = self.dev or args.dev
        if args.size:
            self.size = args.size
        if args.theme:
            self.theme = args.theme
        if args.page is not None:
            self.start_at(args.page)
        smoke = args.smoke if smoke is None else smoke
        screenshot = args.screenshot if screenshot is None else screenshot
        headless = (args.headless if headless is None else headless) or bool(screenshot)
        logging.basicConfig(level=logging.INFO if self.dev else logging.WARNING, format="%(message)s")
        if sys.platform == "android":
            from .transport.phone import run_phone

            return cast("S", run_phone(self))
        if web:
            from .transport.web import run_web

            return cast("S", run_web(self, port=args.port or port, smoke=smoke, headless=headless))
        from .transport.native import run_native

        return cast("S", run_native(self, smoke=smoke, headless=headless, screenshot=screenshot))


def _paged[S: State](layout: Callable[[S], Any] | None) -> Callable[[S], Any]:
    """The view of an app with `pages=`: the `layout` (which places the page with `Outlet()`), or just the page."""

    def view(state: S) -> Any:
        return Outlet() if layout is None else layout(state)

    return view


def _main_view[S: State](
    state: S,
    view: Callable[[S], Any] | None,
    pages: Mapping[str, Callable[[S], Any]] | None,
    layout: Callable[[S], Any] | None,
    start: str | None,
) -> Callable[[S], Any] | None:
    """Check `state` and the way the app was given its view; with `pages=`, the view is made here."""
    if not isinstance(state, State):
        raise TypeError("App takes a State instance: App(Dash(), view)")
    if (view is None) == (pages is None):
        raise TypeError("App takes a view (App(Dash(), view)) or pages (App(Dash(), pages={...})), not both")
    if pages is not None:
        return _paged(layout)
    if layout is not None or start is not None:
        raise TypeError("layout= and start= only work with pages=")
    return view


def _start_page(pages: Mapping[str, object], start: str | None) -> str | None:
    if start is not None and start not in pages:
        raise ValueError(f"start={start!r} is not a page ({', '.join(pages)})")
    return start or next(iter(pages), None)


def _window_views[S: State](windows: Mapping[str, Callable[[S], Any]] | None) -> dict[str, Callable[[S], Any]]:
    """name → view of the windows `open_window(name)` opens."""
    views = dict(windows or {})
    if MAIN in views:
        raise ValueError(f"windows=: {MAIN!r} is the name of the main window")
    return views


def _app_dir(home: object) -> Path:
    """The folder `css=` and `js=` files are read from: the one of the view's file."""
    return Path(inspect.getfile(home)).resolve().parent if inspect.isfunction(home) else Path.cwd()


def _icon_path(icon: str | PathLike[str] | None) -> str | None:
    if icon is None:
        return None
    if not Path(icon).is_file():
        raise ValueError(f"icon= takes the path of an image file, got {str(icon)!r}")
    return str(Path(icon).resolve())


def _check_workers(workers: object) -> None:
    if isinstance(workers, bool) or not isinstance(workers, int) or workers < 1:
        raise ValueError(f"workers must be a number of threads, 1 or more, got {workers!r}")


def _size(text: str) -> tuple[int, int]:
    width, _, height = text.lower().partition("x")
    return int(width), int(height)


def _parse_args() -> argparse.Namespace:
    """On Android the arguments come from whoever opened the app, any other app included: they are ignored."""
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--web", action="store_true")
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--dev", action="store_true")
    parser.add_argument("--smoke", type=float, default=None)
    parser.add_argument("--headless", action="store_true")
    parser.add_argument("--screenshot", default=None, metavar="FILE.png")
    parser.add_argument("--size", type=_size, default=None, metavar="WxH")
    parser.add_argument("--page", default=None, metavar="NAME")
    parser.add_argument("--theme", default=None, choices=get_args(ThemeMode.__value__), metavar="light|dark|system")
    args, _ = parser.parse_known_args([] if sys.platform == "android" else sys.argv[1:])
    return args


_KEY_ORDER = ("ctrl", "alt", "shift", "meta")
_KEY_ALIASES = {"cmd": "meta", "command": "meta", "super": "meta", "win": "meta", "control": "ctrl", "option": "alt"}


def _keymap(keys: Mapping[str, Handler]) -> dict[str, Handler]:
    """`App(keys=)` and `set_keys`: shortcut text → handler, with the shortcut in the form the page sends."""
    if not all(isinstance(k, str) and k.strip() and callable(h) for k, h in keys.items()):
        raise ValueError('keys: a mapping of "Ctrl+K" shortcuts to handlers')
    return {_normalize_key(k): h for k, h in keys.items()}


def _normalize_key(combo: str) -> str:
    """ "Ctrl+Shift+K" → "ctrl+shift+k", with modifiers always in the same order (same as the renderer).
    Cmd, Command, Super and Win are Meta; Control is Ctrl; Option is Alt."""
    parts = [_KEY_ALIASES.get(p := part.strip().lower(), p) for part in combo.split("+")]
    mods = [m for m in _KEY_ORDER if m in parts]
    rest = [p for p in parts if p not in _KEY_ORDER]
    return "+".join([*mods, *rest])
