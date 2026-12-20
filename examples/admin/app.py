"""Wires the admin together: state, pages, frame, theme and keys. The ADMIN_* variables are for screenshots."""

from __future__ import annotations

import os

from ardor import App, Look

from .data import FIRST_ORDER, ORDER_COUNT
from .layout import shell
from .pages.customers import customers_page
from .pages.orders import orders_page
from .pages.overview import overview
from .pages.report import report_page
from .pages.settings import settings_page
from .state import Admin

PAGES = {
    "overview": overview,
    "orders": orders_page,
    "customers": customers_page,
    "report": report_page,
    "settings": settings_page,
}


def build_app() -> App[Admin]:
    """ADMIN_THEME (light, dark), ADMIN_COLLAPSED=1, ADMIN_PAGE (a page) and ADMIN_OPEN (order, customer)."""
    theme = "dark" if os.environ.get("ADMIN_THEME") == "dark" else "light"
    opened = os.environ.get("ADMIN_OPEN")
    state = Admin(
        collapsed=os.environ.get("ADMIN_COLLAPSED") == "1",
        dark=theme == "dark",
        look=Look(mode=theme),
        detail=FIRST_ORDER + ORDER_COUNT - 1 if opened == "order" else 0,
        adding=opened == "customer",
    )
    return App(
        state,
        pages=PAGES,
        layout=shell,
        start=os.environ.get("ADMIN_PAGE"),
        title="Aurora",
        theme=theme,
        keys={"ctrl+b": Admin.toggle_sidebar, "ctrl+n": Admin.open_new, "ctrl+d": Admin.toggle_dark},
    )
