"""The layout group state: what its demos change."""

from __future__ import annotations

from ardor import Field, ScrollEvent, State, toast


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
    bold: bool = False
    italic: bool = False
    align: str | None = "left"
    lines: tuple[str, ...] = ("Server started on port 8000", "Connected to the database")
    following: bool = True
    status_clicks: int = 0
    menu_pick: str = ""
    email: Field = Field()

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
