"""Layout, parte 2: Scroll, Fit, Tabs, Accordion, Collapsible, Separator, Header, StatusBar, Toolbar, Breadcrumb,
AspectRatio, Carousel e NavigationMenu."""

from __future__ import annotations

from ardor import (
    Accordion,
    AspectRatio,
    Badge,
    Breadcrumb,
    Button,
    Card,
    Carousel,
    Center,
    Collapsible,
    Column,
    Fit,
    Header,
    Icon,
    Image,
    Input,
    NavGroup,
    NavigationMenu,
    NavLink,
    Row,
    Scroll,
    Separator,
    Spacer,
    Stat,
    StatusBar,
    Tabs,
    Text,
    Toggle,
    ToggleGroup,
    Toolbar,
)

from ..kit import demo, page
from ..registry import docs
from ._media import PHOTO, PHOTO_GREEN, PHOTO_WARM
from .layout import LayoutState

FRAME = {"border": "1px solid var(--border)", "border-radius": "0.5rem"}

# ---------------------------------------------------------------- Fit


def fit_basic():
    def card(title: str, **props):
        return Card(Text("Cabe em qualquer largura.", muted=True, size="sm"), title=title, **props)

    def layouts():
        return {
            0: Column(card("Um"), card("Dois"), gap=2),
            400: Row(card("Um", grow=True), card("Dois", grow=True), gap=2, align="stretch"),
        }

    with Row(gap=4, align="start", wrap=True):
        yield Column(Text("15rem: empilha", muted=True, size="xs"), Fit(layouts()), width=60, gap=1)
        yield Column(Text("30rem: lado a lado", muted=True, size="xs"), Fit(layouts()), width=120, gap=1)


@docs("layout", "Fit")
def fit_doc(s):
    yield page(
        "Fit",
        "Troca de arranjo conforme a largura do próprio contêiner, e não a da janela.",
        demo(fit_basic, "Duas larguras", "A chave é a largura mínima em px; vale a maior que cabe.", width=60),
        props={"options": "`{largura_mínima_px: componente}`. Todos ficam montados; só o escolhido aparece."},
    )


# ---------------------------------------------------------------- Scroll


def scroll_basic():
    with Scroll(height=36, width="100%", pad=3, css=FRAME), Column(gap=2):
        for n in range(1, 13):
            yield Text(f"Pedido #{1000 + n} · R$ {n * 87},90", size="sm")


def scroll_follow(s):
    with Row(gap=2):
        yield Button("Adicionar linha", size="sm", variant="outline", icon="plus", on_click=LayoutState.add_line)
        yield Button("Limpar", size="sm", variant="ghost", on_click=LayoutState.clear_lines)
    with Scroll(follow=True, height=28, width="100%", pad=3, css=FRAME), Column(gap=1):
        for line in s.layout.lines:
            yield Text(line, mono=True, size="xs")


def scroll_watch(s):
    with Row(gap=2, align="center"):
        yield Button("Adicionar linha", size="sm", variant="outline", icon="plus", on_click=LayoutState.add_line)
        yield Badge("Acompanhando" if s.layout.following else "Pausado", variant="secondary")
    watch = {"follow": s.layout.following, "on_scroll": LayoutState.watch_scroll}
    with Scroll(**watch, height=28, width="100%", pad=3, css=FRAME), Column(gap=1):
        for line in s.layout.lines:
            yield Text(line, mono=True, size="xs")


@docs("layout", "Scroll")
def scroll_page(s):
    yield page(
        "Scroll",
        "Área com rolagem própria. Dê uma altura e o que passar dela rola dentro da caixa.",
        demo(scroll_basic, "Padrão", width=26),
        demo(
            scroll_follow,
            "Seguir o fim",
            "Com `follow=True` a área acompanha as linhas novas, como um terminal.",
            width=30,
        ),
        demo(
            scroll_watch,
            "Saber onde está",
            "`on_scroll` recebe um `ScrollEvent`: rolar para cima pausa o acompanhamento, voltar ao fim retoma.",
            width=30,
        ),
        props={
            "follow": "Mantém a rolagem no fim quando chega conteúdo novo.",
            "on_scroll": "`on_scroll(state, evento)` com `top`, `at_top` e `at_bottom`: a cada 100 ms rolando, "
            "e na hora ao tocar uma borda ou sair dela.",
            "height": "Altura da área: número na escala ou CSS. Sem altura, ela cresce com o conteúdo.",
            "pad": "Respiro interno.",
        },
    )


