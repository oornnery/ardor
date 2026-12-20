"""The Accordion page."""

from __future__ import annotations

from ardor import Accordion, Badge, Collapsible, Text

from ...components import demo, page
from ...registry import docs
from .state import LayoutState


def accordion_basic(s):
    with Accordion(width="100%"):
        yield Collapsible(
            Text("Within 7 days of delivery, no questions asked.", muted=True, size="sm"),
            title="Can I return a product?", open=LayoutState.open_a,
        )  # fmt: skip
        yield Collapsible(
            Text("Card, bank transfer and invoice. We split payments up to 12 times.", muted=True, size="sm"),
            title="Which payment methods?", open=LayoutState.open_b,
        )  # fmt: skip
        yield Collapsible(
            Text("Nationwide, in 3 to 8 business days.", muted=True, size="sm"),
            title="Where do you deliver?", open=LayoutState.open_c,
        )  # fmt: skip


def accordion_single(s):
    with Accordion(single=True, width="100%"):
        with Collapsible(title="Step 1: account", open=True):
            yield Text("Create the user and confirm the email.", muted=True, size="sm")
        with Collapsible(title="Step 2: team"):
            yield Text("Invite the people who will work with you.", muted=True, size="sm")
        with Collapsible(title="Step 3: done"):
            yield Text("Open the dashboard and start.", muted=True, size="sm")


def accordion_rich(s):
    with Accordion(width="100%"):
        with Collapsible(title="Free plan", open=True):
            yield Text("1 project · 100 MB", muted=True, size="sm")
        with Collapsible(title="Pro plan"):
            yield Text("Unlimited projects · 50 GB", muted=True, size="sm")
            yield Badge("Most popular", tone="success")


@docs("layout", "Accordion")
def accordion_page(s):
    yield page(
        "Accordion",
        "Several collapsible sections in one list, with joined borders.",
        demo(
            accordion_basic,
            "Frequently asked questions",
            "Each `Collapsible` binds to its own field; opening one does not close the others.",
            width=34,
        ),
        demo(accordion_single, "Only one open", "`single=True` closes the others when one opens.", width=34),
        demo(accordion_rich, "With free content", "The body of each section takes any component.", width=34),
        props={
            "gap": "Space between sections (default: joined borders).",
            "single": "`True`: opening a section closes the others.",
        },
        also=("Collapsible",),
    )
