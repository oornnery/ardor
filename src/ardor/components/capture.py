"""KeyCapture: a field that records a keyboard shortcut."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from ..tree import Node, bind

type Handler = Callable[..., Any]

_MODIFIERS = ("ctrl", "alt", "shift", "meta")


def _normalize_key(combo: str) -> str:
    from ..app import _normalize_key as normalize  # lazy: app.py imports the components

    return normalize(combo)


def _clean_combo(data: Any) -> str:
    """`""` (cleared) or a shortcut as `App(keys=)` writes it: modifiers in order, then one key that is not one."""
    if not isinstance(data, str):
        raise ValueError("shortcut text expected")
    if data and (_normalize_key(data) != data or data.rsplit("+", 1)[-1] in ("", *_MODIFIERS)):
        raise ValueError(f"not a shortcut: {data!r}")
    return data


class KeyCapture(Node):
    """Field that records a shortcut: focus it and press the keys. `KeyCapture(Prefs.palette_key)`.

    The value is the text `App(keys=)` and `set_keys` accept (`"ctrl+shift+k"`), so `set_keys({captured: handler})`
    works as is. A combination needs a key that is not a modifier. Esc cancels, Backspace or Delete clears (`""`),
    Tab moves on. While it records, the app shortcuts do not fire. Without visible text: `aria_label=`.
    `on_capture(state, text)` replaces the write to the field.
    """

    kind = "key-capture"

    def __init__(
        self,
        target: Any = "",
        *,
        on_capture: Handler | None = None,
        label: str | None = None,
        placeholder: str | None = None,
        disabled: bool | None = None,
        aria_label: str | None = None,
        **props: Any,
    ) -> None:
        if aria_label is not None and not (isinstance(aria_label, str) and aria_label.strip()):
            raise ValueError("KeyCapture: aria_label is a non-empty text")
        current, setter = bind(target, kind="KeyCapture")
        super().__init__(
            value=_normalize_key(current) if current else "",
            label=label,
            placeholder=placeholder,
            disabled=disabled,
            aria_label=aria_label,
            **props,
        )
        self.on("change", on_capture or setter, clean=_clean_combo, echo=on_capture is None)
