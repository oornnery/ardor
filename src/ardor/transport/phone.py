"""Android: the server of `--web` inside the app, shown by the system's web view through Toga.

The app's own `pyproject.toml` asks for `toga-android`, and this is the only module that touches it. See
`docs/packaging.md`, "Android".
"""

from __future__ import annotations

import asyncio
import sys
import threading
from collections.abc import Callable
from concurrent.futures import Future
from typing import TYPE_CHECKING, Any

from ..effects.effects import BACK
from .web import WebTransport, serving

if TYPE_CHECKING:
    from ..app import App
    from ..session import Session
    from ..state import State

ONLY_ANDROID = "run_phone() only works inside an Android app"
# a dialog, sheet, menu or drawer on screen; tooltips and toasts are `popover="manual"`
OPEN_LAYER = "!!document.querySelector('dialog:modal, [popover=auto]:popover-open')"
# [dark, red, green, blue] of the page once it is mounted in the theme asked for, else null; "system" takes either
BACKGROUND = """((mode) => {
  const dark = document.documentElement.classList.contains("dark");
  if (!document.getElementById("root").firstChild || (mode !== "system" && dark !== (mode === "dark"))) return null;
  const paint = document.createElement("canvas").getContext("2d", { willReadFrequently: true });
  paint.fillStyle = getComputedStyle(document.body).backgroundColor;
  paint.fillRect(0, 0, 1, 1);
  return [dark, ...paint.getImageData(0, 0, 1, 1).data.slice(0, 3)];
})("%s")"""
PAINT_TRIES = 100
PAINT_EVERY_S = 0.05


class PhoneTransport(WebTransport):
    """`--web` that also says when the page takes a theme (the system bars follow it) and when the app quits."""

    on_theme: Callable[[str], object] = staticmethod(lambda _mode: None)
    on_close: Callable[[], object] = staticmethod(lambda: None)

    def send(self, message: dict[str, Any]) -> None:
        super().send(message)
        if message["op"] == "mount":
            self.on_theme(message["theme"])
        elif message["op"] == "patch":
            for patch in message["patches"]:
                if patch[0] == "theme":
                    self.on_theme(patch[1])

    def close(self) -> None:
        super().close()
        self.on_close()

    def file_dialog(self, kind: str, options: dict[str, Any]) -> Any:
        raise NotImplementedError(f"{kind} dialogs do not exist on Android: Toga's web view has no files or downloads")


# Android runs the activity (and the app's `__main__`) again when the system theme or the language changes; the process
# is the same, so the new screen shows the session that was already running
_running: Future[tuple[Session, PhoneTransport, str]] | None = None


def _serve(app: App[Any], ready: Future[tuple[Session, PhoneTransport, str]]) -> None:
    global _running
    try:
        with serving(app, PhoneTransport) as (session, transport, server, url):
            ready.set_result((session, transport, url))
            server.serve_forever()
    except Exception as exc:
        if ready.done():
            raise
        ready.set_exception(exc)
    finally:
        _running = None  # it quit or did not start: the next screen of this process begins again


def run_phone(app: App[Any]) -> State:
    """Put the app on screen and return: Android runs the loop, and ends the process when it needs to."""
    if sys.platform != "android":  # before the server starts
        raise RuntimeError(ONLY_ANDROID)
    global _running
    running = _running
    if running is None:
        running = _running = Future()
        threading.Thread(target=_serve, args=(app, running), daemon=True, name="ardor-server").start()
    session, transport, url = running.result()
    _screen(app, session, transport, url).main_loop()
    return session.state


def _screen(app: App[Any], session: Session, transport: PhoneTransport, url: str) -> Any:
    """The Toga app that shows `url`."""
    if sys.platform != "android":  # and here for the type checker, which has none of these modules
        raise RuntimeError(ONLY_ANDROID)
    import toga
    from android.graphics import Color
    from android.view import KeyEvent
    from androidx.core.view import WindowCompat

    class Phone(toga.App):
        def startup(self) -> None:
            transport.on_theme = lambda mode: asyncio.run_coroutine_threadsafe(self.paint_bars(mode), self.loop)
            transport.on_close = lambda: self.loop.call_soon_threadsafe(self._impl.native.finishAndRemoveTask)
            self.page = toga.WebView(url=url)
            # without Toga's client an outside link goes to the phone's browser instead of taking the app's place
            self.page._impl.native.setWebViewClient(None)
            self.main_window = toga.Window(title=app.title, content=self.page)
            self.main_window.show()
            # Toga has no public hook for the Back button yet, only these two names of its Android backend
            self._impl.android_handleOnBackPressed = lambda: asyncio.ensure_future(self.back())
            self._impl.back_callback.setEnabled(True)

        async def paint_bars(self, mode: str) -> None:
            """The status and navigation bars in the page's background, with icons that show on it."""
            for _ in range(PAINT_TRIES):  # the page takes the theme a moment after it is sent
                if found := await self.page.evaluate_javascript(BACKGROUND % mode):
                    break
                await asyncio.sleep(PAINT_EVERY_S)
            else:
                return
            dark, *rgb = found
            window = self._impl.native.getWindow()
            content = self.main_window._impl.container.native_content.getParent().getParent()
            for view in (window.getDecorView(), content.getChildAt(1)):  # the template draws the status bar itself
                if view is not None:
                    view.setBackgroundColor(Color.rgb(*rgb))
            bars = WindowCompat.getInsetsController(window, window.getDecorView())
            bars.setAppearanceLightStatusBars(not dark)
            bars.setAppearanceLightNavigationBars(not dark)

        async def back(self) -> None:
            """Close the open layer, then go back a page, then leave the app in the background."""
            if await self.page.evaluate_javascript(OPEN_LAYER):
                for action in (KeyEvent.ACTION_DOWN, KeyEvent.ACTION_UP):  # a real Escape: each layer knows it
                    self.page._impl.native.dispatchKeyEvent(KeyEvent(action, KeyEvent.KEYCODE_ESCAPE))
            elif session.history:
                session.submit(session.go, BACK)
            else:
                self._impl.native.moveTaskToBack(True)

    return Phone(formal_name=app.title)
