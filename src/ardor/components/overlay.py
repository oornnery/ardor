"""Overlays: Dialog, Sheet, Drawer, Popover, menus, Tooltip, HoverCard and CommandPalette.

Dialog, Sheet and CommandPalette use the native `<dialog>` (`showModal`) and emit `"change"` False on close, so
that a bound field (`open=Dash.show`) goes back to False on its own. Menus use the native `popover` attribute;
positioning and arrows stay in the JS.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from typing import Any, Literal, Self

from ..effects.effects import go, go_url, validate_url
from ..icons import icon_svg
from ..l10n import pick
from ..tree import UNSET, Node, bind, current_builder
from ._validate import _clean_bool, _clean_text, _same
from .markdown import inline_html

type Handler = Callable[..., Any]
type Side = Literal["right", "left", "top", "bottom"]
type Size = Literal["sm", "md", "lg", "xl", "full"]

_MODAL_SIZES = ("sm", "md", "lg", "xl", "full")


PALETTE_QUERY_MAX = 200  # characters of the palette text that reach Python (the JS cuts at the same value)
_ITEM_KEY = re.compile(r"[A-Za-z_][\w-]*")


@dataclass(frozen=True, slots=True)
class MenuItem:
    """Menu item. `on_click` receives `value=`; `icon` is a Lucide name; `shortcut` only shows on the right.

    `to="orders"` goes to the `App(pages=...)` page, in place of `on_click`. `key="save"` gives the item a stable
    name: its event is `item:save` (in `Tester`: `t.send("menu", "item:save")`), not the index.
    `href="https://..."` opens the address in the browser (`open_url`: http and https only), in place of `on_click`;
    with `on_click` or `to` it is an error. Not for the app `Menu` or the `Tray`.
    """

    text: str
    on_click: Handler | None = None
    value: Any = UNSET
    icon: str | None = None
    shortcut: str | None = None
    destructive: bool = False
    disabled: bool = False
    to: str | None = None
    key: str | None = None
    href: str | None = None

    def __post_init__(self) -> None:
        if self.href is not None:
            if self.on_click is not None or self.to is not None:
                raise ValueError(f"MenuItem {self.text!r}: href= cannot go with on_click= or to=")
            validate_url(self.href)
        if self.key is not None and not _ITEM_KEY.fullmatch(self.key):
            raise ValueError(
                f"MenuItem key= must be a name (letters, digits, _ and -, not starting with a digit): {self.key!r}"
            )


@dataclass(frozen=True, slots=True)
class MenuSeparator:
    """Line between menu items."""


@dataclass(frozen=True, slots=True)
class MenuLabel:
    """Title of a group of items; in the `CommandPalette` it disappears when the search hides the whole group."""

    text: str


@dataclass(frozen=True, slots=True)
class MenuSub:
    """Item that opens another menu beside it: `MenuSub("Share", [MenuItem("Email", ...)], icon="share-2")`.

    Right arrow (or hover) opens; left arrow or Esc closes only the submenu.
    """

    text: str
    items: Sequence[MenuEntry] = ()
    icon: str | None = None
    disabled: bool = False


@dataclass(frozen=True, slots=True)
class MenuCheck:
    """Checkable item, with ✓ on the left: `MenuCheck("Show grid", Dash.grid)`. Clicking does not close the menu.

    `checked` is a bool state field (writes on its own) or a bool with `on_change=`, which receives the new value.
    """

    text: str
    checked: Any = False
    on_change: Handler | None = None
    icon: str | None = None
    disabled: bool = False


@dataclass(frozen=True, slots=True)
class MenuRadio:
    """Single-choice group, with a dot on the chosen one: `MenuRadio(Dash.view, [("list", "List"), ("grid", "Grid")])`.

    `value` is the current field (or value); `on_change` receives the option value. Clicking does not close the menu.
    """

    value: Any
    options: Sequence[tuple[Any, str]]
    on_change: Handler | None = None


type MenuEntry = MenuItem | MenuSeparator | MenuLabel | MenuSub | MenuCheck | MenuRadio


def _icon(name: str | None) -> str | None:
    return icon_svg(name) if name else None


def _entry_data(item: MenuEntry, tag: Any) -> list[dict[str, Any]]:
    """An item's data for the JS; `tag` is the index (or path `"2:1"`) that comes back in the `item:<tag>` event."""
    match item:
        case MenuSeparator():
            return [{"i": tag, "sep": True}]
        case MenuLabel():
            return [{"i": tag, "label": item.text}]
        case MenuItem():
            return [
                {
                    "i": tag,
                    "text": item.text,
                    "icon": _icon(item.icon),
                    "shortcut": item.shortcut,
                    "destructive": bool(item.destructive),
                    "disabled": bool(item.disabled),
                }
            ]
        case MenuSub():
            sub = _menu_data(item.items, f"{tag}:")
            return [
                {"i": tag, "text": item.text, "icon": _icon(item.icon), "disabled": bool(item.disabled), "sub": sub}
            ]
        case MenuCheck():
            current, _ = bind(item.checked, kind="MenuCheck")
            return [
                {
                    "i": tag,
                    "text": item.text,
                    "icon": _icon(item.icon),
                    "mode": "check",
                    "checked": bool(current),
                    "disabled": bool(item.disabled),
                }
            ]
        case MenuRadio():
            current, _ = bind(item.value, kind="MenuRadio")
            return [
                {"i": f"{tag}:{k}", "text": str(label), "mode": "radio", "checked": _same(current, value)}
                for k, (value, label) in enumerate(item.options)
            ]
    raise TypeError(f"invalid menu item: {type(item).__name__}")


