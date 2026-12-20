"""Layout, content, overlay and chart gallery: all the newer components in one app.

uv run python examples/gallery_layout.py          # native window
uv run python examples/gallery_layout.py --web    # in the browser
"""

from datetime import datetime, timedelta

from ardor import (
    App,
    Banner,
    Button,
    ButtonGroup,
    Column,
    DescriptionList,
    Field,
    Fieldset,
    FileDrop,
    Grid,
    Input,
    InputGroup,
    Item,
    ItemGroup,
    RelativeTime,
    Resizable,
    Row,
    SearchButton,
    State,
    Text,
    ThemeToggle,
)
from ardor.components.charts import BarChart, LineChart, Sparkline
from ardor.components.content import (
    Alert,
    Avatar,
    Badge,
    Card,
    CardFooter,
    Code,
    Empty,
    Heading,
    Icon,
    Image,
    Kbd,
    Link,
    Markdown,
    Progress,
    Skeleton,
    Spinner,
    Stat,
    Stepper,
    Timeline,
)
from ardor.components.layout import (
    Accordion,
    AspectRatio,
    Breadcrumb,
    Carousel,
    Center,
    Collapsible,
    Header,
    NavGroup,
    NavigationMenu,
    NavItem,
    NavLink,
    Page,
    Scroll,
    Separator,
    Sidebar,
    SidebarTrigger,
    Spacer,
    Stack,
    StatusBar,
    Tabs,
    Toolbar,
)
from ardor.components.overlay import (
    CommandPalette,
    ContextMenu,
    Dialog,
    Drawer,
    DropdownMenu,
    HoverCard,
    Menubar,
    MenubarMenu,
    MenuItem,
    MenuSeparator,
    Popover,
    Sheet,
    Tooltip,
)

AVATAR_SRC = (
    "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='80' height='80'%3E"
    "%3Crect width='80' height='80' fill='%23999'/%3E%3Ccircle cx='40' cy='30' r='14' fill='%23fff'/%3E"
    "%3Crect x='20' y='50' width='40' height='22' rx='10' fill='%23fff'/%3E%3C/svg%3E"
)
IMAGE_SRC = (
    "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='320' height='160'%3E"
    "%3Crect width='320' height='160' fill='%23999'/%3E%3C/svg%3E"
)
TABS = [
    ("overview", "Overview"),
    ("layout", "Layout"),
    ("groups", "Groups"),
    ("content", "Content"),
    ("overlay", "Overlay"),
    ("charts", "Charts"),
    ("extras", "Extras"),
]

NAV_TAB = {"content": "content", "overlay": "overlay"}

MARKDOWN_DEMO = """## Release notes

Text with **bold**, *italic*, `code` and a [link](https://example.com).

- First item
- Second item

> A short quote.

```json
{"name": "ardor", "ok": true, "version": 1}
```
"""


class Gallery(State):
    tab: str = "overview"
    dialog_open: bool = False
    sheet_open: bool = False
    drawer_open: bool = False
    palette_open: bool = False
    split: tuple[float, ...] = (50.0, 50.0)
    collapsed: bool = False
    section_open: bool = True
    nav: str = "overview"
    route: str = "home"
    action: str = "none"
    step: int = 1
    slide: int = 0
    url: Field = Field("")
    sizes: tuple[float, ...] = (25.0, 50.0, 25.0)
    view_mode: str = "list"

    def picked(self, paths: tuple[str, ...]) -> None:
        self.action = f"{len(paths)} file(s)"

    def set_view(self, value: str) -> None:
        self.view_mode = value

    def toggle_sidebar(self) -> None:
        self.collapsed = not self.collapsed

    def pick_nav(self, value: str) -> None:
        self.nav = value
        self.route = value
        self.tab = NAV_TAB.get(value, "overview")

    def set_action(self, value: str) -> None:
        self.action = str(value)

    def go(self, value: str) -> None:
        self.route = str(value)

    def open_dialog(self) -> None:
        self.dialog_open = True

    def close_dialog(self) -> None:
        self.dialog_open = False

    def open_sheet(self) -> None:
        self.sheet_open = True

    def close_sheet(self) -> None:
        self.sheet_open = False

    def open_drawer(self) -> None:
        self.drawer_open = True

    def close_drawer(self) -> None:
        self.drawer_open = False

    def open_palette(self) -> None:
        self.palette_open = True

    def close_palette(self) -> None:
        self.palette_open = False

    def next_step(self) -> None:
        self.step = min(self.step + 1, 2)

    def prev_step(self) -> None:
        self.step = max(self.step - 1, 0)


