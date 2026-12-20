"""Pinger: a server monitor with a sidebar, cards, chart, table, dialog and periodic check.

    uv run python examples/dashboard.py [--web]

Latencies are simulated (no network), so the example runs anywhere.
"""

import random
from dataclasses import replace

from ardor import (
    App,
    Badge,
    Button,
    Card,
    Column,
    CommandPalette,
    Dialog,
    Empty,
    Field,
    Grid,
    Header,
    Input,
    Menu,
    MenuItem,
    MenuSeparator,
    NavItem,
    Page,
    Row,
    Select,
    Separator,
    Sidebar,
    SidebarTrigger,
    Spacer,
    Sparkline,
    Stat,
    State,
    StatusBar,
    Switch,
    Table,
    TableColumn,
    Tabs,
    Text,
    ThemeToggle,
    background,
    confirm,
    every,
    set_theme,
    stop_every,
    toast,
)

HISTORY = 24  # points in each server's chart
SLOW_MS = 150


class Host(State):
    name: str = ""
    address: str = ""
    region: str = "sa"
    latency: tuple[float, ...] = ()
    up: bool = True

    @property
    def last(self) -> float | None:
        return self.latency[-1] if self.latency else None


def _fake_ping(hosts: tuple[Host, ...]) -> dict[str, float | None]:
    """Runs in a thread (background): the real ping would go here."""
    return {
        h.name: None if random.random() < 0.04 else random.gauss(60 if h.region == "sa" else 140, 25) for h in hosts
    }


def _seed() -> tuple[Host, ...]:
    names = [
        ("api", "10.0.0.10", "sa"),
        ("db", "10.0.0.11", "sa"),
        ("cdn-eu", "51.15.2.7", "eu"),
        ("mail", "10.0.0.25", "us"),
    ]
    return tuple(
        Host(n, a, r, tuple(max(5.0, random.gauss(60 if r == "sa" else 140, 20)) for _ in range(HISTORY)))
        for n, a, r in names
    )


def _with_sample(host: Host, value: float | None) -> Host:
    if value is None:
        return replace(host, up=False)
    return replace(host, up=True, latency=(*host.latency, max(1.0, value))[-HISTORY:])


class Pinger(State):
    hosts: tuple[Host, ...] = ()
    page: str = "overview"
    tab: str = "cards"
    adding: bool = False
    new_name: Field = Field()
    new_address: Field = Field()
    new_region: str = "sa"
    auto: bool = False
    dark: bool = False
    sort: tuple[str, bool] | None = None
    selected: str = ""
    collapsed: bool = False
    palette: bool = False

    def go(self, page: str) -> None:
        self.page = page

    def toggle_sidebar(self) -> None:
        self.collapsed = not self.collapsed

    def open_palette(self) -> None:
        self.palette = True

    def toggle_dark(self) -> None:
        self.set_dark(not self.dark)

    def open_add(self) -> None:
        self.adding = True

    def add(self) -> None:
        name, address = self.new_name.value.strip(), self.new_address.value.strip()
        if not name or not address:
            toast("Fill in the name and address", tone="warning")
            return
        if any(h.name == name for h in self.hosts):
            toast(f"A server named {name} already exists", tone="destructive")
            return
        self.hosts += (Host(name, address, self.new_region),)
        self.adding, self.new_name, self.new_address = False, Field(), Field()
        toast(f"{name} added", tone="success")

    def ask_remove(self, host: Host) -> None:
        confirm(f"Remove {host.name}?", Pinger.remove, value=host.name, destructive=True, yes="Remove")

    def remove(self, name: str) -> None:
        self.hosts = tuple(h for h in self.hosts if h.name != name)

    def check(self) -> None:
        background(_fake_ping, self.hosts, on_done=Pinger.got_results)

    def got_results(self, results: dict[str, float | None]) -> None:
        self.hosts = tuple(_with_sample(h, results.get(h.name, h.last)) for h in self.hosts)
        down = [h.name for h in self.hosts if not h.up]
        if down:
            toast(f"Down: {', '.join(down)}", tone="destructive")

    def set_auto(self, auto: bool) -> None:
        self.auto = auto
        if auto:
            every(3, Pinger.check)
        else:
            stop_every(Pinger.check)

    def set_dark(self, dark: bool) -> None:
        self.dark = dark
        set_theme("dark" if dark else "light")

    def pick(self, row: dict) -> None:
        self.selected = row["name"]


# ---------------------------------------------------------------- view


def host_card(host: Host):
    tone = "destructive" if not host.up else "warning" if (host.last or 0) > SLOW_MS else "success"
    status = "down" if not host.up else "slow" if tone == "warning" else "ok"
    with Card(title=host.name, description=f"{host.address} · {host.region}", key=host.name):
        with Row(justify="between"):
            yield Text(f"{host.last:.0f} ms" if host.last else "--", size="xl", weight="semibold")
            yield Badge(status, tone=tone)
        if host.latency:
            yield Sparkline(host.latency, label=f"Latency of {host.name}")
        with Row(justify="end"):
            yield Button(
                icon="trash-2", on_click=Pinger.ask_remove, value=host, variant="ghost", size="sm", tooltip="Remove"
            )


