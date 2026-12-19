"""Escolha e valores especiais: Select, Combobox, Tags, calendário e data, cor, código (OTP) e nota."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Any

from ..icons import icon_svg
from ..tree import UNSET, Node, bind
from ._validate import (
    _choice_cleaner,
    _clean_color,
    _clean_date,
    _clean_handler,
    _clean_rating,
    _clean_tags,
    _digits_cleaner,
    _options,
    _same,
    _values,
)
from .markdown import inline_html

type Handler = Callable[..., Any]

_MAX_CREATED = 100
_SELECT_SIZES = ("sm", "md")
_DATE_MODES = ("single", "range")


def _pick_options(options: Iterable[Iterable[Any]]) -> list[dict[str, Any]]:
    """Opções do Select/Combobox: `(valor, rótulo[, ícone][, {"disabled": True}])` e grupos `("Grupo", [opções])`.

    Sai uma lista plana; a opção de um grupo leva `group` e a desabilitada leva `disabled`.
    """
    out: list[dict[str, Any]] = []
    for raw in options:
        option = tuple(raw)
        if len(option) == 2 and isinstance(option[1], (list, tuple)):
            out.extend({**item, "group": str(option[0])} for item in _pick_options(option[1]))
            continue
        extra = option[-1] if len(option) > 2 and isinstance(option[-1], dict) else {}
        (item,) = _options([option[: len(option) - bool(extra)]])
        if extra.get("disabled"):
            item["disabled"] = True
        out.append(item)
    return out


def _date_setup(mode: str, first_day: int, lo: str | None, hi: str | None) -> Callable[[Any], Any]:
    """Valida os argumentos do calendário e devolve o limpador do valor que vem da página."""
    if mode not in _DATE_MODES:
        raise ValueError(f"mode precisa ser um de {_DATE_MODES}")
    if first_day not in (0, 1):
        raise ValueError("first_day é 0 (domingo) ou 1 (segunda)")
    low, high = _clean_date(lo or ""), _clean_date(hi or "")

    def one(data: Any) -> str:
        iso = _clean_date(data)
        if iso and ((low and iso < low) or (high and iso > high)):
            raise ValueError("data fora de min/max")
        return iso

    def clean(data: Any) -> Any:
        if mode == "single":
            return one(data)
        if not isinstance(data, (list, tuple)) or len(data) != 2:
            raise ValueError("intervalo (início, fim) esperado")
        start, end = one(data[0]), one(data[1])
        if bool(start) != bool(end) or start > end:
            raise ValueError("intervalo inválido")
        return (start, end)

    return clean


def _date_value(current: Any, mode: str) -> Any:
    """Valor para o JS: texto ISO, ou a lista `[início, fim]` no modo intervalo."""
    if mode == "single":
        return str(current or "")
    ok = isinstance(current, (list, tuple)) and len(current) == 2
    return [str(item or "") for item in current] if ok else ["", ""]


def _enabled(options: list[dict[str, Any]]) -> list[Any]:
    return _values([option for option in options if not option.get("disabled")])


def _creating_cleaner(options: list[dict[str, Any]], *, multi: bool) -> Callable[[Any], Any]:
    """Como `_choice_cleaner`, mas aceita também um texto novo (não vazio, até 100 letras)."""
    known = _values(options)
    base = _choice_cleaner(_enabled(options))

    def one(item: Any) -> Any:
        if any(_same(item, value) for value in known):
            return base(item)  # opção que existe: vale a regra normal (desabilitada levanta)
        if isinstance(item, str) and 0 < len(item.strip()) <= _MAX_CREATED:
            return item.strip()
        raise ValueError("opção inválida")

    def clean(data: Any) -> Any:
        if not multi:
            return one(data)
        if not isinstance(data, (list, tuple)):
            raise ValueError("lista esperada")
        out: list[Any] = []
        for item in map(one, data):
            if not any(_same(item, seen) for seen in out):
                out.append(item)
        return tuple(out)

    return clean


class Select(Node):
    """Lista suspensa com teclado (`role=listbox` própria, sem lib). Valor do tipo das opções.

    Uma opção é `(valor, rótulo)`, com ícone ou `"dot:<tom>"` no terceiro item e `{"disabled": True}` no último;
    `("Frutas", [opções])` agrupa sob um rótulo. `size="sm"` encolhe o gatilho; `max_height="12rem"` limita a lista,
    que rola. Trocar `options` pelo Python atualiza a lista aberta.
    """

    kind = "select"

    def __init__(
        self,
        target: Any = None,
        options: Iterable[Iterable[Any]] = (),
        *,
        placeholder: str | None = None,
        label: str | None = None,
        description: str | None = None,
        error: str | None = None,
        size: str = "md",
        max_height: str | None = None,
        disabled: bool | None = None,
        on_change: Handler | None = None,
        value: Any = UNSET,
        **props: Any,
    ) -> None:
        if size not in _SELECT_SIZES:
            raise ValueError(f"size precisa ser um de {_SELECT_SIZES}")
        opts = _pick_options(options)
        current, setter = bind(target, kind="Select")
        clean = _choice_cleaner(_enabled(opts))
        super().__init__(
            value=current,
            options=opts,
            size=None if size == "md" else size,
            max_height=max_height,
            placeholder=placeholder,
            label=label,
            description=description,
            description_html=inline_html(description),
            error=error,
            disabled=disabled,
            **props,
        )
        self.on("change", on_change or _clean_handler(clean, setter), value)


class Combobox(Node):
    """Select com campo de busca. `multi=True` → o valor é uma tupla.

    Mesmas opções, grupos e opção desabilitada do `Select`. `allow_create=True` oferece "Criar «texto»" quando nada
    bate e entrega o texto novo (até 100 letras); `loading=True` mostra um spinner na lista enquanto as opções chegam.
    """

    kind = "combobox"

    def __init__(
        self,
        target: Any = None,
        options: Iterable[Iterable[Any]] = (),
        *,
        multi: bool = False,
        allow_create: bool = False,
        loading: bool = False,
        placeholder: str | None = None,
        label: str | None = None,
        description: str | None = None,
        error: str | None = None,
        disabled: bool | None = None,
        on_change: Handler | None = None,
        value: Any = UNSET,
        **props: Any,
    ) -> None:
        opts = _pick_options(options)
        current, setter = bind(target, kind="Combobox")
        make_clean = _creating_cleaner if allow_create else lambda o, multi: _choice_cleaner(_enabled(o), multi=multi)
        clean = make_clean(opts, multi=multi)
        if multi:
            current = list(current) if isinstance(current, (list, tuple)) else []
        super().__init__(
            value=current,
            options=opts,
            multi=True if multi else None,
            allow_create=True if allow_create else None,
            loading=True if loading else None,
            placeholder=placeholder,
            label=label,
            description=description,
            description_html=inline_html(description),
            error=error,
            disabled=disabled,
            **props,
        )
        self.on("change", on_change or _clean_handler(clean, setter), value)


class SortableList(Node):
    """Lista ordenada que se reordena arrastando (ou com ↑/↓ na alça); × tira e os chips "+" de baixo põem de volta.

    `SortableList(S.codecs, [("pcma", "PCMA"), ("pcmu", "PCMU"), ("g722", "G722")], label="Codecs")`: o valor é a
    tupla dos escolhidos, na ordem; as opções que ficam de fora viram os chips.
    """

    kind = "sortable-list"

    def __init__(
        self,
        target: Any = (),
        options: Iterable[Iterable[Any]] = (),
        *,
        label: str | None = None,
        description: str | None = None,
        on_change: Handler | None = None,
        value: Any = UNSET,
        disabled: bool | None = None,
        **props: Any,
    ) -> None:
        opts = _options(options)
        current, setter = bind(target, kind="SortableList")
        chosen = list(current) if isinstance(current, (list, tuple)) else []
        super().__init__(
            value=chosen,
            options=opts,
            label=label,
            description=description,
            description_html=inline_html(description),
            disabled=disabled,
            grip_icon=icon_svg("grip-vertical"),
            plus_icon=icon_svg("plus"),
            **props,
        )
        self.on("change", on_change or _clean_handler(_choice_cleaner(_values(opts), multi=True), setter), value)


class Tags(Node):
    """Etiquetas editáveis: Enter adiciona, Backspace vazio ou × remove. Valor é uma tupla de textos."""

    kind = "tags"

    def __init__(
        self,
        target: Any = (),
        *,
        label: str | None = None,
        placeholder: str | None = None,
        description: str | None = None,
        error: str | None = None,
        on_change: Handler | None = None,
        value: Any = UNSET,
        disabled: bool | None = None,
        **props: Any,
    ) -> None:
        current, setter = bind(target, kind="Tags")
        tags = [str(item) for item in current] if isinstance(current, (list, tuple)) else []
        super().__init__(
            value=tags,
            label=label,
            placeholder=placeholder,
            description=description,
            description_html=inline_html(description),
            error=error,
            disabled=disabled,
            **props,
        )
        self.on("change", on_change or _clean_handler(_clean_tags, setter), value)


class Calendar(Node):
    """Calendário do mês, como o do shadcn. Valor ISO (`AAAA-MM-DD`); a troca de mês fica no JS.

    `Calendar(Agenda.day, min="2026-01-01")`. Setas andam pelos dias, PageUp/PageDown trocam o mês; o cabeçalho tem
    seletores de mês e ano e o rodapé o botão "Hoje". `mode="range"` escolhe um intervalo: o valor é a tupla
    `(início, fim)`, o primeiro clique marca o início e o segundo o fim. `first_day=1` começa a semana na segunda.
    """

    kind = "calendar"

    def __init__(
        self,
        target: Any = "",
        *,
        min: str | None = None,
        max: str | None = None,
        mode: str = "single",
        first_day: int = 0,
        on_change: Handler | None = None,
        value: Any = UNSET,
        disabled: bool | None = None,
        **props: Any,
    ) -> None:
        clean = _date_setup(mode, first_day, min, max)
        current, setter = bind(target, kind="Calendar")
        super().__init__(
            value=_date_value(current, mode),
            min=min,
            max=max,
            mode=None if mode == "single" else mode,
            first_day=first_day or None,
            disabled=disabled,
            **props,
        )
        self.on("change", on_change or _clean_handler(clean, setter), value)


class DatePicker(Node):
    """Data ISO (`AAAA-MM-DD`): campo onde se digita `dd/mm/aaaa` e botão que abre um `Calendar` num popover.

    Aceita `mode="range"` (valor `(início, fim)`, digitado como `dd/mm/aaaa - dd/mm/aaaa`) e `first_day`, como o
    `Calendar`. Data fora de `min`/`max` é recusada, digitada ou não.
    """

    kind = "datepicker"

    def __init__(
        self,
        target: Any = "",
        *,
        min: str | None = None,
        max: str | None = None,
        label: str | None = None,
        description: str | None = None,
        error: str | None = None,
        placeholder: str | None = None,
        mode: str = "single",
        first_day: int = 0,
        on_change: Handler | None = None,
        value: Any = UNSET,
        disabled: bool | None = None,
        **props: Any,
    ) -> None:
        clean = _date_setup(mode, first_day, min, max)
        current, setter = bind(target, kind="DatePicker")
        super().__init__(
            value=_date_value(current, mode),
            min=min,
            max=max,
            mode=None if mode == "single" else mode,
            first_day=first_day or None,
            label=label,
            description=description,
            description_html=inline_html(description),
            error=error,
            placeholder=placeholder,
            calendar_icon=icon_svg("calendar"),
            disabled=disabled,
            **props,
        )
        self.on("change", on_change or _clean_handler(clean, setter), value)


class ColorPicker(Node):
    """Cor `#rrggbb` no seletor nativo `<input type=color>`."""

    kind = "colorpicker"

    def __init__(
        self,
        target: Any = "#000000",
        *,
        label: str | None = None,
        description: str | None = None,
        error: str | None = None,
        on_change: Handler | None = None,
        value: Any = UNSET,
        disabled: bool | None = None,
        **props: Any,
    ) -> None:
        current, setter = bind(target, kind="ColorPicker")
        super().__init__(
            value=str(current or "#000000"),
            label=label,
            description=description,
            description_html=inline_html(description),
            error=error,
            disabled=disabled,
            **props,
        )
        self.on("change", on_change or _clean_handler(_clean_color, setter), value)


class InputOTP(Node):
    """Código de `length` dígitos; envia texto parcial a cada edição e `complete` ao preencher tudo."""

    kind = "otp"

    def __init__(
        self,
        target: Any = "",
        *,
        length: int = 6,
        label: str | None = None,
        description: str | None = None,
        error: str | None = None,
        on_change: Handler | None = None,
        on_complete: Handler | None = None,
        value: Any = UNSET,
        disabled: bool | None = None,
        **props: Any,
    ) -> None:
        if length < 1:
            raise ValueError("length precisa ser positivo")
        current, setter = bind(target, kind="InputOTP")
        super().__init__(
            value=str(current or ""),
            length=length,
            label=label,
            description=description,
            description_html=inline_html(description),
            error=error,
            disabled=disabled,
            **props,
        )
        clean = _digits_cleaner(length)
        self.on("change", on_change or _clean_handler(clean, setter), value)
        if on_complete is not None:

            def complete(state: Any, data: Any) -> None:
                on_complete(state, clean(data))

            self.on("complete", complete, value)


class Rating(Node):
    """Estrelas de 0 a `max`. Envia o número escolhido."""

    kind = "rating"

    def __init__(
        self,
        target: Any = 0,
        *,
        max: int = 5,
        label: str | None = None,
        on_change: Handler | None = None,
        value: Any = UNSET,
        disabled: bool | None = None,
        **props: Any,
    ) -> None:
        if max < 1:
            raise ValueError("max precisa ser positivo")
        current, setter = bind(target, kind="Rating")

        def clean(data: Any) -> Any:
            return _clean_rating(data, max)

        super().__init__(
            value=current if isinstance(current, int) and not isinstance(current, bool) else 0,
            max=max,
            label=label,
            disabled=disabled,
            **props,
        )
        self.on("change", on_change or _clean_handler(clean, setter), value)
