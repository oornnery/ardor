"""Layout, parte 1: Row, Column, Grid, Stack, Center, Spacer, Page, PageHeader, Sidebar, NavItem e Resizable."""

from __future__ import annotations

from ardor import (
    Avatar,
    Badge,
    Button,
    Card,
    Center,
    Column,
    Field,
    Grid,
    Header,
    Heading,
    Icon,
    Image,
    Input,
    NavItem,
    Page,
    PageHeader,
    Resizable,
    Row,
    ScrollEvent,
    Separator,
    Sidebar,
    SidebarFooter,
    SidebarGroup,
    SidebarTrigger,
    SidePanel,
    Slider,
    Spacer,
    Span,
    Stack,
    Stat,
    State,
    Text,
    toast,
)

from ..kit import demo, page
from ..registry import docs
from ._media import PHOTO


class LayoutState(State):
    sizes: tuple[float, ...] = (22.0, 56.0, 22.0)
    vsizes: tuple[float, ...] = (65.0, 35.0)
    stack_at: float = 30
    side_w: int = 220
    collapsed: bool = False
    nav: str = "Entrada"
    back_clicks: int = 0
    tab: str = "overview"
    tab_inner: str = "perfil"
    tab_line: str = "conta"
    tab_vert: str = "geral"
    slide_auto: int = 0
    open_a: bool = True
    open_b: bool = False
    open_c: bool = False
    section: bool = True
    slide: int = 0
    slide_loop: int = 0
    crumb: str = "Projetos"
    bold: bool = False
    italic: bool = False
    align: str | None = "left"
    lines: tuple[str, ...] = ("Servidor iniciado na porta 8000", "Conectado ao banco")
    following: bool = True
    status_clicks: int = 0
    menu_pick: str = ""
    email: Field = Field()

    def pick_nav(self, value: str) -> None:
        self.nav = value

    def go_back(self) -> None:
        self.back_clicks += 1
        toast("Voltando para Contas")

    def pick_crumb(self, value: str) -> None:
        self.crumb = value

    def add_line(self) -> None:
        self.lines = (*self.lines, f"Requisição {len(self.lines) - 1} atendida em {12 + len(self.lines) * 3} ms")

    def clear_lines(self) -> None:
        self.lines = ()

    def watch_scroll(self, pos: ScrollEvent) -> None:
        self.following = pos.at_bottom

    def notify(self, text: str) -> None:
        toast(text)

    def sign_in(self) -> None:
        toast("Entrou", description=self.email.value or "sem e-mail", tone="success")

    def pick_menu(self, value: str) -> None:
        self.menu_pick = value


# ---------------------------------------------------------------- Row


def row_basic():
    with Row(gap=3):
        yield Avatar(name="Ana Souza")
        yield Text("Ana Souza", weight="medium")
        yield Badge("Admin", tone="secondary")


def row_between(s):
    with Row(justify="between", width="100%"):
        yield Text("Plano Pro", weight="medium")
        yield Button("Alterar plano", size="sm", variant="outline", on_click=LayoutState.notify, value="Plano alterado")


def row_align():
    with Row(gap=3, align="start"):
        yield Avatar(name="Bruno Lima")
        with Column(gap=0):
            yield Text("Bruno Lima", weight="medium")
            yield Text("bruno@empresa.com.br", muted=True, size="sm")


def row_wrap():
    with Row(wrap=True, gap=2):
        for tag in ("python", "desktop", "shadcn", "webview", "estado", "componentes", "temas", "atalhos"):
            yield Badge(tag, tone="secondary")


@docs("layout", "Row")
def row_page(s):
    yield page(
        "Row",
        "Filhos lado a lado. Quando não cabem, quebram de linha com `wrap`.",
        demo(row_basic, "Padrão", "`gap` usa a escala de 4 = 1rem; os filhos ficam centrados na vertical."),
        demo(
            row_between,
            "Distribuir",
            '`justify="between"` empurra o primeiro filho para um lado e o último para o outro.',
            width=26,
        ),
        demo(row_align, "Alinhar ao topo", '`align="start"` prende os filhos ao topo, em vez de centrá-los.'),
        demo(row_wrap, "Quebra de linha", "Com `wrap=True` o que não cabe desce para a linha de baixo.", width=20),
        props={
            "gap": 'Espaço entre os filhos: número na escala (4 = 1rem) ou CSS (`"12px"`).',
            "wrap": "Quebra de linha quando os filhos não cabem.",
            "align": "Alinhamento no eixo cruzado: `start`, `center`, `end`, `stretch`, `baseline`.",
            "justify": "Distribuição no eixo principal: `start`, `center`, `end`, `between`, `around`, `evenly`.",
            "grow": "Ocupa o espaço livre do pai.",
            "pad": "Respiro interno, na mesma escala do `gap`.",
        },
    )


