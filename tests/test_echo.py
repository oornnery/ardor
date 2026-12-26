"""A value the page sent and Python stored differently (a clamp, a refusal) is shown again, even if unchanged."""

import asyncio

import pytest

from ardor import (
    App,
    Calendar,
    Checkbox,
    ColorPicker,
    Combobox,
    DataField,
    DataView,
    DatePicker,
    Input,
    InputOTP,
    Number,
    Properties,
    Property,
    RadioGroup,
    Rating,
    Select,
    Slider,
    State,
    Switch,
    TagList,
    Tags,
    TextArea,
    Toggle,
    ToggleGroup,
    ViewSpec,
    lazy,
)
from ardor.testing import Tester


class Form(State):
    n: int = 255
    name: str = "ab"
    code: str = "12"
    stars: int = 3
    level: int = 5


def view(s: Form):
    yield Number(Form.n, min=1, max=255, key="n")
    yield Input(Form.name, key="name")
    yield InputOTP(Form.code, length=6, key="code")
    yield Rating(Form.stars, key="stars")
    yield Slider(Form.level, min=0, max=10, key="level")


def echoes(t: Tester, key: str) -> list:
    return [p for p in t.patches if p[0] == "echo" and p[1] == t.find(key).id]


def test_a_clamp_that_leaves_the_state_unchanged_still_reaches_the_page():
    t = Tester(App(Form(), view))
    t.change("n", 500)
    assert t.state.n == 255
    assert echoes(t, "n") == [["echo", t.find("n").id, "value", 255]]


@pytest.mark.parametrize(("key", "sent"), [("n", 255), ("name", "ab"), ("code", "12"), ("stars", 3), ("level", 5)])
def test_what_the_page_sent_and_python_kept_is_not_echoed(key, sent):
    t = Tester(App(Form(), view))
    t.send(key, "input" if key == "level" else "change", sent)
    assert echoes(t, key) == []


def test_a_slider_value_out_of_range_is_shown_clamped():
    t = Tester(App(Form(), view))
    t.send("level", "input", 50)
    assert t.state.level == 10
    assert echoes(t, "level")[0][3] == 10


def test_a_refused_value_brings_back_the_stored_one():
    t = Tester(App(Form(), view))
    t.change("code", "12a")  # not digits: refused
    assert t.state.code == "12"
    assert echoes(t, "code")[0][3] == "12"


class Login(State):
    code: str = ""
    sent: str = ""

    def verify(self, code: str) -> None:
        self.sent = code


class Site(State):
    login: Login = Login()


def test_the_complete_handler_of_a_sub_state_gets_the_code():
    t = Tester(App(Site(), lambda s: InputOTP(Login.code, length=4, key="code", on_complete=Login.verify)))
    t.send("code", "complete", "1234")
    assert t.state.login.sent == "1234"
    t.send("code", "complete", "12a4")  # not digits: refused
    assert t.state.login.sent == "1234"


DAY = "2026-12-01"
PICKS = [("a", "A"), ("b", "B")]


class Bound(State):
    pick: str = "a"
    dark: bool = False


class Refusing(State):
    """Handlers that store nothing: the app says no to every change."""

    calls: int = 0
    text: str = "80"
    empty: str = ""

    def refuse(self, value) -> None:
        self.calls += 1

    def refuse_named(self, name, value) -> None:
        self.calls += 1

    async def refuse_later(self, value) -> None:
        await asyncio.sleep(0.05)
        self.calls += 1

    def broken(self, value) -> None:
        raise ValueError(value)

    async def slow_store(self, value) -> None:
        await asyncio.sleep(0.05 if value == "8" else 0)
        self.text = value


def refusing_view(s: Refusing):
    no = Refusing.refuse
    yield Select("a", PICKS, on_change=no, key="select")
    yield Select(None, PICKS, on_change=no, key="none")
    yield Combobox("a", PICKS, on_change=no, key="combobox")
    yield DatePicker(DAY, on_change=no, key="date")
    yield Calendar(DAY, on_change=no, key="calendar")
    yield RadioGroup("a", PICKS, on_change=no, key="radio")
    yield ToggleGroup("a", PICKS, on_change=no, key="group")
    yield Toggle(True, "Bold", on_change=no, key="toggle")
    yield Checkbox(False, on_change=no, key="checkbox")
    yield Switch(True, on_change=no, key="switch")
    yield Slider(5, on_change=no, key="slider")
    yield Tags(("x",), on_change=no, key="tags")
    yield ColorPicker("#111111", on_change=no, key="color")
    yield Rating(3, on_change=no, key="rating")
    yield Number(80, on_change=no, key="number")
    yield Input(s.text, on_change=no, key="input")
    yield TextArea(s.text, on_change=no, key="area")
    yield Input(s.empty, on_change=no, key="search")
    yield Select("a", PICKS, on_change=Refusing.refuse_later, key="later")
    yield Select("a", PICKS, on_change=Refusing.broken, key="broken")
    yield Input(s.text, on_change=Refusing.slow_store, key="slow")


