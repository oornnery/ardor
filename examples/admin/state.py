"""The app state: every field the screens read and every handler they call."""

from __future__ import annotations

from dataclasses import field, replace

from ardor import Field, Look, State, TableState, confirm, copy, navigate, quit_app, set_theme, toast

from .data import CITIES, EMAIL, FIRST_ORDER, Customer, Order, make_customers, make_orders


class Admin(State):
    collapsed: bool = False
    palette: bool = False
    dark: bool = False
    orders: tuple[Order, ...] = field(default_factory=make_orders)
    table: TableState = TableState()
    period: str = "30d"
    detail: int = 0  # number of the order open in the side panel; 0 = closed
    customers: tuple[Customer, ...] = field(default_factory=make_customers)
    query: Field = Field()
    adding: bool = False
    new_name: Field = Field()
    new_email: Field = Field()
    new_city: str = CITIES[0]
    name_error: str = ""
    email_error: str = ""
    look: Look = Look(mode="light")
    notify_orders: bool = True
    notify_stock: bool = False
    weekly_report: bool = True
    language: str = "en"
    timezone: str = "America/New_York"

    def toggle_sidebar(self) -> None:
        self.collapsed = not self.collapsed

    def toggle_dark(self) -> None:
        self.set_dark(not self.dark)

    def set_dark(self, dark: bool) -> None:
        self.dark = dark
        set_theme("dark" if dark else "light")

    def ask_quit(self) -> None:
        confirm("The panel closes and you have to sign in again.", Admin.quit, title="Quit?", yes="Quit")

    def quit(self) -> None:
        quit_app()

    # orders

    def show_order(self, row: Order) -> None:
        self.detail = row.number

    def set_detail_open(self, opened: bool) -> None:
        if not opened:
            self.detail = 0

    def copy_number(self, row: Order) -> None:
        copy(str(row.number))
        toast(f"Order #{row.number} copied")

    def ask_cancel(self, row: Order) -> None:
        if row.status == "Cancelled":
            toast(f"Order #{row.number} is already cancelled", tone="warning")
            return
        confirm(
            f"Order #{row.number} from {row.customer} will be set to Cancelled.",
            Admin.cancel,
            value=row.number,
            title="Cancel order?",
            yes="Cancel order",
            no="Back",
            destructive=True,
        )

    def cancel(self, number: int) -> None:
        i = number - FIRST_ORDER
        self.orders = (*self.orders[:i], replace(self.orders[i], status="Cancelled"), *self.orders[i + 1 :])
        toast(f"Order #{number} cancelled", tone="success")

    # customers

    def open_new(self) -> None:
        self.adding = True
        navigate("customers")

    def set_adding(self, opened: bool) -> None:
        self.adding = opened
        if not opened:
            self.name_error = self.email_error = ""

    def customer_orders(self, name: str) -> None:
        self.table = replace(self.table, query=name, page=1)
        navigate("orders")

    def save_customer(self) -> None:
        name, email = self.new_name.value.strip(), self.new_email.value.strip().lower()
        self.name_error = "" if len(name.split()) >= 2 else "Enter a first and last name."
        self.email_error = "" if EMAIL.match(email) else "Enter a valid email, like name@example.com."
        if not self.email_error and any(c.email == email for c in self.customers):
            self.email_error = "A customer with this email already exists."
        if self.name_error or self.email_error:
            return
        self.customers = (Customer(name, email, self.new_city), *self.customers)
        self.adding, self.query = False, Field()
        self.new_name, self.new_email = Field(), Field()
        toast(f"{name} was added", tone="success")

    # settings

    def save_settings(self) -> None:
        toast("Settings saved", tone="success", description="They apply from now on.")
