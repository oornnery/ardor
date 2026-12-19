"""Galeria de layout, conteúdo, sobreposição e gráficos: todos os componentes novos numa app só.

uv run python examples/gallery_layout.py          # janela nativa
uv run python examples/gallery_layout.py --web    # no navegador
"""

from datetime import datetime, timedelta

from ardor import (
    App,
    Banner,
    Button,
    ButtonGroup,
    Column,
    DescriptionList,
    Field,
    Fieldset,
    FileDrop,
    Grid,
    Input,
    InputGroup,
    Item,
    ItemGroup,
    RelativeTime,
    Resizable,
    Row,
    SearchButton,
    State,
    Text,
    ThemeToggle,
)
from ardor.components.charts import BarChart, LineChart, Sparkline
from ardor.components.content import (
    Alert,
    Avatar,
    Badge,
    Card,
    CardFooter,
    Code,
    Empty,
    Heading,
    Icon,
    Image,
    Kbd,
    Link,
    Markdown,
    Progress,
    Skeleton,
    Spinner,
    Stat,
    Stepper,
    Timeline,
)
from ardor.components.layout import (
    Accordion,
    AspectRatio,
    Breadcrumb,
    Carousel,
    Center,
    Collapsible,
    Header,
    NavGroup,
    NavigationMenu,
    NavItem,
    NavLink,
    Page,
    Scroll,
    Separator,
    Sidebar,
    SidebarTrigger,
    Spacer,
    Stack,
    StatusBar,
    Tabs,
    Toolbar,
)
from ardor.components.overlay import (
    CommandPalette,
    ContextMenu,
    Dialog,
    Drawer,
    DropdownMenu,
    HoverCard,
    Menubar,
    MenubarMenu,
    MenuItem,
    MenuSeparator,
    Popover,
    Sheet,
    Tooltip,
)

AVATAR_SRC = (
    "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='80' height='80'%3E"
    "%3Crect width='80' height='80' fill='%23999'/%3E%3Ccircle cx='40' cy='30' r='14' fill='%23fff'/%3E"
    "%3Crect x='20' y='50' width='40' height='22' rx='10' fill='%23fff'/%3E%3C/svg%3E"
)
IMAGE_SRC = (
    "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='320' height='160'%3E"
    "%3Crect width='320' height='160' fill='%23999'/%3E%3C/svg%3E"
)
TABS = [
    ("overview", "Visão geral"),
    ("layout", "Layout"),
    ("groups", "Grupos"),
    ("content", "Conteúdo"),
    ("overlay", "Sobreposição"),
    ("charts", "Gráficos"),
    ("extras", "Extras"),
]

NAV_TAB = {"content": "content", "overlay": "overlay"}

MARKDOWN_DEMO = """## Notas da versão

Texto com **negrito**, *itálico*, `código` e um [link](https://example.com).

- Primeiro item
- Segundo item

> Citação curta.

```json
{"nome": "ardor", "ok": true, "versao": 1}
```
"""


class Gallery(State):
    tab: str = "overview"
    dialog_open: bool = False
    sheet_open: bool = False
    drawer_open: bool = False
    palette_open: bool = False
    split: tuple[float, ...] = (50.0, 50.0)
    collapsed: bool = False
    section_open: bool = True
    nav: str = "overview"
    route: str = "home"
    action: str = "nenhuma"
    step: int = 1
    slide: int = 0
    url: Field = Field("")
    sizes: tuple[float, ...] = (25.0, 50.0, 25.0)
    view_mode: str = "lista"

    def picked(self, paths: tuple[str, ...]) -> None:
        self.action = f"{len(paths)} arquivo(s)"

    def set_view(self, value: str) -> None:
        self.view_mode = value

    def toggle_sidebar(self) -> None:
        self.collapsed = not self.collapsed

    def pick_nav(self, value: str) -> None:
        self.nav = value
        self.route = value
        self.tab = NAV_TAB.get(value, "overview")

    def set_action(self, value: str) -> None:
        self.action = str(value)

    def go(self, value: str) -> None:
        self.route = str(value)

    def open_dialog(self) -> None:
        self.dialog_open = True

    def close_dialog(self) -> None:
        self.dialog_open = False

    def open_sheet(self) -> None:
        self.sheet_open = True

    def close_sheet(self) -> None:
        self.sheet_open = False

    def open_drawer(self) -> None:
        self.drawer_open = True

    def close_drawer(self) -> None:
        self.drawer_open = False

    def open_palette(self) -> None:
        self.palette_open = True

    def close_palette(self) -> None:
        self.palette_open = False

    def next_step(self) -> None:
        self.step = min(self.step + 1, 2)

    def prev_step(self) -> None:
        self.step = max(self.step - 1, 0)


