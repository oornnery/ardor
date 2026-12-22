"""`Tree`: an ARIA tree of `TreeItem`s, with expansion and selection bound to state like the other controls."""

from __future__ import annotations

import functools
from collections.abc import Callable, Iterable, Iterator, Sequence
from dataclasses import dataclass
from typing import Any, Literal

from ...icons import icon_svg
from ...tree import Node, bind
from ..overlay import MenuEntry
from .extras import Handler, attach, menu_handler, move_handler, row_menus


@dataclass(frozen=True, slots=True)
class TreeItem:
    """`Tree` node: `TreeItem("db", "Database", [TreeItem("tables", "Tables")])`.

    `icon` is a Lucide name. `has_children=True` shows the expander before the children are loaded: opening it
    sends the usual toggle event, the app loads, then passes the children. `loading=True` shows a spinner row
    under the open item meanwhile.
    """

    id: str
    label: str
    children: tuple[TreeItem, ...] = ()
    icon: str | None = None
    has_children: bool = False
    loading: bool = False

    def __init__(
        self,
        id: str,
        label: str,
        children: Iterable[TreeItem] = (),
        *,
        icon: str | None = None,
        has_children: bool = False,
        loading: bool = False,
    ) -> None:
        object.__setattr__(self, "id", id)
        object.__setattr__(self, "label", label)
        object.__setattr__(self, "children", tuple(children))
        object.__setattr__(self, "icon", icon)
        object.__setattr__(self, "has_children", has_children)
        object.__setattr__(self, "loading", loading)

    def to_json(self) -> dict[str, Any]:
        out: dict[str, Any] = {"id": self.id, "label": self.label, "children": [c.to_json() for c in self.children]}
        if self.icon:
            out["icon"] = icon_svg(self.icon)
        if self.has_children or self.loading:
            out["lazy"] = True
        if self.loading:
            out["loading"] = True
        return out


type TreeMenu = Sequence[MenuEntry] | Callable[[TreeItem], Sequence[MenuEntry]]


def _walk_items(items: Iterable[TreeItem]) -> Iterator[TreeItem]:
    for item in items:
        yield item
        yield from _walk_items(item.children)


def _tree_pick_handler(by_key: dict[str, Any], on_pick: Handler | None, setter: Any) -> Handler | None:
    if on_pick is None and setter is None:
        return None

    def handler(state: Any, data: Any) -> None:
        if not isinstance(data, str) or data not in by_key:
            raise ValueError("invalid tree node")
        item_id = by_key[data]
        if on_pick is not None:
            on_pick(state, item_id)
        else:
            setter(state, item_id)

    return functools.wraps(on_pick)(handler) if on_pick is not None else handler  # wraps: the handler's owner state


def _tree_toggle_handler(
    by_key: dict[str, Any], on_toggle: Handler | None, setter: Any, current: list[Any]
) -> Handler | None:
    if on_toggle is None and setter is None:
        return None

    def handler(state: Any, data: Any) -> None:
        if not isinstance(data, (list, tuple)) or len(data) != 2:
            raise ValueError("invalid expansion")
        key, open_ = data
        if not isinstance(key, str) or key not in by_key or not isinstance(open_, bool):
            raise ValueError("invalid expansion")
        item_id = by_key[key]
        if on_toggle is not None:
            on_toggle(state, item_id, open_)
            return
        ids = list(current)
        if open_ and not any(str(value) == key for value in ids):
            ids.append(item_id)
        elif not open_:
            ids = [value for value in ids if str(value) != key]
        setter(state, tuple(ids))

    return functools.wraps(on_toggle)(handler) if on_toggle is not None else handler


class Tree(Node):
    """ARIA tree (arrows, Home/End, Enter). `expanded` and `selected` bind to state like the other controls.

    `Tree(items, expanded=Dash.expanded, selected=Dash.selected)`: `pick` (node id) and
    `toggle` (`[id, open]`) events. Without binding, the JS still opens/closes and selects locally.

    - `menu=[MenuItem("Rename", key="rename"), ...]` opens on right click, Shift+F10 or the Menu key;
      `on_menu(state, id, key)` gets the node id and the item's `key=` (or its index). `actions=` puts the same kind
      of menu behind a ⋯ button at the row's end, shown on hover and focus (Tab from the row reaches it), and calls
      `on_action(state, id, key)`. Either can be a function of the `TreeItem` for a menu per row (`[]`: none).
    - `on_move(state, move)` turns on dragging rows: onto a row makes it a child, between rows reorders; a closed
      branch opens after a short hover. Alt+Up/Down reorder, Alt+Left moves out a level, Alt+Right into the node
      above. `move` is a `TreeMove(id, parent, index)`; the app moves the item and passes the new items.
    - `variant="flush"` drops the card (border, radius, height cap) and draws rows like `NavItem`, for a `Sidebar`;
      `max_height` caps the height (CSS length or px; the card's default is 20rem).
    """

    kind = "tree"

    def __init__(
        self,
        nodes: Iterable[TreeItem] = (),
        *,
        expanded: Any = (),
        selected: Any = None,
        on_pick: Handler | None = None,
        on_toggle: Handler | None = None,
        menu: TreeMenu = (),
        on_menu: Handler | None = None,
        actions: TreeMenu = (),
        on_action: Handler | None = None,
        on_move: Handler | None = None,
        variant: Literal["card", "flush"] = "card",
        max_height: int | str | None = None,
        **props: Any,
    ) -> None:
        if variant not in ("card", "flush"):
            raise ValueError(f"Tree: variant must be 'card' or 'flush', got {variant!r}")
        items = tuple(nodes)
        every = tuple(_walk_items(items))
        by_key = {str(item.id): item.id for item in every}
        current_expanded, expanded_setter = bind(expanded, kind="Tree")
        current_selected, selected_setter = bind(selected, kind="Tree")
        opened = list(current_expanded) if isinstance(current_expanded, (list, tuple, set)) else []
        chosen = current_selected if str(current_selected) in by_key else None
        menu_data, menu_rows, menu_choices = row_menus(menu, every)
        act_data, act_rows, act_choices = row_menus(actions, every)
        data = [item.to_json() for item in items]
        attach(data, "menu", menu_rows)
        attach(data, "actions", act_rows)
        super().__init__(
            nodes=data,
            expanded=opened,
            selected=chosen,
            menu=menu_data,
            actions=act_data,
            actions_icon=icon_svg("ellipsis") if act_data or act_rows else None,
            movable=on_move is not None or None,
            variant=variant if variant != "card" else None,
            max_height=max_height,
            **props,
        )
        self.on("pick", _tree_pick_handler(by_key, on_pick, selected_setter))
        self.on("toggle", _tree_toggle_handler(by_key, on_toggle, expanded_setter, opened))
        self.on("menu", menu_handler(menu_choices, by_key, on_menu, "menu"))
        self.on("action", menu_handler(act_choices, by_key, on_action, "actions"))
        self.on("move", move_handler(items, by_key, on_move))
