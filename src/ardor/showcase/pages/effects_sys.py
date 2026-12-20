"""Efeitos, parte 2: páginas, tema, janela e sistema.

navigate, current_page, Outlet, set_theme, set_title, window, copy, focus, scroll_to, open_file,
save_file, pick_folder, open_path, reveal_path, quit_app e lazy. O estado dessas demos é `SysState`, aninhado em
`EffectsState.sys`.
"""

from __future__ import annotations

from pathlib import Path

from ardor import (
    Alert,
    Badge,
    Button,
    Code,
    Field,
    Input,
    Row,
    Scroll,
    Stat,
    State,
    Text,
    confirm,
    copy,
    current_page,
    focus,
    lazy,
    navigate,
    open_file,
    open_path,
    pick_folder,
    quit_app,
    reveal_path,
    save_file,
    scroll_to,
    set_title,
    toast,
    window,
)

from ..kit import demo, page, set_app_mode
from ..registry import docs

MODES = (("light", "Claro", "sun"), ("dark", "Escuro", "moon"), ("system", "Sistema", "monitor"))
ROWS = tuple(f"Pedido #{1000 + n}" for n in range(1, 13))
RENDERS = {"report": 0}  # quantas vezes `report_card` rodou: a prova de que o `lazy` pulou o resto
OUTLET_SNIPPET = """def layout(s):
    with Row():
        yield Sidebar(...)
        with Column():
            yield Header(...)
            yield Outlet()   # aqui entra a página atual


App(State(), pages={"home": home, "orders": orders}, layout=layout)"""


class SysState(State):
    name: Field = Field("Maria")
    window_title: Field = Field("Vitrine do ardor")
    link: Field = Field("https://ardor.dev/docs")
    picked: str = "Nenhum arquivo escolhido."
    saved: str = "Nenhum destino escolhido."
    folder: str = "Nenhuma pasta escolhida."
    total: int = 1280
    note: Field = Field()
    focus_hint: str = ""
    quit_asked: int = 0

    def go(self, page: str) -> None:
        navigate(page)

    def apply_title(self) -> None:
        set_title(self.window_title.value.strip() or "ardor")
        toast("Título da janela trocado", description=self.window_title.value)

    def do_window(self, action: str) -> None:
        window(action)  # ty: ignore[invalid-argument-type]

    def copy_link(self) -> None:
        copy(self.link.value)
        toast("Link copiado", description=self.link.value)

    def focus_name(self) -> None:
        self.focus_hint = "O foco foi para o campo."
        focus("fx-name")

    def jump(self, key: str) -> None:
        scroll_to(key)

    def choose_files(self) -> None:
        open_file(SysState.files_picked, types=("Imagens (*.png;*.jpg)", "Todos (*.*)"), multiple=True)

    def files_picked(self, paths: tuple[str, ...]) -> None:
        self.picked = (
            f"{len(paths)} arquivo(s): {', '.join(p.rsplit('/', 1)[-1] for p in paths)}" if paths else "Cancelado."
        )

    def choose_destination(self) -> None:
        save_file(SysState.destination_picked, name="relatorio.csv", types=("CSV (*.csv)",))

    def destination_picked(self, path: str) -> None:
        self.saved = f"Salvaria em {path}" if path else "Cancelado."

    def choose_folder(self) -> None:
        pick_folder(SysState.folder_picked)

    def folder_picked(self, path: str) -> None:
        self.folder = path or "Cancelado."

    def open_here(self) -> None:
        open_path(Path.home())

    def reveal_here(self) -> None:
        reveal_path(Path(__file__))

    def ask_quit(self) -> None:
        self.quit_asked += 1
        confirm(
            "A vitrine fecha agora e o que não foi salvo se perde.",
            SysState.quit_now,
            title="Fechar a vitrine?",
            yes="Fechar",
            destructive=True,
        )

    def quit_now(self) -> None:
        quit_app()

    def grow(self) -> None:
        self.total += 320


