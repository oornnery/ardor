"""The Fieldset page."""

from __future__ import annotations

from ardor import Checkbox, Fieldset, Input, Row, Switch, Text

from ...components import demo, page
from ...registry import docs
from .state import InputsState


def fieldset_basic(s):
    with Fieldset(legend="Address", description="Where we deliver the order."):
        yield Input(s.inputs.street, label="Street", placeholder="12 Maple Street")
        with Row(gap=3):
            yield Input(s.inputs.city, label="City", placeholder="Springfield")
            yield Input(s.inputs.zip, label="ZIP", placeholder="62701")
    parts = (s.inputs.street.value, s.inputs.city.value, s.inputs.zip.value)
    yield Text(", ".join(p for p in parts if p) or "Empty address", muted=True, size="sm")


def fieldset_disabled(s):
    with Fieldset(legend="Billing", description="Turned off: the children inherit it.", disabled=True):
        yield Input("", label="Card", placeholder="0000 0000 0000 0000")
        yield Checkbox(False, "Save for later")


def fieldset_check(s):
    with Fieldset(legend="Preferences"):
        yield Checkbox(InputsState.updates, "Get news")
        yield Switch(InputsState.airplane, "Airplane mode")


@docs("inputs", "Fieldset")
def fieldset(s):
    yield page(
        "Fieldset",
        "A group of fields with a legend and description. It is a real `<fieldset>`: `disabled` "
        "turns the children off.",
        demo(fieldset_basic, "Default", width=30),
        demo(fieldset_disabled, "Disabled", width=30),
        demo(fieldset_check, "Other controls", "Any control works as a child."),
        props={
            "legend": "The group title.",
            "description": "Supporting text under the legend.",
            "disabled": "Turns off all the controls inside.",
        },
    )
