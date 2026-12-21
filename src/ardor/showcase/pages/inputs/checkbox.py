"""The Checkbox page."""

from __future__ import annotations

from ardor import Button, Checkbox, Column

from ...components import demo, page
from ...registry import docs
from .state import InputsState


def check_basic(s):
    yield Checkbox(InputsState.terms, "I accept the terms of use")
    yield Button("Continue", disabled=not s.inputs.terms, on_click=InputsState.accept_terms)


def check_description(s):
    yield Checkbox(InputsState.updates, "Get news", description="One email a month, at most.")


def check_all(s):
    i = s.inputs
    marked = sum((i.option_a, i.option_b, i.option_c))
    with Column(gap=2, align="start"):
        yield Checkbox(marked == 3, "Check all", indeterminate=0 < marked < 3, on_change=InputsState.set_all)
        with Column(gap=2, pad=0, css={"padding-left": "1.5rem"}):
            yield Checkbox(InputsState.option_a, "Notifications")
            yield Checkbox(InputsState.option_b, "Reminders")
            yield Checkbox(InputsState.option_c, "Weekly digest")


def check_disabled(s):
    with Column(gap=2):
        yield Checkbox(False, "Unavailable", disabled=True)
        yield Checkbox(True, "Always on", disabled=True)


@docs("inputs", "Checkbox")
def checkbox(s):
    yield page(
        "Checkbox",
        "A native checkbox, with label, description and the mixed state.",
        demo(check_basic, "Default"),
        demo(check_description, "With description"),
        demo(check_all, "Mixed state", "`indeterminate` marks the parent when only some children are on."),
        demo(check_disabled, "Disabled"),
        props={
            "target": "A boolean field of the state.",
            "label": "The text next to the box.",
            "indeterminate": "Shows the dash of the mixed state.",
            "description": "Supporting text under the label.",
            "on_change": "Handler that receives the value; replaces the automatic write.",
            "disabled": "Turns the box off.",
        },
    )
