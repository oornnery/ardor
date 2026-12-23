"""Native scenario for the tray and `notify` on Linux/Qt, offscreen: the objects are built and never shown."""

from __future__ import annotations

import os
import threading
from collections.abc import Callable
from typing import Any

from ardor import App, Button, MenuCheck, MenuItem, MenuSeparator, State, Text, Tray, notify, toast

GUI_TIMEOUT = 5.0


class Desk(State):
    paused: bool = False
    loud: bool = False
    clicked: int = 0
    opened: int = 0

    def ping(self) -> None:
        notify("Backup done", "12 files", key="backup", on_click=Desk.open_report)

    def open_report(self) -> None:
        self.opened += 1

    def pause(self) -> None:
        self.paused = True
        toast("Paused")

    def resume(self) -> None:
        self.paused = False

    def set_loud(self, on: bool) -> None:
        self.loud = on

    def refuse(self, on: bool) -> None:
        self.opened += 0

    def tray_clicked(self) -> None:
        self.clicked += 1


def desk_view(s: Desk):
    yield Button("ping", on_click=Desk.ping, key="ping")
    yield Text(f"paused={s.paused} loud={s.loud} clicked={s.clicked} opened={s.opened}", key="status")


def tray_menu(s: Desk):
    yield MenuItem("Resume" if s.paused else "Pause", Desk.resume if s.paused else Desk.pause)
    yield MenuCheck("Loud", s.loud, on_change=Desk.set_loud)
    yield MenuCheck("Locked", False, on_change=Desk.refuse)
    yield MenuSeparator()
    yield MenuItem("Off", Desk.pause, disabled=True)


def desktop_app() -> App[Any]:
    if os.environ.get("ARDOR_SHOW"):
        raise RuntimeError("the desktop scenario builds a tray: it only runs headless")
    return App(Desk(), desk_view, tray=Tray("bell", tooltip="Desk", menu=tray_menu, on_click=Desk.tray_clicked))


def on_gui(host: Any, fn: Callable[[], Any]) -> Any:
    """Run `fn` on Qt's GUI thread and wait for its answer."""
    box: list[Any] = []
    done = threading.Event()

    def run() -> None:
        box.append(fn())
        done.set()

    host.run(run)
    assert done.wait(GUI_TIMEOUT), "the GUI thread did not answer"
    return box[0]


def labels(host: Any) -> list[str]:
    return on_gui(host, lambda: [a.text() or "-" for a in host.menu.actions()])


def trigger(host: Any, text: str) -> None:
    on_gui(host, lambda: next(a for a in host.menu.actions() if a.text() == text).trigger())


def desktop(page: Any) -> dict[str, Any]:
    """The tray is built from the menu function, its actions run the handlers, the menu is rebuilt when the state
    changes, and notify is recorded without touching D-Bus. Nothing is shown on the real desktop."""
    from qtpy.QtGui import QGuiApplication
    from qtpy.QtWidgets import QSystemTrayIcon

    from ardor.transport import qt_desktop

    assert os.environ["QT_QPA_PLATFORM"] == "offscreen", "this scenario must never reach the real desktop"
    host = _wait_host(qt_desktop)
    assert host.headless
    assert on_gui(host, lambda: QGuiApplication.platformName()) == "offscreen"
    assert labels(host) == ["Pause", "Loud", "Locked", "-", "Off"]
    assert on_gui(host, lambda: host.tray.toolTip()) == "Desk"
    assert not on_gui(host, lambda: host.tray.isVisible()), "a headless tray is never shown"
    trigger(host, "Pause")
    page.until("document.querySelector('[data-key=status]').textContent.includes('paused=True')")
    _until(lambda: labels(host)[0] == "Resume")  # rebuilt from the new state
    trigger(host, "Loud")
    page.until("document.querySelector('[data-key=status]').textContent.includes('loud=True')")
    trigger(host, "Locked")
    ticked = on_gui(host, lambda: [a.isChecked() for a in host.menu.actions() if a.isCheckable()])
    assert ticked == [True, False], "the tick follows the state, not the click"
    disabled = on_gui(host, lambda: [a.isEnabled() for a in host.menu.actions() if a.text() == "Off"])
    assert disabled == [False]
    on_gui(host, lambda: host._activated(QSystemTrayIcon.ActivationReason.Trigger))
    page.until("document.querySelector('[data-key=status]').textContent.includes('clicked=1')")
    page.click("[data-key=ping]")
    _until(lambda: page.transport.notifications)
    assert [(n.title, n.text) for n in page.transport.notifications] == [("Backup done", "12 files")]
    assert host.dbus_sent == 0, "a headless run must not call the notification service"
    _page_notices(page)
    return {"tray_available": bool(on_gui(host, QSystemTrayIcon.isSystemTrayAvailable)), "dbus_sent": host.dbus_sent}


FAKE_NOTIFICATION = """
window.notices = [];
window.asked = [];
window.Notification = class {
  static permission = "default";
  static requestPermission() { return new Promise((resolve) => asked.push(resolve)); }
  constructor(title, options) { this.title = title; this.stay = options.requireInteraction; notices.push(this); }
  close() { this.closed = true; this.onclose?.(); }
}; 0
"""


def _page_notices(page: Any) -> None:
    """The page's own route (`--web`, macOS), against a fake Notification API: it stays, it goes by key, and one
    dismissed while the user is still being asked for permission never shows."""
    from ardor.transport import native

    def patch(op: str, arg: Any) -> None:
        native.NativeTransport.send(page.transport, {"op": "patch", "patches": [[op, arg]]})

    call = {"title": "Ana", "text": "", "key": "call", "stay": True}
    page.js(FAKE_NOTIFICATION)
    patch("notify", call)
    patch("notify", call)  # the same key twice while the user is asked: neither may show
    page.until("asked.length === 2")
    patch("dismiss_notification", "call")
    patch("title", "dismissed")  # patches keep their order: once this one is in, so is the dismissal
    page.until("document.title === 'dismissed'")
    page.js("asked.forEach(r => r('granted')); Notification.permission = 'granted'; 0")
    patch("notify", call)
    page.until("notices.length === 1")
    assert page.js("notices[0].stay") is True
    patch("notify", {**call, "title": "Bia"})  # the same key: this one is the one to take away
    page.until("notices.length === 2")
    patch("dismiss_notification", "call")
    page.until("notices[1].closed === true")
    assert page.js("notices.length") == 2


def _wait_host(qt_desktop: Any) -> Any:
    _until(lambda: qt_desktop._host is not None and qt_desktop._host.menu is not None)
    return qt_desktop._host


def _until(condition: Callable[[], Any], timeout: float = GUI_TIMEOUT) -> None:
    done = threading.Event()
    for _ in range(int(timeout / 0.02)):
        if condition():
            return
        done.wait(0.02)
    raise AssertionError("the condition did not hold in time")
