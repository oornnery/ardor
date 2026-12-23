"""Wires Pocket together: state, pages, frame, theme and window. The POCKET_* variables are for screenshots."""

from __future__ import annotations

import os
from datetime import date

from ardor import App

from .data import sample
from .layout import shell
from .pages.activity import activity_page
from .pages.budgets import budgets_page
from .pages.home import home_page
from .pages.settings import settings_page
from .pages.transaction import transaction_page
from .state import Pocket

PAGES = {
    "home": home_page,
    "activity": activity_page,
    "budgets": budgets_page,
    "settings": settings_page,
    "transaction": transaction_page,
}


def build_app(today: date | None = None) -> App[Pocket]:
    """POCKET_THEME (light, dark), POCKET_PAGE (a page) and POCKET_OPEN=1 (the drawer of a new expense)."""
    chosen = os.environ.get("POCKET_THEME")
    theme = "dark" if chosen == "dark" else "light" if chosen == "light" else "system"
    today = today or date.today()
    transactions = sample(today)
    return App(
        Pocket(
            today=today,
            transactions=transactions,
            opened=transactions[0].id,
            adding=os.environ.get("POCKET_OPEN") == "1",
            day=today.isoformat(),
            theme=theme,
        ),
        pages=PAGES,
        layout=shell,
        start=os.environ.get("POCKET_PAGE"),
        title="Pocket",
        theme=theme,
        toast_position="top-center",
        size=(390, 844),
        min_size=(320, 480),
    )
