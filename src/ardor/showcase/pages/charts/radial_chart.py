"""The RadialChart page."""

from __future__ import annotations

from ardor import RadialChart, Slider

from ...components import demo, page
from ...registry import docs
from .state import ChartsState

RINGS = {"Sales": 82, "Support": 64, "Product": 45}


def radial_basic(s):
    yield RadialChart(s.charts.goal, label="Quarter goal")
    yield Slider(ChartsState.goal, min=0, max=100, label="Goal progress")


def radial_rings(s):
    yield RadialChart(RINGS, legend=True, label="Goals by area")


def radial_max(s):
    yield RadialChart({"Raised": 8400}, maximum=12000, center=("$8.4k", "of $12k"), label="Fundraising")


@docs("charts", "RadialChart")
def radial_chart(s):
    yield page(
        "RadialChart",
        "Progress as a ring: one value, or up to five concentric rings.",
        demo(radial_basic, "Default", "A number becomes a ring with the percentage in the middle.", width=18),
        demo(radial_rings, "Several rings", "A map of name to value, one ring per item.", width=18),
        demo(radial_max, "Another scale and center text", "`maximum` is the value of the full ring.", width=18),
        props={
            "data": "A number, or a map of name to value (up to five).",
            "maximum": "The value of the full ring.",
            "center": "Middle text.",
            "legend": "Shows the legend.",
            "label": "Description for screen readers.",
        },
    )
