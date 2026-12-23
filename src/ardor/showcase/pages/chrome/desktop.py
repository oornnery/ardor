"""The Desktop page: system notifications and the tray icon."""

from __future__ import annotations

from ardor import Button, Column, MenuCheck, MenuItem, MenuSeparator, Row, Text, Tray

from ...components import demo, page
from ...registry import docs
from .state import ChromeState


def notify_basic(s):
    yield Button("Notify me", icon="bell", on_click=ChromeState.notify_me, key="notify-me")
    yield Text(
        f"{s.chrome.notices} sent, {s.chrome.notice_clicks} clicked, last shown: {s.chrome.notice_where}. If the "
        "system cannot show one, it appears here as a toast.",
        muted=True,
        size="sm",
    )


def notify_call(s):
    with Row(gap=2):
        yield Button("Ring", icon="phone", on_click=ChromeState.ring, key="ring")
        yield Button("Caller gives up", variant="outline", on_click=ChromeState.caller_left, key="caller-left")
    yield Text(s.chrome.call, muted=True, size="sm")


def tray_basic(s):
    tray = Tray(
        "bell",
        tooltip="Showcase",
        menu=lambda state: [
            MenuItem("Resume" if state.chrome.paused else "Pause", ChromeState.toggle_pause),
            MenuCheck("Sound", True, on_change=ChromeState.toggle_pause),
            MenuSeparator(),
            MenuItem("Quit", ChromeState.leave, icon="log-out"),
        ],
        on_click=ChromeState.notify_me,
    )
    # App(state, view, tray=tray, close_to_tray=True): the window's X hides it, the tray's Quit really quits
    with Column(gap=1, align="center"):
        yield Text(f"Tray icon: {tray.icon}, tooltip: {tray.tooltip}", mono=True, size="sm")
        yield Text("The showcase has no tray: a demo app should not add an icon to your panel.", muted=True, size="sm")


@docs("chrome", "Desktop")
def desktop(s):
    yield page(
        "Desktop",
        "Notifications and the system tray. `notify(...)` is an effect; `Tray` goes in `App(tray=...)`. "
        "On Linux with Qt a notification goes to the freedesktop service (or the tray balloon) and the tray is a "
        "`QSystemTrayIcon`; on Windows both use a `NotifyIcon`. `--web` and macOS send the notification to the "
        "page's Notification API (the browser asks first) and have no tray: a warning is logged once. What cannot "
        "be shown becomes a toast.",
        demo(
            notify_basic,
            "notify",
            "Click the notification to run `on_click`. `key` makes the next one replace this one where the system "
            "allows it. A headless run and the `Tester` only record it.",
            width=26,
        ),
        demo(
            notify_call,
            "Buttons, and one that stays",
            "`actions` adds buttons with a handler each, `stay=True` keeps it on screen and "
            "`dismiss_notification(key)` takes it away. Linux shows the buttons; elsewhere it is a plain notification.",
            width=26,
        ),
        demo(
            tray_basic,
            "Tray",
            "`menu` takes items or a function of the state, run again after each change: the menu is rebuilt only "
            "when it differs. A left click runs `on_click`, or brings the window back. With "
            "`App(close_to_tray=True)` the window's X hides it while the tray is up.",
            width=30,
        ),
        props={
            "notify.title": "The first line. At most 128 characters.",
            "notify.text": "The body. At most 1024 characters.",
            "notify.icon": "A Lucide name or a local image path; on Linux the default is `App(icon=)`. "
            "The page API ignores it.",
            "notify.key": "A notification with the same key replaces the earlier one.",
            "notify.on_click": "A handler without arguments, run through the event queue when it is clicked.",
            "notify.on_result": 'Handler `(state, shown)` once it is known where it went: `"system"`, `"tray"`, '
            '`"page"` or `"toast"`. A headless run shows nothing and reports nothing.',
            "notify.actions": 'Buttons: `[("Answer", handler), ("Decline", handler)]`. Linux only.',
            "notify.stay": "Keeps it on screen until it is answered or dismissed (Linux and the page API).",
            "dismiss_notification.key": "Takes away the notification with this key.",
            "Tray.icon": "A Lucide name or a local image path.",
            "Tray.tooltip": "Text on hover. At most 128 characters.",
            "Tray.menu": "`MenuItem`, `MenuCheck` (with `on_change`), `MenuLabel`, `MenuSub` and `MenuSeparator`, "
            "or `fn(state)` returning them.",
            "Tray.on_click": "Run on a left click; without it the click shows the main window.",
            "App(close_to_tray=)": "The window's X hides it instead of closing, while the tray is up. "
            "`quit_app()` still quits.",
        },
        also=("Tray", "notify", "dismiss_notification"),
    )
