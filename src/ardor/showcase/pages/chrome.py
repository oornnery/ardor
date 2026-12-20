"""Chrome: ThemeToggle, SearchButton, Shortcuts, Appearance and FileDrop."""

from __future__ import annotations

from pathlib import Path

from ardor import (
    Appearance,
    Badge,
    Button,
    Card,
    Column,
    Dialog,
    FileDrop,
    Row,
    SearchButton,
    Shortcuts,
    State,
    Text,
    ThemeToggle,
    toast,
)

from ..kit import demo, page, reset_look, set_app_mode
from ..registry import docs

SHORTCUTS = {
    "General": [
        ("ctrl+k", "Search pages and actions"),
        ("ctrl+b", "Collapse the sidebar"),
        ("ctrl+d", "Switch the theme"),
    ],
    "Navigation": [("alt+left", "Previous page"), ("alt+right", "Next page")],
    "Editing": [("ctrl+z", "Undo"), ("ctrl+shift+z", "Redo"), ("ctrl+s", "Save")],
}
IMAGES = ("Images (*.png;*.jpg;*.jpeg)",)


class ChromeState(State):
    searches: int = 0
    shortcuts_open: bool = False
    photos: tuple[str, ...] = ()
    report: str = ""

    def search(self) -> None:
        self.searches += 1
        toast("Custom search", description="An `on_click` instead of the palette.")

    def open_shortcuts(self) -> None:
        self.shortcuts_open = True

    def photos_picked(self, paths: tuple[str, ...]) -> None:
        self.photos = tuple(Path(p).name for p in paths)
        toast(f"{len(paths)} file(s) chosen")

    def report_picked(self, paths: tuple[str, ...]) -> None:
        self.report = Path(paths[0]).name if paths else ""


# ---------------------------------------------------------------- ThemeToggle


def theme_basic(s):
    with Row(gap=3, align="center"):
        yield ThemeToggle(on_change=set_app_mode)
        yield Text("Switches the theme of the whole app, light or dark.", muted=True, size="sm")


def theme_field(s):
    with Row(gap=3, align="center"):
        yield ThemeToggle(on_change=set_app_mode)
        yield Badge("Dark" if s.look.mode == "dark" else "Light", tone="secondary")


@docs("chrome", "ThemeToggle")
def theme_toggle(s):
    yield page(
        "ThemeToggle",
        "The moon (or sun) in the header that switches between light and dark, as in the shadcn templates.",
        demo(
            theme_basic,
            "Default",
            '`ThemeToggle()` already calls `set_theme` by itself. Here `.on("change", ...)` swaps that for a handler'
            " that also writes the state `Look`: so Ctrl+D and the appearance panel stay in sync.",
        ),
        demo(theme_field, "Reading the theme from the state", "The same handler leaves the theme in `s.look.mode`."),
        props={"target": "A boolean field that gets `True` in the dark theme. Optional."},
    )


# ---------------------------------------------------------------- SearchButton


def search_basic(s):
    yield SearchButton("Search components...", width=64)


def search_handler(s):
    with Row(gap=3, align="center"):
        yield SearchButton("Search orders", shortcut="ctrl+j", on_click=ChromeState.search, width=64)
        yield Text(f"{s.chrome.searches} searches", muted=True, size="sm")


@docs("chrome", "SearchButton")
def search_button(s):
    yield page(
        "SearchButton",
        "The fake search field in the header, with the shortcut as chips. Clicking opens the `CommandPalette`.",
        demo(
            search_basic,
            "Default",
            "Without `on_click`, it opens the `CommandPalette` mounted on screen (the showcase search).",
        ),
        demo(
            search_handler, "With a handler", "With `on_click`, the action is yours; `shortcut` only changes the chips."
        ),
        props={
            "text": "The field text.",
            "on_click": "Handler instead of opening the palette.",
            "value": "What the handler receives.",
            "shortcut": "The shortcut chips, like `ctrl+k`.",
            "width": 'The width: a scale number (64 = 16rem) or CSS (`"16rem"`, `"100%"`). Without it, 14rem.',
        },
    )


# ---------------------------------------------------------------- Shortcuts


def shortcuts_inline(s):
    yield Shortcuts(SHORTCUTS)


