"""What the page sends to a choice control is checked before any handler sees it, a custom `on_change` included."""

import pytest

from ardor import (
    App,
    Combobox,
    Number,
    Pagination,
    RadioGroup,
    Select,
    Slider,
    State,
    Tabs,
    Tags,
    ToggleGroup,
)
from ardor.testing import Tester

OPTIONS = [("a", "A"), ("b", "B")]
CASES = {
    "toggle": (lambda h: ToggleGroup(options=OPTIONS, on_change=h, key="c"), "change", "evil"),
    "toggle-multi": (lambda h: ToggleGroup(options=OPTIONS, multi=True, on_change=h, key="c"), "change", ["a", "evil"]),
    "radio": (lambda h: RadioGroup(options=OPTIONS, on_change=h, key="c"), "change", "evil"),
    "select": (lambda h: Select(options=OPTIONS, on_change=h, key="c"), "change", "evil"),
    "combobox": (lambda h: Combobox(options=OPTIONS, on_change=h, key="c"), "change", "evil"),
    "tabs": (lambda h: Tabs(tabs=OPTIONS, on_change=h, key="c"), "change", "evil"),
    "tags": (lambda h: Tags(on_change=h, key="c"), "change", [1]),
    "pagination": (lambda h: Pagination(pages=3, on_change=h, key="c"), "change", "2"),
    "number": (lambda h: Number(on_change=h, key="c"), "change", "7"),
    "slider": (lambda h: Slider(on_change=h, key="c"), "input", "7"),
}


class Calls(State):
    got: tuple = ()

    def on(self, data) -> None:
        self.got = (*self.got, data)


@pytest.mark.parametrize("name", CASES)
def test_a_value_that_is_not_an_option_never_reaches_the_handler(name):
    make, event, bad = CASES[name]

    def view(s: Calls):
        yield make(Calls.on)

    t = Tester(App(Calls(), view))
    t.send("c", event, bad)
    assert t.state.got == ()


@pytest.mark.parametrize("name", ["toggle", "radio", "select", "tabs"])
def test_an_option_reaches_the_custom_handler(name):
    make, event, _ = CASES[name]

    def view(s: Calls):
        yield make(Calls.on)

    t = Tester(App(Calls(), view))
    t.send("c", event, "b")
    assert t.state.got == ("b",)
