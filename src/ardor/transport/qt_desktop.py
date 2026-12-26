"""Qt side of the desktop pieces (Linux): the system tray and the notifications. Imported when first needed, so that
`import ardor` never loads Qt.

Every Qt call runs on the GUI thread (`QtDesktop.run`); the session's worker thread only schedules. The notification
goes to the freedesktop service over D-Bus (`org.freedesktop.Notifications`); without it, or when that call fails, the
tray's balloon; without that, `notice_fallback` (a toast). A headless run never gets here for notifications (the
transport records them) and builds the tray objects without showing them.
"""

from __future__ import annotations

import html
import re
import shutil
import tempfile
from collections.abc import Callable
from functools import cache
from pathlib import Path
from typing import Any

from qtpy.QtCore import SLOT, QByteArray, QObject, QProcess, Qt, QTimer, Slot
from qtpy.QtDBus import QDBusConnection, QDBusInterface
from qtpy.QtGui import QAction, QIcon, QPainter, QPalette, QPixmap
from qtpy.QtSvg import QSvgRenderer
from qtpy.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from .. import desktop
from ..components.overlay import MenuCheck, MenuItem, MenuLabel, MenuSeparator, MenuSub
from ..desktop import log
from ..icons import icon_svg
from ..session import Session

SERVICE = "org.freedesktop.Notifications"
PATH = "/org/freedesktop/Notifications"
DEFAULT_ACTION = "default"  # the action servers run when the notification itself is clicked
DBUS_TIMEOUT_MS = 1500  # a stuck notification daemon must not freeze the window
GDBUS_TIMEOUT_S = 1  # `gdbus call --timeout`; the process gets one more second to start and exit
SERVER_TIMEOUT = -1  # the server decides how long it stays
NO_TIMEOUT = 0  # it stays until answered
URGENT = "{'urgency': <byte 2>}"  # servers keep only a critical one on screen
type Clicks = dict[str, Callable[[], None]]  # what each action of a notification runs, by its id on D-Bus
ICON_PX = 64
BALLOON_MS = 5000
_ICON_DIR = tempfile.TemporaryDirectory(prefix="ardor-icons-")  # Lucide icons the notification service reads as files


def _color() -> str:
    """The system's text colour: a tray or notification icon in it follows the light or dark theme."""
    return QApplication.palette().color(QPalette.ColorRole.WindowText).name()


def lucide_pixmap(name: str) -> QPixmap:
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{_color()}" '
        f'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">{icon_svg(name)}</svg>'
    )
    pixmap = QPixmap(ICON_PX, ICON_PX)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    QSvgRenderer(QByteArray(svg.encode())).render(painter)
    painter.end()
    return pixmap


def qicon(icon: str) -> QIcon:
    return QIcon(icon) if desktop.is_file_icon(icon) else QIcon(lucide_pixmap(icon))


def icon_path(icon: str | None) -> str:
    """A file the notification service can read for `icon` ("" for none): the image itself, or the Lucide one drawn."""
    if icon is None:
        return ""
    if desktop.is_file_icon(icon):
        return icon
    path = Path(_ICON_DIR.name) / f"{icon}.png"
    if not path.exists():
        lucide_pixmap(icon).save(str(path))
    return str(path)


def slot(signature: str) -> Any:
    """`SLOT("name(args)")` as `QDBusConnection.connect` wants it (it takes the str; PySide's stub says bytes)."""
    return SLOT(signature)


class Receiver(QObject):
    """Gets the service's `ActionInvoked` and `NotificationClosed` signals (slots need a QObject)."""

    def __init__(self) -> None:
        super().__init__()
        self.clicks: dict[int, Clicks] = {}
        self.staying: set[int] = set()  # the ones with `stay=True` still on screen

    @Slot("uint", str)
    def action_invoked(self, nid: int, action: str) -> None:
        click = self.clicks.get(nid, {}).get(action)
        if click is not None:
            click()

    @Slot("uint", "uint")
    def closed(self, nid: int, reason: int) -> None:
        self.clicks.pop(nid, None)
        self.staying.discard(nid)


