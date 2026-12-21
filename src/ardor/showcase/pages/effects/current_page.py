"""The current_page page."""

from __future__ import annotations

from ardor import Badge, Row, Text, current_page

from ...components import demo, page
from ...registry import docs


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
