"""Desktop notifications and the system tray, through the `Tester` (nothing is shown on any desktop)."""

import logging
from typing import Any, cast

import pytest

from ardor import (
    App,
    Button,
    MenuCheck,
    MenuItem,
    MenuSeparator,
    MenuSub,
    State,
    Text,
    Tray,
    dismiss_notification,
    notify,
    quit_app,
    toast,
)
from ardor.session import Session
from ardor.testing import Tester
from ardor.transport.web import WebTransport


class Job(State):
    paused: bool = False
    opened: int = 0
    loud: bool = False
    last: str = ""

    def ping(self) -> None:
        notify("Backup done", "12 files", key="backup", on_click=Job.report)

    def ping_quiet(self) -> None:
        notify("Plain")

    def report(self) -> None:
        self.opened += 1
        toast("Report opened")

    def pause(self) -> None:
        self.paused = True
        toast("Paused")

    def resume(self) -> None:
        self.paused = False

    def set_loud(self, on: bool) -> None:
        self.loud = on

    def leave(self) -> None:
        quit_app()

    def pick(self, name: str) -> None:
        self.last = name


def view(s: Job):
    yield Button("Ping", on_click=Job.ping)
    yield Button("Quiet", on_click=Job.ping_quiet)
    yield Text(f"opened {s.opened}")


def menu(s: Job):
    yield MenuItem("Resume" if s.paused else "Pause", Job.resume if s.paused else Job.pause)
    yield MenuCheck("Loud", s.loud, on_change=Job.set_loud)
    yield MenuSub("Open", [MenuItem("Report", Job.report), MenuItem("Off", Job.report, disabled=True)])
    yield MenuSeparator()
    yield MenuItem("Quit", Job.leave)


def open_app(**options) -> Tester[Job]:
    tray = Tray("bell", tooltip="Job", menu=menu, **options.pop("tray", {}))
    return Tester(App(Job(), view, tray=tray, **options))


# ---------------------------------------------------------------- notify


@pytest.mark.parametrize(
    "args",
    [
        ("",),
        ("   ",),
        (1,),
        ("x" * 129,),
        ("ok", "t" * 1025),
        ("ok", 5),
    ],
)
def test_notify_rejects_a_bad_title_or_text(args):
    with pytest.raises(ValueError, match="notify"):
        notify(*args)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"key": ""},
        {"key": "k" * 65},
        {"on_click": "later"},
        {"icon": "no-such-lucide-icon"},
        {"icon": "/nowhere/a.png"},
        {"actions": [("Answer", None)]},
        {"actions": [("", Button)]},
        {"actions": ("Answer", Button)},
    ],
)
def test_notify_rejects_a_bad_key_icon_or_handler(kwargs):
    with pytest.raises(ValueError, match="notify"):
        notify("ok", **kwargs)


def test_notify_outside_a_handler_still_needs_a_handler_after_it_validates():
    with pytest.raises(RuntimeError, match="only works inside a handler"):
        notify("ok")


def test_tray_accepts_a_lucide_name_and_a_local_image(tmp_path):
    png = tmp_path / "a.png"
    png.write_bytes(b"x")
    assert Tray(str(png)).icon == str(png.resolve())
    assert Tray("bell").icon == "bell"


def test_notify_is_recorded_by_the_transport_and_shows_no_toast():
    t = open_app()
    t.click("Ping")
    assert t.notifications == [("Backup done", "12 files")]
    assert t.toasts == []
    t.close()


def test_clicking_the_notification_runs_its_handler_with_effects():
    t = open_app()
    t.click("Ping")
    t.click_notification()
    assert t.state.opened == 1
    assert t.toasts == ["Report opened"]
    t.close()


class Phone(State):
    said: str = ""

    def ring(self) -> None:
        notify("Ana", key="call", stay=True, actions=[("Answer", Phone.answer), ("Decline", Phone.decline)])

    def answer(self) -> None:
        self.said = "answered"

    def decline(self) -> None:
        self.said = "declined"

    def gave_up(self) -> None:
        dismiss_notification("call")


def phone_view(s: Phone):
    yield Button("Ring", on_click=Phone.ring)
    yield Button("Give up", on_click=Phone.gave_up)


def test_a_button_of_the_notification_runs_its_handler():
    t = Tester(App(Phone(), phone_view))
    t.click("Ring")
    t.click_notification(action="Decline")
    assert t.state.said == "declined"
    t.click_notification(action="Answer")
    assert t.state.said == "answered"
    with pytest.raises(LookupError, match="Answer"):
        t.click_notification(action="Later")
    t.close()


