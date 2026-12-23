"""The Tour page."""

from __future__ import annotations

from ardor import Badge, Button, Row, Text, Tour, TourStep

from ...components import demo, page
from ...registry import docs
from .state import BoardState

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


def tour_basic(s):
    with Row(gap=3, wrap=True):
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
