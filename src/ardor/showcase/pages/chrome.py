"""Moldura: ThemeToggle, SearchButton, Shortcuts, Appearance e FileDrop."""

from __future__ import annotations

from pathlib import Path

from ardor import (
    Appearance,
    Badge,
    Button,
    Card,
    Column,
    Dialog,
    FileDrop,
    Row,
    SearchButton,
    Shortcuts,
    State,
    Text,
    ThemeToggle,
    toast,
)

from ..kit import demo, page, reset_look, set_app_mode
from ..registry import docs

SHORTCUTS = {
    "Geral": [
        ("ctrl+k", "Buscar páginas e ações"),
        ("ctrl+b", "Recolher a barra lateral"),
        ("ctrl+d", "Trocar o tema"),
    ],
    "Navegação": [("alt+left", "Página anterior"), ("alt+right", "Próxima página")],
    "Edição": [("ctrl+z", "Desfazer"), ("ctrl+shift+z", "Refazer"), ("ctrl+s", "Salvar")],
}
IMAGES = ("Imagens (*.png;*.jpg;*.jpeg)",)


class ChromeState(State):
    searches: int = 0
    shortcuts_open: bool = False
    photos: tuple[str, ...] = ()
    report: str = ""

    def search(self) -> None:
        self.searches += 1
        toast("Busca própria", description="Um `on_click` no lugar da paleta.")

    def open_shortcuts(self) -> None:
        self.shortcuts_open = True

    def photos_picked(self, paths: tuple[str, ...]) -> None:
        self.photos = tuple(Path(p).name for p in paths)
        toast(f"{len(paths)} arquivo(s) escolhido(s)")

    def report_picked(self, paths: tuple[str, ...]) -> None:
        self.report = Path(paths[0]).name if paths else ""


# ---------------------------------------------------------------- ThemeToggle


def theme_basic(s):
    with Row(gap=3, align="center"):
        yield ThemeToggle(on_change=set_app_mode)
        yield Text("Troca o tema da app inteira, claro ou escuro.", muted=True, size="sm")


def theme_field(s):
    with Row(gap=3, align="center"):
        yield ThemeToggle(on_change=set_app_mode)
        yield Badge("Escuro" if s.look.mode == "dark" else "Claro", tone="secondary")


@docs("chrome", "ThemeToggle")
def theme_toggle(s):
    yield page(
        "ThemeToggle",
        "A lua (ou o sol) do cabeçalho que troca entre claro e escuro, como nos templates do shadcn.",
        demo(
            theme_basic,
            "Padrão",
            '`ThemeToggle()` já chama `set_theme` sozinho. Aqui o `.on("change", ...)` troca isso por um handler que'
            " também grava o `Look` do estado: assim o Ctrl+D e o painel de aparência seguem de acordo.",
        ),
        demo(theme_field, "Lendo o tema no estado", "O mesmo handler deixa o tema em `s.look.mode`."),
        props={"target": "Um campo booleano que recebe `True` no tema escuro. Opcional."},
    )


# ---------------------------------------------------------------- SearchButton


def search_basic(s):
    yield SearchButton("Buscar componentes...", width=64)


def search_handler(s):
    with Row(gap=3, align="center"):
        yield SearchButton("Procurar pedidos", shortcut="ctrl+j", on_click=ChromeState.search, width=64)
        yield Text(f"{s.chrome.searches} buscas", muted=True, size="sm")


@docs("chrome", "SearchButton")
def search_button(s):
    yield page(
        "SearchButton",
        "O campo de busca falso do cabeçalho, com o atalho em chips. Ao clicar, abre a `CommandPalette`.",
        demo(search_basic, "Padrão", "Sem `on_click`, abre a `CommandPalette` montada na tela (a busca da vitrine)."),
        demo(search_handler, "Com handler", "Com `on_click`, a ação é sua; `shortcut` só muda os chips."),
        props={
            "text": "O texto do campo.",
            "on_click": "Handler no lugar de abrir a paleta.",
            "value": "O que o handler recebe.",
            "shortcut": "Os chips do atalho, como `ctrl+k`.",
            "width": 'A largura: número na escala (64 = 16rem) ou CSS (`"16rem"`, `"100%"`). Sem ela, 14rem.',
        },
    )


# ---------------------------------------------------------------- Shortcuts


def shortcuts_inline(s):
    yield Shortcuts(SHORTCUTS)


