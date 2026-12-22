"""A view that fails on the first render shows the error instead of a white window; Graph merges repeated edges."""

from ardor import Alert, App, Button, Graph, GraphNode, State, Text, set_locale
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


class Counter(State):
    n: int = 0

    def up(self) -> None:
        self.n += 1

    def down(self) -> None:
        self.n -= 1


def counter_view(s: Counter):
    if s.n > 0:
        raise ValueError("boom")
    yield Text(f"n={s.n}")
    yield Button("up", on_click=Counter.up, key="up")
    yield Button("down", on_click=Counter.down, key="down")


def test_a_view_that_fails_on_a_later_render_keeps_the_screen_and_the_session_working():
    t = Tester(App(Counter(), counter_view))
    t.click("up")
    assert t.state.n == 1  # the change is committed
    assert t.texts() == ["n=0", "up", "down"]  # the screen stays as it was
    assert t.toasts == ["Something went wrong"]  # no traceback outside dev
    t.click("down")
    assert t.texts() == ["n=0", "up", "down"]
    t.click("up")
    assert t.toasts == ["Something went wrong"] * 2


def test_set_locale_with_a_failing_view_keeps_the_screen_mounted():
    broken = [False]

    class Lang(State):
        def go(self) -> None:
            broken[0] = True
            set_locale("pt-BR")

        def fix(self) -> None:
            broken[0] = False
            set_locale("en")

    def view(s: Lang):
        if broken[0]:
            raise ValueError("boom")
        yield Text("ok")
        yield Button("go", on_click=Lang.go, key="go")
        yield Button("fix", on_click=Lang.fix, key="fix")

    t = Tester(App(Lang(), view))
    t.click("go")
    assert t.toasts == ["Something went wrong"]
    assert t.texts() == ["ok", "go", "fix"]
    t.click("fix")
    assert t.texts() == ["ok", "go", "fix"]
    assert len(t.toasts) == 1