class QtDesktop:
    """The process's tray and notification state. One per process (`get`); `anchor` is a QObject of the GUI thread."""

    def __init__(self, anchor: QObject, *, headless: bool) -> None:
        self.anchor, self.headless = anchor, headless
        self.session: Session | None = None
        self.tray: QSystemTrayIcon | None = None
        self.menu: QMenu | None = None
        self.receiver = Receiver()
        self.receiver.moveToThread(anchor.thread())  # made in the worker, whose thread has no loop to deliver signals
        self.ids: dict[str, int] = {}  # notification key → the service's id, to replace it
        self.dbus_sent = 0  # notifications sent to the service (a headless run must keep it at zero)
        self.balloon_click: Callable[[], None] | None = None
        self.listening = False

    def run(self, fn: Callable[[], None]) -> None:
        """Run `fn` on the GUI thread (Qt widgets and D-Bus objects belong to it)."""
        QTimer.singleShot(0, self.anchor, fn)

    # ------------------------------------------------------------ notifications

    def notify(self, session: Session, note: desktop.Notice, click: Callable[[], None] | None) -> None:
        buttons = [desktop.click_handler(session, handler) for _, handler in note.actions]
        clicks = {str(n): run for n, run in enumerate(buttons) if run} | ({DEFAULT_ACTION: click} if click else {})

        def show() -> None:
            shown = "system" if self._dbus(session, note, clicks) else "tray" if self._balloon(note, click) else None
            if shown is None:
                desktop.notice_fallback(session, note)
            else:
                desktop.report(session, note, shown)

        self.run(show)

    def dismiss(self, key: str) -> None:
        def close() -> None:
            if nid := self.ids.pop(key, 0):
                self._take_away(nid)

        self.run(close)

    def _take_away(self, nid: int) -> None:
        self.receiver.closed(nid, 0)
        if program := shutil.which("gdbus"):
            gdbus_call(program, "CloseNotification", [str(nid)])

    def _quitting(self) -> None:
        """A notification that stays would outlive the app, with buttons that answer nothing."""
        for nid in tuple(self.receiver.staying):
            self._take_away(nid)

    def _listen(self, bus: QDBusConnection) -> None:
        if not self.listening:
            self.listening = True
            bus.connect(SERVICE, PATH, SERVICE, "ActionInvoked", self.receiver, slot("action_invoked(uint,QString)"))
            bus.connect(SERVICE, PATH, SERVICE, "NotificationClosed", self.receiver, slot("closed(uint,uint)"))
            if app := QApplication.instance():
                app.aboutToQuit.connect(self._quitting)

    def _dbus(self, session: Session, note: desktop.Notice, clicks: Clicks) -> bool:
        """Send `note` to the notification service. Any failure is logged once and answers False (the next route)."""
        global _dbus_failed
        try:
            nid = self._notify_call(session, note, clicks)
        except Exception as error:  # a broken notification service must never break the app
            if not _dbus_failed:
                _dbus_failed = True
                log.debug("notify: the D-Bus notification failed, falling back: %r", error)
            return False
        if not nid:
            return False
        self.dbus_sent += 1
        if note.key:
            self.ids[note.key] = nid
        self.receiver.closed(nid, 0)  # a replaced notification no longer has the old buttons
        self.receiver.clicks[nid] = clicks
        if note.stay:
            self.receiver.staying.add(nid)
        self._listen(QDBusConnection.sessionBus())
        return True

    def _notify_call(self, session: Session, note: desktop.Notice, clicks: Clicks) -> int:
        """The service's id for `note`, or 0 when there is no service to send it to."""
        bus = QDBusConnection.sessionBus()
        if not bus.isConnected() or not bus.interface().isServiceRegistered(SERVICE).value():
            return 0
        if (program := shutil.which("gdbus")) is None:
            _warn_no_gdbus()
            return 0
        iface = QDBusInterface(SERVICE, PATH, SERVICE, bus)
        iface.setTimeout(DBUS_TIMEOUT_MS)
        markup = "body-markup" in (iface.call("GetCapabilities").arguments() or [[]])[0]
        text = html.escape(note.text, quote=False) if markup else note.text
        labels = {str(n): label for n, (label, _) in enumerate(note.actions)} | {DEFAULT_ACTION: "Open"}
        app = session.app
        args = notify_args(
            app.title,
            replaces=self.ids.get(note.key or "", 0),
            icon=icon_path(note.icon or app.icon),
            title=note.title,
            text=text,
            actions=[part for action in clicks for part in (action, labels[action])],
            stay=note.stay,
        )
        return gdbus_notify(program, args)

    def _balloon(self, note: desktop.Notice, click: Callable[[], None] | None) -> bool:
        """No notification service: the tray's own balloon, when the tray is up."""
        if self.tray is None or self.headless or not self.tray.isVisible():
            return False
        self.balloon_click = click
        icon = qicon(note.icon) if note.icon else QSystemTrayIcon.MessageIcon.Information
        self.tray.showMessage(note.title, note.text, icon, BALLOON_MS)
        return True

    # ------------------------------------------------------------ tray

    def set_tray(self, session: Session, tray: desktop.Tray, items: tuple[desktop.TrayEntry, ...]) -> None:
        self.run(lambda: self._set_tray(session, tray, items))

    def _set_tray(self, session: Session, tray: desktop.Tray, items: tuple[desktop.TrayEntry, ...]) -> None:
        self.session = session
        if self.tray is None:
            if not self.headless and not QSystemTrayIcon.isSystemTrayAvailable():
                desktop.tray_unavailable(session, desktop.TRAY_NO_SYSTEM)
                return
            self.tray = QSystemTrayIcon()
            self.tray.activated.connect(self._activated)
            self.tray.messageClicked.connect(self._balloon_clicked)
            self.tray.setIcon(qicon(tray.icon))
            self.tray.setToolTip(tray.tooltip or "")
            if not self.headless:  # a headless run builds the objects and shows nothing
                self.tray.show()

        def picked(entry: Any, checked: bool) -> None:
            desktop.tray_picked(session, entry, checked)

        old, self.menu = self.menu, build_menu(items, picked)
        self.tray.setContextMenu(self.menu)
        if old is not None:
            old.deleteLater()

    def _activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.Trigger and self.session is not None:
            desktop.tray_clicked(self.session)

    def _balloon_clicked(self) -> None:
        if self.balloon_click is not None:
            self.balloon_click()


