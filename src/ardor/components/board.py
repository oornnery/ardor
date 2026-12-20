"""Quadros: Kanban (cartões que se arrastam entre colunas) e Tour (passo a passo guiado sobre a página)."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass, replace
from typing import Any, NamedTuple

from ..icons import icon_svg
from ..tree import Node, bind
from .content import Tone
from .overlay import _placement

type Handler = Callable[..., Any]


def _index_of(data: object, size: int, what: str) -> int:
    if isinstance(data, bool) or not isinstance(data, int) or not 0 <= data < size:
        raise ValueError(f"{what} fora do intervalo esperado")
    return data


# ---------------------------------------------------------------- Kanban


@dataclass(frozen=True, slots=True)
class KanbanCard:
    """Cartão do `Kanban`. `id` é único no quadro; `badge` é uma etiqueta curta (com `tone`)."""

    id: str
    title: str
    description: str = ""
    badge: str = ""
    tone: Tone = "secondary"


@dataclass(frozen=True, slots=True)
class KanbanColumn:
    """Coluna do `Kanban`: `id` único, título e os cartões, de cima para baixo."""

    id: str
    title: str
    cards: tuple[KanbanCard, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "cards", tuple(self.cards))


class KanbanMove(NamedTuple):
    """O que `on_move` recebe: o cartão (como está nos dados), o `id` da coluna de destino e a posição nela.

    `index` conta na coluna sem o cartão (0 = topo). `card, column, index = move` também funciona.
    """

    card: KanbanCard
    column: str
    index: int

    def apply(self, columns: Iterable[KanbanColumn]) -> tuple[KanbanColumn, ...]:
        """As colunas com o cartão no lugar novo (para o handler gravar no estado)."""
        out = []
        for col in columns:
            cards = [c for c in col.cards if c.id != self.card.id]
            if col.id == self.column:
                cards.insert(self.index, self.card)
            out.append(replace(col, cards=tuple(cards)))
        return tuple(out)


def _clean_move(data: object, columns: tuple[KanbanColumn, ...], shown: Callable[[KanbanCard], bool]) -> KanbanMove:
    """Valida `[id do cartão, id da coluna, posição]` contra os dados de agora.

    A posição vem contada entre os cartões à vista; sai contada na coluna inteira, para o filtro não perder
    os escondidos.
    """
    if not isinstance(data, (list, tuple)) or len(data) != 3:
        raise ValueError("movimento de cartão inválido")
    card_id, column_id, index = data
    cards = {c.id: c for col in columns for c in col.cards}
    target = next((col for col in columns if col.id == column_id), None)
    if not isinstance(card_id, str) or card_id not in cards or target is None:
        raise ValueError("cartão ou coluna desconhecidos")
    rest = [c for c in target.cards if c.id != card_id]
    seen = [c for c in rest if shown(c)]
    if (
        not shown(cards[card_id])
        or isinstance(index, bool)
        or not isinstance(index, int)
        or not 0 <= index <= len(seen)
    ):
        raise ValueError("posição de cartão inválida")
    full = rest.index(seen[index]) if index < len(seen) else (rest.index(seen[-1]) + 1 if seen else len(rest))
    return KanbanMove(cards[card_id], target.id, full)


def _check_board(columns: tuple[KanbanColumn, ...]) -> None:
    ids = [c.id for c in columns]
    cards = [card.id for col in columns for card in col.cards]
    if not all(isinstance(i, str) for i in (*ids, *cards)):
        raise ValueError("ids de coluna e de cartão do Kanban são textos")
    if len(set(ids)) != len(ids) or len(set(cards)) != len(cards):
        raise ValueError("ids de coluna e de cartão precisam ser únicos no Kanban")


def _card_json(card: KanbanCard) -> dict[str, str]:
    fields = {"id": card.id, "title": card.title, "description": card.description, "badge": card.badge}
    return {**{k: v for k, v in fields.items() if v}, "tone": card.tone}


class Kanban(Node):
    """Quadro de colunas com cartões que se arrastam, dentro da coluna e entre colunas.

    `Kanban(s.columns, on_move=Board.move)`: `on_move(state, move)` recebe um `KanbanMove` (`card`, `column`,
    `index`) já validado contra `columns`; o handler grava as colunas novas (`move.apply(columns)`). Sem
    `on_move` o quadro é só de leitura. `filter=` (cartão -> bool) esconde cartões sem tirá-los dos dados: o
    `index` do movimento continua valendo na coluna inteira. Arrastar com o mouse (o cartão segue o ponteiro e
    os vizinhos abrem espaço) ou pelo teclado: Espaço pega e solta, as setas movem, Esc cancela; cada passo é anunciado.
    """

    kind = "kanban"

    def __init__(
        self,
        columns: Iterable[KanbanColumn],
        *,
        on_move: Handler | None = None,
        filter: Callable[[KanbanCard], bool] | None = None,
        label: str | None = None,
        **props: Any,
    ) -> None:
        cols = tuple(columns)
        _check_board(cols)
        shown = filter or (lambda card: True)
        data = [{"id": c.id, "title": c.title, "cards": [_card_json(k) for k in c.cards if shown(k)]} for c in cols]
        super().__init__(
            columns=data,
            label=label,
            movable=True if on_move else None,
            grip_icon=icon_svg("grip-vertical"),
            **props,
        )
        self.on("move", on_move, clean=lambda data: _clean_move(data, cols, shown))


# ---------------------------------------------------------------- Tour

_SIDES = ("top", "bottom", "left", "right")


@dataclass(frozen=True, slots=True)
class TourStep:
    """Um passo do `Tour`: `target` é a `key` (ou o `id` do elemento) a destacar; `side` é o lado do balão."""

    target: str
    title: str
    text: str = ""
    side: str = "bottom"

    def __post_init__(self) -> None:
        if not self.target:
            raise ValueError("TourStep precisa de um target")
        _placement(self.side, "center")


class Tour(Node):
    """Passo a passo guiado: recorta o elemento do passo atual e põe ao lado um balão com título, texto,
    "n de m" e Voltar, Próximo (Concluir no último) e Pular.

    `Tour([TourStep("campo", "Nome", "Comece por aqui.")], step=Dash.tour, on_step=..., on_close=...)`.
    `step` é o índice no estado (`None` = fechado); `bind` como nos outros controles: com um campo, a gravação é
    automática; com um valor, `on_step(state, índice)` e `on_close(state)` mudam o estado. O alvo é achado pela
    `key` do nó; a página rola até ele. Esc fecha, ← e → navegam e o foco fica preso no balão.
    """

    kind = "tour"

    def __init__(
        self,
        steps: Iterable[TourStep],
        *,
        step: Any = None,
        on_step: Handler | None = None,
        on_close: Handler | None = None,
        **props: Any,
    ) -> None:
        items = tuple(steps)
        current, setter = bind(step, kind="Tour")
        if current is not None:
            _index_of(current, len(items), "step")
        data = [{"target": s.target, "title": s.title, "text": s.text, "side": s.side} for s in items]
        super().__init__(steps=data, step=current, **props)
        self.on("step", on_step or setter, clean=lambda data: _index_of(data, len(items), "passo"))
        self.on("close", on_close or setter, None)  # fecha: grava `None`, venha o que vier da página
