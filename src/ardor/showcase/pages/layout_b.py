"""Layout, part 2: Scroll, Fit, Tabs, Accordion, Collapsible, Separator, Header, StatusBar, Toolbar, Breadcrumb,
AspectRatio, Carousel and NavigationMenu."""

from __future__ import annotations

from ardor import (
    Accordion,
    AspectRatio,
    Badge,
    Breadcrumb,
    Button,
    Card,
    Carousel,
    Center,
    Collapsible,
    Column,
    Fit,
    Header,
    Icon,
    Image,
    Input,
    NavGroup,
    NavigationMenu,
    NavLink,
    Row,
    Scroll,
    Separator,
    Spacer,
    Stat,
    StatusBar,
    Tabs,
    Text,
    Toggle,
    ToggleGroup,
    Toolbar,
)

from ..kit import demo, page
from ..registry import docs
from ._media import PHOTO, PHOTO_GREEN, PHOTO_WARM
from .layout import LayoutState

FRAME = {"border": "1px solid var(--border)", "border-radius": "0.5rem"}

# ---------------------------------------------------------------- Fit


def fit_basic():
    def card(title: str, **props):
        return Card(Text("Fits any width.", muted=True, size="sm"), title=title, **props)

    def layouts():
        return {
            0: Column(card("One"), card("Two"), gap=2),
            400: Row(card("One", grow=True), card("Two", grow=True), gap=2, align="stretch"),
        }

    with Row(gap=4, align="start", wrap=True):
        yield Column(Text("15rem: stacked", muted=True, size="xs"), Fit(layouts()), width=60, gap=1)
        yield Column(Text("30rem: side by side", muted=True, size="xs"), Fit(layouts()), width=120, gap=1)


@docs("layout", "Fit")
def fit_doc(s):
    yield page(
        "Fit",
        "Switches layout by the width of its own container, not the window.",
        demo(fit_basic, "Two widths", "The key is the minimum width in px; the largest one that fits wins.", width=60),
        props={"options": "`{min_width_px: component}`. All stay mounted; only the chosen one shows."},
    )


# ---------------------------------------------------------------- Scroll


def scroll_basic():
    with Scroll(height=36, width="100%", pad=3, css=FRAME), Column(gap=2):
        for n in range(1, 13):
            yield Text(f"Order #{1000 + n} · ${n * 87}.90", size="sm")


def scroll_follow(s):
    with Row(gap=2):
        yield Button("Add line", size="sm", variant="outline", icon="plus", on_click=LayoutState.add_line)
        yield Button("Clear", size="sm", variant="ghost", on_click=LayoutState.clear_lines)
    with Scroll(follow=True, height=28, width="100%", pad=3, css=FRAME), Column(gap=1):
        for line in s.layout.lines:
            yield Text(line, mono=True, size="xs")


def scroll_watch(s):
    with Row(gap=2, align="center"):
        yield Button("Add line", size="sm", variant="outline", icon="plus", on_click=LayoutState.add_line)
        yield Badge("Following" if s.layout.following else "Paused", variant="secondary")
    watch = {"follow": s.layout.following, "on_scroll": LayoutState.watch_scroll}
    with Scroll(**watch, height=28, width="100%", pad=3, css=FRAME), Column(gap=1):
        for line in s.layout.lines:
            yield Text(line, mono=True, size="xs")


@docs("layout", "Scroll")
def scroll_page(s):
    yield page(
        "Scroll",
        "An area with its own scrolling. Give it a height and whatever exceeds it scrolls inside the box.",
        demo(scroll_basic, "Default", width=26),
        demo(
            scroll_follow,
            "Follow the end",
            "With `follow=True` the area follows new lines, like a terminal.",
            width=30,
        ),
        demo(
            scroll_watch,
            "Know where it is",
            "`on_scroll` receives a `ScrollEvent`: scrolling up pauses following, going back to the end resumes it.",
            width=30,
        ),
        props={
            "follow": "Keeps the scroll at the end when new content arrives.",
            "on_scroll": "`on_scroll(state, event)` with `top`, `at_top` and `at_bottom`: every 100 ms "
            "while scrolling, and at once on reaching an edge or leaving it.",
            "height": "Height of the area: a number on the scale or CSS. Without a height, it grows with the content.",
            "pad": "Inner padding.",
        },
    )


# ---------------------------------------------------------------- Tabs


