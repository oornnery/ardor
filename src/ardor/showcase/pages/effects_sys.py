"""Effects, part 2: pages, theme, window and system.

navigate, current_page, Outlet, set_theme, set_title, window, copy, focus, scroll_to, open_file,
save_file, pick_folder, open_path, reveal_path, quit_app and lazy. The state of these demos is `SysState`, nested in
`EffectsState.sys`.
"""

from __future__ import annotations

import time
from pathlib import Path

from ardor import (
    Alert,
    Badge,
    Button,
    Code,
    Field,
    Image,
    Input,
    Row,
    Scroll,
    Stat,
    State,
    Text,
    background,
    confirm,
    copy,
    current_page,
    focus,
    lazy,
    media_url,
    navigate,
    open_file,
    open_path,
    pick_folder,
    quit_app,
    reveal_path,
    save_file,
    scroll_to,
    set_title,
    toast,
    window,
)

from ..kit import demo, page, set_app_mode
from ..registry import docs
from ._media import sample_folder

MODES = (("light", "Light", "sun"), ("dark", "Dark", "moon"), ("system", "System", "monitor"))
ROWS = tuple(f"Order #{1000 + n}" for n in range(1, 13))
RENDERS = {"report": 0}  # how many times `report_card` ran: proof that `lazy` skipped the rest
OUTLET_SNIPPET = """def layout(s):
    with Row():
        yield Sidebar(...)
        with Column():
            yield Header(...)
            yield Outlet()   # the current page goes here


App(State(), pages={"home": home, "orders": orders}, layout=layout)"""


class SysState(State):
    name: Field = Field("Mary")
    window_title: Field = Field("ardor showcase")
    link: Field = Field("https://ardor.dev/docs")
    picked: str = "No file chosen."
    saved: str = "No destination chosen."
    folder: str = "No folder chosen."
    total: int = 1280
    note: Field = Field()
    focus_hint: str = ""
    quit_asked: int = 0

    def go(self, page: str) -> None:
        navigate(page)

    def apply_title(self) -> None:
        set_title(self.window_title.value.strip() or "ardor")
        toast("Window title changed", description=self.window_title.value)

    def do_window(self, action: str) -> None:
        window(action)  # ty: ignore[invalid-argument-type]

    def hide_a_moment(self) -> None:
        window("hide")
        background(time.sleep, 2, on_done=SysState.show_back)

    def show_back(self, _result: object) -> None:
        window("show")

    def copy_link(self) -> None:
        copy(self.link.value)
        toast("Link copied", description=self.link.value)

    def focus_name(self) -> None:
        self.focus_hint = "Focus moved to the field."
        focus("fx-name")

    def jump(self, key: str) -> None:
        scroll_to(key)

    def choose_files(self) -> None:
        open_file(SysState.files_picked, types=("Images (*.png;*.jpg)", "All (*.*)"), multiple=True)

    def files_picked(self, paths: tuple[str, ...]) -> None:
        self.picked = (
            f"{len(paths)} file(s): {', '.join(p.rsplit('/', 1)[-1] for p in paths)}" if paths else "Cancelled."
        )

    def choose_destination(self) -> None:
        save_file(SysState.destination_picked, name="report.csv", types=("CSV (*.csv)",))

    def destination_picked(self, path: str) -> None:
        self.saved = f"Would save to {path}" if path else "Cancelled."

    def choose_folder(self) -> None:
        pick_folder(SysState.folder_picked)

    def folder_picked(self, path: str) -> None:
        self.folder = path or "Cancelled."

    def open_here(self) -> None:
        open_path(Path.home())

    def reveal_here(self) -> None:
        reveal_path(Path(__file__))

    def ask_quit(self) -> None:
        self.quit_asked += 1
        confirm(
            "The showcase closes now and anything unsaved is lost.",
            SysState.quit_now,
            title="Close the showcase?",
            yes="Close",
            destructive=True,
        )

    def quit_now(self) -> None:
        quit_app()

    def grow(self) -> None:
        self.total += 320


