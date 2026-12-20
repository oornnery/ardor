"""Seu próprio HTML, CSS e JS: t-strings com escape, um componente JS (`JsComponent`) e CSS da app.

uv run python examples/custom_html.py [--web]
"""

from typing import Any

from ardor import App, Button, Column, Field, Header, Html, Input, JsComponent, Row, State, ThemeToggle, toast


class Gauge(JsComponent):
    """Medidor desenhado pelo JS de `gauge.js`, que mora com a vitrine."""

    kind = "gauge"
    script = "../src/ardor/showcase/gauge.js"
    style = "../src/ardor/showcase/gauge.css"

    def __init__(self, value: float, label: str, *, on_click: Any = None, **props: Any) -> None:
        super().__init__(value=value, label=label, **props)
        self.on("click", on_click)


class Lab(State):
    cpu: float = 42.0
    name: Field = Field('<script>alert("oi")</script>')
    likes: int = 0

    def more(self) -> None:
        self.cpu = min(100.0, self.cpu + 9)

    def less(self) -> None:
        self.cpu = max(0.0, self.cpu - 9)

    def like(self) -> None:
        self.likes += 1

    def clicked_gauge(self, value: float) -> None:
        toast(f"O medidor marca {value:.0f}%")


def view(s: Lab):
    name = s.name.value
    with Header("HTML, CSS e JS próprios"):
        yield ThemeToggle()
    with Column(gap=5, pad=6):
        yield Input(s.name, label="Digite HTML: ele aparece como texto, nunca roda")
        # tudo que vem de {...} é escapado; onclick= só aceita uma função Python
        yield Html(t"""
            <div class="hello">
              <p>Olá, <strong>{name}</strong>!</p>
              <button class="like" onclick={Lab.like}>Curtir ({s.likes})</button>
            </div>
        """)
        with Row(gap=4, align="center"):
            yield Gauge(s.cpu, "CPU", on_click=Lab.clicked_gauge)
            yield Button(icon="minus", on_click=Lab.less, variant="outline", tooltip="Menos")
            yield Button(icon="plus", on_click=Lab.more, variant="outline", tooltip="Mais")


CSS = """
.hello { display: flex; flex-direction: column; align-items: flex-start; gap: .75rem;
  border: 1px dashed var(--border); border-radius: var(--radius); padding: 1rem; }
.hello p { margin: 0; }
.hello .like { border: 0; background: var(--accent); color: var(--accent-foreground);
  border-radius: 999px; padding: .25rem .75rem; cursor: pointer; }
"""

if __name__ == "__main__":
    App(Lab(), view, title="HTML próprio", css=[CSS]).run()
