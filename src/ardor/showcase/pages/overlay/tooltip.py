"""The Tooltip page."""

from __future__ import annotations

from ardor import Badge, Button, Row, Tooltip

from ...components import demo, page
from ...registry import docs


def tooltip_basic(s):
    yield Tooltip(Button("Save", icon="save"), "Save (Ctrl+S)")


def tooltip_icons(s):
    with Row(gap=2):
        yield Tooltip(Button(icon="bold", variant="outline"), "Bold")
        yield Tooltip(Button(icon="italic", variant="outline"), "Italic")
        yield Tooltip(Button(icon="underline", variant="outline"), "Underline")


def tooltip_sides(s):
    with Row(gap=2, wrap=True, justify="center"):
        yield Tooltip(Button("Top", variant="outline"), "side='top'", side="top")
        yield Tooltip(Button("Bottom", variant="outline"), "side='bottom'", side="bottom")
        yield Tooltip(Button("Left", variant="outline"), "side='left'", side="left")
        yield Tooltip(Button("Right", variant="outline"), "side='right'", side="right")


def tooltip_align(s):
    with Row(gap=2, wrap=True, justify="center"):
        for align in ("start", "center", "end"):
            yield Tooltip(Button(f"align={align}", variant="outline"), f"align='{align}'", side="bottom", align=align)


def tooltip_delay(s):
    with Row(gap=2, wrap=True, justify="center"):
        yield Tooltip(Button("Instant", variant="outline"), "delay=0", delay=0)
        yield Tooltip(Button("Default (0.3 s)", variant="outline"), "delay=0.3")
        yield Tooltip(Button("Slow", variant="outline"), "delay=1", delay=1)


def tooltip_badge(s):
    yield Tooltip(Badge("Beta", tone="outline"), "May change without notice")


@docs("overlay", "Tooltip")
def tooltip(s):
    yield page(
        "Tooltip",
        "A short hint on mouse hover or keyboard focus of the component.",
        demo(tooltip_basic, "Default", "Hover over the button."),
        demo(tooltip_sides, "Sides", "`side` picks where the hint appears."),
        demo(tooltip_align, "Alignment", "`align` aligns the hint along the component; without space, it flips sides."),
        demo(tooltip_delay, "Delay", "`delay` in seconds; with Tab the hint opens at once. Esc closes it."),
        demo(tooltip_icons, "On icon buttons", "The usual way to name a button that has no text."),
        demo(tooltip_badge, "On any component"),
        props={
            "child": "The component that gets the hint.",
            "text": "The hint text.",
            "side": "Side of the hint: `top` (default), `bottom`, `left` or `right`.",
            "align": "Alignment along the component: `start`, `center` (default) or `end`.",
            "delay": "Seconds until it opens on hover (default 0.3). Keyboard focus opens it at once.",
        },
    )
