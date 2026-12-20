"""Settings: appearance, notifications and region."""

from __future__ import annotations

from ardor import Appearance, Button, Card, Column, Grid, Row, Select, Switch

from ..state import Admin


def settings_page(s: Admin):
    with Grid(cols=2, gap=4):
        with Card(title="Appearance", description="Applies right away.", key="look"):
            yield Appearance(Admin.look, heading=False)
        with Column(gap=4):
            with Card(title="Notifications", description="What reaches you.", key="notify"):
                yield Switch(Admin.notify_orders, "New orders", description="An alert for every paid order.")
                yield Switch(Admin.notify_stock, "Low stock", description="When a product drops below 5.")
                yield Switch(Admin.weekly_report, "Weekly summary", description="Every Monday, by email.")
            with Card(title="Region", key="region"):
                yield Select(Admin.language, [("en", "English"), ("es", "Spanish")], label="Language")
                yield Select(
                    Admin.timezone,
                    [("America/New_York", "New York (UTC−5)"), ("Europe/London", "London (UTC+0)")],
                    label="Time zone",
                )
            with Row(justify="end"):
                yield Button("Save changes", icon="save", on_click=Admin.save_settings, key="save-settings")
