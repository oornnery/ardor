"""The Tabs page."""

from __future__ import annotations

from ardor import Badge, Button, Input, Row, Stat, Tabs, Text

from ...components import demo, page
from ...registry import docs
from .state import LayoutState


def tabs_basic(s):
    tabs = [("overview", "Overview"), ("reports", "Reports"), ("alerts", "Alerts")]
    with Tabs(value=LayoutState.tab, tabs=tabs, label="Dashboard", width="100%"):
        if s.layout.tab == "overview":
            with Row(gap=3):
                yield Stat("Active users", "2,481", delta="+6%", tone="success")
                yield Stat("Average time", "4m 12s", delta="-3%", tone="success")
        elif s.layout.tab == "reports":
            yield Text("3 reports scheduled for this week.", muted=True)
        else:
            yield Badge("2 open alerts", tone="warning", dot=True)


def tabs_form(s):
    tabs = [("profile", "Profile"), ("account", "Account")]
    with Tabs(value=LayoutState.tab_inner, tabs=tabs, label="Settings", width="100%"):
        if s.layout.tab_inner == "profile":
            yield Input("Ann Smith", label="Name")
        else:
            yield Input("ann@example.com", label="Email", type="email")
        yield Button("Save", variant="primary", size="sm")


def tabs_icons(s):
    tabs = [
        ("account", "Account", {"icon": "user"}),
        ("security", "Security", {"icon": "shield"}),
        ("billing", "Billing", {"icon": "credit-card", "disabled": True}),
        ("team", "Team", {"icon": "users"}),
    ]
    with Tabs(value=LayoutState.tab_line, tabs=tabs, variant="line", label="My account", width="100%"):
        yield Text(f"Open tab: {s.layout.tab_line}. The arrows skip Billing, which is disabled.", muted=True)


def tabs_vertical(s):
    tabs = [("general", "General"), ("notices", "Notices"), ("privacy", "Privacy")]
    with Tabs(value=LayoutState.tab_vert, tabs=tabs, orientation="vertical", label="Preferences"):
        yield Text(f"Preferences: {s.layout.tab_vert}.", muted=True)


@docs("layout", "Tabs")
def tabs_page(s):
    yield page(
        "Tabs",
        "Accessible tabs: arrows, Home and End switch tabs. The children are the body of the active tab.",
        demo(tabs_basic, "Default", "`value` binds to a state field; the `if` picks the body of each tab.", width=36),
        demo(tabs_form, "With card", "Each tab shows a card with its fields.", width=30),
        demo(
            tabs_icons,
            "Line, icon and disabled",
            '`variant="line"` underlines the active tab; `{"icon":, "disabled":}` as the third item.',
            width=40,
        ),
        demo(
            tabs_vertical,
            "Vertical",
            '`orientation="vertical"`: the list sits at the side and the arrows are ↑ and ↓.',
            width=30,
        ),
        props={
            "value": "The id of the active tab. Accepts a state field.",
            "tabs": 'List of `(id, label)`, `(id, label, {"icon": name, "disabled": True})` or a dict '
            '`{"id":, "label":, "icon":, "disabled":}`.',
            "orientation": "`horizontal` (default) or `vertical`.",
            "variant": "`default` (pill) or `line` (underline on the active tab).",
            "on_change": "Handler that receives the id; replaces the automatic write.",
            "label": "Name of the tab set for screen readers.",
        },
    )
