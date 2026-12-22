"""The DropdownMenu page."""

from __future__ import annotations

from ardor import DropdownMenu, MenuCheck, MenuItem, MenuLabel, MenuRadio, MenuSeparator, MenuSub, Text

from ...components import demo, page
from ...registry import docs
from .state import OverlayState


def dropdown_basic(s):
    yield DropdownMenu(
        "Account",
        trigger_icon="user",
        items=[
            MenuLabel("My account"),
            MenuItem("Profile", OverlayState.pick, "Profile opened", icon="user", shortcut="Ctrl+P", key="profile"),
            MenuItem("Invoices", OverlayState.pick, "Invoices opened", icon="credit-card"),
            MenuItem("Settings", OverlayState.pick, "Settings opened", icon="settings", shortcut="Ctrl+,"),
            MenuSeparator(),
            MenuItem("Invite team", OverlayState.pick, "Invite sent", icon="user-plus", disabled=True),
            MenuItem("Sign out", OverlayState.pick, "See you", icon="log-out", destructive=True),
        ],
    )
    yield Text(f"Last: {s.overlay.picked or 'none'}", muted=True, size="sm")


def dropdown_rich(s):
    yield DropdownMenu(
        "View",
        trigger_icon="layout-grid",
        items=[
            MenuLabel("Panel"),
            MenuCheck("Show grid", OverlayState.grid),
            MenuCheck("Show ruler", OverlayState.ruler, icon="ruler"),
            MenuSeparator(),
            MenuLabel("Layout"),
            MenuRadio(OverlayState.layout, [("list", "List"), ("cards", "Cards"), ("table", "Table")]),
            MenuSeparator(),
            MenuSub(
                "Share",
                [
                    MenuItem("Email", OverlayState.pick, "Email", icon="mail"),
                    MenuItem("Copy link", OverlayState.pick, "Link copied", icon="link"),
                    MenuSub("More", [MenuItem("Slack", OverlayState.pick, "Slack"), MenuItem("Teams", None)]),
                ],
                icon="share-2",
            ),
        ],
    )
    on = [name for name, flag in (("grid", s.overlay.grid), ("ruler", s.overlay.ruler)) if flag]
    yield Text(
        f"Showing: {', '.join(on) or 'nothing'} · layout {s.overlay.layout} · last: {s.overlay.picked or '-'}",
        muted=True,
        size="sm",
    )


def dropdown_icon(s):
    yield DropdownMenu(
        trigger_icon="ellipsis",
        items=[
            MenuItem("Rename", OverlayState.pick, "Rename", icon="pencil"),
            MenuItem("Duplicate", OverlayState.pick, "Duplicate", icon="copy"),
            MenuItem("Archive", OverlayState.pick, "Archive", icon="archive"),
        ],
    )


def dropdown_link(s):
    yield DropdownMenu(
        "Go to",
        items=[
            MenuItem("Button", to="button", icon="mouse-pointer-click"),
            MenuItem("Input", to="input", icon="text-cursor-input"),
            MenuItem("GitHub", href="https://github.com/oornnery/ardor", icon="external-link"),
        ],
    )


@docs("overlay", "DropdownMenu")
def dropdown_menu(s):
    yield page(
        "DropdownMenu",
        "A button that opens a menu of actions, with icons, shortcuts, labels, separators and disabled items.",
        demo(
            dropdown_basic,
            "Default",
            "The items are `MenuItem`; `MenuLabel` and `MenuSeparator` organize them. Arrows and Esc work. "
            "`key=` names the item (the Profile one is `item:profile`).",
        ),
        demo(
            dropdown_rich,
            "Submenu, check and single choice",
            "`MenuSub` opens another menu (→ opens, ← closes); `MenuCheck` checks and `MenuRadio` "
            "picks one, without closing. "
            "Typing a letter jumps to the next item that starts with it.",
        ),
        demo(dropdown_icon, "Icon only", "With no trigger text, it becomes the three-dot button."),
        demo(
            dropdown_link,
            "Going to another page",
            "The item handler calls `navigate`. With a plain `App(pages=...)`, `to=` does the same. "
            "`href=` opens an address in the browser (`http` and `https` only).",
        ),
        also=("MenuItem", "MenuLabel", "MenuSeparator", "MenuSub", "MenuCheck", "MenuRadio"),
        props={
            "trigger": "The trigger button text.",
            "items": "List of `MenuItem`, `MenuLabel`, `MenuSeparator`, `MenuSub`, `MenuCheck` and `MenuRadio`.",
            "trigger_icon": "Lucide icon of the trigger.",
            "variant": "The trigger `Button` look (default `outline`; `ghost` for a toolbar or a row action).",
            "size": "The trigger `Button` size (default `md`).",
        },
    )
