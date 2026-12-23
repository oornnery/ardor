"""The Mail page: a list and its detail."""

from __future__ import annotations

from ardor import (
    AppShell,
    Avatar,
    Badge,
    BottomNav,
    Button,
    Card,
    Column,
    Empty,
    Fit,
    Header,
    Heading,
    Input,
    Item,
    NavItem,
    Page,
    Row,
    Separator,
    Sidebar,
    SidebarInset,
    Spacer,
    Text,
    TextArea,
    lazy,
)

from ...components import demo, page
from ...registry import docs
from .state import MailState, Message


def folders(m: MailState):
    unread = sum(x.unread for x in m.messages if x.folder == "Inbox")
    for name, icon in (("Inbox", "inbox"), ("Archive", "archive")):
        badge = unread if name == "Inbox" else None
        yield NavItem(
            name, icon=icon, active=m.folder == name, badge=badge, on_click=MailState.show, value=name, key=name
        )


def message_list(m: MailState):
    query = m.search.value.strip().lower()
    shown = [x for x in m.messages if x.folder == m.folder and query in f"{x.sender} {x.subject} {x.body}".lower()]
    with Column(gap=0, height="100%", grow=True):
        with Column(pad=3, css={"border-bottom": "1px solid var(--border)"}):
            yield Input(
                m.search,
                icon="search",
                placeholder=f"Search {m.folder.lower()}",
                clearable=True,
                size="lg",
                aria_label="Search",
            )
        with Page(pad=2, gap=1):
            for x in shown:
                yield Item(
                    title=x.sender,
                    description=x.subject,
                    media=Avatar(name=x.sender),
                    actions=[Badge("New") if x.unread else Text(x.time, muted=True, size="xs")],
                    variant="muted" if x.id == m.picked else "default",
                    size="sm",
                    on_click=MailState.open,
                    value=x.id,
                    key=x.id,
                )
            if not shown:
                yield Empty(
                    icon="search",
                    title="No messages",
                    description="Nothing here matches the search.",
                    css={"border": 0},
                )


def reader_header(message: Message, back: bool):
    with Header():
        if back:
            yield Button(
                icon="arrow-left", variant="ghost", width=11, height=11, tooltip="Back", on_click=MailState.close
            )
        yield Spacer()
        move = "Archive" if message.folder == "Inbox" else "Inbox"
        yield Button(
            icon="mail",
            variant="ghost",
            width=11,
            height=11,
            tooltip="Mark as unread",
            on_click=MailState.mark_unread,
        )
        yield Button(
            icon=move.lower(),
            variant="ghost",
            width=11,
            height=11,
            tooltip=f"Move to {move}",
            on_click=MailState.move,
            value=move,
        )


def reader(m: MailState, message: Message | None, back: bool):
    if message is None:
        with Column(grow=True, height="100%", justify="center"):
            yield Empty(
                icon="mail-open",
                title="No message open",
                description="Pick one from the list to read it.",
                css={"border": 0},
            )
        return
    with Column(gap=0, height="100%", grow=True):
        yield from reader_header(message, back)
        with Page(pad=4, gap=4, key=f"message-{message.id}"):
            yield Heading(message.subject, level=3)
            with Row(gap=3):
                yield Avatar(name=message.sender)
                yield Text(message.sender, weight="medium", grow=True)
                yield Text(message.time, muted=True, size="sm")
            yield Separator()
            yield Text(message.body, css={"white-space": "pre-line"})
            for n, text in enumerate(message.replies):
                with Card(title="You", key=n):
                    yield Text(text, css={"white-space": "pre-line"})
            yield TextArea(m.reply, placeholder=f"Reply to {message.sender}", rows=4, aria_label="Reply", key="reply")
            with Row(justify="end"):
                yield Button(
                    "Send", icon="send", height=11, disabled=not m.reply.value.strip(), on_click=MailState.send
                )


def side_by_side(m: MailState, message: Message | None):
    with Row(gap=0, height="100%", align="stretch"):
        with Column(gap=0, width=72, css={"flex": "none", "border-right": "1px solid var(--border)"}):
            yield message_list(m)
        yield reader(m, message, back=False)


def one_at_a_time(m: MailState, message: Message | None):
    yield message_list(m) if message is None else reader(m, message, back=True)


def mail(s):
    m = s.mail
    message = next((x for x in m.messages if x.id == m.picked), None)
    with AppShell():
        with Sidebar(title="Workshop", subtitle="clara@example.com", icon="hammer", width=48):
            yield folders(m)
        with SidebarInset():
            yield Fit({0: lazy(one_at_a_time, m, message), 560: lazy(side_by_side, m, message)}, grow=True)
        with BottomNav():
            yield folders(m)


@docs("templates", "Mail")
def mail_page(s):
    yield page(
        "Mail",
        "A list and its detail side by side. On a phone the list fills the screen and a message opens over it.",
        demo(
            mail,
            "List and detail",
            "`Fit` picks the arrangement by the width of the panel; both read the same `picked`.",
            height=44,
            phone=True,
            parts=(Message, MailState, folders, message_list, reader, side_by_side, one_at_a_time),
        ),
        also=("AppShell", "Sidebar", "SidebarInset", "BottomNav", "Fit", "Item", "lazy"),
    )
