"""The Dashboard page: stats, a chart and the newest orders."""

from __future__ import annotations

from ardor import (
    AppShell,
    AreaChart,
    Avatar,
    BottomNav,
    Card,
    CardAction,
    Column,
    Grid,
    Header,
    Item,
    ItemGroup,
    MenuItem,
    NavItem,
    Page,
    Separator,
    Sidebar,
    SidebarInset,
    SidebarTrigger,
    Stat,
    Table,
    TableColumn,
    Text,
    ToggleGroup,
    format_money,
)

from ...components import demo, page
from ...registry import docs
from .state import DashboardState, Order, Period


def nav(d: DashboardState, pages: tuple[tuple[str, str], ...]):
    new = sum(o.status == "New" for o in d.orders)
    for name, icon in pages:
        badge = new if name == "Orders" else None
        yield NavItem(
            name, icon=icon, active=d.page == name, badge=badge, on_click=DashboardState.open, value=name, key=name
        )


def overview(d: DashboardState):
    period = dict(d.periods)[d.period]
    with Grid(cols=4, narrow=2, gap=3):
        for label, value, change in period.stats:
            yield Stat(label, value, delta=change, tone="success", size="sm", key=label)
    with Card(title="Revenue", description="Each day" if d.period == "week" else "Each week"):
        with CardAction():
            yield ToggleGroup(
                DashboardState.period, [("week", "Week"), ("month", "Month")], required=True, aria_label="Period"
            )
        yield AreaChart({"Revenue": period.sales}, labels=period.labels, aspect=2.6)
    with Column(gap=3):
        yield Text("Newest orders", weight="semibold")
        yield orders(d.orders[:4])


def orders(rows: tuple[Order, ...]):
    yield Table(
        rows,
        [
            TableColumn("customer", "Customer"),
            TableColumn("status", "Status", width=84, badge={"New": "info", "Packed": "warning", "Sent": "success"}),
            TableColumn("total", "Total", width=78, format="money"),
        ],
        actions=[MenuItem("Mark as sent", DashboardState.send, icon="truck")],
        row_height=48,
        fit=True,
    )


def people(rows: tuple[Order, ...]):
    with ItemGroup():
        for n, name in enumerate(sorted({o.customer for o in rows})):
            if n:
                yield Separator()
            spent = sum(o.total for o in rows if o.customer == name)
            yield Item(
                title=name, media=Avatar(name=name), actions=[Text(format_money(spent))], variant="flush", key=name
            )


def stock(rows: tuple[tuple[str, int, float], ...]):
    columns = [
        TableColumn("product", "Product"),
        TableColumn("count", "In stock", width=88),
        TableColumn("price", "Price", width=84, format="money"),
    ]
    yield Table(rows, columns, row_height=48, fit=True)


def dashboard(s):
    d = s.dashboard
    with AppShell():
        with Sidebar(
            title="Harbor Coffee",
            subtitle="Online store",
            icon="coffee",
            collapsed=d.collapsed,
            width=None if d.collapsed else 52,
        ):
            yield nav(d, d.pages)
        with SidebarInset():
            with Header():
                yield SidebarTrigger(DashboardState.collapsed)
                yield Separator(orientation="vertical", height=4)
                yield Text(d.page, weight="medium")
            with Page(pad=4):
                if d.page == "Overview":
                    yield overview(d)
                elif d.page == "Orders":
                    yield orders(d.orders)
                elif d.page == "Stock":
                    yield stock(d.stock)
                else:
                    yield people(d.orders)
        with BottomNav():
            yield nav(d, d.pages[:3])
            yield SidebarTrigger(DashboardState.collapsed, text="More", icon="menu")


@docs("templates", "Dashboard")
def dashboard_page(s):
    yield page(
        "Dashboard",
        "Numbers on top, one chart and the newest records. The sidebar gives way to a bar at the bottom on a phone.",
        demo(
            dashboard,
            "Store overview",
            "`BottomNav` takes the first pages and More opens the `Sidebar`; `Grid(cols=4, narrow=2)` folds the stats.",
            height=44,
            phone=True,
            parts=(Order, Period, DashboardState, nav, overview, orders, stock, people),
        ),
        also=("AppShell", "BottomNav", "Grid", "Stat", "AreaChart", "Table"),
    )
