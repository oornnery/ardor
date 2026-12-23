"""Layout: rows, columns, grids and the app frame.

Props common to every component (the renderer applies them on its own):
- `gap`, `pad`: a number on the Tailwind scale (4 = 1rem) or CSS text ("12px");
- `grow`: takes the free space; `width`, `height`: a number (scale) or CSS text;
- `align` (cross axis) and `justify` (main axis): "start", "center", "end", "stretch", "between"...;
- `cls`: extra classes; `css`: style dict; `hidden`; `tooltip`.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal

from ..effects.effects import current_page, go, is_current
from ..icons import icon_svg
from ..l10n import pick
from ..tree import UNSET, Node, bind
from ._validate import _clean_choice, _clean_number
from .groups import _css_length
from .markdown import inline_html
from .overlay import MenuEntry, _bind_items, _menu_data

type Handler = Callable[..., Any]


def _capped(props: dict[str, Any], max_width: float | str | None, who: str) -> None:
    """`max_width=`: the box takes the full width up to it, so the `align` of its parent places it (left, centred)."""
    if max_width is not None:
        props["css"] = {**props.get("css", {}), "max-width": _css_length(max_width, who)}
        props.setdefault("width", "100%")


class Row(Node):
    """Children side by side. `Row(a, b, gap=2)` or `with Row(gap=2):`.

    `max_width=720` (px) or `"45rem"`: the row never grows past it. In a parent with `align="center"` it is centred."""

    kind = "row"

    def __init__(
        self,
        *children: Any,
        gap: int | str | None = 2,
        wrap: bool | None = None,
        max_width: float | str | None = None,
        **props: Any,
    ) -> None:
        _capped(props, max_width, "Row: max_width")
        super().__init__(*children, gap=gap, wrap=wrap, **props)


class Column(Node):
    """Stacked children. `Column(a, b, gap=2)` or `with Column():`.

    `max_width=720` (px) or `"45rem"`: the column never grows past it. In a parent with `align="center"` it is
    centred; in one that stretches it sits at the start."""

    kind = "column"

    def __init__(
        self, *children: Any, gap: int | str | None = 2, max_width: float | str | None = None, **props: Any
    ) -> None:
        _capped(props, max_width, "Column: max_width")
        super().__init__(*children, gap=gap, **props)


class Grid(Node):
    """Grid. `cols=3` (equal columns), `cols="240px 1fr"` (CSS) or `min_cell=60` (as many as fit).

    `narrow=1` (or CSS, as in `cols`) is what the columns become below 48rem, of the window or of the
    `AppShell` around it."""

    kind = "grid"

    def __init__(
        self,
        *children: Any,
        cols: int | str | None = None,
        min_cell: int | str | None = None,
        narrow: int | str | None = None,
        gap: int | str | None = 4,
        **props: Any,
    ) -> None:
        super().__init__(*children, cols=cols, min_cell=min_cell, narrow=narrow, gap=gap, **props)


class Span(Node):
    """A `Grid` child that spans several cells: `Span(card, cols=2)`."""

    kind = "span"

    def __init__(self, *children: Any, cols: int = 1, rows: int = 1, **props: Any) -> None:
        super().__init__(*children, cols=cols, rows=rows, **props)


class Stack(Node):
    """Children stacked in the same place: `Stack(Avatar(name="Ann"), Badge("boss"))`."""

    kind = "stack"

    def __init__(self, *children: Any, **props: Any) -> None:
        super().__init__(*children, **props)


class Center(Node):
    """Center the children on both axes."""

    kind = "center"

    def __init__(self, *children: Any, **props: Any) -> None:
        super().__init__(*children, **props)


class Spacer(Node):
    """Take the free space and push the rest to the end."""

    kind = "spacer"

    def __init__(self, **props: Any) -> None:
        super().__init__(**props)


class Page(Node):
    """Main area with its own scrolling; `pad=6` (1.5rem) by default.

    In an app with `pages=`, it returns to the top when the current page changes.
    """

    kind = "page"

    def __init__(self, *children: Any, pad: int | str | None = 6, **props: Any) -> None:
        try:
            route = current_page()
        except RuntimeError:  # app without pages=
            route = None
        super().__init__(*children, pad=pad, route=route, **props)


class AppShell(Node):
    """The frame of a desktop app: the menu bar on top, the sidebar and the status bar drawn on one background, and
    the content in a rounded panel inside it (the shadcn `variant="inset"` sidebar).

        with AppShell():
            yield Menubar(...)                 # optional, like the bars below
            with Sidebar(title="Orders", icon="box", collapsed=s.collapsed):
                yield NavItem("Home", icon="house", to="home")
            with SidebarInset():
                with Header():
                    yield SidebarTrigger(S.collapsed)
                with Page():
                    yield Outlet()
            yield StatusBar(...)

    Each child finds its place by what it is, whatever the order: `TitleBar`, `Menubar`, `Sidebar`, `SidebarInset`,
    `StatusBar`. Anything else (a dock, an inspector) is a column after the panel, up to four.

    In a window narrower than 48rem (a phone, a window pulled in) the `Sidebar` becomes a drawer that the
    `SidebarTrigger` opens, and the `StatusBar` hides. The page does it alone: `collapsed` stays what the wide window
    shows. Without a `SidebarTrigger` inside the shell nothing changes."""

    kind = "app-shell"


class SidebarInset(Node):
    """The rounded panel of an `AppShell`: put the `Header` and the `Page` in it."""

    kind = "sidebar-inset"


class Sidebar(Node):
    """Collapsible sidebar (`collapsed=`), like the shadcn `collapsible="icon"`.

    The collapse trigger lives outside it: `SidebarTrigger(S.collapsed)` in the page header.
    Collapsed, it shows only the `icon=` (the logo) at the top and the items become icons with a tooltip.
    `icon=` puts the logo in a square of the primary color and `subtitle=` a line below the title (the version, the
    plan). Group the items with `SidebarGroup("Platform", ...)`; `SidebarFooter(...)` pins the secondary navigation
    (Settings, Help) or a status card at the bottom. `menu=[MenuItem(...), ...]` turns the brand at the top into a
    button that opens those items (switch workspace, settings, about), as in the shadcn team switcher.
    """

    kind = "sidebar"

    def __init__(
        self,
        *children: Any,
        title: str | None = None,
        subtitle: str | None = None,
        icon: str | None = None,
        collapsed: bool = False,
        menu: Sequence[MenuEntry] = (),
        **props: Any,
    ) -> None:
        super().__init__(
            *children,
            title=title,
            subtitle=subtitle,
            icon=icon_svg(icon) if icon else None,
            collapsed=bool(collapsed),
            menu=_menu_data(menu) or None,
            more_icon=icon_svg("chevrons-up-down") if menu else None,
            **props,
        )
        _bind_items(self, menu)


class SidebarTrigger(Node):
    """Button that collapses and expands the page `Sidebar` (the shadcn `SidebarTrigger`); put it in the `Header`.

    `SidebarTrigger(S.collapsed)` binds to the same field as `Sidebar(collapsed=s.collapsed)`; it also accepts
    `SidebarTrigger(s.collapsed, on_change=S.set_collapsed)`, which receives the new value. The keyboard shortcut is
    the app's (`App(keys={"ctrl+b": S.toggle_sidebar})`). In a `BottomNav`, `text=` is the word under the icon.
    """

    kind = "sidebar-trigger"

    def __init__(
        self,
        collapsed: Any = False,
        *,
        on_change: Handler | None = None,
        label: str | None = None,
        text: str | None = None,
        icon: str = "panel-left",
        **props: Any,
    ) -> None:
        current, setter = bind(collapsed, kind="SidebarTrigger")
        super().__init__(
            collapsed=bool(current),
            label=label or text or pick(None, "layout.collapse"),
            text=text,
            icon=icon_svg(icon),
            **props,
        )
        self.on("change", on_change or setter)


class SidebarGroup(Node):
    """Group of sidebar items with a small label on top; the label disappears when the bar is collapsed."""

    kind = "sidebar-group"

    def __init__(self, label: str | None = None, *children: Any, **props: Any) -> None:
        super().__init__(*children, label=label, **props)


class SidebarFooter(Node):
    """Sidebar footer, pinned at the bottom (settings, shortcuts, a status card)."""

    kind = "sidebar-footer"

    def __init__(self, *children: Any, **props: Any) -> None:
        super().__init__(*children, **props)


class NavItem(Node):
    """Sidebar item. `active` marks the current page; `value=` goes to `on_click`.

    `to="orders"` goes to the `App(pages=...)` page and marks the item active on its own.
    `badge=3` (or text) shows a badge at the right of the label, a dot on the icon when the sidebar is collapsed,
    and goes into the accessible name ("Messages, 3"); `0`, `None` and `""` hide it.
    """

    kind = "nav-item"

    def __init__(
        self,
        text: str = "",
        *,
        icon: str | None = None,
        active: bool | None = None,
        on_click: Handler | None = None,
        value: Any = UNSET,
        to: str | None = None,
        badge: int | str | None = None,
        **props: Any,
    ) -> None:
        valid = badge is None or isinstance(badge, str) or (isinstance(badge, int) and badge >= 0)
        if isinstance(badge, bool) or not valid:
            raise ValueError(f"NavItem: badge must be an int >= 0, a text or None, got {badge!r}")
        if to is not None:
            on_click, value = go, to
        active = is_current(to) if active is None else active
        super().__init__(
            text=text,
            icon=icon_svg(icon) if icon else None,
            active=bool(active),
            badge=str(badge or "") or None,
            **props,
        )
        self.on("click", on_click, value)


class NavAction(Node):
    """A `NavItem` with an action at its end, like shadcn `SidebarMenuAction`: `NavAction(NavItem("Inbox"),
    DropdownMenu(trigger_icon="ellipsis", variant="ghost", size="sm", items=[...]))`. The action shows on hover and
    on focus (it is a normal tab stop) and stays while its menu is open; a `Button` works too."""

    kind = "nav-row"

    def __init__(self, item: NavItem, action: Node, **props: Any) -> None:
        item.props["grow"] = True
        super().__init__(item, action, **props)


class BottomNav(Node):
    """The main pages at the bottom of an `AppShell`, icon over text, shown only while the shell is narrower than 48rem.

    `BottomNav(NavItem("Home", icon="house", to="home"), ..., SidebarTrigger(S.collapsed, text="More", icon="menu"))`

    From two to five children: `NavItem` (its `badge=` sits on the icon) and one `SidebarTrigger`, which opens the
    `Sidebar` with the other pages and takes the place of the one in the `Header`. While it shows, the `Menubar` and
    the `StatusBar` hide, and so does a `Sidebar` that no `SidebarTrigger` opens. Toasts and the `Fab` stay above it."""

    kind = "bottom-nav"

    def __init__(self, *children: Any, label: str | None = None, **props: Any) -> None:
        super().__init__(*children, label=pick(label, "layout.bottom_nav"), **props)


@dataclass(frozen=True, slots=True)
class ScrollEvent:
    """What `on_scroll` receives: `top` (px scrolled) and whether the area is at the start or the end."""

    top: int
    at_top: bool
    at_bottom: bool


def _clean_scroll(data: Any) -> ScrollEvent:
    if not isinstance(data, dict) or set(data) != {"top", "at_top", "at_bottom"}:
        raise ValueError("scroll position expected")
    top, at_top, at_bottom = data["top"], data["at_top"], data["at_bottom"]
    if isinstance(top, bool) or not isinstance(top, int) or top < 0:
        raise ValueError("top must be an integer >= 0")
    if not isinstance(at_top, bool) or not isinstance(at_bottom, bool):
        raise ValueError("at_top and at_bottom must be booleans")
    return ScrollEvent(top, at_top, at_bottom)


class Scroll(Node):
    """Area with its own scrolling. `follow=True` keeps it scrolled to the end (logs).

    `on_scroll(state, event)` receives a `ScrollEvent` (`top`, `at_top`, `at_bottom`) while scrolling, at most
    every 100 ms, and at once when the area reaches the start or the end, or leaves them.
    """

    kind = "scroll"

    def __init__(self, *children: Any, follow: bool = False, on_scroll: Handler | None = None, **props: Any) -> None:
        super().__init__(*children, follow=bool(follow), **props)
        self.on("scroll", on_scroll, clean=_clean_scroll)


class Fit(Node):
    """Show one child according to the width of its own container (not the window).

    `Fit({0: Column(...), 720: Row(...)})`: the key is the minimum width in px; the largest limit that fits wins.
    All children stay mounted (their state is kept); only the chosen one shows.
    """

    kind = "fit"

    def __init__(self, options: Mapping[int | float, Any], **props: Any) -> None:
        if not options:
            raise ValueError("Fit requires at least one option")
        if any(width < 0 for width in options):
            raise ValueError("Fit: the minimum width cannot be negative")
        ordered = sorted(options.items())
        super().__init__(*(child for _, child in ordered), at=[float(width) for width, _ in ordered], **props)


def _tab_entry(tab: Any) -> list[Any]:
    """`(id, label)`, `(id, label, {"icon":, "disabled":})` or `{"id":, "label":, "icon":, "disabled":}`."""
    if isinstance(tab, Mapping):
        tab_id, label, opts = tab["id"], tab.get("label", ""), tab
    else:
        tab_id, label, *rest = tab
        opts = rest[0] if rest else {}
    extra: dict[str, Any] = {}
    if opts.get("icon"):
        extra["icon"] = icon_svg(opts["icon"])
    if opts.get("disabled"):
        extra["disabled"] = True
    return [str(tab_id), str(label), *([extra] if extra else [])]


class Tabs(Node):
    """Accessible tabs (arrows, Home/End; disabled ones are skipped). `value=` is the active id; the children are the
    body of the active tab.

    `Tabs(value=Dash.tab, tabs=[("overview", "Overview"), ("settings", "Settings", {"icon": "settings"})])`
    """

    kind = "tabs"

    def __init__(
        self,
        *children: Any,
        value: Any = "",
        tabs: Iterable[Any] = (),
        on_change: Handler | None = None,
        label: str | None = None,
        orientation: Literal["horizontal", "vertical"] = "horizontal",
        variant: Literal["default", "line"] = "default",
        **props: Any,
    ) -> None:
        if orientation not in ("horizontal", "vertical"):
            raise ValueError("Tabs: orientation must be 'horizontal' or 'vertical'")
        if variant not in ("default", "line"):
            raise ValueError("Tabs: variant must be 'default' or 'line'")
        current, setter = bind(value, kind="Tabs")
        entries = [_tab_entry(tab) for tab in tabs]
        enabled = [entry[0] for entry in entries if len(entry) == 2 or not entry[2].get("disabled")]
        super().__init__(
            *children,
            value=str(current),
            tabs=entries,
            label=label,
            orientation=orientation if orientation != "horizontal" else None,
            variant=variant if variant != "default" else None,
            **props,
        )
        self.on("change", on_change or setter, clean=lambda data: _clean_choice(data, enabled))


class Carousel(Node):
    """One slide at a time, with the shadcn round buttons, keyboard arrows, clickable dots and pointer
    dragging. `index=` is the current slide; `autoplay=` switches on its own every so many seconds (stops on hover,
    on focus and with reduced motion).

    `Carousel(Card(...), Card(...), Card(...), index=Dash.slide, loop=True, autoplay=5)`
    """

    kind = "carousel"

    def __init__(
        self,
        *slides: Any,
        index: Any = 0,
        loop: bool = False,
        autoplay: float | None = None,
        indicators: bool = True,
        on_change: Handler | None = None,
        label: str | None = None,
        **props: Any,
    ) -> None:
        if autoplay is not None and autoplay <= 0:
            raise ValueError("Carousel: autoplay must be positive (seconds)")
        current, setter = bind(index, kind="Carousel")
        super().__init__(
            *slides,
            index=int(current),
            loop=bool(loop),
            autoplay=autoplay,
            indicators=bool(indicators),
            label=pick(label, "carousel.label"),
            **props,
        )
        self.on("change", on_change or setter, clean=lambda data: _clean_number(data, minimum=0, integer=True))


class Collapsible(Node):
    """Section that opens and closes with the native `<details>`. `open` accepts a field or a bool + `on_change=`."""

    kind = "collapsible"

    def __init__(
        self,
        *children: Any,
        title: str = "",
        open: Any = False,
        on_change: Handler | None = None,
        **props: Any,
    ) -> None:
        current, setter = bind(open, kind="Collapsible")
        super().__init__(*children, title=title, open=bool(current), **props)
        self.on("change", on_change or setter)


class Accordion(Node):
    """Group several `Collapsible` in a list with joined borders. `single=True`: only one section open at a time."""

    kind = "accordion"

    def __init__(self, *children: Any, single: bool = False, **props: Any) -> None:
        super().__init__(*children, single=single or None, **props)


class Separator(Node):
    """Dividing line, with an optional label. (The native menu `ardor.Separator` is another type.)

    `orientation="vertical"` makes a line at the container height (in a `Row`); the label only applies horizontally.
    """

    kind = "separator"

    def __init__(
        self, label: str | None = None, *, orientation: Literal["horizontal", "vertical"] = "horizontal", **props: Any
    ) -> None:
        if orientation not in ("horizontal", "vertical"):
            raise ValueError(f"Separator: orientation must be 'horizontal' or 'vertical', got {orientation!r}")
        super().__init__(label=label, orientation=orientation if orientation == "vertical" else None, **props)


class Header(Node):
    """Top bar: title on the left and actions (children) on the right. `Header("Title", Button(...))`."""

    kind = "header"

    def __init__(self, *children: Any, title: str | None = None, **props: Any) -> None:
        if title is None and children and isinstance(children[0], str):
            title, children = children[0], children[1:]
        super().__init__(*children, title=title, **props)


class PageHeader(Node):
    """Page header: title, description and actions (children) on the right.

    `PageHeader("Accounts", Button("New account", Dash.new), description="Extensions and SIP trunks")`;
    `back="Accounts"` with `on_back=` puts the "‹ Accounts" link above the title.
    """

    kind = "page-header"

    def __init__(
        self,
        title: str,
        *children: Any,
        description: str | None = None,
        back: str | None = None,
        on_back: Handler | None = None,
        value: Any = UNSET,
        **props: Any,
    ) -> None:
        super().__init__(
            *children,
            title=title,
            description=description,
            title_html=inline_html(title),
            description_html=inline_html(description),
            back=back,
            **props,
        )
        self.on("back", on_back, value)


class StatusBar(Node):
    """Status bar at the window bottom (counters, connection)."""

    kind = "statusbar"

    def __init__(self, *children: Any, **props: Any) -> None:
        super().__init__(*children, **props)


class Toolbar(Node):
    """Row of actions with `role=toolbar`; children are buttons and separators."""

    kind = "toolbar"

    def __init__(self, *children: Any, label: str | None = None, **props: Any) -> None:
        super().__init__(*children, label=label, **props)


class Breadcrumb(Node):
    """Page path: `items=[(label, value)]`. The click sends the value to `on_click`.

    With `to=True`, the values are `App(pages=...)` pages and the click navigates on its own.

    An item may carry a menu as a third element, `(label, value, [MenuItem(...)])` (the sibling or child pages, say):
    a chevron after the label opens it as a `DropdownMenu` does, and each `MenuItem` has its own handler (or `to=`).
    """

    kind = "breadcrumb"

    def __init__(
        self,
        items: Iterable[Sequence[Any]] = (),
        *,
        on_click: Handler | None = None,
        to: bool = False,
        label: str | None = None,
        **props: Any,
    ) -> None:
        rows = list(items)
        entries = [[str(row[0]), row[1]] for row in rows]
        menus = {n: tuple(row[2]) for n, row in enumerate(rows) if len(row) > 2 and row[2]}
        for n, menu in menus.items():
            entries[n].append(_menu_data(menu, f"{n}:"))
        super().__init__(items=entries, label=pick(label, "breadcrumb.label"), **props)
        self.on("click", go if to else on_click)
        for n, menu in menus.items():
            _bind_items(self, menu, prefix=f"item:{n}")


@dataclass(frozen=True, slots=True)
class NavLink:
    """`NavigationMenu` link: `on_click` receives `value=`; `description` shows below, in the panel."""

    title: str
    on_click: Handler | None = None
    value: Any = UNSET
    description: str | None = None
    icon: str | None = None
    to: str | None = None  # an App(pages=...) page; in place of on_click/value


@dataclass(frozen=True, slots=True)
class NavGroup:
    """`NavigationMenu` trigger that opens a panel of links."""

    title: str
    links: tuple[NavLink, ...] | list[NavLink] = ()


def _nav_link(link: NavLink) -> dict[str, Any]:
    return {"title": link.title, "description": link.description, "icon": icon_svg(link.icon) if link.icon else None}


class NavigationMenu(Node):
    """Top navigation menu, like the shadcn one: groups open a panel of links, loose links navigate.

    `NavigationMenu([NavGroup("Get started", [NavLink("Installation", App.go, "install", "How to install")]),
    NavLink("Docs", App.go, "docs")])`. Hover or click opens; arrows walk; Esc closes.
    """

    kind = "navigation-menu"

    def __init__(self, items: Iterable[NavGroup | NavLink] = (), *, label: str | None = None, **props: Any) -> None:
        data: list[dict[str, Any]] = []
        links: list[tuple[str, NavLink]] = []  # (event, link): bound after super().__init__
        for g, item in enumerate(items):
            if isinstance(item, NavGroup):
                data.append({"title": item.title, "links": [_nav_link(link) for link in item.links]})
                links += [(f"link:{g}:{i}", link) for i, link in enumerate(item.links)]
            elif isinstance(item, NavLink):
                data.append(_nav_link(item))
                links.append((f"link:{g}", item))
            else:
                raise TypeError(f"NavigationMenu accepts NavGroup or NavLink, got {type(item).__name__}")
        super().__init__(items=data, label=pick(label, "navigation.label"), **props)
        for event, link in links:
            self.on(event, *((go, link.to) if link.to is not None else (link.on_click, link.value)))


class AspectRatio(Node):
    """Box that keeps its aspect ratio (`16/9` by default) as the width changes."""

    kind = "aspect"

    def __init__(self, *children: Any, ratio: float = 16 / 9, **props: Any) -> None:
        if ratio <= 0:
            raise ValueError("AspectRatio: ratio must be positive")
        super().__init__(*children, ratio=float(ratio), **props)
