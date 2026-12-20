"""TimePicker: campo de hora com popover de colunas rolável (hora, minuto, segundo)."""

from __future__ import annotations

import re
from collections.abc import Callable
from datetime import time
from typing import Any

from ..icons import icon_svg
from ..tree import UNSET, Node, bind
from ._validate import _clean_handler
from .markdown import inline_html

type Handler = Callable[..., Any]

_TIME_RE = re.compile(r"^\d{2}:\d{2}(:\d{2})?$")


def _time_text(value: time | None, seconds: bool) -> str:
    """`time` → `HH:MM` (ou `HH:MM:SS`) para o JS; `None` → vazio."""
    if value is None:
        return ""
    if not isinstance(value, time):
        raise TypeError(f"TimePicker guarda um datetime.time ou None, recebi {type(value).__name__}")
    return value.isoformat(timespec="seconds" if seconds else "minutes")


def _time_cleaner(seconds: bool, step: int, lo: time | None, hi: time | None) -> Callable[[Any], time | None]:
    """Limpador do que vem da página: texto `HH:MM[:SS]` (ou vazio) → `time` dentro de min/max e do passo."""

    def clean(data: Any) -> time | None:
        if data == "":
            return None
        if not isinstance(data, str) or not _TIME_RE.match(data):
            raise ValueError("hora HH:MM esperada")
        value = time.fromisoformat(data)
        if value.second and not seconds:
            raise ValueError("segundos não habilitados")
        if value.minute % step:
            raise ValueError(f"minuto fora do passo de {step}")
        if (lo and value < lo) or (hi and value > hi):
            raise ValueError("hora fora de min/max")
        return value

    return clean


class TimePicker(Node):
    """Hora (`datetime.time` ou `None`): campo onde se digita `hh:mm` e botão que abre colunas de hora e minuto.

    `TimePicker(Agenda.start, step=15, min=time(8), max=time(18))`. `seconds=True` acrescenta a coluna de
    segundos; `hour12=True` mostra 12 h com AM/PM (digitando sem AM/PM vale 24 h); `step=` é o passo dos minutos.
    Setas mudam o valor da coluna, Tab troca de coluna, Enter confirma e Esc fecha. `clearable=True` põe um ×.
    Hora fora de `min`/`max` ou do passo é recusada, digitada ou não.
    """

    kind = "timepicker"

    def __init__(
        self,
        target: Any = None,
        *,
        hour12: bool = False,
        seconds: bool = False,
        step: int = 1,
        min: time | None = None,
        max: time | None = None,
        label: str | None = None,
        description: str | None = None,
        error: str | None = None,
        placeholder: str | None = None,
        clearable: bool = False,
        on_change: Handler | None = None,
        value: Any = UNSET,
        disabled: bool | None = None,
        **props: Any,
    ) -> None:
        if isinstance(step, bool) or not isinstance(step, int) or not 1 <= step <= 30:
            raise ValueError(f"step deve ser um inteiro de 1 a 30, recebi {step!r}")
        if min and max and min > max:
            raise ValueError("min não pode ser maior que max")
        clean = _time_cleaner(seconds, step, min, max)
        current, setter = bind(target, kind="TimePicker")
        super().__init__(
            value=_time_text(current, seconds),
            hour12=True if hour12 else None,
            seconds=True if seconds else None,
            step=step if step > 1 else None,
            min=_time_text(min, seconds) or None,
            max=_time_text(max, seconds) or None,
            label=label,
            description=description,
            description_html=inline_html(description),
            error=error,
            placeholder=placeholder,
            clearable=True if clearable else None,
            clock_icon=icon_svg("clock"),
            disabled=disabled,
            **props,
        )
        self.on("change", on_change or _clean_handler(clean, setter), value)