def _clean_query(data: Any) -> str:
    text = _clean_text(data)
    if len(text) > PALETTE_QUERY_MAX:
        raise ValueError(f"text too long (maximum {PALETTE_QUERY_MAX})")
    return text


def _tag(item: MenuEntry, index: int) -> int | str:
    """The item name in the `item:<tag>` event: the `MenuItem` `key=`, or the index."""
    return item.key if isinstance(item, MenuItem) and item.key else index


def _menu_data(items: Iterable[MenuEntry], parent: str = "") -> list[dict[str, Any]]:
    entries = tuple(items)
    keys = [item.key for item in entries if isinstance(item, MenuItem) and item.key]
    if len(keys) != len(set(keys)):
        raise ValueError(
            f"MenuItem key= repeated in the same menu: {sorted(k for k in keys if keys.count(k) > 1)[0]!r}"
        )
    data: list[dict[str, Any]] = []
    for index, item in enumerate(entries):
        tag = _tag(item, index)
        data.extend(_entry_data(item, f"{parent}{tag}" if parent else tag))
    return data


def _bind_items(node: Node, items: Iterable[MenuEntry], prefix: str = "item") -> None:
    """Each item with a handler becomes an `item:<index>` event, carrying the item `value=`."""
    for index, item in enumerate(items):
        name = f"{prefix}:{_tag(item, index)}"
        match item:
            case MenuItem(disabled=True) | MenuCheck(disabled=True) | MenuSub(disabled=True):
                pass  # the page greys it out; a forged event finds no handler
            case MenuItem(to=str() as page):
                node.on(name, go, page)
            case MenuItem(href=str() as url):
                node.on(name, go_url, url)
            case MenuItem(on_click=on_click) if on_click is not None:
                node.on(name, on_click, item.value)
            case MenuSub():
                _bind_items(node, item.items, name)
            case MenuCheck():
                _, setter = bind(item.checked, kind="MenuCheck")
                node.on(name, item.on_change or setter, clean=_clean_bool, carries=item.on_change is not None)
            case MenuRadio():
                _, setter = bind(item.value, kind="MenuRadio")
                for k, (value, _label) in enumerate(item.options):
                    node.on(f"{name}:{k}", item.on_change or setter, value)


@dataclass(frozen=True, slots=True)
class MenubarMenu:
    """A `Menubar` menu: the label in the bar and the items (the same as `DropdownMenu`)."""

    label: str
    items: Sequence[MenuEntry] = ()


class Menubar(Node):
    """Menu bar inside the window, like the shadcn one: click opens, hover switches menu,
    arrows walk between menus and items, Esc closes and returns focus.

    `Menubar(MenubarMenu("File", [MenuItem("Open", App.open, shortcut="Ctrl+O")]), MenubarMenu("Edit", [...]))`
    """

    kind = "menubar"

    def __init__(self, *menus: MenubarMenu, label: str | None = None, **props: Any) -> None:
        data = []
        for m, menu in enumerate(menus):
            if not isinstance(menu, MenubarMenu):
                raise TypeError(f"Menubar accepts MenubarMenu, got {type(menu).__name__}")
            # the item index carries the menu one ("1:3"): the JS emits `item:1:3` without knowing about bars
            data.append({"label": menu.label, "items": _menu_data(menu.items, f"{m}:")})
        super().__init__(menus=data, label=pick(label, "menu.label"), **props)
        for m, menu in enumerate(menus):
            _bind_items(self, menu.items, prefix=f"item:{m}")


class _Modal(Node):
    """Base of Dialog/Sheet: binds `open` to state and emits `change` False when the user closes."""

    def __init__(
        self,
        *children: Any,
        open: Any = False,
        title: str | None = None,
        description: str | None = None,
        on_change: Handler | None = None,
        **props: Any,
    ) -> None:
        current, setter = bind(open, kind=type(self).__name__)
        super().__init__(
            *children,
            open=bool(current),
            title=title,
            description=description,
            title_html=inline_html(title),
            description_html=inline_html(description),
            **props,
        )
        self.on("change", on_change or setter)


