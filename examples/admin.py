"""Aurora: a store admin panel, in the style of the shadcn/ui dashboard blocks.

    uv run python examples/admin.py [--web]
    ADMIN_PAGE=orders uv run python examples/admin.py --screenshot admin.png --size 1280x800

Five pages in `App(pages=...)` with the frame in `shell`: overview, orders, customers, report and
settings. Only lib components, no Html or JS. The data is fixed (seeded) and in dollars, so it runs
anywhere.

Environment variables (for screenshots): ADMIN_PAGE (overview, orders, customers, report, settings),
ADMIN_THEME (light, dark) and ADMIN_OPEN (order, customer) opens the side panel or the dialog.
"""

from __future__ import annotations

import os
import random
import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from functools import cache
from typing import Literal, cast

from ardor import (
    App,
    Appearance,
    AreaChart,
    Avatar,
    Badge,
    BarChart,
    Breadcrumb,
    Button,
    Card,
    CardAction,
    Code,
    Column,
    CommandPalette,
    DataTable,
    Dialog,
    Empty,
    Field,
    Form,
    Grid,
    Header,
    Input,
    InputGroup,
    Item,
    ItemGroup,
    Kbd,
    Look,
    Markdown,
    MenuItem,
    MenuLabel,
    MenuSeparator,
    NavItem,
    Outlet,
    Page,
    PageHeader,
    PieChart,
    Row,
    SearchButton,
    Select,
    Separator,
    Sheet,
    Sidebar,
    SidebarFooter,
    SidebarGroup,
    SidebarTrigger,
    Spacer,
    Stat,
    State,
    StatusBar,
    Switch,
    TableColumn,
    TableState,
    Text,
    ThemeToggle,
    ToggleGroup,
    confirm,
    copy,
    current_page,
    navigate,
    quit_app,
    set_theme,
    toast,
)
from ardor.components.content import Tone

TODAY = date(2026, 12, 19)
SEED = 20261219
ORDER_COUNT = 2000
FIRST_ORDER = 1000
PERIODS = {"7d": 7, "30d": 30, "90d": 90}
STATUS: dict[str, Tone] = {
    "Paid": "success",
    "Pending": "warning",
    "Cancelled": "destructive",
    "Refunded": "secondary",
}
STATUS_WEIGHTS = (66, 18, 9, 7)
METHODS = ("Card", "Transfer", "PayPal")
CHANNELS = ("Online store", "App")
CATEGORIES = ("Fashion", "Home", "Electronics", "Beauty", "Sports")
FIRST_NAMES = ("Ana", "Ben", "Carla", "Dan", "Elena", "Frank", "Grace", "Henry", "Isabel", "John")
LAST_NAMES = ("Adams", "Baker", "Clark", "Davis", "Evans", "Foster", "Green", "Hall", "King", "Moore")
CITIES = ("New York", "Los Angeles", "Chicago", "Austin", "Seattle", "Boston", "Denver")
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
USER = ("Marina Costa", "Administrator")


@dataclass(frozen=True, slots=True)
class Customer:
    name: str
    email: str
    city: str


@dataclass(frozen=True, slots=True)
class Order:
    number: int
    customer: str
    status: str
    method: str
    channel: str
    category: str
    total: float
    day: date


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


def money(value: float, cents: bool = True) -> str:
    return f"${value:,.2f}" if cents else f"${value:,.0f}"


def percent(value: float, signed: bool = True) -> str:
    return f"{value:+.1f}%" if signed else f"{value:.1f}%"


def _ascii(text: str) -> str:
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()


@cache
def make_customers(count: int = 18) -> tuple[Customer, ...]:
    rng = random.Random(SEED)
    names: set[str] = set()
    while len(names) < count:
        names.add(f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}")
    return tuple(
        Customer(name, f"{_ascii(name).replace(' ', '.')}@example.com", rng.choice(CITIES)) for name in sorted(names)
    )


@cache
def make_orders() -> tuple[Order, ...]:
    rng = random.Random(SEED + 1)
    names = [c.name for c in make_customers()]
    days = sorted(int(90 * (1 - rng.random() ** 1.3)) for _ in range(ORDER_COUNT))  # more orders on recent days
    return tuple(
        Order(
            FIRST_ORDER + n,
            rng.choice(names),
            rng.choices(tuple(STATUS), STATUS_WEIGHTS)[0],
            rng.choice(METHODS),
            rng.choice(CHANNELS),
            rng.choice(CATEGORIES),
            round(rng.lognormvariate(5.0, 0.7), 2),
            TODAY - timedelta(days=89 - day),
        )
        for n, day in enumerate(days)
    )


