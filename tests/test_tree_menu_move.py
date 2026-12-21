"""Tree: row menus (`menu`, `actions`), moving nodes (`on_move`, `TreeMove`) and the flush variant."""

from __future__ import annotations

from typing import Any

import pytest

from ardor import App, MenuItem, MenuSeparator, MenuSub, State, Tree, TreeItem, TreeMove
from ardor.testing import Tester

ITEMS = (
    TreeItem("src", "src", [TreeItem("app", "app.py"), TreeItem("lib", "lib", [TreeItem("util", "util.py")])]),
    TreeItem("docs", "docs"),
    TreeItem("seven", "seven"),
)
MENU = [MenuItem("Rename", key="rename"), MenuSeparator(), MenuItem("Delete", destructive=True)]


class Files(State):
    seen: tuple[str, ...] = ()
    moves: tuple[TreeMove, ...] = ()

    def menu(self, node: object, key: object) -> None:
        self.seen = (*self.seen, f"menu {node} {key}")

    def action(self, node: object, key: object) -> None:
        self.seen = (*self.seen, f"action {node} {key}")

    def move(self, move: TreeMove) -> None:
        self.moves = (*self.moves, move)


def per_row(item: TreeItem) -> list[MenuItem]:
    return [MenuItem("Open", key="open")] if not item.children else []


def view(s: Files):
    yield Tree(ITEMS, menu=MENU, on_menu=Files.menu, actions=per_row, on_action=Files.action, key="tree")
    yield Tree(ITEMS, on_move=Files.move, variant="flush", max_height=300, key="moving")


def make_tester() -> Tester[Files]:
    return Tester(App(Files(), view))


def test_menu_item_reaches_on_menu_with_the_node_id_and_the_item_key():
    t = make_tester()
    t.send("tree", "menu", ["app", "rename"])
    t.send("tree", "menu", ["seven", 2])  # no key=: the index
    assert t.state.seen == ("menu app rename", "menu seven 2")


@pytest.mark.parametrize(
    "bad", [["nope", "rename"], ["app", "nope"], ["app", 1], ["app", True], [["app"], "rename"], ["app"], None]
)
def test_menu_event_outside_the_rows_menu_is_refused(bad):
    t = make_tester()
    t.send("tree", "menu", bad)
    assert t.state.seen == ()


def test_a_menu_per_row_sends_each_rows_items_and_refuses_a_row_without_one():
    t = make_tester()
    nodes = t.find("tree").props["nodes"]
    assert nodes[0]["children"][0]["actions"][0]["text"] == "Open"
    assert "actions" not in nodes[0]  # src has children: no actions
    t.send("tree", "action", ["app", "open"])
    t.send("tree", "action", ["src", "open"])
    assert t.state.seen == ("action app open",)


def test_a_disabled_menu_item_is_refused():
    t = Tester(
        App(Files(), lambda s: Tree(ITEMS, menu=[MenuItem("Off", disabled=True)], on_menu=Files.menu, key="tree"))
    )
    t.send("tree", "menu", ["app", 0])
    assert t.state.seen == ()


def test_menu_items_with_their_own_handler_or_a_submenu_raise():
    with pytest.raises(TypeError, match="on_click"):
        Tree(ITEMS, menu=[MenuItem("x", on_click=Files.menu)], on_menu=Files.menu)
    with pytest.raises(TypeError, match="MenuSub"):
        Tree(ITEMS, menu=[MenuSub("x")], on_menu=Files.menu)


def test_a_menu_without_its_handler_raises():
    with pytest.raises(ValueError, match="on_menu"):
        Tree(ITEMS, menu=MENU)
    with pytest.raises(ValueError, match="on_action"):
        Tree(ITEMS, actions=MENU)


@pytest.mark.parametrize(
    ("data", "move"),
    [
        (["docs", "src", 0], TreeMove("docs", "src", 0)),  # into a branch, first
        (["app", None, 3], TreeMove("app", None, 3)),  # out to the top level, last
        (["src", None, 1], TreeMove("src", None, 1)),  # reorder among the top level
        (["util", "seven", 0], TreeMove("util", "seven", 0)),  # into a leaf: it becomes a branch
    ],
)
def test_move_reaches_on_move_as_a_tree_move(data, move):
    t = make_tester()
    t.send("moving", "move", data)
    assert t.state.moves == (move,)


@pytest.mark.parametrize(
    "bad",
    [
        ["src", "lib", 0],  # into its own descendant
        ["src", "src", 0],  # into itself
        ["docs", "src", 3],  # src has 2 children: 0 to 2
        ["docs", None, 3],  # the top level has 2 others: 0 to 2
        ["docs", None, -1],
        ["docs", None, True],
        ["nope", None, 0],
        ["docs", "nope", 0],
        ["docs", 7, 0],  # the page sends keys as text
        ["docs", None],
        None,
    ],
)
def test_invalid_move_is_refused(bad):
    t = make_tester()
    t.send("moving", "move", bad)
    assert t.state.moves == ()


def test_tree_without_on_move_has_no_move_event_and_is_not_movable():
    t = make_tester()
    assert "move" not in t.find("tree").events
    assert "movable" not in t.find("tree").props
    assert t.find("moving").props["movable"] is True


def test_flush_variant_and_max_height_reach_the_page_and_card_stays_the_default():
    t = make_tester()
    assert (t.find("moving").props["variant"], t.find("moving").props["max_height"]) == ("flush", 300)
    assert "variant" not in t.find("tree").props
    ghost: Any = "ghost"
    with pytest.raises(ValueError, match="variant"):
        Tree(ITEMS, variant=ghost)


def test_apply_moves_the_item_with_its_children_and_keeps_the_rest():
    after = TreeMove("lib", None, 0).apply(ITEMS)
    assert [i.id for i in after] == ["lib", "src", "docs", "seven"]
    assert after[0].children[0].id == "util"
    assert [i.id for i in after[1].children] == ["app"]
    into = TreeMove("docs", "lib", 1).apply(ITEMS)
    assert [i.id for i in into[0].children[1].children] == ["util", "docs"]
    with pytest.raises(ValueError, match="no item"):
        TreeMove("nope", None, 0).apply(ITEMS)
