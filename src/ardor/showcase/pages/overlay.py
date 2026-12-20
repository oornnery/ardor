"""Sobreposição: Dialog, Sheet, Drawer, Popover, Tooltip, HoverCard, menus e CommandPalette."""

from __future__ import annotations

from ardor import (
    Avatar,
    Badge,
    Button,
    Card,
    Column,
    CommandPalette,
    ContextMenu,
    Dialog,
    Drawer,
    DropdownMenu,
    Field,
    HoverCard,
    Input,
    Menubar,
    MenubarMenu,
    MenuCheck,
    MenuItem,
    MenuLabel,
    MenuRadio,
    MenuSeparator,
    MenuSub,
    Popover,
    Row,
    Sheet,
    Slider,
    State,
    Switch,
    Text,
    Tooltip,
    toast,
)

from ..kit import demo, page
from ..registry import docs

SIDES = (("left", "Esquerda", "panel-left"), ("top", "Em cima", "panel-top"), ("right", "Direita", "panel-right"))
CONTEXT_BOX = {
    "width": "100%",
    "height": "8rem",
    "border": "1px dashed color-mix(in oklab, var(--muted-foreground) 45%, transparent)",
    "border-radius": "var(--radius)",
}


class OverlayState(State):
    dialog: bool = False
    danger: bool = False
    edit: bool = False
    name: Field = Field("Maria Souza")
    saved_name: str = "Maria Souza"
    sheet: bool = False
    side: str = "right"
    notify: bool = True
    drawer: bool = False
    stock: bool = True
    price: int = 80
    width: int = 60
    palette: bool = False
    palette_calls: bool = False
    typed: str = ""
    picked: str = ""
    bookmarked: bool = False
    removed: bool = False
    grid: bool = True
    ruler: bool = False
    layout: str = "list"
    big: bool = False
    big_size: str = "lg"
    locked: bool = False
    panel: bool = False
    panel_size: str = "md"
    lock_sheet: bool = False

    def open_big(self, size: str) -> None:
        self.big_size = size
        self.big = True

    def close_big(self) -> None:
        self.big = False

    def open_locked(self) -> None:
        self.locked = True

    def close_locked(self) -> None:
        self.locked = False
        toast("Confirmado", tone="success")

    def open_panel(self, size: str) -> None:
        self.panel_size = size
        self.panel = True

    def open_lock_sheet(self) -> None:
        self.lock_sheet = True

    def close_lock_sheet(self) -> None:
        self.lock_sheet = False

    def open_dialog(self) -> None:
        self.dialog = True

    def close_dialog(self) -> None:
        self.dialog = False

    def accept(self) -> None:
        self.dialog = False
        toast("Termos aceitos", tone="success")

    def open_danger(self) -> None:
        self.danger = True

    def close_danger(self) -> None:
        self.danger = False

    def delete_account(self) -> None:
        self.danger = False
        toast("Conta excluída", tone="destructive", description="Os dados somem em 30 dias.")

    def open_edit(self) -> None:
        self.name = Field(self.saved_name)
        self.edit = True

    def save_name(self) -> None:
        self.saved_name = self.name.value.strip() or self.saved_name
        self.edit = False
        toast("Nome atualizado", description=self.saved_name)

    def open_sheet(self, side: str) -> None:
        self.side = side
        self.sheet = True

    def save_sheet(self) -> None:
        self.sheet = False
        toast("Ajustes salvos", tone="success")

    def open_drawer(self) -> None:
        self.drawer = True

    def apply_filters(self) -> None:
        self.drawer = False
        toast("Filtros aplicados", description=f"Até R$ {self.price}" + (", só em estoque" if self.stock else ""))

    def pick(self, name: str) -> None:
        self.picked = name
        toast(name)

    def open_palette(self) -> None:
        self.palette = True

    def open_palette_calls(self) -> None:
        self.palette_calls = True

    def set_typed(self, text: str) -> None:
        self.typed = text

    def call(self, number: str) -> None:
        self.picked = f"ligar para {number}"
        toast(f"Ligando para {number}")

    def toggle_bookmark(self) -> None:
        self.bookmarked = not self.bookmarked

    def remove(self) -> None:
        self.removed = True
        toast("Item removido", tone="destructive")

    def restore(self) -> None:
        self.removed = False


