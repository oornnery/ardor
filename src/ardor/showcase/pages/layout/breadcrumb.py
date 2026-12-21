"""The Breadcrumb page."""

from __future__ import annotations

from ardor import Breadcrumb, MenuItem, Text

from ...components import demo, page
from ...registry import docs
from .state import LayoutState


def breadcrumb_basic(s):
    items = [("Projects", "Projects"), ("Ardor", "Ardor"), ("Components", "Components")]
    yield Breadcrumb(items, on_click=LayoutState.pick_crumb)
    yield Text(f"You clicked: {s.layout.crumb}", muted=True, size="sm")


def breadcrumb_long():
    yield Breadcrumb(
        [
            ("Home", "/"),
            ("Customers", "/customers"),
            ("Ann Smith", "/customers/ann"),
            ("Orders", "/customers/ann/orders"),
            ("#1042", ""),
        ],
    )


def breadcrumb_menu(s):
    siblings = [
        MenuItem(name, LayoutState.pick_crumb, name, icon="file-text") for name in ("Roadmap", "Ideas", "Retro")
    ]
    yield Breadcrumb(
        [("Notes", "Notes"), ("Planning", "Planning", siblings), ("Roadmap", "Roadmap")],
        on_click=LayoutState.pick_crumb,
    )
    yield Text(f"You clicked: {s.layout.crumb}", muted=True, size="sm")


@docs("layout", "Breadcrumb")
def breadcrumb_page(s):
    yield page(
        "Breadcrumb",
        "The path to the current page. The last item is where the user is.",
        demo(
            breadcrumb_basic,
            "Default",
            "`items` is a list of `(label, value)`; the click sends the value to the handler.",
        ),
        demo(breadcrumb_long, "Long path"),
        demo(
            breadcrumb_menu,
            "Item menus",
            "A third element, a list of `MenuItem`, adds a chevron that opens it: the sibling or child pages.",
        ),
        props={
            "items": "List of `(label, value)` or `(label, value, menu)`, where `menu` is a list of `MenuItem`.",
            "on_click": "Handler that receives the value of the clicked item.",
            "to": "With `True`, the values are pages of `App(pages=...)` and the click navigates by itself.",
            "label": "Name of the path for screen readers.",
        },
    )
