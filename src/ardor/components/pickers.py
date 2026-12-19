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
    _values,
)
from .markdown import inline_html

type Handler = Callable[..., Any]


class Select(Node):
    """Lista suspensa com teclado (`role=listbox` própria, sem lib). Valor do tipo das opções."""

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
        disabled: bool | None = None,
        on_change: Handler | None = None,
        value: Any = UNSET,
        **props: Any,
    ) -> None:
        opts = _options(options)
        choices = _values(opts)
        current, setter = bind(target, kind="Select")
        clean = _choice_cleaner(choices)
        super().__init__(
            value=current,
            options=opts,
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
    """Select com campo de busca. `multi=True` → o valor é uma tupla."""

    kind = "combobox"

    def __init__(
        self,
        target: Any = None,
        options: Iterable[Iterable[Any]] = (),
        *,
        multi: bool = False,
        placeholder: str | None = None,
        label: str | None = None,
        description: str | None = None,
        error: str | None = None,
        disabled: bool | None = None,
        on_change: Handler | None = None,
        value: Any = UNSET,
        **props: Any,
    ) -> None:
        opts = _options(options)
        choices = _values(opts)
        current, setter = bind(target, kind="Combobox")
        clean = _choice_cleaner(choices, multi=multi)
        if multi:
            current = list(current) if isinstance(current, (list, tuple)) else []
        super().__init__(
            value=current,
            options=opts,
            multi=True if multi else None,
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

    `Calendar(Agenda.day, min="2026-01-01")`. Setas andam pelos dias, PageUp/PageDown trocam o mês.
    """

    kind = "calendar"

    def __init__(
        self,
        target: Any = "",
        *,
        min: str | None = None,
        max: str | None = None,
        on_change: Handler | None = None,
        value: Any = UNSET,
        disabled: bool | None = None,
        **props: Any,
    ) -> None:
        current, setter = bind(target, kind="Calendar")
        super().__init__(value=str(current or ""), min=min, max=max, disabled=disabled, **props)
        self.on("change", on_change or _clean_handler(_clean_date, setter), value)


class DatePicker(Node):
    """Data ISO (`AAAA-MM-DD`): botão com a data que abre um `Calendar` num popover, como no shadcn."""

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
        on_change: Handler | None = None,
        value: Any = UNSET,
        disabled: bool | None = None,
        **props: Any,
    ) -> None:
        current, setter = bind(target, kind="DatePicker")
        super().__init__(
            value=str(current or ""),
            min=min,
            max=max,
            label=label,
            description=description,
            description_html=inline_html(description),
            error=error,
            placeholder=placeholder,
            calendar_icon=icon_svg("calendar"),
            disabled=disabled,
            **props,
        )
        self.on("change", on_change or _clean_handler(_clean_date, setter), value)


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
