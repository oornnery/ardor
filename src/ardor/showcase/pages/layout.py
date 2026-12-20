"""Layout, part 1: Row, Column, Grid, Stack, Center, Spacer, Page, PageHeader, Sidebar, NavItem and Resizable."""

from __future__ import annotations

from ardor import (
    Avatar,
    Badge,
    Button,
    Card,
    Center,
    Column,
    Field,
    Grid,
    Header,
    Heading,
    Icon,
    Image,
    Input,
    NavItem,
    Page,
    PageHeader,
    Resizable,
    Row,
    ScrollEvent,
    Separator,
    Sidebar,
    SidebarFooter,
    SidebarGroup,
    SidebarTrigger,
    SidePanel,
    Slider,
    Spacer,
    Span,
    Stack,
    Stat,
    State,
    Text,
    toast,
)

from ..kit import demo, page
from ..registry import docs
from ._media import PHOTO


class LayoutState(State):
    sizes: tuple[float, ...] = (22.0, 56.0, 22.0)
    vsizes: tuple[float, ...] = (65.0, 35.0)
    stack_at: float = 30
    side_w: int = 220
    collapsed: bool = False
    nav: str = "Inbox"
    unread: int = 3
    back_clicks: int = 0
    tab: str = "overview"
    tab_inner: str = "profile"
    tab_line: str = "account"
    tab_vert: str = "general"
    slide_auto: int = 0
    open_a: bool = True
    open_b: bool = False
    open_c: bool = False
    section: bool = True
    slide: int = 0
    slide_loop: int = 0
    crumb: str = "Projects"
    bold: bool = False
    italic: bool = False
    align: str | None = "left"
    lines: tuple[str, ...] = ("Server started on port 8000", "Connected to the database")
    following: bool = True
    status_clicks: int = 0
    menu_pick: str = ""
    email: Field = Field()

    def pick_nav(self, value: str) -> None:
        self.nav = value

    def read_one(self) -> None:
        self.unread = max(0, self.unread - 1)

    def go_back(self) -> None:
        self.back_clicks += 1
        toast("Going back to Accounts")

    def pick_crumb(self, value: str) -> None:
        self.crumb = value

    def add_line(self) -> None:
        self.lines = (*self.lines, f"Request {len(self.lines) - 1} served in {12 + len(self.lines) * 3} ms")

    def clear_lines(self) -> None:
        self.lines = ()

    def watch_scroll(self, pos: ScrollEvent) -> None:
        self.following = pos.at_bottom

    def notify(self, text: str) -> None:
        toast(text)

    def sign_in(self) -> None:
        toast("Signed in", description=self.email.value or "no email", tone="success")

    def pick_menu(self, value: str) -> None:
        self.menu_pick = value


# ---------------------------------------------------------------- Row


def row_basic():
    with Row(gap=3):
        yield Avatar(name="Ann Smith")
        yield Text("Ann Smith", weight="medium")
        yield Badge("Admin", tone="secondary")


def row_between(s):
    with Row(justify="between", width="100%"):
        yield Text("Pro plan", weight="medium")
        yield Button("Change plan", size="sm", variant="outline", on_click=LayoutState.notify, value="Plan changed")


def row_align():
    with Row(gap=3, align="start"):
        yield Avatar(name="Ben Lee")
        with Column(gap=0):
            yield Text("Ben Lee", weight="medium")
            yield Text("ben@example.com", muted=True, size="sm")


def row_wrap():
    with Row(wrap=True, gap=2):
        for tag in ("python", "desktop", "shadcn", "webview", "state", "components", "themes", "shortcuts"):
            yield Badge(tag, tone="secondary")


@docs("layout", "Row")
def row_page(s):
    yield page(
        "Row",
        "Children side by side. When they do not fit, they wrap to a new line with `wrap`.",
        demo(row_basic, "Default", "`gap` uses the scale where 4 = 1rem; children are centered vertically."),
        demo(
            row_between,
            "Distribute",
            '`justify="between"` pushes the first child to one side and the last to the other.',
            width=26,
        ),
        demo(row_align, "Align to the top", '`align="start"` pins the children to the top instead of centering them.'),
        demo(row_wrap, "Line wrap", "With `wrap=True` what does not fit moves to the next line.", width=20),
        props={
            "gap": 'Space between children: a number on the scale (4 = 1rem) or CSS (`"12px"`).',
            "wrap": "Wraps to a new line when the children do not fit.",
            "align": "Alignment on the cross axis: `start`, `center`, `end`, `stretch`, `baseline`.",
            "justify": "Distribution on the main axis: `start`, `center`, `end`, `between`, `around`, `evenly`.",
            "grow": "Takes the free space of the parent.",
            "pad": "Inner padding, on the same scale as `gap`.",
        },
    )