def tabs_basic(s):
    tabs = [("overview", "Overview"), ("reports", "Reports"), ("alerts", "Alerts")]
    with Tabs(value=LayoutState.tab, tabs=tabs, label="Dashboard", width="100%"):
        if s.layout.tab == "overview":
            with Row(gap=3):
                yield Stat("Active users", "2,481", delta="+6%", tone="success")
                yield Stat("Average time", "4m 12s", delta="-3%", tone="success")
        elif s.layout.tab == "reports":
            yield Text("3 reports scheduled for this week.", muted=True)
        else:
            yield Badge("2 open alerts", tone="warning", dot=True)


def tabs_form(s):
    tabs = [("profile", "Profile"), ("account", "Account")]
    with Tabs(value=LayoutState.tab_inner, tabs=tabs, label="Settings", width="100%"):
        if s.layout.tab_inner == "profile":
            yield Input("Ann Smith", label="Name")
        else:
            yield Input("ann@example.com", label="Email", type="email")
        yield Button("Save", variant="primary", size="sm")


def tabs_icons(s):
    tabs = [
        ("account", "Account", {"icon": "user"}),
        ("security", "Security", {"icon": "shield"}),
        ("billing", "Billing", {"icon": "credit-card", "disabled": True}),
        ("team", "Team", {"icon": "users"}),
    ]
    with Tabs(value=LayoutState.tab_line, tabs=tabs, variant="line", label="My account", width="100%"):
        yield Text(f"Open tab: {s.layout.tab_line}. The arrows skip Billing, which is disabled.", muted=True)


def tabs_vertical(s):
    tabs = [("general", "General"), ("notices", "Notices"), ("privacy", "Privacy")]
    with Tabs(value=LayoutState.tab_vert, tabs=tabs, orientation="vertical", label="Preferences"):
        yield Text(f"Preferences: {s.layout.tab_vert}.", muted=True)


@docs("layout", "Tabs")
def tabs_page(s):
    yield page(
        "Tabs",
        "Accessible tabs: arrows, Home and End switch tabs. The children are the body of the active tab.",
        demo(tabs_basic, "Default", "`value` binds to a state field; the `if` picks the body of each tab.", width=36),
        demo(tabs_form, "With card", "Each tab shows a card with its fields.", width=30),
        demo(
            tabs_icons,
            "Line, icon and disabled",
            '`variant="line"` underlines the active tab; `{"icon":, "disabled":}` as the third item.',
            width=40,
        ),
        demo(
            tabs_vertical,
            "Vertical",
            '`orientation="vertical"`: the list sits at the side and the arrows are ↑ and ↓.',
            width=30,
        ),
        props={
            "value": "The id of the active tab. Accepts a state field.",
            "tabs": 'List of `(id, label)`, `(id, label, {"icon": name, "disabled": True})` or a dict '
            '`{"id":, "label":, "icon":, "disabled":}`.',
            "orientation": "`horizontal` (default) or `vertical`.",
            "variant": "`default` (pill) or `line` (underline on the active tab).",
            "on_change": "Handler that receives the id; replaces the automatic write.",
            "label": "Name of the tab set for screen readers.",
        },
    )


# ---------------------------------------------------------------- Accordion


def accordion_basic(s):
    with Accordion(width="100%"):
        yield Collapsible(
            Text("Within 7 days of delivery, no questions asked.", muted=True, size="sm"),
            title="Can I return a product?", open=LayoutState.open_a,
        )  # fmt: skip
        yield Collapsible(
            Text("Card, bank transfer and invoice. We split payments up to 12 times.", muted=True, size="sm"),
            title="Which payment methods?", open=LayoutState.open_b,
        )  # fmt: skip
        yield Collapsible(
            Text("Nationwide, in 3 to 8 business days.", muted=True, size="sm"),
            title="Where do you deliver?", open=LayoutState.open_c,
        )  # fmt: skip


def accordion_single(s):
    with Accordion(single=True, width="100%"):
        with Collapsible(title="Step 1: account", open=True):
            yield Text("Create the user and confirm the email.", muted=True, size="sm")
        with Collapsible(title="Step 2: team"):
            yield Text("Invite the people who will work with you.", muted=True, size="sm")
        with Collapsible(title="Step 3: done"):
            yield Text("Open the dashboard and start.", muted=True, size="sm")


def accordion_rich(s):
    with Accordion(width="100%"):
        with Collapsible(title="Free plan", open=True):
            yield Text("1 project · 100 MB", muted=True, size="sm")
        with Collapsible(title="Pro plan"):
            yield Text("Unlimited projects · 50 GB", muted=True, size="sm")
            yield Badge("Most popular", tone="success")


