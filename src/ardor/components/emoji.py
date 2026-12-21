"""`EmojiPicker`: a popover with a search field, category tabs and a grid of emoji."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from ..icons import icon_svg
from ..l10n import pick, t
from ..tree import Node, bind
from ._validate import Handler, _clean_handler
from .emoji_data import CATEGORIES, EMOJI
from .overlay import Popover

__all__ = ["EmojiPicker", "check_emoji"]
MAX_RECENT = 24  # emoji of the "Recent" tab
_NAMES = {glyph: name for *_, items in CATEGORIES for glyph, name in items}


def check_emoji(value: Any) -> str:
    """`value` if it is one of the emoji the picker offers; `ValueError` otherwise."""
    if not isinstance(value, str) or value not in EMOJI:
        raise ValueError("not an emoji of the picker")
    return value


def _groups() -> list[dict[str, Any]]:
    return [
        {"title": title, "icon": icon_svg(icon), "items": [list(item) for item in items]}
        for _, icon, title, items in CATEGORIES
    ]


class _Panel(Node):
    """What the popover holds: the search, the tabs and the grid (all in the page, no round trip while typing)."""

    kind = "emoji-panel"

    def __init__(self, current: str, recent: tuple[str, ...], **props: Any) -> None:
        super().__init__(groups=_groups(), value=current, recent=list(recent), clock=icon_svg("clock"), **props)


class EmojiPicker(Popover):
    """Emoji picker: `EmojiPicker(Page.icon)` or `EmojiPicker(icon, on_pick=Page.set_icon)`.

    The trigger shows the current emoji (`target`, a field or a value; empty shows `trigger_text`, "Pick an emoji" by
    default). The panel has a search over the emoji names, tabs per category and a grid: arrows move, Enter or a click
    picks and closes, Esc closes. `recent` (up to 24 emoji) fills a first "Recent" tab. A pick writes the field, or
    calls `on_pick(state, emoji)`; only an emoji the picker offers gets through, anything else is refused. The
    other arguments are those of `Popover` (`variant`, `size`, `side`, `align`, `cls`).
    """

    def __init__(
        self,
        target: Any = "",
        *,
        on_pick: Handler | None = None,
        recent: Iterable[str] = (),
        trigger_text: str | None = None,
        variant: str = "outline",
        size: str = "md",
        **props: Any,
    ) -> None:
        current, setter = bind(target, kind="EmojiPicker")
        current = check_emoji(current) if current else ""
        seen = tuple(dict.fromkeys(check_emoji(e) for e in recent))
        if len(seen) > MAX_RECENT:
            raise ValueError(f"EmojiPicker: up to {MAX_RECENT} recent emoji")
        trigger_text = pick(trigger_text, "emoji.pick")
        panel = _Panel(current, seen, label=t("emoji.panel_label", text=trigger_text))
        if on_pick:
            panel.on("pick", on_pick, clean=check_emoji)
        else:
            panel.on("pick", _clean_handler(check_emoji, setter))
        super().__init__(
            panel,
            trigger_text=current or trigger_text,
            variant=variant,
            size=size,
            tooltip=_NAMES.get(current),
            **props,
        )