# ---------------------------------------------------------------- Column


def column_basic(s):
    with Column(gap=2):
        yield Text("Sign in", weight="semibold", size="lg")
        yield Input(s.layout.email, placeholder="Email", on_submit=LayoutState.sign_in)
        yield Input("", placeholder="Password", type="password", on_submit=LayoutState.sign_in)
        yield Button("Continue", variant="primary", on_click=LayoutState.sign_in)


def column_align():
    with Column(gap=1, align="center"):
        yield Avatar(name="Cara Dunn")
        yield Text("Cara Dunn", weight="medium")
        yield Text("Data engineer", muted=True, size="sm")


def column_gap():
    with Row(gap=8, align="start"):
        with Column(gap=1):
            yield Badge("gap=1", tone="outline")
            yield Badge("Draft", tone="secondary")
            yield Badge("Review", tone="secondary")
        with Column(gap=4):
            yield Badge("gap=4", tone="outline")
            yield Badge("Draft", tone="secondary")
            yield Badge("Review", tone="secondary")


@docs("layout", "Column")
def column_page(s):
    yield page(
        "Column",
        "Children stacked, one per line. The most used container in the lib.",
        demo(column_basic, "Default", width=18),
        demo(column_align, "Center", '`align="center"` centers the children horizontally.'),
        demo(column_gap, "Spacing", "`gap` controls the distance between children."),
        props={
            "gap": "Space between children: a number on the scale (4 = 1rem) or CSS.",
            "align": "Horizontal alignment of the children: `start`, `center`, `end`, `stretch`.",
            "justify": "Vertical distribution, when the column has its own height.",
            "grow": "Takes the free space of the parent.",
            "pad": "Inner padding, on the same scale as `gap`.",
            "width": 'Width: a number on the scale or CSS (`"100%"`).',
        },
    )


# ---------------------------------------------------------------- Grid


def grid_cols():
    with Grid(cols=3, gap=3):
        yield Stat("Revenue", "$48.2k", delta="+12%", tone="success")
        yield Stat("Orders", "1,284", delta="+4%", tone="success")
        yield Stat("Returns", "37", delta="-8%", tone="destructive")


def grid_template():
    with Grid(cols="7rem 1fr", gap=3, align="center"):
        yield Text("Name", muted=True, size="sm")
        yield Input("Ann Smith")
        yield Text("Email", muted=True, size="sm")
        yield Input("ann@example.com")
        yield Text("Role", muted=True, size="sm")
        yield Input("Engineer")


def grid_min_cell():
    with Grid(min_cell=44, gap=3):
        for name, role in (("Ann", "Design"), ("Ben", "Backend"), ("Cara", "Data"), ("Dan", "Mobile")):
            with Card(title=name, description=role):
                yield Badge("active", tone="success", dot=True)


def grid_span():
    with Grid(cols=3, gap=3):
        yield Span(Card(Text("Visits per day", muted=True), title="Traffic"), cols=2)
        yield Card(Text("12 open", muted=True), title="Tickets")
        yield Card(Text("98.7%", muted=True), title="Uptime")
        yield Span(Card(Text("Updated 3 min ago", muted=True), title="Summary"), cols=2)


@docs("layout", "Grid")
def grid_page(s):
    yield page(
        "Grid",
        "A grid of cells. Equal columns, a CSS template or as many as fit the width.",
        demo(grid_cols, "Equal columns", "`cols=3` splits the width into three equal parts.", width=44),
        demo(
            grid_template,
            "CSS template",
            '`cols="7rem 1fr"` fixes the first column: the way to align labels and fields.',
            width=30,
        ),
        demo(
            grid_min_cell,
            "As many as fit",
            "`min_cell=44` (11rem) creates columns while they fit; the grid adapts to the width.",
            width=44,
        ),
        demo(grid_span, "Larger cell", "`Span(child, cols=2)` takes two columns.", width=44),
        props={
            "cols": 'Number of equal columns, or a CSS template (`"240px 1fr"`).',
            "min_cell": "Minimum width of each cell; creates as many columns as fit.",
            "gap": "Space between cells (default 4 = 1rem).",
            "align": "Vertical alignment of the cells.",
        },
        also=("Span",),
    )