def menu_items() -> list[MenuItem | MenuSeparator]:
    return [
        MenuItem("Copiar", Gallery.set_action, value="copiou", icon="copy", shortcut="ctrl+c"),
        MenuItem("Renomear", Gallery.set_action, value="renomeou", icon="edit", shortcut="F2"),
        MenuSeparator(),
        MenuItem("Excluir", Gallery.set_action, value="excluiu", icon="trash-2", destructive=True),
    ]


def header() -> Header:
    return Header(
        SidebarTrigger(Gallery.collapsed),
        Separator(orientation="vertical", height=4),
        Text("Galeria", weight="semibold"),
        Spacer(),
        SearchButton("Buscar...", on_click=Gallery.open_palette),
        Button(icon="maximize", on_click=Gallery.open_dialog, variant="ghost", tooltip="Diálogo"),
        Button(icon="panel-right", on_click=Gallery.open_sheet, variant="ghost", tooltip="Painel"),
        ThemeToggle(),
    )


def sidebar(s: Gallery):
    with Sidebar(title="ardor", collapsed=s.collapsed):
        yield NavItem(
            "Visão geral",
            icon="layout-dashboard",
            active=s.nav == "overview",
            on_click=Gallery.pick_nav,
            value="overview",
        )
        yield NavItem(
            "Conteúdo",
            icon="file-text",
            active=s.nav == "content",
            on_click=Gallery.pick_nav,
            value="content",
        )
        yield NavItem(
            "Sobreposição",
            icon="layers",
            active=s.nav == "overlay",
            on_click=Gallery.pick_nav,
            value="overlay",
        )
        yield Spacer()
        yield NavItem(
            "Ajustes",
            icon="settings",
            active=s.nav == "settings",
            on_click=Gallery.pick_nav,
            value="settings",
        )


def overview(s: Gallery):
    yield Breadcrumb(
        [("Início", "home"), ("Galeria", "gallery"), ("Visão geral", "overview")],
        on_click=Gallery.go,
    )
    yield Heading("Visão geral", level=2)
    yield Alert("Tudo certo", "Layout, conteúdo e sobreposição no mesmo lugar.", tone="success", icon="circle-check")
    with Row(gap=4, wrap=True):
        yield Stat("Usuários", 128, delta="+4%", tone="success")
        yield Stat("Latência", "42 ms", delta="-8%", tone="success")
        yield Stat("Erros", 3, delta="+2", tone="destructive")
    with Row(gap=2, wrap=True):
        for tone in ("default", "secondary", "outline", "success", "warning", "destructive", "info"):
            yield Badge(tone, tone=tone)
    with Row(gap=3, align="center", wrap=True):
        yield Avatar(name="Ana Souza")
        yield Avatar(src=AVATAR_SRC, name="Foto")
        yield Icon("star", size=20)
        yield Kbd("Ctrl+K")
        yield Spinner()
        yield Link("Documentação", href="https://example.com")
        yield Link("Trocar rota", on_click=Gallery.go, value="conteudo")
        yield Text(f"rota: {s.route}", muted=True, size="sm")
    with Grid(cols=2, gap=4):
        with Card(title="Cartão", description="Título, descrição e rodapé com ações."):
            yield Text("Corpo do cartão.")
            with CardFooter():
                yield Button("Cancelar", variant="ghost")
                yield Button("Salvar", on_click=Gallery.set_action, value="salvou")
        with Card(title="Imagem"):
            yield Image(IMAGE_SRC, alt="Imagem de exemplo", height=24)
            yield Text("Imagem com object-fit cover.", muted=True, size="sm")


