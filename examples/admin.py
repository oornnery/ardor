"""Aurora: painel de administração de uma loja, no estilo dos blocos de dashboard do shadcn/ui.

    uv run python examples/admin.py [--web]
    ADMIN_PAGE=orders uv run python examples/admin.py --screenshot admin.png --size 1280x800

Cinco telas trocadas por um campo do State: visão geral, pedidos, clientes, relatório e ajustes. Só componentes
da lib, sem Html nem JS. Os dados são fixos (semente) e em reais, para rodar em qualquer lugar. O diagrama do
relatório precisa do extra opcional: `pip install 'ardor[mermaid]'`.

Variáveis de ambiente (para fotografar): ADMIN_PAGE (overview, orders, customers, report, settings),
ADMIN_THEME (light, dark) e ADMIN_OPEN (order, customer) abre o painel lateral ou o diálogo.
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
    Alert,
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
    quit_app,
    set_theme,
    toast,
    vendor,
)
from ardor.components.content import Tone

TODAY = date(2026, 12, 19)
SEED = 20261219
ORDER_COUNT = 2000
FIRST_ORDER = 1000
PERIODS = {"7d": 7, "30d": 30, "90d": 90}
STATUS: dict[str, Tone] = {
    "Pago": "success",
    "Pendente": "warning",
    "Cancelado": "destructive",
    "Reembolsado": "secondary",
}
STATUS_WEIGHTS = (66, 18, 9, 7)
METHODS = ("Pix", "Cartão", "Boleto")
CHANNELS = ("Loja online", "Aplicativo")
CATEGORIES = ("Moda", "Casa", "Eletrônicos", "Beleza", "Esportes")
FIRST_NAMES = ("Ana", "Bruno", "Carla", "Diego", "Elisa", "Fábio", "Gabriela", "Henrique", "Isabela", "João")
LAST_NAMES = ("Almeida", "Barbosa", "Cardoso", "Duarte", "Ferreira", "Gomes", "Lima", "Moreira", "Nogueira", "Rocha")
CITIES = ("São Paulo", "Rio de Janeiro", "Belo Horizonte", "Curitiba", "Porto Alegre", "Recife", "Salvador")
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
USER = ("Marina Costa", "Administradora")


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
    "overview": Screen("Visão geral", "layout-dashboard", "Como a loja foi nos últimos dias."),
    "orders": Screen("Pedidos", "shopping-bag", "Todos os pedidos, com filtro, ordenação e ações por linha."),
    "customers": Screen("Clientes", "users", "Quem compra na Aurora."),
    "report": Screen("Relatório", "file-text", "Resumo mensal para a diretoria."),
    "settings": Screen("Ajustes", "settings", "Aparência, avisos e região."),
}
NAV = (("Principal", ("overview", "orders", "customers")), ("Análises", ("report",)), ("Sistema", ("settings",)))


def brl(value: float, cents: bool = True) -> str:
    text = f"{value:,.2f}" if cents else f"{value:,.0f}"
    return "R$ " + text.replace(",", "_").replace(".", ",").replace("_", ".")


def percent(value: float, signed: bool = True) -> str:
    return f"{value:+.1f}%".replace(".", ",") if signed else f"{value:.1f}%".replace(".", ",")


def _ascii(text: str) -> str:
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()


@cache
def make_customers(count: int = 18) -> tuple[Customer, ...]:
    rng = random.Random(SEED)
    names: set[str] = set()
    while len(names) < count:
        names.add(f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}")
    return tuple(
        Customer(name, f"{_ascii(name).replace(' ', '.')}@email.com.br", rng.choice(CITIES)) for name in sorted(names)
    )


@cache
def make_orders() -> tuple[Order, ...]:
    rng = random.Random(SEED + 1)
    names = [c.name for c in make_customers()]
    days = sorted(int(90 * (1 - rng.random() ** 1.3)) for _ in range(ORDER_COUNT))  # mais pedidos nos dias recentes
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


# ---------------------------------------------------------------- números derivados dos pedidos


def window(orders: Iterable[Order], days: int, offset: int = 0) -> list[Order]:
    """Pedidos dos `days` dias que terminam `offset` dias antes de hoje."""
    end = TODAY - timedelta(days=offset)
    return [o for o in orders if end - timedelta(days=days) < o.day <= end]


def paid(orders: Iterable[Order]) -> list[Order]:
    return [o for o in orders if o.status == "Pago"]


def metrics(orders: tuple[Order, ...]) -> list[tuple[str, str, float, bool, str]]:
    """(rótulo, valor, variação %, subir é bom, dica) dos últimos 30 dias contra os 30 anteriores."""
    now, before = window(orders, 30), window(orders, 30, 30)

    def revenue(rows: list[Order]) -> float:
        return sum(o.total for o in paid(rows))

    def ticket(rows: list[Order]) -> float:
        return revenue(rows) / max(1, len(paid(rows)))

    def cancelled(rows: list[Order]) -> float:
        return 100 * sum(o.status == "Cancelado" for o in rows) / max(1, len(rows))

    def change(a: float, b: float) -> float:
        return 100 * (a - b) / b if b else 0.0

    return [
        ("Receita", brl(revenue(now), cents=False), change(revenue(now), revenue(before)), True, "nos últimos 30 dias"),
        ("Pedidos", f"{len(now):,}".replace(",", "."), change(len(now), len(before)), True, "últimos 30 dias"),
        ("Ticket médio", brl(ticket(now)), change(ticket(now), ticket(before)), True, "por pedido pago"),
        (
            "Cancelamentos",
            percent(cancelled(now), False),
            cancelled(now) - cancelled(before),
            False,
            "pontos vs. 30 dias antes",
        ),
    ]


def revenue_series(orders: tuple[Order, ...], period: str) -> tuple[dict[str, list[int]], list[str]]:
    """Receita paga por canal: um ponto por dia (7d, 30d) ou por semana (90d)."""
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


# ---------------------------------------------------------------- estado


class Admin(State):
    page: str = os.environ.get("ADMIN_PAGE", "overview")
    collapsed: bool = False
    palette: bool = False
    dark: bool = os.environ.get("ADMIN_THEME") == "dark"
    orders: tuple[Order, ...] = field(default_factory=make_orders)
    table: TableState = TableState()
    period: str = "30d"
    detail: int = (
        FIRST_ORDER + ORDER_COUNT - 1 if os.environ.get("ADMIN_OPEN") == "order" else 0
    )  # número do pedido aberto no painel lateral; 0 = fechado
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
    language: str = "pt-BR"
    timezone: str = "America/Sao_Paulo"

    def go(self, page: str) -> None:
        self.page = page

    def toggle_sidebar(self) -> None:
        self.collapsed = not self.collapsed

    def toggle_dark(self) -> None:
        self.set_dark(not self.dark)

    def set_dark(self, dark: bool) -> None:
        self.dark = dark
        set_theme("dark" if dark else "light")

    def ask_quit(self) -> None:
        confirm("O painel fecha e você precisa entrar de novo.", Admin.quit, title="Sair?", yes="Sair")

    def quit(self) -> None:
        quit_app()

    # pedidos

    def show_order(self, row: Order) -> None:
        self.detail = row.number

    def set_detail_open(self, opened: bool) -> None:
        if not opened:
            self.detail = 0

    def copy_number(self, row: Order) -> None:
        copy(str(row.number))
        toast(f"Pedido #{row.number} copiado")

    def ask_cancel(self, row: Order) -> None:
        if row.status == "Cancelado":
            toast(f"O pedido #{row.number} já está cancelado", tone="warning")
            return
        confirm(
            f"O pedido #{row.number} de {row.customer} passa a Cancelado.",
            Admin.cancel,
            value=row.number,
            title="Cancelar pedido?",
            yes="Cancelar pedido",
            no="Voltar",
            destructive=True,
        )

    def cancel(self, number: int) -> None:
        i = number - FIRST_ORDER
        self.orders = (*self.orders[:i], replace(self.orders[i], status="Cancelado"), *self.orders[i + 1 :])
        toast(f"Pedido #{number} cancelado", tone="success")

    # clientes

    def open_new(self) -> None:
        self.page, self.adding = "customers", True

    def set_adding(self, opened: bool) -> None:
        self.adding = opened
        if not opened:
            self.name_error = self.email_error = ""

    def customer_orders(self, name: str) -> None:
        self.table = replace(self.table, query=name, page=1)
        self.page = "orders"

    def save_customer(self) -> None:
        name, email = self.new_name.value.strip(), self.new_email.value.strip().lower()
        self.name_error = "" if len(name.split()) >= 2 else "Informe nome e sobrenome."
        self.email_error = "" if EMAIL.match(email) else "Informe um e-mail válido, como nome@email.com.br."
        if not self.email_error and any(c.email == email for c in self.customers):
            self.email_error = "Já existe um cliente com este e-mail."
        if self.name_error or self.email_error:
            return
        self.customers = (Customer(name, email, self.new_city), *self.customers)
        self.adding, self.query = False, Field()
        self.new_name, self.new_email = Field(), Field()
        toast(f"{name} foi cadastrado", tone="success")

    # ajustes

    def save_settings(self) -> None:
        toast("Ajustes salvos", tone="success", description="Valem a partir de agora.")


# ---------------------------------------------------------------- visão geral


def metric_card(label: str, value: str, change: float, good_when_up: bool, hint: str):
    tone: Tone = "success" if (change >= 0) == good_when_up else "destructive"
    with Card(key=f"metric-{label}"):
        with Row(justify="between", align="center"):
            yield Text(label, muted=True, size="sm")
            yield Badge(percent(change), tone="outline", dot=tone)
        yield Stat("", value, delta=hint)


def revenue_card(s: Admin):
    series, labels = revenue_series(s.orders, s.period)
    with Card(title="Receita por canal", description="Pedidos pagos, em reais", key="revenue"):
        yield CardAction(
            ToggleGroup(Admin.period, [("7d", "7 dias"), ("30d", "30 dias"), ("90d", "90 dias")], key="period")
        )
        yield AreaChart(
            series, labels, stacked=True, legend=True, aspect=2.5, label="Receita por canal", key="revenue-chart"
        )


def breakdown_row(s: Admin):
    with Grid(cols=2, gap=4):
        with Card(title="Receita por categoria", description="Pedidos pagos, em reais", key="categories"):
            yield BarChart(share(s.orders, "category", CATEGORIES), label="Receita por categoria")
        with Card(title="Forma de pagamento", description="Participação na receita", key="methods"):
            data = share(s.orders, "method", METHODS)
            center = (f"{sum(v for _, v in data) / 1000:,.0f} mil".replace(",", "."), "R$ pagos")
            yield PieChart(data, donut=True, center=center, legend=True, label="Receita por forma de pagamento")


def activity_card(s: Admin):
    with Card(title="Atividade recente", description="Os últimos pedidos que entraram", key="activity"), ItemGroup():
        for order in reversed(s.orders[-5:]):
            yield Item(
                title=order.customer,
                description=f"#{order.number} · {order.status}",
                media=Avatar(name=order.customer),
                size="sm",
                actions=[Text(brl(order.total), size="sm", weight="medium")],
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


# ---------------------------------------------------------------- pedidos


COLUMNS = (
    TableColumn("number", "Pedido", width="6rem", sortable=True, format=lambda n: f"#{n}"),
    TableColumn("customer", "Cliente", sortable=True, searchable=True),
    TableColumn("status", "Status", width="9rem", sortable=True, badge=STATUS),
    TableColumn("method", "Pagamento", width="8rem", sortable=True),
    TableColumn("total", "Total", width="9rem", sortable=True, format="money"),
    TableColumn("day", "Data", width="8rem", sortable=True, format="date"),
)
ORDER_ACTIONS = (
    MenuItem("Ver detalhes", Admin.show_order, icon="eye"),
    MenuItem("Copiar número", Admin.copy_number, icon="copy"),
    MenuSeparator(),
    MenuItem("Cancelar pedido", Admin.ask_cancel, icon="ban", destructive=True),
)


def orders_page(s: Admin):
    yield DataTable(
        s.orders,
        COLUMNS,
        state=Admin.table,
        page_size=8,
        actions=ORDER_ACTIONS,
        on_pick=Admin.show_order,
        placeholder="Filtrar por cliente...",
        key="orders",
    )


def order_sheet(s: Admin):
    order = s.orders[s.detail - FIRST_ORDER] if s.detail else None
    with Sheet(
        open=order is not None,
        on_change=Admin.set_detail_open,
        title=f"Pedido #{order.number}" if order else "Pedido",
        description=order.customer if order else None,
        key="order-sheet",
    ):
        if order is None:
            return
        yield Badge(order.status, tone=STATUS[order.status], dot=True)
        for label, value in (
            ("Total", brl(order.total)),
            ("Pagamento", order.method),
            ("Categoria", order.category),
            ("Canal", order.channel),
            ("Data", order.day.strftime("%d/%m/%Y")),
        ):
            with Row(justify="between", key=f"detail-{label}"):
                yield Text(label, muted=True, size="sm")
                yield Text(value, size="sm", weight="medium")
        yield Separator()
        with Row(justify="end", gap=2):
            yield Button("Copiar número", icon="copy", variant="outline", on_click=Admin.copy_number, value=order)
            yield Button(
                "Cancelar pedido",
                icon="ban",
                variant="destructive",
                on_click=Admin.ask_cancel,
                value=order,
                disabled=order.status == "Cancelado",
            )


# ---------------------------------------------------------------- clientes


def customers_page(s: Admin):
    needle = s.query.value.strip().casefold()
    found = [c for c in s.customers if needle in c.name.casefold() or needle in c.email]
    yield InputGroup(
        s.query, icon="search", placeholder="Buscar por nome ou e-mail...", end=Kbd("/"), key="customer-search"
    )
    if not found:
        yield Empty(icon="user-search", title="Nenhum cliente encontrado", description=f"Nada para “{needle}”.")
        return
    with Card(title=f"{len(found)} clientes", key="customer-list"), ItemGroup():
        for i, c in enumerate(found):
            if i:
                yield Separator(key=f"sep-{c.email}")
            yield Item(
                title=c.name,
                description=c.email,
                media=Avatar(name=c.name),
                actions=[
                    Badge(c.city, tone="outline"),
                    Button("Ver pedidos", size="sm", variant="outline", on_click=Admin.customer_orders, value=c.name),
                ],
                key=c.email,
            )


def customer_dialog(s: Admin):
    with (
        Dialog(
            open=s.adding,
            on_change=Admin.set_adding,
            title="Novo cliente",
            description="O cliente aparece na lista na hora.",
            key="customer-dialog",
        ),
        Form(on_submit=Admin.save_customer, key="customer-form"),
    ):
        yield Input(
            s.new_name, label="Nome completo", placeholder="Maria Souza", error=s.name_error or None, key="new-name"
        )
        yield Input(
            s.new_email,
            label="E-mail",
            placeholder="maria@email.com.br",
            type="email",
            error=s.email_error or None,
            key="new-email",
        )
        yield Select(Admin.new_city, [(c, c) for c in CITIES], label="Cidade")
        with Row(justify="end", gap=2):
            yield Button("Cancelar", variant="outline", on_click=Admin.set_adding, value=False)
            yield Button("Cadastrar", icon="user-plus", submit=True, key="save-customer")


# ---------------------------------------------------------------- relatório

FLOW = """
```mermaid
graph LR
  A[Pendente] --> B[Pago]
  A --> C[Cancelado]
  B --> D[Reembolsado]
  B --> C
```
"""
REPORT = """## Relatório de dezembro

