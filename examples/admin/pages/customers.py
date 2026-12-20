"""Customers: search box and the list; the "New customer" dialog lives in `components`."""

from __future__ import annotations

from ardor import Badge, Button, Card, Empty, InputGroup, ItemGroup, Kbd, Separator

from ..components.person_item import person_item
from ..state import Admin


def customers_page(s: Admin):
    needle = s.query.value.strip().casefold()
    found = [c for c in s.customers if needle in c.name.casefold() or needle in c.email]
    yield InputGroup(
        s.query, icon="search", placeholder="Search by name or email...", end=Kbd("/"), key="customer-search"
    )
    if not found:
        yield Empty(icon="user-search", title="No customers found", description=f"Nothing for “{needle}”.")
        return
    with Card(title=f"{len(found)} customers", key="customer-list"), ItemGroup():
        for i, c in enumerate(found):
            if i:
                yield Separator(key=f"sep-{c.email}")
            yield person_item(
                c.name,
                c.email,
                actions=[
                    Badge(c.city, tone="outline"),
                    Button("View orders", size="sm", variant="outline", on_click=Admin.customer_orders, value=c.name),
                ],
                key=c.email,
            )