# ---------------------------------------------------------------- Tabs


def tabs_basic(s):
    tabs = [("overview", "Visão geral"), ("reports", "Relatórios"), ("alerts", "Alertas")]
    with Tabs(value=LayoutState.tab, tabs=tabs, label="Painel", width="100%"):
        if s.layout.tab == "overview":
            with Row(gap=3):
                yield Stat("Usuários ativos", "2.481", delta="+6%", tone="success")
                yield Stat("Tempo médio", "4m 12s", delta="-3%", tone="success")
        elif s.layout.tab == "reports":
            yield Text("3 relatórios agendados para esta semana.", muted=True)
        else:
            yield Badge("2 alertas abertos", tone="warning", dot=True)


def tabs_form(s):
    tabs = [("perfil", "Perfil"), ("conta", "Conta")]
    with Tabs(value=LayoutState.tab_inner, tabs=tabs, label="Configurações", width="100%"):
        if s.layout.tab_inner == "perfil":
            yield Input("Ana Souza", label="Nome")
        else:
            yield Input("ana@empresa.com.br", label="E-mail", type="email")
        yield Button("Salvar", variant="primary", size="sm")


def tabs_icons(s):
    tabs = [
        ("conta", "Conta", {"icon": "user"}),
        ("seguranca", "Segurança", {"icon": "shield"}),
        ("cobranca", "Cobrança", {"icon": "credit-card", "disabled": True}),
        ("equipe", "Equipe", {"icon": "users"}),
    ]
    with Tabs(value=LayoutState.tab_line, tabs=tabs, variant="line", label="Minha conta", width="100%"):
        yield Text(f"Aba aberta: {s.layout.tab_line}. As setas pulam Cobrança, que está desabilitada.", muted=True)


def tabs_vertical(s):
    tabs = [("geral", "Geral"), ("avisos", "Avisos"), ("privacidade", "Privacidade")]
    with Tabs(value=LayoutState.tab_vert, tabs=tabs, orientation="vertical", label="Preferências"):
        yield Text(f"Preferências: {s.layout.tab_vert}.", muted=True)


@docs("layout", "Tabs")
def tabs_page(s):
    yield page(
        "Tabs",
        "Abas acessíveis: setas, Home e End trocam de aba. Os filhos são o corpo da aba ativa.",
        demo(tabs_basic, "Padrão", "`value` liga a um campo do estado; o `if` escolhe o corpo de cada aba.", width=36),
        demo(tabs_form, "Com cartão", "Cada aba mostra um cartão com os campos dela.", width=30),
        demo(
            tabs_icons,
            "Linha, ícone e desabilitada",
            '`variant="line"` sublinha a aba ativa; `{"icon":, "disabled":}` no terceiro item.',
            width=40,
        ),
        demo(
            tabs_vertical, "Vertical", '`orientation="vertical"`: a lista fica ao lado e as setas são ↑ e ↓.', width=30
        ),
        props={
            "value": "O id da aba ativa. Aceita campo do estado.",
            "tabs": 'Lista de `(id, rótulo)`, `(id, rótulo, {"icon": nome, "disabled": True})` ou dict '
            '`{"id":, "label":, "icon":, "disabled":}`.',
            "orientation": "`horizontal` (padrão) ou `vertical`.",
            "variant": "`default` (pílula) ou `line` (sublinhado na aba ativa).",
            "on_change": "Handler que recebe o id; no lugar da gravação automática.",
            "label": "Nome do conjunto de abas para leitores de tela.",
        },
    )