# ---------------------------------------------------------------- navigate


def navigate_basic(s):
    with Row(gap=2, wrap=True, justify="center"):
        yield Button(
            "Ir para Button", icon="mouse-pointer-click", variant="outline", on_click=SysState.go, value="button"
        )
        yield Button("Ir para Input", icon="text-cursor-input", variant="outline", on_click=SysState.go, value="input")
        yield Button("Voltar ao Início", icon="house", variant="ghost", on_click=SysState.go, value="inicio")


@docs("effects", "navigate")
def navigate_page(s):
    yield page(
        "navigate",
        'Troca de página numa app com `App(pages=...)`: `navigate("orders")`, ou `navigate(-1)` para voltar.',
        demo(
            navigate_basic,
            "Padrão",
            "Nome desconhecido dá erro na hora.",
        ),
        props={"page": "O nome da página, ou `-1` para a anterior."},
    )


# ---------------------------------------------------------------- current_page


def current_basic(s):
    with Row(gap=2, align="center"):
        yield Text("Você está em", muted=True)
        yield Badge(current_page(), tone="outline")


@docs("effects", "current_page")
def current_page_page(s):
    yield page(
        "current_page",
        "O nome da página atual, para marcar o item ativo de um menu. Só dentro de uma view de `App(pages=...)`.",
        demo(current_basic, "Padrão", "Os itens com `to=` (`NavItem`, `NavLink`) já usam isso sozinhos."),
        props={},
    )


# ---------------------------------------------------------------- Outlet


def outlet_layout(s):
    yield Alert(
        "Esta página está dentro de um Outlet",
        "O layout da vitrine desenha a barra e o cabeçalho. O `Outlet()` põe aqui a página atual.",
        icon="layout-panel-left",
    )
    yield Code(OUTLET_SNIPPET, lang="python")


@docs("effects", "Outlet")
def outlet_page(s):
    yield page(
        "Outlet",
        "O lugar da página atual dentro do `layout` de `App(pages=..., layout=...)`.",
        demo(
            outlet_layout,
            "Padrão",
            "Só funciona no layout; fora dele, `Outlet()` dá erro. Veja `shell.py` desta vitrine.",
            width=34,
        ),
        props={},
    )


# ---------------------------------------------------------------- set_theme


def theme_modes(s):
    with Row(gap=2):
        for mode, label, icon in MODES:
            yield Button(label, icon=icon, variant="outline", on_click=set_app_mode, value=mode, key=mode)


@docs("effects", "set_theme")
def set_theme_page(s):
    yield page(
        "set_theme",
        "Claro, escuro, ou o do sistema, que muda junto quando o sistema troca.",
        demo(theme_modes, "Padrão", "Muda a vitrine inteira na hora."),
        props={"mode": "`light`, `dark` ou `system`."},
    )


# ---------------------------------------------------------------- set_title


def title_basic(s):
    yield Input(s.effects.sys.window_title, label="Título da janela", on_submit=SysState.apply_title)
    yield Button("Aplicar", icon="app-window", variant="outline", on_click=SysState.apply_title)


@docs("effects", "set_title")
def set_title_page(s):
    yield page(
        "set_title",
        "Troca o título da janela. No navegador (`--web`), troca o da aba.",
        demo(title_basic, "Padrão", width=22),
        props={"title": "O novo título."},
    )


# ---------------------------------------------------------------- window


def window_basic(s):
    with Row(gap=2, wrap=True, justify="center"):
        yield Button("Maximizar", icon="maximize", variant="outline", on_click=SysState.do_window, value="maximize")
        yield Button("Restaurar", icon="minimize", variant="outline", on_click=SysState.do_window, value="restore")
        yield Button(
            "Trazer para a frente", icon="app-window", variant="outline", on_click=SysState.do_window, value="focus"
        )
        yield Button("Tela cheia", icon="expand", variant="outline", on_click=SysState.do_window, value="fullscreen")
        yield Button("Sempre no topo", icon="pin", variant="outline", on_click=SysState.do_window, value="on_top")
        yield Button("Soltar do topo", icon="pin-off", variant="outline", on_click=SysState.do_window, value="off_top")