A receita dos últimos 30 dias foi de **{revenue}**, em {count} pedidos. O ticket médio ficou em {ticket}.

- {pix} da receita veio do Pix
- {cancelled} pedidos foram cancelados
- a categoria que mais vendeu foi **{best}**

### Ciclo de um pedido

Todo pedido nasce Pendente e só conta na receita depois de Pago.
{flow}"""


def report_text(s: Admin, with_diagram: bool) -> str:
    rows = window(s.orders, 30)
    done = paid(rows)
    revenue = sum(o.total for o in done)
    pix = sum(o.total for o in done if o.method == "Pix")
    best = max(share(tuple(done), "category", CATEGORIES), key=lambda pair: pair[1])[0]
    return REPORT.format(
        revenue=brl(revenue),
        count=len(rows),
        ticket=brl(revenue / max(1, len(done))),
        pix=percent(100 * pix / max(1, revenue), False),
        cancelled=sum(o.status == "Cancelado" for o in rows),
        best=best,
        flow=FLOW if with_diagram else "",
    )


def report_page(s: Admin):
    with_diagram = vendor.path("mermaid") is not None
    if not with_diagram:
        yield Alert(
            "Diagrama indisponível",
            "O ciclo do pedido é um diagrama Mermaid, que vem num extra opcional: pip install 'ardor[mermaid]'.",
            tone="info",
            icon="info",
            key="mermaid-alert",
        )
    with Grid(cols="3fr 2fr", gap=4):
        with Card(key="report"):
            yield Markdown(report_text(s, with_diagram))
        with Card(
            title="Resumo em JSON", description="O mesmo que o relatório, para outra ferramenta ler.", key="data"
        ):
            now = metrics(s.orders)
            body = ",\n".join(f'  "{label.lower()}": "{value}"' for label, value, *_ in now)
            yield Code("{\n" + body + "\n}", lang="json")


# ---------------------------------------------------------------- ajustes


def settings_page(s: Admin):
    with Grid(cols=2, gap=4):
        with Card(title="Aparência", description="Aplica na hora.", key="look"):
            yield Appearance(Admin.look, heading=False)
        with Column(gap=4):
            with Card(title="Avisos", description="O que chega até você.", key="notify"):
                yield Switch(Admin.notify_orders, "Novos pedidos", description="Um aviso a cada pedido pago.")
                yield Switch(
                    Admin.notify_stock, "Estoque baixo", description="Quando um produto passa a ter menos de 5."
                )
                yield Switch(Admin.weekly_report, "Resumo semanal", description="Toda segunda, por e-mail.")
            with Card(title="Região", key="region"):
                yield Select(Admin.language, [("pt-BR", "Português (Brasil)"), ("en", "English")], label="Idioma")
                yield Select(
                    Admin.timezone,
                    [("America/Sao_Paulo", "Brasília (UTC−3)"), ("America/Manaus", "Manaus (UTC−4)")],
                    label="Fuso horário",
                )
            with Row(justify="end"):
                yield Button("Salvar alterações", icon="save", on_click=Admin.save_settings, key="save-settings")


# ---------------------------------------------------------------- moldura


def sidebar(s: Admin):
    with Sidebar(
        title="Aurora",
        subtitle="Painel da loja",
        icon="store",
        collapsed=s.collapsed,
        on_toggle=Admin.toggle_sidebar,
    ):
        for group, pages in NAV:
            with SidebarGroup(group, key=group):
                for page in pages:
                    yield NavItem(
                        SCREENS[page].title,
                        icon=SCREENS[page].icon,
                        active=s.page == page,
                        on_click=Admin.go,
                        value=page,
                    )
        with SidebarFooter():
            yield Item(
                title=USER[0],
                description=USER[1],
                media=Avatar(name=USER[0]),
                size="sm",
                actions=[Button(icon="log-out", variant="ghost", size="sm", tooltip="Sair", on_click=Admin.ask_quit)],
            )


def palette(s: Admin):
    yield CommandPalette(
        open=Admin.palette,
        placeholder="Buscar páginas e ações...",
        items=[
            MenuLabel("Ir para"),
            *(MenuItem(v.title, Admin.go, value=k, icon=v.icon) for k, v in SCREENS.items()),
            MenuLabel("Ações"),
            MenuItem("Novo cliente", Admin.open_new, icon="user-plus", shortcut="Ctrl+N"),
            MenuItem("Tema claro" if s.dark else "Tema escuro", Admin.toggle_dark, icon="sun-moon", shortcut="Ctrl+D"),
            MenuItem("Recolher a barra lateral", Admin.toggle_sidebar, icon="panel-left", shortcut="Ctrl+B"),
            MenuItem("Sair", Admin.ask_quit, icon="log-out", destructive=True),
        ],
    )


BODIES = {
    "overview": overview,
    "orders": orders_page,
    "customers": customers_page,
    "report": report_page,
    "settings": settings_page,
}


def view(s: Admin):
    screen = SCREENS[s.page]
    with Column(gap=0, grow=True):
        with Row(gap=0, grow=True, align="stretch"):
            yield sidebar(s)
            with Page(gap=5):
                with Header():
                    yield Breadcrumb([("Aurora", "overview"), (screen.title, s.page)], on_click=Admin.go)
                    yield Spacer()
                    yield SearchButton("Buscar...")
                    yield ThemeToggle(Admin.dark)
                with PageHeader(screen.title, description=screen.description, key=f"head-{s.page}"):
                    if s.page == "customers":
                        yield Button("Novo cliente", icon="user-plus", variant="primary", on_click=Admin.open_new)
                yield BODIES[s.page](s)
        with StatusBar():
            yield Text(f"{len(s.orders):,} pedidos".replace(",", "."), size="xs", muted=True)
            yield Spacer()
            yield Badge("Loja no ar", tone="outline", dot="success")
    yield order_sheet(s)
    yield customer_dialog(s)
    yield palette(s)


if __name__ == "__main__":
    App(
        Admin(),
        view,
        title="Aurora",
        theme="dark" if os.environ.get("ADMIN_THEME") == "dark" else "light",
        keys={"ctrl+b": Admin.toggle_sidebar, "ctrl+n": Admin.open_new, "ctrl+d": Admin.toggle_dark},
    ).run()