# ---------------------------------------------------------------- Column


def column_basic(s):
    with Column(gap=2):
        yield Text("Entrar", weight="semibold", size="lg")
        yield Input(s.layout.email, placeholder="E-mail", on_submit=LayoutState.sign_in)
        yield Input("", placeholder="Senha", type="password", on_submit=LayoutState.sign_in)
        yield Button("Continuar", variant="primary", on_click=LayoutState.sign_in)


def column_align():
    with Column(gap=1, align="center"):
        yield Avatar(name="Carla Dias")
        yield Text("Carla Dias", weight="medium")
        yield Text("Engenheira de dados", muted=True, size="sm")


def column_gap():
    with Row(gap=8, align="start"):
        with Column(gap=1):
            yield Badge("gap=1", tone="outline")
            yield Badge("Rascunho", tone="secondary")
            yield Badge("Revisão", tone="secondary")
        with Column(gap=4):
            yield Badge("gap=4", tone="outline")
            yield Badge("Rascunho", tone="secondary")
            yield Badge("Revisão", tone="secondary")


@docs("layout", "Column")
def column_page(s):
    yield page(
        "Column",
        "Filhos empilhados, um por linha. É o contêiner mais usado da lib.",
        demo(column_basic, "Padrão", width=18),
        demo(column_align, "Centralizar", '`align="center"` centra os filhos na horizontal.'),
        demo(column_gap, "Espaçamento", "`gap` controla a distância entre os filhos."),
        props={
            "gap": "Espaço entre os filhos: número na escala (4 = 1rem) ou CSS.",
            "align": "Alinhamento horizontal dos filhos: `start`, `center`, `end`, `stretch`.",
            "justify": "Distribuição na vertical, quando a coluna tem altura própria.",
            "grow": "Ocupa o espaço livre do pai.",
            "pad": "Respiro interno, na mesma escala do `gap`.",
            "width": 'Largura: número na escala ou CSS (`"100%"`).',
        },
    )


# ---------------------------------------------------------------- Grid


def grid_cols():
    with Grid(cols=3, gap=3):
        yield Stat("Receita", "R$ 48,2 mil", delta="+12%", tone="success")
        yield Stat("Pedidos", "1.284", delta="+4%", tone="success")
        yield Stat("Devoluções", "37", delta="-8%", tone="destructive")


def grid_template():
    with Grid(cols="7rem 1fr", gap=3, align="center"):
        yield Text("Nome", muted=True, size="sm")
        yield Input("Ana Souza")
        yield Text("E-mail", muted=True, size="sm")
        yield Input("ana@empresa.com.br")
        yield Text("Cargo", muted=True, size="sm")
        yield Input("Engenheira")


def grid_min_cell():
    with Grid(min_cell=44, gap=3):
        for name, role in (("Ana", "Design"), ("Bruno", "Backend"), ("Carla", "Dados"), ("Diego", "Mobile")):
            with Card(title=name, description=role):
                yield Badge("ativo", tone="success", dot=True)


def grid_span():
    with Grid(cols=3, gap=3):
        yield Span(Card(Text("Visitas por dia", muted=True), title="Tráfego"), cols=2)
        yield Card(Text("12 abertos", muted=True), title="Chamados")
        yield Card(Text("98,7%", muted=True), title="Uptime")
        yield Span(Card(Text("Atualizado há 3 min", muted=True), title="Resumo"), cols=2)


