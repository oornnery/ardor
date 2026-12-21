"""The Appearance page."""

from __future__ import annotations

from ardor import Appearance, Button, Card

from ...components import demo, page, reset_look
from ...registry import docs


def appearance_basic(s):
    yield Card(
        Appearance(type(s).look, heading=False), title="Appearance", description="Applies right away, to the whole app."
    )
    yield Button("Reset", variant="outline", size="sm", on_click=reset_look)


def appearance_labels(s):
    yield Card(
        Appearance(
            type(s).look,
            heading=False,
            labels={"mode": "Mode", "base": "Base color", "accent": "Accent", "radius": "Radius", "scale": "Scale"}
            | {"light": "Light", "dark": "Dark", "system": "System", "default": "Default", "motion": "Animations"}
            | {"motion_description": "Off, changes instantly."},
        ),
        title="Appearance",
        description="Applies right away.",
    )


@docs("chrome", "Appearance")
def appearance(s):
    yield page(
        "Appearance",
        "The appearance panel: mode, base color, accent, radius, scale and animations. Binds to a `Look` field.",
        demo(
            appearance_basic,
            "Default",
            "Binds to the showcase state `Look` (`type(s).look`, as in the Customize panel): it changes the whole app.",
            width=26,
        ),
        demo(
            appearance_labels,
            "Custom labels",
            "`labels=` replaces only the given keys; the rest keep their defaults. It changes the same `Look`.",
            width=26,
        ),
        also=("Look",),
        props={
            "target": "A `Look` field of the state.",
            "on_change": "Handler that receives the new `Look`; replaces the automatic write.",
            "labels": (
                "Partial dict that replaces the panel texts. Keys: `title`, `description`, `mode`, `base`, `accent`, "
                "`radius`, `scale`, `motion`, `motion_description`, `default`, `light`, `dark`, `system` and the name "
                "each accent (`blue`, `violet`, `pink`, `red`, `orange`, `yellow`, `green`). An unknown key or a "
                "non-text value raises `ValueError`."
            ),
            "heading": "`False` removes the title and description.",
        },
    )