@docs("effects", "window")
def window_page(s):
    yield page(
        "window",
        "Controla a janela nativa. No `--web` não faz nada.",
        demo(
            window_basic, "Padrão", 'Existe também `"minimize"`; ele ficou fora da demo para você não perder a janela.'
        ),
        props={
            "action": "`minimize`, `maximize`, `restore`, `focus`, `fullscreen`, `on_top` ou `off_top`. "
            '`focus_window()` é o mesmo que `window("focus")`.'
        },
    )


# ---------------------------------------------------------------- copy


def copy_basic(s):
    yield Input(s.effects.sys.link, label="Link para compartilhar")
    yield Button("Copiar link", icon="copy", variant="outline", on_click=SysState.copy_link)


@docs("effects", "copy")
def copy_page(s):
    yield page(
        "copy",
        "Copia um texto para a área de transferência.",
        demo(copy_basic, "Padrão", "Cole em outro lugar para conferir.", width=22),
        props={"text": "O texto a copiar."},
    )


# ---------------------------------------------------------------- focus


def focus_basic(s):
    yield Input(s.effects.sys.name, label="Nome", key="fx-name", placeholder="Maria")
    yield Button("Focar o campo", icon="text-cursor", variant="outline", on_click=SysState.focus_name)
    yield Text(s.effects.sys.focus_hint or "Clique no botão e digite sem tocar no campo.", muted=True, size="sm")


@docs("effects", "focus")
def focus_page(s):
    yield page(
        "focus",
        "Põe o foco no componente que tem essa `key=`. Útil depois de um erro de formulário.",
        demo(focus_basic, "Padrão", 'O campo tem `key="fx-name"`; o handler chama `focus("fx-name")`.', width=22),
        props={"key": "A `key=` do componente."},
    )


# ---------------------------------------------------------------- scroll_to


def scroll_basic(s):
    with Row(gap=2):
        yield Button("Ir ao último", icon="arrow-down", variant="outline", on_click=SysState.jump, value="fx-last")
        yield Button("Voltar ao primeiro", icon="arrow-up", variant="outline", on_click=SysState.jump, value="fx-first")
    with Scroll(
        css={"height": "9rem", "width": "100%", "border": "1px solid var(--border)", "border-radius": "var(--radius)"}
    ):
        for n, row in enumerate(ROWS):
            key = "fx-first" if n == 0 else "fx-last" if n == len(ROWS) - 1 else None
            yield Text(row, css={"padding": ".5rem 1rem"}, key=key)


@docs("effects", "scroll_to")
def scroll_to_page(s):
    yield page(
        "scroll_to",
        "Rola até o componente que tem essa `key=`.",
        demo(scroll_basic, "Padrão", "Dois botões, duas `key=`.", width=22),
        props={"key": "A `key=` do componente."},
    )


# ---------------------------------------------------------------- open_file


def open_basic(s):
    yield Button("Escolher imagens", icon="image", variant="outline", on_click=SysState.choose_files)
    yield Text(s.effects.sys.picked, muted=True, size="sm")


@docs("effects", "open_file")
def open_file_page(s):
    yield page(
        "open_file",
        "Diálogo nativo de abrir arquivos. O handler recebe a tupla de caminhos. Só no modo nativo.",
        demo(open_basic, "Padrão", "Só abre quando você clica; cancelar manda uma tupla vazia.", width=24),
        props={
            "on_pick": "Handler que recebe a tupla de caminhos.",
            "types": "Filtros, como `Imagens (*.png;*.jpg)`.",
            "multiple": "Permite escolher vários.",
        },
    )


# ---------------------------------------------------------------- save_file