@docs("layout", "Grid")
def grid_page(s):
    yield page(
        "Grid",
        "Grade de células. Colunas iguais, um modelo CSS ou quantas couberem na largura.",
        demo(grid_cols, "Colunas iguais", "`cols=3` divide a largura em três partes iguais.", width=44),
        demo(
            grid_template,
            "Modelo CSS",
            '`cols="7rem 1fr"` fixa a primeira coluna: o jeito de alinhar rótulos e campos.',
            width=30,
        ),
        demo(
            grid_min_cell,
            "Quantas couberem",
            "`min_cell=44` (11rem) cria colunas enquanto couberem; a grade se ajusta à largura.",
            width=44,
        ),
        demo(grid_span, "Célula maior", "`Span(filho, cols=2)` ocupa duas colunas.", width=44),
        props={
            "cols": 'Número de colunas iguais, ou um modelo CSS (`"240px 1fr"`).',
            "min_cell": "Largura mínima de cada célula; cria quantas colunas couberem.",
            "gap": "Espaço entre as células (padrão 4 = 1rem).",
            "align": "Alinhamento vertical das células.",
        },
        also=("Span",),
    )


# ---------------------------------------------------------------- Stack


def stack_avatar():
    with Stack(width=12, height=12):
        yield Avatar(name="Ana Souza", css={"width": "3rem", "height": "3rem"})
        yield Badge(
            dot="success", tone="outline", css={"align-self": "end", "justify-self": "end", "padding": "0.15rem"}
        )


def stack_overlay():
    with Stack(width=64, css={"border-radius": "0.5rem", "overflow": "hidden"}):
        yield Image(PHOTO, alt="Montanhas ao fim da tarde", height=40)
        yield Badge("Novo", css={"align-self": "start", "justify-self": "start", "margin": "0.5rem"})
        yield Text(
            "Serra da Mantiqueira", weight="medium", css={"align-self": "end", "padding": "0.75rem", "color": "white"}
        )


@docs("layout", "Stack")
def stack_page(s):
    yield page(
        "Stack",
        "Filhos empilhados no mesmo lugar, um sobre o outro: selos, legendas e sobreposições.",
        demo(stack_avatar, "Selo no canto", "Cada filho se posiciona sozinho com `align-self` e `justify-self`."),
        demo(stack_overlay, "Legenda sobre imagem", "O último filho fica por cima."),
        props={
            "width": "Largura da pilha: número na escala ou CSS.",
            "height": "Altura da pilha: número na escala ou CSS.",
            "css": "Estilos extras, como `border-radius` e `overflow`.",
        },
    )


# ---------------------------------------------------------------- Center


def center_basic():
    with Center(width=80, height=32, css={"border": "1px dashed var(--border)", "border-radius": "0.5rem"}):
        yield Text("Centralizado nos dois eixos", muted=True)


def center_loading():
    with Center(width=80, height=32, gap=3):
        yield Icon("cloud-off", size=28)
        yield Text("Sem conexão", weight="medium")


@docs("layout", "Center")
def center_page(s):
    yield page(
        "Center",
        "Centraliza os filhos na horizontal e na vertical dentro do espaço que tiver.",
        demo(center_basic, "Padrão", "Dê `width` e `height` (ou deixe o pai dar) para ele ter o que centralizar."),
        demo(center_loading, "Estado de tela", "Vários filhos ficam lado a lado, todos centrados."),
        props={
            "gap": "Espaço entre os filhos.",
            "width": "Largura: número na escala ou CSS.",
            "height": "Altura: número na escala ou CSS.",
            "grow": "Ocupa o espaço livre do pai.",
        },
    )


# ---------------------------------------------------------------- Spacer


def spacer_basic(s):
    with Row(width="100%"):
        yield Text("ardor", weight="semibold")
        yield Spacer()
        yield Button("Entrar", variant="ghost", size="sm", on_click=LayoutState.notify, value="Entrando")
        yield Button("Criar conta", size="sm", on_click=LayoutState.notify, value="Conta criada")


def spacer_column():
    with Column(height=40, width="100%"):
        yield Text("Resumo do pedido", weight="medium")
        yield Text("3 itens · frete grátis", muted=True, size="sm")
        yield Spacer()
        yield Button("Finalizar compra", variant="primary")


@docs("layout", "Spacer")
def spacer_page(s):
    yield page(
        "Spacer",
        "Ocupa todo o espaço livre e empurra o que vem depois para o fim da linha ou da coluna.",
        demo(
            spacer_basic,
            "Na linha",
            "O que está antes do `Spacer` fica à esquerda; o que vem depois, à direita.",
            width=30,
        ),
        demo(spacer_column, "Na coluna", "Numa coluna com altura, o botão vai para o fundo.", width=22),
        props={"grow": "Spacer já cresce sozinho; `grow` vale para os outros componentes."},
    )


