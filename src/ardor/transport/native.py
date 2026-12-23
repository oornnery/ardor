"""Native mode: a pywebview window, no server and no port.

JS → Python through the `js_api` (`ready`, `event`, `rows`); Python → JS through `evaluate_js`. It is the bridge of
Pinga's V1: a click reaches the screen in ~9 ms (measured in the spike).
"""

from __future__ import annotations

import json
import logging
import os
import queue
import sys
import threading
import time
import webbrowser
from collections.abc import Callable
from functools import partial
from pathlib import Path
from types import FunctionType
from typing import TYPE_CHECKING, Any
from urllib.parse import unquote

if sys.platform.startswith("linux"):
    os.environ.setdefault("QT_API", "pyside6")

import webview
import webview.menu as wm
from webview.dom import DOMEventHandler, _dnd_state

from .. import desktop, reload, vendor
from ..components.overlay import MenuItem, MenuSeparator
from ..effects.effects import MAIN
from ..session import Session
from ..tree import UNSET

if TYPE_CHECKING:
    from ..app import App, Menu
    from ..state import State

STATIC = Path(__file__).resolve().parent.parent / "static"
_DIALOGS = {"open": webview.FileDialog.OPEN, "save": webview.FileDialog.SAVE, "folder": webview.FileDialog.FOLDER}


def bridge(session: Session, window: str = MAIN) -> tuple[FunctionType, ...]:
    """The three functions JS can call, for `Window.expose`. They are free functions, not an object in `js_api`:
    pywebview resolves the name JS asks for with chained `getattr` on the `js_api`, without blocking `_`, and from
    an object holding the session the page could reach `_session.transport.win.gui.os.system`. Exposed functions
    are only found by exact name. One bridge per window: events arrive with the name of the window they came from."""

    def ready() -> None:
        session.ready(window)

    def event(node_id: int | str, name: str, data: Any = None) -> None:
        if isinstance(node_id, (int, str)) and isinstance(
            name, str
        ):  # the bridge receives data from JS: check the type
            session.event(node_id, name, data, window)

    def rows(node_id: int, start: int, end: int) -> dict[str, Any]:
        if not all(isinstance(v, int) for v in (node_id, start, end)) or end - start > MAX_ROWS:
            return {"rows": [], "count": 0}
        return session.rows(node_id, start, end)

    return ready, event, rows


# What the session asks of a window (messages, `window()` actions, opening, closing) runs in a thread of its own, in
# order:
# pywebview's calls wait for the GUI thread, and the GUI thread waits for the session's worker while the window
# closes (`on_close`). Called from the worker, the two would wait forever.
_outbox: queue.SimpleQueue[tuple[NativeTransport, Callable[[], object]]] = queue.SimpleQueue()


def _deliver() -> None:
    while True:
        transport, call = _outbox.get()
        try:
            call()
        except Exception:  # the next call must still go; one to a window that closed meanwhile is no error
            win = transport.win
            level = logging.DEBUG if win is not None and win.events.closed.is_set() else logging.ERROR
            log.log(level, "a call to the window failed", exc_info=True)


_sender = threading.Thread(target=_deliver, name="ardor-outbox", daemon=True)
_sender_lock = threading.Lock()


def _post(transport: NativeTransport, call: Callable[[], object]) -> None:
    with _sender_lock:
        if not _sender.is_alive():
            _sender.start()
    _outbox.put((transport, call))


log = logging.getLogger("ardor")

MAX_ROWS = 500  # one table slice per request; JS asks only for what is visible


