"""Desktop pieces: system notifications (`notify`) and the system tray (`Tray`).

```python
App(Dash(), view, tray=Tray("bell", tooltip="Dash", menu=lambda s: [MenuItem("Pause", Dash.pause)]))
notify("Backup done", "12 files", on_click=Dash.open_report)     # in a handler
```

Where it really happens: Linux with the Qt backend (`pyardor[qt]`) uses the freedesktop notification service and a
`QSystemTrayIcon`; Windows uses a WinForms `NotifyIcon` and its balloon (a toast on Windows 10 and 11); `--web` and
macOS hand `notify` to the page's Notification API (the browser asks for permission) and have no tray. Anything that
cannot be shown falls back to an in-app `toast`.
"""

from __future__ import annotations

import logging
import os
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal

from .components.overlay import MenuCheck, MenuItem, MenuLabel, MenuSeparator, MenuSub
from .effects.effects import MAIN, _existing, _sink
from .icons import icon_svg
from .tree import UNSET, Callback

if TYPE_CHECKING:
    from .session import Session

log = logging.getLogger("ardor")
type Handler = Callable[..., Any]
type TrayEntry = MenuItem | MenuSeparator | MenuLabel | MenuSub | MenuCheck
type Shown = Literal["system", "tray", "page", "toast"]  # where a notification ended up
SHOWN = ("system", "tray", "page", "toast")

TITLE_MAX = 128  # characters of a notification title
TEXT_MAX = 1024  # characters of a notification text
KEY_MAX = 64  # characters of a notification key
TOOLTIP_MAX = 128  # characters of the tray tooltip
IMAGE_SUFFIXES = (".png", ".jpg", ".jpeg", ".svg", ".ico", ".gif", ".bmp", ".webp")
TRAY_WEB = "Tray is not available with --web (the browser has no tray)"
TRAY_UNSUPPORTED = "Tray is not available on macOS"
TRAY_NO_SYSTEM = "Tray: this desktop has no system tray"


@dataclass(frozen=True, slots=True)
class Notice:
    """A checked notification. `icon` is a Lucide name or an absolute image path (`is_file_icon`)."""

    title: str
    text: str
    icon: str | None
    key: str | None
    on_result: Handler | None = field(default=None, compare=False)  # told where it was shown (`Shown`)


def is_file_icon(icon: str) -> bool:
    """Is `icon` an image file (always absolute once checked) and not a Lucide name?"""
    return os.path.isabs(icon)


def _icon(who: str, icon: Any) -> str | None:
    """A Lucide name (checked against the icon set) or the absolute path of a local image that exists."""
    if icon is None:
        return None
    if not isinstance(icon, (str, os.PathLike)):
        raise ValueError(f"{who}: icon must be a Lucide name or an image path, got {icon!r}")
    text = os.fspath(icon)
    if Path(text).suffix.lower() in IMAGE_SUFFIXES:
        return _existing(who, text)
    try:
        icon_svg(text)
    except KeyError as exc:
        raise ValueError(f"{who}: {exc.args[0]}") from None
    return text


def _text(who: str, name: str, value: Any, limit: int, *, required: bool = False) -> str:
    if not isinstance(value, str) or (required and not value.strip()) or len(value) > limit:
        need = "a non-empty text" if required else "a text"
        raise ValueError(f"{who}: {name} must be {need} of up to {limit} characters")
    return value