def layout_section(s: Gallery):
    yield Heading("Layout e conteúdo", level=2)
    yield Toolbar(
        Button("Novo", icon="plus", size="sm", variant="outline"),
        Separator(),
        Button("Editar", icon="edit", size="sm", variant="ghost"),
        label="Ferramentas",
    )
    with Row(gap=4, align="center"):
        with Carousel(index=Gallery.slide, width=80, key="carousel"):
            for n in range(1, 6):
                with Card(pad=6), Center(height=32):
                    yield Text(str(n), size="4xl", weight="semibold")
        yield Text(f"Slide {s.slide + 1} de 5", muted=True, size="sm")
    frame = {"border": "1px solid var(--border)", "border_radius": "var(--radius)"}
    yield Resizable(
        Column(Text("Painel esquerdo"), Text(f"{s.split[0]:.0f}%", muted=True, size="sm"), pad=4),
        Column(Text("Painel direito"), Text("Arraste o divisor ou use as setas.", muted=True, size="sm"), pad=4),
        sizes=Gallery.split,
        minimum=20,
        height=40,
        css=frame,
    )
    with Scroll(height=24, follow=True, pad=3, css=frame):
        for index in range(1, 13):
            yield Text(f"Linha de log {index}", size="sm")
    with Row(gap=3, align="center", wrap=True):
        yield Center(Text("Centralizado"), height=12, width=24)
        yield AspectRatio(Center(Text("16:9")), ratio=16 / 9, width=40)
        yield Stack(
            Avatar(name="Ana"),
            Badge("1", tone="destructive", css={"place_self": "start end", "translate": "40% -40%"}),
        )
        yield Row(Text("esq"), Spacer(), Text("dir"), width=40)
    with Accordion():
        yield Collapsible(Text("Conteúdo da primeira seção."), title="Primeira seção", open=Gallery.section_open)
        yield Collapsible(Text("Conteúdo da segunda seção."), title="Segunda seção")


def content_section(s: Gallery):
    yield Heading("Conteúdo e feedback", level=2)
    with Grid(cols=2, gap=4):
        yield Empty(
            Button("Criar item", on_click=Gallery.set_action, value="criou"),
            icon="inbox",
            title="Nada por aqui",
            description="Crie o primeiro item.",
        )
        yield Empty(icon="folder", title="Pasta vazia", description="Sem arquivos.")
    yield Alert("Atenção", "Disco quase cheio.", tone="warning", icon="alert-triangle")
    yield Progress(62)
    yield Skeleton(height=6)
    yield Timeline([("Checagem", "Servidor respondeu em 42 ms", "10:00"), ("Deploy", "Versão 1.2", "10:05")])
    yield Stepper(["Conta", ("Projeto", "Nome e pasta"), "Pronto"], current=s.step)
    with Row(gap=2):
        yield Button("Anterior", on_click=Gallery.prev_step, variant="outline")
        yield Button("Próximo", on_click=Gallery.next_step)
    yield Code("def ola():\n    # diz oi\n    return 'mundo', 42", lang="python")
    yield Markdown(MARKDOWN_DEMO)


def groups_section(s: Gallery):
    frame = {"border": "1px solid var(--border)", "border_radius": "var(--radius)"}
    yield Heading("Grupos", level=2)
    with Row(gap=4, wrap=True, align="center"):
        with ButtonGroup(label="Visualização"):
            for mode in ("lista", "grade", "tabela"):
                yield Button(
                    mode.capitalize(),
                    variant="default" if s.view_mode == mode else "outline",
                    size="sm",
                    on_click=Gallery.set_view,
                    value=mode,
                )
        with ButtonGroup(orientation="vertical"):
            yield Button("Acima", variant="outline", size="sm")
            yield Button("Abaixo", variant="outline", size="sm")
    yield InputGroup(s.url, start="https://", end=Button("Copiar", variant="ghost"), placeholder="ardor.dev", width=80)
    yield InputGroup(Field(""), icon="search", end=Kbd("/"), placeholder="Buscar", label="Busca", width=80)
    with ItemGroup(width=96):
        yield Item(
            title="Ana Souza",
            description="Administradora",
            icon="user",
            variant="outline",
            actions=Button("Abrir", variant="outline", size="sm"),
        )
        yield Item(
            title="Bia Lima",
            description="Clique na linha.",
            media=Avatar(name="Bia Lima"),
            variant="muted",
            on_click=Gallery.set_action,
            value="Bia",
        )
        yield Item(title="Item compacto", size="sm", variant="outline")
    yield Resizable(
        Column(Text("Navegação"), pad=4),
        Column(Text("Conteúdo"), Text(f"tamanhos {[round(n) for n in s.sizes]}", muted=True, size="sm"), pad=4),
        Column(Text("Detalhes"), pad=4),
        sizes=Gallery.sizes,
        with_handle=True,
        height=32,
        css=frame,
    )


