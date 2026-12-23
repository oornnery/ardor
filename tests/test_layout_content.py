"""Layout, content, overlay and charts: state binding, events with a value and escaped SVG."""

import pytest

from ardor import App, Button, Outlet, Row, State, Text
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
    Progress,
    Skeleton,
    Spinner,
    Stat,
    Stepper,
    Timeline,
)
from ardor.components.layout import (
    Accordion,
    AppShell,
    AspectRatio,
    BottomNav,
    Breadcrumb,
    Center,
    Collapsible,
    Fit,
    Grid,
    Header,
    NavItem,
    Page,
    Scroll,
    Separator,
    Sidebar,
    SidebarInset,
    SidebarTrigger,
    Spacer,
    Stack,
    Tabs,
    Toolbar,
)
from ardor.components.overlay import (
    CommandPalette,
    ContextMenu,
    Dialog,
    DropdownMenu,
    MenuItem,
    MenuSeparator,
    Popover,
    Sheet,
    Tooltip,
)
from ardor.testing import Tester


class Demo(State):
    tab: str = "overview"
    open_dialog: bool = False
    panel_open: bool = False
    palette_open: bool = False
    open_section: bool = False
    sidebar_collapsed: bool = False
    route: str = ""
    action: str = ""
    picked: str = ""

    def go(self, value: str) -> None:
        self.route = str(value)

    def set_action(self, value: str) -> None:
        self.action = str(value)

    def set_tab(self, tab: str) -> None:
        self.tab = str(tab)

    def pick(self, value: str) -> None:
        self.picked = str(value)

    def ping(self) -> None:
        self.picked = "ping"

    def show_dialog(self) -> None:
        self.open_dialog = True

    def toggle_side(self) -> None:
        self.sidebar_collapsed = not self.sidebar_collapsed


def test_fit_orders_children_by_width_and_validates():
    def view(s: Demo):
        yield Fit({600: Text("largo"), 0: Text("estreito")}, key="fit")

    t = Tester(App(Demo(), view))
    assert t.find("fit").props["at"] == [0.0, 600.0]
    assert [c.props["text"] for c in t.find("fit").children] == ["estreito", "largo"]
    with pytest.raises(ValueError, match="at least one"):
        Fit({})
    with pytest.raises(ValueError, match="negative"):
        Fit({-1: Text("a")})


def test_tabs_binding_writes_state_and_swaps_body():
    def view(s: Demo):
        yield Tabs(
            Text(f"corpo-{s.tab}"),
            value=Demo.tab,
            tabs=[("overview", "Overview"), ("settings", "Settings")],
            key="tabs",
        )

    t = Tester(App(Demo(), view))
    assert "corpo-overview" in t.texts()
    assert t.find("tabs").props["tabs"] == [["overview", "Overview"], ["settings", "Settings"]]
    t.change("tabs", "settings")
    assert t.state.tab == "settings"
    assert "corpo-settings" in t.texts()


def test_tabs_change_handler_receives_tab_id():
    def view(s: Demo):
        yield Tabs(Text(s.tab), value=s.tab, tabs=[("a", "A"), ("b", "B")], on_change=Demo.set_tab, key="tabs")

    t = Tester(App(Demo(), view))
    t.change("tabs", "b")
    assert t.state.tab == "b"


def test_dialog_binding_writes_open_false_when_closed():
    def view(s: Demo):
        yield Dialog(Text("Dentro"), open=Demo.open_dialog, title="Config", key="dlg")

    t = Tester(App(Demo(open_dialog=True), view))
    assert t.find("dlg").props["open"] is True
    t.change("dlg", False)
    assert t.state.open_dialog is False
    assert t.find("dlg").props["open"] is False
    t.session.submit(t.session.apply_handler, Demo.show_dialog)
    t.settle()
    assert t.state.open_dialog is True
    assert t.find("dlg").props["open"] is True


def test_sheet_binding_and_side():
    def view(s: Demo):
        yield Sheet(Text("panel"), open=Demo.panel_open, side="left", title="Panel", key="sheet")

    t = Tester(App(Demo(panel_open=True), view))
    assert t.find("sheet").props["open"] is True
    assert t.find("sheet").props["side"] == "left"
    t.change("sheet", False)
    assert t.state.panel_open is False


