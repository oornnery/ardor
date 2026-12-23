"""FlowEditor: validation of the page's changes (link, cycle, restored node), events and auto_layout."""

import pytest

from ardor import App, FlowChange, FlowEdge, FlowEditor, FlowNode, State, auto_layout
from ardor.testing import Tester

NODES = (
    FlowNode("a", "Gatilho", 0, 0, "trigger"),
    FlowNode("b", "Condition", 0, 0, "condition", outputs=("yes", "no")),
    FlowNode("c", "Action", 0, 0),
    FlowNode("d", "Output", 0, 0, "output"),
)
EDGES = (FlowEdge("e1", "a", "b"), FlowEdge("e2", "b", "c", "yes"))


class Flow(State):
    nodes: tuple[FlowNode, ...] = NODES
    edges: tuple[FlowEdge, ...] = EDGES
    picked: str | None = "?"
    ran: str = ""
    changes: int = 0

    def change(self, change: FlowChange) -> None:
        self.nodes, self.edges = change.nodes, change.edges
        self.changes += 1

    def select(self, node_id: str | None) -> None:
        self.picked = node_id

    def run(self, node_id: str) -> None:
        self.ran = node_id


def view(s: Flow):
    yield FlowEditor(s.nodes, s.edges, on_change=Flow.change, on_select=Flow.select, on_run=Flow.run, key="f")


def make() -> Tester:
    return Tester(App(Flow(), view))


def payload(nodes=None, edges=None) -> dict:
    return {
        "nodes": nodes if nodes is not None else [[n.id, n.x, n.y] for n in NODES],
        "edges": edges
        if edges is not None
        else [[e.id, e.source, e.target, e.source_port, e.target_port, e.label] for e in EDGES],
    }


def test_move_arrives_as_validated_nodes_and_keeps_status():
    t = make()
    t.send("f", "change", payload([["a", 40, 60], ["b", 0, 0], ["c", 0, 0], ["d", 0, 0]]))
    assert (t.state.nodes[0].x, t.state.nodes[0].y) == (40, 60)
    assert t.state.nodes[1:] == NODES[1:]
    assert t.state.changes == 1


def test_new_valid_link_is_accepted():
    t = make()
    edges = [*payload()["edges"], ["e3", "b", "d", "no", "in", ""]]
    t.send("f", "change", payload(edges=edges))
    assert t.state.edges[-1] == FlowEdge("e3", "b", "d", "no", "in")


@pytest.mark.parametrize(
    "new",
    [
        ["e3", "a", "a", "out", "in", ""],  # to itself
        ["e3", "a", "b", "out", "in", ""],  # duplicate
        ["e3", "c", "a", "out", "in", ""],  # cycle: a > b > c > a
        ["e3", "b", "a", "yes", "in", ""],  # short cycle
        ["e3", "a", "d", "nothing", "in", ""],  # port that does not exist
        ["e3", "a", "z", "out", "in", ""],  # node that does not exist
        ["e1", "a", "c", "out", "in", ""],  # swaps the ends of a wire that already exists
        ["e3", "a", "d", "out", "in"],  # missing label
    ],
)
def test_invalid_link_is_refused_and_changes_nothing(new):
    t = make()
    t.send("f", "change", payload(edges=[*payload()["edges"], new]))
    assert t.state.changes == 0
    assert t.state.edges == EDGES


@pytest.mark.parametrize(
    "bad",
    [
        None,
        {"nodes": [], "edges": 1},
        {"nodes": [["a", float("inf"), 0]], "edges": []},
        {"nodes": [["a", 10**9, 0]], "edges": []},
        {"nodes": [["a", True, 0]], "edges": []},
        {"nodes": [["a", 0, 0], ["a", 1, 1]], "edges": []},  # repeated id
        {"nodes": [["z", 0, 0]], "edges": []},  # unknown node without data
        {"nodes": [["z", 0, 0, {"title": "x", "kind": "magia"}]], "edges": []},
        {"nodes": [["z", 0, 0, {"title": "<b>", "html": 1}]], "edges": []},
        {"nodes": [["a", 0, 0]], "edges": [["e1", "a", "b", "out", "in", ""]]},  # wire to a node that left
    ],
)
def test_malformed_change_is_refused(bad):
    t = make()
    t.send("f", "change", bad)
    assert t.state.changes == 0


def test_deleting_a_node_with_its_edges_and_restoring_it_with_undo():
    t = make()
    keep = [[n.id, 0, 0] for n in NODES if n.id != "c"]
    t.send("f", "change", payload(keep, [["e1", "a", "b", "out", "in", ""]]))
    assert [n.id for n in t.state.nodes] == ["a", "b", "d"]
    assert [e.id for e in t.state.edges] == ["e1"]
    # the page undoes it: Python no longer knows "c", so it sends the node data
    back = [
        *keep,
        [
            "c",
            5,
            6,
            {"title": "Action", "kind": "action", "icon_name": "settings", "inputs": ["in"], "outputs": ["out"]},
        ],
    ]
    t.send("f", "change", payload(back, [["e1", "a", "b", "out", "in", ""], ["e2", "b", "c", "yes", "in", ""]]))
    assert [n.id for n in t.state.nodes] == ["a", "b", "d", "c"]
    assert [e.id for e in t.state.edges] == ["e1", "e2"]


def test_select_and_run_events():
    t = make()
    t.send("f", "select", "b")
    t.send("f", "run", "c")
    assert (t.state.picked, t.state.ran) == ("b", "c")
    t.send("f", "select", None)
    assert t.state.picked is None
    t.send("f", "select", "nope")
    t.send("f", "run", None)
    assert t.state.picked is None
    assert t.state.ran == "c"


