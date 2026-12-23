"""Small API gaps: NavItem badge, window hide/show, media_url, plain ChatMessage, Button tooltip name."""

import http.client
import threading
import time
from pathlib import Path
from urllib.parse import parse_qs, quote, urlsplit

import pytest

from ardor import App, Button, ChatMessage, NavItem, State, Text, media_url, window
from ardor.testing import Tester
from ardor.transport.web import WebTransport


class S(State):
    url: str = ""

    def hide(self) -> None:
        window("hide")

    def show(self) -> None:
        window("show")

    def pick(self, path: str) -> None:
        self.url = media_url(path)


def view(s: S):
    yield Button("Hide", on_click=S.hide)
    yield Button("Show", on_click=S.show)


def picked(allowed: list[Path], path: Path | str) -> Tester[S]:
    """An app that allows `allowed`; a click runs `media_url(path)` in a handler."""
    t = Tester(App(S(), lambda s: [Button("Go", on_click=S.pick, value=str(path))], media=allowed))
    t.click("Go")
    return t


# ---------------------------------------------------------------- NavItem badge


@pytest.mark.parametrize(("badge", "shown"), [(3, "3"), ("new", "new"), (0, None), ("", None), (None, None)])
def test_navitem_badge_is_hidden_when_empty(badge, shown) -> None:
    assert NavItem("Messages", badge=badge).props.get("badge") == shown


@pytest.mark.parametrize("badge", [-1, True, 1.5, ["a"]])
def test_navitem_badge_rejects_other_values(badge) -> None:
    with pytest.raises(ValueError, match="NavItem: badge must be"):
        NavItem("Messages", badge=badge)


# ---------------------------------------------------------------- window hide and show


def test_window_hide_and_show_reach_the_transport() -> None:
    t = Tester(App(S(), view))
    t.click("Hide")
    t.click("Show")
    assert [m["action"] for m in t.transport.messages if m["op"] == "window"] == ["hide", "show"]


# ---------------------------------------------------------------- media_url


def test_media_url_gives_a_url_for_a_file_in_an_allowed_folder(tmp_path: Path) -> None:
    song = tmp_path / "song.mp3"
    song.write_bytes(b"x")
    assert picked([tmp_path], song).state.url == song.resolve().as_uri()


def test_media_url_works_in_a_view(tmp_path: Path) -> None:
    song = tmp_path / "song.mp3"
    song.write_bytes(b"x")
    t = Tester(App(S(), lambda s: [Text(media_url(song))], media=[tmp_path]))
    assert t.texts() == [song.resolve().as_uri()]


def test_media_url_refuses_a_file_outside_the_folders(tmp_path: Path) -> None:
    inside, outside = tmp_path / "in", tmp_path / "out"
    inside.mkdir()
    outside.mkdir()
    (outside / "secret.txt").write_text("x")
    assert picked([inside], outside / "secret.txt").state.url == ""


def test_media_url_refuses_dot_dot_traversal(tmp_path: Path) -> None:
    inside = tmp_path / "in"
    inside.mkdir()
    (tmp_path / "secret.txt").write_text("x")
    assert picked([inside], inside / ".." / "secret.txt").state.url == ""


def test_media_url_refuses_a_symlink_that_leaves_the_folder(tmp_path: Path) -> None:
    inside = tmp_path / "in"
    inside.mkdir()
    (tmp_path / "secret.txt").write_text("x")
    (inside / "link.txt").symlink_to(tmp_path / "secret.txt")
    assert picked([inside], inside / "link.txt").state.url == ""


def test_media_url_refuses_a_folder_and_a_missing_file(tmp_path: Path) -> None:
    for path in (tmp_path, tmp_path / "missing.mp3"):
        assert picked([tmp_path], path).state.url == ""


def test_media_url_refuses_everything_without_allowed_folders(tmp_path: Path) -> None:
    (tmp_path / "a.mp3").write_bytes(b"x")
    assert picked([], tmp_path / "a.mp3").state.url == ""


def test_media_url_raises_a_clear_error(tmp_path: Path) -> None:
    t = Tester(App(S(), view, media=[tmp_path]))
    with pytest.raises(ValueError, match="path must be inside App"):
        t.session.media_url("/etc/passwd")
    with pytest.raises(ValueError, match="path must be a file"):
        t.session.media_url(tmp_path)
    with pytest.raises(ValueError, match="allows no folders"):
        Tester(App(S(), view)).session.media_url(tmp_path)


def test_app_media_must_be_existing_folders(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="media must be existing folders"):
        App(S(), view, media=[tmp_path / "nope"])


# ---------------------------------------------------------------- ChatMessage plain text