def menu_items() -> list[MenuItem | MenuSeparator]:
    return [
        MenuItem("Copy", Gallery.set_action, value="copied", icon="copy", shortcut="ctrl+c"),
        MenuItem("Rename", Gallery.set_action, value="renamed", icon="edit", shortcut="F2"),
        MenuSeparator(),
        MenuItem("Delete", Gallery.set_action, value="deleted", icon="trash-2", destructive=True),
    ]


def header() -> Header:
    return Header(
        SidebarTrigger(Gallery.collapsed),
        Separator(orientation="vertical", height=4),
        Text("Gallery", weight="semibold"),
        Spacer(),
        SearchButton("Search...", on_click=Gallery.open_palette),
        Button(icon="maximize", on_click=Gallery.open_dialog, variant="ghost", tooltip="Dialog"),
        Button(icon="panel-right", on_click=Gallery.open_sheet, variant="ghost", tooltip="Panel"),
        ThemeToggle(),
    )


def sidebar(s: Gallery):
    with Sidebar(title="ardor", collapsed=s.collapsed):
        yield NavItem(
            "Overview",
            icon="layout-dashboard",
            active=s.nav == "overview",
            on_click=Gallery.pick_nav,
            value="overview",
        )
        yield NavItem(
            "Content",
            icon="file-text",
            active=s.nav == "content",
            on_click=Gallery.pick_nav,
            value="content",
        )
        yield NavItem(
            "Overlay",
            icon="layers",
            active=s.nav == "overlay",
            on_click=Gallery.pick_nav,
            value="overlay",
        )
        yield Spacer()
        yield NavItem(
            "Settings",
            icon="settings",
            active=s.nav == "settings",
            on_click=Gallery.pick_nav,
            value="settings",
        )


def overview(s: Gallery):
    yield Breadcrumb(
        [("Home", "home"), ("Gallery", "gallery"), ("Overview", "overview")],
        on_click=Gallery.go,
    )
    yield Heading("Overview", level=2)
    yield Alert("All good", "Layout, content and overlay in one place.", tone="success", icon="circle-check")
    with Row(gap=4, wrap=True):
        yield Stat("Users", 128, delta="+4%", tone="success")
        yield Stat("Latency", "42 ms", delta="-8%", tone="success")
        yield Stat("Errors", 3, delta="+2", tone="destructive")
    with Row(gap=2, wrap=True):
        for tone in ("default", "secondary", "outline", "success", "warning", "destructive", "info"):
            yield Badge(tone, tone=tone)
    with Row(gap=3, align="center", wrap=True):
        yield Avatar(name="Ana Souza")
        yield Avatar(src=AVATAR_SRC, name="Photo")
        yield Icon("star", size=20)
        yield Kbd("Ctrl+K")
        yield Spinner()
        yield Link("Documentation", href="https://example.com")
        yield Link("Change route", on_click=Gallery.go, value="content")
        yield Text(f"route: {s.route}", muted=True, size="sm")
    with Grid(cols=2, gap=4):
        with Card(title="Card", description="Title, description and a footer with actions."):
            yield Text("Card body.")
            with CardFooter():
                yield Button("Cancel", variant="ghost")
                yield Button("Save", on_click=Gallery.set_action, value="saved")
        with Card(title="Image"):
            yield Image(IMAGE_SRC, alt="Example image", height=24)
            yield Text("Image with object-fit cover.", muted=True, size="sm")


