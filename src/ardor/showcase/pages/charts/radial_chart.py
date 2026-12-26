"""The RadialChart page."""

from __future__ import annotations

from ardor import RadialChart, Slider, Text

from ...components import demo, page
from ...registry import docs
from .samples import chosen, picked
from .state import ChartsState

RINGS = {"Sales": 82, "Support": 64, "Product": 45}


def radial_basic(s):
    yield RadialChart(s.charts.goal, label="Quarter goal")
    yield Slider(ChartsState.goal, min=0, max=100, label="Goal progress")


def radial_rings(s):
    yield RadialChart(RINGS, legend=True, label="Goals by area")


def radial_max(s):
    yield RadialChart({"Raised": 8400}, maximum=12000, center=("$8.4k", "of $12k"), label="Fundraising")


def radial_pick(s):
    yield RadialChart(
        RINGS,
        legend=True,
        on_pick=ChartsState.pick_radial,
        selected=chosen(s.charts.radial_pick),
        label="Goals by area",
    )
    yield Text(picked(s.charts.radial_pick), muted=True)


@docs("charts", "RadialChart")
def radial_chart(s):
    yield page(
        "RadialChart",
        "Progress as a ring: one value, or up to five concentric rings.",
        demo(radial_basic, "Default", "A number becomes a ring with the percentage in the middle.", width=18),
        demo(radial_rings, "Several rings", "A map of name to value, one ring per item.", width=18),
        demo(radial_max, "Another scale and center text", "`maximum` is the value of the full ring.", width=18),
        demo(radial_pick, "Pick a ring", "`on_pick` gets the ring; `selected` highlights it.", width=18),
        props={
            "data": "A number, or a map of name to value (up to five).",
            "maximum": "The value of the full ring.",
            "center": "Middle text.",
            "format": "How the value is written, as in `LineChart`. With it the middle shows the value, not the share.",
            "legend": "Shows the legend.",
            "on_pick": "`handler(state, ChartPick)` on a click or Enter on a ring: index, name, value.",
            "selected": '`("", index)` of the ring to draw highlighted.',
            "label": "Description for screen readers.",
        },
    )
