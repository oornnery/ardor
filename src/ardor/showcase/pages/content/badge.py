"""The Badge page."""

from __future__ import annotations

from ardor import Badge, Row, Text

from ...components import demo, page
from ...registry import docs


def badge_tones():
    with Row(wrap=True, gap=2, justify="center"):
        yield Badge("Default")
        yield Badge("Secondary", tone="secondary")
        yield Badge("Outline", tone="outline")
        yield Badge("Success", tone="success")
        yield Badge("Warning", tone="warning")
        yield Badge("Error", tone="destructive")
        yield Badge("Info", tone="info")


def badge_dot():
    with Row(wrap=True, gap=2, justify="center"):
        yield Badge("Recording", tone="outline", dot="destructive")
        yield Badge("Online", tone="outline", dot="success")
        yield Badge("In review", tone="warning", dot=True)


def badge_context():
    with Row(gap=2):
        yield Text("Order #1042", weight="medium")
        yield Badge("Paid", tone="success")
        yield Badge("3 items", tone="secondary")


@docs("content", "Badge")
def badge_page(s):
    yield page(
        "Badge",
        "A short label for status, count or category.",
        demo(badge_tones, "Tones", "`tone` picks the color by meaning: success, warning, error."),
        demo(badge_dot, "With a dot", '`dot=True` uses the text color; `dot="success"` picks the color.'),
        demo(badge_context, "In text", "Fits beside a heading or in a list row."),
        props={
            "text": "The badge text.",
            "tone": "`default`, `secondary`, `outline`, `success`, `warning`, `destructive` or `info`.",
            "dot": "A dot before the text: `True` or the dot tone.",
        },
    )