class NativeTransport:
    """Implements the session's Transport on top of a pywebview window."""

    native = True

    def __init__(self) -> None:
        self.win: webview.Window | None = None
        self.headless = False  # new windows are created out of sight
        self.maximized = (
            False  # pywebview does not report the window state: it comes from the maximized/restored events
        )
        self.notifications: list[desktop.Notice] = []  # headless: what `notify` asked for; nothing is shown
        self.dismissed: list[str] = []  # headless: the keys `dismiss_notification` asked for

    def attach(self, win: webview.Window) -> None:
        self.win = win
        win.events.maximized += lambda: setattr(self, "maximized", True)
        win.events.restored += lambda: setattr(self, "maximized", False)

    def send(self, message: dict[str, Any]) -> None:
        if message.get("op") == "mount":  # the page is file://: the extras' libs go by file URL
            message = {**message, "vendor": vendor.urls(lambda _, folder: folder.as_uri())}
        _post(self, partial(self._run_js, f"window.UI && window.UI.receive({json.dumps(message)})"))

    def _run_js(self, code: str) -> None:
        # run_js, not evaluate_js: pywebview 6.2's evaluate_js keeps one item in `window._callbacks` per call
        # and never deletes it (~0.3 KB per message); the result does not matter here
        if self.win is not None:
            self.win.run_js(code)

    def window(self, action: str, arg: Any) -> None:
        _post(self, partial(self._act, action, arg))

    def _act(self, action: str, arg: Any) -> None:
        w = self.win
        if w is None:
            return
        match action:
            case "set_title":
                w.set_title(str(arg))
            case "minimize":
                w.minimize()
            case "maximize":
                w.maximize()
            case "restore":
                w.restore()
            case "toggle_maximize":
                w.restore() if self.maximized else w.maximize()
            case "focus":  # shortcut: pywebview has no "bring to front"; restore does it on Qt
                if not self.maximized:
                    w.restore()
            case "hide":
                w.hide()
            case "show":
                w.show()
            case "fullscreen":
                w.toggle_fullscreen()
            case "on_top" | "off_top":
                w.on_top = action == "on_top"

    def open_path(self, path: str, *, reveal: bool) -> None:
        _open_path(Path(path), reveal=reveal)

    def export_page(self, path: str) -> None:
        if self.win is None or not grab_page(self.win, Path(path)):
            raise OSError(f"export_page: the window gave no image for {path}")

    def open_url(self, url: str) -> None:
        if not webbrowser.open(url):
            raise OSError(f"the system did not open {url}")

    def desktop_host(self) -> Any:
        """The process's tray and notification host: Qt on Linux, WinForms on Windows, None elsewhere."""
        win: Any = self.win
        if win is None:
            return None
        # each is imported only when a tray or a notification needs it
        if sys.platform.startswith("linux"):
            from . import qt_desktop

            return qt_desktop.get(win.native, headless=self.headless)
        if sys.platform == "win32":
            from . import win_desktop

            return win_desktop.get(win.native, headless=self.headless)
        return None

    def notify(self, session: Session, note: desktop.Notice, on_click: Callable[..., Any] | None) -> None:
        if self.headless:  # a headless run must never reach the developer's desktop: it only records
            self.notifications.append(note)
        elif (host := self.desktop_host()) is not None:
            host.notify(session, note, desktop.click_handler(session, on_click))
        else:  # WKWebView has no tray API from here; the page's Notification API, or a toast
            desktop.page_notice(session, note, on_click)

    def dismiss_notice(self, session: Session, key: str) -> None:
        if self.headless:
            self.dismissed.append(key)
        elif (host := self.desktop_host()) is not None:
            host.dismiss(key)
        else:
            desktop.page_dismiss(session, key)

    def set_tray(self, session: Session, tray: desktop.Tray, items: tuple[desktop.TrayEntry, ...]) -> None:
        if (host := self.desktop_host()) is not None:
            host.set_tray(session, tray, items)
        else:  # shortcut: macOS needs an NSStatusItem on the Cocoa main thread; add it when someone needs it
            desktop.tray_unavailable(session, desktop.TRAY_UNSUPPORTED)

    def media_url(self, path: Path) -> str:
        return path.as_uri()  # the page is file://: it loads the file where it is

    def file_dialog(self, kind: str, options: dict[str, Any]) -> Any:
        if self.win is None:
            return None
        result = self.win.create_file_dialog(_DIALOGS[kind], **options)
        if not result:
            return None
        if kind == "open":
            return tuple(result)
        return result[0] if isinstance(result, (list, tuple)) else result

    def open_window(self, session: Session, name: str, options: dict[str, Any]) -> NativeTransport:
        """Another window in the same process; created out of sight when the app is headless (Qt applies to all)."""
        transport = NativeTransport()
        transport.headless = self.headless
        _post(transport, partial(transport._open, session, name, options))
        return transport

    def _open(self, session: Session, name: str, options: dict[str, Any]) -> None:
        if not webview.windows:  # asked for in `on_close`, and the app closed: pywebview would start another app
            return
        try:
            win = self._create(options)
        except Exception:
            session.window_closed(name, self)
            raise
        win.expose(*bridge(session, name))
        self.attach(win)
        _listen_drops(win, session, name)
        _ghost(win, self.headless)
        _allow_remote(win)
        win.events.closed += lambda: session.window_closed(name, self)

    def _create(self, options: dict[str, Any]) -> webview.Window:
        width, height = options["size"]
        win = webview.create_window(
            options["title"],
            STATIC.joinpath("index.html").as_uri(),
            **_out_of_sight(self.headless),
            text_select=True,
            width=width,
            height=height,
            frameless=options["frameless"],
            easy_drag=False,  # drags only by the TitleBar (.pywebview-drag-region), not the whole window
            background_color="#0a0a0a" if options["theme"] == "dark" else "#ffffff",
        )
        if win is None:
            raise RuntimeError(f"open_window: pywebview did not create {options['title']!r}")
        return win

    def close(self) -> None:
        _post(self, self._close)

    def _close(self) -> None:
        if self.win is not None:
            self.win.destroy()


