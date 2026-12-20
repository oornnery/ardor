"""TimePicker: `datetime.time` value, 12 h format, step, limits and validation of what comes from the page."""

from datetime import time

import pytest

from ardor import App, State, TimePicker
from ardor.testing import Tester


class S(State):
    start: time | None = time(9, 30)
    slot: time | None = None
    clock: time | None = None


def view(s: S):
    yield TimePicker(S.start, key="start", clearable=True)
    yield TimePicker(S.slot, key="slot", step=15, min=time(8), max=time(18))
    yield TimePicker(S.clock, key="clock", seconds=True, hour12=True)


def fresh() -> Tester[S]:
    return Tester(App(S(), view))


def test_value_goes_to_the_page_as_text_and_back_as_time():
    t = fresh()
    assert t.find("start").props["value"] == "09:30"
    assert t.find("start").props["clearable"] is True
    t.change("start", "14:05")
    assert t.state.start == time(14, 5)


def test_empty_text_clears_to_none():
    t = fresh()
    t.change("start", "")
    assert t.state.start is None


def test_seconds_and_12_hour_props():
    props = fresh().find("clock").props
    assert props["seconds"] is True
    assert props["hour12"] is True
    t = fresh()
    t.change("clock", "23:15:42")
    assert t.state.clock == time(23, 15, 42)


@pytest.mark.parametrize("data", ["07:45", "18:15", "10:20", "10:30:15", "25:00", "9:30", 930, None, ["10:00"]])
def test_rejects_out_of_limits_off_step_and_malformed(data):
    t = fresh()
    t.change("slot", data)
    assert t.state.slot is None


def test_accepts_limits_inside_the_step():
    t = fresh()
    t.change("slot", "08:00")
    t.change("slot", "17:45")
    assert t.state.slot == time(17, 45)
    assert t.find("slot").props["min"] == "08:00"


def test_seconds_rejected_without_seconds_prop():
    t = fresh()
    t.change("start", "10:00:30")
    assert t.state.start == time(9, 30)


def test_bad_arguments_and_bad_state_value():
    with pytest.raises(ValueError, match="step"):
        TimePicker(None, step=0)
    with pytest.raises(ValueError, match="min"):
        TimePicker(None, min=time(10), max=time(9))
    with pytest.raises(TypeError):
        TimePicker("09:30")


def test_on_change_gets_a_validated_time():
    got = []

    class Spy(State):
        def changed(self, value: time | None) -> None:
            got.append(value)

    t = Tester(App(Spy(), lambda s: TimePicker(step=15, min=time(8), on_change=Spy.changed, key="tp")))
    for data in ("25:99", "03:00", "09:07", 5, "09:15", ""):
        t.send("tp", "change", data)
    assert got == [time(9, 15), None]