def test_command_palette_binding_and_item_value():
    items = [
        MenuItem("Open", Demo.set_action, value="open", icon="folder"),
        MenuSeparator(),
        MenuItem("Delete", Demo.set_action, value="delete", destructive=True),
    ]

    def view(s: Demo):
        yield CommandPalette(open=Demo.palette_open, items=items, key="palette")

    t = Tester(App(Demo(palette_open=True), view))
    node = t.find("palette")
    assert node.props["open"] is True
    assert node.props["items"][0]["text"] == "Open"
    assert node.props["items"][0]["icon"]  # inner SVG, not the icon name
    assert node.props["items"][1]["sep"] is True
    t.send("palette", "item:2")
    assert t.state.action == "delete"
    t.change("palette", False)
    assert t.state.palette_open is False


def test_dropdown_menu_items_dispatch_value_and_plain_handler():
    def view(s: Demo):
        yield DropdownMenu(
            "Actions",
            items=[
                MenuItem("Copiar", Demo.set_action, value="copiar", icon="copy", shortcut="Ctrl+C"),
                MenuSeparator(),
                MenuItem("Ping", Demo.ping),
            ],
            key="menu",
        )

    t = Tester(App(Demo(), view))
    node = t.find("menu")
    assert node.props["trigger"] == "Actions"
    assert node.props["items"][0]["shortcut"] == "Ctrl+C"
    assert node.props["items"][0]["icon"]
    assert "item:0" in node.events
    assert "item:2" in node.events
    assert "item:1" not in node.events  # a separator has no handler
    t.send("menu", "item:0")
    assert t.state.action == "copiar"
    t.send("menu", "item:2")
    assert t.state.picked == "ping"


def test_context_menu_keeps_children_and_dispatches_value():
    def view(s: Demo):
        yield ContextMenu(
            Text("Clique direito"),
            items=[MenuItem("Renomear", Demo.set_action, value="renomear")],
            key="ctx",
        )

    t = Tester(App(Demo(), view))
    assert "Clique direito" in t.texts()
    t.send("ctx", "item:0")
    assert t.state.action == "renomear"


def test_breadcrumb_click_sends_value():
    def view(s: Demo):
        yield Breadcrumb(
            [("Home", "home"), ("Servers", "servers"), ("Current", "now")],
            on_click=Demo.go,
            key="crumb",
        )

    t = Tester(App(Demo(), view))
    assert t.find("crumb").props["items"][0] == ["Home", "home"]
    t.send("crumb", "click", "servers")
    assert t.state.route == "servers"


def test_nav_item_click_uses_value_and_active_marks_page():
    def view(s: Demo):
        yield NavItem(
            "Overview",
            icon="layout-dashboard",
            active=True,
            on_click=Demo.go,
            value="overview",
            key="nav",
        )

    t = Tester(App(Demo(), view))
    node = t.find("nav")
    assert node.props["active"] is True
    assert node.props["icon"]
    t.send("nav", "click")
    assert t.state.route == "overview"


def test_collapsible_open_binding():
    def view(s: Demo):
        yield Collapsible(Text("segredo"), title="Detalhes", open=Demo.open_section, key="sec")

    t = Tester(App(Demo(), view))
    assert t.find("sec").props["open"] is False
    t.change("sec", True)
    assert t.state.open_section is True
    assert t.find("sec").props["open"] is True


def test_charts_generate_svg_with_escaped_labels():
    def view(s: Demo):
        yield Sparkline([1, 3, 2], key="spark")
        yield LineChart({"Receita <b>": (1, 4, 2)}, labels=("Jan", "<script>x</script>"), key="line")
        yield BarChart([("<img src=x>", 3), ("ok", 5)], key="bar")

    t = Tester(App(Demo(), view))
    spark = t.find("spark").props["svg"]
    assert spark.startswith("<svg")
    assert "<polyline" in spark
    assert "var(--chart-1)" in spark
    line = t.find("line").props["svg"]
    assert "&lt;script&gt;x&lt;/script&gt;" in line
    assert "<script>" not in line
    assert "Receita &lt;b&gt;" in line
    assert "var(--chart-1)" in line
    bar = t.find("bar").props["svg"]
    assert "&lt;img src=x&gt;" in bar
    assert "<img" not in bar
    assert "<rect" in bar
    assert t.find("bar").props["chart"] == "bar"


