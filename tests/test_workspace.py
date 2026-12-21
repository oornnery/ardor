"""Workspace: layout validation, the open, close and split helpers, and handlers that only see valid layouts."""

from dataclasses import replace
from typing import Any

import pytest

from ardor import (
    App,
    State,
    Text,
    Workspace,
    WorkspaceLayout,
    WorkspacePane,
    WorkspaceTab,
    close_doc,
    open_doc,
    split,
)
from ardor.components.workspace import MAX_PANES, check_layout
from ardor.testing import Tester, iter_nodes

TABS = (
    WorkspaceTab("a", "Notes"),
    WorkspaceTab("b", "Data", dirty=True),
    WorkspaceTab("c", "Chart", closable=False),
    WorkspaceTab("d", "Extra"),
    WorkspaceTab("e", "More"),
    WorkspaceTab("f", "Last"),
)
DIAGONAL: Any = "diagonal"
KNOWN = {t.id for t in TABS}
TWO = WorkspaceLayout((WorkspacePane(("a", "b"), "a"), WorkspacePane(("c",), "c")))


def ids(layout: WorkspaceLayout) -> list[list[str]]:
    return [list(p.tabs) for p in layout.panes]


# ---------------------------------------------------------------- helpers


def test_open_doc_activates_an_open_tab_where_it_is():
    out = open_doc(TWO, "b")
    assert ids(out) == [["a", "b"], ["c"]]
    assert [p.active for p in out.panes] == ["b", "c"]


def test_open_doc_adds_a_closed_tab_to_the_first_pane_and_shows_it():
    out = open_doc(TWO, "d")
    assert ids(out) == [["a", "b", "d"], ["c"]]
    assert out.panes[0].active == "d"


def test_open_doc_makes_the_first_pane_of_an_empty_layout():
    assert open_doc(WorkspaceLayout(), "a").panes == (WorkspacePane(("a",), "a"),)


def test_close_doc_shows_the_neighbor_of_the_active_tab():
    layout = WorkspaceLayout((WorkspacePane(("a", "b", "d"), "b"),))
    assert close_doc(layout, "b").panes[0] == WorkspacePane(("a", "d"), "d")
    assert close_doc(layout, "d").panes[0] == WorkspacePane(("a", "b"), "b")
    assert close_doc(layout, "a").panes[0] == WorkspacePane(("b", "d"), "b")


def test_closing_the_last_tab_of_a_pane_removes_the_pane_and_resets_sizes():
    layout = replace(TWO, sizes=(70.0, 30.0))
    out = close_doc(layout, "c")
    assert ids(out) == [["a", "b"]]
    assert out.sizes == ()


def test_close_doc_ignores_a_doc_that_is_not_open():
    assert close_doc(TWO, "d") is TWO


def test_split_moves_the_tab_into_a_new_pane_after_its_own():
    out = split(TWO, "b", "vertical")
    assert ids(out) == [["a"], ["b"], ["c"]]
    assert out.direction == "vertical"
    assert [p.active for p in out.panes] == ["a", "b", "c"]


def test_split_of_a_pane_with_one_tab_changes_nothing():
    assert split(TWO, "c", "vertical") is TWO


def test_split_refuses_unknown_docs_directions_and_too_many_panes():
    with pytest.raises(ValueError, match="not open"):
        split(TWO, "d", "horizontal")
    diagonal: Any = "diagonal"
    with pytest.raises(ValueError, match="direction"):
        split(TWO, "a", diagonal)
    full = WorkspaceLayout(tuple(WorkspacePane((x, "z" + x), x) for x in "abcd"[:MAX_PANES]))
    with pytest.raises(ValueError, match="at most"):
        split(full, "a", "horizontal")


# ---------------------------------------------------------------- validation


@pytest.mark.parametrize(
    "layout",
    [
        WorkspaceLayout((WorkspacePane(("a", "zzz"), "a"),)),  # unknown doc
        WorkspaceLayout((WorkspacePane(("a",), "a"), WorkspacePane(("a",), "a"))),  # twice across panes
        WorkspaceLayout((WorkspacePane(("a", "a"), "a"),)),  # twice in a pane
        WorkspaceLayout((WorkspacePane(("a", "b"), "c"),)),  # active outside its pane
        WorkspaceLayout((WorkspacePane((), ""),)),  # empty pane
        WorkspaceLayout(tuple(WorkspacePane((x,), x) for x in "abcdef"[: MAX_PANES + 1])),  # too many panes
        replace(TWO, sizes=(50.0,)),  # one size per pane
        replace(TWO, sizes=(float("nan"), 100.0)),
        replace(TWO, sizes=(float("inf"), 1.0)),
        replace(TWO, sizes=(60.0, 60.0)),  # does not add up
        replace(TWO, sizes=(2.0, 98.0)),  # under the minimum
        replace(TWO, direction=DIAGONAL),
    ],
)
def test_bad_layouts_are_refused(layout):
    with pytest.raises(ValueError, match="Workspace"):
        check_layout(layout, KNOWN)