def notify(
    title: str,
    text: str = "",
    *,
    icon: str | None = None,
    key: str | None = None,
    on_click: Handler | None = None,
    on_result: Handler | None = None,
) -> None:
    """Show a system notification. `on_click` is a handler without arguments, run when the user clicks it.
    `on_result(state, shown)` runs once it is known where the notification went: `"system"` (the notification
    service), `"tray"` (the tray's balloon), `"page"` (the page's Notification API) or `"toast"` (nothing else could
    show it). A headless run shows nothing and reports nothing.

    `icon` is a Lucide name or a local image path. `key` replaces an earlier notification with the same key where the
    system allows it. Linux/Qt uses the freedesktop notification service (or the tray's balloon); Windows the balloon
    of a tray icon (shown as a toast); `--web` and macOS use the page's Notification API. If nothing can show it, a
    `toast` appears in the window instead.
    Headless runs and the `Tester` never show anything: they record it (`Tester.notifications`).
    """
    _text("notify", "title", title, TITLE_MAX, required=True)
    _text("notify", "text", text, TEXT_MAX)
    if key is not None:
        _text("notify", "key", key, KEY_MAX, required=True)
    for name, handler in (("on_click", on_click), ("on_result", on_result)):
        if handler is not None and not callable(handler):
            raise ValueError(f"notify: {name} must be a handler, got {handler!r}")
    note = Notice(title.strip(), text, _icon("notify", icon), key, on_result)
    _sink("notify").actions.append(lambda session: send_notice(session, note, on_click))


def send_notice(session: Session, note: Notice, on_click: Handler | None) -> None:
    session.screen.transport.notify(session, note, on_click)


def page_notice(session: Session, note: Notice, on_click: Handler | None) -> None:
    """Hand the notification to the page's Notification API; the page shows a toast if the browser refuses.
    The page API takes no `icon`; a click comes back as the one answer of this job."""
    props = {"title": note.title, "text": note.text, "key": note.key}
    if note.on_result is not None:  # the page says `"page"` or `"toast"` once, as the `done` of a job of its own
        props["result"] = f"notify-{next(session.dialogs)}"
        session.screen.handlers[props["result"]] = {"done": Callback(note.on_result, clean=_page_shown)}
    session.run_in_page("notify", props, None if on_click is None else Callback(on_click))


def _page_shown(data: Any) -> str:
    if data not in ("page", "toast"):
        raise ValueError(f"notify: the page shows a notification as 'page' or 'toast', got {data!r}")
    return data


def report(session: Session, note: Notice, shown: Shown) -> None:
    """Tell the app's `on_result` where `note` went (any thread, through the queue)."""
    if note.on_result is not None:
        session.post(note.on_result, shown, None)


def notice_fallback(session: Session, note: Notice) -> None:
    """The system could not show `note`: a toast in the main window says it instead. Any thread."""
    session.submit(session.notify, note.title, note.text or None)
    report(session, note, "toast")


def click_handler(session: Session, handler: Handler | None) -> Callable[[], None] | None:
    """What a transport calls (from any thread) when the notification is clicked: `handler` runs through the queue."""
    if handler is None:
        return None

    def clicked() -> None:
        session.post(handler, UNSET, None)

    return clicked


# ---------------------------------------------------------------- tray


@dataclass(frozen=True, slots=True, init=False)
class Tray:
    """The app's system tray icon: `App(tray=Tray("bell", tooltip="Dash", menu=[MenuItem("Pause", Dash.pause)]))`.

    `icon` is a Lucide name or a local image path. `menu` is a list of `MenuItem`, `MenuCheck` (with `on_change`),
    `MenuLabel`, `MenuSub` and `MenuSeparator`, or a function `fn(state)` that returns it: it runs again after each
    event and the menu is rebuilt only when it changed (`lambda s: [MenuItem("Resume" if s.paused else "Pause", ...)]`).
    `on_click` runs on a left click; without it the click brings the window back (`App(close_to_tray=True)`).
    The tray shows on Linux (Qt) and Windows; on macOS and `--web` a warning is logged once and nothing shows. On
    Windows a Lucide icon becomes the window's icon (`App(icon=)`): WinForms draws image files, not SVG.
    """

    icon: str
    tooltip: str | None
    menu: tuple[TrayEntry, ...] | Callable[[Any], Iterable[TrayEntry]]
    on_click: Handler | None

    def __init__(
        self,
        icon: str,
        *,
        tooltip: str | None = None,
        menu: Iterable[TrayEntry] | Callable[[Any], Iterable[TrayEntry]] = (),
        on_click: Handler | None = None,
    ) -> None:
        if tooltip is not None:
            _text("Tray", "tooltip", tooltip, TOOLTIP_MAX)
        if on_click is not None and not callable(on_click):
            raise ValueError(f"Tray: on_click must be a handler, got {on_click!r}")
        object.__setattr__(self, "icon", _icon("Tray", icon))
        object.__setattr__(self, "tooltip", tooltip)
        object.__setattr__(self, "menu", menu if callable(menu) else _entries(menu))
        object.__setattr__(self, "on_click", on_click)


