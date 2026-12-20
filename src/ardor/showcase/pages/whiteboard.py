"""Whiteboard: an infinite whiteboard."""

from __future__ import annotations

from ardor import Button, Row, Shape, State, Text, Whiteboard

from ..kit import demo, page
from ..registry import docs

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


def board_basic(s):
    yield Whiteboard(WhiteboardState.shapes, height="26rem", key="wb-main")
    with Row(justify="between"):
        yield Text(f"{len(s.whiteboard.shapes)} shape(s) in the state", muted=True, size="sm")
        with Row(gap=2):
            yield Button("Reset", variant="outline", size="sm", on_click=WhiteboardState.reset)
            yield Button("Clear", variant="outline", size="sm", on_click=WhiteboardState.clear)


def board_readonly(s):
    yield Whiteboard(s.whiteboard.shapes, readonly=True, grid=False, height="15rem", label="Read-only board")


@docs("board", "Whiteboard")
def whiteboard(s):
    yield page(
        "Whiteboard",
        "An infinite whiteboard to draw on: shapes, arrows, freehand, text and sticky notes. Pan and zoom are "
        "local to the page; the shapes go to the state when you release the pointer.",
        demo(
            board_basic,
            "Board",
            "Top bar: V selects, H is the hand, R rectangle, O ellipse, D diamond, L line, A arrow, P pen, "
            "T text, N note, E eraser. Ctrl+wheel zooms at the cursor; the hand, Space+drag or the middle button "
            "pan. Arrows move (Shift = more), Delete removes, Ctrl+D duplicates, Ctrl+A selects all, Ctrl+Z undoes.",
        ),
        demo(
            board_readonly, "Read-only", "`readonly=True` allows only pan and zoom; this one mirrors the board above."
        ),
        props={
            "shapes": "Tuple of `Shape` (a state field, which writes itself) or a fixed value with `on_change`.",
            "on_change": "Handler `(state, shapes)` with the whole validated list, on pointer release.",
            "tool": "Initial tool: select, hand, rect, ellipse, diamond, line, arrow, pen, text, note, eraser.",
            "readonly": "`True` allows only pan and zoom.",
            "grid": "`False` removes the dot grid.",
            "height": "Board height.",
            "label": "Board name for screen readers.",
        },
        also=("Shape",),
    )
