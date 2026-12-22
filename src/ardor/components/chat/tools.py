"""The tools menu of a `ChatInput`: checkable tools the model may use (search, code, files...)."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any

from ...l10n import t
from ...tree import Args
from .._validate import _clean_bool
from ..overlay import DropdownMenu, MenuCheck

_MAX_TOOLS = 30


@dataclass(frozen=True, slots=True)
class ChatToolOption:
    """One tool in the `ChatInput` tools menu: `ChatToolOption("search", "Search", icon="globe", checked=True)`.
    `id` names the tool in `on_tools(state, id, checked)`; `icon` is a Lucide name."""

    id: str
    label: str
    icon: str | None = None
    checked: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.id, str) or not self.id or not isinstance(self.label, str) or not self.label:
            raise ValueError(f"ChatToolOption needs an `id` and a `label` (non-empty text), got {self!r}")


def tools_menu(tools: Iterable[ChatToolOption], on_tools: Callable[..., Any]) -> DropdownMenu:
    """The menu `ChatInput(tools=..., on_tools=...)` puts first in its controls."""
    options = tuple(tools)
    if len({o.id for o in options}) != len(options) or len(options) > _MAX_TOOLS:
        raise ValueError(f"ChatInput tools need different ids, at most {_MAX_TOOLS}")
    on = sum(o.checked for o in options)
    menu = DropdownMenu(
        f"{t('chat.tools')} · {on}" if on else t("chat.tools"),
        items=[MenuCheck(o.label, o.checked, on_change=on_tools, icon=o.icon) for o in options],
        trigger_icon="wrench",
        variant="ghost",
        size="sm",
        side="top",
        key="chat-tools",
    )
    for index, option in enumerate(options):  # the handler gets which tool changed, then the new state
        menu.on(f"item:{index}", on_tools, clean=lambda data, id=option.id: Args((id, _clean_bool(data))))
    return menu
