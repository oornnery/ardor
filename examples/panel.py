"""Dense panel in compact mode: cards with icon, count and action, mini stats, status pills,
page header with a back link, fields with an ⓘ hint and settings rows.

    uv run python examples/panel.py          # native window
    uv run python examples/panel.py --web    # browser
"""

from __future__ import annotations

from dataclasses import dataclass

from ardor import (
    App,
    Appearance,
    Badge,
    Button,
    Card,
    CardAction,
    Column,
    CommandPalette,
    Dialog,
    Fab,
    Grid,
    Header,
    Input,
    Look,
    MenuItem,
    MenuLabel,
    NavItem,
    Page,
    PageHeader,
    Popover,
    Row,
    SearchButton,
    Select,
    Separator,
    Shortcuts,
    Sidebar,
    SidebarFooter,
    SidebarGroup,
    SidebarTrigger,
    SortableList,
    Spacer,
    Stat,
    State,
    StatusBar,
    Switch,
    Text,
    ToggleGroup,
    confirm,
    quit_app,
    toast,
)
from ardor.components.content import Tone


@dataclass(frozen=True)
class Server:
    name: str
    host: str
    status: str


SERVERS = (
    Server("api-01", "10.0.0.11:8080", "online"),
    Server("api-02", "10.0.0.12:8080", "online"),
    Server("worker-01", "10.0.0.21:9000", "slow"),
    Server("db-01", "10.0.0.31:5432", "online"),
    Server("cache-01", "10.0.0.41:6379", "down"),
)
STATUS_TONE: dict[str, Tone] = {"online": "success", "slow": "warning", "down": "destructive"}


class Panel(State):
    page: str = "home"
    collapsed: bool = False
    name: str = "api-01"
    description: str = "Public gateway"
    host: str = "10.0.0.11"
    port: str = "8080"
    kind: str = "http"
    enabled: bool = True
    alerts: bool = False
    protocols: tuple[str, ...] = ("h2", "h1")
    region: str = "sp"
    look: Look = Look(mode="dark")
    palette: bool = False
    shortcuts: bool = False

    def go(self, page: str) -> None:
        self.page = page

    def toggle_sidebar(self) -> None:
        self.collapsed = not self.collapsed

    def show_shortcuts(self) -> None:
        self.shortcuts = True

    def ask_quit(self) -> None:
        confirm(
            "Checks stop until you open it again.",
            Panel.quit,
            title="Quit Panel?",
            yes="Quit",
            destructive=True,
        )

    def quit(self) -> None:
        quit_app()

    def test(self) -> None:
        toast(f"{self.name} responded in 42 ms", tone="success")


def home(s: Panel):
    online = sum(srv.status == "online" for srv in SERVERS)
    with Grid(cols="2fr 1fr", gap=4):
        with Card(title="Today", icon="activity"), Grid(cols=4, gap=2):
            yield Stat("Requests", "18,204", size="sm")
            yield Stat("OK responses", "18,170", size="sm")
            yield Stat("Errors", 34, size="sm", dot="destructive")
            yield Stat("Latency", "42 ms", size="sm", dot="success")
        with Card(title="Alerts", icon="triangle-alert"):
            yield CardAction(Button("Logs", icon_right="chevron-right", variant="ghost", size="sm"))
            yield Text("All clear.", size="sm", muted=True)
    with Card(title="Servers", icon="server", meta=f"{online} of {len(SERVERS)} online"):
        yield CardAction(Button(icon="plus", variant="ghost", size="sm", tooltip="New server"))
        with Column(gap=3):
            for srv in SERVERS:
                with Row(gap=3, align="center", key=srv.name):
                    with Column(gap=0, grow=True):
                        yield Text(srv.name, size="sm", weight="medium")
                        yield Text(srv.host, size="xs", muted=True, mono=True)
                    yield Badge(srv.status, tone="outline", dot=STATUS_TONE[srv.status])
                    yield Button("Edit", variant="outline", size="sm", on_click=Panel.go, value="server")