# ---------------------------------------------------------------- Dialog


def dialog_basic(s):
    yield Button("Ver termos", variant="outline", on_click=OverlayState.open_dialog)
    with Dialog(
        open=OverlayState.dialog, title="Termos de uso", description="Leia antes de continuar. Dura um minuto."
    ):
        yield Text("Você concorda em usar o ardor só para fins legais e em manter sua chave de acesso em segredo.")
        with Row(justify="end", gap=2):
            yield Button("Agora não", variant="ghost", on_click=OverlayState.close_dialog)
            yield Button("Aceitar", variant="primary", on_click=OverlayState.accept)


def dialog_danger(s):
    yield Button("Excluir conta", variant="destructive", icon="trash-2", on_click=OverlayState.open_danger)
    with Dialog(
        open=OverlayState.danger,
        title="Excluir a conta?",
        description="Essa ação não pode ser desfeita. Os projetos e as chaves somem junto.",
    ):
        yield Row(
            Button("Cancelar", variant="outline", on_click=OverlayState.close_danger),
            Button("Excluir", variant="destructive", on_click=OverlayState.delete_account),
            justify="end",
            gap=2,
        )


def dialog_form(s):
    yield Row(Text("Nome:", muted=True), Text(s.overlay.saved_name, weight="medium"), gap=2)
    yield Button("Editar nome", icon="pencil", variant="outline", on_click=OverlayState.open_edit)
    with Dialog(open=OverlayState.edit, title="Editar nome", description="Aparece no seu perfil."):
        yield Input(s.overlay.name, label="Nome completo", on_submit=OverlayState.save_name)
        with Row(justify="end", gap=2):
            yield Button("Salvar", variant="primary", on_click=OverlayState.save_name)


def dialog_size(s):
    with Row(gap=2, wrap=True, justify="center"):
        for size in ("sm", "md", "lg", "xl", "full"):
            yield Button(size, variant="outline", on_click=OverlayState.open_big, value=size, key=size)
    with Dialog(
        open=OverlayState.big,
        size=s.overlay.big_size,
        title=f"Janela {s.overlay.big_size}",
        description="A largura muda com `size`.",
    ):
        yield Text("O conteúdo se ajusta; em `full` a janela ocupa quase toda a tela.")
        yield Row(Button("Fechar", on_click=OverlayState.close_big), justify="end")


def dialog_locked(s):
    yield Button("Aceitar a política", variant="outline", on_click=OverlayState.open_locked)
    with Dialog(
        open=OverlayState.locked,
        dismissable=False,
        title="Política atualizada",
        description="Clicar fora e Esc não fecham: escolha um botão.",
    ):
        yield Row(Button("Li e aceito", variant="primary", on_click=OverlayState.close_locked), justify="end")


@docs("overlay", "Dialog")
def dialog(s):
    yield page(
        "Dialog",
        "Janela modal sobre a tela. Esc, clique no fundo ou o botão de fechar desligam o campo `open`.",
        demo(dialog_basic, "Padrão", "`open=Estado.campo` liga a janela a um booleano; um botão o liga."),
        demo(
            dialog_danger, "Ação destrutiva", "Para uma pergunta pronta, `confirm()` faz o mesmo sem montar o diálogo."
        ),
        demo(dialog_form, "Com formulário", "Os campos de dentro gravam no estado como em qualquer lugar."),
        demo(dialog_size, "Tamanhos", "`size`: `sm`, `md` (padrão), `lg`, `xl` e `full`."),
        demo(dialog_locked, "Sem fechar por fora", "`dismissable=False`: só os botões fecham."),
        props={
            "size": "Largura: `sm`, `md` (padrão), `lg`, `xl` ou `full`.",
            "dismissable": "`False` impede fechar com clique no fundo e Esc; só os botões fecham. Padrão `True`.",
            "open": "Um campo booleano do estado (`Estado.campo`): liga e desliga a janela.",
            "title": "Título da janela.",
            "description": "Texto de apoio abaixo do título.",
            "on_change": "Handler chamado ao abrir ou fechar; no lugar da gravação automática.",
        },
    )