def overlay_section(s: Gallery):
    yield Heading("Sobreposição", level=2)
    yield Text("Botões e gatilhos abrem diálogo, painel, popover, menus e paleta.")
    yield NavigationMenu(
        [
            NavGroup(
                "Começar",
                [
                    NavLink("Instalação", Gallery.set_action, "instalação", "uv add ardor e uma janela em 5 linhas."),
                    NavLink("Estado", Gallery.set_action, "estado", "State congelado, um rascunho por evento."),
                    NavLink("View", Gallery.set_action, "view", "Geradores com with: Row, Column, Card."),
                    NavLink("Testes", Gallery.set_action, "testes", "Tester roda a app sem janela."),
                ],
            ),
            NavGroup(
                "Componentes",
                [
                    NavLink("Formulários", Gallery.set_action, "forms", "Input, Select, Slider...", icon="text-cursor"),
                    NavLink("Dados", Gallery.set_action, "dados", "Table virtual, List, Tree, Log.", icon="table"),
                ],
            ),
            NavLink("Docs", Gallery.set_action, "docs"),
        ]
    )
    yield Menubar(
        MenubarMenu("Arquivo", menu_items()),
        MenubarMenu(
            "Editar",
            [
                MenuItem("Desfazer", Gallery.set_action, value="desfez", shortcut="Ctrl+Z"),
                MenuItem("Refazer", Gallery.set_action, value="refez", shortcut="Ctrl+Shift+Z"),
            ],
        ),
        MenubarMenu("Ver", [MenuItem("Tela cheia", Gallery.set_action, value="tela cheia", icon="maximize")]),
    )
    with Row(gap=2, wrap=True, align="center"):
        yield Button("Abrir diálogo", icon="maximize", on_click=Gallery.open_dialog)
        yield Button("Abrir painel", icon="panel-right", on_click=Gallery.open_sheet)
        yield Button("Abrir gaveta", icon="panel-bottom", on_click=Gallery.open_drawer)
        yield Button("Abrir paleta", icon="search", on_click=Gallery.open_palette)
        yield Popover(Text("Conteúdo do popover."), trigger_text="Popover", trigger_icon="info")
        yield DropdownMenu("Ações", trigger_icon="settings", items=menu_items())
        yield Tooltip(Button("Passe o mouse", variant="outline"), "Esta é uma dica")
        with HoverCard(Button("@ardor", variant="link")), Row(gap=3, align="start"):
            yield Avatar(src=AVATAR_SRC, name="ardor")
            with Column(gap=1):
                yield Text("@ardor", weight="semibold", size="sm")
                yield Text("UI desktop em Python com o visual do shadcn.", size="sm")
                yield Text("Desde dezembro de 2026", muted=True, size="xs")
    yield ContextMenu(
        Card(title="Botão direito", description="Abra o menu de contexto nesta área."),
        items=menu_items(),
    )
    yield Text(f"Última ação: {s.action}", muted=True, size="sm")


def charts_section(s: Gallery):
    yield Heading("Gráficos", level=2)
    with Grid(cols=2, gap=4):
        with Card(title="Sparkline", description="Tendência compacta."):
            yield Sparkline([3, 5, 4, 7, 6, 9, 8, 11], label="Tendência")
        with Card(title="Linhas", description="Séries com rótulos no eixo X."):
            yield LineChart(
                {"Receita": (12, 18, 15, 22, 26), "Custo": (8, 10, 11, 12, 14)},
                labels=("Jan", "Fev", "Mar", "Abr", "Mai"),
            )
    with Card(title="Barras", description="Valores por categoria."):
        yield BarChart([("A", 4), ("B", 7), ("C", 5), ("D", 9), ("E", 6)])


