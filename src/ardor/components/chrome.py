"""App chrome pieces: theme moon, header search, floating button, shortcuts and the appearance panel."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import fields, replace
from typing import Any

from ..effects.effects import set_theme
from ..icons import icon_svg
from ..l10n import pick
from ..theme import ACCENTS, BASES, RADII, SCALES, Look, look_css
from ..tree import UNSET, Node, bind
from ._validate import _clean_handler

type Handler = Callable[..., Any]

MODES = (("light", "Light", "sun"), ("dark", "Dark", "moon"), ("system", "System", "monitor"))
ACCENT_LABELS = {
    "blue": "Blue",
    "violet": "Violet",
    "pink": "Pink",
    "red": "Red",
    "orange": "Orange",
    "yellow": "Yellow",
    "green": "Green",
}
# Appearance panel labels: what `Appearance(labels=...)` can replace (key -> default text).
APPEARANCE_LABELS = {
    "title": "Appearance",
    "description": "Applies instantly.",
    "mode": "Mode",
    "base": "Base color",
    "accent": "Accent",
    "radius": "Radius",
    "scale": "Scale",
    "motion": "Animations",
    "motion_description": "Off, takes effect instantly.",
    "default": "Default",
    **{mode: label for mode, label, _ in MODES},
    **ACCENT_LABELS,
}


def _clean_labels(labels: Mapping[str, str] | None) -> dict[str, str]:
    """Merge the given labels into the defaults; an unknown key or non-text value raises ValueError."""
    labels = {} if labels is None else labels
    if not isinstance(labels, Mapping):
        raise ValueError("Appearance: labels is a dict of text to text")
    bad = [k for k in labels if k not in APPEARANCE_LABELS]
    if bad or not all(isinstance(v, str) for v in labels.values()):
        raise ValueError(f"Appearance: labels accepts only texts, under the keys {', '.join(APPEARANCE_LABELS)}")
    return {**APPEARANCE_LABELS, **labels}


def _theme_mode(mode: Any) -> str:
    """Validate the mode the page sent and apply the theme; the user handler receives "light" or "dark"."""
    if mode not in ("light", "dark"):
        raise ValueError("theme expected: light or dark")
    set_theme(mode)
    return mode


def _theme_handler(setter: Any) -> Handler:
    def handler(state: Any, mode: Any) -> None:
        _theme_mode(mode)
        if setter is not None:
            setter(state, mode == "dark")

    return handler


class ThemeToggle(Node):
    """The moon (or sun) that toggles light/dark, in the header corner as in the shadcn templates.

    `ThemeToggle()` needs no field; `ThemeToggle(S.dark)` also writes the field, for whoever reads the theme from State.
    `on_change=S.themed` runs after the theme changes and receives "light" or "dark".
    """

    kind = "theme-toggle"

    def __init__(self, target: Any = None, *, on_change: Handler | None = None, **props: Any) -> None:
        _current, setter = bind(target)
        super().__init__(moon=icon_svg("moon"), sun=icon_svg("sun"), **props)
        if on_change is not None:
            self.on("change", on_change, clean=_theme_mode)
        else:
            self.on("change", _theme_handler(setter))


class SearchButton(Node):
    """Fake header search field, with the shortcut as chips. Without `on_click`, opens the mounted `CommandPalette`."""

    kind = "search-button"

    def __init__(
        self,
        text: str | None = None,
        *,
        on_click: Handler | None = None,
        value: Any = UNSET,
        shortcut: str = "ctrl+k",
        **props: Any,
    ) -> None:
        super().__init__(
            text=pick(text, "palette.placeholder"), shortcut=shortcut, search_icon=icon_svg("search"), **props
        )
        self.on("click", on_click, value)


class Fab(Node):
    """Round floating button in the bottom-right corner. `label` is the name read by the screen reader and the
    tooltip."""

    kind = "fab"

    def __init__(
        self, icon: str, label: str, *, on_click: Handler | None = None, value: Any = UNSET, **props: Any
    ) -> None:
        super().__init__(icon=icon_svg(icon), label=label, **props)
        self.on("click", on_click, value)


class Shortcuts(Node):
    """Shortcut list in groups, in two columns (put it inside a `Dialog`).

    `Shortcuts({"General": [("ctrl+k", "Search"), ("ctrl+b", "Collapse the bar")], "List": [("up", "Previous")]})`
    """

    kind = "shortcuts"

    def __init__(self, groups: Mapping[str, Iterable[tuple[str, str]]], **props: Any) -> None:
        data = [{"title": title, "keys": [[keys, text] for keys, text in rows]} for title, rows in groups.items()]
        super().__init__(groups=data, **props)


def _swatch(hue: float, chroma: float) -> str:
    return f"oklch(0.6 {chroma} {hue})"


def _clean_look(data: Any) -> Look:
    """The JS sends the whole appearance; each field must be one of the panel options."""
    if not isinstance(data, dict):
        raise ValueError("appearance expected")
    look = replace(Look(), **{f.name: data[f.name] for f in fields(Look) if f.name in data})
    if (
        look.mode not in {m for m, *_ in MODES}
        or look.base not in BASES
        or (look.accent != "default" and look.accent not in ACCENTS)
        or look.radius not in RADII
        or look.scale not in SCALES
        or not isinstance(look.motion, bool)
    ):
        raise ValueError("appearance not in options")
    return look


class Appearance(Node):
    """Appearance panel (mode, base color, accent, radius, scale and animations), like the shadcn one.

    Binds to a `Look` field: `Popover(Button(icon="moon"), Appearance(S.look))`. Applies at once; to keep it
    across openings, save `state.look` wherever you prefer. Holds while the panel is in the tree.
    `heading=False` removes the title, to put the panel in a `Card` that already has its own.
    `on_change=S.restyle` replaces the write to the field and receives the validated `Look`.
    `labels={"title": "Appearance", "mode": "Mode"}` replaces the panel texts (partial dict; the rest stays in
    English). Keys: title, description, mode, base, accent, radius, scale, motion, motion_description,
    default, light, dark, system and the name of each accent (blue, violet, pink, red, orange, yellow, green).
    """

    kind = "appearance"

    def __init__(
        self,
        target: Any = None,
        *,
        on_change: Handler | None = None,
        value: Any = UNSET,
        labels: Mapping[str, str] | None = None,
        **props: Any,
    ):
        text = _clean_labels(labels)
        current, setter = bind(target if target is not None else Look(), kind="Appearance")
        look = current if isinstance(current, Look) else Look()
        super().__init__(
            mode=look.mode,
            base=look.base,
            accent=look.accent,
            radius=look.radius,
            scale=look.scale,
            motion=look.motion,
            css=look_css(look),
            labels=text,
            modes=[[m, text[m], icon_svg(icon)] for m, _, icon in MODES],
            bases=[[name, name.capitalize(), _swatch(h, c or 0)] for name, (h, c) in BASES.items()],
            accents=[["default", text["default"], "var(--foreground)"]]
            + [[name, text[name], _swatch(h, 0.2)] for name, h in ACCENTS.items()],
            radii=list(RADII),
            scales=list(SCALES),
            **props,
        )
        if on_change is not None:
            self.on("change", on_change, value, clean=_clean_look)
        else:
            self.on("change", _clean_handler(_clean_look, setter))