def save_basic(s):
    yield Button("Escolher destino", icon="save", variant="outline", on_click=SysState.choose_destination)
    yield Text(s.effects.sys.saved, muted=True, size="sm")


@docs("effects", "save_file")
def save_file_page(s):
    yield page(
        "save_file",
        "Diálogo nativo de salvar. O handler recebe o caminho; gravar é com você. Só no modo nativo.",
        demo(save_basic, "Padrão", "A demo só mostra o caminho: nada é gravado.", width=24),
        props={
            "on_pick": "Handler que recebe o caminho.",
            "name": "Nome sugerido.",
            "types": "Filtros do diálogo.",
        },
    )


# ---------------------------------------------------------------- pick_folder


def folder_basic(s):
    yield Button("Escolher pasta", icon="folder-open", variant="outline", on_click=SysState.choose_folder)
    yield Text(s.effects.sys.folder, muted=True, size="sm", truncate=True)


@docs("effects", "pick_folder")
def pick_folder_page(s):
    yield page(
        "pick_folder",
        "Diálogo nativo de escolher uma pasta. O handler recebe o caminho. Só no modo nativo.",
        demo(folder_basic, "Padrão", width=24),
        props={"on_pick": "Handler que recebe o caminho."},
    )


# ---------------------------------------------------------------- open_path


def open_path_basic(s):
    with Row(gap=2, wrap=True, justify="center"):
        yield Button("Abrir a pasta pessoal", icon="folder-open", variant="outline", on_click=SysState.open_here)
        yield Button("Mostrar este arquivo", icon="folder-search", variant="outline", on_click=SysState.reveal_here)


@docs("effects", "open_path")
def open_path_page(s):
    yield page(
        "open_path",
        "Abre um arquivo ou uma pasta no app padrão do sistema; `reveal_path` mostra o arquivo no gerenciador de "
        "arquivos. O caminho precisa existir e URL não vale. No `--web` nada é aberto.",
        demo(open_path_basic, "Padrão", "Abre de verdade no modo nativo; o `Tester` só registra o pedido."),
        also=("reveal_path",),
        props={"path": "O caminho de um arquivo ou pasta que existe."},
    )


# ---------------------------------------------------------------- quit_app


def quit_basic(s):
    yield Button("Fechar a vitrine", icon="power", variant="destructive", on_click=SysState.ask_quit)


@docs("effects", "quit_app")
def quit_app_page(s):
    yield page(
        "quit_app",
        "Fecha a app. Peça uma confirmação antes: quem clica sem querer perde o trabalho. "
        "Num `on_close`, `keep_open()` cancela o fechar da janela (para minimizar em vez de fechar); "
        "o `quit_app()` fecha de verdade.",
        demo(
            quit_basic, "Com confirmação", 'O botão só abre um `confirm`; o `quit_app()` está no handler do "Fechar".'
        ),
        props={},
    )


# ---------------------------------------------------------------- lazy


def report_card(total: int):
    RENDERS["report"] += 1
    yield Stat("Vendas do mês", f"R$ {total:,}".replace(",", "."), delta="+12%", tone="success")


def lazy_basic(s):
    yield Input(s.effects.sys.note, label="Anotação (muda o estado, não o cartão)")
    yield lazy(report_card, s.effects.sys.total)
    yield Button("Vender mais", icon="plus", variant="outline", on_click=SysState.grow)
    yield Text(f"report_card rodou {RENDERS['report']} vez(es).", muted=True, size="sm")


@docs("effects", "lazy")
def lazy_page(s):
    yield page(
        "lazy",
        "Reaproveita a subárvore de uma função enquanto os argumentos não mudam: o diff pula tudo isso.",
        demo(
            lazy_basic,
            "Padrão",
            "Digite na anotação: o contador não sobe. Clique em Vender mais: sobe uma vez.",
            width=22,
        ),
        props={
            "fn": "A função que desenha (um gerador).",
            "args": "Os argumentos; precisam ser comparáveis por hash.",
            "key": "Identidade opcional.",
        },
    )