def _entries(items: Iterable[Any]) -> tuple[TrayEntry, ...]:
    """The tray menu, checked: one bad item raises `ValueError` naming it."""
    out: list[TrayEntry] = []
    for item in items:
        match item:
            case MenuItem(to=str()) | MenuItem(href=str()):
                raise ValueError(f"Tray menu: {item.text!r} uses to= or href=, use on_click")
            case MenuCheck(on_change=None):
                raise ValueError(f"Tray menu: {item.text!r} needs on_change=")
            case MenuCheck(checked=bool()) | MenuItem() | MenuSeparator() | MenuLabel():
                out.append(item)
            case MenuSub():
                out.append(MenuSub(item.text, _entries(item.items), item.icon, item.disabled))
            case _:
                raise ValueError(f"Tray menu: {item!r} is not supported (MenuItem, MenuCheck, MenuSub, ...)")
    return tuple(out)


def tray_items(tray: Tray, state: Any) -> tuple[TrayEntry, ...]:
    """The menu for this state: the fixed one, or what `menu(state)` returns."""
    menu = tray.menu
    return menu if isinstance(menu, tuple) else _entries(menu(state))


def sync_tray(session: Session) -> None:
    """Worker thread, after each event: hand the transport the tray menu when it changed (cheap tuple compare)."""
    tray = session.app.tray
    if tray is None or session.tray_on is False:
        return
    try:
        items = tray_items(tray, session.state)
    except Exception as exc:  # the old menu stays; the error shows like any handler's
        session._report(exc)
        return
    if items != session.tray_items:
        session.tray_items, session.tray_on = items, True
        session.transport.set_tray(session, tray, items)


def tray_unavailable(session: Session, reason: str) -> None:
    """The transport cannot show the tray: warn once, and `close_to_tray` stops hiding the window. Any thread."""
    if session.tray_on is not False:
        log.warning(reason)
    session.tray_on = False


def tray_clicked(session: Session) -> None:
    """Left click on the tray icon (any thread): the app's `on_click`, or bring the main window back."""
    tray = session.app.tray
    if tray is None:
        return
    if tray.on_click is not None:
        session.post(tray.on_click, UNSET, None)
    else:
        session.submit(show_main, session)


def show_main(session: Session) -> None:
    transport = session.screens[MAIN].transport
    transport.window("show", None)
    transport.window("focus", None)


def tray_picked(session: Session, entry: TrayEntry, checked: bool | None = None) -> None:
    """A tray menu item was chosen (any thread): its handler runs through the queue, with a draft, like a menu click."""
    if isinstance(entry, MenuItem) and entry.on_click is not None:
        session.submit(session.apply_handler, entry.on_click, UNSET, entry.value)
    elif isinstance(entry, MenuCheck) and entry.on_change is not None:
        session.submit(session.apply_handler, entry.on_change, not entry.checked if checked is None else checked)


def hide_to_tray(session: Session) -> bool:
    """The window's X with `close_to_tray`: hide it instead of closing, when a tray is there to bring it back."""
    if not session.app.close_to_tray or not session.tray_on or session.quitting or session.stopped or session.closed:
        return False
    session.screens[MAIN].transport.window("hide", None)
    return True
