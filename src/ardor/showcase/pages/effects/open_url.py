"""The open_url page."""

from __future__ import annotations

from ardor import Button, Row

from ...components import demo, page
from ...registry import docs
from .state import SysState


def open_url_basic(s):
    with Row(gap=2, wrap=True, justify="center"):
        yield Button("Open GitHub", icon="external-link", variant="outline", on_click=SysState.open_github)


@docs("effects", "open_url")
def open_url_page(s):
    yield page(
        "open_url",
        "Opens an address in the system browser. Only `http` and `https`: anything else raises `ValueError`. "
        "With `--web` the page opens it in a new tab.",
        demo(open_url_basic, "Default", "Really opens in native mode; the `Tester` only records the address."),
        props={"url": "An `http` or `https` address."},
    )
