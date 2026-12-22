"""Whiteboard: shapes validated in Python, a bound field writes by itself, on_change receives the already clean list."""

import pytest

from ardor import App, Shape, State, Whiteboard
from ardor.components.whiteboard.whiteboard import MAX_POINTS, MAX_SHAPES, MAX_TEXT, MAX_TOTAL_POINTS
from ardor.testing import Tester

from .wire import wire

BOX = {"id": "a", "type": "rect", "x": 10, "y": 20, "w": 100, "h": 50, "points": [], "text": "oi", "color": "primary"}


class Board(State):
    shapes: tuple[Shape, ...] = (Shape("a", "rect", 0, 0, 10, 10),)
    other: tuple[Shape, ...] = ()
    calls: int = 0

    def draw(self, shapes: tuple[Shape, ...]) -> None:
        self.other = shapes
        self.calls += 1


def view(s: Board):
    yield Whiteboard(Board.shapes, key="bound")
    yield Whiteboard(s.other, on_change=Board.draw, key="manual")
    yield Whiteboard(s.shapes, readonly=True, key="fixed")


def make() -> Tester:
    return Tester(App(Board(), view))


def test_bound_field_is_written_as_shapes():
    t = make()
    pen = {"id": "p", "type": "pen", "x": 0, "y": 0, "w": 5, "h": 5, "points": [[0, 0], [5, 5]]}
    t.send("bound", "change", wire([BOX, pen]))
    assert t.state.shapes == (
        Shape("a", "rect", 10, 20, 100, 50, text="oi", color="primary"),
        Shape("p", "pen", 0, 0, 5, 5, points=((0, 0), (5, 5))),
    )


def test_on_change_gets_the_clean_list_instead_of_the_setter():
    t = make()
    t.send("manual", "change", wire([BOX]))
    assert t.state.calls == 1
    assert t.state.other == (Shape("a", "rect", 10, 20, 100, 50, text="oi", color="primary"),)
    assert t.state.shapes[0].w == 10  # the bound field did not change


def test_empty_list_clears_the_board():
    t = make()
    t.send("bound", "change", wire([]))
    assert t.state.shapes == ()


@pytest.mark.parametrize(
    "bad",
    [
        "x",
        None,
        [1],
        [{**BOX, "type": "estrela"}],
        [{**BOX, "color": "rosa"}],
        [{**BOX, "x": float("inf")}],
        [{**BOX, "x": float("nan")}],
        [{**BOX, "w": 10**9}],
        [{**BOX, "x": True}],
        [{**BOX, "x": 10**400}],  # `math.isfinite` would overflow
        [{**BOX, "x": -(10**400)}],
        [{**BOX, "type": "pen", "points": [[10**400, 0]]}],
        [{"type": "rect"}],  # no id: TypeError becomes ValueError
        [{"id": "a"}],
        [{**BOX, "x": "10"}],
        [{**BOX, "id": ""}],
        [{**BOX, "id": 7}],
        [{**BOX, "id": "x" * 65}],
        [{**BOX, "text": "a" * (MAX_TEXT + 1)}],
        [{**BOX, "text": 5}],
        [{**BOX, "fill": "sim"}],
        [{**BOX, "extra": 1}],
        [{**BOX, "points": [[0, 0]]}],  # point outside the free stroke
        [{**BOX, "type": "pen", "points": [[0]]}],
        [{**BOX, "type": "pen", "points": [[0, "a"]]}],
        [{**BOX, "type": "pen", "points": [[0, 0]] * (MAX_POINTS + 1)}],
        [BOX, BOX],  # repeated id
        [{**BOX, "id": str(i)} for i in range(MAX_SHAPES + 1)],
    ],
)
def test_invalid_shapes_are_refused_and_change_nothing(bad):
    t = make()
    before = t.state.shapes
    t.send("bound", "change", wire(bad) if isinstance(bad, list) else bad)
    assert t.state.shapes == before


def test_total_points_are_capped_across_the_board():
    t = make()
    per = MAX_TOTAL_POINTS // MAX_POINTS
    pens = [{**BOX, "id": f"p{i}", "type": "pen", "points": [[0, 0]] * MAX_POINTS} for i in range(per)]
    t.send("bound", "change", wire(pens))
    assert sum(len(s.points) for s in t.state.shapes) == MAX_TOTAL_POINTS
    t.send("bound", "change", wire([*pens, {**BOX, "id": "extra", "type": "pen", "points": [[0, 0]]}]))
    assert len(t.state.shapes) == per  # the list with 1 extra point was rejected whole
    with pytest.raises(ValueError, match="points"):
        Whiteboard(tuple(Shape(f"q{i}", "pen", points=((0, 0),) * MAX_POINTS) for i in range(per + 1)))


def test_text_stays_text_and_the_limits_are_inclusive():
    t = make()
    text = "<img src=x onerror=alert(1)>" + "a" * (MAX_TEXT - 28)
    t.send("bound", "change", wire([{**BOX, "text": text}]))
    assert t.state.shapes[0].text == text
    pen = {**BOX, "id": "p", "type": "pen", "points": [[0, 0]] * MAX_POINTS}
    t.send("bound", "change", wire([pen]))
    assert len(t.state.shapes[0].points) == MAX_POINTS


@pytest.mark.parametrize("bad_tool", ["martelo"])
def test_shape_validates_itself_and_the_tool_and_ids(bad_tool):
    with pytest.raises(ValueError, match="color"):
        Shape("a", "rect", color="nenhuma")
    with pytest.raises(ValueError, match="tool"):
        Whiteboard((), tool=bad_tool)
    with pytest.raises(ValueError, match="unique"):
        Whiteboard((Shape("a", "rect"), Shape("a", "ellipse")))
    with pytest.raises(ValueError, match="Shape"):
        Whiteboard(({"id": "a"},))


def test_node_carries_shapes_tool_and_flags():
    node = Whiteboard((Shape("a", "arrow", 1, 2, -3, 4),), tool="pen", readonly=True, grid=False)
    p = node.props
    assert p["shapes"][0]["w"] == -3
    assert p["shapes"][0]["points"] == []
    assert (p["tool"], p["readonly"], p["grid"]) == ("pen", True, False)
    assert "change" in make().find("bound").events
    assert "change" not in make().find("fixed").events