@docs("layout", "Accordion")
def accordion_page(s):
    yield page(
        "Accordion",
        "Several collapsible sections in one list, with joined borders.",
        demo(
            accordion_basic,
            "Frequently asked questions",
            "Each `Collapsible` binds to its own field; opening one does not close the others.",
            width=34,
        ),
        demo(accordion_single, "Only one open", "`single=True` closes the others when one opens.", width=34),
        demo(accordion_rich, "With free content", "The body of each section takes any component.", width=34),
        props={
            "gap": "Space between sections (default: joined borders).",
            "single": "`True`: opening a section closes the others.",
        },
        also=("Collapsible",),
    )


# ---------------------------------------------------------------- Collapsible


def collapsible_basic(s):
    yield Collapsible(
        Text("Variable API_URL pointing to the staging server.", muted=True, size="sm"),
        Text("Variable DEBUG turned on.", muted=True, size="sm"),
        title="Environment variables", open=LayoutState.section, width="100%",
    )  # fmt: skip
    yield Text("Open" if s.layout.section else "Closed", muted=True, size="sm")


def collapsible_open():
    yield Collapsible(
        Row(Icon("check"), Text("Install dependencies"), gap=2),
        Row(Icon("check"), Text("Run the migrations"), gap=2),
        Row(Icon("loader"), Text("Start the server"), gap=2),
        title="3 steps", open=True, width="100%",
    )  # fmt: skip


@docs("layout", "Collapsible")
def collapsible_page(s):
    yield page(
        "Collapsible",
        "A section that opens and closes, using the browser native `<details>`.",
        demo(collapsible_basic, "Default", "`open` binds to a boolean state field.", width=32),
        demo(collapsible_open, "Starts open", "`open=True` unbound: the section opens and closes by itself.", width=32),
        props={
            "title": "The header text, which always shows.",
            "open": "Whether it starts open. Accepts a state field or a bool with `on_change`.",
            "on_change": "Handler that receives the new value; replaces the automatic write.",
        },
    )


# ---------------------------------------------------------------- Separator


def separator_basic():
    with Column(gap=3, width="100%"):
        yield Text("Sign in to your account", weight="semibold")
        yield Separator()
        yield Text("Use your email and password.", muted=True, size="sm")


def separator_label():
    with Column(gap=3, width="100%"):
        yield Button("Continue with Google", variant="outline", icon="globe")
        yield Separator("or")
        yield Input("", placeholder="name@example.com")


def separator_vertical():
    with Row(gap=3, align="center"):
        yield Text("Blog", weight="semibold")
        yield Separator(orientation="vertical")
        yield Text("Docs")
        yield Separator(orientation="vertical")
        yield Text("Source")


@docs("layout", "Separator")
def separator_page(s):
    yield page(
        "Separator",
        "A line that separates blocks of content, with an optional label in the middle.",
        demo(separator_basic, "Default", width=22),
        demo(separator_label, "With label", "The text passed becomes the label in the center of the line.", width=22),
        demo(separator_vertical, "Vertical", 'In a `Row`, `orientation="vertical"` takes the height of the row.'),
        props={
            "label": "Text in the middle of the line.",
            "orientation": "`horizontal` (default) or `vertical`; the label applies only when horizontal.",
        },
    )


# ---------------------------------------------------------------- Header


def header_basic(s):
    with Column(width="100%", css=FRAME):
        yield Header(
            "Projects",
            Button("New project", icon="plus", size="sm", on_click=LayoutState.notify, value="Project created"),
        )


def header_actions():
    with Column(width="100%", css=FRAME), Header("Dashboard"):
        yield Button(icon="bell", variant="ghost", size="sm", tooltip="Notices")
        yield Button(icon="settings", variant="ghost", size="sm", tooltip="Settings")
        yield Badge("Pro", tone="secondary")


def header_free():
    with Column(width="100%", css=FRAME), Header():
        yield Icon("layers")
        yield Text("ardor", weight="semibold")
        yield Spacer()
        yield Button("Sign in", variant="ghost", size="sm")


@docs("layout", "Header")
def header_page(s):
    yield page(
        "Header",
        "The top bar: the title on the left and the actions on the right.",
        demo(header_basic, "Default", width=40),
        demo(header_actions, "Several actions", "The children stay together, on the right.", width=40),
        demo(header_free, "Free", "Without `title`, the children fill the bar: a `Spacer` pushes the rest.", width=40),
        props={"title": "The title on the left; the first text argument works too."},
    )


