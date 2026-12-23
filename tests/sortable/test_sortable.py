"""Sortable: items in their boxes, checked moves between containers and into nested ones, `SortMove.apply`."""

from dataclasses import field

import pytest

from ardor import App, Button, Card, Column, Sortable, SortMove, State, Text, lazy
from ardor.testing import Tester


class Board(State):
    lists: dict[str, tuple[str, ...]] = field(
        default_factory=lambda: {"todo": ("a", "b"), "b": ("b1",), "done": (), "other": ("z",)}
    )
    moves: tuple[SortMove, ...] = ()

    def move(self, move: SortMove) -> None:
        self.moves = (*self.moves, move)
        self.lists = move.apply(self.lists)


def column(s: Board, key: str, group: str | None = "board"):
    with Sortable(key=key, group=group, on_move=Board.move):
        for name in s.lists[key]:
            with Card(key=name):
                yield Text(name)
                if name == "b":
                    yield column(s, "b")


def view(s: Board):
    with Column():
        yield column(s, "todo")
        yield column(s, "done")
        yield column(s, "other", None)


def open_app() -> Tester:
    return Tester(App(Board(), view))


def container(t: Tester, key: str) -> Sortable:
    from ardor.tree import iter_nodes

    return next(n for n in iter_nodes(t.tree) if isinstance(n, Sortable) and n.key == key)


def test_keyed_children_get_an_item_and_the_others_stay_as_they_are():
    node = Sortable(Card(key=1), Button("Add"), key="list", on_move=Board.move)
    assert [c.kind for c in node.children] == ["sortable-item", "button"]
    assert node.children[0].props["item"] == "1"
    assert node.children[0].children[0].key == 1


@pytest.mark.parametrize(
    ("to", "data", "move", "lists"),
    [
        ("todo", ["a", "b", "after"], ("a", "b", "after"), {"todo": ("b", "a")}),
        ("done", ["a", None, "into"], ("a", "done", "into"), {"todo": ("b",), "done": ("a",)}),
        ("b", ["a", "b1", "before"], ("a", "b1", "before"), {"todo": ("b",), "b": ("a", "b1")}),
        ("todo", ["b1", "a", "before"], ("b1", "a", "before"), {"todo": ("b1", "a", "b"), "b": ()}),
    ],
)
def test_a_move_reaches_the_handler_and_changes_the_order(to, data, move, lists):
    t = open_app()
    before = t.state.lists
    t.send(container(t, to), "move", data)
    assert t.state.moves == (move,)
    assert t.state.lists == before | lists


@pytest.mark.parametrize(
    ("to", "data"),
    [
        ("todo", ["nope", "a", "before"]),
        ("todo", ["a", "nope", "before"]),
        ("todo", ["a", "a", "before"]),
        ("todo", ["a", "b1", "before"]),  # b1 is in another container: the event goes to that one
        ("todo", ["z", "a", "before"]),  # not in the group
        ("done", ["z", None, "into"]),
        ("b", ["b", "b1", "before"]),  # b inside itself
        ("todo", ["a", "b", "beside"]),
        ("todo", ["a", None, "before"]),
        ("todo", ["a", "b", "into"]),
        ("todo", ["a", ["b"], "after"]),
        ("todo", "a"),
        ("todo", None),
    ],
)
def test_a_move_that_cannot_be_is_refused(to, data):
    t = open_app()
    before = t.state
    t.send(container(t, to), "move", data)
    assert t.state == before


def test_a_container_kept_by_lazy_sees_the_items_that_came_later():
    class Late(State):
        names: tuple[str, ...] = ("a",)
        seen: tuple[SortMove, ...] = ()

        def add(self) -> None:
            self.names = (*self.names, "new")

        def move(self, move: SortMove) -> None:
            self.seen = (*self.seen, move)

    def still():
        yield Sortable(key="still", group="g", on_move=Late.move)

    def page(s: Late):
        yield lazy(still)
        yield Sortable(*(Text(n, key=n) for n in s.names), key="list", group="g", on_move=Late.move)
        yield Button("Add", on_click=Late.add)

    t = Tester(App(Late(), page))
    t.click("Add")
    t.send("still", "move", ["new", None, "into"])
    assert t.state.seen == (("new", "still", "into"),)


def test_a_key_repeated_in_the_group_is_an_error():
    def page(_s: Board):
        for key in ("one", "two"):
            yield Sortable(Text("x", key="same"), key=key, group="g", on_move=Board.move)

    t = Tester(App(Board(), page))
    t.send("two", "move", ["same", None, "into"])
    assert t.state.moves == ()


def test_apply_refuses_what_is_not_in_the_lists():
    lists = {"one": (1, 2), "two": ()}
    assert SortMove(1, 2, "after").apply(lists) == {"one": (2, 1), "two": ()}
    assert SortMove(1, "two", "into").apply(lists) == {"one": (2,), "two": (1,)}
    for move in (SortMove(9, 2, "after"), SortMove(1, 9, "after"), SortMove(1, "nope", "into")):
        with pytest.raises(ValueError, match="SortMove"):
            move.apply(lists)
