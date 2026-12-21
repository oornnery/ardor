"""The "New customer" dialog: opened from the customers page, the palette and Ctrl+N."""

from __future__ import annotations

from ardor import Button, Dialog, Form, Input, Row, Select

from ..data import CITIES
from ..state import Admin


def customer_dialog(s: Admin):
    with (
        Dialog(
            open=s.adding,
            on_change=Admin.set_adding,
            title="New customer",
            description="The customer shows up in the list right away.",
            key="customer-dialog",
        ),
        Form(on_submit=Admin.save_customer, key="customer-form"),
    ):
        yield Input(
            s.new_name, label="Full name", placeholder="Maria Souza", error=s.name_error or None, key="new-name"
        )
        yield Input(
            s.new_email,
            label="Email",
            placeholder="maria@example.com",
            type="email",
            error=s.email_error or None,
            key="new-email",
        )
        yield Select(Admin.new_city, [(c, c) for c in CITIES], label="City")
        with Row(justify="end", gap=2):
            yield Button("Cancel", variant="outline", on_click=Admin.set_adding, value=False)
            yield Button("Add customer", icon="user-plus", submit=True, key="save-customer")