def extras_section(s: Gallery):
    yield Heading("Extras", level=2)
    for tone in ("info", "warning", "destructive"):
        yield Banner(
            f"Banner {tone}: manutenção às 22h.", tone=tone, icon="info", on_close=Gallery.set_action, value=tone
        )
    with Grid(cols=2, gap=6):
        with Fieldset(legend="Endereço", description="Onde entregar o pedido."):
            yield Input("", label="Rua", placeholder="Av. Brasil, 100")
            yield Input("", label="Cidade", placeholder="São Paulo")
        with Fieldset(legend="Cobrança", description="Desligado enquanto o pedido não fecha.", disabled=True):
            yield Input("", label="Cartão", placeholder="0000 0000 0000 0000")
        yield DescriptionList({"Nome": "Ana Souza", "Plano": "Pro", "Desde": "12/03/2024"})
        yield DescriptionList({"Nome": "Ana Souza", "Plano": "Pro", "Desde": "12/03/2024"}, orientation="vertical")
    now = datetime.now()
    with Row(gap=4):
        for ago in (timedelta(seconds=5), timedelta(minutes=3), timedelta(hours=5), timedelta(days=9)):
            yield RelativeTime(now - ago)
        yield RelativeTime(now + timedelta(days=2))
    yield FileDrop(
        on_pick=Gallery.picked, title="Escolher arquivos", description="PNG ou JPG, até 5 MB.", multiple=True
    )


def tab_body(s: Gallery):
    if s.tab == "layout":
        yield from layout_section(s)
    elif s.tab == "groups":
        yield from groups_section(s)
    elif s.tab == "content":
        yield from content_section(s)
    elif s.tab == "overlay":
        yield from overlay_section(s)
    elif s.tab == "charts":
        yield from charts_section(s)
    elif s.tab == "extras":
        yield from extras_section(s)
    else:
        yield from overview(s)


def modals(s: Gallery):
    yield Drawer(
        Text("Puxe para baixo, aperte Esc ou clique fora para fechar."),
        Button("Fechar", variant="outline", on_click=Gallery.close_drawer),
        open=Gallery.drawer_open,
        title="Gaveta",
        description="Sobe de baixo, como o Drawer do shadcn.",
    )
    yield Dialog(
        Text("Conteúdo do diálogo. Feche por Esc, pelo fundo ou pelo botão."),
        Row(
            Button("Cancelar", variant="outline", on_click=Gallery.close_dialog),
            Button("Fechar", on_click=Gallery.close_dialog),
        ),
        open=Gallery.dialog_open,
        title="Diálogo",
        description="Janela modal nativa.",
    )
    yield Sheet(
        Text("Conteúdo do painel lateral."),
        Button("Fechar painel", on_click=Gallery.close_sheet),
        open=Gallery.sheet_open,
        title="Painel",
        side="right",
    )
    yield CommandPalette(
        open=Gallery.palette_open,
        placeholder="Buscar comandos...",
        items=[
            MenuItem("Abrir diálogo", Gallery.open_dialog, icon="maximize"),
            MenuItem("Abrir painel", Gallery.open_sheet, icon="panel-right"),
            MenuItem("Ir para início", Gallery.go, value="home", icon="layout-dashboard"),
            MenuItem("Fechar", Gallery.close_palette, icon="x"),
        ],
    )


def view(s: Gallery):
    with Column(gap=0, grow=True):
        with Row(gap=0, grow=True, align="stretch"):
            yield from sidebar(s)
            with Page(gap=6):
                yield header()
                with Tabs(value=Gallery.tab, tabs=TABS):
                    yield from tab_body(s)
        yield StatusBar(Text("Pronto", size="sm"), Spacer(), Text(f"Ação: {s.action}", size="sm"))
    yield from modals(s)


if __name__ == "__main__":
    App(Gallery(), view, title="Galeria", theme="light").run()