def test_chart_rejects_non_numeric_values():
    with pytest.raises(ValueError, match="finite"):
        Sparkline([1, float("nan")])
    with pytest.raises(ValueError, match="number"):
        BarChart([("x", "not a number")])


def test_link_rejects_javascript_href():
    with pytest.raises(ValueError, match="unsafe"):
        Link("perigo", href="javascript:alert(1)")


def test_content_components_render_props():
    def view(s: Demo):
        with Card(title="Card", description="desc", key="card"):
            yield Heading("Title", level=2, key="h")
            yield Badge("New", tone="success", key="badge")
            yield Stat("Total", 42, delta="+4%", tone="success", key="stat")
            with CardFooter():
                yield Button("Ok")
        yield Avatar(name="Ana Souza", key="avatar")
        yield Icon("search", size=20, key="icon")
        yield Progress(key="prog")
        yield Progress(40, key="prog2")
        yield Link("externo", href="https://example.com", key="link")
        yield Image("data:image/png;base64,AAAA", alt="img", fit="contain", key="img")
        yield Alert("Notice", "text", tone="warning", icon="alert-triangle", key="alert")
        yield Empty(Button("Create"), icon="inbox", title="Nothing here", description="empty", key="empty")
        yield Timeline([("Deploy", "ok", "10:00")], key="tl")
        yield Stepper(["Um", "Dois"], current=1, key="steps")
        yield Code("x = 1", key="code")
        yield Kbd("Ctrl+K", key="kbd")
        yield Skeleton(width=10, key="skel")
        yield Spinner(key="spin")

    t = Tester(App(Demo(), view))
    assert t.find("card").props["title"] == "Card"
    assert t.find("h").props["level"] == 2
    assert t.find("badge").props["tone"] == "success"
    assert t.find("stat").props["value"] == "42"
    assert t.find("avatar").props["initials"] == "AS"
    assert t.find("icon").props["size"] == 20
    assert t.find("prog").props["indeterminate"] is True
    assert t.find("prog2").props["value"] == 40
    assert t.find("link").props["href"] == "https://example.com"
    assert t.find("img").props["fit"] == "contain"
    assert t.find("alert").props["tone"] == "warning"
    assert t.find("empty").props["title"] == "Nothing here"
    assert t.find("tl").props["items"] == [["Deploy", "ok", "10:00"]]
    assert t.find("steps").props["current"] == 1
    assert "x = 1" in t.texts()
    assert "Ctrl+K" in t.texts()


def test_layout_components_render_and_sidebar_toggle():
    def view(s: Demo):
        with Page(key="page"):
            yield Header("Title", Button("Action"), key="header")
            yield Toolbar(Button("B"), Separator(), Button("C"), label="Ferramentas", key="toolbar")
            yield Breadcrumb([("Home", "home"), ("Current", "now")], on_click=Demo.go, key="crumb")
            yield SidebarTrigger(Demo.sidebar_collapsed, key="trigger")
            with Sidebar(title="Menu", collapsed=True, key="side"):
                yield NavItem("Item", icon="settings", key="nav")
            yield Scroll(Text("linha"), follow=True, key="scroll")
            yield Collapsible(Text("body"), title="Section", open=True, key="sec")
            with Accordion(key="acc"):
                yield Collapsible(Text("x"), title="Um")
            yield AspectRatio(Text("a"), key="aspect")
            yield Center(Text("centro"), key="center")
            yield Row(Text("esq"), Spacer(), Text("dir"), key="row")
            yield Stack(Text("a"), key="stack")
            yield Separator(label="ou", key="sep")

    t = Tester(App(Demo(), view))
    assert t.find("page").kind == "page"
    assert t.find("header").props["title"] == "Title"
    assert t.find("toolbar").props["label"] == "Ferramentas"
    assert t.find("side").props["collapsed"] is True
    assert t.find("scroll").props["follow"] is True
    assert t.find("sep").props["label"] == "ou"
    assert t.find("aspect").props["ratio"] == 16 / 9
    assert t.find("trigger").props["collapsed"] is False
    assert t.find("trigger").props["icon"].startswith("<")
    t.send("trigger", "change", True)
    assert t.state.sidebar_collapsed is True
    t.send("trigger", "change", False)
    assert t.state.sidebar_collapsed is False


