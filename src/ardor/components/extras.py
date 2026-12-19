"""Extras: Fieldset, Banner, DescriptionList, RelativeTime e FileDrop."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from datetime import datetime
from typing import Any, Literal

from ..effects import open_file
from ..icons import icon_svg
from ..tree import Node
from .content import AlertTone
from .markdown import inline_html

type Handler = Callable[..., Any]

# ---------------------------------------------------------------- Fieldset


class Fieldset(Node):
    """Grupo de campos com legenda e descrição (`<fieldset>` de verdade): `disabled=True` desliga os filhos.

    `with Fieldset(legend="Endereço", description="Onde entregar."): yield Input(...)`
    """

    kind = "fieldset"

    def __init__(
        self,
        *children: Any,
        legend: str | None = None,
        description: str | None = None,
        disabled: bool | None = None,
        **props: Any,
    ) -> None:
        super().__init__(
            *children,
            legend=legend,
            description=description,
            description_html=inline_html(description),
            disabled=disabled,
            **props,
        )


# ---------------------------------------------------------------- Banner


class Banner(Node):
    """Faixa de aviso no topo da página, com o tom do `Alert`. `on_close` mostra o botão de fechar.

    `Banner("Nova versão disponível.", tone="info", icon="info", on_close=App.dismiss)`
    """

    kind = "banner"

    def __init__(
        self,
        text: str,
        *,
        tone: AlertTone = "default",
        icon: str | None = None,
        on_close: Handler | None = None,
        close_label: str = "Fechar aviso",
        **props: Any,
    ) -> None:
        super().__init__(
            text=text,
            tone=tone,
            icon=icon_svg(icon) if icon else None,
            close_label=close_label,
            **props,
        )
        self.on("close", on_close)


# ---------------------------------------------------------------- DescriptionList


class DescriptionList(Node):
    """Pares rótulo: valor num `<dl>`. Aceita um dict ou uma lista de pares.

    `DescriptionList({"Nome": "Ana", "Plano": "Pro"}, orientation="vertical")`

    `orientation="horizontal"` (padrão) põe o rótulo ao lado do valor; "vertical" empilha.
    """

    kind = "description-list"

    def __init__(
        self,
        items: Mapping[str, Any] | Iterable[tuple[str, Any]],
        *,
        orientation: Literal["horizontal", "vertical"] = "horizontal",
        **props: Any,
    ) -> None:
        if orientation not in ("horizontal", "vertical"):
            raise ValueError(f"DescriptionList: orientation é 'horizontal' ou 'vertical', veio {orientation!r}")
        pairs = items.items() if isinstance(items, Mapping) else items
        super().__init__(items=[[str(k), str(v)] for k, v in pairs], orientation=orientation, **props)


# ---------------------------------------------------------------- RelativeTime

_MINUTE, _HOUR, _DAY = 60, 3600, 86400


def _unit(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def relative_text(when: datetime, now: datetime) -> str:
    """ "há 3 min", "em 2 dias", "agora": o texto em português para a distância entre as duas datas."""
    seconds = int((now - when).total_seconds())
    span = abs(seconds)
    if span < _MINUTE:
        return "agora"
    if span < _HOUR:
        label = f"{span // _MINUTE} min"
    elif span < _DAY:
        label = f"{span // _HOUR} h"
    elif span < 30 * _DAY:
        label = _unit(span // _DAY, "dia", "dias")
    elif span < 365 * _DAY:
        label = _unit(span // (30 * _DAY), "mês", "meses")
    else:
        label = _unit(span // (365 * _DAY), "ano", "anos")
    return f"há {label}" if seconds > 0 else f"em {label}"


class RelativeTime(Node):
    """Data como "há 3 min" (`<time>`; a data completa fica no `title`). O texto é calculado na hora de montar:
    para manter atualizado, use `every` e deixe a view refazer.

    `RelativeTime(s.saved_at)`; `now=` fixa o "agora" (útil em testes).
    """

    kind = "relative-time"

    def __init__(self, when: datetime, *, now: datetime | None = None, **props: Any) -> None:
        text = relative_text(when, now or datetime.now(when.tzinfo))
        super().__init__(text=text, datetime=when.isoformat(), full=when.strftime("%d/%m/%Y %H:%M"), **props)


# ---------------------------------------------------------------- FileDrop


class FileDrop(Node):
    """Área para escolher arquivos no padrão do shadcn. Clicar (ou Enter/Espaço) abre o diálogo nativo de abrir;
    `on_pick(state, caminhos)` recebe a tupla de caminhos. Só no modo nativo (no `--web` o diálogo não existe).

    `FileDrop(on_pick=App.picked, types=("Imagens (*.png;*.jpg)",), multiple=True)`

    Limite: soltar arquivo na área não é tratado, porque o navegador não entrega o caminho do arquivo.
    """

    kind = "file-drop"

    def __init__(
        self,
        *,
        on_pick: Handler,
        title: str = "Escolher arquivos",
        description: str | None = None,
        icon: str = "upload",
        types: tuple[str, ...] = (),
        multiple: bool = False,
        disabled: bool | None = None,
        **props: Any,
    ) -> None:
        super().__init__(title=title, description=description, icon=icon_svg(icon), disabled=disabled, **props)

        def open_dialog(state: Any) -> None:
            open_file(on_pick, types=types, multiple=multiple)

        self.on("click", open_dialog)
