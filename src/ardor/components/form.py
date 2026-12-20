"""Entrada: botões, campos de texto, números, caixas de marcar, sliders e formulário (escolhas em pickers.py).

Controles com valor aceitam três formas (ver `bind` em tree.py):
- um campo da classe (`Slider(Dash.volume)`): lê e grava sozinho;
- um `Field` do estado (`Input(s.name)`): acha pela identidade, lê e grava sozinho;
- um valor simples + `on_change=` (`Switch(True, on_change=Dash.set_dark)`).
`on_change=` também funciona junto com a ligação automática: aí quem grava é o handler. O dado que chega
do JS é validado antes de gravar no rascunho do estado.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Any, Literal

from ..effects import go
from ..icons import icon_svg
from ..tree import UNSET, Node, bind
from ._validate import (
    _choice_cleaner,
    _clean_bool,
    _clean_choice,
    _clean_handler,
    _clean_number,
    _clean_slider,
    _clean_text,
    _options,
    _values,
)
from .markdown import inline_html

type Handler = Callable[..., Any]
type ButtonVariant = Literal["default", "primary", "secondary", "outline", "ghost", "destructive", "link"]
type Size = Literal["sm", "md", "lg"]

# ---------------------------------------------------------------- botões e campos simples


_MASKS = {
    "cpf": "000.000.000-00",
    "cnpj": "00.000.000/0000-00",
    "phone": ("(00) 0000-0000", "(00) 00000-0000"),
    "cpf_cnpj": ("000.000.000-00", "00.000.000/0000-00"),
    "cep": "00000-000",
    "date": "00/00/0000",
}
_MASK_TESTS: dict[str, Callable[[str], bool]] = {
    "0": lambda c: "0" <= c <= "9",
    "A": str.isalpha,
    "*": lambda c: True,
}


def unmask(text: str) -> str:
    """Tira a pontuação do texto de um `Input(mask=...)`: `"123.456.789-00"` vira `"12345678900"`."""
    return "".join(c for c in text if c.isalnum())


def _mask_fits(text: str, mask: str) -> bool:
    """O texto (pode estar incompleto) cabe na máscara, caractere a caractere."""
    return len(text) <= len(mask) and all(
        _MASK_TESTS[m](c) if m in _MASK_TESTS else c == m for c, m in zip(text, mask, strict=False)
    )


def _mask_cleaner(masks: tuple[str, ...]) -> Callable[[Any], str]:
    """Limpador do texto de um campo com máscara: o texto precisa caber em alguma das alternativas."""

    def clean(data: Any) -> str:
        text = _clean_text(data)
        if not any(_mask_fits(text, m) for m in masks):
            raise ValueError(f"texto fora da máscara {masks[0] if len(masks) == 1 else masks!r}")
        return text

    return clean


def _mask_fit(text: str, masks: tuple[str, ...]) -> str:
    """Põe na máscara um texto guardado sem ela (`"12345678900"` com a de CPF vira `"123.456.789-00"`).
    Com alternativas vale a primeira que tem lugar para todos os caracteres."""
    chars = [c for c in text if c.isalnum()]
    mask = next((m for m in masks if sum(t in _MASK_TESTS for t in m) >= len(chars)), masks[-1])
    it = iter(chars)
    out, end = [], 0
    for m in mask:
        if m not in _MASK_TESTS:
            out.append(m)
        elif (c := next((c for c in it if _MASK_TESTS[m](c)), None)) is None:
            break
        else:
            out.append(c)
            end = len(out)
    return "".join(out[:end])


def _debounce(ms: int) -> int | None:
    """Milissegundos de espera ao digitar; 0 (nada a mandar ao JS) = a cada tecla."""
    if ms < 0:
        raise ValueError(f"debounce deve ser >= 0 (milissegundos), recebi {ms}")
    return int(ms) or None


class Button(Node):
    """Botão com as variantes do shadcn. `value=` é o que o handler recebe (ações por item, sem lambda).
    `to="orders"` navega para uma página de `App(pages=...)`; `to=-1` volta."""

    kind = "button"

    def __init__(
        self,
        text: str = "",
        *,
        on_click: Handler | None = None,
        value: Any = UNSET,
        variant: ButtonVariant = "default",
        size: Size = "md",
        icon: str | None = None,
        icon_right: str | None = None,
        disabled: bool | None = None,
        loading: bool | None = None,
        submit: bool | None = None,
        to: str | int | None = None,
        **props: Any,
    ) -> None:
        if to is not None:
            on_click, value = go, to
        super().__init__(
            text=text,
            variant=variant,
            size=size,
            icon=icon_svg(icon) if icon else None,
            icon_right=icon_svg(icon_right) if icon_right else None,
            disabled=disabled,
            loading=loading,
            submit=submit,
            **props,
        )
        self.on("click", on_click, value)


class Input(Node):
    """Campo de texto. `Input(s.name)` liga ao `Field`; `on_submit` roda com Enter.

    `debounce=300` espera 300 ms sem digitar antes de mandar o texto (Enter e perder o foco mandam já).
    `type="password"` ganha um olho que mostra/oculta o texto; `clearable=True` põe um × que limpa o campo
    (e manda o vazio); `icon_right=` é o ícone à direita; `readonly=True` deixa copiar mas não editar;
    `max_length=` limita os caracteres; `autocomplete=` é a dica do navegador (`"email"`, `"off"`...).

    `mask=` formata ao digitar: `0` é dígito, `A` letra, `*` qualquer caractere e o resto é literal
    (`mask="000.000.000-00"`); atalhos `"cpf"`, `"cnpj"`, `"phone"` (fixo ou celular), `"cpf_cnpj"`, `"cep"` e
    `"date"`. `mask` também pode ser uma tupla de máscaras da menor para a maior
    (`("(00) 0000-0000", "(00) 00000-0000")`): vale a primeira em que o texto cabe e o campo se rearruma ao
    digitar. O estado recebe o texto já mascarado (`unmask(texto)` tira a pontuação); texto guardado sem
    pontuação é posto na máscara ao mostrar."""

    kind = "input"

    def __init__(
        self,
        target: Any = "",
        *,
        label: str | None = None,
        placeholder: str | None = None,
        description: str | None = None,
        error: str | None = None,
        type: Literal["text", "password", "email", "search", "url", "tel", "number"] = "text",
        on_change: Handler | None = None,
        on_submit: Handler | None = None,
        value: Any = UNSET,
        disabled: bool | None = None,
        icon: str | None = None,
        icon_right: str | None = None,
        clearable: bool = False,
        readonly: bool = False,
        max_length: int | None = None,
        autocomplete: str | None = None,
        debounce: int = 0,
        mask: str | tuple[str, ...] | None = None,
        **props: Any,
    ) -> None:
        if max_length is not None and max_length < 1:
            raise ValueError(f"max_length deve ser >= 1, recebi {max_length}")
        masks = _MASKS.get(mask, mask) if isinstance(mask, str) else mask
        masks = (masks,) if isinstance(masks, str) else tuple(masks or ())
        current, setter = bind(target, kind="Input")
        clean = _mask_cleaner(masks) if masks else _clean_text
        shown = _mask_fit(str(current), masks) if masks else str(current)
        super().__init__(
            debounce=_debounce(debounce),
            value=shown,
            label=label,
            placeholder=placeholder,
            description=description,
            description_html=inline_html(description),
            error=error,
            type=type,
            disabled=disabled,
            icon=icon_svg(icon) if icon else None,
            icon_right=icon_svg(icon_right) if icon_right else None,
            clearable=True if clearable else None,
            readonly=True if readonly else None,
            max_length=max_length,
            autocomplete=autocomplete,
            mask=(masks[0] if len(masks) == 1 else list(masks)) if masks else None,
            **props,
        )
        self.on("change", on_change or _clean_handler(clean, setter), value)
        self.on("submit", on_submit, value)


class TextArea(Node):
    """Várias linhas, como o `Input` (também `debounce=`). `auto_grow=True` cresce com o texto.

    `TextArea(s.notes, rows=4)`."""

    kind = "textarea"

    def __init__(
        self,
        target: Any = "",
        *,
        label: str | None = None,
        placeholder: str | None = None,
        description: str | None = None,
        error: str | None = None,
        rows: int = 3,
        auto_grow: bool = False,
        on_change: Handler | None = None,
        value: Any = UNSET,
        disabled: bool | None = None,
        debounce: int = 0,
        **props: Any,
    ) -> None:
        current, setter = bind(target, kind="TextArea")
        super().__init__(
            debounce=_debounce(debounce),
            value=str(current),
            label=label,
            placeholder=placeholder,
            description=description,
            description_html=inline_html(description),
            error=error,
            rows=max(1, int(rows)),
            auto_grow=auto_grow,
            disabled=disabled,
            **props,
        )
        self.on("change", on_change or _clean_handler(_clean_text, setter), value)


class Number(Node):
    """Número com mínimo, máximo e passo. `step` inteiro produz `int`; fracionário produz `float`."""

    kind = "number"

    def __init__(
        self,
        target: Any = 0,
        *,
        min: float | None = None,
        max: float | None = None,
        step: int | float = 1,
        label: str | None = None,
        placeholder: str | None = None,
        description: str | None = None,
        error: str | None = None,
        on_change: Handler | None = None,
        value: Any = UNSET,
        disabled: bool | None = None,
        **props: Any,
    ) -> None:
        if step <= 0:
            raise ValueError("step precisa ser positivo")
        if min is not None and max is not None and min > max:
            raise ValueError("min não pode ser maior que max")
        integer = (
            isinstance(step, int) and (min is None or isinstance(min, int)) and (max is None or isinstance(max, int))
        )
        current, setter = bind(target, kind="Number")
        if current is None:
            current = min if min is not None else 0

        def clean(data: Any) -> Any:
            return _clean_number(data, minimum=min, maximum=max, integer=integer)

        super().__init__(
            value=current,
            min=min,
            max=max,
            step=step,
            label=label,
            placeholder=placeholder,
            description=description,
            description_html=inline_html(description),
            error=error,
            disabled=disabled,
            **props,
        )
        self.on("change", on_change or _clean_handler(clean, setter), value)


class Switch(Node):
    """Liga/desliga. `Switch(Dash.dark, "Escuro")` grava sozinho; ou valor + `on_change(state, novo)`.

    Sem texto visível (listas estreitas): `Switch(Dash.dark, aria_label="Escuro")` dá o nome ao leitor de tela.
    """

    kind = "switch"

    def __init__(
        self,
        target: Any = False,
        label: str | None = None,
        *,
        on_change: Handler | None = None,
        value: Any = UNSET,
        description: str | None = None,
        disabled: bool | None = None,
        aria_label: str | None = None,
        **props: Any,
    ) -> None:
        if aria_label is not None and not (isinstance(aria_label, str) and aria_label.strip()):
            raise ValueError("Switch: aria_label é um texto não vazio")
        current, setter = bind(target, kind="Switch")
        super().__init__(
            checked=bool(current),
            label=label,
            aria_label=aria_label,
            description=description,
            description_html=inline_html(description),
            disabled=disabled,
            **props,
        )
        self.on("change", on_change or _clean_handler(_clean_bool, setter), value)


class Checkbox(Node):
    """Caixa de marcar nativa, com rótulo e estado misto (`indeterminate`)."""

    kind = "checkbox"

    def __init__(
        self,
        target: Any = False,
        label: str | None = None,
        *,
        indeterminate: bool = False,
        on_change: Handler | None = None,
        value: Any = UNSET,
        description: str | None = None,
        disabled: bool | None = None,
        **props: Any,
    ) -> None:
        current, setter = bind(target, kind="Checkbox")
        indeterminate_prop = True if indeterminate else None
        super().__init__(
            checked=bool(current),
            label=label,
            indeterminate=indeterminate_prop,
            description=description,
            description_html=inline_html(description),
            disabled=disabled,
            **props,
        )
        self.on("change", on_change or _clean_handler(_clean_bool, setter), value)


# ---------------------------------------------------------------- escolha de opções


class RadioGroup(Node):
    """Uma opção entre poucas, com setas do teclado. `RadioGroup(Dash.size, options=[("s", "P"), ...])`.

    A opção aceita uma descrição como terceiro item: `("pro", "Pro", "Para times pequenos")`.
    `orientation="horizontal"` põe as opções lado a lado."""

    kind = "radiogroup"

    def __init__(
        self,
        target: Any = None,
        options: Iterable[Iterable[Any]] = (),
        *,
        label: str | None = None,
        description: str | None = None,
        on_change: Handler | None = None,
        value: Any = UNSET,
        orientation: Literal["vertical", "horizontal"] = "vertical",
        disabled: bool | None = None,
        **props: Any,
    ) -> None:
        if orientation not in ("vertical", "horizontal"):
            raise ValueError(f"RadioGroup: orientation é 'vertical' ou 'horizontal', veio {orientation!r}")
        rows = [list(option) for option in options]
        opts = _options([row[:2] for row in rows])
        for opt, row in zip(opts, rows, strict=True):
            if len(row) > 2 and row[2]:
                opt["description"] = str(row[2])
        choices = _values(opts)
        current, setter = bind(target, kind="RadioGroup")
        clean = _choice_cleaner(choices)
        super().__init__(
            value=current,
            options=opts,
            label=label,
            description=description,
            description_html=inline_html(description),
            orientation=None if orientation == "vertical" else orientation,
            disabled=disabled,
            **props,
        )
        self.on("change", on_change or _clean_handler(clean, setter), value)


class Toggle(Node):
    """Botão que fica pressionado (`aria-pressed`). `Toggle(Dash.bold, icon="bold")`."""

    kind = "toggle"

    def __init__(
        self,
        target: Any = False,
        label: str | None = None,
        *,
        icon: str | None = None,
        on_change: Handler | None = None,
        value: Any = UNSET,
        disabled: bool | None = None,
        **props: Any,
    ) -> None:
        current, setter = bind(target, kind="Toggle")
        super().__init__(
            pressed=bool(current),
            label=label,
            icon=icon_svg(icon) if icon else None,
            disabled=disabled,
            **props,
        )
        self.on("change", on_change or _clean_handler(_clean_bool, setter), value)


class ToggleGroup(Node):
    """Grupo de toggles (segmented control). `options=[(valor, rótulo[, ícone])]`; `multi=True` → tupla.

    `required=True` (uma escolha só): clicar na opção ativa não a desmarca, como o `type="single"` do Radix.
    """

    kind = "togglegroup"

    def __init__(
        self,
        target: Any = None,
        options: Iterable[Iterable[Any]] = (),
        *,
        multi: bool = False,
        required: bool = False,
        label: str | None = None,
        disabled: bool | None = None,
        on_change: Handler | None = None,
        value: Any = UNSET,
        **props: Any,
    ) -> None:
        opts = _options(options)
        choices = _values(opts)
        current, setter = bind(target, kind="ToggleGroup")
        if multi:
            clean_fn = _choice_cleaner(choices, multi=True)
            written: Any = list(current) if isinstance(current, (list, tuple)) else []
        else:

            def clean_fn(data: Any) -> Any:
                return None if data is None else _clean_choice(data, choices)

            written = current
        super().__init__(
            value=written,
            options=opts,
            multi=True if multi else None,
            required=True if required and not multi else None,
            label=label,
            disabled=disabled,
            **props,
        )
        self.on("change", on_change or _clean_handler(clean_fn, setter), value)


# ---------------------------------------------------------------- valor contínuo e texto estruturado


class Slider(Node):
    """Deslizante nativo (`input` a cada movimento). `(low, high)` vira dois cursores; envia tupla ordenada.

    `show_value=True` mostra o valor numa bolha sobre o cursor enquanto arrasta ou foca (no lugar do número
    ao lado). `orientation="vertical"` deita o trilho em pé, com o mínimo embaixo."""

    kind = "slider"

    def __init__(
        self,
        target: Any = 0,
        *,
        min: float = 0,
        max: float = 100,
        step: int | float = 1,
        label: str | None = None,
        description: str | None = None,
        show_value: bool = False,
        orientation: Literal["horizontal", "vertical"] = "horizontal",
        on_change: Handler | None = None,
        value: Any = UNSET,
        disabled: bool | None = None,
        **props: Any,
    ) -> None:
        if orientation not in ("horizontal", "vertical"):
            raise ValueError(f"Slider: orientation é 'horizontal' ou 'vertical', veio {orientation!r}")
        if step <= 0:
            raise ValueError("step precisa ser positivo")
        if min > max:
            raise ValueError("min não pode ser maior que max")
        integer = isinstance(step, int) and isinstance(min, int) and isinstance(max, int)
        current, setter = bind(target, kind="Slider")
        shown: Any
        if isinstance(current, (tuple, list)):
            span = True
            if len(current) != 2:
                raise ValueError("slider de intervalo espera (low, high)")
            first: Any = current[0]
            second: Any = current[1]
            shown = [first, second] if first <= second else [second, first]
        else:
            span = False
            shown = min if current is None else current

        def clean(data: Any) -> Any:
            return _clean_slider(data, min, max, span=span, integer=integer)

        super().__init__(
            value=shown,
            min=min,
            max=max,
            step=step,
            label=label,
            description=description,
            description_html=inline_html(description),
            show_value=True if show_value else None,
            orientation=None if orientation == "horizontal" else orientation,
            disabled=disabled,
            **props,
        )
        self.on("input", on_change or _clean_handler(clean, setter), value)


class Form(Node):
    """`<form>`: Enter num campo ou `Button(submit=True)` emite `submit` sem recarregar a página."""

    kind = "form"

    def __init__(self, *children: Any, on_submit: Handler | None = None, **props: Any) -> None:
        super().__init__(*children, **props)
        self.on("submit", on_submit)
