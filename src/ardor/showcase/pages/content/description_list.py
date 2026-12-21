"""The DescriptionList page."""

from __future__ import annotations

from ardor import Card, DescriptionList

from ...components import demo, page
from ...registry import docs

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


@docs("content", "DescriptionList")
def description_list_page(s):
    yield page(
        "DescriptionList",
        "Label and value pairs in a `<dl>`: the data of an account, an order, a file.",
        demo(descriptions_horizontal, "Horizontal", "The label sits beside the value. Accepts a dict.", width=30),
        demo(descriptions_vertical, "Vertical", '`orientation="vertical"` stacks label and value.'),
        demo(descriptions_card, "In a card", "Also accepts a list of pairs.", width=30),
        props={
            "items": "A dict or a list of `(label, value)` pairs.",
            "orientation": "`horizontal` (default) or `vertical`.",
        },
    )
