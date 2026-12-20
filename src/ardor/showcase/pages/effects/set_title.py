"""The set_title page."""

from __future__ import annotations

from ardor import Button, Input

from ...components import demo, page
from ...registry import docs
from .state import SysState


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
