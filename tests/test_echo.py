"""A value the page sent and Python stored differently (a clamp, a refusal) is shown again, even if unchanged."""

import pytest

from ardor import App, Input, InputOTP, Number, Rating, Slider, State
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
