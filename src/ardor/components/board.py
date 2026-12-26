"""Boards: Kanban (cards dragged between columns) and Tour (guided step-by-step over the page)."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass, replace
from typing import Any, NamedTuple

from ..icons import icon_svg
from ..tree import UNSET, Node, bind
from .content import Tone
from .overlay import _placement

type Handler = Callable[..., Any]


def _index_of(data: object, size: int, what: str) -> int:
    if isinstance(data, bool) or not isinstance(data, int) or not 0 <= data < size:
        raise ValueError(f"{what} outside the expected range")
    return data


# ---------------------------------------------------------------- Kanban


@dataclass(frozen=True, slots=True)
class KanbanCard:
    """`Kanban` card. `id` is unique on the board; `badge` is a short tag (with `tone`)."""

    id: str
    title: str
    description: str = ""
    badge: str = ""
    tone: Tone = "secondary"


@dataclass(frozen=True, slots=True)
class KanbanColumn:
    """`Kanban` column: unique `id`, title and the cards, top to bottom."""

    id: str
    title: str
    cards: tuple[KanbanCard, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "cards", tuple(self.cards))


class KanbanMove(NamedTuple):
    """What `on_move` receives: the card (as in the data), the destination column `id` and the position in it.

    `index` counts in the column without the card (0 = top). `card, column, index = move` also works.
    """

    card: KanbanCard
    column: str
    index: int

    def apply(self, columns: Iterable[KanbanColumn]) -> tuple[KanbanColumn, ...]:
        """The columns with the card in its new place (for the handler to write to state)."""
        out = []
        for col in columns:
            cards = [c for c in col.cards if c.id != self.card.id]
            if col.id == self.column:
                cards.insert(self.index, self.card)
            out.append(replace(col, cards=tuple(cards)))
        return tuple(out)


def _clean_move(data: object, columns: tuple[KanbanColumn, ...], shown: Callable[[KanbanCard], bool]) -> KanbanMove:
    """Validate `[card id, column id, position]` against the current data.

    The position arrives counted among the visible cards; it leaves counted in the whole column, so the filter
    does not lose the hidden ones.
    """
    if not isinstance(data, (list, tuple)) or len(data) != 3:
        raise ValueError("invalid card move")
    card_id, column_id, index = data
    cards = {c.id: c for col in columns for c in col.cards}
    target = next((col for col in columns if col.id == column_id), None)
    if not isinstance(card_id, str) or card_id not in cards or target is None:
        raise ValueError("unknown card or column")
    rest = [c for c in target.cards if c.id != card_id]
    seen = [c for c in rest if shown(c)]
    if (
        not shown(cards[card_id])
        or isinstance(index, bool)
        or not isinstance(index, int)
        or not 0 <= index <= len(seen)
    ):
        raise ValueError("invalid card position")
    full = rest.index(seen[index]) if index < len(seen) else (rest.index(seen[-1]) + 1 if seen else len(rest))
    return KanbanMove(cards[card_id], target.id, full)


def _clean_card(data: object, columns: tuple[KanbanColumn, ...], shown: Callable[[KanbanCard], bool]) -> KanbanCard:
    card = next((k for col in columns for k in col.cards if k.id == data and shown(k)), None)
    if card is None:
        raise ValueError("unknown card")
    return card


def _clean_column(data: object, columns: tuple[KanbanColumn, ...]) -> str:
    if not isinstance(data, str) or data not in {c.id for c in columns}:
        raise ValueError("unknown column")
    return data


def _check_board(columns: tuple[KanbanColumn, ...]) -> None:
    ids = [c.id for c in columns]
    cards = [card.id for col in columns for card in col.cards]
    if not all(isinstance(i, str) for i in (*ids, *cards)):
        raise ValueError("Kanban column and card ids must be text")
    if len(set(ids)) != len(ids) or len(set(cards)) != len(cards):
        raise ValueError("Kanban column and card ids must be unique")


def _card_json(card: KanbanCard) -> dict[str, str]:
    fields = {"id": card.id, "title": card.title, "description": card.description, "badge": card.badge}
    return {**{k: v for k, v in fields.items() if v}, "tone": card.tone}


class Kanban(Node):
    """Board of columns with cards that drag, within a column and between columns.

    `Kanban(s.columns, on_move=Board.move)`: `on_move(state, move)` receives a `KanbanMove` (`card`, `column`,
    `index`) already validated against `columns`; the handler writes the new columns (`move.apply(columns)`). Without
    `on_move` the board is read-only. `on_open(state, card)` runs on a click or Enter on a card (to show it in a
    `Dialog` or `Sheet`); with it, only Space picks a card up. `on_add(state, column)` puts a "New" button at the foot
    of each column and receives the `id` of the column whose button was pressed.
    `filter=` (card -> bool) hides cards without removing them from the data: the
    move `index` still holds in the whole column. Drag with the mouse (the card follows the pointer and the
    neighbors make room) or a finger that first rests on the card, so that a swipe scrolls. By keyboard, Space picks
    up and drops, arrows move, Esc cancels; each step is announced.
    """

    kind = "kanban"

    def __init__(
        self,
        columns: Iterable[KanbanColumn],
        *,
        on_move: Handler | None = None,
        on_open: Handler | None = None,
        on_add: Handler | None = None,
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
            openable=True if on_open else None,
            addable=True if on_add else None,
            add_icon=icon_svg("plus") if on_add else None,
            grip_icon=icon_svg("grip-vertical"),
            **props,
        )
        self.on("move", on_move, clean=lambda data: _clean_move(data, cols, shown))
        self.on("open", on_open, clean=lambda data: _clean_card(data, cols, shown))
        self.on("add", on_add, clean=lambda data: _clean_column(data, cols))


# ---------------------------------------------------------------- Tour

_SIDES = ("top", "bottom", "left", "right")


@dataclass(frozen=True, slots=True)
class TourStep:
    """A `Tour` step: `target` is the `key` (or the element `id`) to highlight; `side` is the side of the bubble."""

    target: str
    title: str
    text: str = ""
    side: str = "bottom"

    def __post_init__(self) -> None:
        if not self.target:
            raise ValueError("TourStep needs a target")
        _placement(self.side, "center")


class Tour(Node):
    """Guided step-by-step: cuts out the current step element and puts beside it a bubble with title, text,
    "n of m" and Back, Next (Done on the last) and Skip.

    `Tour([TourStep("field", "Name", "Start here.")], step=Dash.tour, on_step=..., on_close=...)`.
    `step` is the index in state (`None` = closed); `bind` as in the other controls: with a field, writing is
    automatic; with a value, `on_step(state, index)` and `on_close(state)` change the state. The target is found by the
    node `key`; the page scrolls to it. Esc closes, ← and → navigate and focus stays trapped in the bubble.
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
        self.on("step", on_step or setter, clean=lambda data: _index_of(data, len(items), "step"))
        self.on("close", on_close or setter, UNSET if on_close else None)  # the setter writes `None`: closed
