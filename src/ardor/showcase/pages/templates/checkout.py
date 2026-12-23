"""The Checkout page: a wizard with its summary."""

from __future__ import annotations

from ardor import (
    Button,
    Card,
    Column,
    Empty,
    Header,
    Heading,
    Input,
    Number,
    Page,
    RadioGroup,
    Row,
    Separator,
    Spacer,
    Stepper,
    Text,
)

from ...components import demo, page
from ...registry import docs
from .state import CheckoutState, Product


def address(c: CheckoutState):
    yield Heading("Where should it go?", level=3)
    fields = (("name", "Full name", "name"), ("street", "Street and number", "street-address"),
              ("city", "City", "address-level2"), ("postcode", "Postcode", "postal-code"))  # fmt: skip
    for key, label, hint in fields:
        field = getattr(c, key)
        error = f"Enter the {label.lower()}" if c.tried and not field.value.strip() else None
        yield Input(field, label=label, autocomplete=hint, error=error, size="lg", key=key)


def delivery(c: CheckoutState):
    yield Heading("How fast?", level=3)
    options = [("standard", "Standard, free", "Three to five working days."),
               ("express", "Express, $15", "The next working day before noon.")]  # fmt: skip
    yield RadioGroup(CheckoutState.delivery, options, label="Delivery")


def payment(c: CheckoutState):
    yield Heading("How would you like to pay?", level=3)
    options = [("card", "Card ending in 4242", "Charged when the parcel leaves."),
               ("transfer", "Bank transfer", "The parcel leaves when the payment arrives.")]  # fmt: skip
    yield RadioGroup(CheckoutState.payment, options, label="Payment")
    yield Text(f"Delivery to {c.name.value}, {c.street.value}, {c.postcode.value} {c.city.value}.", muted=True)


def summary(c: CheckoutState):
    with Card(title="Your order"):
        for p in c.items:
            with Row(gap=3, align="center", key=p.name):
                with Column(gap=1, grow=True):
                    yield Text(p.name, weight="medium")
                    yield Text(p.detail, muted=True, size="sm")
                yield Number(
                    p.count,
                    min=1,
                    max=9,
                    on_change=CheckoutState.set_count,
                    value=p.name,
                    width=24,
                    aria_label=f"How many: {p.name}",
                )
                yield Text(f"${p.price * p.count}", css={"min-width": "2.5rem", "text-align": "right"})
        yield Separator()
        with Column(gap=2):
            yield Row(Text("Delivery", muted=True), Text(f"${c.shipping}" if c.shipping else "Free"), justify="between")
            yield Row(Text("Total", weight="medium"), Text(f"${c.total}", weight="semibold"), justify="between")


def checkout(s):
    c = s.checkout
    with Column(gap=0, grow=True):
        yield Header(title="Checkout")
        if c.step == 3:
            with Column(grow=True, justify="center"):
                yield Empty(
                    Button("Start again", variant="outline", height=11, on_click=CheckoutState.restart),
                    icon="check",
                    title="Order placed",
                    description=f"We will write to you when it leaves for {c.city.value}.",
                    css={"border": 0},
                )
            return
        with Page(pad=4, gap=6):
            yield Stepper(["Address", "Delivery", "Payment"], current=c.step)
            with Row(gap=6, wrap=True, align="start"):
                with Column(gap=4, css={"flex": "1 1 20rem"}):
                    yield (address, delivery, payment)[c.step](c)
                with Column(css={"flex": "1 1 18rem"}):
                    yield summary(c)
        with Row(pad=3, css={"border-top": "1px solid var(--border)"}):
            if c.step:
                yield Button("Back", variant="ghost", height=11, on_click=CheckoutState.back)
            yield Spacer()
            yield Button(
                f"Pay ${c.total}" if c.step == 2 else "Continue", height=11, on_click=CheckoutState.next, key="next"
            )


@docs("templates", "Checkout")
def checkout_page(s):
    yield page(
        "Checkout",
        "One question at a time, with the order in sight and the next action always at the bottom.",
        demo(
            checkout,
            "Three steps",
            "The form and the summary are two columns that wrap, so the summary goes below on a phone.",
            height=44,
            phone=True,
            parts=(Product, CheckoutState, address, delivery, payment, summary),
        ),
        also=("Stepper", "RadioGroup", "Number", "Card", "Page", "Header"),
    )