# ---------------------------------------------------------------- Stack


def stack_avatar():
    with Stack(width=12, height=12):
        yield Avatar(name="Ann Smith", css={"width": "3rem", "height": "3rem"})
        yield Badge(
            dot="success", tone="outline", css={"align-self": "end", "justify-self": "end", "padding": "0.15rem"}
        )


def stack_overlay():
    with Stack(width=64, css={"border-radius": "0.5rem", "overflow": "hidden"}):
        yield Image(PHOTO, alt="Mountains at dusk", height=40)
        yield Badge("New", css={"align-self": "start", "justify-self": "start", "margin": "0.5rem"})
        yield Text("Rocky Ridge", weight="medium", css={"align-self": "end", "padding": "0.75rem", "color": "white"})


@docs("layout", "Stack")
def stack_page(s):
    yield page(
        "Stack",
        "Children stacked in the same place, one over another: badges, captions and overlays.",
        demo(stack_avatar, "Corner badge", "Each child positions itself with `align-self` and `justify-self`."),
        demo(stack_overlay, "Caption over image", "The last child stays on top."),
        props={
            "width": "Stack width: a number on the scale or CSS.",
            "height": "Stack height: a number on the scale or CSS.",
            "css": "Extra styles, such as `border-radius` and `overflow`.",
        },
    )


# ---------------------------------------------------------------- Center


def center_basic():
    with Center(width=80, height=32, css={"border": "1px dashed var(--border)", "border-radius": "0.5rem"}):
        yield Text("Centered on both axes", muted=True)


def center_loading():
    with Center(width=80, height=32, gap=3):
        yield Icon("cloud-off", size=28)
        yield Text("No connection", weight="medium")


@docs("layout", "Center")
def center_page(s):
    yield page(
        "Center",
        "Centers the children horizontally and vertically inside the space it has.",
        demo(
            center_basic,
            "Default",
            "Give it `width` and `height` (or let the parent do it) so it has something to center in.",
        ),
        demo(center_loading, "Screen state", "Several children stay together, all centered."),
        props={
            "gap": "Space between children.",
            "width": "Width: a number on the scale or CSS.",
            "height": "Height: a number on the scale or CSS.",
            "grow": "Takes the free space of the parent.",
        },
    )


# ---------------------------------------------------------------- Spacer


def spacer_basic(s):
    with Row(width="100%"):
        yield Text("ardor", weight="semibold")
        yield Spacer()
        yield Button("Sign in", variant="ghost", size="sm", on_click=LayoutState.notify, value="Signing in")
        yield Button("Create account", size="sm", on_click=LayoutState.notify, value="Account created")


def spacer_column():
    with Column(height=40, width="100%"):
        yield Text("Order summary", weight="medium")
        yield Text("3 items · free shipping", muted=True, size="sm")
        yield Spacer()
        yield Button("Check out", variant="primary")


@docs("layout", "Spacer")
def spacer_page(s):
    yield page(
        "Spacer",
        "Takes all the free space and pushes what comes after to the end of the row or column.",
        demo(
            spacer_basic,
            "In a row",
            "What comes before the `Spacer` stays on the left; what comes after, on the right.",
            width=30,
        ),
        demo(spacer_column, "In a column", "In a column with a height, the button goes to the bottom.", width=22),
        props={"grow": "Spacer already grows by itself; `grow` applies to the other components."},
    )


# ---------------------------------------------------------------- Page

FRAME = {"border": "1px solid var(--border)", "border-radius": "0.5rem", "overflow": "hidden"}
PAGE_FRAME = {**FRAME, "overflow": "auto"}  # the Page scrolls by itself


