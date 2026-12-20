"""The Link page."""

from __future__ import annotations

from ardor import Column, Link, Row, Text

from ...components import demo, page
from ...registry import docs
from .state import ActionsState


def link_external(s):
    with Row(gap=4):
        yield Link("Documentation", href="https://ui.shadcn.com")
        yield Link("Repository", href="https://github.com")


def link_handler(s):
    with Column(gap=2, align="center"):
        with Row(gap=4):
            yield Link("Open orders", on_click=ActionsState.link_pick, value="Orders")
            yield Link("Open customers", on_click=ActionsState.link_pick, value="Customers")
        yield Text(f"{s.actions.link_clicks} opens", muted=True, size="sm")


def link_page(s):
    with Row(gap=2, align="center"):
        yield Text("Want to see the buttons?", muted=True)
        yield Link("Go to Button", to="button")


@docs("actions", "Link")
def link(s):
    yield page(
        "Link",
        "Text that leads somewhere: an address, an app page or a handler.",
        demo(
            link_external,
            "Address",
            "`href` opens in the browser, in another tab. Only http, https, mailto, anchors and paths.",
        ),
        demo(link_handler, "With a handler", "`on_click` and `value` do whatever action you want."),
        demo(link_page, "Another page", '`to="button"` navigates between the `App(pages=...)` pages.'),
        props={
            "text": "The link text.",
            "href": "External address. Unsafe schemes (`javascript:`) raise an error.",
            "on_click": "Handler for internal actions.",
            "value": "What the handler receives.",
            "to": "A page of `App(pages=...)`, instead of `on_click`.",
        },
    )