# ---------------------------------------------------------------- StatusBar


def statusbar_basic():
    with Column(width="100%", css=FRAME), StatusBar():
        yield Badge("Connected", tone="outline", dot="success")
        yield Text("Line 42, column 8")
        yield Spacer()
        yield Text("UTF-8")
        yield Text("Python 3.14")


def statusbar_counter(s):
    with Column(width="100%", css=FRAME), StatusBar():
        yield Text("1,284 items")
        yield Text("3 selected")
        yield Spacer()
        yield Button("Refresh", size="sm", variant="ghost", on_click=LayoutState.add_line)
        yield Text(f"{len(s.layout.lines)} events in the log")


@docs("layout", "StatusBar")
def status_bar_page(s):
    yield page(
        "StatusBar",
        "A thin bar at the bottom of the window, for counters, connection and the state of what is open.",
        demo(statusbar_basic, "Default", width=40),
        demo(statusbar_counter, "With action", "Takes small buttons; the `Spacer` separates the sides.", width=40),
        props={"gap": "Space between items (default: 1rem)."},
    )


# ---------------------------------------------------------------- Toolbar


def toolbar_basic(s):
    with Toolbar(label="Formatting"):
        yield Toggle(LayoutState.bold, icon="bold", tooltip="Bold")
        yield Toggle(LayoutState.italic, icon="italic", tooltip="Italic")
        yield Separator()
        yield Button(icon="link", variant="ghost", size="sm", tooltip="Link")
        yield Button(icon="image", variant="ghost", size="sm", tooltip="Image")


def toolbar_group():
    with Toolbar(label="Alignment"):
        yield ToggleGroup(
            LayoutState.align,
            [
                ("left", "Left", "align-left"),
                ("center", "Center", "align-center"),
                ("right", "Right", "align-right"),
            ],
        )
        yield Separator()
        yield Button("Save", size="sm")


@docs("layout", "Toolbar")
def toolbar_page(s):
    yield page(
        "Toolbar",
        "A row of actions for an editor or list. Arrows move between buttons; separators divide the groups.",
        demo(toolbar_basic, "Default", "Buttons, toggles and `Separator()` between groups."),
        demo(toolbar_group, "With group", "A `ToggleGroup` and a button in the same bar."),
        props={"label": "Name of the bar for screen readers."},
    )


# ---------------------------------------------------------------- Breadcrumb


def breadcrumb_basic(s):
    items = [("Projects", "Projects"), ("Ardor", "Ardor"), ("Components", "Components")]
    yield Breadcrumb(items, on_click=LayoutState.pick_crumb)
    yield Text(f"You clicked: {s.layout.crumb}", muted=True, size="sm")


def breadcrumb_long():
    yield Breadcrumb(
        [
            ("Home", "/"),
            ("Customers", "/customers"),
            ("Ann Smith", "/customers/ann"),
            ("Orders", "/customers/ann/orders"),
            ("#1042", ""),
        ],
    )


@docs("layout", "Breadcrumb")
def breadcrumb_page(s):
    yield page(
        "Breadcrumb",
        "The path to the current page. The last item is where the user is.",
        demo(
            breadcrumb_basic,
            "Default",
            "`items` is a list of `(label, value)`; the click sends the value to the handler.",
        ),
        demo(breadcrumb_long, "Long path"),
        props={
            "items": "List of `(label, value)`.",
            "on_click": "Handler that receives the value of the clicked item.",
            "to": "With `True`, the values are pages of `App(pages=...)` and the click navigates by itself.",
            "label": "Name of the path for screen readers.",
        },
    )


# ---------------------------------------------------------------- AspectRatio


def aspect_video():
    with AspectRatio(ratio=16 / 9, width=96):
        yield Image(PHOTO, alt="Mountains at dusk")


def aspect_ratios():
    with Row(gap=3, align="start"):
        with AspectRatio(ratio=1, width=36):
            yield Image(PHOTO_WARM, alt="Dune at sunset")
        with AspectRatio(ratio=4 / 3, width=48):
            yield Image(PHOTO_GREEN, alt="Green hills")


def aspect_content():
    with AspectRatio(ratio=21 / 9, width=96):
        yield Center(Icon("video", size=28), Text("Video coming soon", muted=True, size="sm"), gap=3)