# ---------------------------------------------------------------- Sheet


def sheet_sides(s):
    with Row(gap=2, wrap=True, justify="center"):
        for side, label, icon in SIDES:
            yield Button(label, icon=icon, variant="outline", on_click=OverlayState.open_sheet, value=side, key=side)
    yield Text(f"Avisos por e-mail: {'ligados' if s.overlay.notify else 'desligados'}", muted=True, size="sm")
    with Sheet(
        open=OverlayState.sheet,
        side=s.overlay.side,
        title="Notificações",
        description="Escolha o que chega até você.",
    ):
        yield Switch(OverlayState.notify, "Avisos por e-mail", description="Um resumo por dia.")
        yield Button("Salvar", variant="primary", on_click=OverlayState.save_sheet)


def sheet_size(s):
    with Row(gap=2, wrap=True, justify="center"):
        for size in ("sm", "md", "lg", "xl", "full"):
            yield Button(size, variant="outline", on_click=OverlayState.open_panel, value=size, key=size)
        yield Button("Sem fechar por fora", variant="outline", on_click=OverlayState.open_lock_sheet)
    with Sheet(open=OverlayState.panel, size=s.overlay.panel_size, title=f"Painel {s.overlay.panel_size}"):
        yield Text("A largura muda com `size`.", muted=True)
    with Sheet(
        open=OverlayState.lock_sheet,
        dismissable=False,
        title="Termine antes de sair",
        description="Clicar fora e Esc não fecham.",
    ):
        yield Button("Concluir", variant="primary", on_click=OverlayState.close_lock_sheet)


@docs("overlay", "Sheet")
def sheet(s):
    yield page(
        "Sheet",
        "Painel que desliza de uma borda da janela, para detalhes e ajustes sem sair da tela.",
        demo(sheet_sides, "Lados", '`side` aceita `"right"` (padrão), `"left"`, `"top"` e `"bottom"`.'),
        demo(sheet_size, "Tamanhos", "`size` muda a largura; `dismissable=False` só deixa os botões fecharem."),
        props={
            "size": "Largura (altura em `top`/`bottom`): `sm`, `md` (padrão), `lg`, `xl` ou `full`.",
            "dismissable": "`False` impede fechar com clique no fundo e Esc; só os botões fecham. Padrão `True`.",
            "open": "Um campo booleano do estado: liga e desliga o painel.",
            "side": "A borda de onde o painel sai.",
            "title": "Título do painel.",
            "description": "Texto de apoio abaixo do título.",
            "on_change": "Handler chamado ao abrir ou fechar.",
        },
    )


# ---------------------------------------------------------------- Drawer


def drawer_basic(s):
    yield Button("Filtros", icon="sliders-horizontal", variant="outline", on_click=OverlayState.open_drawer)
    yield Text(f"Até R$ {s.overlay.price}" + (", só em estoque" if s.overlay.stock else ""), muted=True, size="sm")
    with Drawer(open=OverlayState.drawer, title="Filtros", description="Refine a lista de produtos."):
        yield Switch(OverlayState.stock, "Só em estoque")
        yield Slider(OverlayState.price, min=10, max=200, label="Preço máximo (R$)")
        yield Button("Aplicar", variant="primary", on_click=OverlayState.apply_filters)


@docs("overlay", "Drawer")
def drawer(s):
    yield page(
        "Drawer",
        "Gaveta que sobe da borda de baixo, com a alça do shadcn: a forma natural dos painéis de celular.",
        demo(drawer_basic, "Padrão", "Fecha com Esc, clique no fundo, arrastando para baixo ou ao aplicar."),
        props={
            "size": "Altura máxima: sm, md (padrão), lg, xl ou full.",
            "dismissable": "False: fundo, Esc e arrasto não fecham; só os botões.",
            "content": "Largura da coluna do conteúdo: sm, md (padrão), lg, xl ou full.",
            "open": "Um campo booleano do estado: liga e desliga a gaveta.",
            "title": "Título.",
            "description": "Texto de apoio abaixo do título.",
            "on_change": "Handler chamado ao abrir ou fechar.",
        },
    )


# ---------------------------------------------------------------- Popover


