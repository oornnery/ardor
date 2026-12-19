"""As páginas fixas: Início, Temas, Atalhos e Ajustes."""

from __future__ import annotations

from ardor import (
    Alert,
    Appearance,
    Badge,
    Button,
    Card,
    Code,
    Column,
    Grid,
    Heading,
    Input,
    Link,
    Progress,
    Row,
    Shortcuts,
    Switch,
    Text,
    ToggleGroup,
)

from .kit import READING, DemoUi, prose
from .registry import DOCS, GROUPS, ordered
from .state import BINDINGS, Showcase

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

# Os tokens do tema: (nome, nome do texto que vai em cima, quando houver).
TOKEN_GROUPS = (
    ("Superfícies", (("background", "foreground"), ("card", "card-foreground"), ("popover", "popover-foreground"))),
    (
        "Marca",
        (
            ("primary", "primary-foreground"),
            ("secondary", "secondary-foreground"),
            ("accent", "accent-foreground"),
            ("muted", "muted-foreground"),
        ),
    ),
    ("Estados", (("destructive", "destructive-foreground"), ("success", None), ("warning", None), ("info", None))),
    ("Linhas", (("border", None), ("input", None), ("ring", None))),
    ("Gráficos", tuple((f"chart-{n}", None) for n in range(1, 6))),
    ("Barra lateral", (("sidebar", "sidebar-foreground"), ("sidebar-accent", "sidebar-accent-foreground"))),
)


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
                yield Link(d.name, on_click=DemoUi.go, value=d.slug, key=d.slug)
            if len(docs) > 8:
                yield Text(f"+{len(docs) - 8}", muted=True, size="sm")


def home(s):
    first = ordered()[0].slug if DOCS else "temas"
    with Column(gap=8, css=READING, key="home"):
        yield from intro(
            "ardor",
            "UI desktop em Python com o visual do shadcn/ui. O estado e a lógica ficam no Python; a janela só desenha.",
        )
        with Row(gap=2):
            yield Button("Ver os componentes", icon_right="arrow-right", on_click=DemoUi.go, value=first)
            yield Button("Personalizar o tema", variant="outline", icon="palette", on_click=DemoUi.go, value="temas")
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


# ---------------------------------------------------------------- Temas


def swatch(token: str, fg: str | None):
    box = {
        "background": f"var(--{token})",
        "border": "1px solid var(--border)",
        "border-radius": "calc(var(--radius) - 2px)",
    }
    with Column(gap=1, key=token):
        with Row(height=14, align="center", justify="center", css=box):
            if fg:
                yield Text("Aa", weight="medium", css={"color": f"var(--{fg})"})
        yield Text(token, size="sm", weight="medium")
        yield Text(f"--{token}", mono=True, size="xs", muted=True)


def token_group(title: str, tokens: tuple[tuple[str, str | None], ...]):
    with Column(gap=3, key=title):
        yield Heading(title, level=3)
        with Grid(min_cell=36, gap=4):
            for token, fg in tokens:
                yield swatch(token, fg)


def theme_preview(s):
    with Card(title="Prévia", description="Os componentes lendo as mesmas variáveis.", key="preview"):
        with Row(wrap=True, gap=2):
            yield Button("Primário", variant="primary")
            yield Button("Contorno", variant="outline")
            yield Button("Destrutivo", variant="destructive")
            yield Badge("Sucesso", tone="success")
            yield Badge("Aviso", tone="warning")
        yield Progress(64)
        yield Input("", placeholder="Um campo")
        yield Switch(True, "Ligado")


def themes(s):
    with Column(gap=8, css=READING, key="themes"):
        yield from intro(
            "Temas",
            "Cada cor é uma variável CSS com o nome do shadcn. Mude a aparência e veja o app inteiro acompanhar.",
        )
        with Grid(cols="1fr 1fr", gap=4):
            with Card(
                title="Personalização", description="Modo, cor base, destaque, raio, escala e animações.", key="look"
            ):
                yield Appearance(Showcase.look, heading=False)
            yield theme_preview(s)
        for title, tokens in TOKEN_GROUPS:
            yield token_group(title, tokens)


# ---------------------------------------------------------------- Atalhos


def shortcuts(s):
    groups: dict[str, list[tuple[str, str]]] = {}
    for b in BINDINGS:
        groups.setdefault(b.group, []).append((b.keys, b.label))
    with Column(gap=8, css=READING, key="shortcuts"):
        yield from intro("Atalhos", "Os atalhos da vitrine. Os de Ctrl e Alt funcionam mesmo com um campo em foco.")
        yield Shortcuts(groups)
        yield Alert(
            "Seus próprios atalhos",
            'App(keys={"ctrl+b": Estado.metodo}) liga uma tecla a um handler; MenuItem(shortcut=...) também.',
            tone="info",
            icon="info",
        )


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
