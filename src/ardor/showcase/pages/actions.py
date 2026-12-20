"""Ações: Button, ButtonGroup, Toggle, ToggleGroup, Link e Fab."""

from __future__ import annotations

import asyncio

from ardor import (
    Badge,
    Button,
    ButtonGroup,
    Column,
    Fab,
    Input,
    Link,
    Row,
    Select,
    Separator,
    State,
    Text,
    Toggle,
    ToggleGroup,
    confirm,
    toast,
)

from ..kit import demo, page
from ..registry import docs


class ActionsState(State):
    clicks: int = 0
    saving: bool = False
    project: bool = True
    bold: bool = False
    italic: bool = True
    pinned: bool = False
    align: str | None = "left"
    formats: tuple[str, ...] = ("bold",)
    layout: str | None = "grid"
    view: str = "month"
    period: str | None = "month"
    fab_clicks: int = 0
    link_clicks: int = 0
    span: str = "week"

    def click(self) -> None:
        self.clicks += 1

    async def save(self) -> None:
        self.saving = True
        await asyncio.sleep(1.5)
        self.saving = False
        toast("Alterações salvas", tone="success")

    def ask_delete(self) -> None:
        confirm(
            "O projeto e os arquivos dele somem de vez.",
            ActionsState.delete,
            title="Excluir o projeto?",
            yes="Excluir",
            destructive=True,
        )

    def delete(self) -> None:
        self.project = False
        toast("Projeto excluído", tone="destructive")

    def restore(self) -> None:
        self.project = True

    def new_fab(self) -> None:
        self.fab_clicks += 1

    def to_top(self) -> None:
        toast("Voltando ao topo")

    def pick_span(self, span: str) -> None:
        self.span = span

    def link_pick(self, name: str) -> None:
        self.link_clicks += 1
        toast(f"Você abriu {name}")


# ---------------------------------------------------------------- Button


def button_basic(s):
    with Row(gap=3):
        yield Button("Contar", on_click=ActionsState.click)
        yield Text(f"{s.actions.clicks} cliques", muted=True, size="sm")


def button_variants(s):
    with Row(wrap=True, gap=2, justify="center"):
        yield Button("Padrão")
        yield Button("Primário", variant="primary")
        yield Button("Secundário", variant="secondary")
        yield Button("Contorno", variant="outline")
        yield Button("Fantasma", variant="ghost")
        yield Button("Destrutivo", variant="destructive")
        yield Button("Link", variant="link")


def button_sizes(s):
    with Row(gap=3, align="center"):
        yield Button("Pequeno", size="sm", variant="outline")
        yield Button("Médio", variant="outline")
        yield Button("Grande", size="lg", variant="outline")


def button_icons(s):
    with Row(gap=3, align="center", wrap=True, justify="center"):
        yield Button("Novo", icon="plus")
        yield Button("Próximo", icon_right="arrow-right", variant="outline")
        yield Button(icon="settings", variant="outline", tooltip="Ajustes")
        yield Button(icon="trash-2", variant="destructive", size="sm", tooltip="Excluir")


def button_loading(s):
    with Row(gap=3, align="center", wrap=True, justify="center"):
        yield Button("Salvar", icon="save", loading=s.actions.saving, on_click=ActionsState.save)
        yield Button("Indisponível", variant="secondary", disabled=True)
        yield Button("Sem permissão", variant="outline", icon="lock", disabled=True)


def button_confirm(s):
    if s.actions.project:
        yield Button("Excluir projeto", icon="trash-2", variant="destructive", on_click=ActionsState.ask_delete)
    else:
        with Row(gap=3, align="center"):
            yield Text("Projeto excluído.", muted=True)
            yield Button("Desfazer", variant="outline", on_click=ActionsState.restore)


@docs("actions", "Button")
def button(s):
    yield page(
        "Button",
        "Dispara uma ação. Sete variantes, três tamanhos, ícones e estado de carregamento.",
        demo(button_basic, "Padrão", "`on_click` recebe um método do State; o handler roda no Python."),
        demo(button_variants, "Variantes", "`variant` escolhe o peso visual: um primário por tela, o resto mais leve."),
        demo(button_sizes, "Tamanhos"),
        demo(button_icons, "Com ícone", "`icon` e `icon_right` usam nomes do Lucide; sem texto vira botão de ícone."),
        demo(button_loading, "Carregando e desabilitado", "O handler `async` grava o estado a cada `await`."),
        demo(button_confirm, "Ação destrutiva", "`confirm` abre o diálogo e só chama o handler se a pessoa aceitar."),
        props={
            "text": "O rótulo. Vazio com `icon`, vira botão só de ícone.",
            "on_click": "Handler chamado no clique. Recebe `value` se ele for dado.",
            "value": "O que o handler recebe: ações por item sem lambda.",
            "variant": "O peso visual do botão.",
            "size": "Altura e espaçamento.",
            "icon": "Ícone Lucide antes do texto.",
            "icon_right": "Ícone Lucide depois do texto.",
            "disabled": "Desliga o botão.",
            "loading": "Mostra um spinner e ignora cliques.",
            "submit": "Dentro de um `Form`, envia o formulário.",
        },
    )