def server(s: Panel):
    yield PageHeader(
        s.name,
        Button("Test", variant="outline", size="sm", on_click=Panel.test),
        description=f"HTTP · {s.host}:{s.port}",
        back="Servers",
        on_back=Panel.go,
        value="home",
    )
    with Card(title="General", description="How the server is listed and whether it is in rotation."):
        with Grid(cols=2, gap=4):
            yield Input(Panel.name, label="Name", description="Shown in the list and in alerts.")
            yield Input(Panel.description, label="Description", info="Free text, only for you.")
        yield ToggleGroup(
            Panel.kind,
            [("http", "HTTP"), ("tcp", "TCP"), ("ping", "Ping")],
            label="Check",
            info="HTTP expects a 2xx; TCP only opens the connection; Ping uses ICMP.",
        )
        yield Switch(
            Panel.enabled,
            "Enabled",
            description="When off, it stays saved but leaves the rotation and gets no traffic.",
        )
    with Card(title="Network", description="Where the checks go."):
        with Grid(cols="1fr 6rem", gap=4):
            yield Input(Panel.host, label="Address", info="IP or name; DNS is resolved on every check.")
            yield Input(Panel.port, label="Port")
        yield Switch(Panel.alerts, "Alert when down", description="System notification and the failure webhook.")
    with Card(title="Protocol", description="How the checks talk to the server."):
        yield SortableList(
            Panel.protocols,
            [("h2", "HTTP/2"), ("h1", "HTTP/1.1"), ("h3", "HTTP/3"), ("ws", "WebSocket")],
            label="Protocols",
            info="The first one the server accepts is used.",
            description="Drag to change the order.",
        )
        yield Select(
            Panel.region,
            [
                ("sp", "São Paulo", "dot:success"),
                ("rj", "Rio de Janeiro", "dot:success"),
                ("poa", "Porto Alegre", "dot:warning"),
            ],
            label="Region",
        )


def view(s: Panel):
    online = sum(srv.status == "online" for srv in SERVERS)
    with Column(gap=0, grow=True):
        with Row(gap=0, grow=True, align="stretch"):
            with Sidebar(
                title="Panel",
                subtitle="v0.1.0",
                icon="activity",
                collapsed=s.collapsed,
            ):
                with SidebarGroup("Platform"):
                    yield NavItem("Home", icon="house", active=s.page == "home", on_click=Panel.go, value="home")
                    yield NavItem("Server", icon="server", active=s.page == "server", on_click=Panel.go, value="server")
                with SidebarFooter():
                    yield NavItem("Shortcuts", icon="keyboard", on_click=Panel.show_shortcuts)
                    with Card(pad=3):
                        yield Badge(f"{online} of {len(SERVERS)} online", tone="outline", dot="success")
                        yield Text("last check just now", size="xs", muted=True)
            with Page(gap=4):
                with Header():
                    yield SidebarTrigger(Panel.collapsed)
                    yield Separator(orientation="vertical", height=4)
                    yield Text("Home" if s.page == "home" else "Server", weight="semibold")
                    yield Spacer()
                    yield Badge("Maintenance in 2", tone="warning", dot=True)
                    yield Badge("Backup on", tone="outline", dot="success")
                    yield SearchButton("Search or run...")
                    yield Popover(Appearance(Panel.look), trigger_icon="moon")
                yield home(s) if s.page == "home" else server(s)
        with StatusBar():
            yield Text(f"{len(SERVERS)} servers", size="xs", muted=True)
            yield Spacer()
            yield Text("checks every 30 s", size="xs", muted=True)
    yield Fab("plus", "New server", on_click=Panel.test)
    yield CommandPalette(
        open=Panel.palette,
        placeholder="Page or command...",
        items=[
            MenuLabel("Go to"),
            MenuItem("Home", Panel.go, value="home", icon="house"),
            MenuItem("Server", Panel.go, value="server", icon="server"),
            MenuLabel("Actions"),
            MenuItem("Test server", Panel.test, icon="zap"),
            MenuItem("Shortcuts", Panel.show_shortcuts, icon="keyboard", shortcut="Ctrl+/"),
            MenuItem("Quit", Panel.ask_quit, icon="power", destructive=True),
        ],
    )
    yield Dialog(
        Shortcuts(
            {
                "General": [
                    ("ctrl+k", "Search and run commands"),
                    ("ctrl+b", "Collapse the sidebar"),
                    ("ctrl+/", "This list"),
                ],
                "Server": [("ctrl+t", "Test"), ("esc", "Close panel or menu")],
            }
        ),
        open=Panel.shortcuts,
        title="Shortcuts",
        description="Work on any page.",
    )


if __name__ == "__main__":
    App(
        Panel(),
        view,
        title="Panel",
        theme="dark",
        density="compact",
        keys={"ctrl+b": Panel.toggle_sidebar, "ctrl+/": Panel.show_shortcuts, "ctrl+t": Panel.test},
    ).run()
