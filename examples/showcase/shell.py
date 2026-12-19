"""A moldura da vitrine: barra lateral, cabeçalho com busca e tema, painel de aparência e barra de status."""

from __future__ import annotations

from importlib.metadata import PackageNotFoundError, version

from ardor import (
    Appearance,
    Badge,
    Breadcrumb,
    Button,
    Column,
    CommandPalette,
    Header,
    MenuItem,
    MenuLabel,
    NavItem,
    Outlet,
    Page,
    Row,
    SearchButton,
    Sheet,
    Sidebar,
    SidebarGroup,
    Spacer,
    StatusBar,
    Text,
    current_page,
)
from ardor.components.overlay import MenuEntry

from .kit import DemoUi
from .registry import DOCS, FIXED, GROUPS, ordered
from .state import Showcase

try:
    VERSION = version("ardor")
except PackageNotFoundError:  # rodando do código-fonte sem instalar
    VERSION = "dev"
TOTAL = sum(len(g.names) for g in GROUPS.values())


def sidebar(s: Showcase):
    here = current_page()
    with Sidebar(
        title="ardor",
        subtitle=f"vitrine · v{VERSION}",
        icon="flame",
        collapsed=s.collapsed,
        on_toggle=Showcase.toggle_sidebar,
    ):
        with SidebarGroup("Geral", key="fixed"):
            for slug, (title, icon) in FIXED.items():
                yield NavItem(title, icon=icon, active=slug == here, on_click=DemoUi.go, value=slug, key=slug)
        for group in GROUPS.values():
            docs = ordered(group.key)
            if not docs:
                continue
            with SidebarGroup(group.title, key=group.key):
                for d in docs:
                    yield NavItem(d.name, active=d.slug == here, on_click=DemoUi.go, value=d.slug, key=d.slug)


def breadcrumb(here: str):
    if here in FIXED:
        return [("ardor", "inicio"), (FIXED[here][0], here)]
    doc = DOCS[here]
    group = GROUPS[doc.group]
    return [("ardor", "inicio"), (group.title, ordered(doc.group)[0].slug), (doc.name, here)]


def header(s: Showcase):
    with Header():
        yield Breadcrumb(breadcrumb(current_page()), on_click=DemoUi.go)
        yield Spacer()
        yield SearchButton("Buscar componentes...")
        yield Button(
            icon="sun-moon",
            variant="ghost",
            size="sm",
            tooltip="Tema claro/escuro (Ctrl+D)",
            on_click=Showcase.toggle_theme,
            key="theme",
        )
        yield Button(
            icon="palette",
            variant="ghost",
            size="sm",
            tooltip="Personalizar (Ctrl+,)",
            on_click=Showcase.open_look,
            key="look",
        )


def look_sheet(s: Showcase):
    with Sheet(
        open=Showcase.look_open,
        title="Personalizar",
        description="Muda o app inteiro, na hora. A escolha vale até fechar a janela.",
        key="look-sheet",
    ):
        yield Appearance(Showcase.look, heading=False)
        with Row(justify="end"):
            yield Button("Restaurar o padrão", variant="outline", icon="rotate-ccw", on_click=Showcase.reset_look)


def palette(s: Showcase):
    items: list[MenuEntry] = [MenuLabel("Geral")]
    items += [MenuItem(title, DemoUi.go, value=slug, icon=icon) for slug, (title, icon) in FIXED.items()]
    for group in GROUPS.values():
        if docs := ordered(group.key):
            items.append(MenuLabel(group.title))
            items += [MenuItem(d.name, DemoUi.go, value=d.slug, icon=group.icon) for d in docs]
    items += [
        MenuLabel("Ações"),
        MenuItem("Alternar tema claro e escuro", Showcase.toggle_theme, icon="sun-moon", shortcut="Ctrl+D"),
        MenuItem("Personalizar a aparência", Showcase.open_look, icon="palette", shortcut="Ctrl+,"),
        MenuItem("Recolher a barra lateral", Showcase.toggle_sidebar, icon="panel-left", shortcut="Ctrl+B"),
        MenuItem("Ver os atalhos", DemoUi.go, value="atalhos", icon="keyboard"),
    ]
    yield CommandPalette(open=Showcase.palette, placeholder="Buscar componentes e ações...", items=items)


def status(s: Showcase):
    with StatusBar():
        yield Text(f"{len(DOCS)} de {TOTAL} componentes documentados", size="xs", muted=True)
        yield Spacer()
        yield Badge("Ctrl+K busca", tone="outline")


def shell(s: Showcase):
    with Column(gap=0, grow=True):
        with Row(gap=0, grow=True, align="stretch"):
            yield sidebar(s)
            with Column(gap=0, grow=True):
                yield header(s)
                with Page(pad=8):
                    yield Outlet()
        yield status(s)
    yield look_sheet(s)
    yield palette(s)
