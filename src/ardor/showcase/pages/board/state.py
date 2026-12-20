"""The board group state: what its demos change."""

from __future__ import annotations

from ardor import KanbanCard, KanbanColumn, KanbanMove, Shape, State, toast

from .samples import SPRINT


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


DRAWING = (
    Shape("idea", "note", 120, 110, 170, 110, text="Idea: a whiteboard\nto think out loud", color="warning"),
    Shape("a", "rect", 380, 120, 150, 70, text="Input", color="primary", fill=True),
    Shape("b", "diamond", 600, 100, 150, 110, text="Valid?", color="info"),
    Shape("c", "ellipse", 840, 120, 130, 70, text="Save", color="success", fill=True),
    Shape("d", "rect", 600, 300, 150, 70, text="Error", color="destructive"),
    Shape("l1", "arrow", 530, 155, 70, 0),
    Shape("l2", "arrow", 750, 155, 90, 0, color="success"),
    Shape("l3", "arrow", 675, 210, 0, 90, color="destructive"),
    Shape("t", "text", 380, 320, 190, 42, text="Drag, resize,\ndouble-click to edit."),
    Shape("p", "pen", 160, 290, 140, 60, points=((0, 40), (30, 0), (60, 55), (90, 5), (140, 50)), color="primary"),
)


class WhiteboardState(State):
    shapes: tuple[Shape, ...] = DRAWING

    def clear(self) -> None:
        self.shapes = ()

    def reset(self) -> None:
        self.shapes = DRAWING
