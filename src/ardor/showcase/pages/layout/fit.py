"""The Fit page."""

from __future__ import annotations

from ardor import Card, Column, Fit, Row, Text

from ...components import demo, page
from ...registry import docs


def fit_basic():
    def card(title: str, **props):
        return Card(Text("Fits any width.", muted=True, size="sm"), title=title, **props)

    def layouts():
        return {
            0: Column(card("One"), card("Two"), gap=2),
            400: Row(card("One", grow=True), card("Two", grow=True), gap=2, align="stretch"),
        }

    with Row(gap=4, align="start", wrap=True):
        yield Column(Text("15rem: stacked", muted=True, size="xs"), Fit(layouts()), width=60, gap=1)
        yield Column(Text("30rem: side by side", muted=True, size="xs"), Fit(layouts()), width=120, gap=1)


@docs("layout", "Fit")
def fit_doc(s):
    yield page(
        "Fit",
        "Switches layout by the width of its own container, not the window.",
        demo(fit_basic, "Two widths", "The key is the minimum width in px; the largest one that fits wins.", width=60),
        props={"options": "`{min_width_px: component}`. All stay mounted; only the chosen one shows."},
    )