# ---------------------------------------------------------------- navigate


def navigate_basic(s):
    with Row(gap=2, wrap=True, justify="center"):
        yield Button(
            "Go to Button", icon="mouse-pointer-click", variant="outline", on_click=SysState.go, value="button"
        )
        yield Button("Go to Input", icon="text-cursor-input", variant="outline", on_click=SysState.go, value="input")
        yield Button("Back to Home", icon="house", variant="ghost", on_click=SysState.go, value="home")


@docs("effects", "navigate")
def navigate_page(s):
    yield page(
        "navigate",
        'Switches page in an app with `App(pages=...)`: `navigate("orders")`, or `navigate(-1)` to go back.',
        demo(
            navigate_basic,
            "Default",
            "An unknown name raises an error right away.",
        ),
        props={"page": "The page name, or `-1` for the previous one."},
    )


# ---------------------------------------------------------------- current_page


def current_basic(s):
    with Row(gap=2, align="center"):
        yield Text("You are on", muted=True)
        yield Badge(current_page(), tone="outline")


@docs("effects", "current_page")
def current_page_page(s):
    yield page(
        "current_page",
        "The name of the current page, to mark the active item of a menu. Only inside a view of `App(pages=...)`.",
        demo(current_basic, "Default", "Items with `to=` (`NavItem`, `NavLink`) already use this by themselves."),
        props={},
    )


# ---------------------------------------------------------------- Outlet


def outlet_layout(s):
    yield Alert(
        "This page is inside an Outlet",
        "The showcase layout draws the sidebar and the header. `Outlet()` puts the current page here.",
        icon="layout-panel-left",
    )
    yield Code(OUTLET_SNIPPET, lang="python")


@docs("effects", "Outlet")
def outlet_page(s):
    yield page(
        "Outlet",
        "The place of the current page inside the `layout` of `App(pages=..., layout=...)`.",
        demo(
            outlet_layout,
            "Default",
            "Works only in the layout; outside it, `Outlet()` raises an error. See `shell.py` of this showcase.",
            width=34,
        ),
        props={},
    )


# ---------------------------------------------------------------- set_theme


def theme_modes(s):
    with Row(gap=2):
        for mode, label, icon in MODES:
            yield Button(label, icon=icon, variant="outline", on_click=set_app_mode, value=mode, key=mode)


@docs("effects", "set_theme")
def set_theme_page(s):
    yield page(
        "set_theme",
        "Light, dark, or the system one, which follows when the system changes.",
        demo(theme_modes, "Default", "Changes the whole showcase at once."),
        props={"mode": "`light`, `dark` or `system`."},
    )


# ---------------------------------------------------------------- set_title


def title_basic(s):
    yield Input(s.effects.sys.window_title, label="Window title", on_submit=SysState.apply_title)
    yield Button("Apply", icon="app-window", variant="outline", on_click=SysState.apply_title)


@docs("effects", "set_title")
def set_title_page(s):
    yield page(
        "set_title",
        "Changes the window title. In the browser (`--web`), changes the tab title.",
        demo(title_basic, "Default", width=22),
        props={"title": "The new title."},
    )


# ---------------------------------------------------------------- window


def window_basic(s):
    with Row(gap=2, wrap=True, justify="center"):
        yield Button("Maximize", icon="maximize", variant="outline", on_click=SysState.do_window, value="maximize")
        yield Button("Restore", icon="minimize", variant="outline", on_click=SysState.do_window, value="restore")
        yield Button("Bring to front", icon="app-window", variant="outline", on_click=SysState.do_window, value="focus")
        yield Button("Full screen", icon="expand", variant="outline", on_click=SysState.do_window, value="fullscreen")
        yield Button("Always on top", icon="pin", variant="outline", on_click=SysState.do_window, value="on_top")
        yield Button(
            "Release from top", icon="pin-off", variant="outline", on_click=SysState.do_window, value="off_top"
        )
        yield Button("Hide for 2 s", icon="eye-off", variant="outline", on_click=SysState.hide_a_moment)