# ---------------------------------------------------------------- Page

FRAME = {"border": "1px solid var(--border)", "border-radius": "0.5rem", "overflow": "hidden"}
PAGE_FRAME = {**FRAME, "overflow": "auto"}  # a Page rola sozinha


def page_basic():
    with Page(height=56, width="100%", css=PAGE_FRAME):
        yield Heading("Relatório mensal", level=3)
        for week in range(1, 7):
            yield Card(Text(f"{week * 38} pedidos fechados", muted=True), title=f"Semana {week}")


def page_pad():
    with Page(height=28, width="100%", css=PAGE_FRAME, pad=2, gap=2):
        yield Text("Pouco respiro: pad=2", weight="medium")
        yield Text("Útil em painéis estreitos ou listas densas.", muted=True, size="sm")


@docs("layout", "Page")
def page_page(s):
    yield page(
        "Page",
        "A área principal da app: ocupa o espaço que sobra e rola sozinha quando o conteúdo é maior.",
        demo(page_basic, "Com rolagem", "Role o conteúdo: só a `Page` rola, o resto da janela fica parado.", width=34),
        demo(page_pad, "Respiro", "`pad` (padrão 6 = 1,5rem) e `gap` ajustam o espaçamento.", width=34),
        props={
            "pad": "Respiro interno (padrão 6 = 1,5rem).",
            "gap": "Espaço entre os filhos (padrão 4 = 1rem).",
        },
    )


# ---------------------------------------------------------------- PageHeader


def pageheader_basic(s):
    yield PageHeader(
        "Contas",
        Button("Nova conta", icon="plus", on_click=LayoutState.notify, value="Conta criada"),
        description="Ramais, troncos e filas da sua central.",
    )


def pageheader_actions():
    yield PageHeader(
        "Relatório de vendas",
        Button("Exportar", variant="outline", icon="download"),
        Button("Compartilhar", icon="share-2"),
        description="Janeiro a março de 2026.",
    )


def pageheader_back(s):
    yield PageHeader(
        "Conta 4021",
        Badge("Ativa", tone="success"),
        description="Aberta em 12/03/2025, plano Pro.",
        back="Contas",
        on_back=LayoutState.go_back,
    )
    yield Text(f"Cliques em voltar: {s.layout.back_clicks}", muted=True, size="sm")


@docs("layout", "PageHeader")
def page_header_page(s):
    yield page(
        "PageHeader",
        "Cabeçalho de página: título, descrição e as ações da tela à direita.",
        demo(pageheader_basic, "Padrão", width=44),
        demo(pageheader_actions, "Várias ações", "Os filhos vão para a direita, na ordem em que aparecem.", width=44),
        demo(
            pageheader_back, "Com voltar", "`back` mostra o link acima do título e `on_back` trata o clique.", width=44
        ),
        props={
            "title": "O título da página.",
            "description": "Uma linha de apoio embaixo do título.",
            "back": "Rótulo do link de voltar, acima do título.",
            "on_back": "Handler chamado ao clicar em voltar.",
        },
    )


# ---------------------------------------------------------------- Sidebar


def sidebar_basic(s):
    with Row(height=72, width="100%", css=FRAME):
        with Sidebar(
            title="Ardor", subtitle="Plano Pro", icon="layers",
            collapsed=s.layout.collapsed,
        ):  # fmt: skip
            with SidebarGroup("Plataforma"):
                yield NavItem(
                    "Entrada",
                    icon="inbox",
                    active=s.layout.nav == "Entrada",
                    on_click=LayoutState.pick_nav,
                    value="Entrada",
                )
                yield NavItem(
                    "Enviados",
                    icon="send",
                    active=s.layout.nav == "Enviados",
                    on_click=LayoutState.pick_nav,
                    value="Enviados",
                )
                yield NavItem(
                    "Rascunhos",
                    icon="file-pen",
                    active=s.layout.nav == "Rascunhos",
                    on_click=LayoutState.pick_nav,
                    value="Rascunhos",
                )
            with SidebarFooter():
                yield NavItem(
                    "Ajustes",
                    icon="settings",
                    active=s.layout.nav == "Ajustes",
                    on_click=LayoutState.pick_nav,
                    value="Ajustes",
                )
        with Column(gap=0, grow=True):
            with Header():
                yield SidebarTrigger(LayoutState.collapsed)
                yield Separator(orientation="vertical", height=4)
                yield Text(s.layout.nav, weight="medium")
            with Page():
                yield Text("O conteúdo da página ao lado da barra.", muted=True)


