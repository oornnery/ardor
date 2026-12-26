"""A handler that would lose the value of the event, or ask for more than there is, is refused when the view runs."""

from functools import partial, wraps

import pytest

from ardor import App, Button, Checkbox, DropdownMenu, MenuCheck, Select, Slider, State, Tour, TourStep
from ardor.testing import Tester

PICKS = [("a", "A"), ("b", "B")]


class Pick(State):
    got: str = ""

    def fine(self, value) -> None:
        self.got = str(value)

    def more(self, value, times=1) -> None:
        self.got = str(value) * times

    def ignores(self) -> None:
        self.got = "called"

    def anything(self, *values) -> None:
        self.got = str(values)

    def lost(self, value="none") -> None:
        self.got = value

    def second(self, item, on=True) -> None:
        self.got = f"{item} {on}"

    def two(self, first, second) -> None:
        self.got = f"{first} {second}"

    def by_name(self, *, value="none") -> None:
        self.got = value


def shown(make):
    """Runs the view that `make` builds, as the app does."""

    def view(s: Pick):
        yield make()

    return Tester(App(Pick(), view))


def error(make) -> str:
    """What `make` raises: the view does not run with a handler like that."""
    with pytest.raises(TypeError) as caught:
        make()
    return str(caught.value)


def test_a_default_that_would_hide_the_value_is_refused_with_the_names():
    text = error(lambda: Select("a", PICKS, on_change=Pick.lost, key="x"))
    assert "Select on_change: Pick.lost" in text
    assert "'value'" in text


def test_a_slider_and_a_fixed_value_follow_the_same_rule():
    assert "Pick.lost" in error(lambda: Slider(1, on_change=Pick.lost))
    assert "Pick.lost" in error(lambda: Button("Go", on_click=Pick.lost, value="a"))
    assert "'on'" in error(lambda: Checkbox(False, on_change=Pick.second, value="a"))


def test_a_handler_that_asks_for_more_than_the_event_has_is_refused():
    text = error(lambda: Select("a", PICKS, on_change=Pick.two))
    assert "Pick.two" in text
    assert "'second'" in text


@pytest.mark.parametrize(
    ("handler", "got"),
    [
        (Pick.fine, "b"),
        (Pick.more, "b"),
        (Pick.ignores, "called"),
        (Pick.anything, "('b',)"),
        (Pick.by_name, "none"),
        (lambda s, i="row": s.fine(i), "row"),  # the usual way to bind a value in a loop
        (partial(Pick.second, on="yes"), "b yes"),
    ],
)
def test_these_handlers_stay_as_they_were(handler, got):
    t = shown(lambda: Select("a", PICKS, on_change=handler, key="x"))
    t.change("x", "b")
    assert t.state.got == got


def optional(fn):
    """A decorator that serves handlers with and without a value."""

    @wraps(fn)
    def inner(self, value=None):
        return fn(self, value)

    return inner


def passed(fn):
    @wraps(fn)
    def inner(self, *values):
        return fn(self, *values)

    return inner


class Dressed(State):
    got: str = ""

    @optional
    def fine(self, value) -> None:
        self.got = value

    @passed
    def lost(self, value="none") -> None:
        self.got = value

    def close(self, save=True) -> None:
        self.got = f"closed {save}"


def test_a_decorated_handler_is_judged_by_the_one_inside():
    t = Tester(App(Dressed(), lambda s: Select("a", PICKS, on_change=Dressed.fine, key="x")))
    t.change("x", "b")
    assert t.state.got == "b"
    assert "'value'" in error(lambda: Select("a", PICKS, on_change=Dressed.lost))


def test_the_check_of_a_menu_follows_the_rule_and_the_close_of_a_tour_has_no_value():
    assert "'value'" in error(lambda: DropdownMenu("Open", items=[MenuCheck("On", True, on_change=Pick.lost)]))
    t = Tester(App(Dressed(), lambda s: Tour([TourStep("x", "Title")], step=0, on_close=Dressed.close, key="tour")))
    t.send("tour", "close")
    assert t.state.got == "closed True"


def test_a_click_without_a_value_may_have_a_default():
    t = shown(lambda: Button("Go", on_click=Pick.lost))
    t.click("Go")
    assert t.state.got == "none"


def test_both_values_reach_a_handler_that_asks_for_them():
    t = shown(lambda: Checkbox(False, on_change=Pick.two, value="row", key="x"))
    t.change("x", True)
    assert t.state.got == "row True"
