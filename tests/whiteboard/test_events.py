"""Whiteboard: the selection, the view and the open edit the page tells, the starting view and `whiteboard_goto`."""

from typing import Any, cast

import pytest

from ardor import App, BoardView, Shape, State, Whiteboard, whiteboard_goto
from ardor.testing import Tester


class Board(State):
    shapes: tuple[Shape, ...] = (Shape("a", "rect"), Shape("b", "rect"), Shape("c", "rect"))
    ids: tuple[str, ...] = ()
    at: BoardView = BoardView(10, 20, 2)
    editing: bool = False

    def select(self, ids: tuple[str, ...]) -> None:
        self.ids = ids

    def look(self, view: BoardView) -> None:
        self.at = view

    def edit(self, editing: bool) -> None:
        self.editing = editing


def view(s: Board):
    yield Whiteboard(
        Board.shapes,
        on_select=Board.select,
        on_view=Board.look,
        on_edit=Board.edit,
        view=s.at,
        height="20rem",
        key="wb",
    )


def make() -> Tester:
    return Tester(App(Board(), view))


def test_the_selection_comes_in_board_order_without_shapes_the_app_removed():
    t = make()
    t.send("wb", "select", ["c", "gone", "a"])
    assert t.state.ids == ("a", "c")


def test_the_view_and_the_open_edit_reach_the_handlers():
    t = make()
    assert t.find("wb").props["view"] == [10, 20, 2]
    t.send("wb", "view", [-5.5, 0, 0.5])
    t.send("wb", "edit", True)
    assert (t.state.at, t.state.editing) == (BoardView(-5.5, 0, 0.5), True)


@pytest.mark.parametrize(
    ("event", "data"),
    [
        ("select", "a"),
        ("select", [1]),
        ("view", [0, 0]),
        ("view", [0, 0, 9]),
        ("view", [0, float("nan"), 1]),
        ("view", ["0", 0, 1]),
        ("edit", 1),
    ],
)
def test_what_the_page_may_not_send_is_refused(event, data):
    t = make()
    t.send("wb", event, data)
    assert (t.state.ids, t.state.at, t.state.editing) == ((), BoardView(10, 20, 2), False)


def test_a_bad_starting_view_and_a_bad_goto_raise():
    with pytest.raises(ValueError, match="zoom"):
        Whiteboard((), view=BoardView(0, 0, 0))
    with pytest.raises(ValueError, match="shape_id"):
        whiteboard_goto("wb", cast("Any", None))
    with pytest.raises(RuntimeError, match="inside a handler"):
        whiteboard_goto("wb", "a")