def popover_basic(s):
    with Column(align="center", gap=3, width="100%"):
        with Popover(trigger_text="Dimensões"):
            yield Text("Tamanho da camada", weight="medium")
            yield Slider(OverlayState.width, min=10, max=100, label=f"Largura: {s.overlay.width}%")
        with Card(width=f"{s.overlay.width}%"):
            yield Text(f"Camada com {s.overlay.width}% da largura", muted=True, size="sm")


def popover_icon(s):
    with Popover(trigger_icon="info"):
        yield Text("Dica", weight="medium")
        yield Text("O popover fecha com Esc ou ao clicar fora dele.", muted=True, size="sm")


@docs("overlay", "Popover")
def popover(s):
    yield page(
        "Popover",
        "Caixa presa ao gatilho que abre com um clique. Cabe qualquer conteúdo, até campos.",
        demo(popover_basic, "Padrão", "Os filhos são o conteúdo da caixa."),
        demo(popover_icon, "Gatilho só de ícone"),
        props={
            "trigger_text": "O texto do botão gatilho.",
            "trigger_icon": "Ícone Lucide do gatilho (com ou sem texto).",
        },
    )


# ---------------------------------------------------------------- Tooltip


def tooltip_basic(s):
    yield Tooltip(Button("Salvar", icon="save"), "Salvar (Ctrl+S)")


def tooltip_icons(s):
    with Row(gap=2):
        yield Tooltip(Button(icon="bold", variant="outline"), "Negrito")
        yield Tooltip(Button(icon="italic", variant="outline"), "Itálico")
        yield Tooltip(Button(icon="underline", variant="outline"), "Sublinhado")


def tooltip_sides(s):
    with Row(gap=2, wrap=True, justify="center"):
        yield Tooltip(Button("Em cima", variant="outline"), "side='top'", side="top")
        yield Tooltip(Button("Embaixo", variant="outline"), "side='bottom'", side="bottom")
        yield Tooltip(Button("Esquerda", variant="outline"), "side='left'", side="left")
        yield Tooltip(Button("Direita", variant="outline"), "side='right'", side="right")


def tooltip_align(s):
    with Row(gap=2, wrap=True, justify="center"):
        for align in ("start", "center", "end"):
            yield Tooltip(Button(f"align={align}", variant="outline"), f"align='{align}'", side="bottom", align=align)


def tooltip_delay(s):
    with Row(gap=2, wrap=True, justify="center"):
        yield Tooltip(Button("Na hora", variant="outline"), "delay=0", delay=0)
        yield Tooltip(Button("Padrão (0,3 s)", variant="outline"), "delay=0.3")
        yield Tooltip(Button("Devagar", variant="outline"), "delay=1", delay=1)


def tooltip_badge(s):
    yield Tooltip(Badge("Beta", tone="outline"), "Pode mudar sem aviso")


@docs("overlay", "Tooltip")
def tooltip(s):
    yield page(
        "Tooltip",
        "Dica curta ao passar o mouse ou focar o componente com o teclado.",
        demo(tooltip_basic, "Padrão", "Passe o mouse no botão."),
        demo(tooltip_sides, "Lados", "`side` escolhe onde a dica aparece."),
        demo(
            tooltip_align, "Alinhamento", "`align` alinha a dica ao longo do componente; sem espaço, ela vira de lado."
        ),
        demo(tooltip_delay, "Atraso", "`delay` em segundos; com Tab a dica abre na hora. Esc fecha."),
        demo(tooltip_icons, "Em botões de ícone", "O jeito comum de nomear um botão que não tem texto."),
        demo(tooltip_badge, "Em qualquer componente"),
        props={
            "child": "O componente que ganha a dica.",
            "text": "O texto da dica.",
            "side": "Lado da dica: `top` (padrão), `bottom`, `left` ou `right`.",
            "align": "Alinhamento ao longo do componente: `start`, `center` (padrão) ou `end`.",
            "delay": "Segundos até abrir ao passar o mouse (padrão 0,3). O foco pelo teclado abre na hora.",
        },
    )


# ---------------------------------------------------------------- HoverCard


