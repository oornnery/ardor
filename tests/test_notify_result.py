"""`notify(on_result=...)`: the app hears where the notification went."""

from typing import cast

from ardor import App, Button, State, Text, notify
from ardor.session import Session
from ardor.testing import Tester
from ardor.transport.web import WebTransport


class Job(State):
    shown: str = ""

    def ping(self) -> None:
        notify("Backup done", on_result=Job.where)

    def where(self, shown: str) -> None:
        self.shown = shown


def view(s: Job):
    yield Button("Ping", on_click=Job.ping)
    yield Text(s.shown)


def web_session() -> tuple[Session, WebTransport]:
    transport = WebTransport()
    session = Session(App(Job(), view), transport)
    session.ready()
    session.drain()
    session.post(Job.ping, None, None)
    session.drain()
    return session, transport


def result_job(transport: WebTransport) -> str:
    sent = []
    while not transport.outbox.empty():
        sent.append(transport.outbox.get_nowait())
    (props,) = [p[1] for m in sent if m and m["op"] == "patch" for p in m["patches"] if p[0] == "notify"]
    return props["result"]


def test_the_system_shows_it_and_on_result_says_system():
    t = Tester(App(Job(), view))
    t.click("Ping")
    assert t.state.shown == "system"
    t.close()


def test_when_the_system_refuses_the_toast_is_reported():
    t = Tester(App(Job(), view))
    t.transport.notifications_available = False
    t.click("Ping")
    assert t.state.shown == "toast"
    assert t.toasts == ["Backup done"]
    t.close()


def test_the_page_reports_where_it_showed_it():
    session, transport = web_session()
    session.event(result_job(transport), "done", "page")
    session.drain()
    assert cast("Job", session.state).shown == "page"
    session.stop()


def test_the_page_reports_a_toast_when_the_browser_refuses():
    session, transport = web_session()
    session.event(result_job(transport), "done", "toast")
    session.drain()
    assert cast("Job", session.state).shown == "toast"
    session.stop()


def test_the_page_cannot_report_a_place_that_does_not_exist():
    session, transport = web_session()
    session.event(result_job(transport), "done", "somewhere")
    session.drain()
    assert cast("Job", session.state).shown == ""
    session.stop()


def test_without_on_result_the_page_is_not_asked_to_report():
    session = Session(App(Job(), view), WebTransport())
    session.ready()
    session.drain()
    transport = cast("WebTransport", session.transport)
    session.post(lambda state: notify("plain"), None, None)
    session.drain()
    sent = []
    while not transport.outbox.empty():
        sent.append(transport.outbox.get_nowait())
    (props,) = [p[1] for m in sent if m and m["op"] == "patch" for p in m["patches"] if p[0] == "notify"]
    assert "result" not in props
    session.stop()
