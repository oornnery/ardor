"""The Element page."""

from __future__ import annotations

from ardor import Element

from ...components import demo, page
from ...registry import docs
from .state import CustomState


def element_basic(s):
    yield Element(
        "section",
        Element("h4", text="Order summary", style={"margin": "0"}),
        Element("p", text="3 items · $189.90", style={"margin": "0", "color": "var(--muted-foreground)"}),
        style={"padding": "1rem", "border": "1px solid var(--border)", "border-radius": "var(--radius)"},
        attrs={"aria-label": "Order summary"},
    )


def element_click(s):
    yield Element(
        "div",
        text=f"Clicked {s.custom.box_clicks} times",
        classes="pill",
        style={
            "padding": ".5rem 1rem",
            "border-radius": "999px",
            "background": "var(--accent)",
            "cursor": "pointer",
        },
        on_click=CustomState.box_click,
    )


@docs("custom", "Element")
def element_page(s):
    yield page(
        "Element",
        "Any HTML tag with escaped classes, style and attributes, without writing markup.",
        demo(element_basic, "Default", "Children are lib nodes or other `Element`s.", width=22),
        demo(element_click, "With a click", "`on_click` takes a Python function."),
        props={
            "tag": "The tag name. `script`, `iframe` and the like are refused.",
            "classes": "CSS classes: text or list.",
            "style": "Style dictionary.",
            "attrs": "Attributes (`on*` is refused; so are unsafe URLs).",
            "text": "Element text.",
            "on_click": "Python handler called on click.",
        },
    )