@docs("effects", "window")
def window_page(s):
    yield page(
        "window",
        "Controls the native window. Does nothing in `--web`.",
        demo(
            window_basic,
            "Default",
            'There is also `"minimize"`; it is left out of the demo so you do not lose the window.',
        ),
        props={
            "action": "`minimize`, `maximize`, `restore`, `focus`, `fullscreen`, `on_top`, `off_top`, `hide` or "
            "`show`. A hidden window gets no clicks: call `show` from a timer or a background task. "
            '`focus_window()` is the same as `window("focus")`.'
        },
    )


# ---------------------------------------------------------------- copy


def copy_basic(s):
    yield Input(s.effects.sys.link, label="Link to share")
    yield Button("Copy link", icon="copy", variant="outline", on_click=SysState.copy_link)


@docs("effects", "copy")
def copy_page(s):
    yield page(
        "copy",
        "Copies a text to the clipboard.",
        demo(copy_basic, "Default", "Paste somewhere else to check.", width=22),
        props={"text": "The text to copy."},
    )


# ---------------------------------------------------------------- focus


def focus_basic(s):
    yield Input(s.effects.sys.name, label="Name", key="fx-name", placeholder="Mary")
    yield Button("Focus the field", icon="text-cursor", variant="outline", on_click=SysState.focus_name)
    yield Text(
        s.effects.sys.focus_hint or "Click the button and type without touching the field.", muted=True, size="sm"
    )


@docs("effects", "focus")
def focus_page(s):
    yield page(
        "focus",
        "Puts the focus on the component with that `key=`. Useful after a form error.",
        demo(focus_basic, "Default", 'The field has `key="fx-name"`; the handler calls `focus("fx-name")`.', width=22),
        props={"key": "The component `key=`."},
    )


# ---------------------------------------------------------------- scroll_to


def scroll_basic(s):
    with Row(gap=2):
        yield Button("Go to the last", icon="arrow-down", variant="outline", on_click=SysState.jump, value="fx-last")
        yield Button("Back to the first", icon="arrow-up", variant="outline", on_click=SysState.jump, value="fx-first")
    with Scroll(
        css={"height": "9rem", "width": "100%", "border": "1px solid var(--border)", "border-radius": "var(--radius)"}
    ):
        for n, row in enumerate(ROWS):
            key = "fx-first" if n == 0 else "fx-last" if n == len(ROWS) - 1 else None
            yield Text(row, css={"padding": ".5rem 1rem"}, key=key)


@docs("effects", "scroll_to")
def scroll_to_page(s):
    yield page(
        "scroll_to",
        "Scrolls to the component with that `key=`.",
        demo(scroll_basic, "Default", "Two buttons, two `key=`s.", width=22),
        props={"key": "The component `key=`."},
    )


# ---------------------------------------------------------------- open_file


def open_basic(s):
    yield Button("Pick images", icon="image", variant="outline", on_click=SysState.choose_files)
    yield Text(s.effects.sys.picked, muted=True, size="sm")


@docs("effects", "open_file")
def open_file_page(s):
    yield page(
        "open_file",
        "Native open-file dialog. The handler receives the tuple of paths. Native mode only.",
        demo(open_basic, "Default", "It opens only on click; cancelling sends an empty tuple.", width=24),
        props={
            "on_pick": "Handler that receives the tuple of paths.",
            "types": "Filters, such as `Images (*.png;*.jpg)`.",
            "multiple": "Allows picking several.",
        },
    )


# ---------------------------------------------------------------- save_file


def save_basic(s):
    yield Button("Pick destination", icon="save", variant="outline", on_click=SysState.choose_destination)
    yield Text(s.effects.sys.saved, muted=True, size="sm")


@docs("effects", "save_file")
def save_file_page(s):
    yield page(
        "save_file",
        "Native save dialog. The handler receives the path; writing is up to you. Native mode only.",
        demo(save_basic, "Default", "The demo only shows the path: nothing is written.", width=24),
        props={
            "on_pick": "Handler that receives the path.",
            "name": "Suggested name.",
            "types": "Dialog filters.",
        },
    )