def hovercard_basic(s):
    with HoverCard(Button("@ardor", variant="link")):
        yield Row(
            Avatar(name="Ardor UI"),
            Column(
                Text("@ardor", weight="medium"),
                Text("UI desktop em Python, com o visual do shadcn/ui.", muted=True, size="sm"),
                Text("Criado em 2026", muted=True, size="xs"),
                gap=1,
            ),
            gap=3,
        )


def hovercard_text(s):
    with Row(gap=1, align="center"):
        yield Text("Revisado por", muted=True)
        with HoverCard(Button("Ana Lima", variant="link", size="sm"), open_delay=0.2):
            yield Text("Ana Lima", weight="medium")
            yield Text("Engenharia · São Paulo", muted=True, size="sm")


@docs("overlay", "HoverCard")
def hover_card(s):
    yield page(
        "HoverCard",
        "Cartão de pré-visualização ao passar o mouse: some ao sair e não faz ida ao Python.",
        demo(hovercard_basic, "Padrão", "O primeiro argumento é o gatilho; o bloco `with` enche o cartão."),
        demo(hovercard_text, "Atraso curto", "`open_delay` e `close_delay` ficam em segundos."),
        props={
            "trigger": "O componente que o mouse precisa tocar.",
            "open_delay": "Segundos de espera antes de abrir.",
            "close_delay": "Segundos de espera antes de fechar.",
        },
    )


# ---------------------------------------------------------------- DropdownMenu


def dropdown_basic(s):
    yield DropdownMenu(
        "Conta",
        trigger_icon="user",
        items=[
            MenuLabel("Minha conta"),
            MenuItem("Perfil", OverlayState.pick, "Perfil aberto", icon="user", shortcut="Ctrl+P", key="perfil"),
            MenuItem("Faturas", OverlayState.pick, "Faturas abertas", icon="credit-card"),
            MenuItem("Ajustes", OverlayState.pick, "Ajustes abertos", icon="settings", shortcut="Ctrl+,"),
            MenuSeparator(),
            MenuItem("Convidar equipe", OverlayState.pick, "Convite enviado", icon="user-plus", disabled=True),
            MenuItem("Sair", OverlayState.pick, "Até logo", icon="log-out", destructive=True),
        ],
    )
    yield Text(f"Último: {s.overlay.picked or 'nenhum'}", muted=True, size="sm")


def dropdown_rich(s):
    yield DropdownMenu(
        "Exibir",
        trigger_icon="layout-grid",
        items=[
            MenuLabel("Painel"),
            MenuCheck("Mostrar grade", OverlayState.grid),
            MenuCheck("Mostrar régua", OverlayState.ruler, icon="ruler"),
            MenuSeparator(),
            MenuLabel("Layout"),
            MenuRadio(OverlayState.layout, [("list", "Lista"), ("cards", "Cartões"), ("table", "Tabela")]),
            MenuSeparator(),
            MenuSub(
                "Compartilhar",
                [
                    MenuItem("E-mail", OverlayState.pick, "E-mail", icon="mail"),
                    MenuItem("Copiar link", OverlayState.pick, "Link copiado", icon="link"),
                    MenuSub("Mais", [MenuItem("Slack", OverlayState.pick, "Slack"), MenuItem("Teams", None)]),
                ],
                icon="share-2",
            ),
        ],
    )
    on = [name for name, flag in (("grade", s.overlay.grid), ("régua", s.overlay.ruler)) if flag]
    yield Text(
        f"Mostrando: {', '.join(on) or 'nada'} · layout {s.overlay.layout} · último: {s.overlay.picked or '-'}",
        muted=True,
        size="sm",
    )


def dropdown_icon(s):
    yield DropdownMenu(
        trigger_icon="ellipsis",
        items=[
            MenuItem("Renomear", OverlayState.pick, "Renomear", icon="pencil"),
            MenuItem("Duplicar", OverlayState.pick, "Duplicar", icon="copy"),
            MenuItem("Arquivar", OverlayState.pick, "Arquivar", icon="archive"),
        ],
    )


def dropdown_link(s):
    yield DropdownMenu(
        "Ir para",
        items=[
            MenuItem("Button", to="button", icon="mouse-pointer-click"),
            MenuItem("Input", to="input", icon="text-cursor-input"),
        ],
    )


