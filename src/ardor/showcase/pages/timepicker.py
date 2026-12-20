"""TimePicker: campo de hora com colunas de hora, minuto e segundo."""

from __future__ import annotations

from datetime import time

from ardor import State, Text, TimePicker

from ..kit import demo, page
from ..registry import docs


class TimeState(State):
    start: time | None = time(9, 30)
    meeting: time | None = None
    alarm: time | None = time(18, 45)
    stopwatch: time | None = time(0, 1, 30)
    shift: time | None = None
    clearable: time | None = time(12, 0)


def shown(value: time | None) -> str:
    return value.strftime("%H:%M:%S") if value else "nenhuma"


def timepicker_basic(s):
    yield TimePicker(TimeState.start, label="Início", placeholder="Escolha a hora")
    yield Text(f"Hora: {shown(s.timepicker.start)}", muted=True, size="sm")


def timepicker_step(s):
    yield TimePicker(
        TimeState.meeting,
        label="Reunião",
        step=15,
        min=time(8),
        max=time(18),
        description="08:00 às 18:00, de 15 em 15 min.",
    )


def timepicker_12h(s):
    yield TimePicker(TimeState.alarm, label="Despertador", hour12=True)
    yield Text(f"Em 24 h: {shown(s.timepicker.alarm)}", muted=True, size="sm")


def timepicker_seconds(s):
    yield TimePicker(TimeState.stopwatch, label="Tempo", seconds=True)


def timepicker_error(s):
    late = s.timepicker.shift is not None and s.timepicker.shift.hour >= 22
    yield TimePicker(TimeState.shift, label="Turno", error="Depois das 22h só com autorização." if late else None)


def timepicker_clearable(s):
    yield TimePicker(TimeState.clearable, label="Almoço", clearable=True)


def timepicker_disabled(s):
    yield TimePicker(time(7, 0), label="Abertura", disabled=True)


@docs("choice", "TimePicker")
def time_picker(s):
    yield page(
        "TimePicker",
        "Campo para digitar `hh:mm` e botão que abre colunas rolantes de hora e minuto num popover.",
        demo(
            timepicker_basic,
            "Padrão",
            "Digite a hora ou escolha nas colunas; o estado guarda um `datetime.time`.",
            width=20,
        ),
        demo(timepicker_step, "Passo e limites", "Setas mudam o valor, Tab troca de coluna, Enter confirma.", width=20),
        demo(timepicker_12h, "12 horas", "Sem AM/PM no que se digita, vale o relógio de 24 h.", width=20),
        demo(timepicker_seconds, "Com segundos", width=20),
        demo(timepicker_error, "Com erro", "O erro vem da view; escolha uma hora a partir das 22h.", width=20),
        demo(timepicker_clearable, "Com botão de limpar", width=20),
        demo(timepicker_disabled, "Desabilitado", width=20),
        props={
            "target": "Um campo `time | None` do estado.",
            "hour12": "Mostra 12 h com AM/PM (padrão 24 h).",
            "seconds": "Acrescenta a coluna de segundos.",
            "step": "Passo dos minutos, de 1 a 30 (padrão 1).",
            "min": "Primeira hora aceita (`datetime.time`).",
            "max": "Última hora aceita (`datetime.time`).",
            "label": "Rótulo acima do campo.",
            "description": "Dica abaixo.",
            "error": "Mensagem de erro.",
            "placeholder": "Texto do campo sem hora.",
            "clearable": "Mostra um × que limpa a hora.",
            "on_change": "Handler que recebe o `datetime.time` (ou `None`); no lugar da gravação automática.",
            "disabled": "Desliga o campo.",
        },
    )
