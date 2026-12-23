"""The Feed page: a list by day, phone first."""

from __future__ import annotations

from ardor import (
    AppShell,
    Avatar,
    BottomNav,
    Button,
    Card,
    Column,
    Empty,
    Fab,
    Header,
    Icon,
    NavItem,
    Page,
    Row,
    Sidebar,
    SidebarInset,
    Text,
    TextArea,
)

from ...components import demo, page
from ...registry import docs
from .state import Entry, FeedState


def tabs(f: FeedState):
    for name, icon in (("Log", "notebook-text"), ("Mentions", "bell"), ("Saved", "bookmark")):
        badge = f.unread if name == "Mentions" else None
        yield NavItem(name, icon=icon, active=f.tab == name, badge=badge, on_click=FeedState.show, value=name, key=name)


def entry_row(e: Entry):
    with Row(gap=3, align="start", key=e.id):
        yield Avatar(name=e.author)
        with Column(gap=1, grow=True):
            with Row(gap=2):
                yield Text(e.author, weight="medium")
                yield Text(e.time, muted=True, size="sm")
            yield Text(e.text)
            with Row(gap=1):
                yield Icon("map-pin", size=14, css={"color": "var(--muted-foreground)"})
                yield Text(e.place, muted=True, size="sm")
        yield Button(
            icon="bookmark-check" if e.saved else "bookmark", variant="secondary" if e.saved else "ghost", width=11,
            height=11, tooltip="Remove from saved" if e.saved else "Save", on_click=FeedState.toggle_saved, value=e.id,
            css={"margin-top": "-0.375rem"},
        )  # fmt: skip


def composer(f: FeedState):
    with Card(key="composer"):
        yield TextArea(f.note, label="New entry", placeholder="What was done, and where?", rows=3, key="note")
        with Row(justify="end"):
            yield Button("Cancel", variant="ghost", height=11, on_click=FeedState.cancel)
            yield Button("Post", height=11, on_click=FeedState.post)


def feed(s):
    f = s.feed
    shown = [e for e in f.entries if f.tab == "Log" or (e.saved if f.tab == "Saved" else e.mention)]
    with AppShell():
        with Sidebar(title="Orchard Farm", subtitle="Daily log", icon="sprout", width=52):
            yield tabs(f)
        with SidebarInset():
            yield Header(title=f.tab)
            with Page(pad=4, align="center"), Column(gap=6, max_width="36rem", css={"padding-bottom": "4rem"}):
                if f.writing:
                    yield composer(f)
                for day in dict.fromkeys(e.day for e in shown):
                    with Column(gap=4, key=day):
                        yield Text(day, muted=True, size="sm", weight="medium")
                        yield [entry_row(e) for e in shown if e.day == day]
                if not shown:
                    yield Empty(
                        icon="bookmark",
                        title="Nothing saved",
                        description="Save an entry to find it here.",
                        css={"border": 0},
                    )
        yield Fab("plus", "New entry", on_click=FeedState.compose)
        with BottomNav():
            yield tabs(f)


@docs("templates", "Feed")
def feed_page(s):
    yield page(
        "Feed",
        "A phone screen first: entries by day, one floating action and the tabs at the bottom.",
        demo(
            feed,
            "Daily log",
            "On a wide window the tabs move to the sidebar and the entries keep a readable width.",
            height=44,
            phone=True,
            parts=(Entry, FeedState, tabs, entry_row, composer),
        ),
        also=("AppShell", "Sidebar", "SidebarInset", "BottomNav", "Fab", "Avatar"),
    )
