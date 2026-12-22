"""`today=`, `Input(size=)`, `Progress(show_label=)`, `Column(max_width=)` and `set_keys`."""

from datetime import date, datetime
from typing import Any

import pytest

from ardor import (
    App,
    Button,
    Calendar,
    Column,
    DatePicker,
    EventCalendar,
    Gantt,
    GanttTask,
    Input,
    Number,
    Progress,
    Row,
    State,
    Text,
    set_keys,
)
from ardor.testing import Tester

DAY = date(2026, 1, 15)


def test_calendar_and_date_picker_send_the_fixed_today_to_the_page():
    assert Calendar("", today=DAY).props["today"] == "2026-01-15"
    assert DatePicker("", today=DAY).props["today"] == "2026-01-15"
    assert "today" not in Calendar("").props  # no day: the page uses the browser clock


def test_event_calendar_sends_the_fixed_today_to_the_page():
    assert EventCalendar([], today=DAY).props["today"] == "2026-01-15"


def test_gantt_draws_today_on_the_given_day_or_the_real_one_or_none():
    tasks = [GanttTask("a", "A", DAY, DAY)]
    assert Gantt(tasks, today=date(2026, 1, 20)).props["today"] == "2026-01-20"
    assert Gantt(tasks).props["today"] == date.today().isoformat()
    assert "today" not in Gantt(tasks, today=False).props


@pytest.mark.parametrize("bad", ["2026-01-15", datetime(2026, 1, 15), 5])
def test_today_must_be_a_date(bad):
    with pytest.raises(ValueError, match="today"):
        Calendar("", today=bad)


def test_input_and_number_take_a_size_and_md_goes_unsent():
    assert Input("", size="lg").props["size"] == "lg"
    assert Number(1, size="sm").props["size"] == "sm"
    assert "size" not in Input("").props


def test_a_size_that_does_not_exist_is_refused():
    huge: Any = "xl"
    with pytest.raises(ValueError, match="size"):
        Input("", size=huge)


def test_progress_writes_the_label_only_when_asked():
    assert Progress(40, label="Upload", show_label=True).props["show_label"] is True
    assert "show_label" not in Progress(40, label="Upload").props


def test_column_and_row_cap_their_width_and_fill_up_to_it():
    assert Column(max_width=720).props["css"] == {"max-width": "720px"}
    assert Column(max_width=720).props["width"] == "100%"
    assert Row(max_width="45rem", css={"color": "red"}).props["css"] == {"color": "red", "max-width": "45rem"}
    assert Column(max_width=720, width=300).props["width"] == 300
    assert "css" not in Column().props


@pytest.mark.parametrize("bad", [0, -4, "wide", "10%", True])
def test_a_max_width_that_is_not_a_length_is_refused(bad):
    with pytest.raises(ValueError, match="max_width"):
        Column(max_width=bad)


class Keys(State):
    hits: str = ""

    def a(self) -> None:
        self.hits += "a"

    def b(self) -> None:
        self.hits += "b"

    def rebind(self) -> None:
        set_keys({"Ctrl+B": Keys.b})

    def bad(self) -> None:
        nope: Any = "nope"
        set_keys({"Ctrl+B": nope})


def view(s: Keys):
    yield Text(s.hits, key="hits")
    yield Button("Rebind", on_click=Keys.rebind)
    yield Button("Bad", on_click=Keys.bad)


def test_set_keys_replaces_the_shortcuts_and_tells_the_page():
    t = Tester(App(Keys(), view, keys={"ctrl+a": Keys.a}))
    t.press("ctrl+a")
    t.click("Rebind")
    t.press("ctrl+a")  # no longer bound
    t.press("ctrl+b")
    assert t.state.hits == "ab"
    assert ["keys", ["ctrl+b"]] in t.patches


def test_set_keys_with_a_bad_handler_is_reported_and_changes_nothing(caplog):
    t = Tester(App(Keys(), view, keys={"ctrl+a": Keys.a}))
    t.click("Bad")
    t.press("ctrl+a")
    assert t.state.hits == "a"
    assert "keys:" in caplog.text