# ---------------------------------------------------------------- ButtonGroup


def group_basic(s):
    with ButtonGroup(label="Período"):
        for span, label in (("day", "Dia"), ("week", "Semana"), ("month", "Mês")):
            variant = "secondary" if s.actions.span == span else "outline"
            yield Button(label, variant=variant, on_click=ActionsState.pick_span, value=span, key=span)
    yield Text(f"Período: {s.actions.span}", muted=True, size="sm")


def group_vertical(s):
    with ButtonGroup(orientation="vertical", label="Ações"):
        yield Button("Copiar", icon="copy", variant="outline")
        yield Button("Mover", icon="folder-input", variant="outline")
        yield Button("Excluir", icon="trash-2", variant="outline")


def group_mixed(s):
    with ButtonGroup(label="Busca"):
        yield Input(s.inputs.search, placeholder="Buscar...")
        yield Button(icon="search", variant="outline", tooltip="Buscar")


def group_select(s):
    with ButtonGroup(label="Exportar"):
        yield Button("Exportar", variant="outline")
        yield Separator()
        yield Select(ActionsState.period, [("day", "Hoje"), ("month", "Mês"), ("year", "Ano")])


@docs("actions", "ButtonGroup")
def button_group(s):
    yield page(
        "ButtonGroup",
        "Controles colados na mesma borda: botões, campos, seletores e separadores.",
        demo(group_basic, "Padrão"),
        demo(group_vertical, "Vertical", '`orientation="vertical"` empilha os botões.'),
        demo(group_mixed, "Com campo", "Um `Input` e um `Button` dividem a mesma borda.", width=22),
        demo(group_select, "Com seletor e separador"),
        props={
            "orientation": "`horizontal` (padrão) ou `vertical`.",
            "label": "Nome do grupo para leitores de tela.",
        },
    )


# ---------------------------------------------------------------- Toggle


def toggle_icons(s):
    with Row(gap=2):
        yield Toggle(ActionsState.bold, icon="bold", tooltip="Negrito")
        yield Toggle(ActionsState.italic, icon="italic", tooltip="Itálico")
    yield Text(f"Negrito: {'sim' if s.actions.bold else 'não'}. Itálico: {'sim' if s.actions.italic else 'não'}.",
               muted=True, size="sm")  # fmt: skip


def toggle_label(s):
    yield Toggle(ActionsState.pinned, "Fixar no topo", icon="pin")


def toggle_disabled(s):
    with Row(gap=2):
        yield Toggle(False, icon="underline", disabled=True, tooltip="Indisponível")
        yield Toggle(True, "Ligado", disabled=True)


@docs("actions", "Toggle")
def toggle(s):
    yield page(
        "Toggle",
        "Botão que fica pressionado. Liga a um campo booleano do estado.",
        demo(toggle_icons, "Só ícone", "`Toggle(Estado.campo)` lê e grava sozinho, sem handler."),
        demo(toggle_label, "Com texto"),
        demo(toggle_disabled, "Desabilitado"),
        props={
            "target": "Um campo booleano (`Estado.campo`) ou um valor simples com `on_change`.",
            "label": "O texto do botão.",
            "icon": "Ícone Lucide.",
            "on_change": "Handler que recebe o novo valor; no lugar da gravação automática.",
            "disabled": "Desliga o toggle.",
        },
    )


# ---------------------------------------------------------------- ToggleGroup


def togglegroup_single(s):
    yield ToggleGroup(
        ActionsState.align,
        [("left", "Esquerda", "align-left"), ("center", "Centro", "align-center"), ("right", "Direita", "align-right")],
        label="Alinhamento",
    )
    yield Text(f"Alinhamento: {s.actions.align or 'nenhum'}", muted=True, size="sm")


def togglegroup_required(s):
    yield ToggleGroup(ActionsState.view, [("day", "Dia"), ("month", "Mês"), ("year", "Ano")], required=True)
    yield Text(f"Visão: {s.actions.view}", muted=True, size="sm")


def togglegroup_multi(s):
    yield ToggleGroup(
        ActionsState.formats,
        [("bold", "Negrito", "bold"), ("italic", "Itálico", "italic"), ("underline", "Sublinhado", "underline")],
        multi=True,
        label="Formato",
    )
    yield Text(f"Marcados: {', '.join(s.actions.formats) or 'nenhum'}", muted=True, size="sm")