def overview(s: Pinger):
    up = [h for h in s.hosts if h.up]
    lat = [h.last for h in up if h.last]
    with Grid(cols=3, gap=4):
        yield Card(Stat("Servers", len(s.hosts)))
        yield Card(
            Stat("Up", f"{len(up)}/{len(s.hosts)}", tone="success" if len(up) == len(s.hosts) else "destructive")
        )
        yield Card(Stat("Average latency", f"{sum(lat) / len(lat):.0f} ms" if lat else "--"))
    yield Tabs(value=Pinger.tab, tabs=[("cards", "Cards"), ("table", "Table")])
    if not s.hosts:
        yield Empty(Button("Add server", icon="plus", on_click=Pinger.open_add), icon="server", title="No servers")
    elif s.tab == "cards":
        with Grid(min_cell=60, gap=4):
            for host in s.hosts:
                yield host_card(host)
    else:
        yield host_table(s)


def host_table(s: Pinger):
    rows = [
        {
            "name": h.name,
            "address": h.address,
            "region": h.region,
            "latency": round(h.last or 0),
            "up": "yes" if h.up else "no",
        }
        for h in s.hosts
    ]
    if s.sort:
        col, desc = s.sort
        rows.sort(key=lambda r: r[col], reverse=desc)
    yield Table(
        tuple(rows),
        columns=[
            TableColumn("name", "Name", sortable=True),
            TableColumn("address", "Address"),
            TableColumn("region", "Region", width="90px", sortable=True),
            TableColumn("latency", "ms", width="80px", align="right", sortable=True),
            TableColumn("up", "Up", width="80px"),
        ],
        sort=Pinger.sort,
        on_pick=Pinger.pick,
    )
    if s.selected:
        yield Text(f"Selected: {s.selected}", muted=True, size="sm")


def settings(s: Pinger):
    with Card(title="Preferences"):
        yield Switch(s.auto, "Check every 3 seconds", on_change=Pinger.set_auto)


def add_dialog(s: Pinger):
    with Dialog(open=Pinger.adding, title="New server", description="A short name and an IP address or host."):
        yield Input(s.new_name, label="Name", placeholder="api", key="new-name")
        yield Input(s.new_address, label="Address", placeholder="10.0.0.10", on_submit=Pinger.add)
        yield Select(Pinger.new_region, [("sa", "South America"), ("us", "USA"), ("eu", "Europe")], label="Region")
        with Row(justify="end"):
            yield Button("Add", icon="plus", on_click=Pinger.add, variant="primary")


def palette(s: Pinger):
    yield CommandPalette(
        open=Pinger.palette,
        placeholder="Search commands...",
        items=[
            MenuItem("Overview", Pinger.go, value="overview", icon="layout-dashboard"),
            MenuItem("Settings", Pinger.go, value="settings", icon="settings"),
            MenuSeparator(),
            MenuItem("New server", Pinger.open_add, icon="plus", shortcut="Ctrl+N"),
            MenuItem("Check now", Pinger.check, icon="refresh-cw", shortcut="Ctrl+R"),
            MenuItem("Light theme" if s.dark else "Dark theme", Pinger.toggle_dark, icon="sun-moon", shortcut="Ctrl+D"),
            MenuItem("Collapse sidebar", Pinger.toggle_sidebar, icon="panel-left", shortcut="Ctrl+B"),
        ],
    )


def view(s: Pinger):
    with Column(gap=0, grow=True):
        with Row(gap=0, grow=True, align="stretch"):
            with Sidebar(title="Pinger", collapsed=s.collapsed):
                yield NavItem(
                    "Overview",
                    icon="layout-dashboard",
                    active=s.page == "overview",
                    on_click=Pinger.go,
                    value="overview",
                )
                yield Spacer()
                yield NavItem(
                    "Settings", icon="settings", active=s.page == "settings", on_click=Pinger.go, value="settings"
                )
            with Page():
                with Header():
                    yield SidebarTrigger(Pinger.collapsed)
                    yield Separator(orientation="vertical", height=4)
                    yield Text("Overview" if s.page == "overview" else "Settings", weight="semibold")
                    yield Spacer()
                    yield Button(
                        icon="search", on_click=Pinger.open_palette, variant="ghost", tooltip="Commands (Ctrl+K)"
                    )
                    yield ThemeToggle(Pinger.dark)
                    yield Button(icon="refresh-cw", on_click=Pinger.check, variant="outline", tooltip="Check now")
                    yield Button(icon="plus", on_click=Pinger.open_add, variant="primary", tooltip="New server")
                if s.page == "overview":
                    yield overview(s)
                else:
                    yield settings(s)
        with StatusBar():
            yield Text(f"{len(s.hosts)} servers", size="xs", muted=True)
            yield Text("auto check on" if s.auto else "manual check", size="xs", muted=True)
    yield add_dialog(s)
    yield palette(s)


MENU = [
    Menu(
        "File",
        [
            MenuItem("New server", Pinger.open_add, shortcut="ctrl+n"),
            MenuItem("Check now", Pinger.check, shortcut="ctrl+r"),
            MenuSeparator(),
            MenuItem("Settings", Pinger.go, value="settings"),
        ],
    )
]

if __name__ == "__main__":
    App(
        Pinger(hosts=_seed()),
        view,
        title="Pinger",
        theme="light",
        menu=MENU,
        keys={"ctrl+b": Pinger.toggle_sidebar, "ctrl+d": Pinger.toggle_dark},
    ).run()
