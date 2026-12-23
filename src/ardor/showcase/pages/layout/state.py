"""The layout group state: what its demos change."""

from __future__ import annotations

from typing import NamedTuple

from ardor import (
    Field,
    ScrollEvent,
    State,
    WorkspaceLayout,
    WorkspacePane,
    WorkspaceSplit,
    WorkspaceTab,
    open_doc,
    toast,
)


class Sale(NamedTuple):
    month: str
    revenue: int


SALES = (Sale("Jan", 4200), Sale("Feb", 5100), Sale("Mar", 4800), Sale("Apr", 6300), Sale("May", 7000))
DOCS = {
    "notes": WorkspaceTab("notes", "Release notes", "file-text"),
    "table": WorkspaceTab("table", "Sales table", "table", dirty=True),
    "chart": WorkspaceTab("chart", "Revenue chart", "chart-column"),
    "todo": WorkspaceTab("todo", "To do", "list-todo"),
}
KEEP_DOCS = (WorkspaceTab("long", "Long text", "file-text"), WorkspaceTab("draft", "Draft", "pencil"))
DOC_ORDER = tuple(DOCS)


class LayoutState(State):
    sizes: tuple[float, ...] = (22.0, 56.0, 22.0)
    vsizes: tuple[float, ...] = (65.0, 35.0)
    stack_at: float = 30
    side_w: int = 220
    collapsed: bool = False
    nav: str = "Inbox"
    unread: int = 3
    back_clicks: int = 0
    tab: str = "overview"
    tab_inner: str = "profile"
    tab_line: str = "account"
    tab_vert: str = "general"
    slide_auto: int = 0
    open_a: bool = True
    open_b: bool = False
    open_c: bool = False
    section: bool = True
    slide: int = 0
    slide_loop: int = 0
    crumb: str = "Projects"
    words_text: Field = Field("Write here: the status bar counts the words, the characters and the reading time.")
    bold: bool = False
    italic: bool = False
    align: str | None = "left"
    lines: tuple[str, ...] = ("Server started on port 8000", "Connected to the database")
    following: bool = True
    status_clicks: int = 0
    menu_pick: str = ""
    email: Field = Field()

    def toggle_collapsed(self) -> None:
        self.collapsed = not self.collapsed

    def pick_nav(self, value: str) -> None:
        self.nav = value

    def read_one(self) -> None:
        self.unread = max(0, self.unread - 1)

    def go_back(self) -> None:
        self.back_clicks += 1
        toast("Going back to Accounts")

    def pick_crumb(self, value: str) -> None:
        self.crumb = value

    def add_line(self) -> None:
        self.lines = (*self.lines, f"Request {len(self.lines) - 1} served in {12 + len(self.lines) * 3} ms")

    def clear_lines(self) -> None:
        self.lines = ()

    def watch_scroll(self, pos: ScrollEvent) -> None:
        self.following = pos.at_bottom

    def notify(self, text: str) -> None:
        toast(text)

    def sign_in(self) -> None:
        toast("Signed in", description=self.email.value or "no email", tone="success")

    def pick_menu(self, value: str) -> None:
        self.menu_pick = value


class WorkspaceState(State):
    layout: WorkspaceLayout = WorkspaceLayout(
        WorkspaceSplit(
            "horizontal",
            (
                WorkspacePane(("notes", "todo"), "notes"),
                WorkspaceSplit("vertical", (WorkspacePane(("chart",), "chart"), WorkspacePane(("table",), "table"))),
            ),
        )
    )

    keep_layout: WorkspaceLayout = WorkspaceLayout(WorkspacePane(("long", "draft"), "long"))
    note: Field = Field()

    def change(self, layout: WorkspaceLayout) -> None:
        self.layout = layout

    def keep_change(self, layout: WorkspaceLayout) -> None:
        self.keep_layout = layout

    def open(self, doc: str) -> None:
        self.layout = open_doc(self.layout, doc)
