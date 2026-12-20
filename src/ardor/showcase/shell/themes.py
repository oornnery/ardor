"""The themes panel: a popover with the appearance controls and the color swatches."""

from __future__ import annotations

from ardor import Appearance, Button, Column, Popover, Row

from ..state import Showcase

SWATCHES = (
    "background",
    "primary",
    "secondary",
    "accent",
    "muted",
    "destructive",
    *(f"chart-{n}" for n in range(1, 6)),
)


def swatch(token: str):
    box = {
        "background": f"var(--{token})",
        "border": "1px solid var(--border)",
        "border-radius": "calc(var(--radius) - 4px)",
    }
    yield Row(width=6, height=6, css=box, tooltip=token, key=token)


def themes_popover(s: Showcase):
    with (
        Popover(
            trigger_icon="palette",
            variant="ghost",
            size="sm",
            tooltip="Themes (Ctrl+,)",
            open=Showcase.themes_open,
            key="themes",
        ),
        Column(gap=4),
    ):
        yield Appearance(Showcase.look, heading=False)
        with Row(gap=1):
            for token in SWATCHES:
                yield from swatch(token)
        yield Button("Reset to default", variant="outline", size="sm", icon="rotate-ccw", on_click=Showcase.reset_look)
