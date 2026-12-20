"""The RadioGroup page."""

from __future__ import annotations

from ardor import RadioGroup, Text

from ...components import demo, page
from ...registry import docs
from .state import InputsState


def radio_basic(s):
    yield RadioGroup(
        InputsState.plan,
        [("free", "Free"), ("pro", "Pro"), ("team", "Team")],
        label="Plan",
    )
    yield Text(f"Chosen plan: {s.inputs.plan}", muted=True, size="sm")


def radio_description(s):
    yield RadioGroup(
        InputsState.shipping,
        [("standard", "Standard (5 days)"), ("express", "Express (2 days)")],
        label="Delivery",
        description="The time counts from payment.",
    )


def radio_horizontal(s):
    yield RadioGroup(InputsState.radio_h, [("s", "S"), ("m", "M"), ("l", "L")], label="Size", orientation="horizontal")


def radio_options_desc(s):
    yield RadioGroup(
        InputsState.plan_desc,
        [
            ("free", "Free", "To try it out, with limits."),
            ("pro", "Pro", "For daily use."),
            ("team", "Team", "Several people, one account."),
        ],
        label="Plan",
    )


def radio_disabled(s):
    yield RadioGroup("a", [("a", "Option A"), ("b", "Option B")], disabled=True)


@docs("inputs", "RadioGroup")
def radio_group(s):
    yield page(
        "RadioGroup",
        "One option among a few, with the keyboard arrows.",
        demo(radio_basic, "Default"),
        demo(radio_description, "With description"),
        demo(radio_horizontal, "Horizontal", '`orientation="horizontal"` puts the options side by side.'),
        demo(radio_options_desc, "Description per option", "The third item of an option is the description."),
        demo(radio_disabled, "Disabled"),
        props={
            "target": "The field with the chosen value.",
            "options": "List of `(value, label)` or `(value, label, description)`.",
            "orientation": "`vertical` (default) or `horizontal`.",
            "label": "Group name.",
            "description": "Supporting text.",
            "on_change": "Handler that receives the value; replaces the automatic write.",
            "disabled": "Turns the group off.",
        },
    )
