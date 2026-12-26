"""shadcn/ui groups: ButtonGroup, InputGroup, Item (and ItemGroup) and Resizable."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Sequence
from typing import Any, Literal

from ..icons import icon_svg
from ..tree import UNSET, Node, Text, bind
from ._validate import _clean_number, _clean_text
from .content import Icon
from .form import _debounce
from .markdown import inline_html

type Handler = Callable[..., Any]
type Orientation = Literal["horizontal", "vertical"]
type Align = Literal["start", "end"]

_LENGTH = re.compile(r"^\d+(?:\.\d+)?(?:px|rem|em|ch|vw)$")


def _css_length(value: float | str | None, who: str) -> str | None:
    """Width in px (number) or a simple CSS length ("40rem"); returns the CSS text."""
    if value is None:
        return None
    if isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0:
        return f"{value:g}px"
    if isinstance(value, str) and _LENGTH.match(value):
        return value
    raise ValueError(f"{who}: a positive number (px) or a CSS length like '40rem', got {value!r}")


# ---------------------------------------------------------------- ButtonGroup


class ButtonGroup(Node):
    """Joined controls, with merged borders and radii: `Button`, `Input`, `Select` and `Separator`.

    `with ButtonGroup(): yield Button("Yes"); yield Button("No")`
    """

    kind = "button-group"

    def __init__(
        self, *children: Any, orientation: Orientation = "horizontal", label: str | None = None, **props: Any
    ) -> None:
        if orientation not in ("horizontal", "vertical"):
            raise ValueError(f"ButtonGroup: orientation must be 'horizontal' or 'vertical', got {orientation!r}")
        super().__init__(*children, orientation=orientation, label=label, **props)


# ---------------------------------------------------------------- InputGroup


class InputGroupAddon(Node):
    """`InputGroup` addon, at the start or end of the field (`InputGroup` mounts this node itself)."""

    kind = "input-group-addon"

    def __init__(self, *children: Any, align: Align = "start", **props: Any) -> None:
        super().__init__(*children, align=align, **props)


def _parts(items: Any) -> list[Node]:
    """`str` becomes muted text; a node or a list of nodes goes in as is."""
    parts = [items] if isinstance(items, (str, Node)) else list(items)
    return [Text(p, muted=True, size="sm") if isinstance(p, str) else p for p in parts]


class InputGroup(Node):
    """Field with addons inside the same border; focus highlights the whole group.

    `InputGroup(s.url, start="https://", end=Button("Copy", variant="ghost"))`
    `InputGroup(s.q, icon="search", end=Kbd("/"), placeholder="Search")`

    `start`/`end` accept text, a node (`Icon`, `Button`, `Kbd`, `Spinner`) or a list of them.
    Binds to a `Field` like `Input` and has the same `label`, `description`, `error` and `debounce`.
    """

    kind = "input-group"

    def __init__(
        self,
        target: Any = "",
        *,
        start: str | Node | Sequence[str | Node] = (),
        end: str | Node | Sequence[str | Node] = (),
        icon: str | None = None,
        label: str | None = None,
        placeholder: str | None = None,
        description: str | None = None,
        error: str | None = None,
        type: Literal["text", "password", "email", "search", "url", "tel", "number"] = "text",
        on_change: Handler | None = None,
        on_submit: Handler | None = None,
        value: Any = UNSET,
        disabled: bool | None = None,
        debounce: int = 0,
        **props: Any,
    ) -> None:
        current, setter = bind(target, kind="InputGroup")
        lead = ([Icon(icon)] if icon else []) + _parts(start)
        trail = _parts(end)
        super().__init__(
            *([InputGroupAddon(*lead, align="start")] if lead else []),
            *([InputGroupAddon(*trail, align="end")] if trail else []),
            debounce=_debounce(debounce),
            value=str(current),
            label=label,
            placeholder=placeholder,
            description=description,
            description_html=inline_html(description),
            error=error,
            type=type,
            disabled=disabled,
            **props,
        )
        self.on("change", on_change or setter, value, clean=_clean_text, echo="leave" if on_change else False)
        self.on("submit", on_submit, value)


# ---------------------------------------------------------------- Item


class ItemGroup(Node):
    """List of `Item`. A `Separator()` between them becomes the list divider."""

    kind = "item-group"


class ItemMedia(Node):
    """Item media: `variant="icon"` (bordered square), "image" (thumbnail) or "default" (as given)."""

    kind = "item-media"

    def __init__(self, *children: Any, variant: Literal["default", "icon", "image"] = "default", **props: Any) -> None:
        super().__init__(*children, variant=variant, **props)


class ItemContent(Node):
    """Item text column: `ItemTitle` and `ItemDescription`."""

    kind = "item-content"


class ItemTitle(Node):
    kind = "item-title"

    def __init__(self, text: str = "", **props: Any) -> None:
        super().__init__(text=text, text_html=inline_html(text), **props)


class ItemDescription(Node):
    kind = "item-description"

    def __init__(self, text: str = "", **props: Any) -> None:
        super().__init__(text=text, text_html=inline_html(text), **props)


class ItemActions(Node):
    """Item actions, aligned right."""

    kind = "item-actions"


class Item(Node):
    """List row with media, title, description and actions. `on_click` makes it clickable (Enter/Space too).

    `Item(title="Ann", description="ann@x.com", icon="user", actions=[Button("Open", size="sm")])`

    `title` and `description` take inline Markdown: `markdown_escape` keeps a text the app did not write as it is.
    Children come after the `icon` or `media` and before the title.

    `inset=True` pads the row on the left by the width of an `icon` or `media` (as shadcn's `inset` on menu items), so
    the text of a row with none lines up with the text of rows that have one. `variant="flush"` drops the side padding
    and the radius, for rows that fill a panel edge to edge. `actions_on_hover=True` shows the actions only while the
    row is hovered or has focus inside (always on touch screens).
    """

    kind = "item"

    def __init__(
        self,
        *children: Any,
        title: str | None = None,
        description: str | None = None,
        icon: str | None = None,
        media: Node | None = None,
        actions: Iterable[Any] | Node = (),
        variant: Literal["default", "outline", "muted", "flush"] = "default",
        size: Literal["default", "sm"] = "default",
        inset: bool = False,
        actions_on_hover: bool = False,
        on_click: Handler | None = None,
        value: Any = UNSET,
        **props: Any,
    ) -> None:
        if variant not in ("default", "outline", "muted", "flush") or size not in ("default", "sm"):
            raise ValueError(f"Item: invalid variant {variant!r} or size {size!r}")
        if not isinstance(inset, bool) or not isinstance(actions_on_hover, bool):
            raise ValueError(
                f"Item: inset and actions_on_hover must be True or False, got {inset!r}, {actions_on_hover!r}"
            )
        parts: list[Any] = []
        if icon:
            parts.append(ItemMedia(Icon(icon), variant="icon"))
        elif media is not None:
            parts.append(ItemMedia(media))
        parts += children
        if title is not None or description is not None:
            text: list[Node] = [ItemTitle(title)] if title is not None else []
            text += [ItemDescription(description)] if description is not None else []
            parts.append(ItemContent(*text))
        acts = [actions] if isinstance(actions, Node) else list(actions)
        if acts:
            parts.append(ItemActions(*acts))
        super().__init__(
            *parts, variant=variant, size=size, inset=inset or None, actions_on_hover=actions_on_hover or None, **props
        )
        self.on("click", on_click, value)


# ---------------------------------------------------------------- Resizable


class Resizable(Node):
    """Panels with draggable dividers (arrows move the focused divider; Shift moves more; Home/End go to the limits).

    `Resizable(a, b, c, sizes=[20, 60, 20], minimum=10, with_handle=True)`
    `sizes` are percentages (sum 100; default: equal) and accept a field: `Resizable(a, b, sizes=Dash.sizes)`.
    `minimum` is the minimum percentage of each panel (a number, or a list with one per panel).
    `on_change` receives the list of sizes when the divider is released.
    `stack_below=640` (px, or a CSS length like `"40rem"`) stacks the panels, without a divider, when the
    Resizable gets narrower than that. Only applies horizontally.
    """

    kind = "resizable"

    def __init__(
        self,
        *children: Any,
        sizes: Any = None,
        minimum: float | Sequence[float] = 10,
        orientation: Orientation = "horizontal",
        with_handle: bool = False,
        on_change: Handler | None = None,
        stack_below: float | str | None = None,
        **props: Any,
    ) -> None:
        if orientation not in ("horizontal", "vertical"):
            raise ValueError(f"Resizable: orientation must be 'horizontal' or 'vertical', got {orientation!r}")
        current, setter = bind(sizes, kind="Resizable") if sizes is not None else (None, None)
        super().__init__(
            *children,
            sizes=None if current is None else [float(n) for n in current],
            minimum=minimum if isinstance(minimum, (int, float)) else [float(n) for n in minimum],
            orientation=orientation,
            grip=icon_svg("grip-vertical") if with_handle else None,
            stack_below=_css_length(stack_below, "Resizable: stack_below"),
            **props,
        )
        self._check(len(self.children) or None)
        self.on("change", on_change or setter)

    def _check(self, count: int | None) -> None:
        """Validate what can be validated now; `count` is None while the `with` block is still open."""
        sizes, minimum = self.props.get("sizes"), self.props["minimum"]
        if count is not None and count < 2:
            raise TypeError(f"Resizable requires at least two panels, got {count}")
        if sizes is not None:
            if count is not None and len(sizes) != count:
                raise ValueError(f"Resizable: {len(sizes)} sizes for {count} panels")
            if abs(sum(sizes) - 100) > 0.5:
                raise ValueError(f"Resizable: sizes must sum to 100, got {sum(sizes):g}")
            floor = minimum if isinstance(minimum, list) else [minimum] * len(sizes)
            if len(floor) != len(sizes) or any(s < m for s, m in zip(sizes, floor, strict=True)):
                raise ValueError("Resizable: each size must be >= minimum (and minimum must have one per panel)")

    def __exit__(self, *exc: object) -> None:
        super().__exit__(*exc)
        if not exc[0]:
            self._check(len(self.children))


class SidePanel(Node):
    """Side panel with a drag handle on the inner edge: only it resizes, the page beside it does not.

    `SidePanel(Text("Menu"), size=Dash.width, minimum=160, maximum=480, side="left")`
    `size` is the width in px and accepts a state field (writes on handle release); arrows move 8 px (Shift 32);
    Home/End go to the minimum and maximum. `side` says which side of the page the panel sits on ("left" or "right").
    Put it in a `Row` beside the content: `with Row(): yield SidePanel(...); yield Page(...)`.
    """

    kind = "sidepanel"

    def __init__(
        self,
        *children: Any,
        size: Any = 280,
        minimum: float = 160,
        maximum: float = 480,
        side: Literal["left", "right"] = "left",
        on_change: Handler | None = None,
        **props: Any,
    ) -> None:
        if side not in ("left", "right"):
            raise ValueError(f"SidePanel: side must be 'left' or 'right', got {side!r}")
        if not 0 < minimum <= maximum:
            raise ValueError(f"SidePanel: needs 0 < minimum <= maximum, got {minimum} and {maximum}")
        current, setter = bind(size, kind="SidePanel")
        width = _clean_number(current, minimum=minimum, maximum=maximum)
        super().__init__(*children, size=width, minimum=minimum, maximum=maximum, side=side, **props)
        self.on(
            "change",
            on_change or setter,
            clean=lambda data: _clean_number(data, minimum=minimum, maximum=maximum, integer=True),
        )