@docs("overlay", "DropdownMenu")
def dropdown_menu(s):
    yield page(
        "DropdownMenu",
        "Botão que abre um menu de ações, com ícones, atalhos, rótulos, separadores e itens desligados.",
        demo(
            dropdown_basic,
            "Padrão",
            "Os itens são `MenuItem`; `MenuLabel` e `MenuSeparator` organizam. Setas e Esc funcionam. "
            "`key=` dá um nome ao item (o de Perfil é `item:perfil`).",
        ),
        demo(
            dropdown_rich,
            "Submenu, marcar e escolha única",
            "`MenuSub` abre outro menu (→ abre, ← fecha); `MenuCheck` marca e `MenuRadio` escolhe um, sem fechar. "
            "Digitar uma letra vai ao próximo item que começa com ela.",
        ),
        demo(dropdown_icon, "Só ícone", "Sem texto no gatilho, vira o botão de três pontos."),
        demo(
            dropdown_link,
            "Levando a outra página",
            "O handler do item chama `navigate`. Com `App(pages=...)` simples, `to=` faz o mesmo.",
        ),
        also=("MenuItem", "MenuLabel", "MenuSeparator", "MenuSub", "MenuCheck", "MenuRadio"),
        props={
            "trigger": "O texto do botão gatilho.",
            "items": "Lista de `MenuItem`, `MenuLabel`, `MenuSeparator`, `MenuSub`, `MenuCheck` e `MenuRadio`.",
            "trigger_icon": "Ícone Lucide do gatilho.",
        },
    )


# ---------------------------------------------------------------- ContextMenu


def context_basic(s):
    with ContextMenu(
        items=[
            MenuItem("Abrir", OverlayState.pick, "Abrir", icon="folder-open", shortcut="Enter"),
            MenuItem("Copiar link", OverlayState.pick, "Link copiado", icon="link"),
            MenuSub(
                "Abrir com",
                [
                    MenuItem("Editor", OverlayState.pick, "Editor"),
                    MenuItem("Navegador", OverlayState.pick, "Navegador"),
                ],
            ),
            MenuSeparator(),
            MenuItem("Excluir", OverlayState.pick, "Excluído", icon="trash-2", destructive=True),
        ]
    ):
        yield Column(
            Text("Clique com o botão direito aqui", muted=True, size="sm"),
            align="center",
            justify="center",
            css=CONTEXT_BOX,
        )
    yield Text(f"Escolhido: {s.overlay.picked or 'nenhum'}", muted=True, size="sm")


def context_toggle(s):
    mark = "Remover dos favoritos" if s.overlay.bookmarked else "Adicionar aos favoritos"
    with ContextMenu(items=[MenuItem(mark, OverlayState.toggle_bookmark, icon="star")]):
        yield Row(
            Text("relatorio-q4.pdf", weight="medium"),
            Badge("Favorito", tone="success") if s.overlay.bookmarked else None,
            gap=2,
            align="center",
            justify="center",
            css=CONTEXT_BOX,
        )


@docs("overlay", "ContextMenu")
def context_menu(s):
    yield page(
        "ContextMenu",
        "Menu do botão direito sobre qualquer área. Os itens são os mesmos do `DropdownMenu`.",
        demo(context_basic, "Padrão", width=24),
        demo(context_toggle, "Itens que mudam com o estado", "Os itens são recalculados a cada desenho.", width=24),
        props={"items": "Lista de `MenuItem`, `MenuLabel` e `MenuSeparator`."},
    )


# ---------------------------------------------------------------- Menubar