def page_basic():
    with Page(height=56, width="100%", css=PAGE_FRAME):
        yield Heading("Monthly report", level=3)
        for week in range(1, 7):
            yield Card(Text(f"{week * 38} orders closed", muted=True), title=f"Week {week}")


def page_pad():
    with Page(height=28, width="100%", css=PAGE_FRAME, pad=2, gap=2):
        yield Text("Tight padding: pad=2", weight="medium")
        yield Text("Useful in narrow panels or dense lists.", muted=True, size="sm")


@docs("layout", "Page")
def page_page(s):
    yield page(
        "Page",
        "The main area of the app: takes the remaining space and scrolls by itself when the content is larger.",
        demo(
            page_basic,
            "With scrolling",
            "Scroll the content: only the `Page` scrolls, the rest of the window stays still.",
            width=34,
        ),
        demo(page_pad, "Padding", "`pad` (default 6 = 1.5rem) and `gap` adjust the spacing.", width=34),
        props={
            "pad": "Inner padding (default 6 = 1.5rem).",
            "gap": "Space between children (default 4 = 1rem).",
        },
    )


# ---------------------------------------------------------------- PageHeader


def pageheader_basic(s):
    yield PageHeader(
        "Accounts",
        Button("New account", icon="plus", on_click=LayoutState.notify, value="Account created"),
        description="Extensions, trunks and queues of your exchange.",
    )


def pageheader_actions():
    yield PageHeader(
        "Sales report",
        Button("Export", variant="outline", icon="download"),
        Button("Share", icon="share-2"),
        description="January to March 2026.",
    )


def pageheader_back(s):
    yield PageHeader(
        "Account 4021",
        Badge("Active", tone="success"),
        description="Opened on 03/12/2025, Pro plan.",
        back="Accounts",
        on_back=LayoutState.go_back,
    )
    yield Text(f"Back clicks: {s.layout.back_clicks}", muted=True, size="sm")


@docs("layout", "PageHeader")
def page_header_page(s):
    yield page(
        "PageHeader",
        "A page header: title, description and the screen actions on the right.",
        demo(pageheader_basic, "Default", width=44),
        demo(pageheader_actions, "Several actions", "Children go to the right, in the order they appear.", width=44),
        demo(
            pageheader_back,
            "With back",
            "`back` shows the link above the title and `on_back` handles the click.",
            width=44,
        ),
        props={
            "title": "The page title.",
            "description": "A supporting line under the title.",
            "back": "Label of the back link, above the title.",
            "on_back": "Handler called when back is clicked.",
        },
    )


# ---------------------------------------------------------------- Sidebar


def sidebar_basic(s):
    with Row(height=72, width="100%", css=FRAME):
        with Sidebar(
            title="Ardor", subtitle="Pro plan", icon="layers",
            collapsed=s.layout.collapsed,
        ):  # fmt: skip
            with SidebarGroup("Platform"):
                yield NavItem(
                    "Inbox",
                    icon="inbox",
                    active=s.layout.nav == "Inbox",
                    on_click=LayoutState.pick_nav,
                    value="Inbox",
                )
                yield NavItem(
                    "Sent",
                    icon="send",
                    active=s.layout.nav == "Sent",
                    on_click=LayoutState.pick_nav,
                    value="Sent",
                )
                yield NavItem(
                    "Drafts",
                    icon="file-pen",
                    active=s.layout.nav == "Drafts",
                    on_click=LayoutState.pick_nav,
                    value="Drafts",
                )
            with SidebarFooter():
                yield NavItem(
                    "Settings",
                    icon="settings",
                    active=s.layout.nav == "Settings",
                    on_click=LayoutState.pick_nav,
                    value="Settings",
                )
        with Column(gap=0, grow=True):
            with Header():
                yield SidebarTrigger(LayoutState.collapsed)
                yield Separator(orientation="vertical", height=4)
                yield Text(s.layout.nav, weight="medium")
            with Page():
                yield Text("The page content next to the sidebar.", muted=True)


def sidebar_trigger_demo(s):
    with Row(height=60, width="100%", css=FRAME):
        with Sidebar(title="Ardor", icon="layers", collapsed=s.layout.collapsed):
            yield NavItem("Inbox", icon="inbox", active=True)
            yield NavItem("Sent", icon="send")
        with Column(gap=0, grow=True):
            with Header():
                yield SidebarTrigger(LayoutState.collapsed)
                yield Separator(orientation="vertical", height=4)
                yield Text("Inbox", weight="medium")
            with Page():
                yield Text("Click the button in the header.", muted=True)


