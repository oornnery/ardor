"""The Qt notification route: a failing D-Bus call falls back, a working one says "system". Nothing real is sent."""

import os
import sys
from pathlib import Path
from typing import Any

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
    def broken(note, click):
        raise RuntimeError("QMetaMethod invocation failed.")

    session = send(host_with(monkeypatch, broken))
    assert session.toasts == ["Backup done"]
    assert session.posted == ["toast"]


def test_a_working_dbus_call_is_reported_as_system(monkeypatch):
    host = host_with(monkeypatch, lambda note, click: 7)
    session = send(host)
    assert session.posted == ["system"]
    assert session.toasts == []
    assert host.ids == {"k": 7}


def test_notify_args_quote_every_string_for_gdbus():
    args = qt_desktop.notify_args("it's", "a\\b", "", ["default", "Open"], 7)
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