@docs("layout", "AspectRatio")
def aspect_ratio_page(s):
    yield page(
        "AspectRatio",
        "A box that keeps its proportion while the width changes: images, videos and thumbnails.",
        demo(aspect_video, "16 by 9", "The default. The height comes from the width."),
        demo(aspect_ratios, "Other ratios", "`ratio=1` is square; `4 / 3` is that of a photo."),
        demo(aspect_content, "With content", "Works for any child, not just images."),
        props={"ratio": "Width divided by height (default `16 / 9`)."},
    )


# ---------------------------------------------------------------- Carousel


def carousel_basic(s):
    with Carousel(index=LayoutState.slide, label="Destinations", width=96):
        yield Card(Image(PHOTO, alt="Ridge", height=40), title="Ridge", description="Trails and cold air.")
        yield Card(Image(PHOTO_WARM, alt="Desert", height=40), title="Desert", description="Dunes at sunset.")
        yield Card(
            Image(PHOTO_GREEN, alt="Valley", height=40), title="Valley", description="Fields as far as the eye can see."
        )
    yield Text(f"Slide {s.layout.slide + 1} of 3", muted=True, size="sm")


def carousel_loop(s):
    with Carousel(index=LayoutState.slide_loop, loop=True, label="Testimonials", width=96):
        yield Card(
            Text("“Installed in ten minutes and we already use it every day.”", muted=True), title="Mary, design"
        )
        yield Card(
            Text("“I swapped Electron for this and the window opens instantly.”", muted=True), title="Paul, backend"
        )
        yield Card(Text("“The screens match shadcn, only in Python.”", muted=True), title="Julia, product")


def carousel_auto(s):
    with Carousel(index=LayoutState.slide_auto, loop=True, autoplay=4, label="Highlights", width=96):
        yield Card(
            Text("Pauses on hover or focus, and does not run with reduced motion.", muted=True), title="Automatic"
        )
        yield Card(Text("Drag with the mouse or a finger to change slides.", muted=True), title="Drag")
        yield Card(Text("The dots below also jump straight to the slide.", muted=True), title="Dots")


@docs("layout", "Carousel")
def carousel_page(s):
    yield page(
        "Carousel",
        "One slide at a time, with round buttons and the keyboard arrows.",
        demo(carousel_basic, "Default", "`index` binds to the current slide in the state."),
        demo(carousel_loop, "Looping", "With `loop=True` the last slide goes back to the first."),
        demo(carousel_auto, "Automatic", "`autoplay=4` switches every 4 seconds; drag or use the dots."),
        props={
            "autoplay": "Seconds between switches. Pauses on hover, on focus and with reduced motion.",
            "indicators": "Clickable dots below the carousel (default `True`).",
            "index": "The current slide (0 is the first). Accepts a state field.",
            "loop": "Goes back to the start after the last slide.",
            "on_change": "Handler that receives the index; replaces the automatic write.",
            "label": "Name of the carousel for screen readers.",
        },
    )


# ---------------------------------------------------------------- NavigationMenu


def navmenu_basic(s):
    yield NavigationMenu(
        [
            NavGroup(
                "Get started",
                [
                    NavLink(
                        "Installation",
                        LayoutState.pick_menu,
                        "install",
                        "How to install the lib with uv.",
                        icon="download",
                    ),
                    NavLink("First app", LayoutState.pick_menu, "first", "A window with a counter.", icon="rocket"),
                ],
            ),
            NavGroup(
                "Components",
                [
                    NavLink(
                        "Buttons", LayoutState.pick_menu, "buttons", "Actions and toggles.", icon="mouse-pointer-click"
                    ),
                    NavLink("Tables", LayoutState.pick_menu, "tables", "DataTable with filter.", icon="table"),
                ],
            ),
            NavLink("Changelog", LayoutState.pick_menu, "changelog"),
        ]
    )
    yield Text(f"Chosen: {s.layout.menu_pick or 'nothing yet'}", muted=True, size="sm")


@docs("layout", "NavigationMenu")
def navigation_menu_page(s):
    yield page(
        "NavigationMenu",
        "A top navigation menu: groups open a panel of links and standalone links navigate directly.",
        demo(navmenu_basic, "Default", "Hover or click a group. Arrows move; Esc closes."),
        props={
            "items": "List of `NavGroup` (opens a panel) and `NavLink` (navigates).",
            "label": "Name of the menu for screen readers.",
        },
        also=("NavGroup", "NavLink"),
    )
