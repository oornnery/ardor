"""Graph: data validation, pick event and the properties that go to the JS."""

import pytest

from ardor import App, Graph, GraphNode, State
from ardor.testing import Tester

NODES = (GraphNode("a", "Nota A", "ideias"), GraphNode("b", "Nota B", "ideias", 2), GraphNode("c", "Nota C"))
EDGES = (("a", "b"), ("b", "c"))


class Notes(State):
    picked: str | None = None
    count: int = 0

    def pick(self, node_id: str) -> None:
        self.picked = node_id
        self.count += 1


def view(s: Notes):
    yield Graph(NODES, EDGES, on_select=Notes.pick, selected=s.picked, key="g")


def test_select_reaches_the_handler_and_unknown_ids_are_refused():
    t = Tester(App(Notes(), view))
    t.send("g", "select", "b")
    assert t.state.picked == "b"
    assert t.find("g").props["selected"] == "b"
    for bad in ("zzz", None, 1, ["a"], True):
        t.send("g", "select", bad)
    assert t.state.count == 1


def test_nodes_and_links_go_to_the_page_as_indexes():
    node = Graph(NODES, [("c", "a")], labels=False)
    assert node.props["links"] == [[2, 0]]
    assert node.props["nodes"][1] == {"id": "b", "label": "Nota B", "group": "ideias", "size": 2}
    assert node.props["labels"] is False


@pytest.mark.parametrize(
    ("nodes", "edges", "match"),
    [
        ((GraphNode("a", "A"), GraphNode("a", "B")), (), "duplicate"),
        (NODES, (("a", "z"),), "does not exist"),
        (NODES, (("a",),), "pair"),
        (NODES, (("a", 1),), "pair"),
        (NODES, (["a", "b", "c"],), "pair"),
    ],
)
def test_invalid_graph_is_refused(nodes, edges, match):
    with pytest.raises(ValueError, match=match):
        Graph(nodes, edges)


def test_a_self_edge_is_dropped():
    assert Graph(NODES, (("a", "a"), ("a", "b"))).props["links"] == [[0, 1]]


def test_selected_must_be_a_node():
    with pytest.raises(ValueError, match="selected"):
        Graph(NODES, EDGES, selected="z")


@pytest.mark.parametrize(
    "make",
    [
        lambda: GraphNode("", "x"),
        lambda: GraphNode("x" * 65, "x"),
        lambda: GraphNode("a", ""),
        lambda: GraphNode("a", "x" * 201),
        lambda: GraphNode("a", "x", group="g" * 65),
        lambda: GraphNode("a", "x", size=float("inf")),
        lambda: GraphNode("a", "x", size=float("nan")),
        lambda: GraphNode("a", "x", size=0),
        lambda: GraphNode("a", "x", size=9),
        lambda: GraphNode("a", "x", size=True),
    ],
)
def test_node_fields_are_validated(make):
    with pytest.raises(ValueError, match=r"invalid|finite|outside"):
        make()


@pytest.mark.parametrize("bad", [1])
def test_node_id_must_be_text(bad):
    with pytest.raises(ValueError, match=r"invalid|finite|outside"):
        GraphNode(bad, "x")


def test_graph_size_limits():
    many = tuple(GraphNode(f"n{i}", "x") for i in range(5001))
    with pytest.raises(ValueError, match="at most"):
        Graph(many)
    assert len(Graph(many[:2000]).props["nodes"]) == 2000
