"""Tabs (icon, disabled, vertical, line), Stepper (click, error), Carousel, Timeline and List (disabled)."""

import pytest

from ardor import App, Carousel, List, State, Stepper, Tabs, Text, Timeline
from ardor.testing import Tester


class S(State):
    tab: str = "a"
    step: int = 0
    slide: int = 0
    picked: str = ""

    def pick(self, item: str) -> None:
        self.picked = item


def view(s: S):
    yield Tabs(
        value=S.tab,
        tabs=[("a", "A"), ("b", "B", {"icon": "user", "disabled": True}), {"id": "c", "label": "C", "icon": "users"}],
        orientation="vertical",
        variant="line",
        key="tabs",
    )
    yield Stepper(["One", "Two", "Three"], current=S.step, error=1, orientation="vertical", key="step")
    yield Stepper(["Um", "Dois"], current=1, key="plain")
    with Carousel(index=S.slide, autoplay=3, indicators=False, key="car"):
        yield Text("um")
        yield Text("dois")
    yield Timeline(
        [("Ok", "done", "10:00", {"icon": "check", "tone": "success"}), {"title": "No tone"}, ("Title only",)],
        key="tl",
    )
    yield List(("Apple", "Grape"), disabled=lambda f: f == "Grape", on_pick=S.pick, key="list")


def make() -> Tester:
    return Tester(App(S(), view))


def test_tabs_accept_icon_disabled_and_dict_forms():
    props = make().find("tabs").props
    assert props["orientation"] == "vertical"
    assert props["variant"] == "line"
    assert props["tabs"][0] == ["a", "A"]
    assert props["tabs"][1][2]["disabled"] is True
    assert props["tabs"][1][2]["icon"]
    assert props["tabs"][2][:2] == ["c", "C"]
    assert props["tabs"][2][2]["icon"]


def test_tabs_refuse_disabled_or_unknown_tab():
    t = make()
    t.change("tabs", "c")
    assert t.state.tab == "c"
    for bad in ("b", "zzz", 1):
        t.change("tabs", bad)
        assert t.state.tab == "c"  # invalid event does not write


@pytest.mark.parametrize("bad", ["diagonal"])
def test_tabs_reject_bad_orientation(bad):
    with pytest.raises(ValueError, match="orientation"):
        Tabs(tabs=[], orientation=bad)


def test_stepper_click_sets_current_and_marks_error():
    t = make()
    props = t.find("step").props
    assert props["clickable"] is True
    assert props["error"] == 1
    assert props["orientation"] == "vertical"
    t.change("step", 2)
    assert t.state.step == 2
    t.change("step", "x")
    assert t.state.step == 2
    assert "clickable" not in t.find("plain").props


def test_stepper_rejects_error_out_of_range():
    with pytest.raises(ValueError, match="error"):
        Stepper(["a", "b"], error=5)


def test_carousel_props_and_index_validation():
    t = make()
    props = t.find("car").props
    assert props["autoplay"] == 3
    assert props["indicators"] is False
    t.change("car", 1)
    assert t.state.slide == 1
    t.change("car", "um")
    assert t.state.slide == 1
    with pytest.raises(ValueError, match="autoplay"):
        Carousel(autoplay=0)


def test_timeline_entries_keep_old_shape_and_take_icon_and_tone():
    items = make().find("tl").props["items"]
    assert items[0][:3] == ["Ok", "done", "10:00"]
    assert items[0][3]["tone"] == "success"
    assert items[0][3]["icon"]
    assert items[1] == ["No tone", "", ""]
    assert items[2] == ["Title only", "", ""]
    with pytest.raises(ValueError, match="tone"):
        Timeline([("a", "b", "c", {"tone": "rosa"})])


def test_list_disabled_item_cannot_be_picked():
    t = make()
    items = t.find("list").children
    assert items[0].props.get("disabled") is None
    assert items[1].props["disabled"] is True
    t.send("list", "pick", 0)
    assert t.state.picked == "Apple"
    t.send("list", "pick", 1)
    assert t.state.picked == "Apple"  # the disabled one does not pass
