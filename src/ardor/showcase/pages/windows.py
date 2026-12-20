"""Windows: `open_window`, `close_window`, `window_open` and `TitleBar`. The extra window shows the same state."""

from __future__ import annotations

from ardor import Badge, Button, Column, Row, State, Text, TitleBar, close_window, open_window, window_open

from ..kit import demo, page
from ..registry import docs

INSPECTOR = "inspector"


class WindowsState(State):
    count: int = 0

    def add(self) -> None:
        self.count += 1

    def toggle(self) -> None:
        if window_open(INSPECTOR):
            close_window(INSPECTOR)
        else:
            open_window(INSPECTOR, title="Inspector", size=(360, 260), frameless=True)


def inspector(s):
    """The extra window view: registered in `App(windows={"inspector": inspector})`."""
    with Column(gap=0, grow=True):
        yield TitleBar("Inspector")
        with Column(gap=3, pad=6, align="center"):
            yield Text("The same state, in another window", muted=True, size="sm")
            yield Badge(f"count: {s.windows.count}", tone="outline")
            yield Button("Add from here", icon="plus", on_click=WindowsState.add)


def window_basic(s):
    with Row(gap=2, align="center", wrap=True, justify="center"):
        opened = window_open(INSPECTOR)
        yield Button(
            "Close the inspector" if opened else "Open the inspector",
            icon="app-window",
            variant="outline",
            on_click=WindowsState.toggle,
        )
        yield Button("Add", icon="plus", on_click=WindowsState.add)
        yield Badge(f"count: {s.windows.count}", tone="outline")


@docs("effects", "open_window")
def open_window_page(s):
    yield page(
        "open_window",
        "Opens an extra window declared in `App(windows={...})`. It shows the same state: a change "
        "updates every window. `close_window(name)` closes it and `window_open(name)` tells whether it is open. "
        "Native app only.",
        demo(
            window_basic,
            "Default",
            "Add here and watch the inspector change; add there and watch this page. Closing the "
            "main window closes all.",
        ),
        props={
            "name": "The name given in `App(windows=...)`.",
            "title": "The window title.",
            "size": "`(width, height)` in pixels.",
            "frameless": "No system frame; use with `TitleBar`.",
        },
        also=("close_window", "window_open"),
    )


def titlebar_basic(s):
    with Column(width="100%", css={"border": "1px solid var(--border)", "border-radius": "var(--radius)"}):
        with TitleBar("Notes"):
            yield Badge("draft", tone="outline")
        with Column(pad=6):
            yield Text("Window content.", muted=True, size="sm")


@docs("chrome", "TitleBar")
def titlebar_page(s):
    yield page(
        "TitleBar",
        "The title bar of a frameless window (`App(frameless=True)`): drags the window by the title, "
        "children on the right and the minimize, maximize and close buttons.",
        demo(
            titlebar_basic,
            "Default",
            "This showcase has a frame, so only the bar with the title shows here. "
            "Open the inspector on the `open_window` page to see the buttons.",
            width=30,
        ),
        props={"title": "The text; without it, the window title."},
    )
