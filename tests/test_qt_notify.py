"""The Qt notification route: a failing D-Bus call falls back, a working one says "system". Nothing real is sent."""

import os
import sys
import threading
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import pytest

from ardor import desktop

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="the D-Bus notification is Linux only")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
qt_desktop = pytest.importorskip("ardor.transport.qt_desktop", exc_type=ImportError)


class FakeSession:
    def __init__(self) -> None:
        self.posted: list[Any] = []
        self.toasts: list[str] = []

    def post(self, handler: Any, data: Any, _target: Any) -> None:
        self.posted.append(data)

    def submit(self, fn: Any, title: str, _text: Any) -> None:
        self.toasts.append(title)

    def notify(self, *_: Any) -> None: ...

    app = SimpleNamespace(title="Phone", icon="/app/phone.png")


def host_with(monkeypatch: pytest.MonkeyPatch, call: Any) -> Any:
    host = qt_desktop.QtDesktop(qt_desktop.QObject(), headless=True)
    monkeypatch.setattr(host, "run", lambda fn: fn())
    monkeypatch.setattr(host, "_notify_call", call)
    monkeypatch.setattr(host, "_listen", lambda bus: None)
    return host


def send(host: Any) -> FakeSession:
    session = FakeSession()
    note = desktop.Notice("Backup done", "", None, "k", on_result=lambda *_: None)
    host.notify(session, note, None)
    return session


def test_a_failing_dbus_call_falls_back_to_the_toast_and_says_so(monkeypatch):
    def broken(session, note, clicks):
        raise RuntimeError("QMetaMethod invocation failed.")

    session = send(host_with(monkeypatch, broken))
    assert session.toasts == ["Backup done"]
    assert session.posted == ["toast"]


def test_a_working_dbus_call_is_reported_as_system(monkeypatch):
    host = host_with(monkeypatch, lambda session, note, clicks: 7)
    session = send(host)
    assert session.posted == ["system"]
    assert session.toasts == []
    assert host.ids == {"k": 7}


def test_notify_args_quote_every_string_for_gdbus():
    args = qt_desktop.notify_args(
        "ardor", replaces=7, icon="", title="it's", text="a\\b", actions=["default", "Open"], stay=False
    )
    assert args == ["'ardor'", "7", "''", "'it\\'s'", "'a\\\\b'", "['default', 'Open']", "{}", "-1"]


def test_gdbus_notify_reads_the_id_the_service_returns(tmp_path: Path):
    fake = tmp_path / "gdbus"
    fake.write_text("#!/bin/sh\necho '(uint32 9,)'\n")
    fake.chmod(0o755)
    assert qt_desktop.gdbus_notify(str(fake), []) == 9


def test_gdbus_notify_answers_zero_when_the_call_fails(tmp_path: Path):
    fake = tmp_path / "gdbus"
    fake.write_text("#!/bin/sh\necho 'no service' >&2\nexit 1\n")
    fake.chmod(0o755)
    assert qt_desktop.gdbus_notify(str(fake), []) == 0


def test_a_notification_that_stays_is_urgent_and_has_no_time_limit():
    args = qt_desktop.notify_args("Phone", replaces=0, icon="", title="Ana", text="", actions=[], stay=True)
    assert args[0] == "'Phone'"
    assert args[-2:] == ["{'urgency': <byte 2>}", "0"]


def call_note() -> desktop.Notice:
    return desktop.Notice("Ana", "", None, "call", actions=(("Answer", answer), ("Decline", decline)))


def answer(_state: Any) -> None: ...
def decline(_state: Any) -> None: ...


def test_each_button_runs_its_own_handler(monkeypatch):
    host = host_with(monkeypatch, lambda session, note, clicks: 7)
    session = FakeSession()
    ran: list[Any] = []
    monkeypatch.setattr(session, "post", lambda handler, *_: ran.append(handler))
    host.notify(session, call_note(), None)
    host.receiver.action_invoked(7, "1")
    host.receiver.action_invoked(7, "default")  # no on_click: the body does nothing
    host.receiver.action_invoked(8, "0")  # another app's notification
    assert ran == [decline]
    host.receiver.action_invoked(7, "0")
    assert ran == [decline, answer]


