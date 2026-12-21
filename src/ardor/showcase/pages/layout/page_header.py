"""The PageHeader page."""

from __future__ import annotations

from ardor import Badge, Button, PageHeader, Text

from ...components import demo, page
from ...registry import docs
from .state import LayoutState


def pageheader_basic(s):
    yield PageHeader(
        "Accounts",
        Button("New account", icon="plus", on_click=LayoutState.notify, value="Account created"),
        description="Extensions, trunks and queues of your exchange.",
    )


def pageheader_actions():
    yield PageHeader(
        "Sales report",
        Button("Export", variant="outline", icon="download"),
        Button("Share", icon="share-2"),
        description="January to March 2026.",
    )


def pageheader_back(s):
    yield PageHeader(
        "Account 4021",
        Badge("Active", tone="success"),
        description="Opened on 03/12/2025, Pro plan.",
        back="Accounts",
        on_back=LayoutState.go_back,
    )
    yield Text(f"Back clicks: {s.layout.back_clicks}", muted=True, size="sm")


@docs("layout", "PageHeader")
def page_header_page(s):
    yield page(
        "PageHeader",
        "A page header: title, description and the screen actions on the right.",
        demo(pageheader_basic, "Default", width=44),
        demo(pageheader_actions, "Several actions", "Children go to the right, in the order they appear.", width=44),
        demo(
            pageheader_back,
            "With back",
            "`back` shows the link above the title and `on_back` handles the click.",
            width=44,
        ),
        props={
            "title": "The page title.",
            "description": "A supporting line under the title.",
            "back": "Label of the back link, above the title.",
            "on_back": "Handler called when back is clicked.",
        },
    )