def layout_section(s: Gallery):
    yield Heading("Layout and content", level=2)
    yield Toolbar(
        Button("New", icon="plus", size="sm", variant="outline"),
        Separator(),
        Button("Edit", icon="edit", size="sm", variant="ghost"),
        label="Tools",
    )
    with Row(gap=4, align="center"):
        with Carousel(index=Gallery.slide, width=80, key="carousel"):
            for n in range(1, 6):
                with Card(pad=6), Center(height=32):
                    yield Text(str(n), size="4xl", weight="semibold")
        yield Text(f"Slide {s.slide + 1} of 5", muted=True, size="sm")
    frame = {"border": "1px solid var(--border)", "border_radius": "var(--radius)"}
    yield Resizable(
        Column(Text("Left panel"), Text(f"{s.split[0]:.0f}%", muted=True, size="sm"), pad=4),
        Column(Text("Right panel"), Text("Drag the divider or use the arrow keys.", muted=True, size="sm"), pad=4),
        sizes=Gallery.split,
        minimum=20,
        height=40,
        css=frame,
    )
    with Scroll(height=24, follow=True, pad=3, css=frame):
        for index in range(1, 13):
            yield Text(f"Log line {index}", size="sm")
    with Row(gap=3, align="center", wrap=True):
        yield Center(Text("Centered"), height=12, width=24)
        yield AspectRatio(Center(Text("16:9")), ratio=16 / 9, width=40)
        yield Stack(
            Avatar(name="Ana"),
            Badge("1", tone="destructive", css={"place_self": "start end", "translate": "40% -40%"}),
        )
        yield Row(Text("left"), Spacer(), Text("right"), width=40)
    with Accordion():
        yield Collapsible(Text("First section content."), title="First section", open=Gallery.section_open)
        yield Collapsible(Text("Second section content."), title="Second section")


def content_section(s: Gallery):
    yield Heading("Content and feedback", level=2)
    with Grid(cols=2, gap=4):
        yield Empty(
            Button("Create item", on_click=Gallery.set_action, value="created"),
            icon="inbox",
            title="Nothing here",
            description="Create the first item.",
        )
        yield Empty(icon="folder", title="Empty folder", description="No files.")
    yield Alert("Warning", "Disk almost full.", tone="warning", icon="alert-triangle")
    yield Progress(62)
    yield Skeleton(height=6)
    yield Timeline([("Check", "Server responded in 42 ms", "10:00"), ("Deploy", "Version 1.2", "10:05")])
    yield Stepper(["Account", ("Project", "Name and folder"), "Done"], current=s.step)
    with Row(gap=2):
        yield Button("Previous", on_click=Gallery.prev_step, variant="outline")
        yield Button("Next", on_click=Gallery.next_step)
    yield Code("def hello():\n    # say hi\n    return 'world', 42", lang="python")
    yield Markdown(MARKDOWN_DEMO)


def groups_section(s: Gallery):
    frame = {"border": "1px solid var(--border)", "border_radius": "var(--radius)"}
    yield Heading("Groups", level=2)
    with Row(gap=4, wrap=True, align="center"):
        with ButtonGroup(label="View"):
            for mode in ("list", "grid", "table"):
                yield Button(
                    mode.capitalize(),
                    variant="default" if s.view_mode == mode else "outline",
                    size="sm",
                    on_click=Gallery.set_view,
                    value=mode,
                )
        with ButtonGroup(orientation="vertical"):
            yield Button("Above", variant="outline", size="sm")
            yield Button("Below", variant="outline", size="sm")
    yield InputGroup(s.url, start="https://", end=Button("Copy", variant="ghost"), placeholder="ardor.dev", width=80)
    yield InputGroup(Field(""), icon="search", end=Kbd("/"), placeholder="Search", label="Search", width=80)
    with ItemGroup(width=96):
        yield Item(
            title="Ana Souza",
            description="Administrator",
            icon="user",
            variant="outline",
            actions=Button("Open", variant="outline", size="sm"),
        )
        yield Item(
            title="Bia Lima",
            description="Click the row.",
            media=Avatar(name="Bia Lima"),
            variant="muted",
            on_click=Gallery.set_action,
            value="Bia",
        )
        yield Item(title="Compact item", size="sm", variant="outline")
    yield Resizable(
        Column(Text("Navigation"), pad=4),
        Column(Text("Content"), Text(f"sizes {[round(n) for n in s.sizes]}", muted=True, size="sm"), pad=4),
        Column(Text("Details"), pad=4),
        sizes=Gallery.sizes,
        with_handle=True,
        height=32,
        css=frame,
    )