def sidebar_trigger_demo(s):
    with Row(height=60, width="100%", css=FRAME):
        with Sidebar(title="Ardor", icon="layers", collapsed=s.layout.collapsed):
            yield NavItem("Entrada", icon="inbox", active=True)
            yield NavItem("Enviados", icon="send")
        with Column(gap=0, grow=True):
            with Header():
                yield SidebarTrigger(LayoutState.collapsed)
                yield Separator(orientation="vertical", height=4)
                yield Text("Entrada", weight="medium")
            with Page():
                yield Text("Clique no botão do cabeçalho.", muted=True)


def sidebar_plain():
    with Row(height=52, width="100%", css=FRAME):
        with Sidebar(title="Notas"):
            yield NavItem("Hoje", icon="calendar", active=True)
            yield NavItem("Favoritas", icon="star")
            yield NavItem("Arquivadas", icon="archive")
        with Page():
            yield Text("Sem grupos nem rodapé: só os itens.", muted=True)


@docs("layout", "Sidebar")
def sidebar_doc(s):
    yield page(
        "Sidebar",
        "Barra lateral recolhível, com logo, grupos de itens e rodapé.",
        demo(
            sidebar_basic,
            "Completa",
            "O `SidebarTrigger` fica no cabeçalho da página; recolhida, a barra mostra o logo e só ícones. "
            "O `SidebarFooter` prende Ajustes no fim.",
            width=44,
        ),
        demo(sidebar_plain, "Simples", "Só `title` e os itens.", width=44),
        props={
            "title": "O nome ao lado do logo.",
            "subtitle": "Uma linha pequena embaixo do título (versão, plano).",
            "icon": "Ícone Lucide do logo, num quadrado da cor primária.",
            "collapsed": "Mostra só os ícones.",
        },
        also=("SidebarGroup", "SidebarFooter", "SidebarTrigger"),
    )


@docs("layout", "SidebarTrigger")
def sidebar_trigger_doc(s):
    yield page(
        "SidebarTrigger",
        "Botão do cabeçalho que recolhe e expande a `Sidebar`, como o do shadcn.",
        demo(
            sidebar_trigger_demo,
            "No cabeçalho",
            "`SidebarTrigger(S.collapsed)` liga ao mesmo campo de `Sidebar(collapsed=...)`.",
            width=44,
        ),
        props={
            "collapsed": "O campo (ou valor) que diz se a barra está recolhida.",
            "on_change": "Handler que recebe o valor novo; no lugar da gravação no campo.",
            "label": "Nome acessível e dica do botão.",
        },
    )


# ---------------------------------------------------------------- NavItem


def navitem_active(s):
    with Column(gap=1, width=48):
        for label, icon in (("Entrada", "inbox"), ("Enviados", "send"), ("Rascunhos", "file-pen")):
            yield NavItem(label, icon=icon, active=s.layout.nav == label, on_click=LayoutState.pick_nav, value=label)
    yield Text(f"Item ativo: {s.layout.nav}", muted=True, size="sm")


def navitem_plain():
    with Column(gap=1, width=48):
        yield NavItem("Visão geral", active=True)
        yield NavItem("Relatórios")
        yield NavItem("Integrações")


@docs("layout", "NavItem")
def nav_item_page(s):
    yield page(
        "NavItem",
        "Um item de navegação da barra lateral. `active` marca onde a pessoa está.",
        demo(navitem_active, "Com ícone e clique", "`on_click` recebe o `value` do item.", width=22),
        demo(navitem_plain, "Só texto", width=22),
        props={
            "text": "O rótulo do item.",
            "icon": "Ícone Lucide antes do texto.",
            "active": "Marca o item como a página atual.",
            "on_click": "Handler chamado no clique.",
            "value": "O que o handler recebe.",
            "to": "Página de `App(pages=...)`: navega e marca o item ativo sozinho.",
        },
    )


# ---------------------------------------------------------------- Resizable