def _open_path(path: Path, *, reveal: bool) -> None:
    """Open `path` with the default app, or its folder (`reveal`). Never a URL: only `file:` of a real path."""
    # shortcut: `reveal` opens the folder without selecting the file; selecting needs one command per system
    # (explorer /select, open -R), added if someone needs it
    if not webbrowser.open((path.parent if reveal else path).resolve().as_uri()):
        raise OSError(f"the system did not open {path}")


def _menu(items: tuple[Any, ...], session: Session) -> list[Any]:
    from ..app import Menu  # imported here: app.py imports this module indirectly

    out: list[Any] = []
    for item in items:
        if isinstance(item, Menu):
            out.append(wm.Menu(item.label, _menu(item.items, session)))
        elif isinstance(item, MenuSeparator):
            out.append(wm.MenuSeparator())
        elif isinstance(item, MenuItem) and item.on_click is not None:
            label = (
                f"{item.text}\t{item.shortcut}" if item.shortcut else item.text
            )  # Qt shows the shortcut on the right
            out.append(wm.MenuAction(label, _menu_handler(session, item)))
    return out


def _menu_handler(session: Session, item: MenuItem) -> Any:
    def run() -> None:
        session.submit(session.apply_handler, item.on_click, UNSET, item.value)

    return run


def _drop_target(event: Any) -> int | None:
    """The `data-id` of the node the drop landed on (the `FileDrop` area), read from the target pywebview serialized."""
    target = event.get("target") if isinstance(event, dict) else None
    attrs = target.get("attributes") if isinstance(target, dict) else None
    node_id = attrs.get("data-id") if isinstance(attrs, dict) else None
    return int(node_id) if isinstance(node_id, (str, int)) and str(node_id).isdigit() else None


class _RealDrops(list):
    """pywebview's list of drags, remembering each path the system delivered.

    pywebview only replaces a file's `pywebviewFullPath` when the name matches a real drag; whatever the page
    sent in that field passes through intact. A script on the page could then forge a `drop` with any path it
    wanted. Only a path that went through here counts.
    """

    def __init__(self) -> None:
        super().__init__()
        self.seen: set[str] = set()

    def _note(self, files: Any) -> None:
        self.seen.update(unquote(path) for _name, path in files)

    def __iadd__(self, files: Any) -> _RealDrops:  # as pywebview's platforms append
        self._note(files)
        return super().__iadd__(files)

    def append(self, item: Any) -> None:
        self._note([item])
        super().append(item)


_drops = _RealDrops()
_dnd_state["paths"] = _drops


def drop_handler(session: Session, window: str = MAIN) -> Callable[[Any], None]:
    """Receive the DOM `drop` and hand the session the real paths (`pywebviewFullPath`, which Qt fills in)."""

    def on_drop(event: Any) -> None:
        transfer = event.get("dataTransfer") if isinstance(event, dict) else None
        files = transfer.get("files") if isinstance(transfer, dict) else None
        sent = [f.get("pywebviewFullPath") for f in files or () if isinstance(f, dict)]
        paths = [p for p in sent if isinstance(p, str) and p in _drops.seen]  # forged by the page stays out
        _drops.seen.difference_update(paths)
        node_id = _drop_target(event)
        if paths and node_id is not None:
            session.drop(node_id, paths, window)

    return on_drop


