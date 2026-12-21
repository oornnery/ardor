"""Workspace: layout validation, the open, close and split helpers, and handlers that only see valid layouts."""

from typing import Any

import pytest

from ardor import (
    App,
    State,
    Text,
    Workspace,
    WorkspaceLayout,
    WorkspacePane,
    WorkspaceSplit,
    WorkspaceTab,
    close_doc,
    open_doc,
    split,
)
from ardor.components.workspace_tree import MAX_DEPTH, MAX_PANES, check_layout, with_sizes
from ardor.testing import Tester, iter_nodes

TABS = tuple(
    [
        WorkspaceTab("a", "Notes"),
        WorkspaceTab("b", "Data", dirty=True),
        WorkspaceTab("c", "Chart", closable=False),
    ]
    + [WorkspaceTab(x, x.upper()) for x in "defghijk"]
)
DIAGONAL: Any = "diagonal"
KNOWN = {t.id for t in TABS}
H, V = "horizontal", "vertical"
ABC = "abcdefgh"
TWO = WorkspaceLayout.flat([WorkspacePane(("a", "b"), "a"), WorkspacePane(("c",), "c")])
# a | (c over d)
NEST = WorkspaceLayout(
    WorkspaceSplit(
        H, (WorkspacePane(("a", "b"), "a"), WorkspaceSplit(V, (WorkspacePane(("c",), "c"), WorkspacePane(("d",), "d"))))
    )
)


def ids(layout: WorkspaceLayout) -> list[list[str]]:
    return [list(p.tabs) for p in layout.panes]


def pane_of(*tabs: str) -> WorkspacePane:
    return WorkspacePane(tabs, tabs[0])


def sizes_at(layout: WorkspaceLayout, *path: int) -> tuple[float, ...]:
    """The sizes of the split at `path` (child indexes from the root)."""
    node = layout.root
    for i in path:
        assert isinstance(node, WorkspaceSplit)
        node = node.children[i]
    assert isinstance(node, WorkspaceSplit)
    return node.sizes


def kids(layout: WorkspaceLayout) -> tuple[Any, ...]:
    assert isinstance(layout.root, WorkspaceSplit)
    return layout.root.children


def shape(node) -> Any:
    """The tree as nested lists: a split is `[direction, child, ...]`, a pane its tabs joined."""
    if isinstance(node, WorkspaceSplit):
        return [node.direction[0], *map(shape, node.children)]
    return "".join(node.tabs)


# ---------------------------------------------------------------- the shape of a layout


def test_flat_builds_a_row_a_column_a_single_pane_or_nothing():
    assert shape(TWO.root) == ["h", "ab", "c"]
    assert shape(WorkspaceLayout.flat([(("a",), "a"), (("b",), "b")], V).root) == ["v", "a", "b"]
    assert WorkspaceLayout.flat([(("a",), "a")]).root == WorkspacePane(("a",), "a")
    assert WorkspaceLayout.flat().root is None


def test_panes_come_in_reading_order():
    assert ids(NEST) == [["a", "b"], ["c"], ["d"]]
    assert WorkspaceLayout().panes == ()


# ---------------------------------------------------------------- helpers


def test_open_doc_activates_an_open_tab_where_it_is():
    out = open_doc(NEST, "d")
    assert ids(out) == ids(NEST)
    assert [p.active for p in out.panes] == ["a", "c", "d"]
    assert [p.active for p in open_doc(NEST, "b").panes] == ["b", "c", "d"]


def test_open_doc_adds_a_closed_tab_to_the_first_pane_or_to_the_one_asked_for():
    out = open_doc(NEST, "e")
    assert ids(out) == [["a", "b", "e"], ["c"], ["d"]]
    assert out.panes[0].active == "e"
    assert ids(open_doc(NEST, "e", pane=2)) == [["a", "b"], ["c"], ["d", "e"]]
    with pytest.raises(ValueError, match="pane"):
        open_doc(NEST, "e", pane=3)


def test_open_doc_makes_the_first_pane_of_an_empty_layout():
    assert open_doc(WorkspaceLayout(), "a").root == WorkspacePane(("a",), "a")


