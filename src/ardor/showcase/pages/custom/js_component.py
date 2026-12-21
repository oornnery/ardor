"""The JsComponent page."""

from __future__ import annotations

from typing import Any

from ardor import Button, Column, JsComponent, Row

from ...components import demo, page
from ...registry import docs
from .state import CustomState


class Gauge(JsComponent):
    """A gauge drawn by the JS in `gauge.js`, next to the showcase."""

    kind = "gauge"
    script = "gauge.js"
    style = "gauge.css"

    def __init__(self, value: float, label: str, *, on_click: Any = None, **props: Any) -> None:
        super().__init__(value=value, label=label, **props)
        self.on("click", on_click)


GAUGE_CLASS = """```python
class Gauge(JsComponent):
    kind = "gauge"
    script = "gauge.js"
    style = "gauge.css"

    def __init__(self, value, label, **props):
        super().__init__(value=value, label=label, **props)
```"""


CSS_NOTE = 'The JS registers the type with `UI.kind("gauge", {create, update})` and the class points to the file.'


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
