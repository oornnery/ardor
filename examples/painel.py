"""Painel denso no modo compacto: cartões com ícone, contagem e ação, mini estatísticas, pílulas de estado,
cabeçalho de página com voltar, campos com dica ⓘ e linhas de ajuste.

    uv run python examples/painel.py          # janela nativa
    uv run python examples/painel.py --web    # navegador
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
    Server("worker-01", "10.0.0.21:9000", "lento"),
    Server("db-01", "10.0.0.31:5432", "online"),
    Server("cache-01", "10.0.0.41:6379", "fora"),
)
STATUS_TONE: dict[str, Tone] = {"online": "success", "lento": "warning", "fora": "destructive"}


class Painel(State):
    page: str = "home"
    collapsed: bool = False
    name: str = "api-01"
    description: str = "Gateway público"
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
            "As verificações param até você abrir de novo.",
            Painel.quit,
            title="Sair do Painel?",
            yes="Sair",
            destructive=True,
        )

    def quit(self) -> None:
        quit_app()

    def test(self) -> None:
        toast(f"{self.name} respondeu em 42 ms", tone="success")


def home(s: Painel):
    online = sum(srv.status == "online" for srv in SERVERS)
    with Grid(cols="2fr 1fr", gap=4):
        with Card(title="Hoje", icon="activity"), Grid(cols=4, gap=2):
            yield Stat("Requisições", "18.204", size="sm")
            yield Stat("Respostas OK", "18.170", size="sm")
            yield Stat("Erros", 34, size="sm", dot="destructive")
            yield Stat("Latência", "42 ms", size="sm", dot="success")
        with Card(title="Alertas", icon="triangle-alert"):
            yield CardAction(Button("Logs", icon_right="chevron-right", variant="ghost", size="sm"))
            yield Text("Tudo certo por aqui.", size="sm", muted=True)
    with Card(title="Servidores", icon="server", meta=f"{online} de {len(SERVERS)} online"):
        yield CardAction(Button(icon="plus", variant="ghost", size="sm", tooltip="Novo servidor"))
        with Column(gap=3):
            for srv in SERVERS:
                with Row(gap=3, align="center", key=srv.name):
                    with Column(gap=0, grow=True):
                        yield Text(srv.name, size="sm", weight="medium")
                        yield Text(srv.host, size="xs", muted=True, mono=True)
                    yield Badge(srv.status, tone="outline", dot=STATUS_TONE[srv.status])
                    yield Button("Editar", variant="outline", size="sm", on_click=Painel.go, value="server")


def server(s: Painel):
    yield PageHeader(
        s.name,
        Button("Testar", variant="outline", size="sm", on_click=Painel.test),
        description=f"HTTP · {s.host}:{s.port}",
        back="Servidores",
        on_back=Painel.go,
        value="home",
    )
    with Card(title="Geral", description="Como o servidor aparece e se entra no rodízio."):
        with Grid(cols=2, gap=4):
            yield Input(Painel.name, label="Nome", description="Aparece na lista e nos alertas.")
            yield Input(Painel.description, label="Descrição", info="Texto livre, só para você.")
        yield ToggleGroup(
            Painel.kind,
            [("http", "HTTP"), ("tcp", "TCP"), ("ping", "Ping")],
            label="Verificação",
            info="HTTP espera um 2xx; TCP só abre a conexão; Ping usa ICMP.",
        )
        yield Switch(
            Painel.enabled, "Ativo", description="Desligado, fica salvo mas sai do rodízio e não recebe tráfego."
        )
    with Card(title="Rede", description="Para onde vão as verificações."):
        with Grid(cols="1fr 6rem", gap=4):
            yield Input(Painel.host, label="Endereço", info="IP ou nome; o DNS é resolvido a cada verificação.")
            yield Input(Painel.port, label="Porta")
        yield Switch(Painel.alerts, "Avisar quando cair", description="Notificação do sistema e o webhook de falha.")
    with Card(title="Protocolo", description="Como as verificações falam com o servidor."):
        yield SortableList(
            Painel.protocols,
            [("h2", "HTTP/2"), ("h1", "HTTP/1.1"), ("h3", "HTTP/3"), ("ws", "WebSocket")],
            label="Protocolos",
            info="O primeiro que o servidor aceitar vale.",
            description="Arraste para mudar a ordem.",
        )
        yield Select(
            Painel.region,
            [
                ("sp", "São Paulo", "dot:success"),
                ("rj", "Rio de Janeiro", "dot:success"),
                ("poa", "Porto Alegre", "dot:warning"),
            ],
            label="Região",
        )


def view(s: Painel):
    online = sum(srv.status == "online" for srv in SERVERS)
    with Column(gap=0, grow=True):
        with Row(gap=0, grow=True, align="stretch"):
            with Sidebar(
                title="Painel",
                subtitle="v0.1.0",
                icon="activity",
                collapsed=s.collapsed,
            ):
                with SidebarGroup("Plataforma"):
                    yield NavItem("Início", icon="house", active=s.page == "home", on_click=Painel.go, value="home")
                    yield NavItem(
                        "Servidor", icon="server", active=s.page == "server", on_click=Painel.go, value="server"
                    )
                with SidebarFooter():
                    yield NavItem("Atalhos", icon="keyboard", on_click=Painel.show_shortcuts)
                    with Card(pad=3):
                        yield Badge(f"{online} de {len(SERVERS)} online", tone="outline", dot="success")
                        yield Text("última checagem agora", size="xs", muted=True)
            with Page(gap=4):
                with Header():
                    yield SidebarTrigger(Painel.collapsed)
                    yield Separator(orientation="vertical", height=4)
                    yield Text("Início" if s.page == "home" else "Servidores", weight="semibold")
                    yield Spacer()
                    yield Badge("Manutenção em 2", tone="warning", dot=True)
                    yield Badge("Backup ativo", tone="outline", dot="success")
                    yield SearchButton("Buscar ou rodar...")
                    yield Popover(Appearance(Painel.look), trigger_icon="moon")
                yield home(s) if s.page == "home" else server(s)
        with StatusBar():
            yield Text(f"{len(SERVERS)} servidores", size="xs", muted=True)
            yield Spacer()
            yield Text("verificação a cada 30 s", size="xs", muted=True)
    yield Fab("plus", "Novo servidor", on_click=Painel.test)
    yield CommandPalette(
        open=Painel.palette,
        placeholder="Página ou comando...",
        items=[
            MenuLabel("Ir para"),
            MenuItem("Início", Painel.go, value="home", icon="house"),
            MenuItem("Servidor", Painel.go, value="server", icon="server"),
            MenuLabel("Ações"),
            MenuItem("Testar servidor", Painel.test, icon="zap"),
            MenuItem("Atalhos", Painel.show_shortcuts, icon="keyboard", shortcut="Ctrl+/"),
            MenuItem("Sair", Painel.ask_quit, icon="power", destructive=True),
        ],
    )
    yield Dialog(
        Shortcuts(
            {
                "Geral": [
                    ("ctrl+k", "Buscar e rodar comandos"),
                    ("ctrl+b", "Recolher a barra"),
                    ("ctrl+/", "Esta lista"),
                ],
                "Servidor": [("ctrl+t", "Testar"), ("esc", "Fechar painel ou menu")],
            }
        ),
        open=Painel.shortcuts,
        title="Atalhos",
        description="Valem em qualquer página.",
    )


if __name__ == "__main__":
    App(
        Painel(),
        view,
        title="Painel",
        theme="dark",
        density="compact",
        keys={"ctrl+b": Painel.toggle_sidebar, "ctrl+/": Painel.show_shortcuts, "ctrl+t": Painel.test},
    ).run()
