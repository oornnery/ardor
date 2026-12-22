"""Fieldset, Banner, DescriptionList, RelativeTime and FileDrop through the whole app."""

from datetime import datetime, timedelta

import pytest

from ardor import (
    Accordion,
    Alert,
    App,
    Banner,
    DescriptionList,
    Fieldset,
    FileDrop,
    Input,
    Progress,
    RelativeTime,
    State,
)
from ardor.testing import Tester

NOW = datetime(2026, 1, 10, 12, 0)


class S(State):
    shown: bool = True
    locked: bool = False
    picked: tuple[str, ...] = ()

    def dismiss(self) -> None:
        self.shown = False

    def got(self, paths: tuple[str, ...]) -> None:
        self.picked = paths


def view(s: S):
    if s.shown:
        yield Banner("New version.", tone="info", icon="info", on_close=S.dismiss, key="banner")
    with Fieldset(legend="Address", description="Where to deliver.", disabled=s.locked, key="fs"):
        yield Input("", label="Rua")
    yield DescriptionList({"Name": "Ana", "Plan": "Pro"}, key="dl")
    yield FileDrop(on_pick=S.got, title="Soltar", multiple=True, key="drop")


def test_banner_close_runs_handler_and_removes_it():
    t = Tester(App(S(), view))
    t.send("banner", "close")
    assert not t.state.shown
    assert "New version." not in t.texts()


def test_banner_without_on_close_has_no_close_event():
    assert "close" not in Banner("Notice").events


def test_fieldset_disabled_follows_state():
    t = Tester(App(S(locked=True), view))
    assert t.find("fs").props["disabled"] is True


def test_description_list_takes_dict_or_pairs():
    assert DescriptionList({"a": 1}).props["items"] == [["a", "1"]]
    assert DescriptionList([("a", "b")]).props["items"] == [["a", "b"]]


@pytest.mark.parametrize("bad", ["diagonal"])
def test_description_list_rejects_bad_orientation(bad):
    with pytest.raises(ValueError, match="orientation"):
        DescriptionList({}, orientation=bad)


@pytest.mark.parametrize(
    ("delta", "text"),
    [
        (timedelta(seconds=10), "now"),
        (timedelta(minutes=3), "3 min ago"),
        (timedelta(hours=2), "2 h ago"),
        (timedelta(days=1), "1 day ago"),
        (timedelta(days=65), "2 months ago"),
        (timedelta(days=800), "2 years ago"),
        (-timedelta(days=3), "in 3 days"),
    ],
)
def test_relative_time_text(delta, text):
    assert RelativeTime(NOW - delta, now=NOW).props["text"] == text


def test_relative_time_keeps_full_date_for_the_title():
    node = RelativeTime(datetime(2026, 1, 10, 9, 5), now=NOW)
    assert node.props["full"] == "10/01/2026 09:05"
    assert node.props["datetime"] == "2026-01-10T09:05:00"


def test_file_drop_click_opens_dialog_and_delivers_paths():
    t = Tester(App(S(), view))
    t.transport.file_answers.append(("a.png", "b.png"))
    t.click("drop")
    t.settle()
    assert t.state.picked == ("a.png", "b.png")


def test_alert_close_event_only_with_on_close():
    assert "close" in Alert("Hi", on_close=S.dismiss).events
    assert "close" not in Alert("Hi").events


def test_accordion_single_is_a_prop_only_when_set():
    assert Accordion(single=True).props["single"] is True
    assert "single" not in Accordion().props


def test_progress_label_and_show_value_props():
    p = Progress(40, label="Envio", show_value=True)
    assert p.props["label"] == "Envio"
    assert p.props["show_value"] is True
    assert "show_value" not in Progress(40).props