def sidebar_plain():
    with Row(height=52, width="100%", css=FRAME):
        with Sidebar(title="Notes"):
            yield NavItem("Today", icon="calendar", active=True)
            yield NavItem("Starred", icon="star")
            yield NavItem("Archived", icon="archive")
        with Page():
            yield Text("No groups or footer: just the items.", muted=True)


@docs("layout", "Sidebar")
def sidebar_doc(s):
    yield page(
        "Sidebar",
        "A collapsible sidebar, with logo, item groups and footer.",
        demo(
            sidebar_basic,
            "Full",
            "The `SidebarTrigger` sits in the page header; collapsed, the sidebar shows the logo and only icons. "
            "The `SidebarFooter` pins Settings to the bottom.",
            width=44,
        ),
        demo(sidebar_plain, "Simple", "Only `title` and the items.", width=44),
        props={
            "title": "The name next to the logo.",
            "subtitle": "A small line under the title (version, plan).",
            "icon": "Lucide icon of the logo, in a square of the primary color.",
            "collapsed": "Shows only the icons.",
        },
        also=("SidebarGroup", "SidebarFooter", "SidebarTrigger"),
    )


@docs("layout", "SidebarTrigger")
def sidebar_trigger_doc(s):
    yield page(
        "SidebarTrigger",
        "A header button that collapses and expands the `Sidebar`, like the shadcn one.",
        demo(
            sidebar_trigger_demo,
            "In the header",
            "`SidebarTrigger(S.collapsed)` binds to the same field as `Sidebar(collapsed=...)`.",
            width=44,
        ),
        props={
            "collapsed": "The field (or value) that says whether the sidebar is collapsed.",
            "on_change": "Handler that receives the new value; replaces the write to the field.",
            "label": "Accessible name and tooltip of the button.",
        },
    )


# ---------------------------------------------------------------- NavItem


def navitem_active(s):
    with Column(gap=1, width=48):
        for label, icon in (("Inbox", "inbox"), ("Sent", "send"), ("Drafts", "file-pen")):
            yield NavItem(label, icon=icon, active=s.layout.nav == label, on_click=LayoutState.pick_nav, value=label)
    yield Text(f"Active item: {s.layout.nav}", muted=True, size="sm")


def navitem_plain():
    with Column(gap=1, width=48):
        yield NavItem("Overview", active=True)
        yield NavItem("Reports")
        yield NavItem("Integrations")


def navitem_badge(s):
    with Row(height=48, width="100%", css=FRAME):
        with Sidebar(title="Ardor", icon="layers", collapsed=s.layout.collapsed):
            yield NavItem("Messages", icon="mail", badge=s.layout.unread, active=True)
            yield NavItem("Updates", icon="bell", badge="new")
            yield NavItem("Archive", icon="archive")
        with Column(gap=2, grow=True, align="center", justify="center"):
            yield SidebarTrigger(LayoutState.collapsed)
            yield Button("Read one", variant="outline", size="sm", on_click=LayoutState.read_one)


@docs("layout", "NavItem")
def nav_item_page(s):
    yield page(
        "NavItem",
        "A navigation item of the sidebar. `active` marks where the user is.",
        demo(navitem_active, "With icon and click", "`on_click` receives the `value` of the item.", width=22),
        demo(navitem_plain, "Text only", width=22),
        demo(
            navitem_badge,
            "Badge",
            "Collapse the sidebar to see a dot on the icon. At 0 the badge goes away.",
        ),
        props={
            "text": "The item label.",
            "icon": "Lucide icon before the text.",
            "active": "Marks the item as the current page.",
            "on_click": "Handler called on click.",
            "value": "What the handler receives.",
            "to": "A page of `App(pages=...)`: navigates and marks the active item by itself.",
            "badge": "A count or a short text at the right of the label; a dot on the icon when the sidebar is "
            'collapsed, and part of the accessible name. Hidden for `0`, `None` and `""`.',
        },
    )


# ---------------------------------------------------------------- Resizable


