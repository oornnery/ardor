"""Boards: Kanban and Tour."""

from __future__ import annotations

from ardor import (
    Badge,
    Button,
    Dialog,
    Kanban,
    KanbanCard,
    KanbanColumn,
    KanbanMove,
    Row,
    State,
    Text,
    Tour,
    TourStep,
    toast,
)

from ..kit import demo, page
from ..registry import docs

SPRINT = (
    KanbanColumn(
        "todo",
        "To do",
        (
            KanbanCard("t1", "Design the login screen", "Sketch in Figma, with the error state.", "Design", "info"),
            KanbanCard("t2", "Migrate the orders table", "New indexes and backfill.", "Database", "outline"),
            KanbanCard("t3", "Write the getting started guide"),
        ),
    ),
    KanbanColumn(
        "doing",
        "In progress",
        (KanbanCard("d1", "Payments API", "Webhook and signature check.", "Urgent", "destructive"),),
    ),
    KanbanColumn(
        "done",
        "Done",
        (
            KanbanCard("f1", "Set up CI", "Python and OS matrix.", "Ready", "success"),
            KanbanCard("f2", "Dark theme"),
        ),
    ),
)
TOUR = (
    TourStep("tour-new", "New card", "Start here: each card is a task on the board."),
    TourStep("tour-badge", "Count", "Shows how many cards are open now.", side="top"),
    TourStep("tour-filter", "Filter", "Use the filter to find a card by title.", side="bottom"),
)
TOUR_SIDES = (
    TourStep("tour-left", "On the right", "The bubble sits beside the target.", side="right"),
    TourStep(
        "tour-right", "On the left", "With no room on the requested side, it flips to the opposite one.", side="left"
    ),
)


class BoardState(State):
    columns: tuple[KanbanColumn, ...] = SPRINT
    last: str = "Drag a card, or use Space and the arrows."
    tour: int | None = None
    sides: int | None = None
    done: bool = False
    opened: KanbanCard | None = None
    showing: bool = False

    def open(self, card: KanbanCard) -> None:
        self.opened = card
        self.showing = True

    def move(self, move: KanbanMove) -> None:
        card, column, index = move
        title = next(c.title for c in self.columns if c.id == column)
        self.columns = move.apply(self.columns)
        self.last = f"{card.title}: {title}, position {index + 1}"

    def start_tour(self) -> None:
        self.tour = 0

    def start_sides(self) -> None:
        self.sides, self.done = 0, False

    def go_sides(self, index: int) -> None:
        self.sides = index

    def end_sides(self) -> None:
        self.sides, self.done = None, True
        toast("Tour ended")


# ---------------------------------------------------------------- Kanban


def kanban_basic(s):
    yield Kanban(s.board.columns, on_move=BoardState.move, on_open=BoardState.open, label="Sprint board")
    yield Text(s.board.last, muted=True, size="sm")
    card = s.board.opened
    if card:
        with Dialog(open=BoardState.showing, title=card.title, description=card.description or "No description."):
            if card.badge:
                yield Badge(card.badge, tone=card.tone)


def kanban_readonly(s):
    yield Kanban(s.board.columns, label="Read-only board")


@docs("board", "Kanban")
def kanban(s):
    yield page(
        "Kanban",
        "Columns of cards. Drag with the mouse (neighbors make room) or use the keyboard: Space picks up and drops, "
        "the arrows move, Esc cancels, and each step is announced.",
        demo(
            kanban_basic,
            "Default",
            "`on_move` receives a `KanbanMove`; `move.apply(columns)` returns the new board. Click a card (or "
            "press Enter on it) and `on_open` receives the card: here it opens in a `Dialog`.",
        ),
        demo(kanban_readonly, "Read only", "Without `on_move` the cards cannot be dragged."),
        props={
            "columns": "List of `KanbanColumn(id, title, cards=[KanbanCard(id, title, ...)])`.",
            "on_move": "Handler `(state, move)`; Python checks ids and position against `columns`.",
            "on_open": "Handler `(state, card)` for a click or Enter on a card. With it, only Space picks a card up.",
            "filter": "Function `(card) -> bool` that hides cards without removing them from the data.",
            "label": "Board name for screen readers.",
        },
        also=("KanbanColumn", "KanbanCard", "KanbanMove"),
    )


# ---------------------------------------------------------------- Tour


def tour_basic(s):
    with Row(gap=3):
        yield Button("New card", icon="plus", key="tour-new")
        yield Badge("3 open", tone="secondary", key="tour-badge")
        yield Button("Filter", variant="outline", key="tour-filter")
        yield Button("Start the tour", variant="ghost", on_click=BoardState.start_tour)
    yield Tour(TOUR, step=BoardState.tour)


def tour_sides(s):
    with Row(justify="between"):
        yield Button("Left", variant="outline", key="tour-left")
        yield Button("Right", variant="outline", key="tour-right")
    yield Button("Start the tour", variant="ghost", on_click=BoardState.start_sides)
    yield Tour(TOUR_SIDES, step=s.board.sides, on_step=BoardState.go_sides, on_close=BoardState.end_sides)
    if s.board.done:
        yield Text("Tour finished or skipped.", muted=True, size="sm")


@docs("board", "Tour")
def tour(s):
    yield page(
        "Tour",
        "A guided tour: cuts out the step element, with a bubble holding title, text and navigation. "
        "Esc closes, the arrows navigate and focus stays trapped in the bubble.",
        demo(tour_basic, "Default", "`step=BoardState.tour` binds the field: the write is automatic."),
        demo(
            tour_sides,
            "With handlers",
            "`on_step` and `on_close` replace the write; `side` puts the bubble beside the target.",
            width=30,
        ),
        props={
            "steps": "List of `TourStep(target, title, text, side=)`; `target` is the element `key` (or id).",
            "step": "Step index in the state (a field or a value); `None` closes.",
            "on_step": "Handler `(state, index)`; validated against `steps`.",
            "on_close": "Handler `(state)` for Esc, Skip and Done.",
        },
        also=("TourStep",),
    )
