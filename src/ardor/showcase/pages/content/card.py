"""The Card page."""

from __future__ import annotations

from ardor import Button, Card, CardAction, CardFooter, Grid, Heading, Input, Text

from ...components import demo, page
from ...registry import docs
from .state import ContentState


def card_basic(s):
    with Card(title="Create project", description="Start from a ready-made template.", width="100%"):
        yield Input(s.content.project, label="Name", placeholder="my-project")
        yield CardFooter(
            Button("Clear", variant="outline", on_click=ContentState.clear_project),
            Button("Create", variant="primary", on_click=ContentState.create_project),
        )


def card_action(s):
    with Card(title="Notifications", description="You have 3 unread messages.", width="100%"):
        yield CardAction(Button(icon="settings", variant="ghost", size="sm", tooltip="Settings"))
        for who, what in (("Ann", "commented on your request"), ("Ben", "sent a file"), ("Cara", "mentioned you")):
            yield Text(f"{who} {what}", size="sm")


def card_icon():
    with Grid(cols=2, gap=3, width="100%"):
        yield Card(Text("All 21 steps passed.", muted=True), title="Tests", icon="circle-check", meta="21 of 21")
        yield Card(Text("2 open vulnerabilities.", muted=True), title="Security", icon="shield-alert", meta="2 alerts")


def card_plain():
    with Card(width="100%"):
        yield Heading("$1,299.90", level=2)
        yield Text("Order total, with free shipping.", muted=True, size="sm")


@docs("content", "Card")
def card_page(s):
    yield page(
        "Card",
        "A card to group content: title, description, body, corner action and footer.",
        demo(card_basic, "With a footer", "`CardFooter` puts the actions aligned to the right.", width=24),
        demo(card_action, "Corner action", "`CardAction` sits beside the title.", width=26),
        demo(card_icon, "Icon and meta", "`icon` goes before the title and `meta` after, muted.", width=36),
        demo(card_plain, "Without a header", "Without `title` the card is just the box.", width=22),
        props={
            "title": "The card title.",
            "description": "A supporting line below the title.",
            "icon": "Lucide icon before the title.",
            "meta": 'Muted text after the title (`"21 of 21"`).',
        },
        also=("CardAction", "CardFooter"),
    )
