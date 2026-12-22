"""`save_file` under --web: the file the handler writes goes to the browser once, as a download."""

from __future__ import annotations

import asyncio
import http.client
import threading
import time
from pathlib import Path
from typing import Any

import pytest

from ardor import App, Button, State, save_file
from ardor.session import Session
from ardor.testing import iter_nodes
from ardor.transport import web

RUN_KEY = "t0ken"


class Report(State):
    name: str = "report.csv"
    size: int = 5

    how: str = "write"

    def ask(self) -> None:
        save_file(getattr(Report, self.how), name=self.name)

    def write(self, path: str) -> None:
        Path(path).write_bytes(b"x" * self.size)

    async def write_later(self, path: str) -> None:
        await asyncio.sleep(0.3)  # the file does not exist when the handler's coroutine is only started
        Path(path).write_bytes(b"late")

    def write_then_fail(self, path: str) -> None:
        Path(path).write_bytes(b"partial")
        raise RuntimeError("disk full")


def view(s: Report):
    yield Button("Save", on_click=Report.ask, key="save")


class Server:
    wait = 0.5

    def __init__(self, state: Report) -> None:
        self.transport = web.WebTransport(RUN_KEY)
        self.session = Session(App(state, view), self.transport)
        self.http = web._Server(("127.0.0.1", 0), web._handler(self.session, self.transport, RUN_KEY))
        threading.Thread(target=self.http.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        self.session.ready()
        self.session.drain()
        tree = self.session.tree
        assert tree is not None
        self.button = next(n.id for n in iter_nodes(tree) if n.key == "save")

    def save(self) -> str | None:
        """Click Save; the URL of the download the page is told to start, if any."""
        self.transport.outbox = out = type(self.transport.outbox)()
        self.session.event(self.button, "click")
        self.session.drain()
        time.sleep(self.wait)  # the dialog runs on its own thread, then the handler on the session's
        self.session.drain()
        patches = [p for m in _drain(out) if m.get("op") == "patch" for p in m["patches"] if p[0] == "download"]
        return patches[0][1] if patches else None

    def get(self, url: str) -> http.client.HTTPResponse:
        conn = http.client.HTTPConnection("127.0.0.1", self.http.server_address[1], timeout=3)
        conn.request("GET", url)
        return conn.getresponse()

    def close(self) -> None:
        self.http.shutdown()
        self.session.stop()
        self.transport.discard()


def _drain(box: Any) -> list[dict[str, Any]]:
    out = []
    while not box.empty():
        out.append(box.get())
    return out


def test_save_file_becomes_a_download_with_the_suggested_name_and_is_served_once() -> None:
    server = Server(Report())
    try:
        url = server.save()
        assert url
        assert url.startswith("/download/")
        response = server.get(url)
        assert response.status == 200
        assert response.read() == b"x" * 5
        assert "filename*=UTF-8''report.csv" in response.headers["Content-Disposition"]
        assert response.headers["Content-Disposition"].startswith("attachment")
        assert server.get(url).status == 404  # one time only
        assert server.transport.saves is not None
        deadline = time.monotonic() + 3  # the HTTP thread removes the file after the body is already here
        while any(server.transport.saves.iterdir()) and time.monotonic() < deadline:
            time.sleep(0.01)
        assert not any(server.transport.saves.iterdir())
    finally:
        server.close()


def test_a_download_needs_the_token() -> None:
    server = Server(Report())
    try:
        url = server.save()
        assert url
        assert server.get(url.split("?")[0]).status == 403
        assert server.get(url).status == 200  # the failed try did not use it up
    finally:
        server.close()


def test_the_suggested_name_cannot_leave_the_private_folder_or_break_the_header() -> None:
    server = Server(Report(name='../../etc/pa"ss\r\nX: y.txt'))
    try:
        url = server.save()
        assert url
        header = server.get(url).headers["Content-Disposition"]
        assert "/" not in header.split("''")[1]
        assert "\n" not in header
        assert '"' not in header
        assert server.transport.saves is not None
    finally:
        server.close()


def test_a_save_over_the_size_cap_is_refused_and_removed(monkeypatch) -> None:
    monkeypatch.setattr(web, "MAX_DOWNLOAD", 4)
    server = Server(Report())
    try:
        assert server.save() is None
        assert server.transport.saves is not None
        assert not any(server.transport.saves.iterdir())
    finally:
        server.close()


def test_an_async_handler_is_waited_for_before_the_download_starts() -> None:
    server = Server(Report(how="write_later"))
    try:
        server.wait = 1.0
        url = server.save()
        assert url
        assert server.get(url).read() == b"late"
    finally:
        server.close()


def test_a_handler_that_raises_after_writing_makes_no_download() -> None:
    server = Server(Report(how="write_then_fail"))
    try:
        assert server.save() is None
        assert server.transport.saves is not None
        assert not any(server.transport.saves.iterdir())
    finally:
        server.close()


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("evil\u202etxt.exe", "evil_txt.exe"),
        ("a\x85b\u200f.txt", "a_b_.txt"),
        ("CON", "_CON"),
        ("nul.txt", "_nul.txt"),
        ("com1 .txt", "_com1.txt"),
        ("console.txt", "console.txt"),
        ("a" * 300 + ".pdf", "a" * 116 + ".pdf"),
    ],
)
def test_the_file_name_is_safe_and_keeps_its_extension(name: str, expected: str) -> None:
    assert web._file_name(name) == expected


def test_a_big_download_arrives_whole_and_one_over_the_cap_is_refused(monkeypatch) -> None:
    server = Server(Report(size=3 * web.MEDIA_CHUNK + 1))
    try:
        url = server.save()
        assert url
        assert len(server.get(url).read()) == 3 * web.MEDIA_CHUNK + 1  # several chunks
        url = server.save()
        assert url
        monkeypatch.setattr(web, "MAX_DOWNLOAD", web.MEDIA_CHUNK)  # the cap fell after the check at write time
        assert server.get(url).status == 413
    finally:
        server.close()


def test_a_save_nobody_downloads_is_dropped_after_the_wait(monkeypatch) -> None:
    server = Server(Report())
    try:
        first = server.save()
        assert first
        monkeypatch.setattr(web, "DOWNLOAD_TTL", -1)
        assert server.save()  # the next save drops the stale one
        assert server.get(first).status == 404
    finally:
        server.close()
