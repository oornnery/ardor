"""The Spinner page."""

from __future__ import annotations

from ardor import Button, Card, Empty, Row, Spinner, Text

from ...components import demo, page
from ...registry import docs


def spinner_basic():
    with Row(gap=3):
        yield Spinner()
        yield Text("Loading...", muted=True)


def spinner_button():
    with Row(gap=3):
        yield Button("Saving", loading=True)
        yield Button("Send", variant="outline", loading=True, disabled=True)


def spinner_block():
    with Card(width="100%"):
        yield Empty(Spinner(), title="Syncing", description="This takes only a few seconds.")


@docs("content", "Spinner")
def spinner_page(s):
    yield page(
        "Spinner",
        "A circular loading indicator, with `role=status` for screen readers.",
        demo(spinner_basic, "Default"),
        demo(spinner_button, "In a button", "`Button(loading=True)` already brings the spinner."),
        demo(spinner_block, "In a block", "Inside an `Empty`, to fill an area.", width=24),
        props={"label": "The text read by screen readers (default `Loading`)."},
    )