def navigation_menu() -> NavigationMenu:
    return NavigationMenu(
        [
            NavGroup(
                "Getting started",
                [
                    NavLink("Install", Gallery.set_action, "install", "uv add ardor and a window in 5 lines."),
                    NavLink("State", Gallery.set_action, "state", "Frozen State, one draft per event."),
                    NavLink("View", Gallery.set_action, "view", "Generators with with: Row, Column, Card."),
                    NavLink("Tests", Gallery.set_action, "tests", "Tester runs the app without a window."),
                ],
            ),
            NavGroup(
                "Components",
                [
                    NavLink("Forms", Gallery.set_action, "forms", "Input, Select, Slider...", icon="text-cursor"),
                    NavLink("Data", Gallery.set_action, "data", "Virtual Table, List, Tree, Log.", icon="table"),
                ],
            ),
            NavLink("Docs", Gallery.set_action, "docs"),
        ]
    )


def menubar() -> Menubar:
    return Menubar(
        MenubarMenu("File", menu_items()),
        MenubarMenu(
            "Edit",
            [
                MenuItem("Undo", Gallery.set_action, value="undid", shortcut="Ctrl+Z"),
                MenuItem("Redo", Gallery.set_action, value="redid", shortcut="Ctrl+Shift+Z"),
            ],
        ),
        MenubarMenu("View", [MenuItem("Full screen", Gallery.set_action, value="full screen", icon="maximize")]),
    )


def overlay_section(s: Gallery):
    yield Heading("Overlay", level=2)
    yield Text("Buttons and triggers open a dialog, panel, popover, menus and palette.")
    yield navigation_menu()
    yield menubar()
    with Row(gap=2, wrap=True, align="center"):
        yield Button("Open dialog", icon="maximize", on_click=Gallery.open_dialog)
        yield Button("Open panel", icon="panel-right", on_click=Gallery.open_sheet)
        yield Button("Open drawer", icon="panel-bottom", on_click=Gallery.open_drawer)
        yield Button("Open palette", icon="search", on_click=Gallery.open_palette)
        yield Popover(Text("Popover content."), trigger_text="Popover", trigger_icon="info")
        yield DropdownMenu("Actions", trigger_icon="settings", items=menu_items())
        yield Tooltip(Button("Hover me", variant="outline"), "This is a hint")
        with HoverCard(Button("@ardor", variant="link")), Row(gap=3, align="start"):
            yield Avatar(src=AVATAR_SRC, name="ardor")
            with Column(gap=1):
                yield Text("@ardor", weight="semibold", size="sm")
                yield Text("Desktop UI in Python with the shadcn look.", size="sm")
                yield Text("Since December 2026", muted=True, size="xs")
    yield ContextMenu(
        Card(title="Right click", description="Open the context menu in this area."),
        items=menu_items(),
    )
    yield Text(f"Last action: {s.action}", muted=True, size="sm")


def charts_section(s: Gallery):
    yield Heading("Charts", level=2)
    with Grid(cols=2, gap=4):
        with Card(title="Sparkline", description="Compact trend."):
            yield Sparkline([3, 5, 4, 7, 6, 9, 8, 11], label="Trend")
        with Card(title="Lines", description="Series with X axis labels."):
            yield LineChart(
                {"Revenue": (12, 18, 15, 22, 26), "Cost": (8, 10, 11, 12, 14)},
                labels=("Jan", "Feb", "Mar", "Apr", "May"),
            )
    with Card(title="Bars", description="Values per category."):
        yield BarChart([("A", 4), ("B", 7), ("C", 5), ("D", 9), ("E", 6)])