def test_close_doc_shows_the_neighbor_of_the_active_tab():
    layout = WorkspaceLayout(WorkspacePane(("a", "b", "d"), "b"))
    assert close_doc(layout, "b").root == WorkspacePane(("a", "d"), "d")
    assert close_doc(layout, "d").root == WorkspacePane(("a", "b"), "b")
    assert close_doc(layout, "a").root == WorkspacePane(("b", "d"), "b")


def test_closing_the_last_tab_of_a_pane_removes_it_and_a_split_with_one_child_collapses():
    out = close_doc(NEST, "d")
    assert shape(out.root) == ["h", "ab", "c"]
    assert shape(close_doc(out, "c").root) == "ab"
    assert close_doc(close_doc(out, "c"), "a").root == WorkspacePane(("b",), "b")
    assert close_doc(WorkspaceLayout(WorkspacePane(("a",), "a")), "a").root is None


def test_a_collapsed_split_merges_into_a_parent_that_lies_the_same_way():
    deep = WorkspaceLayout(
        WorkspaceSplit(
            H,
            (
                WorkspacePane(("a",), "a"),
                WorkspaceSplit(V, (WorkspaceSplit(H, (pane_of("b"), pane_of("c"))), pane_of("d"))),
            ),
        )
    )
    assert shape(close_doc(deep, "d").root) == ["h", "a", "b", "c"]


def test_sizes_survive_a_close_that_keeps_the_children_and_reset_when_they_change():
    sized = WorkspaceLayout(
        WorkspaceSplit(H, (WorkspacePane(("a", "b"), "a"), WorkspacePane(("c",), "c")), (70.0, 30.0))
    )
    assert sizes_at(close_doc(sized, "b")) == (70.0, 30.0)
    assert close_doc(sized, "c").root == WorkspacePane(("a", "b"), "a")
    three = WorkspaceLayout.flat([(("a",), "a"), (("b",), "b"), (("c",), "c")], H, (20.0, 30.0, 50.0))
    assert sizes_at(close_doc(three, "b")) == ()


def test_close_doc_ignores_a_doc_that_is_not_open():
    assert close_doc(TWO, "e") is TWO


def test_split_down_splits_only_its_own_pane():
    out = split(TWO, "b", V)
    assert shape(out.root) == ["h", ["v", "a", "b"], "c"]
    assert [p.active for p in out.panes] == ["a", "b", "c"]


def test_split_in_the_direction_of_the_parent_puts_the_new_pane_next_to_it():
    out = split(TWO, "b", H)
    assert shape(out.root) == ["h", "a", "b", "c"]
    assert sizes_at(out) == ()


def test_split_of_a_nested_pane_leaves_the_rest_of_the_tree_alone():
    out = split(NEST, "b", V)
    assert shape(out.root) == ["h", ["v", "a", "b"], ["v", "c", "d"]]


def test_split_of_a_pane_with_one_tab_changes_nothing():
    assert split(TWO, "c", V) == TWO


def test_split_refuses_unknown_docs_directions_and_too_many_panes():
    with pytest.raises(ValueError, match="not open"):
        split(TWO, "e", H)
    with pytest.raises(ValueError, match="direction"):
        split(TWO, "a", DIAGONAL)
    full = WorkspaceLayout.flat([WorkspacePane((x, "z" + x), x) for x in "abcdefgh"[:MAX_PANES]])
    with pytest.raises(ValueError, match="at most"):
        split(full, "a", H)


def test_with_sizes_reaches_a_split_by_its_path():
    out = with_sizes(NEST, (1,), (25.0, 75.0))
    assert sizes_at(out, 1) == (25.0, 75.0)
    assert sizes_at(out) == ()


# ---------------------------------------------------------------- validation


def chain(depth: int) -> WorkspaceSplit:
    """`depth` splits inside each other, alternating direction, each with a pane beside the next split."""
    node: Any = WorkspacePane(("k",), "k")
    for i in range(depth):
        node = WorkspaceSplit(H if i % 2 else V, (WorkspacePane((ABC[i],), ABC[i]), node))
    return node