def resizable_basic(s):
    with Resizable(sizes=LayoutState.sizes, minimum=15, with_handle=True, height=36, width="100%", css=FRAME):
        with Page():
            yield Text("Files", weight="medium")
        with Page():
            yield Text("Editor", weight="medium")
        with Page():
            yield Text("Outline", weight="medium")
    yield Text("Sizes: " + " · ".join(f"{n:.0f}%" for n in s.layout.sizes), muted=True, size="sm")


def resizable_vertical(s):
    with Resizable(
        sizes=LayoutState.vsizes, orientation="vertical", with_handle=True, height=44, width="100%", css=FRAME
    ):
        with Page():
            yield Text("Code", weight="medium")
        with Page():
            yield Text("Output", weight="medium")


def resizable_plain():
    with Resizable(sizes=(30, 70), minimum=20, height=28, width="100%", css=FRAME):
        with Page():
            yield Text("Menu", weight="medium")
        with Page():
            yield Text("Content", weight="medium")


def resizable_stack(s):
    yield Slider(LayoutState.stack_at, min=20, max=60, label=f"Stacks below {s.layout.stack_at:g}rem")
    with Resizable(
        sizes=(30, 70), minimum=20, stack_below=f"{s.layout.stack_at:g}rem", height=40, width="100%", css=FRAME
    ):
        with Page():
            yield Text("Menu", weight="medium")
        with Page():
            yield Text("Content", weight="medium")
    yield Text("The stage is 44rem wide: above the limit side by side, below it stacked.", muted=True, size="sm")


@docs("layout", "Resizable")
def resizable_doc(s):
    yield page(
        "Resizable",
        "Two or more panels with draggable dividers. Arrows move the focused divider; Shift moves it more.",
        demo(
            resizable_basic,
            "Three panels",
            "`sizes` are percentages that add up to 100 and bind to the state.",
            width=44,
        ),
        demo(resizable_vertical, "Vertical", '`orientation="vertical"` stacks the panels.', width=44),
        demo(resizable_plain, "No handle", "Without `with_handle` the divider is just a thin line.", width=44),
        demo(
            resizable_stack,
            "Stacks on a narrow screen",
            "`stack_below` removes the divider and stacks the panels.",
            width=44,
        ),
        props={
            "sizes": "Panel percentages (add up to 100). Accepts a state field.",
            "minimum": "Minimum percentage of each panel: a number or a list.",
            "orientation": "`horizontal` (default) or `vertical`.",
            "with_handle": "Shows a handle on the divider.",
            "on_change": "Handler that receives the sizes when the divider is released.",
            "stack_below": (
                'Width (px, or CSS like `"40rem"`) below which the panels stack and the divider disappears; '
                "horizontal only."
            ),
        },
    )


# ---------------------------------------------------------------- SidePanel


def sidepanel_basic(s):
    with Row(height=28, width="100%", css=FRAME):
        yield SidePanel(Page(Text("Menu", weight="medium")), size=LayoutState.side_w, minimum=140, maximum=360)
        with Page():
            yield Text("Content: does not resize along with the panel.", muted=True, size="sm")
    yield Text(f"Width: {s.layout.side_w}px", muted=True, size="sm")


def sidepanel_right(s):
    with Row(height=24, width="100%", css=FRAME):
        with Page():
            yield Text("Content", muted=True, size="sm")
        yield SidePanel(Page(Text("Details", weight="medium")), size=200, minimum=120, maximum=320, side="right")


@docs("layout", "SidePanel")
def sidepanel_doc(s):
    yield page(
        "SidePanel",
        "A side panel with a drag handle: only it changes width, without wrapping the page in a `Resizable`.",
        demo(
            sidepanel_basic,
            "Default",
            "`size` binds to a field in px; it writes when the handle is released or the keyboard is used.",
            width=44,
        ),
        demo(sidepanel_right, "On the right", '`side="right"` puts the handle on the left edge.', width=44),
        props={
            "size": "Width in px (default 280). Accepts a state field.",
            "minimum": "Minimum width in px (default 160).",
            "maximum": "Maximum width in px (default 480).",
            "side": "`left` (default) or `right`: the side of the page the panel sits on.",
            "on_change": "Handler that receives the width (px) when the handle is released; "
            "replaces the automatic write.",
        },
    )
