"""EventCalendar: events, and a move, open or create that is checked against them."""

from datetime import date, datetime, timedelta
from typing import Any

import pytest

from ardor import App, CalendarEvent, EventCalendar, EventMove, State
from ardor.testing import Tester

EVENTS = (
    CalendarEvent("a", "All day", date(2026, 5, 4)),
    CalendarEvent("b", "Call", datetime(2026, 5, 5, 14, 30), color="info"),
    CalendarEvent("c", "Trip", date(2026, 5, 6), date(2026, 5, 8), "success"),
    CalendarEvent("d", "Workshop", datetime(2026, 5, 7, 9), datetime(2026, 5, 7, 11)),
)


class Plan(State):
    events: tuple[CalendarEvent, ...] = EVENTS
    opened: str = ""
    created: object = None
    moves: int = 0

    def move(self, move: EventMove) -> None:
        self.events = move.apply(self.events)
        self.moves += 1

    def open(self, event: CalendarEvent) -> None:
        self.opened = event.id

    def create(self, day: date) -> None:
        self.created = day


def make_tester() -> Tester:
    def view(s: Plan):
        yield EventCalendar(s.events, on_move=Plan.move, on_open=Plan.open, on_create=Plan.create, key="cal")

    return Tester(App(Plan(), view))


def by_id(t: Tester) -> dict[str, CalendarEvent]:
    return {e.id: e for e in t.state.events}


def test_events_go_to_the_page_as_text():
    t = make_tester()
    assert t.find("cal").props["events"] == [
        {"id": "a", "title": "All day", "start": "2026-05-04"},
        {"id": "b", "title": "Call", "start": "2026-05-05T14:30", "color": "info"},
        {"id": "c", "title": "Trip", "start": "2026-05-06", "end": "2026-05-08", "color": "success"},
        {"id": "d", "title": "Workshop", "start": "2026-05-07T09:00", "end": "2026-05-07T11:00"},
    ]


def test_moving_an_event_keeps_its_time_and_shifts_its_end():
    t = make_tester()
    t.send("cal", "move", ["a", "2026-05-20"])
    t.send("cal", "move", ["b", "2026-05-21"])
    t.send("cal", "move", ["c", "2026-05-10"])
    t.send("cal", "move", ["d", "2026-05-12"])
    got = by_id(t)
    assert got["a"].start == date(2026, 5, 20)
    assert got["b"].start == datetime(2026, 5, 21, 14, 30)
    assert (got["c"].start, got["c"].end) == (date(2026, 5, 10), date(2026, 5, 12))
    assert (got["d"].start, got["d"].end) == (datetime(2026, 5, 12, 9), datetime(2026, 5, 12, 11))
    assert t.state.moves == 4


@pytest.mark.parametrize(
    "bad",
    [
        ["zzz", "2026-05-20"],
        ["a", "2026-02-30"],
        ["a", "2026-13-01"],
        ["a", "tomorrow"],
        ["a", "2026-5-2"],
        ["a", 20260520],
        ["a", None],
        [1, "2026-05-20"],
        ["a"],
        ["a", "2026-05-20", "x"],
        "a",
        None,
    ],
)
def test_a_bad_move_is_refused(bad):
    t = make_tester()
    t.send("cal", "move", bad)
    assert t.state.moves == 0
    assert t.state.events == EVENTS


def test_open_gets_the_event_and_create_gets_the_day():
    t = make_tester()
    t.send("cal", "open", "c")
    assert t.state.opened == "c"
    t.send("cal", "create", "2026-05-30")
    assert t.state.created == date(2026, 5, 30)
    for bad in ("zzz", 3, None, ["c"]):
        t.send("cal", "open", bad)
    for bad in ("30/05/2026", "2026-05-3", 5, None):
        t.send("cal", "create", bad)
    assert (t.state.opened, t.state.created) == ("c", date(2026, 5, 30))


def test_without_handlers_the_calendar_is_read_only():
    t = Tester(App(State(), lambda s: EventCalendar(EVENTS, key="cal")))
    node = t.find("cal")
    assert node.events == {}
    assert not {"movable", "openable", "creatable"} & node.props.keys()


def test_move_apply_returns_new_events_and_leaves_the_old_ones():
    move = EventMove(EVENTS[2], date(2026, 6, 1))
    out = move.apply(EVENTS)
    assert out[2].start == date(2026, 6, 1)
    assert out[2].end == date(2026, 6, 1) + timedelta(days=2)
    assert EVENTS[2].start == date(2026, 5, 6)
    assert [e.id for e in out] == ["a", "b", "c", "d"]


@pytest.mark.parametrize(
    "args",
    [
        {"id": "", "title": "x", "start": date(2026, 1, 1)},
        {"id": "x", "title": "x", "start": "2026-01-01"},
        {"id": "x", "title": "x", "start": date(2026, 1, 2), "end": date(2026, 1, 1)},
        {"id": "x", "title": "x", "start": date(2026, 1, 1), "end": datetime(2026, 1, 2)},
        {"id": "x", "title": "x", "start": date(2026, 1, 1), "color": "pink"},
    ],
)
def test_bad_events_are_refused(args):
    with pytest.raises(ValueError, match="event"):
        CalendarEvent(**args)


def test_calendar_arguments_are_checked():
    with pytest.raises(ValueError, match="unique"):
        EventCalendar((EVENTS[0], EVENTS[0]))
    bad: list[dict[str, Any]] = [{"view": "year"}, {"first_day": 2}, {"max_events": 0}]
    for args in bad:
        with pytest.raises(ValueError, match="view is month or week"):
            EventCalendar(EVENTS, **args)