def togglegroup_text(s):
    yield ToggleGroup(ActionsState.layout, [("list", "Lista"), ("grid", "Grade"), ("board", "Quadro")])


def togglegroup_disabled(s):
    yield ToggleGroup("list", [("list", "Lista"), ("grid", "Grade")], disabled=True)


@docs("actions", "ToggleGroup")
def toggle_group(s):
    yield page(
        "ToggleGroup",
        "Grupo de toggles, como um controle segmentado: uma escolha ou várias.",
        demo(
            togglegroup_single, "Uma escolha", "O valor é o da opção; clicar na ativa desmarca (o valor vira `None`)."
        ),
        demo(
            togglegroup_required,
            "Escolha obrigatória",
            'Com `required=True`, clicar na opção ativa não a desmarca, como o `type="single"` do Radix.',
        ),
        demo(togglegroup_multi, "Várias escolhas", "Com `multi=True` o valor é uma tupla."),
        demo(togglegroup_text, "Só texto"),
        demo(togglegroup_disabled, "Desabilitado"),
        props={
            "target": "O campo com a escolha (ou a tupla, com `multi`).",
            "options": "Lista de `(valor, rótulo)` ou `(valor, rótulo, ícone)`.",
            "multi": "Permite marcar várias; o valor vira uma tupla.",
            "required": "Uma escolha só: clicar na opção ativa não a desmarca.",
            "label": "Nome do grupo para leitores de tela.",
            "on_change": "Handler que recebe o valor; no lugar da gravação automática.",
            "disabled": "Desliga todos.",
        },
    )


# ---------------------------------------------------------------- Link


def link_external(s):
    with Row(gap=4):
        yield Link("Documentação", href="https://ui.shadcn.com")
        yield Link("Repositório", href="https://github.com")


def link_handler(s):
    with Column(gap=2, align="center"):
        with Row(gap=4):
            yield Link("Abrir pedidos", on_click=ActionsState.link_pick, value="Pedidos")
            yield Link("Abrir clientes", on_click=ActionsState.link_pick, value="Clientes")
        yield Text(f"{s.actions.link_clicks} aberturas", muted=True, size="sm")


def link_page(s):
    with Row(gap=2, align="center"):
        yield Text("Quer ver os botões?", muted=True)
        yield Link("Vá para Button", to="button")


@docs("actions", "Link")
def link(s):
    yield page(
        "Link",
        "Texto que leva a algum lugar: um endereço, uma página da app ou um handler.",
        demo(
            link_external,
            "Endereço",
            "`href` abre no navegador, em outra aba. Só http, https, mailto, âncoras e caminhos.",
        ),
        demo(link_handler, "Com handler", "`on_click` e `value` fazem a ação que você quiser."),
        demo(link_page, "Outra página", '`to="button"` navega entre as páginas de `App(pages=...)`.'),
        props={
            "text": "O texto do link.",
            "href": "Endereço externo. Esquemas inseguros (`javascript:`) dão erro.",
            "on_click": "Handler para ações internas.",
            "value": "O que o handler recebe.",
            "to": "Página de `App(pages=...)`, no lugar de `on_click`.",
        },
    )


# ---------------------------------------------------------------- Fab

FAB_BOX = {"position": "relative", "width": "100%", "height": "9rem", "transform": "translateZ(0)"}


def fab_basic(s):
    # o transform no contêiner prende o botão (que é fixo na janela) ao palco da demo
    with Column(css=FAB_BOX, align="center", justify="center"):
        yield Text(f"{s.actions.fab_clicks} itens criados", muted=True)
        yield Fab("plus", "Novo item", on_click=ActionsState.new_fab)


def fab_icons(s):
    with Column(css=FAB_BOX, align="center", justify="center"):
        yield Badge("Passe o mouse no botão", tone="outline")
        yield Fab("message-circle", "Abrir o chat", on_click=ActionsState.new_fab)


def fab_toast(s):
    with Column(css=FAB_BOX, align="center", justify="center"):
        yield Text("Um clique mostra um aviso.", muted=True)
        yield Fab("arrow-up", "Voltar ao topo", on_click=ActionsState.to_top)


@docs("actions", "Fab")
def fab(s):
    yield page(
        "Fab",
        "Botão redondo preso ao canto inferior direito da janela, para a ação principal da tela.",
        demo(fab_basic, "Padrão", "Na app de verdade ele fica no canto da janela; aqui o palco o prende."),
        demo(fab_icons, "Outro ícone"),
        demo(fab_toast, "Com um aviso"),
        props={
            "icon": "Nome do ícone Lucide.",
            "label": "Lido por leitores de tela e mostrado como dica.",
            "on_click": "Handler chamado no clique.",
            "value": "O que o handler recebe.",
        },
    )