# ---------------------------------------------------------------- numbers derived from the orders


def window(orders: Iterable[Order], days: int, offset: int = 0) -> list[Order]:
    """Orders from the `days` days ending `offset` days before today."""
    end = TODAY - timedelta(days=offset)
    return [o for o in orders if end - timedelta(days=days) < o.day <= end]


def paid(orders: Iterable[Order]) -> list[Order]:
    return [o for o in orders if o.status == "Paid"]


def metrics(orders: tuple[Order, ...]) -> list[tuple[str, str, float, bool, str]]:
    """(label, value, change %, up is good, hint) for the last 30 days against the 30 before."""
    now, before = window(orders, 30), window(orders, 30, 30)

    def revenue(rows: list[Order]) -> float:
        return sum(o.total for o in paid(rows))

    def ticket(rows: list[Order]) -> float:
        return revenue(rows) / max(1, len(paid(rows)))

    def cancelled(rows: list[Order]) -> float:
        return 100 * sum(o.status == "Cancelled" for o in rows) / max(1, len(rows))

    def change(a: float, b: float) -> float:
        return 100 * (a - b) / b if b else 0.0

    return [
        (
            "Revenue",
            money(revenue(now), cents=False),
            change(revenue(now), revenue(before)),
            True,
            "in the last 30 days",
        ),
        ("Orders", f"{len(now):,}", change(len(now), len(before)), True, "last 30 days"),
        ("Average order", money(ticket(now)), change(ticket(now), ticket(before)), True, "per paid order"),
        (
            "Cancellations",
            percent(cancelled(now), False),
            cancelled(now) - cancelled(before),
            False,
            "points vs. the 30 days before",
        ),
    ]