def test_the_sidebar_brand_opens_a_menu():
    def view(s: Demo):
        with AppShell(key="shell"):
            yield Sidebar(title="Menu", menu=[MenuItem("Settings", Demo.go, value="settings")], key="side")
            yield Sidebar(title="Plain", key="plain")
            yield SidebarInset(Text("content"), key="panel")

    t = Tester(App(Demo(), view))
    assert "Settings" in str(t.find("side").props["menu"])
    assert t.find("plain").props.get("menu") is None
    t.send("side", "item:0")
    assert t.state.route == "settings"


def test_page_carries_the_current_route_so_the_renderer_scrolls_to_top():
    def home(s: Demo):
        yield Text("start")

    def view(s: Demo):
        with Page(key="page"):
            yield Outlet()

    t = Tester(App(Demo(), pages={"a": home, "b": home}, layout=view, start="a"))
    assert t.find("page").props["route"] == "a"
    t.navigate("b")
    assert t.find("page").props["route"] == "b"
    t.close()


def test_popover_tooltip_and_empty_icon_props():
    t = Tester(
        App(
            Demo(),
            lambda s: [
                Popover(Text("content"), trigger_text="Open", trigger_icon="info", key="pop"),
                Tooltip(Button("Save"), "Hint", key="tip"),
                DropdownMenu("", trigger_icon="settings", items=[], key="dmenu"),
            ],
        )
    )
    assert t.find("pop").props["trigger_text"] == "Open"
    assert t.find("pop").props["trigger_icon"]
    assert t.find("tip").props["text"] == "Hint"
    assert t.find("dmenu").props["trigger_icon"]


def test_popover_open_is_controlled_when_given():
    class P(State):
        shown: bool = False

    def view(s: P):
        yield Popover(Text("x"), trigger_icon="palette", open=P.shown, variant="ghost", key="pop")
        yield Popover(Text("y"), trigger_text="Solto", key="free")

    t = Tester(App(P(), view))
    assert t.find("pop").props["open"] is False
    t.send("pop", "change", True)
    assert t.state.shown is True
    assert "open" not in t.find("free").props
    assert "change" not in t.find("free").events
    t.close()


def test_tooltip_side_is_validated():
    assert Tooltip(Button("x"), "dica", side="left").props["side"] == "left"
    with pytest.raises(ValueError, match="side"):
        Tooltip(Button("x"), "dica", side="middle")


def test_popover_and_dropdown_placement_is_validated():
    assert Popover(trigger_text="x", side="right", align="end").props["side"] == "right"
    assert DropdownMenu("x", align="end").props["align"] == "end"
    with pytest.raises(ValueError, match="align"):
        Popover(trigger_text="x", align="middle")
    with pytest.raises(ValueError, match="side"):
        DropdownMenu("x", side="up")


def test_bottom_nav_has_a_name_and_the_trigger_takes_its_text_as_name() -> None:
    nav = BottomNav(NavItem("Home", icon="house"), SidebarTrigger(False, text="More", icon="menu"))
    trigger = nav.children[1]
    assert nav.props["label"] == "Main pages"
    assert (trigger.props["text"], trigger.props["label"]) == ("More", "More")
    assert trigger.props["icon"] != SidebarTrigger(False).props["icon"]
    assert SidebarTrigger(False).props["label"] == "Collapse sidebar"


def test_grid_sends_its_narrow_columns() -> None:
    assert Grid(cols=4, narrow=2).props["narrow"] == 2
    assert Grid(cols=4).props.get("narrow") is None