# ---------------------------------------------------------------- Accordion


def accordion_basic(s):
    with Accordion(width="100%"):
        yield Collapsible(
            Text("Em até 7 dias depois da entrega, sem perguntas.", muted=True, size="sm"),
            title="Posso devolver um produto?", open=LayoutState.open_a,
        )  # fmt: skip
        yield Collapsible(
            Text("Cartão, Pix e boleto. Parcelamos em até 12 vezes.", muted=True, size="sm"),
            title="Quais formas de pagamento?", open=LayoutState.open_b,
        )  # fmt: skip
        yield Collapsible(
            Text("Todo o Brasil, em 3 a 8 dias úteis.", muted=True, size="sm"),
            title="Vocês entregam onde?", open=LayoutState.open_c,
        )  # fmt: skip


def accordion_single(s):
    with Accordion(single=True, width="100%"):
        with Collapsible(title="Passo 1: conta", open=True):
            yield Text("Crie o usuário e confirme o e-mail.", muted=True, size="sm")
        with Collapsible(title="Passo 2: equipe"):
            yield Text("Convide quem vai trabalhar com você.", muted=True, size="sm")
        with Collapsible(title="Passo 3: pronto"):
            yield Text("Abra o painel e comece.", muted=True, size="sm")


def accordion_rich(s):
    with Accordion(width="100%"):
        with Collapsible(title="Plano Free", open=True):
            yield Text("1 projeto · 100 MB", muted=True, size="sm")
        with Collapsible(title="Plano Pro"):
            yield Text("Projetos ilimitados · 50 GB", muted=True, size="sm")
            yield Badge("Mais popular", tone="success")


@docs("layout", "Accordion")
def accordion_page(s):
    yield page(
        "Accordion",
        "Várias seções recolhíveis numa lista só, com as bordas unidas.",
        demo(
            accordion_basic,
            "Perguntas frequentes",
            "Cada `Collapsible` liga ao próprio campo; abrir um não fecha os outros.",
            width=34,
        ),
        demo(accordion_single, "Só uma aberta", "`single=True` fecha as outras quando uma abre.", width=34),
        demo(accordion_rich, "Com conteúdo livre", "O corpo de cada seção aceita qualquer componente.", width=34),
        props={
            "gap": "Espaço entre as seções (padrão: bordas unidas).",
            "single": "`True`: abrir uma seção fecha as outras.",
        },
        also=("Collapsible",),
    )


# ---------------------------------------------------------------- Collapsible


def collapsible_basic(s):
    yield Collapsible(
        Text("Variável API_URL apontando para o servidor de staging.", muted=True, size="sm"),
        Text("Variável DEBUG ligada.", muted=True, size="sm"),
        title="Variáveis de ambiente", open=LayoutState.section, width="100%",
    )  # fmt: skip
    yield Text("Aberta" if s.layout.section else "Fechada", muted=True, size="sm")


def collapsible_open():
    yield Collapsible(
        Row(Icon("check"), Text("Instalar dependências"), gap=2),
        Row(Icon("check"), Text("Rodar as migrações"), gap=2),
        Row(Icon("loader"), Text("Subir o servidor"), gap=2),
        title="3 etapas", open=True, width="100%",
    )  # fmt: skip


@docs("layout", "Collapsible")
def collapsible_page(s):
    yield page(
        "Collapsible",
        "Seção que abre e fecha, com o `<details>` nativo do navegador.",
        demo(collapsible_basic, "Padrão", "`open` liga a um campo booleano do estado.", width=32),
        demo(collapsible_open, "Começa aberta", "`open=True` sem ligação: a seção abre e fecha sozinha.", width=32),
        props={
            "title": "O texto do cabeçalho, que sempre aparece.",
            "open": "Se começa aberta. Aceita campo do estado ou um bool com `on_change`.",
            "on_change": "Handler que recebe o novo valor; no lugar da gravação automática.",
        },
    )


# ---------------------------------------------------------------- Separator


