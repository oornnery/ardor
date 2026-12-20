"""The Switch page."""

from __future__ import annotations

from ardor import Column, Row, Switch, Text

from ...components import demo, page
from ...registry import docs
from .state import InputsState


def switch_basic(s):
    yield Switch(InputsState.airplane, "Airplane mode")
    yield Text("No network." if s.inputs.airplane else "Connected.", muted=True, size="sm")


def switch_settings(s):
    with Column(gap=4):
        yield Switch(InputsState.updates, "Updates", description="Installs by itself, overnight with `cron`.")
        yield Switch(InputsState.marketing, "Offers", description="Promotions and news by email.")


def switch_icon_only(s):
    with Row(gap=3):
        yield Switch(InputsState.updates, aria_label="Updates")
        yield Switch(InputsState.marketing, aria_label="Offers")
        yield Text("Updates and offers, with no text next to them.", muted=True, size="sm")


def switch_disabled(s):
    with Column(gap=3):
        yield Switch(False, "Unavailable", disabled=True)
        yield Switch(True, "Required", disabled=True)


@docs("inputs", "Switch")
def switch(s):
    yield page(
        "Switch",
        "Turns on and off. With `description`, it becomes the settings row: text on the left, switch on the right.",
        demo(switch_basic, "Default"),
        demo(switch_settings, "Settings row", width=26),
        demo(switch_icon_only, "Switch only", "No visible text (narrow lists): `aria_label` gives the name."),
        demo(switch_disabled, "Disabled"),
        props={
            "target": "A boolean field of the state.",
            "label": "The text next to the switch.",
            "aria_label": "Name for the screen reader when there is no visible `label`.",
            "description": "Supporting text, with `code`, **bold**, *italic* and links; becomes the settings row.",
            "on_change": "Handler that receives the value; replaces the automatic write.",
            "disabled": "Turns the switch off.",
        },
    )
