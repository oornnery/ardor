"""The DescriptionList page."""

from __future__ import annotations

from ardor import Badge, Button, Card, DescriptionList, Row, Text

from ...components import demo, page
from ...registry import docs
from .state import ContentState

ACCOUNT = {"Name": "Ann Smith", "Email": "ann@example.com", "Plan": "Pro", "Since": "03/12/2024"}


def descriptions_horizontal():
    yield DescriptionList(ACCOUNT, width="100%")


def descriptions_vertical():
    yield DescriptionList(ACCOUNT, orientation="vertical")


def descriptions_card():
    with Card(title="Order details", description="Order #1042", width="100%"):
        yield DescriptionList(
            [("Status", "Shipped"), ("Total", "$1,299.90"), ("Delivery", "Courier, 3 business days")],
        )


def descriptions_components(s):
    plan = s.content.plan_pro
    yield DescriptionList(
        {
            "Status": Badge("Active", tone="secondary"),
            "Plan": Row(Text("Pro" if plan else "Free", weight="medium"), Button(
                "Downgrade" if plan else "Upgrade", variant="outline", size="sm", on_click=ContentState.toggle_plan,
            ), gap=2, align="center"),
            "Email": "ann@example.com",
        },
        width="100%",
    )  # fmt: skip


@docs("content", "DescriptionList")
def description_list_page(s):
    yield page(
        "DescriptionList",
        "Label and value pairs in a `<dl>`: the data of an account, an order, a file.",
        demo(descriptions_horizontal, "Horizontal", "The label sits beside the value. Accepts a dict.", width=30),
        demo(descriptions_vertical, "Vertical", '`orientation="vertical"` stacks label and value.'),
        demo(descriptions_card, "In a card", "Also accepts a list of pairs.", width=30),
        demo(
            descriptions_components,
            "Components as values",
            "A value is text or any component: a `Badge`, a `Row` with a button. The button changes the state.",
            width=30,
        ),
        props={
            "items": "A dict or a list of `(label, value)` pairs; a value is text or a component.",
            "orientation": "`horizontal` (default) or `vertical`.",
        },
    )