@pytest.mark.parametrize(
    "layout",
    [
        WorkspaceLayout(WorkspacePane(("a", "zzz"), "a")),  # unknown doc
        WorkspaceLayout.flat([(("a",), "a"), (("a",), "a")]),  # twice across panes
        WorkspaceLayout(WorkspacePane(("a", "a"), "a")),  # twice in a pane
        WorkspaceLayout(WorkspaceSplit(H, (kids(NEST)[0], WorkspaceSplit(V, (pane_of("c", "a"), pane_of("d")))))),
        WorkspaceLayout(WorkspacePane(("a", "b"), "c")),  # active outside its pane
        WorkspaceLayout(WorkspacePane((), "")),  # empty pane
        WorkspaceLayout(WorkspaceSplit(H, (pane_of("a"),))),  # a split with one child
        WorkspaceLayout(WorkspaceSplit(H, ())),  # a split with none
        WorkspaceLayout(WorkspaceSplit(DIAGONAL, (pane_of("a"), pane_of("b")))),
        WorkspaceLayout.flat([((x,), x) for x in "abcdefghi"[: MAX_PANES + 1]]),  # too many panes
        WorkspaceLayout(chain(MAX_DEPTH + 1)),  # too deep
        WorkspaceLayout(WorkspaceSplit(H, (WorkspacePane(("a",), "a"), WorkspacePane(("b",), "b")), (50.0,))),
        WorkspaceLayout.flat([(("a",), "a"), (("b",), "b")], H, (float("nan"), 100.0)),
        WorkspaceLayout.flat([(("a",), "a"), (("b",), "b")], H, (float("inf"), 1.0)),
        WorkspaceLayout.flat([(("a",), "a"), (("b",), "b")], H, (60.0, 60.0)),  # does not add up
        WorkspaceLayout.flat([(("a",), "a"), (("b",), "b")], H, (2.0, 98.0)),  # under the minimum
        WorkspaceLayout(
            WorkspaceSplit(
                H,
                (
                    WorkspacePane(("a",), "a"),
                    WorkspaceSplit(V, (WorkspacePane(("b",), "b"), WorkspacePane(("d",), "d")), (0.0, 100.0)),
                ),
            )
        ),
    ],
)
def test_bad_layouts_are_refused(layout):
    with pytest.raises(ValueError, match="Workspace"):
        check_layout(layout, KNOWN)


def test_sound_layouts_pass_at_the_caps():
    assert check_layout(WorkspaceLayout(), KNOWN).root is None
    sized = WorkspaceLayout.flat([(("a",), "a"), (("b",), "b")], V, (40.0, 60.0))
    assert check_layout(sized, KNOWN) is sized
    assert check_layout(NEST, KNOWN) is NEST
    assert check_layout(WorkspaceLayout(chain(MAX_DEPTH)), KNOWN)
    eight = WorkspaceLayout.flat([((x,), x) for x in "abcdefgh"[:MAX_PANES]])
    assert len(check_layout(eight, KNOWN).panes) == MAX_PANES


def test_workspace_refuses_a_bad_layout_and_children_without_key():
    with pytest.raises(ValueError, match="Workspace"):
        Workspace(WorkspaceLayout(WorkspacePane(("zzz",), "zzz")), tabs=TABS)
    with pytest.raises(TypeError, match="key"):
        Workspace(TWO, Text("x"), tabs=TABS)


# ---------------------------------------------------------------- the component


class Docs(State):
    layout: WorkspaceLayout = NEST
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
        Text("extra", key="d"),
        tabs=TABS,
        on_change=Docs.change,
        key="ws",
    )


def pane(*tabs: str, active: str | None = None) -> dict:
    return {"tabs": list(tabs), "active": active or tabs[0]}


def box(direction: str, *children: dict, sizes: tuple = ()) -> dict:
    return {"direction": direction, "children": list(children), "sizes": list(sizes)}


def wire(root: dict | None) -> dict:
    return {"root": root}


GOOD = wire(box(H, pane("a", "b"), box(V, pane("c"), pane("d"))))