def test_dismiss_notification_goes_by_key():
    t = Tester(App(Phone(), phone_view))
    t.click("Ring")
    t.click("Give up")
    assert t.dismissed_notifications == ["call"]
    t.close()
    with pytest.raises(ValueError, match="key"):
        dismiss_notification("")


def test_web_mode_tells_the_page_to_keep_and_to_dismiss():
    transport = WebTransport()
    session = Session(App(Phone(), phone_view), transport)
    session.ready()
    session.drain()
    session.post(Phone.ring, None, None)
    session.post(Phone.gave_up, None, None)
    session.drain()
    sent = []
    while not transport.outbox.empty():
        sent.append(transport.outbox.get_nowait())
    ops = [p for m in sent if m and m["op"] == "patch" for p in m["patches"] if "notif" in p[0]]
    assert [op for op, _ in ops] == ["notify", "dismiss_notification"]
    assert ops[0][1]["stay"] is True
    assert ops[1][1] == "call"
    session.stop()


def test_a_notification_without_on_click_has_no_click_to_run():
    t = open_app()
    t.click("Quiet")
    t.click_notification()
    assert t.state.opened == 0
    t.close()


def test_notify_falls_back_to_a_toast_when_the_system_cannot_show_it():
    t = open_app()
    t.transport.notifications_available = False
    t.click("Ping")
    t.settle()
    assert t.notifications == []
    assert t.toasts == ["Backup done"]
    t.close()


# ---------------------------------------------------------------- tray


def test_tray_menu_is_built_from_the_state_and_rebuilt_only_when_it_changes():
    t = open_app()
    assert t.tray.items == ["Pause", "Loud", "Open", "-", "Quit"]
    assert t.tray.tooltip == "Job"
    builds = t.transport.tray_builds
    t.click("Quiet")  # the state did not change: the same menu is not handed over again
    assert t.transport.tray_builds == builds
    t.tray.pick("Pause")
    assert t.tray.items[0] == "Resume"
    assert t.transport.tray_builds == builds + 1
    t.close()


def test_tray_handler_runs_with_a_draft_and_its_effects():
    t = open_app()
    t.tray.pick("Pause")
    assert t.state.paused is True
    assert "Paused" in t.toasts
    t.tray.pick("Resume")
    assert t.state.paused is False
    t.close()


def test_tray_check_item_flips_and_a_submenu_item_is_found():
    t = open_app()
    t.tray.pick("Loud")
    assert t.state.loud is True
    t.tray.pick("Report")
    assert t.state.opened == 1
    t.close()


def test_tray_disabled_and_unknown_items_cannot_be_picked():
    t = open_app()
    with pytest.raises(LookupError, match="disabled"):
        t.tray.pick("Off")
    with pytest.raises(LookupError, match="no tray item"):
        t.tray.pick("Nope")
    t.close()


def test_tray_quit_item_can_quit_the_app():
    t = open_app()
    t.tray.pick("Quit")
    assert t.transport.closed
    t.close()


def test_tray_click_runs_on_click_or_brings_the_window_back():
    t = open_app()
    t.tray.click()
    shown = [m["action"] for m in t.transport.messages if m["op"] == "window"]
    assert shown == ["show", "focus"]
    t.close()
    custom = open_app(tray={"on_click": Job.report})
    custom.tray.click()
    assert custom.state.opened == 1
    custom.close()


def test_a_static_tray_menu_is_built_once():
    app = App(Job(), view, tray=Tray("bell", menu=[MenuItem("Pause", Job.pause)]))
    t = Tester(app)
    t.click("Quiet")
    t.tray.pick("Pause")
    assert t.transport.tray_builds == 1
    t.close()


@pytest.mark.parametrize(
    "item",
    [MenuItem("Go", to="home"), MenuCheck("Loud", True), MenuCheck("Loud", Job.loud, on_change=Job.set_loud), "text"],
)
def test_tray_rejects_a_menu_item_it_cannot_show(item):
    with pytest.raises(ValueError, match="Tray menu"):
        Tray("bell", menu=[item])


def test_tray_rejects_a_bad_icon_tooltip_or_handler():
    with pytest.raises(ValueError, match="Tray"):
        Tray("no-such-lucide-icon")
    with pytest.raises(ValueError, match="tooltip"):
        Tray("bell", tooltip="t" * 129)
    later: Any = "later"
    with pytest.raises(ValueError, match="on_click"):
        Tray("bell", on_click=later)