DROP_ATTACH_TRIES = 30  # of 0.1 s


def _listen_drops(win: webview.Window, session: Session, window: str = MAIN) -> None:
    """Bind the document's `drop` to the session; `prevent_default` stops the window navigating to the dropped file."""
    handler = DOMEventHandler(drop_handler(session, window), prevent_default=True)

    def attach() -> None:
        for _ in range(DROP_ATTACH_TRIES):
            try:
                win.dom.document.on("drop", handler)
                return
            except TypeError:  # on WebView2 `loaded` arrives before JS responds: pywebview gets None
                time.sleep(0.1)
        print("ardor: could not listen for files dropped on the window", file=sys.stderr)

    win.events.loaded += attach


def _allow_remote(win: webview.Window) -> None:
    """Let the page (a local file) load from the network (`Map` tiles, images by URL) and copy to the
    clipboard. Qt blocks both by default."""

    if not sys.platform.startswith("linux"):
        return  # WebView2 (Windows) and WKWebView (macOS) are not Qt and already let a local page use the network

    def allow() -> None:  # runs on the GUI thread: Qt does not allow touching widgets from another
        from qtpy.QtWebEngineCore import QWebEnginePage, QWebEngineSettings

        native: Any = win.native
        page = native.webview.page()
        attribute = QWebEngineSettings.WebAttribute
        page.settings().setAttribute(attribute.LocalContentCanAccessRemoteUrls, True)
        # enabling the network resets the file access inherited from the profile: without it vendor/ (leaflet.css) fails
        page.settings().setAttribute(attribute.LocalContentCanAccessFileUrls, True)
        page.settings().setAttribute(attribute.ScrollAnimatorEnabled, True)  # off by default: the wheel jumps in steps

        def permit(url: Any, feature: Any) -> None:  # only copy and paste pass; camera, microphone and the rest do not
            # only the app itself (local file): an outside page that enters the window cannot read the clipboard
            wanted = feature == QWebEnginePage.Feature.ClipboardReadWrite and url.scheme() == "file"
            policy = QWebEnginePage.PermissionPolicy
            page.setFeaturePermission(
                url, feature, policy.PermissionGrantedByUser if wanted else policy.PermissionDeniedByUser
            )

        # pywebview's handler breaks with PySide6 (passes an int in place of the policy) and the request goes unanswered
        page.featurePermissionRequested.disconnect()
        page.featurePermissionRequested.connect(permit)

    def schedule() -> None:
        from qtpy.QtCore import QTimer

        native: Any = win.native  # shortcut: Qt only (Linux); other GUIs lack the equivalent, add it when needed
        QTimer.singleShot(0, native, allow)

    win.events.loaded += schedule


QT_QUIET_RULE = "qt.qpa.wayland.textinput=false"  # warns on every focus on Wayland and says nothing useful


def delete_closed_windows() -> None:
    """pywebview 6.2 forgets a closed Qt window without deleting it. The widget then dies when Python's garbage
    collector runs, on whatever thread that is, and Qt aborts the process ("Cannot make QOpenGLContext current in
    a different thread"). Deleting it from the GUI thread's event loop, right after it closes, avoids that. It
    covers every window: the extra ones and the DevTools inspector."""
    if not sys.platform.startswith("linux"):
        return  # Qt only
    from webview.platforms import qt

    original: Any = qt.BrowserView.closeEvent
    if original.__name__ == "close_event":
        return  # already patched (a second run in the same process, as in the tests)

    def close_event(self: Any, event: Any) -> None:
        original(self, event)
        if event.isAccepted():
            self.deleteLater()

    qt.BrowserView.closeEvent = close_event


def quiet_qt_logs() -> None:
    """Silence Qt's per-focus warning, adding to the user's `QT_LOGGING_RULES` (their rule for the category wins)."""
    rules = os.environ.get("QT_LOGGING_RULES", "")
    if "qt.qpa.wayland.textinput" not in rules:
        os.environ["QT_LOGGING_RULES"] = ";".join(filter(None, (rules, QT_QUIET_RULE)))


