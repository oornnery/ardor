"""Sobreposição: Dialog, Sheet, Drawer, Popover, menus, Tooltip, HoverCard e CommandPalette.

Dialog, Sheet e CommandPalette usam `<dialog>` nativo (`showModal`) e emitem `"change"` False ao fechar, para
que um campo ligado (`open=Dash.show`) volte a False sozinho. Menus usam o atributo `popover` nativo; o
posicionamento e as setas ficam no JS.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from typing import Any, Literal, Self

from ..effects import go
from ..icons import icon_svg
from ..tree import UNSET, Node, bind, current_builder
from ._validate import _clean_bool, _clean_text, _same
from .markdown import inline_html

type Handler = Callable[..., Any]
type Side = Literal["right", "left", "top", "bottom"]
type Size = Literal["sm", "md", "lg", "xl", "full"]

_MODAL_SIZES = ("sm", "md", "lg", "xl", "full")


PALETTE_QUERY_MAX = 200  # caracteres do texto da paleta que chegam ao Python (o JS corta no mesmo valor)
_ITEM_KEY = re.compile(r"[A-Za-z_][\w-]*")


@dataclass(frozen=True, slots=True)
class MenuItem:
    """Item de menu. `on_click` recebe `value=`; `icon` é nome Lucide; `shortcut` só aparece à direita.

    `to="orders"` leva à página de `App(pages=...)`, no lugar de `on_click`. `key="salvar"` dá ao item um nome
    estável: o evento dele é `item:salvar` (no `Tester`: `t.send("menu", "item:salvar")`), não o índice.
    """

    text: str
    on_click: Handler | None = None
    value: Any = UNSET
    icon: str | None = None
    shortcut: str | None = None
    destructive: bool = False
    disabled: bool = False
    to: str | None = None
    key: str | None = None

    def __post_init__(self) -> None:
        if self.key is not None and not _ITEM_KEY.fullmatch(self.key):
            raise ValueError(
                f"MenuItem key= deve ser um nome (letras, dígitos, _ e -, sem começar por dígito): {self.key!r}"
            )


@dataclass(frozen=True, slots=True)
class MenuSeparator:
    """Linha entre itens de menu."""


@dataclass(frozen=True, slots=True)
class MenuLabel:
    """Título de um grupo de itens; na `CommandPalette` some quando a busca esconde o grupo todo."""

    text: str


@dataclass(frozen=True, slots=True)
class MenuSub:
    """Item que abre outro menu ao lado: `MenuSub("Compartilhar", [MenuItem("E-mail", ...)], icon="share-2")`.

    Seta para a direita (ou passar o mouse) abre; seta para a esquerda ou Esc fecha só o submenu.
    """

    text: str
    items: Sequence[MenuEntry] = ()
    icon: str | None = None
    disabled: bool = False


@dataclass(frozen=True, slots=True)
class MenuCheck:
    """Item de marcar, com ✓ à esquerda: `MenuCheck("Mostrar grade", Dash.grid)`. Clicar não fecha o menu.

    `checked` é um campo bool do estado (grava sozinho) ou um bool com `on_change=`, que recebe o novo valor.
    """

    text: str
    checked: Any = False
    on_change: Handler | None = None
    icon: str | None = None
    disabled: bool = False


@dataclass(frozen=True, slots=True)
class MenuRadio:
    """Grupo de escolha única, com ponto no escolhido: `MenuRadio(Dash.view, [("list", "Lista"), ("grid", "Grade")])`.

    `value` é o campo (ou valor) atual; `on_change` recebe o valor da opção. Clicar não fecha o menu.
    """

    value: Any
    options: Sequence[tuple[Any, str]]
    on_change: Handler | None = None


type MenuEntry = MenuItem | MenuSeparator | MenuLabel | MenuSub | MenuCheck | MenuRadio


def _icon(name: str | None) -> str | None:
    return icon_svg(name) if name else None


def _entry_data(item: MenuEntry, tag: Any) -> list[dict[str, Any]]:
    """O dado de um item para o JS; `tag` é o índice (ou caminho `"2:1"`) que volta no evento `item:<tag>`."""
    match item:
        case MenuSeparator():
            return [{"i": tag, "sep": True}]
        case MenuLabel():
            return [{"i": tag, "label": item.text}]
        case MenuItem():
            return [
                {
                    "i": tag,
                    "text": item.text,
                    "icon": _icon(item.icon),
                    "shortcut": item.shortcut,
                    "destructive": bool(item.destructive),
                    "disabled": bool(item.disabled),
                }
            ]
        case MenuSub():
            sub = _menu_data(item.items, f"{tag}:")
            return [
                {"i": tag, "text": item.text, "icon": _icon(item.icon), "disabled": bool(item.disabled), "sub": sub}
            ]
        case MenuCheck():
            current, _ = bind(item.checked, kind="MenuCheck")
            return [
                {
                    "i": tag,
                    "text": item.text,
                    "icon": _icon(item.icon),
                    "mode": "check",
                    "checked": bool(current),
                    "disabled": bool(item.disabled),
                }
            ]
        case MenuRadio():
            current, _ = bind(item.value, kind="MenuRadio")
            return [
                {"i": f"{tag}:{k}", "text": str(label), "mode": "radio", "checked": _same(current, value)}
                for k, (value, label) in enumerate(item.options)
            ]
    raise TypeError(f"item de menu inválido: {type(item).__name__}")


def _clean_query(data: Any) -> str:
    text = _clean_text(data)
    if len(text) > PALETTE_QUERY_MAX:
        raise ValueError(f"texto longo demais (máximo {PALETTE_QUERY_MAX})")
    return text


def _tag(item: MenuEntry, index: int) -> int | str:
    """O nome do item no evento `item:<tag>`: a `key=` do `MenuItem`, ou o índice."""
    return item.key if isinstance(item, MenuItem) and item.key else index


def _menu_data(items: Iterable[MenuEntry], parent: str = "") -> list[dict[str, Any]]:
    entries = tuple(items)
    keys = [item.key for item in entries if isinstance(item, MenuItem) and item.key]
    if len(keys) != len(set(keys)):
        raise ValueError(f"MenuItem key= repetida no mesmo menu: {sorted(k for k in keys if keys.count(k) > 1)[0]!r}")
    data: list[dict[str, Any]] = []
    for index, item in enumerate(entries):
        tag = _tag(item, index)
        data.extend(_entry_data(item, f"{parent}{tag}" if parent else tag))
    return data


def _bind_items(node: Node, items: Iterable[MenuEntry], prefix: str = "item") -> None:
    """Cada item com handler vira um evento `item:<índice>`, levando o `value=` do item."""
    for index, item in enumerate(items):
        name = f"{prefix}:{_tag(item, index)}"
        match item:
            case MenuItem(to=str() as page):
                node.on(name, go, page)
            case MenuItem(on_click=on_click) if on_click is not None:
                node.on(name, on_click, item.value)
            case MenuSub():
                _bind_items(node, item.items, name)
            case MenuCheck():
                _, setter = bind(item.checked, kind="MenuCheck")
                node.on(name, item.on_change or setter, clean=_clean_bool)
            case MenuRadio():
                _, setter = bind(item.value, kind="MenuRadio")
                for k, (value, _label) in enumerate(item.options):
                    node.on(f"{name}:{k}", item.on_change or setter, value)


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
            data.append({"label": menu.label, "items": _menu_data(menu.items, f"{m}:")})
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


class _Panel(_Modal):
    """Base de Dialog/Sheet: acrescenta `size` e `dismissable`."""

    def __init__(self, *children: Any, size: str = "md", dismissable: bool = True, **props: Any) -> None:
        if size not in _MODAL_SIZES:
            raise ValueError(f"size deve ser um de {_MODAL_SIZES}, veio {size!r}")
        super().__init__(*children, size=size, dismissable=bool(dismissable), **props)


class Dialog(_Panel):
    """Janela modal. Fechar por Esc, clique no fundo ou botão emite `"change"` False.

    `size` (`sm`, `md`, `lg`, `xl`, `full`) é a largura; com `dismissable=False` o fundo e o Esc não fecham:
    só os botões (o X do cabeçalho e os seus).

    `Dialog(Text("..."), open=Dash.show, title="Configurações", description="...")`
    """

    kind = "dialog"


class Sheet(_Panel):
    """Painel que desliza de uma borda (`side`: right/left/top/bottom). Fecha como o Dialog.

    `size` (`sm`, `md`, `lg`, `xl`, `full`) é a largura (a altura em `top`/`bottom`); `dismissable=False`
    como no `Dialog`.
    """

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


class Drawer(_Panel):
    """Gaveta que sobe da borda de baixo, com a alça do shadcn (vaul). Fecha como o Dialog.

    `size` (`sm`, `md`, `lg`, `xl`, `full`) é a altura máxima; com `dismissable=False` o fundo, o Esc e o
    arrasto não fecham. `content` é a largura da coluna do conteúdo, centrada na gaveta: `sm`, `md` (padrão),
    `lg`, `xl` ou `full` (a gaveta inteira).

    `Drawer(Text("..."), open=Dash.drawer, title="Filtros")`
    """

    kind = "drawer"

    def __init__(self, *children: Any, content: str = "md", **props: Any) -> None:
        if content not in _MODAL_SIZES:
            raise ValueError(f"content deve ser um de {_MODAL_SIZES}, veio {content!r}")
        super().__init__(*children, content=content if content != "md" else None, **props)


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

    `on_query(state, texto)` recebe o que foi digitado (depois de uma pausa; `""` ao fechar). `on_submit(state, texto)`
    acrescenta uma linha que usa o texto, quando nenhum item casa; Enter a escolhe. `submit_label` é o rótulo dela,
    com `{query}` no lugar do texto: `submit_label="Ligar para {query}"`.
    """

    kind = "command-palette"

    def __init__(
        self,
        *,
        open: Any = False,
        items: Iterable[MenuEntry] = (),
        placeholder: str | None = None,
        on_change: Handler | None = None,
        on_query: Handler | None = None,
        on_submit: Handler | None = None,
        submit_label: str = "Usar «{query}»",
        **props: Any,
    ) -> None:
        entries = tuple(items)
        if any(isinstance(e, (MenuSub, MenuCheck, MenuRadio)) for e in entries):
            raise TypeError("CommandPalette não aceita MenuSub, MenuCheck nem MenuRadio")
        if "{query}" not in submit_label:
            raise ValueError(f"submit_label precisa de {{query}}, veio {submit_label!r}")
        current, setter = bind(open, kind="CommandPalette")
        super().__init__(
            open=bool(current),
            items=_menu_data(entries),
            placeholder=placeholder,
            search_icon=icon_svg("search"),
            submit_label=submit_label if on_submit is not None else None,
            **props,
        )
        self.on("change", on_change or setter)
        self.on("query", on_query, clean=_clean_query)
        self.on("submit", on_submit, clean=_clean_query)
        _bind_items(self, entries)


class Tooltip(Node):
    """Dica ao passar o mouse ou focar o filho: `Tooltip(Button("Salvar"), "Salvar (Ctrl+S)")`.

    `side` diz de que lado ela aparece: `top` (padrão), `bottom`, `left` ou `right`; sem espaço, vira para o
    oposto. `align` (`start`, `center`, `end`) a alinha ao longo do filho. Abre depois de `delay` segundos
    (foco pelo teclado abre na hora); Esc fecha.
    """

    kind = "tooltip"

    def __init__(
        self,
        child: Any = None,
        text: str = "",
        *,
        side: str = "top",
        align: str = "center",
        delay: float = 0.3,
        **props: Any,
    ) -> None:
        _placement(side, align)
        if delay < 0:
            raise ValueError(f"delay não pode ser negativo, veio {delay!r}")
        super().__init__(child, text=text, side=side, align=align, delay=float(delay), **props)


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