class _Panel(_Modal):
    """Base of Dialog/Sheet: adds `size` and `dismissable`."""

    def __init__(self, *children: Any, size: str = "md", dismissable: bool = True, **props: Any) -> None:
        if size not in _MODAL_SIZES:
            raise ValueError(f"size must be one of {_MODAL_SIZES}, got {size!r}")
        super().__init__(*children, size=size, dismissable=bool(dismissable), **props)


class Dialog(_Panel):
    """Modal window. Closing by Esc, backdrop click or button emits `"change"` False.

    `size` (`sm`, `md`, `lg`, `xl`, `full`) is the width; with `dismissable=False` the backdrop and Esc do not close:
    only the buttons (the header X and yours).

    `Dialog(Text("..."), open=Dash.show, title="Settings", description="...")`
    """

    kind = "dialog"


class Sheet(_Panel):
    """Panel that slides in from an edge (`side`: right/left/top/bottom). Closes like Dialog.

    `size` (`sm`, `md`, `lg`, `xl`, `full`) is the width (the height on `top`/`bottom`); `dismissable=False`
    as in `Dialog`.
    """

    kind = "sheet"

    def __init__(
        self,
        *children: Any,
        open: Any = False,
        title: str | None = None,
        description: str | None = None,
        side: Side = "right",
        on_change: Handler | None = None,
        **props: Any,
    ) -> None:
        if side not in ("right", "left", "top", "bottom"):
            raise ValueError(f"Sheet: invalid side: {side!r}")
        super().__init__(
            *children,
            open=open,
            title=title,
            description=description,
            on_change=on_change,
            side=side,
            **props,
        )


class Drawer(_Panel):
    """Drawer that rises from the bottom edge, with the shadcn handle (vaul). Closes like Dialog.

    `size` (`sm`, `md`, `lg`, `xl`, `full`) is the maximum height; with `dismissable=False` the backdrop, Esc and
    drag do not close. `content` is the width of the content column, centered in the drawer: `sm`, `md` (default),
    `lg`, `xl` or `full` (the whole drawer).

    `Drawer(Text("..."), open=Dash.drawer, title="Filters")`
    """

    kind = "drawer"

    def __init__(self, *children: Any, content: str = "md", **props: Any) -> None:
        if content not in _MODAL_SIZES:
            raise ValueError(f"content must be one of {_MODAL_SIZES}, got {content!r}")
        super().__init__(*children, content=content if content != "md" else None, **props)


_SIDES = ("top", "bottom", "left", "right")
_ALIGNS = ("start", "center", "end")


def _placement(side: str, align: str) -> None:
    if side not in _SIDES:
        raise ValueError(f"side must be one of {_SIDES}, got {side!r}")
    if align not in _ALIGNS:
        raise ValueError(f"align must be one of {_ALIGNS}, got {align!r}")


class Popover(Node):
    """Box attached to the trigger (`trigger_text` and/or `trigger_icon`); the children are the content.

    `variant`/`size` are those of the trigger `Button` (`variant="ghost", size="sm"` for the header). With `open=`
    (field or bool + `on_change=`) the app opens and closes the panel: `Popover(..., open=Dash.themes)`.
    `side` (`bottom`, `top`, `left`, `right`) and `align` (`start`, `center`, `end`) say where the panel appears;
    with no room on the requested side, it flips to the opposite.
    """

    kind = "popover"

    def __init__(
        self,
        *children: Any,
        trigger_text: str | None = None,
        trigger_icon: str | None = None,
        variant: str = "outline",
        size: str = "md",
        open: Any = None,
        on_change: Handler | None = None,
        side: str = "bottom",
        align: str = "start",
        **props: Any,
    ) -> None:
        if not trigger_text and not trigger_icon:
            raise ValueError("Popover needs trigger_text or trigger_icon")
        _placement(side, align)
        current, setter = bind(open, kind="Popover")
        super().__init__(
            *children,
            trigger_text=trigger_text,
            trigger_icon=icon_svg(trigger_icon) if trigger_icon else None,
            variant=variant,
            size=size,
            open=None if current is None else bool(current),
            side=side,
            align=align,
            **props,
        )
        if current is not None:
            self.on("change", on_change or setter)