def splits(t: Tester) -> dict[str, Any]:
    return {str(n.key): n for n in iter_nodes(t.tree) if n.kind == "resizable"}


def test_only_the_active_document_of_each_pane_is_in_the_tree():
    t = Tester(App(Docs(), view))
    panes = sorted((n for n in iter_nodes(t.tree) if n.kind == "workspace-pane"), key=lambda n: n.props["path"])
    assert [p.props["path"] for p in panes] == [[0], [1, 0], [1, 1]]
    assert [[c.children[0].key for c in p.children] for p in panes] == [["a"], ["c"], ["d"]]
    assert [tab["title"] for tab in panes[0].props["tabs"]] == ["Notes", "Data"]
    assert panes[0].props["tabs"][1]["dirty"] is True
    assert panes[1].props["tabs"][0]["closable"] is False


def test_splits_nest_as_resizables_with_their_direction_and_sizes():
    sized = WorkspaceLayout(WorkspaceSplit(H, (kids(NEST)[0], kids(NEST)[1]), (30.0, 70.0)))
    t = Tester(App(Docs(layout=sized), view))
    boxes = splits(t)
    assert sorted(boxes) == ["split", "split-1"]
    assert boxes["split"].props["orientation"] == "horizontal"
    assert boxes["split"].props["sizes"] == [30.0, 70.0]
    assert boxes["split-1"].props["orientation"] == "vertical"
    ws = next(n for n in iter_nodes(t.tree) if n.kind == "workspace")
    assert ws.props["layout"]["root"]["children"][1]["direction"] == "vertical"


def test_a_valid_layout_reaches_the_handler():
    t = Tester(App(Docs(), view))
    t.send("ws", "change", wire(box(H, pane("b", "a"), box(V, pane("c"), pane("d")), sizes=(30.0, 70.0))))
    assert shape(t.state.layout.root) == ["h", "ba", ["v", "c", "d"]]
    assert sizes_at(t.state.layout) == (30.0, 70.0)
    assert t.state.layout.panes[0].active == "b"


def test_moving_a_tab_and_splitting_arrive_as_whole_layouts():
    t = Tester(App(Docs(), view))
    t.send("ws", "change", wire(box(H, pane("a"), box(V, pane("c", "b", active="b"), pane("d")))))
    assert ids(t.state.layout) == [["a"], ["c", "b"], ["d"]]
    t.send("ws", "change", wire(box(H, pane("a"), box(V, pane("c"), box(H, pane("b"), pane("d"))))))
    assert shape(t.state.layout.root) == ["h", "a", ["v", "c", ["h", "b", "d"]]]
    t.send("ws", "change", wire(pane("a", "b", "c", "d")))
    assert t.state.layout.root == WorkspacePane(("a", "b", "c", "d"), "a")


def test_a_layout_with_nothing_open_is_valid_unless_a_tab_cannot_close():
    t = Tester(App(Docs(layout=WorkspaceLayout(WorkspacePane(("a", "b"), "a"))), view))
    t.send("ws", "change", wire(None))
    assert t.state.layout.root is None


BAD = [
    wire(box(H, pane("a", "zzz"), pane("c"))),  # unknown doc
    wire(box(H, pane("a"), pane("a"))),  # twice
    wire(box(H, pane("a", "b", active="c"), pane("c"))),  # active not in its pane
    wire(box(H, pane("a", "b"), pane("d"))),  # drops the tab that cannot close
    wire(box(H, pane("a", "b"), box(V, pane("c")))),  # a split with one child
    wire(box(H, pane("a", "b"), box(V, pane("c"), pane("d")), sizes=(50.0,))),
    wire(box(H, pane("a", "b"), box(V, pane("c"), pane("d")), sizes=(1.0, 99.0))),
    wire(box("up", pane("a", "b"), pane("c"))),
    wire({"children": "x"}),
    {"root": "x"},
    {"panes": [pane("a")]},
    {"root": {"tabs": "ab", "active": "a"}},
    {"root": {"tabs": [["a"]], "active": "a"}},
    {"root": {"tabs": ["a"], "active": 1}},
    None,
    [],
]


