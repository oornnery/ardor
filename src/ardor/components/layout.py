"""Layout: linhas, colunas, grades e a moldura da app.

Props comuns a todo componente (o renderizador aplica sozinho):
- `gap`, `pad`: número na escala do Tailwind (4 = 1rem) ou texto CSS ("12px");
- `grow`: ocupa o espaço livre; `width`, `height`: número (escala) ou texto CSS;
- `align` (eixo cruzado) e `justify` (eixo principal): "start", "center", "end", "stretch", "between"...;
- `cls`: classes extras; `css`: dict de estilo; `hidden`; `tooltip`.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any, Literal

from ..effects import go, is_current
from ..icons import icon_svg
from ..tree import UNSET, Node, bind

type Handler = Callable[..., Any]


class Row(Node):
    """Filhos lado a lado. `Row(a, b, gap=2)` ou `with Row(gap=2):`."""

    kind = "row"

    def __init__(self, *children: Any, gap: int | str | None = 2, wrap: bool | None = None, **props: Any) -> None:
        super().__init__(*children, gap=gap, wrap=wrap, **props)


class Column(Node):
    """Filhos empilhados. `Column(a, b, gap=2)` ou `with Column():`."""

    kind = "column"

    def __init__(self, *children: Any, gap: int | str | None = 2, **props: Any) -> None:
        super().__init__(*children, gap=gap, **props)


class Grid(Node):
    """Grade. `cols=3` (colunas iguais), `cols="240px 1fr"` (CSS) ou `min_cell=60` (quantas couberem)."""

    kind = "grid"

    def __init__(
        self,
        *children: Any,
        cols: int | str | None = None,
        min_cell: int | str | None = None,
        gap: int | str | None = 4,
        **props: Any,
    ) -> None:
        super().__init__(*children, cols=cols, min_cell=min_cell, gap=gap, **props)


class Span(Node):
    """Um filho de `Grid` que ocupa várias células: `Span(card, cols=2)`."""

    kind = "span"

    def __init__(self, *children: Any, cols: int = 1, rows: int = 1, **props: Any) -> None:
        super().__init__(*children, cols=cols, rows=rows, **props)


class Stack(Node):
    """Filhos empilhados no mesmo lugar: `Stack(Avatar(name="Ana"), Badge("chefe"))`."""

    kind = "stack"

    def __init__(self, *children: Any, **props: Any) -> None:
        super().__init__(*children, **props)


class Center(Node):
    """Centraliza os filhos nos dois eixos."""

    kind = "center"

    def __init__(self, *children: Any, **props: Any) -> None:
        super().__init__(*children, **props)


class Spacer(Node):
    """Ocupa o espaço livre e empurra o resto para o fim."""

    kind = "spacer"

    def __init__(self, **props: Any) -> None:
        super().__init__(**props)


class Page(Node):
    """Área principal com rolagem própria; `pad=6` (1.5rem) por padrão."""

    kind = "page"

    def __init__(self, *children: Any, pad: int | str | None = 6, **props: Any) -> None:
        super().__init__(*children, pad=pad, **props)


class Sidebar(Node):
    """Barra lateral recolhível (`collapsed=`); `on_toggle=` mostra o botão de recolher.

    `icon=` põe o logo num quadrado da cor primária e `subtitle=` uma linha embaixo do título (a versão, o plano).
    Agrupe os itens com `SidebarGroup("Plataforma", ...)` e prenda o rodapé com `SidebarFooter(...)`.
    """

    kind = "sidebar"

    def __init__(
        self,
        *children: Any,
        title: str | None = None,
        subtitle: str | None = None,
        icon: str | None = None,
        collapsed: bool = False,
        on_toggle: Handler | None = None,
        **props: Any,
    ) -> None:
        super().__init__(
            *children,
            title=title,
            subtitle=subtitle,
            icon=icon_svg(icon) if icon else None,
            collapsed=bool(collapsed),
            toggle_icon=icon_svg("panel-left"),
            **props,
        )
        self.on("toggle", on_toggle)


class SidebarGroup(Node):
    """Grupo de itens da barra lateral com um rótulo pequeno em cima; o rótulo some com a barra recolhida."""

    kind = "sidebar-group"

    def __init__(self, label: str | None = None, *children: Any, **props: Any) -> None:
        super().__init__(*children, label=label, **props)


class SidebarFooter(Node):
    """Rodapé da barra lateral, preso embaixo (ajustes, atalhos, um cartão de status)."""

    kind = "sidebar-footer"

    def __init__(self, *children: Any, **props: Any) -> None:
        super().__init__(*children, **props)


class NavItem(Node):
    """Item da barra lateral. `active` marca a página atual; `value=` vai para `on_click`.

    `to="orders"` leva à página de `App(pages=...)` e marca o item ativo sozinho.
    """

    kind = "nav-item"

    def __init__(
        self,
        text: str = "",
        *,
        icon: str | None = None,
        active: bool | None = None,
        on_click: Handler | None = None,
        value: Any = UNSET,
        to: str | None = None,
        **props: Any,
    ) -> None:
        if to is not None:
            on_click, value = go, to
        active = is_current(to) if active is None else active
        super().__init__(text=text, icon=icon_svg(icon) if icon else None, active=bool(active), **props)
        self.on("click", on_click, value)


class Split(Node):
    """Dois painéis com divisor arrastável (pointer e setas). `ratio` vai de 0 a 1.

    Aceita campo (`Split(a, b, ratio=Dash.ratio)`), float + `on_change=`, ou só float. Os dois painéis vão como
    argumentos ou pelo bloco (`with Split(): yield a; yield b`).
    `minimum`/`maximum` limitam o ratio; `vertical=True` empilha os painéis.
    """

    kind = "split"

    def __init__(
        self,
        *children: Any,
        ratio: Any = 0.5,
        vertical: bool = False,
        minimum: float = 0.1,
        maximum: float = 0.9,
        on_change: Handler | None = None,
        **props: Any,
    ) -> None:
        if children and len(children) != 2:
            raise TypeError("Split exige exatamente dois filhos")
        low, high = float(minimum), float(maximum)
        if not 0 <= low <= high <= 1:
            raise ValueError("Split: minimum e maximum precisam estar entre 0 e 1, com minimum <= maximum")
        current, setter = bind(ratio, kind="Split")
        try:
            value = float(current)
        except TypeError, ValueError:
            raise TypeError(f"Split: ratio precisa ser número, veio {current!r}") from None
        super().__init__(
            *children,
            ratio=value,
            vertical=bool(vertical),
            minimum=low,
            maximum=high,
            **props,
        )
        self.on("change", on_change or setter)

    def __exit__(self, *exc: object) -> None:
        super().__exit__(*exc)
        if not exc[0] and len(self.children) != 2:
            raise TypeError(f"Split exige exatamente dois filhos; o bloco produziu {len(self.children)}")


class Scroll(Node):
    """Área com rolagem própria. `follow=True` mantém rolado no fim (logs)."""

    kind = "scroll"

    def __init__(self, *children: Any, follow: bool = False, **props: Any) -> None:
        super().__init__(*children, follow=bool(follow), **props)


class Tabs(Node):
    """Abas acessíveis (setas, Home/End). `value=` é o id ativo; os filhos são o corpo da aba ativa.

    `Tabs(value=Dash.tab, tabs=[("overview", "Visão geral"), ("settings", "Ajustes")])`
    """

    kind = "tabs"

    def __init__(
        self,
        *children: Any,
        value: Any = "",
        tabs: Iterable[tuple[Any, str]] = (),
        on_change: Handler | None = None,
        label: str | None = None,
        **props: Any,
    ) -> None:
        current, setter = bind(value, kind="Tabs")
        entries = [[str(tab_id), str(text)] for tab_id, text in tabs]
        super().__init__(*children, value=str(current), tabs=entries, label=label, **props)
        self.on("change", on_change or setter)


class Carousel(Node):
    """Um slide por vez, com os botões redondos do shadcn e as setas do teclado. `index=` é o slide atual.

    `Carousel(Card(...), Card(...), Card(...), index=Dash.slide, loop=True)`
    """

    kind = "carousel"

    def __init__(
        self,
        *slides: Any,
        index: Any = 0,
        loop: bool = False,
        on_change: Handler | None = None,
        label: str = "Carrossel",
        **props: Any,
    ) -> None:
        current, setter = bind(index, kind="Carousel")
        super().__init__(*slides, index=int(current), loop=bool(loop), label=label, **props)
        self.on("change", on_change or setter)


class Collapsible(Node):
    """Seção que abre e fecha com `<details>` nativo. `open` aceita campo ou bool + `on_change=`."""

    kind = "collapsible"

    def __init__(
        self,
        *children: Any,
        title: str = "",
        open: Any = False,
        on_change: Handler | None = None,
        **props: Any,
    ) -> None:
        current, setter = bind(open, kind="Collapsible")
        super().__init__(*children, title=title, open=bool(current), **props)
        self.on("change", on_change or setter)


class Accordion(Node):
    """Agrupa vários `Collapsible` numa lista com bordas juntas."""

    kind = "accordion"

    def __init__(self, *children: Any, **props: Any) -> None:
        super().__init__(*children, **props)


class Separator(Node):
    """Linha divisória, com rótulo opcional. (O `ardor.Separator` do menu nativo é outro tipo.)

    `orientation="vertical"` faz uma linha na altura do contêiner (numa `Row`); o rótulo só vale na horizontal.
    """

    kind = "separator"

    def __init__(
        self, label: str | None = None, *, orientation: Literal["horizontal", "vertical"] = "horizontal", **props: Any
    ) -> None:
        if orientation not in ("horizontal", "vertical"):
            raise ValueError(f"Separator: orientation é 'horizontal' ou 'vertical', veio {orientation!r}")
        super().__init__(label=label, orientation=orientation if orientation == "vertical" else None, **props)


class Header(Node):
    """Barra do topo: título à esquerda e ações (filhos) à direita. `Header("Título", Button(...))`."""

    kind = "header"

    def __init__(self, *children: Any, title: str | None = None, **props: Any) -> None:
        if title is None and children and isinstance(children[0], str):
            title, children = children[0], children[1:]
        super().__init__(*children, title=title, **props)


class PageHeader(Node):
    """Cabeçalho de página: título, descrição e ações (filhos) à direita.

    `PageHeader("Contas", Button("Nova conta", Dash.new), description="Ramais e troncos SIP")`;
    `back="Contas"` com `on_back=` põe o link "‹ Contas" acima do título.
    """

    kind = "page-header"

    def __init__(
        self,
        title: str,
        *children: Any,
        description: str | None = None,
        back: str | None = None,
        on_back: Handler | None = None,
        value: Any = UNSET,
        **props: Any,
    ) -> None:
        super().__init__(*children, title=title, description=description, back=back, **props)
        self.on("back", on_back, value)


class StatusBar(Node):
    """Barra de status no rodapé da janela (contadores, conexão)."""

    kind = "statusbar"

    def __init__(self, *children: Any, **props: Any) -> None:
        super().__init__(*children, **props)


class Toolbar(Node):
    """Fileira de ações com `role=toolbar`; filhos são botões e separadores."""

    kind = "toolbar"

    def __init__(self, *children: Any, label: str | None = None, **props: Any) -> None:
        super().__init__(*children, label=label, **props)


class Breadcrumb(Node):
    """Caminho da página: `items=[(rótulo, valor)]`. O clique manda o valor para `on_click`.

    Com `to=True`, os valores são páginas de `App(pages=...)` e o clique navega sozinho.
    """

    kind = "breadcrumb"

    def __init__(
        self,
        items: Iterable[tuple[str, Any]] = (),
        *,
        on_click: Handler | None = None,
        to: bool = False,
        label: str = "Trilha",
        **props: Any,
    ) -> None:
        entries = [[str(text), value] for text, value in items]
        super().__init__(items=entries, label=label, **props)
        self.on("click", go if to else on_click)


@dataclass(frozen=True, slots=True)
class NavLink:
    """Link do `NavigationMenu`: `on_click` recebe `value=`; `description` aparece embaixo, no painel."""

    title: str
    on_click: Handler | None = None
    value: Any = UNSET
    description: str | None = None
    icon: str | None = None
    to: str | None = None  # página de App(pages=...); no lugar de on_click/value


@dataclass(frozen=True, slots=True)
class NavGroup:
    """Gatilho do `NavigationMenu` que abre um painel com links."""

    title: str
    links: tuple[NavLink, ...] | list[NavLink] = ()


def _nav_link(link: NavLink) -> dict[str, Any]:
    return {"title": link.title, "description": link.description, "icon": icon_svg(link.icon) if link.icon else None}


class NavigationMenu(Node):
    """Menu de navegação do topo, como o do shadcn: grupos abrem um painel de links, links soltos navegam.

    `NavigationMenu([NavGroup("Começar", [NavLink("Instalação", App.go, "install", "Como instalar")]),
    NavLink("Docs", App.go, "docs")])`. Passar o mouse ou clicar abre; setas andam; Esc fecha.
    """

    kind = "navigation-menu"

    def __init__(self, items: Iterable[NavGroup | NavLink] = (), *, label: str = "Navegação", **props: Any) -> None:
        data: list[dict[str, Any]] = []
        links: list[tuple[str, NavLink]] = []  # (evento, link): ligados depois do super().__init__
        for g, item in enumerate(items):
            if isinstance(item, NavGroup):
                data.append({"title": item.title, "links": [_nav_link(link) for link in item.links]})
                links += [(f"link:{g}:{i}", link) for i, link in enumerate(item.links)]
            elif isinstance(item, NavLink):
                data.append(_nav_link(item))
                links.append((f"link:{g}", item))
            else:
                raise TypeError(f"NavigationMenu aceita NavGroup ou NavLink, veio {type(item).__name__}")
        super().__init__(items=data, label=label, **props)
        for event, link in links:
            self.on(event, *((go, link.to) if link.to is not None else (link.on_click, link.value)))


class AspectRatio(Node):
    """Caixa que mantém a proporção (`16/9` por padrão) enquanto a largura muda."""

    kind = "aspect"

    def __init__(self, *children: Any, ratio: float = 16 / 9, **props: Any) -> None:
        if ratio <= 0:
            raise ValueError("AspectRatio: ratio precisa ser positivo")
        super().__init__(*children, ratio=float(ratio), **props)