def shortcuts_dialog(s):
    yield Button("Atalhos do teclado", icon="keyboard", variant="outline", on_click=ChromeState.open_shortcuts)
    with Dialog(
        open=ChromeState.shortcuts_open, title="Atalhos do teclado", description="Tudo sem tirar a mão do teclado."
    ):
        yield Shortcuts(SHORTCUTS)


@docs("chrome", "Shortcuts")
def shortcuts(s):
    yield page(
        "Shortcuts",
        "Lista de atalhos em grupos, em duas colunas, com as teclas em chips.",
        demo(shortcuts_inline, "Padrão", "O mapa vai de título de grupo a `(teclas, descrição)`.", width=44),
        demo(shortcuts_dialog, "Dentro de um Dialog", "O jeito comum: um botão ou `?` abre a lista."),
        props={
            "groups": "Mapa de título do grupo para lista de `(teclas, descrição)`. `ctrl+k` vira os chips Ctrl e K."
        },
    )


# ---------------------------------------------------------------- Appearance


def appearance_basic(s):
    yield Card(Appearance(type(s).look, heading=False), title="Aparência", description="Aplica na hora, na app toda.")
    yield Button("Restaurar", variant="outline", size="sm", on_click=reset_look)


def appearance_labels(s):
    yield Card(
        Appearance(
            type(s).look,
            heading=False,
            labels={"mode": "Mode", "base": "Base color", "accent": "Accent", "radius": "Radius", "scale": "Scale"}
            | {"light": "Light", "dark": "Dark", "system": "System", "default": "Default", "motion": "Animations"}
            | {"motion_description": "Off, changes instantly."},
        ),
        title="Appearance",
        description="Applies right away.",
    )


@docs("chrome", "Appearance")
def appearance(s):
    yield page(
        "Appearance",
        "Painel de aparência: modo, cor base, destaque, raio, escala e animações. Liga a um campo `Look`.",
        demo(
            appearance_basic,
            "Padrão",
            "Liga ao `Look` do estado da vitrine (`type(s).look`, o mesmo do painel Personalizar): muda o app todo.",
            width=26,
        ),
        demo(
            appearance_labels,
            "Rótulos traduzidos",
            "`labels=` troca só as chaves dadas; o resto fica em português. Mexer muda o mesmo `Look`.",
            width=26,
        ),
        also=("Look",),
        props={
            "target": "Um campo `Look` do estado.",
            "on_change": "Handler que recebe o novo `Look`; no lugar da gravação automática.",
            "labels": (
                "Dict parcial que troca os textos do painel. Chaves: `title`, `description`, `mode`, `base`, `accent`, "
                "`radius`, `scale`, `motion`, `motion_description`, `default`, `light`, `dark`, `system` e o nome de "
                "cada destaque (`blue`, `violet`, `pink`, `red`, `orange`, `yellow`, `green`). Chave desconhecida ou "
                "valor que não é texto levanta `ValueError`."
            ),
            "heading": "`False` tira o título e a descrição.",
        },
    )


# ---------------------------------------------------------------- FileDrop


def filedrop_basic(s):
    yield FileDrop(
        on_pick=ChromeState.photos_picked,
        types=IMAGES,
        multiple=True,
        description="PNG ou JPG, vários. Clique ou solte (soltar só no nativo).",
    )
    if s.chrome.photos:
        yield Column(*(Text(name, mono=True, size="sm") for name in s.chrome.photos), gap=1)


def filedrop_single(s):
    yield FileDrop(on_pick=ChromeState.report_picked, title="Enviar relatório", icon="file-up", types=("PDF (*.pdf)",))
    if s.chrome.report:
        yield Badge(s.chrome.report, tone="outline")


@docs("chrome", "FileDrop")
def file_drop(s):
    yield page(
        "FileDrop",
        "Área para escolher arquivos. O clique abre o diálogo nativo de abrir; só funciona no modo nativo.",
        demo(
            filedrop_basic,
            "Padrão",
            "`on_pick` recebe a tupla de caminhos. Soltar o arquivo na área não é tratado.",
            width=26,
        ),
        demo(filedrop_single, "Um arquivo", "Sem `multiple`, o diálogo aceita só um.", width=26),
        props={
            "on_pick": "Handler que recebe a tupla de caminhos.",
            "title": "Título da área.",
            "description": "Texto de apoio abaixo do título.",
            "icon": "Ícone Lucide.",
            "types": "Filtros do diálogo, como `Imagens (*.png;*.jpg)`.",
            "multiple": "Permite escolher vários arquivos.",
            "disabled": "Desliga a área.",
        },
    )
