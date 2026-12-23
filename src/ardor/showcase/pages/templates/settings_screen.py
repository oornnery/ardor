"""The Settings screen page: sections at the side and grouped rows."""

from __future__ import annotations

from ardor import (
    Button,
    Card,
    CardFooter,
    Column,
    Fit,
    Heading,
    Input,
    NavItem,
    Node,
    Page,
    Row,
    Select,
    Separator,
    Switch,
    Tabs,
    Text,
    lazy,
)

from ...components import demo, page
from ...registry import docs
from .state import SettingsState


def setting(label: str, hint: str, control: Node):
    """One row: the control sits at the end; where both do not fit it goes below the text and fills the line."""
    with Row(gap=4, wrap=True, justify="between", key=label):
        with Column(gap=1, css={"flex": "999 1 9rem"}):
            yield Text(label, weight="medium")
            yield Text(hint, muted=True, size="sm")
        yield control


def profile(p: SettingsState):
    invalid = "@" not in p.email.value
    with Card(title="Profile", description="What other people see beside your work."):
        yield setting(
            "Name",
            "Shown on comments and reports.",
            Input(p.name, aria_label="Name", css={"flex": "1 1 16rem"}, key="name"),
        )
        yield Separator()
        error = "Enter a valid address" if invalid else None
        yield setting(
            "Email",
            "Used to sign in.",
            Input(p.email, type="email", aria_label="Email", error=error, css={"flex": "1 1 16rem"}, key="email"),
        )
        with CardFooter():
            yield Button("Discard", variant="ghost", disabled=not p.changed, on_click=SettingsState.discard)
            yield Button("Save changes", disabled=invalid or not p.changed, on_click=SettingsState.save)
    with Card(title="Region"):
        languages = [("en", "English"), ("pt", "Portuguese"), ("de", "German")]
        days = [("monday", "Monday"), ("sunday", "Sunday")]
        yield setting(
            "Language",
            "Menus and emails.",
            Select(SettingsState.language, languages, aria_label="Language", css={"flex": "1 1 8.5rem"}),
        )
        yield Separator()
        yield setting(
            "Week starts on",
            "Calendars and reports.",
            Select(SettingsState.week_start, days, aria_label="Week starts on", css={"flex": "1 1 8.5rem"}),
        )


def notifications(p: SettingsState):
    with Card(title="Email", description=f"Sent to {p.saved[1]}."):
        yield setting(
            "Mentions", "When somebody writes your name.", Switch(SettingsState.mentions, aria_label="Mentions")
        )
        yield Separator()
        yield setting(
            "Weekly summary",
            "What changed in your projects.",
            Switch(SettingsState.digest, aria_label="Weekly summary"),
        )
        if p.digest:
            days = [("monday", "Monday"), ("friday", "Friday")]
            yield setting(
                "Summary day",
                "Arrives at 8:00.",
                Select(SettingsState.digest_day, days, aria_label="Summary day", css={"flex": "1 1 8.5rem"}),
            )
        yield Separator()
        yield setting(
            "Product news", "New features, once a month.", Switch(SettingsState.product_news, aria_label="Product news")
        )


def security(p: SettingsState):
    with Card(title="Signing in"):
        yield setting(
            "Two-step verification",
            "Ask for a code on a new device.",
            Switch(SettingsState.two_step, aria_label="Two-step verification"),
        )
        yield Separator()
        delays = [("15", "15 minutes"), ("30", "30 minutes"), ("60", "1 hour")]
        yield setting(
            "Sign out when idle",
            "On shared computers.",
            Select(SettingsState.sign_out, delays, aria_label="Sign out when idle", css={"flex": "1 1 8.5rem"}),
        )
    with Card(title="Devices", description="Where your account is open."):
        for n, (device, seen) in enumerate(p.devices):
            if n:
                yield Separator()
            here = seen == "This device"
            end = Button("Sign out", variant="outline", disabled=here, on_click=SettingsState.end_session, value=device)
            yield setting(device, seen, end)


def section(p: SettingsState):
    yield {"Profile": profile, "Notifications": notifications, "Security": security}[p.section](p)


def side_navigation(p: SettingsState):
    with Row(gap=0, height="100%", align="stretch"):
        with Column(gap=1, pad=4, width=56, css={"flex": "none"}):
            yield Heading("Settings", level=3, css={"padding": "0 0.5rem 0.75rem"})
            for name, icon in p.sections:
                active = p.section == name
                yield NavItem(
                    name, icon=icon, active=active, on_click=SettingsState.show, value=name, height=9, key=name
                )
        with Page(pad=4, gap=4, key=p.section):
            yield section(p)


def top_navigation(p: SettingsState):
    with Column(gap=0, height="100%"):
        with Column(gap=3, pad=4, css={"border-bottom": "1px solid var(--border)"}):
            yield Heading("Settings", level=3)
            yield Tabs(value=SettingsState.section, tabs=[(name, name) for name, _ in p.sections], label="Sections")
        with Page(pad=4, gap=4, key=p.section):
            yield section(p)


def settings_screen(s):
    yield Fit({0: lazy(top_navigation, s.settings), 600: lazy(side_navigation, s.settings)}, grow=True)


@docs("templates", "Settings screen")
def settings_page(s):
    yield page(
        "Settings screen",
        "Sections at the side and rows of label, hint and control. On a phone the sections go to the top.",
        demo(
            settings_screen,
            "Sections and rows",
            "Every row is one function, `setting(label, hint, control)`; the control wraps below when it has to.",
            height=40,
            phone=True,
            parts=(
                SettingsState,
                setting,
                profile,
                notifications,
                security,
                section,
                side_navigation,
                top_navigation,
            ),
        ),
        also=("Fit", "Tabs", "NavItem", "Card", "Switch", "Select", "lazy"),
    )
