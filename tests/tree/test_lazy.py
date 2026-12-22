"""Tree: lazy children, a loading row and an icon per item."""

from __future__ import annotations

import pytest

from ardor import App, State, Tree, TreeItem, TreeMove
from ardor.testing import Tester


class Files(State):
    opened: tuple[str, ...] = ()
    loading: bool = False

    def toggle(self, node: str, open_: bool) -> None:
        self.opened = (node,) if open_ else ()
        self.loading = open_


def view(s):
    folder = TreeItem("src", "src", icon="folder", has_children=True, loading=s.loading)
    yield Tree([folder], expanded=Files.opened, on_toggle=Files.toggle, key="tree")


def test_item_without_children_but_has_children_marks_lazy():
    assert TreeItem("a", "a", has_children=True).to_json()["lazy"] is True
    assert "lazy" not in TreeItem("a", "a").to_json()


def test_toggle_reaches_the_app_for_a_lazy_folder():
    t = Tester(App(Files(), view))
    t.send("tree", "toggle", ["src", True])
    assert t.state.opened == ("src",)
    assert t.state.loading is True


def test_loading_item_sends_the_loading_flag():
    t = Tester(App(Files(), view))
    assert "loading" not in t.find("tree").props["nodes"][0]
    t.send("tree", "toggle", ["src", True])
    assert t.find("tree").props["nodes"][0]["loading"] is True


def test_icon_is_sent_as_svg_and_unknown_icon_raises():
    assert TreeItem("a", "a", icon="folder").to_json()["icon"].startswith("<")
    with pytest.raises(KeyError):
        TreeItem("a", "a", icon="no-such-icon").to_json()


class Inner(State):
    seen: tuple[str, ...] = ()

    def toggle(self, node: str, open_: bool) -> None:
        self.seen = (*self.seen, f"{node}:{open_}")


class Root(State):
    inner: Inner = Inner()


def sub_view(s):
    yield Tree([TreeItem("a", "a", has_children=True)], on_toggle=Inner.toggle, key="tree")


def test_toggle_handler_of_a_sub_state_runs_on_that_sub_state():
    t = Tester(App(Root(), sub_view))
    t.send("tree", "toggle", ["a", True])
    assert t.state.inner.seen == ("a:True",)


LAZY = (TreeItem("docs", "docs", has_children=True), TreeItem("src", "src", [TreeItem("app", "app.py")]))


class Mover(State):
    moves: tuple[TreeMove, ...] = ()

    def move(self, move: TreeMove) -> None:
        self.moves = (*self.moves, move)


def test_a_move_into_an_unloaded_lazy_branch_has_index_none_and_apply_puts_it_at_the_end():
    t = Tester(App(Mover(), lambda s: Tree(LAZY, on_move=Mover.move, key="tree")))
    t.send("tree", "move", ["app", "docs", None])
    t.send("tree", "move", ["app", "src", None])  # src's children are loaded: the page sends a number
    t.send("tree", "move", ["docs", None, None])
    assert t.state.moves == (TreeMove("app", "docs", None),)
    after = TreeMove("docs", "src", None).apply(LAZY)
    assert [i.id for i in after[0].children] == ["app", "docs"]
