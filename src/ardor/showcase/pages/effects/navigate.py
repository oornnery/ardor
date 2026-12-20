"""The navigate page."""

from __future__ import annotations

from ardor import Button, Row

from ...components import demo, page
from ...registry import docs
from .state import SysState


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