# ---------------------------------------------------------------- pick_folder


def folder_basic(s):
    yield Button("Pick folder", icon="folder-open", variant="outline", on_click=SysState.choose_folder)
    yield Text(s.effects.sys.folder, muted=True, size="sm", truncate=True)


@docs("effects", "pick_folder")
def pick_folder_page(s):
    yield page(
        "pick_folder",
        "Native pick-folder dialog. The handler receives the path. Native mode only.",
        demo(folder_basic, "Default", width=24),
        props={"on_pick": "Handler that receives the path."},
    )


# ---------------------------------------------------------------- open_path


def open_path_basic(s):
    with Row(gap=2, wrap=True, justify="center"):
        yield Button("Open the home folder", icon="folder-open", variant="outline", on_click=SysState.open_here)
        yield Button("Show this file", icon="folder-search", variant="outline", on_click=SysState.reveal_here)


@docs("effects", "open_path")
def open_path_page(s):
    yield page(
        "open_path",
        "Opens a file or a folder in the system default app; `reveal_path` shows the file in the file "
        "manager. The path must exist and a URL does not count. Nothing is opened in `--web`.",
        demo(open_path_basic, "Default", "Really opens in native mode; the `Tester` only records the request."),
        also=("reveal_path",),
        props={"path": "The path of an existing file or folder."},
    )


# ---------------------------------------------------------------- media_url


def media_basic(s):
    yield Image(media_url(sample_folder() / "photo.svg"), alt="A landscape", width=48, height=24)


@docs("effects", "media_url")
def media_url_page(s):
    yield page(
        "media_url",
        "The URL that lets a page show or play a local file (`Image`, `<audio>`, `<video>`). Only files inside the "
        "folders of `App(media=[...])` work; any other path raises `ValueError`.",
        demo(
            media_basic,
            "Image from a folder",
            "The file comes from a folder the showcase allows with `App(media=[folder])`.",
        ),
        props={
            "path": "A file inside a folder of `App(media=...)`. Symlinks and `..` are resolved first; a path "
            "outside, a folder or a missing file raises `ValueError`.",
        },
    )


# ---------------------------------------------------------------- quit_app


def quit_basic(s):
    yield Button("Close the showcase", icon="power", variant="destructive", on_click=SysState.ask_quit)


@docs("effects", "quit_app")
def quit_app_page(s):
    yield page(
        "quit_app",
        "Closes the app. Ask for confirmation first: a stray click loses the work. "
        "In an `on_close`, `keep_open()` cancels the window close (to minimize instead of closing); "
        "`quit_app()` really closes.",
        demo(
            quit_basic,
            "With confirmation",
            'The button only opens a `confirm`; `quit_app()` is in the "Close" handler.',
        ),
        props={},
    )


# ---------------------------------------------------------------- lazy


def report_card(total: int):
    RENDERS["report"] += 1
    yield Stat("Monthly sales", f"${total:,}", delta="+12%", tone="success")


def lazy_basic(s):
    yield Input(s.effects.sys.note, label="Note (changes the state, not the card)")
    yield lazy(report_card, s.effects.sys.total)
    yield Button("Sell more", icon="plus", variant="outline", on_click=SysState.grow)
    yield Text(f"report_card ran {RENDERS['report']} time(s).", muted=True, size="sm")


@docs("effects", "lazy")
def lazy_page(s):
    yield page(
        "lazy",
        "Reuses the subtree of a function while the arguments do not change: the diff skips all of it.",
        demo(
            lazy_basic,
            "Default",
            "Type in the note: the counter does not go up. Click Sell more: it goes up once.",
            width=22,
        ),
        props={
            "fn": "The function that draws (a generator).",
            "args": "The arguments; they must be comparable by hash.",
            "key": "Optional identity.",
        },
    )