def headless_env() -> None:
    """Prepare Qt to run without a screen. Must come before the webview starts; only does anything on Linux."""
    if not sys.platform.startswith("linux"):
        return  # shortcut: screenless on Linux/Qt only; on Windows/macOS the window shows, add it when someone needs it
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    os.environ["QT_QUICK_BACKEND"] = "software"  # offscreen alone renders blank: WebEngine needs both and the flag
    flags = os.environ.get("QTWEBENGINE_CHROMIUM_FLAGS", "")
    if "--disable-gpu" not in flags.split():
        os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = f"{flags} --disable-gpu".strip()


OFF_SCREEN = -32000  # px; a corner no monitor reaches


def _out_of_sight(headless: bool) -> dict[str, Any]:
    """`create_window` arguments to keep the window out of sight. On Linux Qt hides it (`headless_env`).
    On Windows it goes off-screen: hidden, WebView2 stops drawing and the photo comes out blank.
    On macOS it is born hidden and `_ghost` puts it on screen, transparent."""
    if not headless or sys.platform.startswith("linux"):
        return {}
    if sys.platform == "win32":
        return {"x": OFF_SCREEN, "y": OFF_SCREEN}
    return {"hidden": True}


def _ghost(win: webview.Window, headless: bool) -> None:
    """macOS: the headless window goes on screen with zero opacity and ignoring the mouse. Only hidden, WKWebView
    holds back animations and `requestAnimationFrame`; placed off-screen by pywebview, it does not even open."""
    if not headless or sys.platform != "darwin":
        return

    def show() -> None:
        from PyObjCTools import AppHelper

        native: Any = win.native

        def appear() -> None:
            native.setAlphaValue_(0.0)
            native.setIgnoresMouseEvents_(True)
            native.orderFrontRegardless()

        AppHelper.callAfter(appear)

    win.events.before_load += show


def run_native(
    app: App[Any],
    *,
    smoke: float | None = None,
    driver: Callable[[NativeTransport], None] | None = None,
    headless: bool = False,
    screenshot: str | Path | None = None,
) -> State:
    """Open the window and run until it closes. `driver(transport)` runs on a thread with the window open (tests).

    `headless` hides the window; `screenshot` (which implies headless) saves a PNG of the mounted page and closes.
    """
    quiet_qt_logs()
    if headless or screenshot:
        headless_env()
    delete_closed_windows()
    transport = NativeTransport()
    transport.headless = bool(headless or screenshot)
    session = Session(app, transport)
    if app.dev:
        reload.watch(session)
    menus: tuple[Menu, ...] = app.menu
    win = webview.create_window(
        app.title,
        STATIC.joinpath("index.html").as_uri(),
        **_out_of_sight(transport.headless),
        text_select=True,
        width=app.size[0],
        height=app.size[1],
        min_size=app.size if screenshot else app.min_size,  # the photo must come out at the requested size
        menu=_menu(menus, session) if menus else [],
        background_color="#0a0a0a" if app.theme == "dark" else "#ffffff",
        confirm_close=app.confirm_close,
        frameless=app.frameless,
        easy_drag=False,  # drags only by the TitleBar (.pywebview-drag-region), not the whole window
    )
    if win is not None:
        win.expose(*bridge(session))
        transport.attach(win)
        _listen_drops(win, session)
        _ghost(win, transport.headless)
        _allow_remote(win)
        win.events.closing += (
            session.close
        )  # on_close runs with the window still open; returning False cancels the close
        win.events.closed += session.close_windows  # closing the main one closes the others
    gui = "qt" if sys.platform.startswith("linux") else None
    if smoke is not None:
        driver = partial(_smoke, seconds=smoke, end=session.quit)
    if screenshot is not None:
        driver = partial(_screenshot, path=Path(screenshot), end=session.quit)
    if driver is None:
        # DevTools opens a remote debugging port on localhost: only on explicit request, not with every --dev
        webview.start(gui=gui, debug=app.dev and os.environ.get("ARDOR_DEVTOOLS") == "1", icon=app.icon)
    else:
        webview.start(driver, (transport,), gui=gui, icon=app.icon)
    session.stop()
    return session.state


def _smoke(transport: NativeTransport, seconds: float, end: Callable[[], None]) -> None:
    """Open, wait, check the page mounted and `end` the app: a plain close may only hide the window. Prints the result
    (for smoke tests)."""
    time.sleep(seconds)
    mounted = transport.win.evaluate_js("document.querySelectorAll('[data-id]').length") if transport.win else 0
    print(json.dumps({"mode": "native", "mounted_nodes": mounted, "ok": bool(mounted)}))
    end()


