"""The quit_app page."""

from __future__ import annotations

from ardor import Button

from ...components import demo, page
from ...registry import docs
from .state import SysState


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