class DropdownMenu(Node):
    """Trigger button that opens a menu (`role=menu`): items, shortcuts, arrows and Esc returns focus.

    `side` and `align` position the menu as in `Popover` (`align="end"` for a menu in the right corner).
    `variant` and `size` are those of the trigger `Button` (`variant="ghost", size="sm"` for a toolbar).
    """

    kind = "dropdown-menu"

    def __init__(
        self,
        trigger: str = "",
        *,
        items: Iterable[MenuEntry] = (),
        trigger_icon: str | None = None,
        variant: str = "outline",
        size: str = "md",
        side: str = "bottom",
        align: str = "start",
        **props: Any,
    ) -> None:
        _placement(side, align)
        entries = tuple(items)
        super().__init__(
            side=side,
            align=align,
            variant=variant,
            size=size,
            trigger=trigger,
            items=_menu_data(entries),
            trigger_icon=icon_svg(trigger_icon) if trigger_icon else None,
            **props,
        )
        _bind_items(self, entries)


class ContextMenu(Node):
    """Menu opened with the right button over the children; the items are the same as `DropdownMenu`."""

    kind = "context-menu"

    def __init__(
        self,
        *children: Any,
        items: Iterable[MenuEntry] = (),
        **props: Any,
    ) -> None:
        entries = tuple(items)
        super().__init__(*children, items=_menu_data(entries), **props)
        _bind_items(self, entries)


class CommandPalette(Node):
    """Global search: opens on its own with `Ctrl+K`/`⌘K`; the JS filters the items; arrows pick, Enter fires, Esc
    closes.

    `CommandPalette(open=Dash.palette, items=[MenuItem("Open", Dash.open)])`

    `on_query(state, text)` receives what was typed (after a pause; `""` on close); with it the page does not filter:
    the items shown are exactly what Python sent. `on_submit(state, text)`
    adds a row that uses the text, when no item matches; Enter picks it. `submit_label` is its label,
    with `{query}` in place of the text: `submit_label="Call {query}"`.
    """

    kind = "command-palette"

    def __init__(
        self,
        *,
        open: Any = False,
        items: Iterable[MenuEntry] = (),
        placeholder: str | None = None,
        on_change: Handler | None = None,
        on_query: Handler | None = None,
        on_submit: Handler | None = None,
        submit_label: str | None = None,
        **props: Any,
    ) -> None:
        entries = tuple(items)
        if any(isinstance(e, (MenuSub, MenuCheck, MenuRadio)) for e in entries):
            raise TypeError("CommandPalette does not accept MenuSub, MenuCheck or MenuRadio")
        submit_label = pick(submit_label, "palette.use", query="{query}")
        if "{query}" not in submit_label:
            raise ValueError(f"submit_label needs {{query}}, got {submit_label!r}")
        current, setter = bind(open, kind="CommandPalette")
        super().__init__(
            open=bool(current),
            items=_menu_data(entries),
            placeholder=placeholder,
            search_icon=icon_svg("search"),
            search=on_query is not None or None,
            submit_label=submit_label if on_submit is not None else None,
            **props,
        )
        self.on("change", on_change or setter)
        self.on("query", on_query, clean=_clean_query)
        self.on("submit", on_submit, clean=_clean_query)
        _bind_items(self, entries)


class Tooltip(Node):
    """Hint on hover or focus of the child: `Tooltip(Button("Save"), "Save (Ctrl+S)")`.

    `side` says which side it appears on: `top` (default), `bottom`, `left` or `right`; with no room, it flips to the
    opposite. `align` (`start`, `center`, `end`) aligns it along the child. Opens after `delay` seconds
    (keyboard focus opens at once); Esc closes.
    """

    kind = "tooltip"

    def __init__(
        self,
        child: Any = None,
        text: str = "",
        *,
        side: str = "top",
        align: str = "center",
        delay: float = 0.3,
        **props: Any,
    ) -> None:
        _placement(side, align)
        if delay < 0:
            raise ValueError(f"delay must not be negative, got {delay!r}")
        super().__init__(child, text=text, side=side, align=align, delay=float(delay), **props)


class _HoverCardContent(Node):
    kind = "hovercard-content"


class HoverCard(Node):
    """Card that appears on hover (or focus) of the trigger; disappears on leaving. JS only, no trip to Python.

    `HoverCard(Button("@ardor", variant="link"), Text("Python UI lib"))`, or the content through the block:
    `with HoverCard(Button("@ardor")): yield Text(...)`. Delays in seconds.
    """

    kind = "hovercard"

    def __init__(
        self, trigger: Any, *content: Any, open_delay: float = 0.7, close_delay: float = 0.3, **props: Any
    ) -> None:
        if trigger is None:
            raise ValueError("HoverCard needs a trigger")
        self._content = _HoverCardContent(*content)
        super().__init__(trigger, self._content, open_delay=float(open_delay), close_delay=float(close_delay), **props)

    def __enter__(self) -> Self:
        # the `with` block fills the card, not the HoverCard (which already has the trigger)
        if self._content.children:
            raise TypeError("HoverCard: pass the content as arguments or through the `with` block, not both")
        builder = current_builder()
        builder.add(self)
        builder.stack.append(self._content)
        self._entered = True
        return self