def revenue_series(orders: tuple[Order, ...], period: str) -> tuple[dict[str, list[int]], list[str]]:
    """Paid revenue per channel: one point per day (7d, 30d) or per week (90d)."""
    days = PERIODS[period]
    step = 1 if days <= 30 else 7
    count = -(-days // step)
    sums = {channel: [0.0] * count for channel in CHANNELS}
    for o in paid(window(orders, days)):
        sums[o.channel][count - 1 - (TODAY - o.day).days // step] += o.total
    labels = [(TODAY - timedelta(days=step * (count - 1 - i))).strftime("%d/%m") for i in range(count)]
    return {channel: [round(v) for v in values] for channel, values in sums.items()}, labels


def share(orders: tuple[Order, ...], attr: str, names: tuple[str, ...]) -> list[tuple[str, float]]:
    totals = dict.fromkeys(names, 0.0)
    for o in paid(orders):
        totals[getattr(o, attr)] += o.total
    return [(name, round(total)) for name, total in totals.items()]


# ---------------------------------------------------------------- state


class Admin(State):
    collapsed: bool = os.environ.get("ADMIN_COLLAPSED") == "1"
    palette: bool = False
    dark: bool = os.environ.get("ADMIN_THEME") == "dark"
    orders: tuple[Order, ...] = field(default_factory=make_orders)
    table: TableState = TableState()
    period: str = "30d"
    detail: int = (
        FIRST_ORDER + ORDER_COUNT - 1 if os.environ.get("ADMIN_OPEN") == "order" else 0
    )  # number of the order open in the side panel; 0 = closed
    customers: tuple[Customer, ...] = field(default_factory=make_customers)
    query: Field = Field()
    adding: bool = os.environ.get("ADMIN_OPEN") == "customer"
    new_name: Field = Field()
    new_email: Field = Field()
    new_city: str = CITIES[0]
    name_error: str = ""
    email_error: str = ""
    look: Look = Look(mode=cast("Literal['light', 'dark']", os.environ.get("ADMIN_THEME", "light")))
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


# ---------------------------------------------------------------- overview


def metric_card(label: str, value: str, change: float, good_when_up: bool, hint: str):
    tone: Tone = "success" if (change >= 0) == good_when_up else "destructive"
    with Card(key=f"metric-{label}"):
        with Row(justify="between", align="center"):
            yield Text(label, muted=True, size="sm")
            yield Badge(percent(change), tone="outline", dot=tone)
        yield Stat("", value, delta=hint)


def revenue_card(s: Admin):
    series, labels = revenue_series(s.orders, s.period)
    with Card(title="Revenue by channel", description="Paid orders, in dollars", key="revenue"):
        yield CardAction(
            ToggleGroup(Admin.period, [("7d", "7 days"), ("30d", "30 days"), ("90d", "90 days")], key="period")
        )
        yield AreaChart(
            series, labels, stacked=True, legend=True, aspect=2.5, label="Revenue by channel", key="revenue-chart"
        )


def breakdown_row(s: Admin):
    with Grid(cols=2, gap=4):
        with Card(title="Revenue by category", description="Paid orders, in dollars", key="categories"):
            yield BarChart(share(s.orders, "category", CATEGORIES), label="Revenue by category")
        with Card(title="Payment method", description="Share of revenue", key="methods"):
            data = share(s.orders, "method", METHODS)
            center = (f"{sum(v for _, v in data) / 1000:,.0f}k", "$ paid")
            yield PieChart(data, donut=True, center=center, legend=True, label="Revenue by payment method")


def activity_card(s: Admin):
    with Card(title="Recent activity", description="The latest orders that came in", key="activity"), ItemGroup():
        for order in reversed(s.orders[-5:]):
            yield Item(
                title=order.customer,
                description=f"#{order.number} · {order.status}",
                media=Avatar(name=order.customer),
                size="sm",
                actions=[Text(money(order.total), size="sm", weight="medium")],
                on_click=Admin.show_order,
                value=order,
                key=f"activity-{order.number}",
            )


def overview(s: Admin):
    with Grid(cols=4, gap=4):
        for card in metrics(s.orders):
            yield metric_card(*card)
    with Grid(cols="2fr 1fr", gap=4):
        yield revenue_card(s)
        yield activity_card(s)
    yield breakdown_row(s)


# ---------------------------------------------------------------- orders


COLUMNS = (
    TableColumn("number", "Order", width="6rem", sortable=True, format=lambda n: f"#{n}"),
    TableColumn("customer", "Customer", sortable=True, searchable=True),
    TableColumn("status", "Status", width="9rem", sortable=True, badge=STATUS),
    TableColumn("method", "Payment", width="8rem", sortable=True),
    TableColumn("total", "Total", width="9rem", sortable=True, format="money"),
    TableColumn("day", "Date", width="8rem", sortable=True, format="date"),
)
ORDER_ACTIONS = (
    MenuItem("View details", Admin.show_order, icon="eye"),
    MenuItem("Copy number", Admin.copy_number, icon="copy"),
    MenuSeparator(),
    MenuItem("Cancel order", Admin.ask_cancel, icon="ban", destructive=True),
)


def orders_page(s: Admin):
    yield DataTable(
        s.orders,
        COLUMNS,
        state=Admin.table,
        page_size=8,
        actions=ORDER_ACTIONS,
        on_pick=Admin.show_order,
        placeholder="Filter by customer...",
        key="orders",
    )


def order_sheet(s: Admin):
    order = s.orders[s.detail - FIRST_ORDER] if s.detail else None
    with Sheet(
        open=order is not None,
        on_change=Admin.set_detail_open,
        title=f"Order #{order.number}" if order else "Order",
        description=order.customer if order else None,
        key="order-sheet",
    ):
        if order is None:
            return
        yield Badge(order.status, tone=STATUS[order.status], dot=True)
        for label, value in (
            ("Total", money(order.total)),
            ("Payment", order.method),
            ("Category", order.category),
            ("Channel", order.channel),
            ("Date", order.day.strftime("%m/%d/%Y")),
        ):
            with Row(justify="between", key=f"detail-{label}"):
                yield Text(label, muted=True, size="sm")
                yield Text(value, size="sm", weight="medium")
        yield Separator()
        with Row(justify="end", gap=2):
            yield Button("Copy number", icon="copy", variant="outline", on_click=Admin.copy_number, value=order)
            yield Button(
                "Cancel order",
                icon="ban",
                variant="destructive",
                on_click=Admin.ask_cancel,
                value=order,
                disabled=order.status == "Cancelled",
            )


# ---------------------------------------------------------------- customers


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
            yield Item(
                title=c.name,
                description=c.email,
                media=Avatar(name=c.name),
                actions=[
                    Badge(c.city, tone="outline"),
                    Button("View orders", size="sm", variant="outline", on_click=Admin.customer_orders, value=c.name),
                ],
                key=c.email,
            )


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


# ---------------------------------------------------------------- report

FLOW = """
```mermaid
graph LR
  A[Pending] --> B[Paid]
  A --> C[Cancelled]
  B --> D[Refunded]
  B --> C
```
"""
REPORT = """## December report

Revenue in the last 30 days was **{revenue}**, from {count} orders. The average order was {ticket}.

- {card} of revenue came from cards
- {cancelled} orders were cancelled
- the best-selling category was **{best}**

### Life of an order

Every order starts as Pending and only counts as revenue once it is Paid.
{flow}"""


def report_text(s: Admin) -> str:
    rows = window(s.orders, 30)
    done = paid(rows)
    revenue = sum(o.total for o in done)
    card = sum(o.total for o in done if o.method == "Card")
    best = max(share(tuple(done), "category", CATEGORIES), key=lambda pair: pair[1])[0]
    return REPORT.format(
        revenue=money(revenue),
        count=len(rows),
        ticket=money(revenue / max(1, len(done))),
        card=percent(100 * card / max(1, revenue), False),
        cancelled=sum(o.status == "Cancelled" for o in rows),
        best=best,
        flow=FLOW,
    )


def report_page(s: Admin):
    with Grid(cols="3fr 2fr", gap=4):
        with Card(key="report"):
            yield Markdown(report_text(s))
        with Card(title="Summary as JSON", description="The same as the report, for another tool to read.", key="data"):
            now = metrics(s.orders)
            body = ",\n".join(f'  "{label.lower()}": "{value}"' for label, value, *_ in now)
            yield Code("{\n" + body + "\n}", lang="json")


# ---------------------------------------------------------------- settings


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


# ---------------------------------------------------------------- frame


def sidebar(s: Admin):
    with Sidebar(
        title="Aurora",
        subtitle="Store admin",
        icon="store",
        collapsed=s.collapsed,
    ):
        for group, pages in NAV:
            with SidebarGroup(group, key=group):
                for page in pages:
                    yield NavItem(SCREENS[page].title, icon=SCREENS[page].icon, to=page)
        with SidebarFooter():
            yield Item(
                title=USER[0],
                description=USER[1],
                media=Avatar(name=USER[0]),
                size="sm",
                actions=[Button(icon="log-out", variant="ghost", size="sm", tooltip="Quit", on_click=Admin.ask_quit)],
            )


def palette(s: Admin):
    yield CommandPalette(
        open=Admin.palette,
        placeholder="Search pages and actions...",
        items=[
            MenuLabel("Go to"),
            *(MenuItem(v.title, to=k, icon=v.icon) for k, v in SCREENS.items()),
            MenuLabel("Actions"),
            MenuItem("New customer", Admin.open_new, icon="user-plus", shortcut="Ctrl+N"),
            MenuItem("Light theme" if s.dark else "Dark theme", Admin.toggle_dark, icon="sun-moon", shortcut="Ctrl+D"),
            MenuItem("Collapse the sidebar", Admin.toggle_sidebar, icon="panel-left", shortcut="Ctrl+B"),
            MenuItem("Quit", Admin.ask_quit, icon="log-out", destructive=True),
        ],
    )


def shell(s: Admin):
    page = current_page()
    screen = SCREENS[page]
    with Column(gap=0, grow=True):
        with Row(gap=0, grow=True, align="stretch"):
            yield sidebar(s)
            with Page(gap=5):
                with Header():
                    yield SidebarTrigger(Admin.collapsed)
                    yield Separator(orientation="vertical", height=4)
                    yield Breadcrumb([("Aurora", "overview"), (screen.title, page)], to=True)
                    yield Spacer()
                    yield SearchButton("Search...")
                    yield ThemeToggle(Admin.dark)
                with PageHeader(screen.title, description=screen.description, key=f"head-{page}"):
                    if page == "customers":
                        yield Button("New customer", icon="user-plus", variant="primary", on_click=Admin.open_new)
                yield Outlet()
        with StatusBar():
            yield Text(f"{len(s.orders):,} orders", size="xs", muted=True)
            yield Spacer()
            yield Badge("Store online", tone="outline", dot="success")
    yield order_sheet(s)
    yield customer_dialog(s)
    yield palette(s)


PAGES = {
    "overview": overview,
    "orders": orders_page,
    "customers": customers_page,
    "report": report_page,
    "settings": settings_page,
}


if __name__ == "__main__":
    App(
        Admin(),
        pages=PAGES,
        layout=shell,
        start=os.environ.get("ADMIN_PAGE"),
        title="Aurora",
        theme="dark" if os.environ.get("ADMIN_THEME") == "dark" else "light",
        keys={"ctrl+b": Admin.toggle_sidebar, "ctrl+n": Admin.open_new, "ctrl+d": Admin.toggle_dark},
    ).run()