def shortcuts_dialog(s):
    yield Button("Keyboard shortcuts", icon="keyboard", variant="outline", on_click=ChromeState.open_shortcuts)
    with Dialog(
        open=ChromeState.shortcuts_open, title="Keyboard shortcuts", description="All without leaving the keyboard."
    ):
        yield Shortcuts(SHORTCUTS)


@docs("chrome", "Shortcuts")
def shortcuts(s):
    yield page(
        "Shortcuts",
        "A list of shortcuts in groups, in two columns, with the keys as chips.",
        demo(shortcuts_inline, "Default", "The map goes from group title to `(keys, description)`.", width=44),
        demo(shortcuts_dialog, "Inside a Dialog", "The usual way: a button or `?` opens the list."),
        props={"groups": "Map of group title to list of `(keys, description)`. `ctrl+k` becomes the Ctrl and K chips."},
    )


# ---------------------------------------------------------------- Appearance


def appearance_basic(s):
    yield Card(
        Appearance(type(s).look, heading=False), title="Appearance", description="Applies right away, to the whole app."
    )
    yield Button("Reset", variant="outline", size="sm", on_click=reset_look)


def appearance_labels(s):
    yield Card(
        Appearance(
            type(s).look,
            heading=False,
            labels={"mode": "Mode", "base": "Base color", "accent": "Accent", "radius": "Radius", "scale": "Scale"}
            | {"light": "Light", "dark": "Dark", "system": "System", "default": "Default", "motion": "Animations"}
            | {"motion_description": "Off, changes instantly."},
        ),
        title="Appearance",
        description="Applies right away.",
    )


@docs("chrome", "Appearance")
def appearance(s):
    yield page(
        "Appearance",
        "The appearance panel: mode, base color, accent, radius, scale and animations. Binds to a `Look` field.",
        demo(
            appearance_basic,
            "Default",
            "Binds to the showcase state `Look` (`type(s).look`, as in the Customize panel): it changes the whole app.",
            width=26,
        ),
        demo(
            appearance_labels,
            "Custom labels",
            "`labels=` replaces only the given keys; the rest keep their defaults. It changes the same `Look`.",
            width=26,
        ),
        also=("Look",),
        props={
            "target": "A `Look` field of the state.",
            "on_change": "Handler that receives the new `Look`; replaces the automatic write.",
            "labels": (
                "Partial dict that replaces the panel texts. Keys: `title`, `description`, `mode`, `base`, `accent`, "
                "`radius`, `scale`, `motion`, `motion_description`, `default`, `light`, `dark`, `system` and the name "
                "each accent (`blue`, `violet`, `pink`, `red`, `orange`, `yellow`, `green`). An unknown key or a "
                "non-text value raises `ValueError`."
            ),
            "heading": "`False` removes the title and description.",
        },
    )


# ---------------------------------------------------------------- FileDrop


def filedrop_basic(s):
    yield FileDrop(
        on_pick=ChromeState.photos_picked,
        types=IMAGES,
        multiple=True,
        description="PNG or JPG, several. Click or drop (dropping works only in native).",
    )
    if s.chrome.photos:
        yield Column(*(Text(name, mono=True, size="sm") for name in s.chrome.photos), gap=1)


def filedrop_single(s):
    yield FileDrop(on_pick=ChromeState.report_picked, title="Upload report", icon="file-up", types=("PDF (*.pdf)",))
    if s.chrome.report:
        yield Badge(s.chrome.report, tone="outline")


@docs("chrome", "FileDrop")
def file_drop(s):
    yield page(
        "FileDrop",
        "An area to choose files. A click opens the native open dialog; it works only in native mode.",
        demo(
            filedrop_basic,
            "Default",
            "`on_pick` receives the tuple of paths. Dropping a file on the area is not handled.",
            width=26,
        ),
        demo(filedrop_single, "One file", "Without `multiple`, the dialog accepts only one.", width=26),
        props={
            "on_pick": "Handler that receives the tuple of paths.",
            "title": "Title of the area.",
            "description": "Hint text below the title.",
            "icon": "Ícone Lucide.",
            "types": "Dialog filters, like `Images (*.png;*.jpg)`.",
            "multiple": "Allows choosing several files.",
            "disabled": "Turns the area off.",
        },
    )