def gvariant(text: str) -> str:
    """`text` as a GVariant string literal, the form `gdbus call` parses."""
    return "'" + text.replace("\\", "\\\\").replace("'", "\\'") + "'"


def notify_args(
    name: str, *, replaces: int, icon: str, title: str, text: str, actions: list[str], stay: bool
) -> list[str]:
    """The arguments of `Notify(susssasa{sv}i)` for `gdbus call`, every string quoted."""
    listed = "[" + ", ".join(gvariant(a) for a in actions) + "]"
    return [
        gvariant(name),
        str(replaces),
        gvariant(icon),
        gvariant(title),
        gvariant(text),
        listed,
        URGENT if stay else "{}",
        str(NO_TIMEOUT if stay else SERVER_TIMEOUT),
    ]


@cache
def _warn_no_gdbus() -> None:
    """Said once a process."""
    log.warning(
        "notify: the `gdbus` program is missing (package `libglib2.0-bin` on Debian and Ubuntu); notifications go to "
        "the tray icon or to a toast, without buttons"
    )


def gdbus_notify(program: str, args: list[str]) -> int:
    """Call `Notify`: the id the service returns, or 0."""
    found = re.search(r"uint32 (\d+)", gdbus_call(program, "Notify", args))
    return int(found[1]) if found else 0


def gdbus_call(program: str, method: str, args: list[str]) -> str:
    """Call a method of the service through `gdbus`: what it prints, or "" when the call fails.

    PySide6 cannot put a D-Bus `u` in a call (a Python int goes as `i`), and the interface's own `Notify` takes its
    hints as a raw `a{sv}` it cannot marshal; `gdbus` reads the service's signature and sends each type it declares.
    """
    call = ["call", "--session", "--dest", SERVICE, "--object-path", PATH, "--method", f"{SERVICE}.{method}"]
    process = QProcess()
    process.start(program, [*call, "--timeout", str(GDBUS_TIMEOUT_S), "--", *args])
    if not process.waitForFinished((GDBUS_TIMEOUT_S + 1) * 1000):
        process.kill()
        process.waitForFinished()
        return ""
    if process.exitStatus() != QProcess.ExitStatus.NormalExit or process.exitCode() != 0:
        return ""
    return bytes(process.readAllStandardOutput().data()).decode(errors="replace")


def build_menu(items: tuple[desktop.TrayEntry, ...], picked: Callable[[Any, bool], None]) -> QMenu:
    """A `QMenu` for the tray entries; choosing an item calls `picked(entry, checked)`."""
    menu = QMenu()
    _fill(menu, items, picked)
    return menu


def _fill(menu: QMenu, items: tuple[Any, ...], picked: Callable[[Any, bool], None]) -> None:
    for entry in items:
        match entry:
            case MenuSeparator():
                menu.addSeparator()
            case MenuSub():
                sub = menu.addMenu(entry.text)
                sub.setEnabled(not entry.disabled)
                _fill(sub, tuple(entry.items), picked)
            case MenuLabel():
                menu.addAction(entry.text).setEnabled(False)
            case MenuItem() | MenuCheck():
                action: QAction = menu.addAction(entry.text)
                action.setEnabled(not entry.disabled)
                if entry.icon:
                    action.setIcon(qicon(entry.icon))
                if isinstance(entry, MenuCheck):
                    action.setCheckable(True)
                    action.setChecked(entry.checked)
                    # Qt flips the tick by itself; it goes back, and the new menu brings what the handler decided
                    action.triggered.connect(
                        lambda checked, e=entry, a=action: a.setChecked(e.checked) or picked(e, checked)
                    )
                else:
                    action.triggered.connect(lambda checked=False, e=entry: picked(e, checked))


_host: QtDesktop | None = None
_dbus_failed = False  # the D-Bus failure is logged once a process


def get(anchor: QObject, *, headless: bool) -> QtDesktop:
    """The process's `QtDesktop`, made the first time (`anchor` is a QObject of the GUI thread, a window's `native`)."""
    global _host
    if _host is None:
        _host = QtDesktop(anchor, headless=headless)
    return _host