def resizable_basic(s):
    with Resizable(sizes=LayoutState.sizes, minimum=15, with_handle=True, height=36, width="100%", css=FRAME):
        with Page():
            yield Text("Arquivos", weight="medium")
        with Page():
            yield Text("Editor", weight="medium")
        with Page():
            yield Text("Estrutura", weight="medium")
    yield Text("Tamanhos: " + " · ".join(f"{n:.0f}%" for n in s.layout.sizes), muted=True, size="sm")


def resizable_vertical(s):
    with Resizable(
        sizes=LayoutState.vsizes, orientation="vertical", with_handle=True, height=44, width="100%", css=FRAME
    ):
        with Page():
            yield Text("Código", weight="medium")
        with Page():
            yield Text("Saída", weight="medium")


def resizable_plain():
    with Resizable(sizes=(30, 70), minimum=20, height=28, width="100%", css=FRAME):
        with Page():
            yield Text("Menu", weight="medium")
        with Page():
            yield Text("Conteúdo", weight="medium")


def resizable_stack(s):
    yield Slider(LayoutState.stack_at, min=20, max=60, label=f"Empilha abaixo de {s.layout.stack_at:g}rem")
    with Resizable(
        sizes=(30, 70), minimum=20, stack_below=f"{s.layout.stack_at:g}rem", height=40, width="100%", css=FRAME
    ):
        with Page():
            yield Text("Menu", weight="medium")
        with Page():
            yield Text("Conteúdo", weight="medium")
    yield Text("Palco com 44rem: acima do limite lado a lado, abaixo empilhado.", muted=True, size="sm")


@docs("layout", "Resizable")
def resizable_doc(s):
    yield page(
        "Resizable",
        "Dois ou mais painéis com divisores arrastáveis. As setas movem o divisor em foco; Shift anda mais.",
        demo(resizable_basic, "Três painéis", "`sizes` são porcentagens que somam 100 e ligam ao estado.", width=44),
        demo(resizable_vertical, "Vertical", '`orientation="vertical"` empilha os painéis.', width=44),
        demo(resizable_plain, "Sem alça", "Sem `with_handle` o divisor é só uma linha fina.", width=44),
        demo(
            resizable_stack, "Empilha em tela estreita", "`stack_below` tira o divisor e empilha os painéis.", width=44
        ),
        props={
            "sizes": "Porcentagens dos painéis (somam 100). Aceita campo do estado.",
            "minimum": "Porcentagem mínima de cada painel: um número ou uma lista.",
            "orientation": "`horizontal` (padrão) ou `vertical`.",
            "with_handle": "Mostra uma alça no divisor.",
            "on_change": "Handler que recebe os tamanhos ao soltar o divisor.",
            "stack_below": (
                'Largura (px, ou CSS como `"40rem"`) abaixo da qual os painéis empilham e o divisor some; '
                "só na horizontal."
            ),
        },
    )


# ---------------------------------------------------------------- SidePanel


def sidepanel_basic(s):
    with Row(height=28, width="100%", css=FRAME):
        yield SidePanel(Page(Text("Menu", weight="medium")), size=LayoutState.side_w, minimum=140, maximum=360)
        with Page():
            yield Text("Conteúdo: não muda de tamanho junto com o painel.", muted=True, size="sm")
    yield Text(f"Largura: {s.layout.side_w}px", muted=True, size="sm")


def sidepanel_right(s):
    with Row(height=24, width="100%", css=FRAME):
        with Page():
            yield Text("Conteúdo", muted=True, size="sm")
        yield SidePanel(Page(Text("Detalhes", weight="medium")), size=200, minimum=120, maximum=320, side="right")


@docs("layout", "SidePanel")
def sidepanel_doc(s):
    yield page(
        "SidePanel",
        "Painel lateral com alça de arrasto: só ele muda de largura, sem embrulhar a página num `Resizable`.",
        demo(
            sidepanel_basic,
            "Padrão",
            "`size` liga a um campo em px; grava ao soltar a alça ou ao usar o teclado.",
            width=44,
        ),
        demo(sidepanel_right, "À direita", '`side="right"` põe a alça na borda esquerda.', width=44),
        props={
            "size": "Largura em px (padrão 280). Aceita campo do estado.",
            "minimum": "Largura mínima em px (padrão 160).",
            "maximum": "Largura máxima em px (padrão 480).",
            "side": "`left` (padrão) ou `right`: o lado da página em que o painel fica.",
            "on_change": "Handler que recebe a largura (px) ao soltar a alça; no lugar da gravação automática.",
        },
    )
