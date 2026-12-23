"""The frame around every page: header, bottom bar on a phone, sidebar in a wide window, and the expense drawer."""

from __future__ import annotations

from ardor import (
    AppShell,
    BottomNav,
    Button,
    Column,
    Fab,
    Header,
    Heading,
    NavItem,
    Outlet,
    Page,
    Sidebar,
    SidebarGroup,
    SidebarInset,
    current_page,
)

from .components.expense_drawer import expense_drawer
from .components.touch import TOUCH
from .data import budgets
from .screens import DETAIL, SCREENS
from .state import Pocket

CONTENT_WIDTH = "60rem"
PAGE_PAD = "1rem 1rem 5.5rem"  # the last row scrolls clear of the Fab


def nav_items(s: Pocket):
    page = "activity" if current_page() == DETAIL else current_page()
    over = sum(b.spent > b.limit for b in budgets(s.transactions, s.today, s.budget))
    for name, (title, icon) in SCREENS.items():
        yield NavItem(
            title, icon=icon, to=name, active=name == page, badge=over if name == "budgets" else None, key=name
        )


def shell(s: Pocket):
    page = current_page()
    with AppShell():
        with Sidebar(title="Pocket", icon="wallet"), SidebarGroup():
            yield from nav_items(s)
        with SidebarInset():
            with Header(key="header"):
                if page == DETAIL:
                    yield Button(
                        icon="arrow-left",
                        variant="ghost",
                        to=-1,
                        tooltip="Back",
                        width=TOUCH,
                        height=TOUCH,
                        css={"margin-left": "-0.75rem"},  # the arrow, not its box, lines up with the page
                        key="back",
                    )
                yield Heading("Transaction" if page == DETAIL else SCREENS[page][0], level=3, key="title")
            with Page(pad=PAGE_PAD, align="center"), Column(gap=4, max_width=CONTENT_WIDTH):
                yield Outlet()
        with BottomNav():
            yield from nav_items(s)
    if page in ("home", "activity", "budgets"):
        yield Fab("plus", "Add expense", on_click=Pocket.set_adding, value=True, key="add-expense")
    yield expense_drawer(s)
