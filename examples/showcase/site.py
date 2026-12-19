"""As páginas fixas: Início e Ajustes (Temas e Atalhos são flutuantes, em shell.py)."""

from __future__ import annotations

from ardor import (
    Button,
    Card,
    Code,
    Column,
    Grid,
    Heading,
    Link,
    Row,
    Switch,
    Text,
    ToggleGroup,
)

from .kit import READING, DemoUi, prose
from .registry import DOCS, GROUPS, ordered
from .state import Showcase

INSTALL = """uv sync --extra qt
uv run python examples/showcase"""
HELLO = """from ardor import App, Button, Column, State, Text


class Counter(State):
    count: int = 0

    def inc(self) -> None:
        self.count += 1


def view(s: Counter):
    with Column(align="center"):
        yield Text(str(s.count), size="xl")
        yield Button("Somar", on_click=Counter.inc)


App(Counter(), view, title="Contador").run()"""


def intro(title: str, description: str):
    with Column(gap=2, key="intro"):
        yield Heading(title, level=1)
        yield prose(description, size="base")


# ---------------------------------------------------------------- Início


def group_card(key: str):
    group = GROUPS[key]
    docs = ordered(key)
    with Card(
        title=group.title, description=group.blurb, icon=group.icon, meta=f"{len(docs)} de {len(group.names)}", key=key
    ):
        if not docs:
            yield Text("As páginas deste grupo chegam em breve.", muted=True, size="sm")
            return
        with Row(wrap=True, gap=3):
            for d in docs[:8]:
                yield Link(d.name, to=d.slug, key=d.slug)
            if len(docs) > 8:
                yield Text(f"+{len(docs) - 8}", muted=True, size="sm")


def home(s):
    first = ordered()[0].slug if DOCS else "ajustes"
    with Column(gap=8, css=READING, key="home"):
        yield from intro(
            "ardor",
            "UI desktop em Python com o visual do shadcn/ui. O estado e a lógica ficam no Python; a janela só desenha.",
        )
        with Row(gap=2):
            yield Button("Ver os componentes", icon_right="arrow-right", to=first)
            yield Button("Personalizar o tema", variant="outline", icon="palette", on_click=Showcase.open_themes)
        with Column(gap=3):
            yield Heading("Instalação", level=2)
            yield Text("Precisa de Python 3.14 ou mais novo. No Linux a janela usa o Qt.", muted=True, size="sm")
            yield Code(INSTALL, lang="bash")
        with Column(gap=3):
            yield Heading("Uma app inteira", level=2)
            yield Text(
                "Um estado congelado, uma view com `yield` e handlers: nada de JavaScript.", muted=True, size="sm"
            )
            yield Code(HELLO, lang="python")
        with Column(gap=3):
            yield Heading("Componentes", level=2)
            with Grid(min_cell=64, gap=4):
                for key in GROUPS:
                    yield group_card(key)


# ---------------------------------------------------------------- Ajustes


def settings(s):
    with Column(gap=8, css=READING, key="settings"):
        yield from intro("Ajustes", "Preferências desta vitrine. Valem até fechar a janela.")
        with Card(title="Demos", description="Como os exemplos aparecem.", key="demos"):
            yield ToggleGroup(
                DemoUi.default_tab,
                [("preview", "Preview", "eye"), ("code", "Código", "code")],
                label="Aba inicial de cada demo",
                on_change=DemoUi.set_default_tab,
            )
            yield Switch(
                DemoUi.show_import,
                "Mostrar a linha de import",
                description="O from ardor import ... no topo de cada página.",
            )
            yield Switch(
                DemoUi.show_props,
                "Mostrar a tabela de propriedades",
                description="Nome, tipo e padrão, lidos da assinatura.",
            )