@pytest.mark.parametrize(
    ("key", "sent", "back"),
    [
        ("select", "b", ["value", "a"]),
        ("none", "b", ["value", None]),
        ("combobox", "b", ["value", "a"]),
        ("date", "2026-12-05", ["value", DAY]),
        ("calendar", "2026-12-05", ["value", DAY]),
        ("radio", "b", ["value", "a"]),
        ("group", "b", ["value", "a"]),
        ("toggle", False, ["pressed", True]),
        ("checkbox", True, ["checked", False]),
        ("switch", False, ["checked", True]),
        ("slider", 9, ["value", 5]),
        ("tags", ["x", "y"], ["value", ["x"]]),
        ("color", "#222222", ["value", "#111111"]),
        ("rating", 5, ["value", 3]),
        ("number", 4, ["value", 80, True]),  # True: sent at each key, so it goes back when the person leaves
        ("input", "8", ["value", "80", True]),
        ("area", "8", ["value", "80", True]),
        ("later", "b", ["value", "a"]),
        ("broken", "b", ["value", "a"]),
    ],
)
def test_a_field_goes_back_to_the_value_of_the_app_when_the_handler_keeps_it(key, sent, back):
    t = Tester(App(Refusing(), refusing_view))
    t.send(key, "input" if key == "slider" else "change", sent)
    assert [p[2:] for p in echoes(t, key)] == [back]


def test_a_bound_control_in_a_lazy_part_keeps_the_choice_it_stored():
    def part():
        yield Select(Bound.pick, PICKS, key="select")
        yield Switch(Bound.dark, key="switch")

    t = Tester(App(Bound(), lambda s: lazy(part)))
    t.change("select", "b")
    t.change("switch", True)
    assert (t.state.pick, t.state.dark) == ("b", True)
    assert echoes(t, "select") == echoes(t, "switch") == []


def test_the_controls_inside_properties_and_a_tag_list_go_back_too():
    fields = [Property("done", type="checkbox"), Property("who")]

    def view(s: Refusing):
        yield Properties(fields, {"done": False, "who": "Ana"}, on_change=Refusing.refuse_named)
        yield TagList([("x", 1)], on_select=Refusing.refuse)

    t = Tester(App(Refusing(), view))
    t.change("prop-done", True)
    t.change("prop-who", "Bia")
    t.change("tag-x", True)
    assert t.state.calls == 3
    assert [p[2:] for p in echoes(t, "prop-done")] == [["checked", False]]
    assert [p[2:] for p in echoes(t, "prop-who")] == [["value", "Ana", True]]
    assert [p[2:] for p in echoes(t, "tag-x")] == [["pressed", False]]


def test_the_view_switch_of_a_data_view_goes_back_too():
    views = [ViewSpec("table"), ViewSpec("list")]
    fields = [DataField("title")]

    def view(s: Refusing):
        yield DataView([{"id": 1, "title": "x"}], fields, view="table", views=views, on_view=Refusing.refuse, key="d")

    t = Tester(App(Refusing(), view))
    t.change("dv-views", "list")
    assert t.state.calls == 1
    assert [p[2:] for p in echoes(t, "dv-views")] == [["value", "table"]]


def test_a_text_field_of_an_app_that_keeps_no_text_is_not_emptied():
    t = Tester(App(Refusing(), refusing_view))
    t.change("search", "abc")
    assert t.state.calls == 1
    assert echoes(t, "search") == []


def test_a_slow_handler_does_not_answer_over_a_newer_event_of_the_field():
    t = Tester(App(Refusing(), refusing_view))
    node = t.find("slow")
    t.session.event(node.id, "change", "8")  # ends after the next one
    t.session.event(node.id, "change", "81")
    t.settle()
    assert echoes(t, "slow") == []