def separator_basic():
    with Column(gap=3, width="100%"):
        yield Text("Entrar na conta", weight="semibold")
        yield Separator()
        yield Text("Use seu e-mail e senha.", muted=True, size="sm")


def separator_label():
    with Column(gap=3, width="100%"):
        yield Button("Continuar com o Google", variant="outline", icon="globe")
        yield Separator("ou")
        yield Input("", placeholder="nome@email.com.br")


def separator_vertical():
    with Row(gap=3, align="center"):
        yield Text("Blog", weight="semibold")
        yield Separator(orientation="vertical")
        yield Text("Docs")
        yield Separator(orientation="vertical")
        yield Text("Fonte")


@docs("layout", "Separator")
def separator_page(s):
    yield page(
        "Separator",
        "Linha que separa blocos de conteúdo, com um rótulo opcional no meio.",
        demo(separator_basic, "Padrão", width=22),
        demo(separator_label, "Com rótulo", "O texto passado vira o rótulo no centro da linha.", width=22),
        demo(separator_vertical, "Vertical", 'Numa `Row`, `orientation="vertical"` ocupa a altura da linha.'),
        props={
            "label": "Texto no meio da linha.",
            "orientation": "`horizontal` (padrão) ou `vertical`; o rótulo só vale na horizontal.",
        },
    )


# ---------------------------------------------------------------- Header


def header_basic(s):
    with Column(width="100%", css=FRAME):
        yield Header(
            "Projetos",
            Button("Novo projeto", icon="plus", size="sm", on_click=LayoutState.notify, value="Projeto criado"),
        )


def header_actions():
    with Column(width="100%", css=FRAME), Header("Painel"):
        yield Button(icon="bell", variant="ghost", size="sm", tooltip="Avisos")
        yield Button(icon="settings", variant="ghost", size="sm", tooltip="Ajustes")
        yield Badge("Pro", tone="secondary")


def header_free():
    with Column(width="100%", css=FRAME), Header():
        yield Icon("layers")
        yield Text("ardor", weight="semibold")
        yield Spacer()
        yield Button("Entrar", variant="ghost", size="sm")


@docs("layout", "Header")
def header_page(s):
    yield page(
        "Header",
        "Barra do topo: o título à esquerda e as ações à direita.",
        demo(header_basic, "Padrão", width=40),
        demo(header_actions, "Várias ações", "Os filhos ficam juntos, na direita.", width=40),
        demo(header_free, "Livre", "Sem `title`, os filhos ocupam a barra: um `Spacer` empurra o resto.", width=40),
        props={"title": "O título à esquerda; o primeiro argumento de texto também vale."},
    )


# ---------------------------------------------------------------- StatusBar


def statusbar_basic():
    with Column(width="100%", css=FRAME), StatusBar():
        yield Badge("Conectado", tone="outline", dot="success")
        yield Text("Linha 42, coluna 8")
        yield Spacer()
        yield Text("UTF-8")
        yield Text("Python 3.14")


def statusbar_counter(s):
    with Column(width="100%", css=FRAME), StatusBar():
        yield Text("1.284 itens")
        yield Text("3 selecionados")
        yield Spacer()
        yield Button("Atualizar", size="sm", variant="ghost", on_click=LayoutState.add_line)
        yield Text(f"{len(s.layout.lines)} eventos no log")


@docs("layout", "StatusBar")
def status_bar_page(s):
    yield page(
        "StatusBar",
        "Barra fina no rodapé da janela, para contadores, conexão e o estado do que está aberto.",
        demo(statusbar_basic, "Padrão", width=40),
        demo(statusbar_counter, "Com ação", "Aceita botões pequenos; o `Spacer` separa os lados.", width=40),
        props={"gap": "Espaço entre os itens (padrão: 1rem)."},
    )


# ---------------------------------------------------------------- Toolbar


