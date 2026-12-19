"""Sobreposição: Dialog, Sheet, Drawer, Popover, menus, Tooltip, HoverCard e CommandPalette.

Dialog, Sheet e CommandPalette usam `<dialog>` nativo (`showModal`) e emitem `"change"` False ao fechar, para
que um campo ligado (`open=Dash.show`) volte a False sozinho. Menus usam o atributo `popover` nativo; o
posicionamento e as setas ficam no JS.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from typing import Any, Literal, Self

from ..effects import go
from ..icons import icon_svg
from ..tree import UNSET, Node, bind, current_builder
from .markdown import inline_html

type Handler = Callable[..., Any]
type Side = Literal["right", "left", "top", "bottom"]


@dataclass(frozen=True, slots=True)
class MenuItem:
    """Item de menu. `on_click` recebe `value=`; `icon` é nome Lucide; `shortcut` só aparece à direita.

    `to="orders"` leva à página de `App(pages=...)`, no lugar de `on_click`.
    """

    text: str
    on_click: Handler | None = None
    value: Any = UNSET
    icon: str | None = None
    shortcut: str | None = None
    destructive: bool = False
    disabled: bool = False
    to: str | None = None


@dataclass(frozen=True, slots=True)
class MenuSeparator:
    """Linha entre itens de menu."""


@dataclass(frozen=True, slots=True)
class MenuLabel:
    """Título de um grupo de itens; na `CommandPalette` some quando a busca esconde o grupo todo."""

    text: str


type MenuEntry = MenuItem | MenuSeparator | MenuLabel


def _menu_data(items: Iterable[MenuEntry]) -> list[dict[str, Any]]:
    data: list[dict[str, Any]] = []
    for index, item in enumerate(items):
        if isinstance(item, MenuSeparator):
            data.append({"i": index, "sep": True})
        elif isinstance(item, MenuLabel):
            data.append({"i": index, "label": item.text})
        elif isinstance(item, MenuItem):
            data.append(
                {
                    "i": index,
                    "text": item.text,
                    "icon": icon_svg(item.icon) if item.icon else None,
                    "shortcut": item.shortcut,
                    "destructive": bool(item.destructive),
                    "disabled": bool(item.disabled),
                }
            )
        else:
            raise TypeError(f"item de menu inválido: {type(item).__name__}")
    return data


def _bind_items(node: Node, items: Iterable[MenuEntry], prefix: str = "item") -> None:
    """Cada item com handler vira um evento `item:<índice>`, levando o `value=` do item."""
    for index, item in enumerate(items):
        if isinstance(item, MenuItem) and item.to is not None:
            node.on(f"{prefix}:{index}", go, item.to)
        elif isinstance(item, MenuItem) and item.on_click is not None:
            node.on(f"{prefix}:{index}", item.on_click, item.value)


@dataclass(frozen=True, slots=True)
class MenubarMenu:
    """Um menu da `Menubar`: o rótulo na barra e os itens (os mesmos do `DropdownMenu`)."""

    label: str
    items: Sequence[MenuEntry] = ()


class Menubar(Node):
    """Barra de menus dentro da janela, como a do shadcn: clique abre, passar o mouse troca de menu,
    setas andam entre menus e itens, Esc fecha e devolve o foco.

    `Menubar(MenubarMenu("Arquivo", [MenuItem("Abrir", App.open, shortcut="Ctrl+O")]), MenubarMenu("Editar", [...]))`
    """

    kind = "menubar"

    def __init__(self, *menus: MenubarMenu, label: str = "Menu", **props: Any) -> None:
        data = []
        for m, menu in enumerate(menus):
            if not isinstance(menu, MenubarMenu):
                raise TypeError(f"Menubar aceita MenubarMenu, veio {type(menu).__name__}")
            # o índice do item leva o do menu ("1:3"): o JS emite `item:1:3` sem saber de barras
            items = [{**d, "i": f"{m}:{d['i']}"} for d in _menu_data(menu.items)]
            data.append({"label": menu.label, "items": items})
        super().__init__(menus=data, label=label, **props)
        for m, menu in enumerate(menus):
            _bind_items(self, menu.items, prefix=f"item:{m}")


class _Modal(Node):
    """Base de Dialog/Sheet: liga `open` ao estado e emite `change` False quando o usuário fecha."""

    def __init__(
        self,
        *children: Any,
        open: Any = False,
        title: str | None = None,
        description: str | None = None,
        on_change: Handler | None = None,
        **props: Any,
    ) -> None:
        current, setter = bind(open, kind=type(self).__name__)
        super().__init__(
            *children,
            open=bool(current),
            title=title,
            description=description,
            title_html=inline_html(title),
            description_html=inline_html(description),
            **props,
        )
        self.on("change", on_change or setter)


class Dialog(_Modal):
    """Janela modal. Fechar por Esc, clique no fundo ou botão emite `"change"` False.

    `Dialog(Text("..."), open=Dash.show, title="Configurações", description="...")`
    """

    kind = "dialog"


class Sheet(_Modal):
    """Painel que desliza de uma borda (`side`: right/left/top/bottom). Fecha como o Dialog."""

    kind = "sheet"

    def __init__(
        self,
        *children: Any,
        open: Any = False,
        title: str | None = None,
        description: str | None = None,
        side: Side = "right",
        on_change: Handler | None = None,
        **props: Any,
    ) -> None:
        if side not in ("right", "left", "top", "bottom"):
            raise ValueError(f"Sheet: side inválido: {side!r}")
        super().__init__(
            *children,
            open=open,
            title=title,
            description=description,
            on_change=on_change,
            side=side,
            **props,
        )


class Drawer(_Modal):
    """Gaveta que sobe da borda de baixo, com a alça do shadcn (vaul). Fecha como o Dialog.

    `Drawer(Text("..."), open=Dash.drawer, title="Filtros")`
    """

    kind = "drawer"


_SIDES = ("top", "bottom", "left", "right")
_ALIGNS = ("start", "center", "end")


def _placement(side: str, align: str) -> None:
    if side not in _SIDES:
        raise ValueError(f"side deve ser um de {_SIDES}, veio {side!r}")
    if align not in _ALIGNS:
        raise ValueError(f"align deve ser um de {_ALIGNS}, veio {align!r}")


class Popover(Node):
    """Caixa presa ao gatilho (`trigger_text` e/ou `trigger_icon`); os filhos são o conteúdo.

    `variant`/`size` são os do `Button` do gatilho (`variant="ghost", size="sm"` para o cabeçalho). Com `open=`
    (campo ou bool + `on_change=`) a app abre e fecha o painel: `Popover(..., open=Dash.temas)`.
    `side` (`bottom`, `top`, `left`, `right`) e `align` (`start`, `center`, `end`) dizem onde o painel aparece;
    sem espaço no lado pedido, ele vira para o oposto.
    """

    kind = "popover"

    def __init__(
        self,
        *children: Any,
        trigger_text: str | None = None,
        trigger_icon: str | None = None,
        variant: str = "outline",
        size: str = "md",
        open: Any = None,
        on_change: Handler | None = None,
        side: str = "bottom",
        align: str = "start",
        **props: Any,
    ) -> None:
        if not trigger_text and not trigger_icon:
            raise ValueError("Popover precisa de trigger_text ou trigger_icon")
        _placement(side, align)
        current, setter = bind(open, kind="Popover")
        super().__init__(
            *children,
            trigger_text=trigger_text,
            trigger_icon=icon_svg(trigger_icon) if trigger_icon else None,
            variant=variant,
            size=size,
            open=None if current is None else bool(current),
            side=side,
            align=align,
            **props,
        )
        if current is not None:
            self.on("change", on_change or setter)


class DropdownMenu(Node):
    """Botão gatilho que abre um menu (`role=menu`): itens, atalhos, setas e Esc devolve o foco.

    `side` e `align` posicionam o menu como no `Popover` (`align="end"` para um menu no canto direito).
    """

    kind = "dropdown-menu"

    def __init__(
        self,
        trigger: str = "",
        *,
        items: Iterable[MenuEntry] = (),
        trigger_icon: str | None = None,
        side: str = "bottom",
        align: str = "start",
        **props: Any,
    ) -> None:
        _placement(side, align)
        entries = tuple(items)
        super().__init__(
            side=side,
            align=align,
            trigger=trigger,
            items=_menu_data(entries),
            trigger_icon=icon_svg(trigger_icon) if trigger_icon else None,
            **props,
        )
        _bind_items(self, entries)


class ContextMenu(Node):
    """Menu aberto com o botão direito sobre os filhos; os itens são os mesmos do `DropdownMenu`."""

    kind = "context-menu"

    def __init__(
        self,
        *children: Any,
        items: Iterable[MenuEntry] = (),
        **props: Any,
    ) -> None:
        entries = tuple(items)
        super().__init__(*children, items=_menu_data(entries), **props)
        _bind_items(self, entries)


class CommandPalette(Node):
    """Busca global: abre sozinha com `Ctrl+K`/`⌘K`; o JS filtra os itens; setas escolhem, Enter dispara, Esc fecha.

    `CommandPalette(open=Dash.palette, items=[MenuItem("Abrir", Dash.open)])`
    """

    kind = "command-palette"

    def __init__(
        self,
        *,
        open: Any = False,
        items: Iterable[MenuEntry] = (),
        placeholder: str | None = None,
        on_change: Handler | None = None,
        **props: Any,
    ) -> None:
        entries = tuple(items)
        current, setter = bind(open, kind="CommandPalette")
        super().__init__(
            open=bool(current),
            items=_menu_data(entries),
            placeholder=placeholder,
            search_icon=icon_svg("search"),
            **props,
        )
        self.on("change", on_change or setter)
        _bind_items(self, entries)


class Tooltip(Node):
    """Dica ao passar o mouse ou focar o filho: `Tooltip(Button("Salvar"), "Salvar (Ctrl+S)")`.

    `side` diz de que lado ela aparece: `top` (padrão), `bottom`, `left` ou `right`.
    """

    kind = "tooltip"

    def __init__(self, child: Any = None, text: str = "", *, side: str = "top", **props: Any) -> None:
        if side not in _SIDES:
            raise ValueError(f"side deve ser um de {_SIDES}, veio {side!r}")
        super().__init__(child, text=text, side=side, **props)


class _HoverCardContent(Node):
    kind = "hovercard-content"


class HoverCard(Node):
    """Cartão que aparece ao passar o mouse (ou focar) o gatilho; some ao sair. Só no JS, sem ida ao Python.

    `HoverCard(Button("@ardor", variant="link"), Text("Lib de UI em Python"))`, ou o conteúdo pelo bloco:
    `with HoverCard(Button("@ardor")): yield Text(...)`. Atrasos em segundos.
    """

    kind = "hovercard"

    def __init__(
        self, trigger: Any, *content: Any, open_delay: float = 0.7, close_delay: float = 0.3, **props: Any
    ) -> None:
        if trigger is None:
            raise ValueError("HoverCard precisa de um gatilho")
        self._content = _HoverCardContent(*content)
        super().__init__(trigger, self._content, open_delay=float(open_delay), close_delay=float(close_delay), **props)

    def __enter__(self) -> Self:
        # o bloco `with` enche o cartão, não o HoverCard (que já tem o gatilho)
        if self._content.children:
            raise TypeError("HoverCard: passe o conteúdo como argumentos ou pelo bloco `with`, não os dois")
        builder = current_builder()
        builder.add(self)
        builder.stack.append(self._content)
        self._entered = True
        return self
