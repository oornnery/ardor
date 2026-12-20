"""Próprios: Html, Element, JsComponent e raw, as saídas de emergência."""

from __future__ import annotations

from typing import Any

from ardor import Button, Column, Element, Field, Html, Input, JsComponent, Row, State, Text, raw, toast

from ..kit import demo, page
from ..registry import docs


class Gauge(JsComponent):
    """Medidor desenhado pelo JS de `examples/custom/gauge.js`."""

    kind = "gauge"
    script = "../../custom/gauge.js"
    style = "../../custom/gauge.css"

    def __init__(self, value: float, label: str, *, on_click: Any = None, **props: Any) -> None:
        super().__init__(value=value, label=label, **props)
        self.on("click", on_click)


SNIPPET = "<strong>negrito</strong> e <em>itálico</em>"
GAUGE_CLASS = """```python
class Gauge(JsComponent):
    kind = "gauge"
    script = "gauge.js"
    style = "gauge.css"

    def __init__(self, value, label, **props):
        super().__init__(value=value, label=label, **props)
```"""
PILL = "border:0;border-radius:999px;padding:.25rem .75rem;cursor:pointer;background:var(--accent)"
CSS_NOTE = 'O JS registra o tipo com `UI.kind("gauge", {create, update})` e a classe aponta para o arquivo.'


class CustomState(State):
    name: Field = Field('<b onclick="alert(1)">Maria</b>')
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
        toast(f"O medidor marca {value:.0f}%")

    def box_click(self) -> None:
        self.box_clicks += 1


# ---------------------------------------------------------------- Html


def html_basic(s):
    name = s.custom.name.value
    yield Input(s.custom.name, label="Digite HTML: ele aparece como texto, nunca roda")
    yield Html(t"""
        <div style="padding:.75rem;border:1px dashed var(--border);border-radius:var(--radius)">
          <p style="margin:0 0 .5rem">Olá, <strong>{name}</strong>!</p>
          <button onclick={CustomState.like} style={PILL}>Curtir ({s.custom.likes})</button>
        </div>
    """)


@docs("custom", "Html")
def html_page(s):
    yield page(
        "Html",
        "HTML escrito com t-string (PEP 750). O que vem de `{...}` é escapado; `on*=` só aceita função Python.",
        demo(
            html_basic,
            "Padrão",
            "Tags dentro do texto digitado aparecem como texto. `<script>` e `javascript:` são recusados.",
            width=30,
        ),
        props={
            "template": 'Uma t-string: `Html(t"<p>{texto}</p>")`.',
            "key": "Identidade do nó entre desenhos.",
        },
    )


# ---------------------------------------------------------------- Element


def element_basic(s):
    yield Element(
        "section",
        Element("h4", text="Resumo do pedido", style={"margin": "0"}),
        Element("p", text="3 itens · R$ 189,90", style={"margin": "0", "color": "var(--muted-foreground)"}),
        style={"padding": "1rem", "border": "1px solid var(--border)", "border-radius": "var(--radius)"},
        attrs={"aria-label": "Resumo do pedido"},
    )


def element_click(s):
    yield Element(
        "div",
        text=f"Clicado {s.custom.box_clicks} vezes",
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
        "Qualquer tag HTML com classes, estilo e atributos escapados, sem escrever markup.",
        demo(element_basic, "Padrão", "Os filhos são nós da lib ou outros `Element`.", width=22),
        demo(element_click, "Com clique", "`on_click` recebe uma função Python."),
        props={
            "tag": "O nome da tag. `script`, `iframe` e parentes são recusados.",
            "classes": "Classes CSS: texto ou lista.",
            "style": "Dicionário de estilo.",
            "attrs": "Atributos (`on*` é recusado; URLs inseguras também).",
            "text": "Texto do elemento.",
            "on_click": "Handler Python chamado no clique.",
        },
    )


# ---------------------------------------------------------------- JsComponent


def js_basic(s):
    with Column(align="center", gap=3):
        yield Gauge(s.custom.cpu, "CPU", on_click=CustomState.gauge_clicked)
        with Row(gap=2):
            yield Button(icon="minus", variant="outline", on_click=CustomState.less, tooltip="Menos")
            yield Button(icon="plus", variant="outline", on_click=CustomState.more, tooltip="Mais")


@docs("custom", "JsComponent")
def js_component(s):
    yield page(
        "JsComponent",
        "Seu próprio componente com JS e CSS. O módulo registra o tipo no renderizador e a classe aponta para ele.",
        demo(js_basic, "Padrão", f"{CSS_NOTE}\n\n{GAUGE_CLASS}", width=20),
        props={
            "kind": "O nome do tipo, o mesmo do `UI.kind(...)` do JS.",
            "script": "Arquivo JS, relativo à classe.",
            "style": "Arquivo CSS opcional.",
        },
    )


# ---------------------------------------------------------------- raw


def raw_basic(s):
    yield Text("Sem raw (escapado):", muted=True, size="sm")
    yield Html(t"<p style='margin:0'>{SNIPPET}</p>")
    yield Text("Com raw (confiável):", muted=True, size="sm")
    yield Html(t"<p style='margin:0'>{raw(SNIPPET)}</p>")


@docs("custom", "raw")
def raw_page(s):
    yield page(
        "raw",
        "Marca um texto como HTML confiável. É o único jeito de pular o escape: use só com texto que você escreveu.",
        demo(
            raw_basic,
            "Padrão",
            "O texto é o mesmo; só o segundo vira negrito e itálico. Nunca passe a entrada de uma pessoa por `raw`.",
            width=30,
        ),
        props={"value": "O texto de HTML a confiar. É uma subclasse de `str`."},
    )
