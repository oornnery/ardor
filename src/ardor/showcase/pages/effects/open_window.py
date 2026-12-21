"""The open_window page."""

from __future__ import annotations

from ardor import Badge, Button, Column, Row, Text, TitleBar, window_open

from ...components import demo, page
from ...registry import docs
from .state import INSPECTOR, WindowsState


def inspector(s):
    """The extra window view: registered in `App(windows={"inspector": inspector})`."""
    with Column(gap=0, grow=True):
        yield TitleBar("Inspector")
        with Column(gap=3, pad=6, align="center"):
            yield Text("The same state, in another window", muted=True, size="sm")
            yield Badge(f"count: {s.windows.count}", tone="outline")
            yield Button("Add from here", icon="plus", on_click=WindowsState.add)


def open_window_basic(s):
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
            open_window_basic,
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