def extras_section(s: Gallery):
    yield Heading("Extras", level=2)
    for tone in ("info", "warning", "destructive"):
        yield Banner(
            f"Banner {tone}: maintenance at 10 pm.", tone=tone, icon="info", on_close=Gallery.set_action, value=tone
        )
    with Grid(cols=2, gap=6):
        with Fieldset(legend="Address", description="Where to deliver the order."):
            yield Input("", label="Street", placeholder="100 Main St")
            yield Input("", label="City", placeholder="Springfield")
        with Fieldset(legend="Billing", description="Disabled until the order is placed.", disabled=True):
            yield Input("", label="Card", placeholder="0000 0000 0000 0000")
        yield DescriptionList({"Name": "Ana Souza", "Plan": "Pro", "Since": "03/12/2024"})
        yield DescriptionList({"Name": "Ana Souza", "Plan": "Pro", "Since": "03/12/2024"}, orientation="vertical")
    now = datetime.now()
    with Row(gap=4):
        for ago in (timedelta(seconds=5), timedelta(minutes=3), timedelta(hours=5), timedelta(days=9)):
            yield RelativeTime(now - ago)
        yield RelativeTime(now + timedelta(days=2))
    yield FileDrop(on_pick=Gallery.picked, title="Choose files", description="PNG or JPG, up to 5 MB.", multiple=True)


def tab_body(s: Gallery):
    if s.tab == "layout":
        yield from layout_section(s)
    elif s.tab == "groups":
        yield from groups_section(s)
    elif s.tab == "content":
        yield from content_section(s)
    elif s.tab == "overlay":
        yield from overlay_section(s)
    elif s.tab == "charts":
        yield from charts_section(s)
    elif s.tab == "extras":
        yield from extras_section(s)
    else:
        yield from overview(s)


def modals(s: Gallery):
    yield Drawer(
        Text("Pull down, press Esc or click outside to close."),
        Button("Close", variant="outline", on_click=Gallery.close_drawer),
        open=Gallery.drawer_open,
        title="Drawer",
        description="Slides up from the bottom, like the shadcn Drawer.",
    )
    yield Dialog(
        Text("Dialog content. Close it with Esc, the backdrop or the button."),
        Row(
            Button("Cancel", variant="outline", on_click=Gallery.close_dialog),
            Button("Close", on_click=Gallery.close_dialog),
        ),
        open=Gallery.dialog_open,
        title="Dialog",
        description="Native modal window.",
    )
    yield Sheet(
        Text("Side panel content."),
        Button("Close panel", on_click=Gallery.close_sheet),
        open=Gallery.sheet_open,
        title="Panel",
        side="right",
    )
    yield CommandPalette(
        open=Gallery.palette_open,
        placeholder="Search commands...",
        items=[
            MenuItem("Open dialog", Gallery.open_dialog, icon="maximize"),
            MenuItem("Open panel", Gallery.open_sheet, icon="panel-right"),
            MenuItem("Go to home", Gallery.go, value="home", icon="layout-dashboard"),
            MenuItem("Close", Gallery.close_palette, icon="x"),
        ],
    )


def view(s: Gallery):
    with Column(gap=0, grow=True):
        with Row(gap=0, grow=True, align="stretch"):
            yield from sidebar(s)
            with Page(gap=6):
                yield header()
                with Tabs(value=Gallery.tab, tabs=TABS):
                    yield from tab_body(s)
        yield StatusBar(Text("Ready", size="sm"), Spacer(), Text(f"Action: {s.action}", size="sm"))
    yield from modals(s)


if __name__ == "__main__":
    App(Gallery(), view, title="Gallery", theme="light").run()