def test_chat_message_plain_text_is_escaped_and_keeps_line_breaks() -> None:
    html = ChatMessage("**a** <b>x</b>\nsecond", markdown=False).props["html"]
    assert html == "<p>**a** &lt;b&gt;x&lt;/b&gt;<br>second</p>"


def test_chat_message_is_markdown_by_default() -> None:
    assert "<strong>a</strong>" in ChatMessage("**a**").props["html"]


@pytest.mark.parametrize("bad", ["no"])
def test_chat_message_markdown_must_be_a_bool(bad) -> None:
    with pytest.raises(ValueError, match="markdown must be True or False"):
        ChatMessage("a", markdown=bad)


# ---------------------------------------------------------------- media over --web


@pytest.fixture
def web_media(tmp_path: Path, monkeypatch):
    from ardor.transport import web

    monkeypatch.setenv("ARDOR_NO_BROWSER", "1")
    printed: list[str] = []
    monkeypatch.setattr("builtins.print", lambda *a, **k: printed.append(" ".join(map(str, a))))
    inside = tmp_path / "in"
    inside.mkdir()
    (inside / "a.txt").write_text("hello")
    (tmp_path / "secret.txt").write_text("secret")
    app = App(S(), view, media=[inside])
    thread = threading.Thread(target=web.run_web, args=(app,), kwargs={"smoke": 3}, daemon=True)
    thread.start()
    deadline = time.monotonic() + 3
    while not printed and time.monotonic() < deadline:
        time.sleep(0.01)
    url = printed[0].split(" at ")[1].removeprefix("http://")
    host, token = url.split("/#token=")
    yield host, token, inside, tmp_path
    thread.join(timeout=5)


def fetch(host: str, token: str, path: Path) -> tuple[int, bytes]:
    conn = http.client.HTTPConnection(host, timeout=3)
    conn.request("GET", WebTransport(token).media_url(path))
    response = conn.getresponse()
    return response.status, response.read()


def test_web_media_serves_an_allowed_file_only_with_its_key(web_media) -> None:
    host, token, inside, _ = web_media
    assert fetch(host, token, inside / "a.txt") == (200, b"hello")
    assert fetch(host, "wrong", inside / "a.txt")[0] == 403


def test_the_address_of_a_media_file_opens_nothing_else(web_media) -> None:
    host, token, inside, _ = web_media
    address = WebTransport(token).media_url(inside / "a.txt")
    assert token not in address
    key = parse_qs(urlsplit(address).query)["key"][0]
    (inside / "b.txt").write_text("other")
    for path in (f"/media?key={key}&path={quote(str(inside / 'b.txt'))}", f"/api/stream?token={key}"):
        conn = http.client.HTTPConnection(host, timeout=3)
        conn.request("GET", path)
        assert conn.getresponse().status == 403


def test_web_media_refuses_files_outside_the_folders(web_media) -> None:
    host, token, inside, root = web_media
    assert fetch(host, token, root / "secret.txt")[0] == 404
    assert fetch(host, token, inside / ".." / "secret.txt")[0] == 404


def test_html_takes_a_file_src_only_from_media_url() -> None:
    from ardor.html import _attr
    from ardor.media import Url

    assert _attr("src", Url("file:///srv/a.mp3"), {}) == 'src="file:///srv/a.mp3"'
    with pytest.raises(ValueError, match="URL rejected"):
        _attr("src", "file:///etc/passwd", {})


def fetch_range(host: str, token: str, path: Path, value: str) -> tuple[int, bytes, str | None]:
    conn = http.client.HTTPConnection(host, timeout=3)
    conn.request("GET", WebTransport(token).media_url(path), headers={"Range": value})
    response = conn.getresponse()
    return response.status, response.read(), response.getheader("Content-Range")


def test_web_media_serves_a_byte_range(web_media) -> None:
    host, token, inside, _ = web_media
    file = inside / "a.txt"  # "hello"
    assert fetch_range(host, token, file, "bytes=1-3") == (206, b"ell", "bytes 1-3/5")
    assert fetch_range(host, token, file, "bytes=3-") == (206, b"lo", "bytes 3-4/5")
    assert fetch_range(host, token, file, "bytes=-2") == (206, b"lo", "bytes 3-4/5")
    assert fetch_range(host, token, file, "bytes=0-99") == (200, b"hello", None)


def test_web_media_refuses_a_range_it_cannot_meet(web_media) -> None:
    host, token, inside, _ = web_media
    file = inside / "a.txt"
    for value in ("bytes=9-", "bytes=3-1", "bytes=-0", "bytes=-", "lines=1-2", "bytes=0-1,3-4"):
        assert fetch_range(host, token, file, value) == (416, b"", "bytes */5"), value