def test_app_takes_only_a_tray_for_tray():
    bell: Any = "bell"
    with pytest.raises(TypeError, match="tray="):
        App(Job(), view, tray=bell)


def test_a_bad_menu_function_shows_the_error_and_keeps_the_old_menu():
    flag = {"bad": False}

    def flaky(s: Job):
        if flag["bad"]:
            raise RuntimeError("boom")
        yield MenuItem("Pause", Job.pause)

    t = Tester(App(Job(), view, tray=Tray("bell", menu=flaky)))
    flag["bad"] = True
    t.click("Ping")  # state does not change, so the menu is not asked again
    t.tray.pick("Pause")  # state changes: the menu function runs and fails
    assert t.tray.items == ["Pause"]
    assert t.toasts[-1] == "Something went wrong"
    t.close()


def test_a_method_of_another_object_is_refused_as_a_handler(caplog):
    class Core:
        def pause(self) -> None:
            raise AssertionError("it would run with the state as its self")

    t = Tester(App(Job(), view, tray=Tray("bell", menu=[MenuItem("Pause", Core().pause)])))
    t.tray.pick("Pause")
    assert t.toasts[-1] == "Something went wrong"
    assert "Core.pause: a handler is a State method" in caplog.text
    t.close()


def test_the_app_tells_whether_the_tray_is_there():
    app = App(Job(), view, tray=Tray("bell"))
    assert app.tray_on is False
    t = Tester(app)
    assert app.tray_on is True
    t.close()


# ---------------------------------------------------------------- close to tray


def test_close_to_tray_hides_the_window_instead_of_closing():
    t = open_app(close_to_tray=True)
    assert t.try_close() is False
    assert "hide" in [m["action"] for m in t.transport.messages if m["op"] == "window"]
    assert not t.transport.closed
    t.close()


def test_closing_works_as_before_without_close_to_tray():
    t = open_app()
    assert t.try_close() is True
    assert not [m for m in t.transport.messages if m["op"] == "window"]
    t.close()


def test_quit_app_really_quits_with_close_to_tray():
    t = open_app(close_to_tray=True)
    t.tray.pick("Quit")
    assert t.transport.closed
    assert t.session.quitting
    t.close()


def test_close_to_tray_without_a_tray_does_not_hide_the_window():
    t = Tester(App(Job(), view, close_to_tray=True))
    assert t.try_close() is True
    t.close()


# ---------------------------------------------------------------- --web


def test_web_mode_warns_once_that_there_is_no_tray_and_keeps_closing_normal(caplog):
    app = App(Job(), view, tray=Tray("bell", menu=menu), close_to_tray=True)
    session = Session(app, WebTransport())
    with caplog.at_level(logging.WARNING, logger="ardor"):
        session.ready()
        session.drain()
        session.post(Job.pause, None, None)
        session.drain()
    warnings = [r.message for r in caplog.records if "Tray" in r.message]
    assert warnings == ["Tray is not available with --web (the browser has no tray)"]
    assert session.tray_on is False
    assert session.close() is True
    session.stop()


def test_web_mode_hands_notify_to_the_page_with_a_job_id_for_the_click():
    app = App(Job(), view)
    transport = WebTransport()
    session = Session(app, transport)
    session.ready()
    session.drain()
    session.post(Job.ping, None, None)
    session.drain()
    sent = []
    while not transport.outbox.empty():
        sent.append(transport.outbox.get_nowait())
    ops = [p for m in sent if m and m["op"] == "patch" for p in m["patches"] if p[0] == "notify"]
    assert len(ops) == 1
    props = ops[0][1]
    assert (props["title"], props["text"], props["key"]) == ("Backup done", "12 files", "backup")
    session.event(props["id"], "done", None)
    session.drain()
    assert cast("Job", session.state).opened == 1
    session.stop()


def test_showcase_desktop_page_notifies_and_counts_the_click():
    from ardor.showcase.app import build_app

    t = Tester(build_app())
    t.navigate("desktop")
    t.click("notify-me")
    assert t.notifications == [("Backup 1 finished", "12 files saved. Click to count it.")]
    t.click_notification()
    assert (t.state.chrome.notices, t.state.chrome.notice_clicks) == (1, 1)
    t.close()
