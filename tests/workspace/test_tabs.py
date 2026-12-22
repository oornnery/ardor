"""Workspace `on_new` and `WorkspaceTab(running=)`; Item `actions_on_hover`."""

from __future__ import annotations

from typing import Any

import pytest

from ardor import App, Button, Item, State, Text, Workspace, WorkspaceLayout, WorkspacePane, WorkspaceTab
from ardor.testing import Tester, iter_nodes

LAYOUT = WorkspaceLayout.flat([WorkspacePane(("a",), "a"), WorkspacePane(("b",), "b")])


class Runs(State):
    panes: tuple[int, ...] = ()

    def new(self, pane: int) -> None:
        self.panes = (*self.panes, pane)


NOT_A_BOOL: Any = 1
TWO_TABS = (WorkspaceTab("a", "A"), WorkspaceTab("b", "B"))


def make(on_new, tabs=TWO_TABS):
    def view(s: Runs):
        yield Workspace(LAYOUT, Text("a", key="a"), Text("b", key="b"), tabs=tabs, on_new=on_new, key="ws")

    return Tester(App(Runs(), view))


def panes(t: Tester):
    return [n for n in iter_nodes(t.tree) if n.kind == "workspace-pane"]


def test_on_new_draws_a_button_in_every_pane_and_gets_the_pane_number():
    t = make(Runs.new)
    assert all(p.props["new_label"] and p.props["new_icon"] for p in panes(t))
    t.send("ws", "new", 1)
    assert t.state.panes == (1,)


@pytest.mark.parametrize("bad", [2, -1, True, "0", None, 0.5])
def test_on_new_refuses_a_pane_that_does_not_exist(bad):
    t = make(Runs.new)
    t.send("ws", "new", bad)
    assert t.state.panes == ()


def test_no_on_new_means_no_button():
    t = make(None)
    assert all(p.props.get("new_label") is None for p in panes(t))


def test_a_running_tab_is_marked_and_wins_over_dirty():
    t = make(None, (WorkspaceTab("a", "A", dirty=True, running=True), WorkspaceTab("b", "B", dirty=True)))
    tabs = {tab["id"]: tab for p in panes(t) for tab in p.props["tabs"]}
    assert tabs["a"]["running"]
    assert tabs["a"]["dirty"]
    assert "running" not in tabs["b"]


def test_item_actions_on_hover_is_a_prop_and_must_be_a_bool():
    def view(s):
        yield Item(title="x", actions=[Button("Open")], actions_on_hover=True, key="i")

    t = Tester(App(State(), view))
    assert next(n for n in iter_nodes(t.tree) if n.kind == "item").props["actions_on_hover"] is True
    with pytest.raises(ValueError, match="actions_on_hover"):
        Item(title="x", actions_on_hover=NOT_A_BOOL)