def toolbar_basic(s):
    with Toolbar(label="Formatação"):
        yield Toggle(LayoutState.bold, icon="bold", tooltip="Negrito")
        yield Toggle(LayoutState.italic, icon="italic", tooltip="Itálico")
        yield Separator()
        yield Button(icon="link", variant="ghost", size="sm", tooltip="Link")
        yield Button(icon="image", variant="ghost", size="sm", tooltip="Imagem")


def toolbar_group():
    with Toolbar(label="Alinhamento"):
        yield ToggleGroup(
            LayoutState.align,
            [
                ("left", "Esquerda", "align-left"),
                ("center", "Centro", "align-center"),
                ("right", "Direita", "align-right"),
            ],
        )
        yield Separator()
        yield Button("Salvar", size="sm")


@docs("layout", "Toolbar")
def toolbar_page(s):
    yield page(
        "Toolbar",
        "Fileira de ações de um editor ou lista. Setas entre os botões; separadores dividem os grupos.",
        demo(toolbar_basic, "Padrão", "Botões, toggles e `Separator()` entre grupos."),
        demo(toolbar_group, "Com grupo", "Um `ToggleGroup` e um botão na mesma barra."),
        props={"label": "Nome da barra para leitores de tela."},
    )


# ---------------------------------------------------------------- Breadcrumb


def breadcrumb_basic(s):
    items = [("Projetos", "Projetos"), ("Ardor", "Ardor"), ("Componentes", "Componentes")]
    yield Breadcrumb(items, on_click=LayoutState.pick_crumb)
    yield Text(f"Você clicou em: {s.layout.crumb}", muted=True, size="sm")


def breadcrumb_long():
    yield Breadcrumb(
        [
            ("Início", "/"),
            ("Clientes", "/clientes"),
            ("Ana Souza", "/clientes/ana"),
            ("Pedidos", "/clientes/ana/pedidos"),
            ("#1042", ""),
        ],
    )


@docs("layout", "Breadcrumb")
def breadcrumb_page(s):
    yield page(
        "Breadcrumb",
        "O caminho até a página atual. O último item é onde a pessoa está.",
        demo(
            breadcrumb_basic, "Padrão", "`items` é uma lista de `(rótulo, valor)`; o clique manda o valor ao handler."
        ),
        demo(breadcrumb_long, "Caminho longo"),
        props={
            "items": "Lista de `(rótulo, valor)`.",
            "on_click": "Handler que recebe o valor do item clicado.",
            "to": "Com `True`, os valores são páginas de `App(pages=...)` e o clique navega sozinho.",
            "label": "Nome do caminho para leitores de tela.",
        },
    )


# ---------------------------------------------------------------- AspectRatio


def aspect_video():
    with AspectRatio(ratio=16 / 9, width=96):
        yield Image(PHOTO, alt="Montanhas ao fim da tarde")


def aspect_ratios():
    with Row(gap=3, align="start"):
        with AspectRatio(ratio=1, width=36):
            yield Image(PHOTO_WARM, alt="Duna ao pôr do sol")
        with AspectRatio(ratio=4 / 3, width=48):
            yield Image(PHOTO_GREEN, alt="Colinas verdes")


def aspect_content():
    with AspectRatio(ratio=21 / 9, width=96):
        yield Center(Icon("video", size=28), Text("Vídeo em breve", muted=True, size="sm"), gap=3)


@docs("layout", "AspectRatio")
def aspect_ratio_page(s):
    yield page(
        "AspectRatio",
        "Caixa que mantém a proporção enquanto a largura muda: imagens, vídeos e miniaturas.",
        demo(aspect_video, "16 por 9", "O padrão. A altura vem da largura."),
        demo(aspect_ratios, "Outras proporções", "`ratio=1` é quadrado; `4 / 3` é o de uma foto."),
        demo(aspect_content, "Com conteúdo", "Serve para qualquer filho, não só imagens."),
        props={"ratio": "Largura dividida pela altura (padrão `16 / 9`)."},
    )


# ---------------------------------------------------------------- Carousel


