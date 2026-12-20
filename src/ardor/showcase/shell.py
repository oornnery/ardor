"""The showcase frame: sidebar, header with search, themes (floating) and shortcuts (dialog), status bar."""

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
except PackageNotFoundError:  # running from source, not installed
    VERSION = "dev"
TOTAL = sum(len(g.names) for g in GROUPS.values())


def sidebar(s: Showcase):
    with Sidebar(title="ardor", subtitle=f"showcase · v{VERSION}", icon="flame", collapsed=s.collapsed):
        with SidebarGroup("General", key="fixed"):
            slug, (title, icon) = next(iter(FIXED.items()))
            yield NavItem(title, icon=icon, to=slug, key=slug)
        for group in GROUPS.values():
            docs = ordered(group.key)
            if not docs:
                continue
            with SidebarGroup(group.title, key=group.key):
                if s.collapsed:  # icons only: one per group, leading to its first page
                    here = DOCS.get(current_page())
                    yield NavItem(
                        group.title, icon=group.icon, to=docs[0].slug, active=bool(here and here.group == group.key)
                    )
                    continue
                for d in docs:
                    yield NavItem(d.name, to=d.slug, key=d.slug)
        with SidebarFooter():  # secondary navigation, pinned to the end (as in shadcn)
            yield NavItem("Shortcuts", icon="keyboard", on_click=Showcase.open_shortcuts, key="shortcuts")
            yield NavItem(FIXED["settings"][0], icon=FIXED["settings"][1], to="settings", key="settings")


def breadcrumb(here: str):
    if here in FIXED:
        return [("ardor", "home"), (FIXED[here][0], here)]
    doc = DOCS[here]
    group = GROUPS[doc.group]
    return [("ardor", "home"), (group.title, ordered(doc.group)[0].slug), (doc.name, here)]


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
            tooltip="Themes (Ctrl+,)",
            open=Showcase.themes_open,
            key="themes",
        ),
        Column(gap=4),
    ):
        yield Appearance(Showcase.look, heading=False)
        with Row(gap=1):
            for token in SWATCHES:
                yield from swatch(token)
        yield Button("Reset to default", variant="outline", size="sm", icon="rotate-ccw", on_click=Showcase.reset_look)


def header(s: Showcase):
    with Header():
        yield SidebarTrigger(Showcase.collapsed)
        yield Separator(orientation="vertical", height=4)
        yield Breadcrumb(breadcrumb(current_page()), to=True)
        yield Spacer()
        yield SearchButton("Search components...")
        yield Button(
            icon="sun-moon",
            variant="ghost",
            size="sm",
            tooltip="Light/dark theme (Ctrl+D)",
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
        title="Keyboard shortcuts",
        description="The Ctrl and Alt ones work even with a field focused.",
        width="44rem",
        key="shortcuts-dialog",
    ):
        yield Shortcuts(groups)
        yield prose('In your app: `App(keys={"ctrl+b": State.method})`.')


def commands() -> list[MenuEntry]:
    return [
        MenuItem("Toggle light and dark theme", Showcase.toggle_theme, icon="sun-moon", shortcut="Ctrl+D"),
        MenuItem("Open the themes", Showcase.open_themes, icon="palette", shortcut="Ctrl+,"),
        MenuItem("See the shortcuts", Showcase.open_shortcuts, icon="keyboard", shortcut="Ctrl+/"),
        MenuItem("Go to settings", to="settings", icon="settings"),
        MenuItem("Collapse the sidebar", Showcase.toggle_sidebar, icon="panel-left", shortcut="Ctrl+B"),
    ]


def palette(s: Showcase):
    items: list[MenuEntry] = [MenuLabel("Commands"), *commands()]
    items.append(MenuLabel("Pages"))
    items += [MenuItem(title, to=slug, icon=icon) for slug, (title, icon) in FIXED.items()]
    for group in GROUPS.values():
        if docs := ordered(group.key):
            items.append(MenuLabel(group.title))
            items += [MenuItem(d.name, to=d.slug, icon=group.icon) for d in docs]
    yield CommandPalette(open=Showcase.palette, placeholder="Search components and actions...", items=items)


def status(s: Showcase):
    with StatusBar():
        yield Text(f"{len(DOCS)} of {TOTAL} components documented", size="xs", muted=True)
        yield Spacer()
        yield Badge("Ctrl+K search", tone="outline")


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