def menubar_basic(s):
    yield Menubar(
        MenubarMenu(
            "Arquivo",
            [
                MenuItem("Novo", OverlayState.pick, "Novo arquivo", icon="file-plus", shortcut="Ctrl+N"),
                MenuItem("Abrir...", OverlayState.pick, "Abrir arquivo", icon="folder-open", shortcut="Ctrl+O"),
                MenuSeparator(),
                MenuItem("Sair", OverlayState.pick, "Sair", icon="log-out"),
            ],
        ),
        MenubarMenu(
            "Editar",
            [
                MenuItem("Desfazer", OverlayState.pick, "Desfazer", shortcut="Ctrl+Z"),
                MenuItem("Refazer", OverlayState.pick, "Refazer", shortcut="Ctrl+Shift+Z"),
            ],
        ),
        MenubarMenu(
            "Exibir",
            [
                MenuCheck("Mostrar grade", OverlayState.grid),
                MenuSub(
                    "Zoom",
                    [
                        MenuItem("Aproximar", OverlayState.pick, "Aproximar"),
                        MenuItem("Afastar", OverlayState.pick, "Afastar"),
                    ],
                ),
            ],
        ),
        MenubarMenu("Ajuda", [MenuItem("Documentação", OverlayState.pick, "Documentação", icon="book-open")]),
    )
    yield Text(f"Último comando: {s.overlay.picked or 'nenhum'}", muted=True, size="sm")


@docs("overlay", "Menubar")
def menubar(s):
    yield page(
        "Menubar",
        "Barra de menus na janela: um clique abre, passar o mouse troca de menu e as setas andam entre eles.",
        demo(
            menubar_basic, "Padrão", "Cada `MenubarMenu` tem um rótulo e os mesmos itens do `DropdownMenu`.", width=28
        ),
        also=("MenubarMenu",),
        props={
            "menus": "Um ou mais `MenubarMenu`, em argumentos.",
            "label": "Nome da barra para leitores de tela.",
        },
    )


# ---------------------------------------------------------------- CommandPalette


def palette_basic(s):
    with Row(gap=3, align="center"):
        yield Button("Abrir comandos", icon="command", variant="outline", on_click=OverlayState.open_palette)
        yield Text(f"Último: {s.overlay.picked or 'nenhum'}", muted=True, size="sm")
    yield CommandPalette(
        open=OverlayState.palette,
        placeholder="Digite um comando...",
        items=[
            MenuLabel("Projeto"),
            MenuItem("Novo arquivo", OverlayState.pick, "Novo arquivo", icon="file-plus"),
            MenuItem("Abrir pasta", OverlayState.pick, "Abrir pasta", icon="folder-open"),
            MenuLabel("Aparência"),
            MenuItem("Tema escuro", OverlayState.pick, "Tema escuro", icon="moon"),
            MenuItem("Tema claro", OverlayState.pick, "Tema claro", icon="sun"),
        ],
    )


def palette_query(s):
    with Row(gap=3, align="center"):
        yield Button("Buscar contato", icon="phone", variant="outline", on_click=OverlayState.open_palette_calls)
        yield Text(
            f"Digitado: {s.overlay.typed or '-'} | Último: {s.overlay.picked or 'nenhum'}", muted=True, size="sm"
        )
    yield CommandPalette(
        open=OverlayState.palette_calls,
        placeholder="Nome ou número...",
        items=[MenuItem("Ana Souza", OverlayState.call, "Ana Souza", icon="user")],
        on_query=OverlayState.set_typed,
        on_submit=OverlayState.call,
        submit_label="Ligar para {query}",
    )


@docs("overlay", "CommandPalette")
def command_palette(s):
    yield page(
        "CommandPalette",
        "Busca global de comandos: digite para filtrar, setas escolhem, Enter dispara, Esc fecha.",
        demo(
            palette_basic,
            "Padrão",
            "Abre também com `Ctrl+K`. Aqui, o atalho abre a busca da própria vitrine, que é uma `CommandPalette`.",
        ),
        demo(
            palette_query,
            "Texto digitado",
            "`on_query` recebe o texto enquanto se digita; quando nenhum item casa, Enter chama `on_submit` com ele.",
        ),
        props={
            "open": "Um campo booleano do estado: liga e desliga a busca.",
            "items": "Lista de `MenuItem`, `MenuLabel` e `MenuSeparator`.",
            "placeholder": "Texto do campo de busca.",
            "on_change": "Handler chamado ao abrir ou fechar.",
            "on_query": "`on_query(state, texto)`: o que foi digitado, depois de uma pausa (vazio ao fechar). "
            "Até 200 caracteres.",
            "on_submit": "`on_submit(state, texto)`: Enter quando nenhum item casa; aparece uma linha que usa o texto.",
            "submit_label": "Rótulo dessa linha, com `{query}` no lugar do texto (padrão `Usar «{query}»`).",
        },
    )
