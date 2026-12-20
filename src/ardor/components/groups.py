"""Grupos do shadcn/ui: ButtonGroup, InputGroup, Item (e ItemGroup) e Resizable."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Sequence
from typing import Any, Literal

from ..icons import icon_svg
from ..tree import UNSET, Node, Text, bind
from ._validate import _clean_handler, _clean_number, _clean_text
from .content import Icon
from .form import _debounce
from .markdown import inline_html

type Handler = Callable[..., Any]
type Orientation = Literal["horizontal", "vertical"]
type Align = Literal["start", "end"]

_LENGTH = re.compile(r"^\d+(?:\.\d+)?(?:px|rem|em|ch|vw)$")


def _css_length(value: float | str | None, who: str) -> str | None:
    """Largura em px (número) ou comprimento CSS simples ("40rem"); devolve o texto CSS."""
    if value is None:
        return None
    if isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0:
        return f"{value:g}px"
    if isinstance(value, str) and _LENGTH.match(value):
        return value
    raise ValueError(f"{who}: um número positivo (px) ou um comprimento CSS como '40rem', veio {value!r}")


# ---------------------------------------------------------------- ButtonGroup


class ButtonGroup(Node):
    """Controles colados, com bordas e raios unidos: `Button`, `Input`, `Select` e `Separator`.

    `with ButtonGroup(): yield Button("Sim"); yield Button("Não")`
    """

    kind = "button-group"

    def __init__(
        self, *children: Any, orientation: Orientation = "horizontal", label: str | None = None, **props: Any
    ) -> None:
        if orientation not in ("horizontal", "vertical"):
            raise ValueError(f"ButtonGroup: orientation é 'horizontal' ou 'vertical', veio {orientation!r}")
        super().__init__(*children, orientation=orientation, label=label, **props)


# ---------------------------------------------------------------- InputGroup


class InputGroupAddon(Node):
    """Complemento do `InputGroup`, no início ou no fim do campo (o `InputGroup` monta este nó sozinho)."""

    kind = "input-group-addon"

    def __init__(self, *children: Any, align: Align = "start", **props: Any) -> None:
        super().__init__(*children, align=align, **props)


def _parts(items: Any) -> list[Node]:
    """`str` vira texto discreto; um nó ou uma lista de nós entra como está."""
    parts = [items] if isinstance(items, (str, Node)) else list(items)
    return [Text(p, muted=True, size="sm") if isinstance(p, str) else p for p in parts]


class InputGroup(Node):
    """Campo com complementos dentro da mesma borda; o foco destaca o grupo inteiro.

    `InputGroup(s.url, start="https://", end=Button("Copiar", variant="ghost"))`
    `InputGroup(s.q, icon="search", end=Kbd("/"), placeholder="Buscar")`

    `start`/`end` aceitam texto, um nó (`Icon`, `Button`, `Kbd`, `Spinner`) ou uma lista deles.
    Liga a um `Field` como o `Input` e tem o mesmo `label`, `description`, `error` e `debounce`.
    """

    kind = "input-group"

    def __init__(
        self,
        target: Any = "",
        *,
        start: str | Node | Sequence[str | Node] = (),
        end: str | Node | Sequence[str | Node] = (),
        icon: str | None = None,
        label: str | None = None,
        placeholder: str | None = None,
        description: str | None = None,
        error: str | None = None,
        type: Literal["text", "password", "email", "search", "url", "tel", "number"] = "text",
        on_change: Handler | None = None,
        on_submit: Handler | None = None,
        value: Any = UNSET,
        disabled: bool | None = None,
        debounce: int = 0,
        **props: Any,
    ) -> None:
        current, setter = bind(target, kind="InputGroup")
        lead = ([Icon(icon)] if icon else []) + _parts(start)
        trail = _parts(end)
        super().__init__(
            *([InputGroupAddon(*lead, align="start")] if lead else []),
            *([InputGroupAddon(*trail, align="end")] if trail else []),
            debounce=_debounce(debounce),
            value=str(current),
            label=label,
            placeholder=placeholder,
            description=description,
            description_html=inline_html(description),
            error=error,
            type=type,
            disabled=disabled,
            **props,
        )
        self.on("change", on_change or _clean_handler(_clean_text, setter), value)
        self.on("submit", on_submit, value)


# ---------------------------------------------------------------- Item


class ItemGroup(Node):
    """Lista de `Item`. Um `Separator()` entre eles vira o divisor da lista."""

    kind = "item-group"


class ItemMedia(Node):
    """Mídia do item: `variant="icon"` (quadrado com borda), "image" (miniatura) ou "default" (como vier)."""

    kind = "item-media"

    def __init__(self, *children: Any, variant: Literal["default", "icon", "image"] = "default", **props: Any) -> None:
        super().__init__(*children, variant=variant, **props)


class ItemContent(Node):
    """Coluna de texto do item: `ItemTitle` e `ItemDescription`."""

    kind = "item-content"


class ItemTitle(Node):
    kind = "item-title"

    def __init__(self, text: str = "", **props: Any) -> None:
        super().__init__(text=text, text_html=inline_html(text), **props)


class ItemDescription(Node):
    kind = "item-description"

    def __init__(self, text: str = "", **props: Any) -> None:
        super().__init__(text=text, text_html=inline_html(text), **props)


class ItemActions(Node):
    """Ações do item, alinhadas à direita."""

    kind = "item-actions"


class Item(Node):
    """Linha de lista com mídia, título, descrição e ações. `on_click` a torna clicável (Enter/Espaço também).

    `Item("Ana", description="ana@x.com", icon="user", actions=[Button("Abrir", size="sm")])`
    """

    kind = "item"

    def __init__(
        self,
        *children: Any,
        title: str | None = None,
        description: str | None = None,
        icon: str | None = None,
        media: Node | None = None,
        actions: Iterable[Any] | Node = (),
        variant: Literal["default", "outline", "muted"] = "default",
        size: Literal["default", "sm"] = "default",
        on_click: Handler | None = None,
        value: Any = UNSET,
        **props: Any,
    ) -> None:
        if variant not in ("default", "outline", "muted") or size not in ("default", "sm"):
            raise ValueError(f"Item: variant {variant!r} ou size {size!r} inválido")
        parts: list[Any] = list(children)
        if icon:
            parts.append(ItemMedia(Icon(icon), variant="icon"))
        elif media is not None:
            parts.append(ItemMedia(media))
        if title is not None or description is not None:
            text: list[Node] = [ItemTitle(title)] if title is not None else []
            text += [ItemDescription(description)] if description is not None else []
            parts.append(ItemContent(*text))
        acts = [actions] if isinstance(actions, Node) else list(actions)
        if acts:
            parts.append(ItemActions(*acts))
        super().__init__(*parts, variant=variant, size=size, **props)
        self.on("click", on_click, value)


# ---------------------------------------------------------------- Resizable


class Resizable(Node):
    """Painéis com divisores arrastáveis (setas movem o divisor focado; Shift anda mais; Home/End vão aos limites).

    `Resizable(a, b, c, sizes=[20, 60, 20], minimum=10, with_handle=True)`
    `sizes` são porcentagens (somam 100; padrão: iguais) e aceitam campo: `Resizable(a, b, sizes=Dash.sizes)`.
    `minimum` é a porcentagem mínima de cada painel (um número, ou uma lista com um por painel).
    `on_change` recebe a lista de tamanhos ao soltar o divisor.
    `stack_below=640` (px, ou um comprimento CSS como `"40rem"`) empilha os painéis, sem divisor, quando o
    Resizable fica mais estreito que isso. Só vale na horizontal.
    """

    kind = "resizable"

    def __init__(
        self,
        *children: Any,
        sizes: Any = None,
        minimum: float | Sequence[float] = 10,
        orientation: Orientation = "horizontal",
        with_handle: bool = False,
        on_change: Handler | None = None,
        stack_below: float | str | None = None,
        **props: Any,
    ) -> None:
        if orientation not in ("horizontal", "vertical"):
            raise ValueError(f"Resizable: orientation é 'horizontal' ou 'vertical', veio {orientation!r}")
        current, setter = bind(sizes, kind="Resizable") if sizes is not None else (None, None)
        super().__init__(
            *children,
            sizes=None if current is None else [float(n) for n in current],
            minimum=minimum if isinstance(minimum, (int, float)) else [float(n) for n in minimum],
            orientation=orientation,
            grip=icon_svg("grip-vertical") if with_handle else None,
            stack_below=_css_length(stack_below, "Resizable: stack_below"),
            **props,
        )
        self._check(len(self.children) or None)
        self.on("change", on_change or setter)

    def _check(self, count: int | None) -> None:
        """Valida o que dá para validar já; `count` é None enquanto o bloco `with` ainda está aberto."""
        sizes, minimum = self.props.get("sizes"), self.props["minimum"]
        if count is not None and count < 2:
            raise TypeError(f"Resizable exige ao menos dois painéis, veio {count}")
        if sizes is not None:
            if count is not None and len(sizes) != count:
                raise ValueError(f"Resizable: {len(sizes)} tamanhos para {count} painéis")
            if abs(sum(sizes) - 100) > 0.5:
                raise ValueError(f"Resizable: sizes precisa somar 100, somou {sum(sizes):g}")
            floor = minimum if isinstance(minimum, list) else [minimum] * len(sizes)
            if len(floor) != len(sizes) or any(s < m for s, m in zip(sizes, floor, strict=True)):
                raise ValueError("Resizable: cada tamanho precisa ser >= minimum (e minimum precisa ter um por painel)")

    def __exit__(self, *exc: object) -> None:
        super().__exit__(*exc)
        if not exc[0]:
            self._check(len(self.children))


class SidePanel(Node):
    """Painel lateral com alça de arrasto na borda de dentro: só ele muda de tamanho, a página ao lado não.

    `SidePanel(Text("Menu"), size=Dash.width, minimum=160, maximum=480, side="left")`
    `size` é a largura em px e aceita campo do estado (grava ao soltar a alça); setas movem 8 px (Shift 32);
    Home/End vão ao mínimo e ao máximo. `side` diz de que lado da página o painel fica ("left" ou "right").
    Ponha-o numa `Row` ao lado do conteúdo: `with Row(): yield SidePanel(...); yield Page(...)`.
    """

    kind = "sidepanel"

    def __init__(
        self,
        *children: Any,
        size: Any = 280,
        minimum: float = 160,
        maximum: float = 480,
        side: Literal["left", "right"] = "left",
        on_change: Handler | None = None,
        **props: Any,
    ) -> None:
        if side not in ("left", "right"):
            raise ValueError(f"SidePanel: side é 'left' ou 'right', veio {side!r}")
        if not 0 < minimum <= maximum:
            raise ValueError(f"SidePanel: precisa de 0 < minimum <= maximum, veio {minimum} e {maximum}")
        current, setter = bind(size, kind="SidePanel")
        width = _clean_number(current, minimum=minimum, maximum=maximum)
        super().__init__(*children, size=width, minimum=minimum, maximum=maximum, side=side, **props)
        self.on(
            "change",
            on_change or setter,
            clean=lambda data: _clean_number(data, minimum=minimum, maximum=maximum, integer=True),
        )
