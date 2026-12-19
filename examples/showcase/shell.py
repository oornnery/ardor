"""A moldura da vitrine: barra lateral, cabeçalho com busca, temas (flutuante) e atalhos (diálogo), barra de status."""

from __future__ import annotations

from importlib.metadata import PackageNotFoundError, version

from ardor import (
    Appearance,
    Badge,
    Breadcrumb,
    Button,
    Column,
    CommandPalette,
    Dialog,
    Header,
    MenuItem,
    MenuLabel,
    NavItem,
    Outlet,
    Page,
    Popover,
    Row,
    SearchButton,
    Separator,
    Shortcuts,
    Sidebar,
    SidebarFooter,
    SidebarGroup,
    SidebarTrigger,
    Spacer,
    StatusBar,
    Text,
    current_page,
)
from ardor.components.overlay import MenuEntry

from .kit import prose
from .registry import DOCS, FIXED, GROUPS, ordered
from .state import BINDINGS, Showcase

try:
    VERSION = version("ardor")
except PackageNotFoundError:  # rodando do código-fonte sem instalar
    VERSION = "dev"
TOTAL = sum(len(g.names) for g in GROUPS.values())


def sidebar(s: Showcase):
    with Sidebar(title="ardor", subtitle=f"vitrine · v{VERSION}", icon="flame", collapsed=s.collapsed):
        with SidebarGroup("Geral", key="fixed"):
            slug, (title, icon) = next(iter(FIXED.items()))
            yield NavItem(title, icon=icon, to=slug, key=slug)
        for group in GROUPS.values():
            docs = ordered(group.key)
            if not docs:
                continue
            with SidebarGroup(group.title, key=group.key):
                if s.collapsed:  # só ícones: um por grupo, que leva à primeira página dele
                    here = DOCS.get(current_page())
                    yield NavItem(
                        group.title, icon=group.icon, to=docs[0].slug, active=bool(here and here.group == group.key)
                    )
                    continue
                for d in docs:
                    yield NavItem(d.name, to=d.slug, key=d.slug)
        with SidebarFooter():  # navegação secundária, colada no fim (como no shadcn)
            yield NavItem("Atalhos", icon="keyboard", on_click=Showcase.open_shortcuts, key="shortcuts")
            yield NavItem(FIXED["ajustes"][0], icon=FIXED["ajustes"][1], to="ajustes", key="ajustes")


def breadcrumb(here: str):
    if here in FIXED:
        return [("ardor", "inicio"), (FIXED[here][0], here)]
    doc = DOCS[here]
    group = GROUPS[doc.group]
    return [("ardor", "inicio"), (group.title, ordered(doc.group)[0].slug), (doc.name, here)]


SWATCHES = (
    "background",
    "primary",
    "secondary",
    "accent",
    "muted",
    "destructive",
    *(f"chart-{n}" for n in range(1, 6)),
)


def swatch(token: str):
    box = {
        "background": f"var(--{token})",
        "border": "1px solid var(--border)",
        "border-radius": "calc(var(--radius) - 4px)",
    }
    yield Row(width=6, height=6, css=box, tooltip=token, key=token)


def themes_popover(s: Showcase):
    with (
        Popover(
            trigger_icon="palette",
            variant="ghost",
            size="sm",
            tooltip="Temas (Ctrl+,)",
            open=Showcase.themes_open,
            key="themes",
        ),
        Column(gap=4),
    ):
        yield Appearance(Showcase.look, heading=False)
        with Row(gap=1):
            for token in SWATCHES:
                yield from swatch(token)
        yield Button(
            "Restaurar o padrão", variant="outline", size="sm", icon="rotate-ccw", on_click=Showcase.reset_look
        )


def header(s: Showcase):
    with Header():
        yield SidebarTrigger(Showcase.collapsed)
        yield Separator(orientation="vertical", height=4)
        yield Breadcrumb(breadcrumb(current_page()), to=True)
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
        yield themes_popover(s)


def shortcuts_dialog(s: Showcase):
    groups: dict[str, list[tuple[str, str]]] = {}
    for b in BINDINGS:
        groups.setdefault(b.group, []).append((b.keys, b.label))
    with Dialog(
        open=Showcase.shortcuts_open,
        title="Atalhos de teclado",
        description="Os de Ctrl e Alt funcionam mesmo com um campo em foco.",
        width="44rem",
        key="shortcuts-dialog",
    ):
        yield Shortcuts(groups)
        yield prose('No seu app: `App(keys={"ctrl+b": Estado.metodo})`.')


def commands() -> list[MenuEntry]:
    return [
        MenuItem("Alternar tema claro e escuro", Showcase.toggle_theme, icon="sun-moon", shortcut="Ctrl+D"),
        MenuItem("Abrir os temas", Showcase.open_themes, icon="palette", shortcut="Ctrl+,"),
        MenuItem("Ver os atalhos", Showcase.open_shortcuts, icon="keyboard", shortcut="Ctrl+/"),
        MenuItem("Ir para os ajustes", to="ajustes", icon="settings"),
        MenuItem("Recolher a barra lateral", Showcase.toggle_sidebar, icon="panel-left", shortcut="Ctrl+B"),
    ]


def palette(s: Showcase):
    items: list[MenuEntry] = [MenuLabel("Comandos"), *commands()]
    items.append(MenuLabel("Páginas"))
    items += [MenuItem(title, to=slug, icon=icon) for slug, (title, icon) in FIXED.items()]
    for group in GROUPS.values():
        if docs := ordered(group.key):
            items.append(MenuLabel(group.title))
            items += [MenuItem(d.name, to=d.slug, icon=group.icon) for d in docs]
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
    yield shortcuts_dialog(s)
    yield palette(s)