def test_the_service_gets_the_app_name_its_icon_and_the_buttons(monkeypatch):
    calls: list[list[str]] = []
    monkeypatch.setattr(qt_desktop.shutil, "which", lambda name: "/bin/gdbus")
    yes = SimpleNamespace(value=lambda: True)
    service = SimpleNamespace(isServiceRegistered=lambda name: yes)
    bus = SimpleNamespace(isConnected=lambda: True, interface=lambda: service)
    answered = SimpleNamespace(arguments=lambda: [["actions", "body"]])
    iface = SimpleNamespace(setTimeout=lambda ms: None, call=lambda method: answered)
    monkeypatch.setattr(qt_desktop, "QDBusConnection", SimpleNamespace(sessionBus=lambda: bus))
    monkeypatch.setattr(qt_desktop, "QDBusInterface", lambda *_: iface)
    monkeypatch.setattr(qt_desktop, "gdbus_notify", lambda program, args: calls.append(args) or 7)
    host = qt_desktop.QtDesktop(qt_desktop.QObject(), headless=True)
    monkeypatch.setattr(host, "run", lambda fn: fn())
    monkeypatch.setattr(host, "_listen", lambda bus: None)
    host.notify(cast("Any", FakeSession()), call_note(), None)
    (args,) = calls
    assert args[0] == "'Phone'"
    assert args[2] == "'/app/phone.png'"
    assert args[5] == "['0', 'Answer', '1', 'Decline']"


def test_a_missing_gdbus_is_logged_once(monkeypatch, caplog):
    qt_desktop._warn_no_gdbus.cache_clear()
    monkeypatch.setattr(qt_desktop.shutil, "which", lambda name: None)
    service = SimpleNamespace(isServiceRegistered=lambda name: SimpleNamespace(value=lambda: True))
    bus = SimpleNamespace(isConnected=lambda: True, interface=lambda: service)
    monkeypatch.setattr(qt_desktop, "QDBusConnection", SimpleNamespace(sessionBus=lambda: bus))
    host = qt_desktop.QtDesktop(qt_desktop.QObject(), headless=True)
    monkeypatch.setattr(host, "run", lambda fn: fn())
    session = FakeSession()
    host.notify(cast("Any", session), call_note(), None)
    host.notify(cast("Any", session), call_note(), None)
    assert session.toasts == ["Ana", "Ana"]
    (line,) = [r.getMessage() for r in caplog.records if r.levelname == "WARNING"]
    assert "gdbus" in line
    assert "without buttons" in line


def test_dismiss_closes_the_notification_of_the_key_once(monkeypatch):
    closed: list[Any] = []
    monkeypatch.setattr(qt_desktop.shutil, "which", lambda name: "/bin/gdbus")
    monkeypatch.setattr(qt_desktop, "gdbus_call", lambda program, method, args: closed.append((method, args)) or "")
    host = host_with(monkeypatch, lambda session, note, clicks: 7)
    host.notify(cast("Any", FakeSession()), call_note(), None)
    host.dismiss("call")
    host.dismiss("call")
    host.dismiss("other")
    assert closed == [("CloseNotification", ["7"])]
    assert host.receiver.clicks == {}


def test_the_signals_reach_the_gui_thread_when_a_handler_makes_the_host():
    anchor, made = qt_desktop.QObject(), []
    worker = threading.Thread(target=lambda: made.append(qt_desktop.QtDesktop(anchor, headless=True)))
    worker.start()
    worker.join()
    assert made[0].receiver.thread() is anchor.thread()


def test_quitting_closes_only_the_notifications_that_stay(monkeypatch):
    closed: list[Any] = []
    ids = iter((7, 8))
    monkeypatch.setattr(qt_desktop.shutil, "which", lambda name: "/bin/gdbus")
    monkeypatch.setattr(qt_desktop, "gdbus_call", lambda program, method, args: closed.append((method, args)) or "")
    host = host_with(monkeypatch, lambda session, note, clicks: next(ids))
    session = cast("Any", FakeSession())
    host.notify(session, desktop.Notice("Ana", "", None, None, stay=True), None)
    host.notify(session, desktop.Notice("Backup done", "", None, None), None)
    host._quitting()
    assert closed == [("CloseNotification", ["7"])]
