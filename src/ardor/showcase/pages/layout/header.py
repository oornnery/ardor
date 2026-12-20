"""The Header page."""

from __future__ import annotations

from ardor import Badge, Button, Column, Header, Icon, Spacer, Text

from ...components import BOX, demo, page
from ...registry import docs
from .state import LayoutState


def header_basic(s):
    with Column(width="100%", css=BOX):
        yield Header(
            "Projects",
            Button("New project", icon="plus", size="sm", on_click=LayoutState.notify, value="Project created"),
        )


def header_actions():
    with Column(width="100%", css=BOX), Header("Dashboard"):
        yield Button(icon="bell", variant="ghost", size="sm", tooltip="Notices")
        yield Button(icon="settings", variant="ghost", size="sm", tooltip="Settings")
        yield Badge("Pro", tone="secondary")


def header_free():
    with Column(width="100%", css=BOX), Header():
        yield Icon("layers")
        yield Text("ardor", weight="semibold")
        yield Spacer()
        yield Button("Sign in", variant="ghost", size="sm")


@docs("layout", "Header")
def header_page(s):
    yield page(
        "Header",
        "The top bar: the title on the left and the actions on the right.",
        demo(header_basic, "Default", width=40),
        demo(header_actions, "Several actions", "The children stay together, on the right.", width=40),
        demo(header_free, "Free", "Without `title`, the children fill the bar: a `Spacer` pushes the rest.", width=40),
        props={"title": "The title on the left; the first text argument works too."},
    )
