"""Sobreposição: Dialog, Sheet, Popover, menus, Tooltip e CommandPalette.

Dialog, Sheet e CommandPalette usam `<dialog>` nativo (`showModal`) e emitem `"change"` False ao fechar, para
que um campo ligado (`open=Dash.show`) volte a False sozinho. Menus usam o atributo `popover` nativo; o
posicionamento e as setas ficam no JS.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any, Literal

from ..icons import icon_svg
from ..tree import UNSET, Node, bind

type Handler = Callable[..., Any]
type Side = Literal["right", "left", "top", "bottom"]


@dataclass(frozen=True, slots=True)
class MenuItem:
    """Item de menu. `on_click` recebe `value=`; `icon` é nome Lucide; `shortcut` só aparece à direita."""

    text: str
    on_click: Handler | None = None
    value: Any = UNSET
    icon: str | None = None
    shortcut: str | None = None
    destructive: bool = False
    disabled: bool = False


@dataclass(frozen=True, slots=True)
class MenuSeparator:
    """Linha entre itens de menu."""


def _menu_data(items: Iterable[MenuItem | MenuSeparator]) -> list[dict[str, Any]]:
    data: list[dict[str, Any]] = []
    for index, item in enumerate(items):
        if isinstance(item, MenuSeparator):
            data.append({"i": index, "sep": True})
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


def _bind_items(node: Node, items: Iterable[MenuItem | MenuSeparator]) -> None:
    """Cada item com handler vira um evento `item:<índice>`, levando o `value=` do item."""
    for index, item in enumerate(items):
        if isinstance(item, MenuItem) and item.on_click is not None:
            node.on(f"item:{index}", item.on_click, item.value)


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
        super().__init__(*children, open=bool(current), title=title, description=description, **props)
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


class Popover(Node):
    """Caixa presa ao gatilho (`trigger_text` e/ou `trigger_icon`); os filhos são o conteúdo."""

    kind = "popover"

    def __init__(
        self,
        *children: Any,
        trigger_text: str | None = None,
        trigger_icon: str | None = None,
        **props: Any,
    ) -> None:
        if not trigger_text and not trigger_icon:
            raise ValueError("Popover precisa de trigger_text ou trigger_icon")
        super().__init__(
            *children,
            trigger_text=trigger_text,
            trigger_icon=icon_svg(trigger_icon) if trigger_icon else None,
            **props,
        )


class DropdownMenu(Node):
    """Botão gatilho que abre um menu (`role=menu`): itens, atalhos, setas e Esc devolve o foco."""

    kind = "dropdown-menu"

    def __init__(
        self,
        trigger: str = "",
        *,
        items: Iterable[MenuItem | MenuSeparator] = (),
        trigger_icon: str | None = None,
        **props: Any,
    ) -> None:
        entries = tuple(items)
        super().__init__(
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
        items: Iterable[MenuItem | MenuSeparator] = (),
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
        items: Iterable[MenuItem | MenuSeparator] = (),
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
    """Dica ao passar o mouse ou focar o filho: `Tooltip(Button("Salvar"), "Salvar (Ctrl+S)")`."""

    kind = "tooltip"

    def __init__(self, child: Any = None, text: str = "", **props: Any) -> None:
        super().__init__(child, text=text, **props)
