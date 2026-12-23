"""`run_phone` with stand-ins for Toga and the Android classes: the server answers, and Back closes, returns, leaves."""

import asyncio
import sys
import time
from http.client import HTTPConnection
from types import ModuleType, SimpleNamespace
from urllib.parse import urlsplit

import pytest

from ardor import App, State, Text, navigate
from ardor.app import _parse_args
from ardor.session import Session
from ardor.transport import phone


class Home(State):
    seen: int = 0

    def count(self) -> None:
        self.seen += 1

    def open(self) -> None:
        navigate("detail")


class Shown:
    """What the test sees of the Android side: the key events, how often the app left the screen, the open layer."""

    def __init__(self) -> None:
        self.keys: list[tuple[str, str]] = []
        self.left = 0
        self.clients: list[object] = []
        self.finished = False
        self.layer = False
        self.theme = "light"
        self.painted: list[tuple[object, object]] = []
        self.app = None


@pytest.fixture
def shown(monkeypatch):
    out = Shown()
    native = SimpleNamespace(dispatchKeyEvent=out.keys.append, setWebViewClient=out.clients.append)

    class WebView:
        def __init__(self, url: str) -> None:
            self.url = url
            self._impl = SimpleNamespace(native=native)

        async def evaluate_javascript(self, code: str) -> object:
            if code == phone.OPEN_LAYER:
                return out.layer
            assert code == phone.BACKGROUND % out.theme
            return [out.theme == "dark", 10, 20, 30]

    class TogaApp:
        def __init__(self, formal_name: str) -> None:
            self.enabled = False
            back = SimpleNamespace(setEnabled=lambda on: setattr(self, "enabled", on))
            window = SimpleNamespace(getDecorView=lambda: paper("bars"))
            native = SimpleNamespace(
                moveTaskToBack=self._leave, getWindow=lambda: window, finishAndRemoveTask=self._finish
            )
            self._impl = SimpleNamespace(back_callback=back, native=native)
            self.loop = asyncio.new_event_loop()
            out.app = self

        def _leave(self, _any_activity: bool) -> None:
            out.left += 1

        def _finish(self) -> None:
            out.finished = True

        def startup(self) -> None:
            raise NotImplementedError

        def main_loop(self) -> None:
            self.startup()

    def paper(name: str) -> SimpleNamespace:
        return SimpleNamespace(setBackgroundColor=lambda color: out.painted.append((name, color)))

    icons = SimpleNamespace(
        setAppearanceLightStatusBars=lambda on: out.painted.append(("status icons dark", on)),
        setAppearanceLightNavigationBars=lambda on: out.painted.append(("navigation icons dark", on)),
    )
    frame = SimpleNamespace(getChildAt=lambda _index: paper("status"))
    layout = SimpleNamespace(getParent=lambda: frame)
    container = SimpleNamespace(native_content=SimpleNamespace(getParent=lambda: layout))
    toga = ModuleType("toga")
    window = SimpleNamespace(show=lambda: None, _impl=SimpleNamespace(container=container))
    vars(toga).update(App=TogaApp, WebView=WebView, Window=lambda title, content: window)
    view = ModuleType("android.view")

    class KeyEvent(tuple):
        ACTION_DOWN, ACTION_UP, KEYCODE_ESCAPE = "down", "up", "escape"

        def __new__(cls, action: str, code: str):
            return super().__new__(cls, (action, code))

    vars(view).update(KeyEvent=KeyEvent)
    graphics = ModuleType("android.graphics")
    vars(graphics).update(Color=SimpleNamespace(rgb=lambda *rgb: rgb))
    core = ModuleType("androidx.core.view")
    vars(core).update(WindowCompat=SimpleNamespace(getInsetsController=lambda _window, _view: icons))
    monkeypatch.setitem(sys.modules, "toga", toga)
    monkeypatch.setitem(sys.modules, "android.graphics", graphics)
    monkeypatch.setitem(sys.modules, "androidx", ModuleType("androidx"))
    monkeypatch.setitem(sys.modules, "androidx.core", ModuleType("androidx.core"))
    monkeypatch.setitem(sys.modules, "androidx.core.view", core)
    monkeypatch.setitem(sys.modules, "android", ModuleType("android"))
    monkeypatch.setitem(sys.modules, "android.view", view)
    monkeypatch.setattr(sys, "platform", "android")
    monkeypatch.setattr(phone, "_running", None)
    return out


def pages(state: Home):
    yield Text("page")


def run(app: App) -> Session:
    app.run()
    assert app._session is not None
    return app._session


def test_the_page_is_served_and_back_closes_then_returns_then_leaves(shown):
    session = run(App(Home(), pages={"home": pages, "detail": pages}, title="Phone"))
    assert shown.app.enabled
    address = urlsplit(shown.app.page.url)
    assert (address.scheme, address.hostname) == ("http", "127.0.0.1")
    server = HTTPConnection("127.0.0.1", address.port or 0, timeout=5)
    server.request("GET", "/")
    assert b"renderer.js" in server.getresponse().read()
    server.close()

    assert shown.clients == [None]  # outside links go to the browser
    with pytest.raises(NotImplementedError, match="save dialogs do not exist on Android"):
        session.transport.file_dialog("save", {})

    session.submit(session.apply_handler, Home.open).result(5)
    shown.layer = True
    asyncio.run(shown.app.back())
    assert shown.keys == [("down", "escape"), ("up", "escape")]
    assert session.page == "detail"

    shown.layer = False
    asyncio.run(shown.app.back())
    session.submit(lambda: None).result(5)
    assert (session.page, shown.left) == ("home", 0)

    asyncio.run(shown.app.back())
    assert shown.left == 1
    session.transport.close()


def test_the_system_bars_take_the_theme_of_the_page(shown):
    session = run(App(Home(), pages, title="Phone"))
    shown.theme = "dark"
    session.submit(session.set_theme, "dark").result(5)
    loop = shown.app.loop
    loop.call_later(0.05, loop.stop)
    loop.run_forever()
    rgb = (10, 20, 30)
    icons = [("status icons dark", False), ("navigation icons dark", False)]
    assert shown.painted == [("bars", rgb), ("status", rgb), *icons]
    session.transport.close()
    loop.close()


def test_a_screen_android_starts_again_shows_the_same_session(shown):
    session = run(App(Home(), pages, title="Phone"))
    session.submit(session.apply_handler, Home.count).result(5)
    first = shown.app.page.url
    assert App(Home(), pages, title="Phone").run() == Home(seen=1)
    assert shown.app.page.url == first
    session.transport.close()


def test_quitting_ends_the_screen_and_the_next_one_starts_again(shown):
    session = run(App(Home(), pages, title="Phone"))
    first, server = shown.app.page.url, phone._running
    session.quit()
    shown.app.loop.call_later(0.05, shown.app.loop.stop)
    shown.app.loop.run_forever()
    assert shown.finished
    deadline = time.monotonic() + 5
    while phone._running is server and time.monotonic() < deadline:
        time.sleep(0.01)
    session = run(App(Home(), pages, title="Phone"))
    assert shown.app.page.url != first
    session.transport.close()


def test_run_phone_is_for_android_only():
    with pytest.raises(RuntimeError, match="Android"):
        phone.run_phone(App(Home(), pages))


def test_the_arguments_another_app_sends_are_ignored(monkeypatch):
    monkeypatch.setattr("sys.argv", ["app", "--dev", "--page", "admin"])
    assert _parse_args().page == "admin"
    monkeypatch.setattr("sys.platform", "android")
    args = _parse_args()
    assert (args.dev, args.page) == (False, None)
