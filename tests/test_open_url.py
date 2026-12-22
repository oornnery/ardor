"""`open_url` and `MenuItem(href=)`: nothing opens a real browser."""

from __future__ import annotations

import queue

import pytest

from ardor import App, Button, DropdownMenu, MenuItem, State, Tray, open_url
from ardor.testing import Tester
from ardor.transport import native, web

URL = "https://github.com/oornnery/ardor"


class Lab(State):
    def go_good(self) -> None:
        open_url(URL)

    def go_file(self) -> None:
        open_url("file:///etc/passwd")


def view(s):
    yield Button("good", on_click=Lab.go_good, key="good")
    yield Button("file", on_click=Lab.go_file, key="file")
    yield DropdownMenu("Help", items=[MenuItem("GitHub", href=URL)], key="menu")


def test_open_url_asks_the_transport_to_open_an_https_address():
    t = Tester(App(Lab(), view))
    t.click("good")
    assert t.urls == [URL]
    t.close()


def test_open_url_refuses_anything_but_http_and_https():
    t = Tester(App(Lab(), view))
    t.click("file")
    assert t.urls == []
    assert len([p for p in t.patches if p[0] == "toast"]) == 1
    t.close()


@pytest.mark.parametrize(
    "bad", ["javascript:alert(1)", "ftp://a.b", "https://", "//a.b", "https://a b", "", "mailto:a@b.c"]
)
def test_validation_rejects(bad):
    with pytest.raises(ValueError, match="only http and https"):
        MenuItem("x", href=bad)


def test_menu_item_href_opens_the_address():
    t = Tester(App(Lab(), view))
    t.send("menu", "item:0")
    assert t.urls == [URL]
    t.close()


def test_menu_item_href_cannot_go_with_on_click_or_to():
    with pytest.raises(ValueError, match="href="):
        MenuItem("x", Lab.go_good, href=URL)
    with pytest.raises(ValueError, match="href="):
        MenuItem("x", to="home", href=URL)


def test_tray_menu_refuses_href():
    with pytest.raises(ValueError, match="href="):
        Tray("bell", menu=[MenuItem("x", href=URL)])


def test_native_open_url_hands_the_address_to_the_system(monkeypatch):
    calls: list[str] = []
    monkeypatch.setattr(native.webbrowser, "open", lambda url: calls.append(url) or True)
    native.NativeTransport().open_url(URL)
    assert calls == [URL]


def test_native_open_url_fails_clearly_when_the_system_refuses(monkeypatch):
    monkeypatch.setattr(native.webbrowser, "open", lambda url: False)
    with pytest.raises(OSError, match="did not open"):
        native.NativeTransport().open_url(URL)


def test_web_open_url_sends_a_patch_for_the_page_to_open_a_tab():
    transport = web.WebTransport.__new__(web.WebTransport)
    transport.outbox = queue.Queue()
    transport.open_url(URL)
    assert transport.outbox.get_nowait() == {"op": "patch", "patches": [["open_url", URL]]}
