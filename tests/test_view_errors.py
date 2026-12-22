"""A view that fails on the first render shows the error instead of a white window; Graph merges repeated edges."""

from ardor import Alert, App, Graph, GraphNode, State, Text
from ardor.testing import Tester


class Lab(State):
    pass


def test_a_view_that_fails_on_the_first_render_shows_the_error_in_the_window():
    def view(s: Lab):
        raise ValueError("boom")

    t = Tester(App(Lab(), view, dev=True))
    assert isinstance(t.tree, Alert)
    assert t.texts() == ["ValueError: boom"]
    assert t.toasts == ["ValueError: boom"]


def test_the_error_screen_is_replaced_when_the_view_works_again():
    broken = [True]

    def view(s: Lab):
        if broken[0]:
            raise ValueError("boom")
        yield Text("fine")

    t = Tester(App(Lab(), view))
    broken[0] = False
    t.session._refresh()
    assert t.texts() == ["fine"]


def test_graph_merges_an_edge_repeated_in_either_order():
    nodes = [GraphNode("a", "A"), GraphNode("b", "B")]
    graph = Graph(nodes, [("a", "b"), ("a", "b"), ("b", "a")])
    assert graph.props["links"] == [[0, 1]]
