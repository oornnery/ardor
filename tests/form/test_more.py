"""Input (eye, ×, right icon...), InputGroup with debounce, RadioGroup and Slider."""

import pytest

from ardor import App, Field, Input, InputGroup, RadioGroup, Slider, State
from ardor.testing import Tester


class S(State):
    text: Field = Field("abc")
    group: Field = Field()
    plan: str = "free"
    level: int = 10


def view(s: S):
    yield Input(
        s.text,
        type="password",
        clearable=True,
        icon_right="lock",
        readonly=True,
        max_length=8,
        autocomplete="off",
        key="in",
    )
    yield InputGroup(s.group, debounce=300, key="group")
    yield RadioGroup(
        S.plan,
        [("free", "Free", "For testing"), ("pro", "Pro")],
        orientation="horizontal",
        key="radio",
    )
    yield Slider(S.level, show_value=True, orientation="vertical", key="slider")


def test_input_extras_reach_the_page():
    props = Tester(App(S(), view)).find("in").props
    assert props["clearable"] is True
    assert props["readonly"] is True
    assert props["max_length"] == 8
    assert props["autocomplete"] == "off"
    assert props["icon_right"]


def test_clearing_writes_empty_text():
    t = Tester(App(S(), view))
    t.change("in", "")
    assert t.state.text.value == ""


def test_input_group_debounce_prop():
    assert Tester(App(S(), view)).find("group").props["debounce"] == 300


def test_radio_option_description_and_orientation():
    props = Tester(App(S(), view)).find("radio").props
    assert props["orientation"] == "horizontal"
    assert props["options"][0]["description"] == "For testing"
    assert "description" not in props["options"][1]


def test_slider_show_value_and_vertical():
    props = Tester(App(S(), view)).find("slider").props
    assert props["show_value"] is True
    assert props["orientation"] == "vertical"


@pytest.mark.parametrize(
    "make",
    [
        lambda: Input(max_length=0),
    ],
)
def test_invalid_arguments_raise(make):
    with pytest.raises(ValueError, match=r"max_length|orientation"):
        make()


@pytest.mark.parametrize("bad", ["diagonal"])
def test_radio_group_and_slider_reject_bad_orientation(bad):
    with pytest.raises(ValueError, match="orientation"):
        RadioGroup(None, [], orientation=bad)
    with pytest.raises(ValueError, match="orientation"):
        Slider(0, orientation=bad)
