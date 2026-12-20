"""The pages of the admin: title, icon and description, and how the sidebar groups them."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Screen:
    title: str
    icon: str
    description: str


SCREENS = {
    "overview": Screen("Overview", "layout-dashboard", "How the store did in recent days."),
    "orders": Screen("Orders", "shopping-bag", "All orders, with filter, sorting and row actions."),
    "customers": Screen("Customers", "users", "Who buys from Aurora."),
    "report": Screen("Report", "file-text", "Monthly summary for the board."),
    "settings": Screen("Settings", "settings", "Appearance, notifications and region."),
}
NAV = (("Main", ("overview", "orders", "customers")), ("Analytics", ("report",)), ("System", ("settings",)))
