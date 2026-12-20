"""Custom: Html, Element, JsComponent and raw, the escape hatches."""

from __future__ import annotations

from typing import Any

from ardor import Button, Column, Element, Field, Html, Input, JsComponent, Row, State, Text, raw, toast

from ..kit import demo, page
from ..registry import docs


class Gauge(JsComponent):
    """A gauge drawn by the JS in `gauge.js`, next to the showcase."""

    kind = "gauge"
    script = "../gauge.js"
    style = "../gauge.css"

    def __init__(self, value: float, label: str, *, on_click: Any = None, **props: Any) -> None:
        super().__init__(value=value, label=label, **props)
        self.on("click", on_click)


SNIPPET = "<strong>bold</strong> and <em>italic</em>"
GAUGE_CLASS = """```python
class Gauge(JsComponent):
    kind = "gauge"
    script = "gauge.js"
    style = "gauge.css"

    def __init__(self, value, label, **props):
        super().__init__(value=value, label=label, **props)
```"""
PILL = "border:0;border-radius:999px;padding:.25rem .75rem;cursor:pointer;background:var(--accent)"
CSS_NOTE = 'The JS registers the type with `UI.kind("gauge", {create, update})` and the class points to the file.'


class CustomState(State):
    name: Field = Field('<b onclick="alert(1)">Alex</b>')
    likes: int = 0
    cpu: float = 42.0
    box_clicks: int = 0

    def like(self) -> None:
        self.likes += 1

    def more(self) -> None:
        self.cpu = min(100.0, self.cpu + 9)

    def less(self) -> None:
        self.cpu = max(0.0, self.cpu - 9)

    def gauge_clicked(self, value: float) -> None:
        toast(f"The gauge reads {value:.0f}%")

    def box_click(self) -> None:
        self.box_clicks += 1


# ---------------------------------------------------------------- Html


def html_basic(s):
    name = s.custom.name.value
    yield Input(s.custom.name, label="Type HTML: it shows as text and never runs")
    yield Html(t"""
        <div style="padding:.75rem;border:1px dashed var(--border);border-radius:var(--radius)">
          <p style="margin:0 0 .5rem">Hello, <strong>{name}</strong>!</p>
          <button onclick={CustomState.like} style={PILL}>Like ({s.custom.likes})</button>
        </div>
    """)


@docs("custom", "Html")
def html_page(s):
    yield page(
        "Html",
        "HTML as a t-string (PEP 750). What comes from `{...}` is escaped; `on*=` takes a Python function only.",
        demo(
            html_basic,
            "Default",
            "Tags inside the typed text show as text. `<script>` and `javascript:` are refused.",
            width=30,
        ),
        props={
            "template": 'A t-string: `Html(t"<p>{text}</p>")`.',
            "key": "Identity of the node across redraws.",
        },
    )


# ---------------------------------------------------------------- Element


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


# ---------------------------------------------------------------- JsComponent


def js_basic(s):
    with Column(align="center", gap=3):
        yield Gauge(s.custom.cpu, "CPU", on_click=CustomState.gauge_clicked)
        with Row(gap=2):
            yield Button(icon="minus", variant="outline", on_click=CustomState.less, tooltip="Less")
            yield Button(icon="plus", variant="outline", on_click=CustomState.more, tooltip="More")


@docs("custom", "JsComponent")
def js_component(s):
    yield page(
        "JsComponent",
        "Your own component with JS and CSS. The module registers the type in the renderer and the class points to it.",
        demo(js_basic, "Default", f"{CSS_NOTE}\n\n{GAUGE_CLASS}", width=20),
        props={
            "kind": "The type name, the same as the JS `UI.kind(...)`.",
            "script": "JS file, relative to the class.",
            "style": "Optional CSS file.",
        },
    )


# ---------------------------------------------------------------- raw


def raw_basic(s):
    yield Text("Without raw (escaped):", muted=True, size="sm")
    yield Html(t"<p style='margin:0'>{SNIPPET}</p>")
    yield Text("With raw (trusted):", muted=True, size="sm")
    yield Html(t"<p style='margin:0'>{raw(SNIPPET)}</p>")


@docs("custom", "raw")
def raw_page(s):
    yield page(
        "raw",
        "Marks a text as trusted HTML. It is the only way to skip escaping: use it only with text you wrote.",
        demo(
            raw_basic,
            "Default",
            "The text is the same; only the second turns bold and italic. Never pass a person's input through `raw`.",
            width=30,
        ),
        props={"value": "The HTML text to trust. It is a subclass of `str`."},
    )
