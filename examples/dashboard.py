"""Pinga em leve: monitor de servidores com barra lateral, cartões, gráfico, tabela, diálogo e checagem periódica.

    uv run python examples/dashboard.py [--web]

As latências são simuladas (sem rede), para o exemplo rodar em qualquer lugar.
"""

import random
from dataclasses import replace

from leve import (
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
    Sidebar,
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
    background,
    confirm,
    every,
    set_theme,
    stop_every,
    toast,
)

HISTORY = 24  # pontos no gráfico de cada servidor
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
    """Roda numa thread (background): aqui entraria o ping de verdade."""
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


class Pinga(State):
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
            toast("Preencha nome e endereço", tone="warning")
            return
        if any(h.name == name for h in self.hosts):
            toast(f"Já existe um servidor {name}", tone="destructive")
            return
        self.hosts += (Host(name, address, self.new_region),)
        self.adding, self.new_name, self.new_address = False, Field(), Field()
        toast(f"{name} adicionado", tone="success")

    def ask_remove(self, host: Host) -> None:
        confirm(f"Remover {host.name}?", Pinga.remove, value=host.name, destructive=True, yes="Remover")

    def remove(self, name: str) -> None:
        self.hosts = tuple(h for h in self.hosts if h.name != name)

    def check(self) -> None:
        background(_fake_ping, self.hosts, on_done=Pinga.got_results)

    def got_results(self, results: dict[str, float | None]) -> None:
        self.hosts = tuple(_with_sample(h, results.get(h.name, h.last)) for h in self.hosts)
        down = [h.name for h in self.hosts if not h.up]
        if down:
            toast(f"Fora do ar: {', '.join(down)}", tone="destructive")

    def set_auto(self, auto: bool) -> None:
        self.auto = auto
        if auto:
            every(3, Pinga.check)
        else:
            stop_every(Pinga.check)

    def set_dark(self, dark: bool) -> None:
        self.dark = dark
        set_theme("dark" if dark else "light")

    def pick(self, row: dict) -> None:
        self.selected = row["name"]


def _with_sample(host: Host, value: float | None) -> Host:
    if value is None:
        return replace(host, up=False)
    return replace(host, up=True, latency=(*host.latency, max(1.0, value))[-HISTORY:])


# ---------------------------------------------------------------- view


def host_card(host: Host):
    tone = "destructive" if not host.up else "warning" if (host.last or 0) > SLOW_MS else "success"
    status = "fora" if not host.up else "lento" if tone == "warning" else "ok"
    with Card(title=host.name, description=f"{host.address} · {host.region}", key=host.name):
        with Row(justify="between"):
            yield Text(f"{host.last:.0f} ms" if host.last else "--", size="xl", weight="semibold")
            yield Badge(status, tone=tone)
        if host.latency:
            yield Sparkline(host.latency, label=f"Latência de {host.name}")
        with Row(justify="end"):
            yield Button(
                icon="trash-2", on_click=Pinga.ask_remove, value=host, variant="ghost", size="sm", tooltip="Remover"
            )


def overview(s: Pinga):
    up = [h for h in s.hosts if h.up]
    lat = [h.last for h in up if h.last]
    with Grid(cols=3, gap=4):
        yield Card(Stat("Servidores", len(s.hosts)))
        yield Card(
            Stat("No ar", f"{len(up)}/{len(s.hosts)}", tone="success" if len(up) == len(s.hosts) else "destructive")
        )
        yield Card(Stat("Latência média", f"{sum(lat) / len(lat):.0f} ms" if lat else "--"))
    yield Tabs(value=Pinga.tab, tabs=[("cards", "Cartões"), ("table", "Tabela")])
    if not s.hosts:
        yield Empty(
            Button("Adicionar servidor", icon="plus", on_click=Pinga.open_add), icon="server", title="Nenhum servidor"
        )
    elif s.tab == "cards":
        with Grid(min_cell=60, gap=4):
            for host in s.hosts:
                yield host_card(host)
    else:
        yield host_table(s)


def host_table(s: Pinga):
    rows = [
        {
            "name": h.name,
            "address": h.address,
            "region": h.region,
            "latency": round(h.last or 0),
            "up": "sim" if h.up else "não",
        }
        for h in s.hosts
    ]
    if s.sort:
        col, desc = s.sort
        rows.sort(key=lambda r: r[col], reverse=desc)
    yield Table(
        tuple(rows),
        columns=[
            TableColumn("name", "Nome", sortable=True),
            TableColumn("address", "Endereço"),
            TableColumn("region", "Região", width="90px", sortable=True),
            TableColumn("latency", "ms", width="80px", align="right", sortable=True),
            TableColumn("up", "No ar", width="80px"),
        ],
        sort=Pinga.sort,
        on_pick=Pinga.pick,
    )
    if s.selected:
        yield Text(f"Selecionado: {s.selected}", muted=True, size="sm")