def carousel_basic(s):
    with Carousel(index=LayoutState.slide, label="Destinos", width=96):
        yield Card(Image(PHOTO, alt="Serra", height=40), title="Serra", description="Trilhas e ar frio.")
        yield Card(Image(PHOTO_WARM, alt="Deserto", height=40), title="Deserto", description="Dunas ao pôr do sol.")
        yield Card(Image(PHOTO_GREEN, alt="Vale", height=40), title="Vale", description="Campos a perder de vista.")
    yield Text(f"Slide {s.layout.slide + 1} de 3", muted=True, size="sm")


def carousel_loop(s):
    with Carousel(index=LayoutState.slide_loop, loop=True, label="Depoimentos", width=96):
        yield Card(Text("“Instalei em dez minutos e já usamos todo dia.”", muted=True), title="Marina, design")
        yield Card(Text("“Troquei o Electron por isso e a janela abre na hora.”", muted=True), title="Paulo, backend")
        yield Card(Text("“As telas ficaram iguais ao shadcn, só que em Python.”", muted=True), title="Júlia, produto")


def carousel_auto(s):
    with Carousel(index=LayoutState.slide_auto, loop=True, autoplay=4, label="Destaques", width=96):
        yield Card(
            Text("Para ao passar o mouse ou focar, e não roda com movimento reduzido.", muted=True), title="Automático"
        )
        yield Card(Text("Arraste com o mouse ou o dedo para trocar de slide.", muted=True), title="Arrastar")
        yield Card(Text("Os pontos abaixo também levam direto ao slide.", muted=True), title="Pontos")


@docs("layout", "Carousel")
def carousel_page(s):
    yield page(
        "Carousel",
        "Um slide por vez, com botões redondos e as setas do teclado.",
        demo(carousel_basic, "Padrão", "`index` liga ao slide atual no estado."),
        demo(carousel_loop, "Em loop", "Com `loop=True` o último slide volta ao primeiro."),
        demo(carousel_auto, "Automático", "`autoplay=4` troca a cada 4 segundos; arraste ou use os pontos."),
        props={
            "autoplay": "Segundos entre as trocas. Para no hover, no foco e com movimento reduzido.",
            "indicators": "Pontos clicáveis abaixo do carrossel (padrão `True`).",
            "index": "O slide atual (0 é o primeiro). Aceita campo do estado.",
            "loop": "Volta ao começo depois do último slide.",
            "on_change": "Handler que recebe o índice; no lugar da gravação automática.",
            "label": "Nome do carrossel para leitores de tela.",
        },
    )


# ---------------------------------------------------------------- NavigationMenu


def navmenu_basic(s):
    yield NavigationMenu(
        [
            NavGroup(
                "Começar",
                [
                    NavLink(
                        "Instalação", LayoutState.pick_menu, "install", "Como instalar a lib com o uv.", icon="download"
                    ),
                    NavLink(
                        "Primeira app", LayoutState.pick_menu, "first", "Uma janela com um contador.", icon="rocket"
                    ),
                ],
            ),
            NavGroup(
                "Componentes",
                [
                    NavLink("Botões", LayoutState.pick_menu, "buttons", "Ações e toggles.", icon="mouse-pointer-click"),
                    NavLink("Tabelas", LayoutState.pick_menu, "tables", "DataTable com filtro.", icon="table"),
                ],
            ),
            NavLink("Changelog", LayoutState.pick_menu, "changelog"),
        ]
    )
    yield Text(f"Escolhido: {s.layout.menu_pick or 'nada ainda'}", muted=True, size="sm")


@docs("layout", "NavigationMenu")
def navigation_menu_page(s):
    yield page(
        "NavigationMenu",
        "Menu de navegação do topo: grupos abrem um painel de links e links soltos navegam direto.",
        demo(navmenu_basic, "Padrão", "Passe o mouse ou clique num grupo. Setas andam; Esc fecha."),
        props={
            "items": "Lista de `NavGroup` (abre um painel) e `NavLink` (navega).",
            "label": "Nome do menu para leitores de tela.",
        },
        also=("NavGroup", "NavLink"),
    )
