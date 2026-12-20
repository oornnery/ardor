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
import sys
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from os import PathLike
from pathlib import Path
from typing import Any, ClassVar, Literal, cast

from . import reload
from .components.overlay import MenuItem, MenuSeparator
from .effects import MAIN, Outlet
from .media import folders as media_folders
from .state import State
from .theme import contrast_warnings, theme_css
from .tree import UNSET, Node

log = logging.getLogger("ardor")
type Handler = Callable[..., Any]
type ThemeMode = Literal["light", "dark", "system"]
type Density = Literal["default", "compact"]
type ToastPosition = Literal["bottom-right", "bottom-center", "bottom-left", "top-right", "top-center", "top-left"]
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
        size: tuple[int, int] = (1100, 720),
        min_size: tuple[int, int] = (480, 360),
        frameless: bool = False,
        dev: bool = False,
        media: Iterable[str | PathLike[str]] = (),
    ) -> None:
        if not isinstance(state, State):
            raise TypeError("App takes a State instance: App(Dash(), view)")
        if (view is None) == (pages is None):
            raise TypeError("App takes a view (App(Dash(), view)) or pages (App(Dash(), pages={...})), not both")
        if pages is not None:
            view = _paged(layout)
        elif layout is not None or start is not None:
            raise TypeError("layout= and start= only work with pages=")
        self.pages = dict(pages or {})
        if start is not None and start not in self.pages:
            raise ValueError(f"start={start!r} is not a page ({', '.join(self.pages)})")
        self.start = start or next(iter(self.pages), None)
        self.windows = dict(windows or {})  # name → view of the windows `open_window(name)` opens
        if MAIN in self.windows:
            raise ValueError(f"windows=: {MAIN!r} is the name of the main window")
        self.state = state
        self.view = cast("Callable[[S], Any]", view)
        self.title = title
        self.theme = theme
        if toast_position not in TOAST_POSITIONS:
            raise ValueError(f"toast_position must be one of {TOAST_POSITIONS}, got {toast_position!r}")
        self.density = density
        self.toast_position = toast_position  # the corner for `toast(...)`
        self.tokens = dict(tokens or {})
        self.tokens_dark = dict(tokens_dark or {})
        home = layout or next(iter(self.pages.values()), view)
        self.base = Path(inspect.getfile(home)).resolve().parent if inspect.isfunction(home) else Path.cwd()
        self.css = [_load(c, self.base) for c in css]
        self.js = [_load(j, self.base) for j in js]
        self.menu = tuple(menu)
        self.keys = _menu_keys(self.menu) | {_normalize_key(k): h for k, h in (keys or {}).items()}
        self.on_start = on_start
        self.on_close = on_close  # runs when the window closes (native), when the server stops (web) and in the Tester;
        # the handler calls `keep_open()` to keep the window open (native)
        self.confirm_close = confirm_close  # native only: the system asks before closing the window
        self.size = size
        self.min_size = min_size
        self.frameless = frameless  # native only: no system frame; the view adds a TitleBar
        self.dev = dev
        self.media = media_folders(media)  # the folders `media_url()` may serve
        self._theme_css = theme_css(self.tokens, self.tokens_dark)
        for warning in contrast_warnings(self.tokens, self.tokens_dark):
            log.warning(warning)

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

    def run(
        self,
        *,
        web: bool | None = None,
        port: int = 0,
        smoke: float | None = None,
        headless: bool | None = None,
        screenshot: str | Path | None = None,
    ) -> S:
        """Open the app and return the final state.

        On the command line: `--web`, `--port N`, `--dev`, `--smoke SECONDS` (open, wait and close),
        `--headless` (window not shown; with `--web`, the browser is not opened), `--screenshot FILE.png`
        (implies headless: saves a PNG of `size` and closes; native mode only) and `--size WxH`
        (overrides `size`, for photos).
        """
        if reload.capture(self):  # reloading (--dev): the reloader only wants this app, not another window
            return self.state
        args = _parse_args()
        web = args.web if web is None else web
        self.dev = self.dev or args.dev
        if args.size:
            self.size = args.size
        smoke = args.smoke if smoke is None else smoke
        screenshot = args.screenshot if screenshot is None else screenshot
        headless = (args.headless if headless is None else headless) or bool(screenshot)
        logging.basicConfig(level=logging.INFO if self.dev else logging.WARNING, format="%(message)s")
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


def _size(text: str) -> tuple[int, int]:
    width, _, height = text.lower().partition("x")
    return int(width), int(height)


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--web", action="store_true")
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--dev", action="store_true")
    parser.add_argument("--smoke", type=float, default=None)
    parser.add_argument("--headless", action="store_true")
    parser.add_argument("--screenshot", default=None, metavar="FILE.png")
    parser.add_argument("--size", type=_size, default=None, metavar="WxH")
    args, _ = parser.parse_known_args(sys.argv[1:])
    return args


_KEY_ORDER = ("ctrl", "alt", "shift", "meta")


def _normalize_key(combo: str) -> str:
    """ "Ctrl+Shift+K" → "ctrl+shift+k", with modifiers always in the same order (same as the renderer)."""
    parts = [p.strip().lower() for p in combo.split("+")]
    mods = [m for m in _KEY_ORDER if m in parts]
    rest = [p for p in parts if p not in _KEY_ORDER]
    return "+".join([*mods, *rest])