@pytest.mark.parametrize("bad", BAD)
def test_invalid_layouts_never_reach_the_handler(bad):
    t = Tester(App(Docs(), view))
    t.send("ws", "change", bad)
    assert t.state.seen == 0
    assert t.state.layout == NEST


def test_a_layout_too_deep_or_too_wide_never_reaches_the_handler():
    t = Tester(App(Docs(), view))
    deep: dict = pane("a", "b", "c")
    for i in range(MAX_DEPTH + 1):
        deep = box(H if i % 2 else V, pane("d") if i == 0 else pane("e"), deep)
    t.send("ws", "change", wire(deep))
    wide = wire(box(H, *[pane(x) for x in "abcdefghi"]))
    t.send("ws", "change", wide)
    assert t.state.seen == 0


def test_resizing_a_nested_split_sends_the_whole_layout_with_valid_sizes_only():
    t = Tester(App(Docs(), view))
    inner = splits(t)["split-1"]
    t.send(inner, "change", [35.0, 65.0])
    assert sizes_at(t.state.layout, 1) == (35.0, 65.0)
    assert sizes_at(t.state.layout) == ()
    for bad in ([50.0], [float("nan"), 100.0], [1.0, 99.0], "50", None):
        t.send(inner, "change", bad)
    assert sizes_at(t.state.layout, 1) == (35.0, 65.0)
    assert t.state.seen == 1
    t.send(splits(t)["split"], "change", [60.0, 40.0])
    assert sizes_at(t.state.layout) == (60.0, 40.0)
    assert sizes_at(t.state.layout, 1) == (35.0, 65.0)


def test_without_on_change_the_workspace_is_read_only():
    t = Tester(App(Docs(), lambda s: Workspace(s.layout, Text("n", key="a"), tabs=TABS, key="ws")))
    assert all("editable" not in n.props for n in iter_nodes(t.tree) if n.kind == "workspace-pane")
    with pytest.raises(LookupError):
        t.send("ws", "change", GOOD)


def test_an_empty_layout_has_no_children():
    t = Tester(App(Docs(layout=WorkspaceLayout()), view))
    ws = next(n for n in iter_nodes(t.tree) if n.kind == "workspace")
    assert ws.children == []
    assert ws.props["layout"] == {"root": None}


def doc_keys(t: Tester) -> list[tuple[str | int | None, bool]]:
    pane = next(n for n in iter_nodes(t.tree) if n.kind == "workspace-pane")
    return [(d.children[0].key, d.props["active"]) for d in pane.children]


def keep_view(workspace_keep: bool, tab_keep: bool | None = None):
    def build(s):
        yield Workspace(
            s.layout,
            Text("a", key="a"),
            Text("b", key="b"),
            tabs=[WorkspaceTab("a", "A"), WorkspaceTab("b", "B", keep_alive=tab_keep)],
            keep_alive=workspace_keep,
            on_change=Docs.change,
            key="ws",
        )

    return build


def keep_tester(workspace_keep: bool, tab_keep: bool | None = None) -> Tester:
    return Tester(App(Docs(layout=WorkspaceLayout(pane_of("a", "b"))), keep_view(workspace_keep, tab_keep)))


def test_inactive_tab_is_not_mounted_by_default():
    assert doc_keys(keep_tester(False)) == [("a", True)]


def test_keep_alive_mounts_inactive_tabs_hidden_and_switching_keeps_them():
    t = keep_tester(True)
    assert doc_keys(t) == [("a", True), ("b", False)]
    t.send("ws", "change", wire(pane("a", "b", active="b")))
    assert doc_keys(t) == [("a", False), ("b", True)]


def test_a_tab_can_opt_in_to_keep_alive_alone():
    assert doc_keys(keep_tester(False, True)) == [("a", True), ("b", False)]


def test_a_tab_can_opt_out_of_a_keep_alive_workspace():
    assert doc_keys(keep_tester(True, False)) == [("a", True)]


def test_closing_a_kept_alive_tab_unmounts_it():
    t = keep_tester(True)
    t.send("ws", "change", wire(pane("a")))
    assert doc_keys(t) == [("a", True)]