def test_a_sound_layout_passes():
    layout = replace(TWO, sizes=(40.0, 60.0), direction="vertical")
    assert check_layout(layout, KNOWN) is layout


def test_workspace_refuses_a_bad_layout_and_children_without_key():
    with pytest.raises(ValueError, match="Workspace"):
        Workspace(WorkspaceLayout((WorkspacePane(("zzz",), "zzz"),)), tabs=TABS)
    with pytest.raises(TypeError, match="key"):
        Workspace(TWO, Text("x"), tabs=TABS)


# ---------------------------------------------------------------- the component


class Docs(State):
    layout: WorkspaceLayout = TWO
    seen: int = 0

    def change(self, layout: WorkspaceLayout) -> None:
        self.layout = layout
        self.seen += 1


def view(s: Docs):
    yield Workspace(
        s.layout,
        Text("notes", key="a"),
        Text("data", key="b"),
        Text("chart", key="c"),
        tabs=TABS,
        on_change=Docs.change,
        key="ws",
    )


def wire(*panes) -> dict:
    return {"panes": [{"tabs": list(t), "active": a} for t, a in panes], "direction": "horizontal"}


def test_only_the_active_document_of_each_pane_is_in_the_tree():
    t = Tester(App(Docs(), view))
    panes = sorted((n for n in iter_nodes(t.tree) if n.kind == "workspace-pane"), key=lambda n: n.props["index"])
    assert [[c.key for c in p.children] for p in panes] == [["a"], ["c"]]
    assert [tab["title"] for tab in panes[0].props["tabs"]] == ["Notes", "Data"]
    assert panes[0].props["tabs"][1]["dirty"] is True
    assert panes[1].props["tabs"][0]["closable"] is False


def test_a_valid_layout_reaches_the_handler_with_the_sizes_kept():
    t = Tester(App(Docs(), view))
    resizable = next(n for n in iter_nodes(t.tree) if n.kind == "resizable")
    t.send(resizable, "change", [30.0, 70.0])
    t.send("ws", "change", wire((("b", "a"), "b"), (("c",), "c")))
    assert ids(t.state.layout) == [["b", "a"], ["c"]]
    assert t.state.layout.panes[0].active == "b"
    assert t.state.layout.sizes == (30.0, 70.0)


def test_moving_a_tab_to_the_other_pane_and_splitting_arrive_as_whole_layouts():
    t = Tester(App(Docs(), view))
    t.send("ws", "change", wire((("a",), "a"), (("c", "b"), "b")))
    assert ids(t.state.layout) == [["a"], ["c", "b"]]
    t.send("ws", "change", wire((("a",), "a"), (("c",), "c"), (("b",), "b")))
    assert len(t.state.layout.panes) == 3


@pytest.mark.parametrize(
    "bad",
    [
        wire((("a", "zzz"), "a")),  # unknown doc
        wire((("a",), "a"), (("a",), "a")),  # twice
        wire((("a", "b"), "c")),  # active not in its pane
        wire((("a", "b"), "a")),  # drops the tab that cannot close
        {"panes": "x", "direction": "horizontal"},
        {"panes": [{"tabs": "ab", "active": "a"}], "direction": "horizontal"},
        {"panes": [{"tabs": [["a"]], "active": "a"}], "direction": "horizontal"},
        {"panes": [{"tabs": ["a", "b"], "active": "a"}, {"tabs": ["c"], "active": "c"}], "direction": "up"},
        None,
        [],
    ],
)
def test_invalid_layouts_never_reach_the_handler(bad):
    t = Tester(App(Docs(), view))
    t.send("ws", "change", bad)
    assert t.state.seen == 0
    assert t.state.layout == TWO


def test_resizing_sends_the_whole_layout_with_valid_sizes_only():
    t = Tester(App(Docs(), view))
    resizable = next(n for n in iter_nodes(t.tree) if n.kind == "resizable")
    t.send(resizable, "change", [35.0, 65.0])
    assert t.state.layout.sizes == (35.0, 65.0)
    for bad in ([50.0], [float("nan"), 100.0], [1.0, 99.0], "50", None):
        t.send(resizable, "change", bad)
    assert t.state.layout.sizes == (35.0, 65.0)
    assert t.state.seen == 1


def test_without_on_change_the_workspace_is_read_only():
    t = Tester(App(Docs(), lambda s: Workspace(s.layout, Text("n", key="a"), tabs=TABS, key="ws")))
    assert all("editable" not in n.props for n in iter_nodes(t.tree) if n.kind == "workspace-pane")
    with pytest.raises(LookupError):
        t.send("ws", "change", wire((("a",), "a")))