def settings(s: Pinga):
    with Card(title="Preferências"):
        yield Switch(s.auto, "Checar a cada 3 segundos", on_change=Pinga.set_auto)
        yield Switch(s.dark, "Tema escuro", on_change=Pinga.set_dark)


def add_dialog(s: Pinga):
    with Dialog(open=Pinga.adding, title="Novo servidor", description="Nome curto e endereço IP ou host."):
        yield Input(s.new_name, label="Nome", placeholder="api", key="new-name")
        yield Input(s.new_address, label="Endereço", placeholder="10.0.0.10", on_submit=Pinga.add)
        yield Select(Pinga.new_region, [("sa", "América do Sul"), ("us", "EUA"), ("eu", "Europa")], label="Região")
        with Row(justify="end"):
            yield Button("Adicionar", icon="plus", on_click=Pinga.add, variant="primary")


def view(s: Pinga):
    with Column(gap=0, grow=True):
        with Row(gap=0, grow=True, align="stretch"):
            with Sidebar(title="Pinga", collapsed=s.collapsed, on_toggle=Pinga.toggle_sidebar):
                yield NavItem(
                    "Visão geral",
                    icon="layout-dashboard",
                    active=s.page == "overview",
                    on_click=Pinga.go,
                    value="overview",
                )
                yield Spacer()
                yield NavItem(
                    "Ajustes", icon="settings", active=s.page == "settings", on_click=Pinga.go, value="settings"
                )
            with Page():
                with Header("Visão geral" if s.page == "overview" else "Ajustes"):
                    yield Button(
                        icon="search", on_click=Pinga.open_palette, variant="ghost", tooltip="Comandos (Ctrl+K)"
                    )
                    yield Button(
                        icon="sun" if s.dark else "moon",
                        on_click=Pinga.set_dark,
                        value=not s.dark,
                        variant="ghost",
                        tooltip="Tema claro" if s.dark else "Tema escuro",
                    )
                    yield Button(icon="refresh-cw", on_click=Pinga.check, variant="outline", tooltip="Checar agora")
                    yield Button(icon="plus", on_click=Pinga.open_add, variant="primary", tooltip="Novo servidor")
                if s.page == "overview":
                    yield overview(s)
                else:
                    yield settings(s)
        with StatusBar():
            yield Text(f"{len(s.hosts)} servidores", size="xs", muted=True)
            yield Text("checagem automática ligada" if s.auto else "checagem manual", size="xs", muted=True)
    yield add_dialog(s)
    yield palette(s)


def palette(s: Pinga):
    yield CommandPalette(
        open=Pinga.palette,
        placeholder="Buscar comandos...",
        items=[
            MenuItem("Visão geral", Pinga.go, value="overview", icon="layout-dashboard"),
            MenuItem("Ajustes", Pinga.go, value="settings", icon="settings"),
            MenuSeparator(),
            MenuItem("Novo servidor", Pinga.open_add, icon="plus", shortcut="Ctrl+N"),
            MenuItem("Checar agora", Pinga.check, icon="refresh-cw", shortcut="Ctrl+R"),
            MenuItem("Tema claro" if s.dark else "Tema escuro", Pinga.toggle_dark, icon="sun-moon", shortcut="Ctrl+D"),
            MenuItem("Recolher barra lateral", Pinga.toggle_sidebar, icon="panel-left", shortcut="Ctrl+B"),
        ],
    )


MENU = [
    Menu(
        "Arquivo",
        [
            MenuItem("Novo servidor", Pinga.open_add, shortcut="ctrl+n"),
            MenuItem("Checar agora", Pinga.check, shortcut="ctrl+r"),
            MenuSeparator(),
            MenuItem("Ajustes", Pinga.go, value="settings"),
        ],
    )
]

if __name__ == "__main__":
    App(
        Pinga(hosts=_seed()),
        view,
        title="Pinga",
        theme="light",
        menu=MENU,
        keys={"ctrl+k": Pinga.open_palette, "ctrl+b": Pinga.toggle_sidebar, "ctrl+d": Pinga.toggle_dark},
    ).run()