def test_readonly_and_missing_handler_are_not_editable():
    ro = FlowEditor(NODES, EDGES, on_change=Flow.change, readonly=True)
    assert "editable" not in ro.props
    assert FlowEditor(NODES, EDGES).props.get("runnable") is None


@pytest.mark.parametrize(("bad", "match"), [({"kind": "magia"}, "kind"), ({"status": "parado"}, "status")])
def test_node_rejects_unknown_kind_and_status(bad, match):
    with pytest.raises(ValueError, match=match):
        FlowNode("x", "x", 0, 0, **bad)


def test_construction_rejects_bad_data():
    with pytest.raises(ValueError, match="finite"):
        FlowNode("x", "x", float("nan"), 0)
    with pytest.raises(ValueError, match="id"):
        FlowNode("x" * 65, "x", 0, 0)
    with pytest.raises(ValueError, match="duplicate"):
        FlowNode("x", "x", 0, 0, inputs=("in", "in"))
    with pytest.raises(KeyError):
        FlowNode("x", "x", 0, 0, icon="does-not-exist")
    with pytest.raises(ValueError, match="cycle"):
        FlowEditor(NODES, (*EDGES, FlowEdge("e3", "c", "a")))
    with pytest.raises(ValueError, match="unique"):
        FlowEditor((*NODES, NODES[0]), ())
    with pytest.raises(ValueError, match="does not exist"):
        FlowEditor(NODES, (FlowEdge("e9", "a", "z"),))


def test_auto_layout_puts_each_node_after_its_predecessors():
    laid = {n.id: n for n in auto_layout(NODES, EDGES)}
    assert laid["a"].x < laid["b"].x < laid["c"].x
    assert laid["d"].x == laid["a"].x
    assert laid["d"].y > laid["a"].y
    assert NODES[1].x == 0  # the originals do not change


@pytest.mark.parametrize("short_model", [(("trigger", "x"),)])
def test_palette_models_reach_the_page_without_id_or_position(short_model):
    models = (FlowNode("template", "Send email", 9, 9, "action", "mail"), ("trigger", "Webhook", "globe"))
    props = FlowEditor(NODES, EDGES, palette=models).props
    assert [m["title"] for m in props["palette"]] == ["Send email", "Webhook"]
    assert not {"id", "x", "y"} & props["palette"][0].keys()
    assert props["palette"][1]["inputs"] == []  # a trigger takes no wire
    assert "palette" not in FlowEditor(NODES, EDGES).props
    with pytest.raises(ValueError, match="palette"):
        FlowEditor(NODES, palette=short_model)
    with pytest.raises(ValueError, match="kind"):
        FlowEditor(NODES, palette=(("magia", "x", "zap"),))


def test_node_created_by_the_page_is_validated_and_enters_the_state():
    t = make()
    new = {
        "title": "New",
        "kind": "action",
        "icon_name": "mail",
        "description": "",
        "inputs": ["in"],
        "outputs": ["out"],
    }
    nodes = [*payload()["nodes"], ["n5", 40, 60, new]]
    t.send("f", "change", payload(nodes))
    assert t.state.nodes[-1] == FlowNode("n5", "New", 40, 60, "action", "mail")
    t2 = make()
    t2.send("f", "change", payload([*payload()["nodes"], ["n5", 40, 60, {**new, "title": "x" * 201}]]))
    t2.send(
        "f", "change", payload([*payload()["nodes"], ["a", 1, 1, new]])
    )  # an id Python already knows does not accept new node data
    assert t2.state.changes == 0
    assert len(t2.state.nodes) == 4


def test_rename_from_the_page_changes_only_the_title_and_checks_its_size():
    t = make()
    nodes = [["a", 0, 0, {"title": "Other name"}], *payload()["nodes"][1:]]
    t.send("f", "change", payload(nodes))
    assert t.state.nodes[0] == FlowNode("a", "Other name", 0, 0, "trigger")
    for bad in (
        {"title": ""},
        {"title": "x" * 201},
        {"title": 5},
        {"kind": "output"},
        {"title": "a", "kind": "output"},
    ):
        t.send("f", "change", payload([["a", 0, 0, bad], *payload()["nodes"][1:]]))
    assert t.state.changes == 1
    assert t.state.nodes[0].title == "Other name"


def test_edge_label_is_edited_from_the_page_and_limited():
    t = make()
    edges = [["e1", "a", "b", "out", "in", "new label"], ["e2", "b", "c", "yes", "in", ""]]
    t.send("f", "change", payload(edges=edges))
    assert t.state.edges[0].label == "new label"
    t.send("f", "change", payload(edges=[["e1", "a", "b", "out", "in", "x" * 201], edges[1]]))
    assert t.state.changes == 1


@pytest.mark.parametrize(
    "bad",
    [
        {"nodes": [["a", 10**400, 0]], "edges": []},  # used to be OverflowError
        {"nodes": [["a", 0, True]], "edges": []},
        {"nodes": [["z", 0, 0, {"title": "x", "icon_name": 5}]], "edges": []},  # used to be TypeError
        {"nodes": [["z", 0, 0, {"title": "x", "icon_name": "does-not-exist"}]], "edges": []},  # era KeyError
        {"nodes": [["z", 0, 0, {"kind": "action"}]], "edges": []},  # missing title
        {"nodes": [["z", 0, 0, {"title": "x", "inputs": "in"}]], "edges": []},
        {"nodes": [["a", 0]], "edges": []},
    ],
)
def test_odd_node_data_is_a_value_error_not_another_exception(bad):
    t = make()
    t.send("f", "change", bad)
    assert t.state.changes == 0