def _screenshot(transport: NativeTransport, path: Path, end: Callable[[], None], timeout: float = 15.0) -> None:
    """Wait for the page to mount, save a PNG of the view and `end` the app. Prints the result as JSON."""
    win: Any = transport.win
    deadline = time.monotonic() + timeout
    mounted = False
    while time.monotonic() < deadline and not (mounted := _mounted(win)):
        time.sleep(0.05)
    time.sleep(1.0)  # let fonts, transitions and entrance animations finish before the photo
    try:
        ok = grab_page(win, path) and mounted  # a page that never mounted is a failure, photo or not
    except (
        Exception
    ) as exc:  # the photo is diagnostic: the error goes to the output, and the window closes all the same
        print(f"ardor: screenshot failed: {exc!r}", file=sys.stderr)
        ok = False
    print(json.dumps({"mode": "native", "screenshot": str(path), "ok": ok}))
    end()


GRAB_TIMEOUT = 10  # seconds waiting for the GUI to deliver the image


def grab_page(win: Any, path: Path) -> bool:
    """Save a PNG of the window's page with the platform's own call. False if the system gave no image."""
    grab = _grab_qt if sys.platform.startswith("linux") else _grab_winforms if sys.platform == "win32" else _grab_cocoa
    return grab(win, path)


def _grab_qt(win: Any, path: Path) -> bool:
    from qtpy.QtCore import QTimer

    saved: list[bool] = []
    done = threading.Event()

    def grab() -> None:  # runs on the GUI thread: Qt does not allow touching widgets from another
        saved.append(win.native.webview.grab().save(str(path)))
        done.set()

    QTimer.singleShot(0, win.native, grab)
    done.wait(GRAB_TIMEOUT)
    return bool(saved and saved[0])


def _grab_winforms(win: Any, path: Path) -> bool:
    """WebView2: `CapturePreviewAsync` writes the PNG to a stream; the call must leave the window's thread."""
    if sys.platform != "win32":  # .NET modules: they exist only on Windows
        return False
    from Microsoft.Web.WebView2.Core import CoreWebView2CapturePreviewImageFormat
    from System import Action
    from System.IO import FileMode, FileStream

    form = win.native
    stream = FileStream(str(path), FileMode.Create)
    tasks: list[Any] = []

    def start() -> None:
        if stream.CanWrite:  # closed: the wait below gave up
            web = form.webview.CoreWebView2
            tasks.append(web.CapturePreviewAsync(CoreWebView2CapturePreviewImageFormat.Png, stream))

    try:
        form.BeginInvoke(Action(start))  # not Invoke: in `on_close` the window's thread is waiting for this one
        deadline = time.monotonic() + GRAB_TIMEOUT
        while not (tasks and tasks[0].IsCompleted) and time.monotonic() < deadline:
            time.sleep(0.05)
        return bool(tasks and tasks[0].IsCompleted and not tasks[0].IsFaulted)
    finally:
        stream.Close()


def _grab_cocoa(win: Any, path: Path) -> bool:
    """WKWebView: `takeSnapshot` returns an NSImage in a callback, on the main thread."""
    if sys.platform != "darwin":  # PyObjC modules: they exist only on macOS
        return False
    import AppKit
    from PyObjCTools import AppHelper
    from webview.platforms.cocoa import BrowserView

    view = BrowserView.instances[win.uid].webview
    saved: list[bool] = []
    done = threading.Event()

    def handler(image: Any, error: Any) -> None:
        if image is not None:
            bitmap = AppKit.NSBitmapImageRep.imageRepWithData_(image.TIFFRepresentation())
            data = bitmap.representationUsingType_properties_(AppKit.NSBitmapImageFileTypePNG, None)
            saved.append(bool(data.writeToFile_atomically_(str(path), True)))
        done.set()

    AppHelper.callAfter(view.takeSnapshotWithConfiguration_completionHandler_, None, handler)
    done.wait(GRAB_TIMEOUT)
    return bool(saved and saved[0])


def _mounted(win: Any) -> bool:
    try:
        return int(win.evaluate_js("document.querySelectorAll('[data-id]').length") or 0) > 1
    except Exception:  # the page is still loading
        return False
