"""Your own HTML, CSS and JS: escaped t-strings, a JS component (`JsComponent`) and app CSS.

uv run python examples/custom_html.py [--web]
"""

from typing import Any

from ardor import App, Button, Column, Field, Header, Html, Input, JsComponent, Row, State, ThemeToggle, toast


class Gauge(JsComponent):
    """Gauge drawn by the JS in `gauge.js`, which lives with the showcase."""

    kind = "gauge"
    script = "../src/ardor/showcase/pages/custom/gauge.js"
    style = "../src/ardor/showcase/pages/custom/gauge.css"

    def __init__(self, value: float, label: str, *, on_click: Any = None, **props: Any) -> None:
        super().__init__(value=value, label=label, **props)
        self.on("click", on_click)


class Lab(State):
    cpu: float = 42.0
    name: Field = Field('<script>alert("hi")</script>')
    likes: int = 0

    def more(self) -> None:
        self.cpu = min(100.0, self.cpu + 9)

    def less(self) -> None:
        self.cpu = max(0.0, self.cpu - 9)

    def like(self) -> None:
        self.likes += 1

    def clicked_gauge(self, value: float) -> None:
        toast(f"The gauge reads {value:.0f}%")


def view(s: Lab):
    name = s.name.value
    with Header("Custom HTML, CSS and JS"):
        yield ThemeToggle()
    with Column(gap=5, pad=6):
        yield Input(s.name, label="Type HTML: it shows as text and never runs")
        # everything from {...} is escaped; onclick= only accepts a Python function
        yield Html(t"""
            <div class="hello">
              <p>Hello, <strong>{name}</strong>!</p>
              <button class="like" onclick={Lab.like}>Like ({s.likes})</button>
            </div>
        """)
        with Row(gap=4, align="center"):
            yield Gauge(s.cpu, "CPU", on_click=Lab.clicked_gauge)
            yield Button(icon="minus", on_click=Lab.less, variant="outline", tooltip="Less")
            yield Button(icon="plus", on_click=Lab.more, variant="outline", tooltip="More")


CSS = """
.hello { display: flex; flex-direction: column; align-items: flex-start; gap: .75rem;
  border: 1px dashed var(--border); border-radius: var(--radius); padding: 1rem; }
.hello p { margin: 0; }
.hello .like { border: 0; background: var(--accent); color: var(--accent-foreground);
  border-radius: 999px; padding: .25rem .75rem; cursor: pointer; }
"""

if __name__ == "__main__":
    App(Lab(), view, title="Custom HTML", css=[CSS]).run()
