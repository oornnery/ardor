"""Theme: tokens named like shadcn's, which become CSS variables (`--primary`, `--radius`...).

The defaults are shadcn's "neutral" theme (approximated). `App(tokens={...})` overrides the tokens in both
modes; `tokens_dark={...}` only in dark. When the theme is generated, text/background pairs are checked (AA contrast).
"""

from __future__ import annotations

import logging
import math
import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal

log = logging.getLogger("ardor")

LIGHT: dict[str, str] = {
    "radius": "0.625rem",
    # Geist (shadcn's font) when installed on the system; otherwise the system font. Dark inherits these.
    "font-sans": 'Geist, "Geist Sans", ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, sans-serif',
    "font-mono": '"Geist Mono", ui-monospace, SFMono-Regular, Menlo, Consolas, monospace',
    "background": "oklch(1 0 0)",
    "foreground": "oklch(0.145 0 0)",
    "card": "oklch(1 0 0)",
    "card-foreground": "oklch(0.145 0 0)",
    "popover": "oklch(1 0 0)",
    "popover-foreground": "oklch(0.145 0 0)",
    "primary": "oklch(0.205 0 0)",
    "primary-foreground": "oklch(0.985 0 0)",
    "secondary": "oklch(0.97 0 0)",
    "secondary-foreground": "oklch(0.205 0 0)",
    "muted": "oklch(0.97 0 0)",
    "muted-foreground": "oklch(0.52 0 0)",
    "accent": "oklch(0.97 0 0)",
    "accent-foreground": "oklch(0.205 0 0)",
    "destructive": "oklch(0.577 0.245 27.325)",
    "destructive-foreground": "oklch(0.985 0 0)",
    "success": "oklch(0.52 0.15 149)",
    "warning": "oklch(0.6 0.15 70)",
    "info": "oklch(0.55 0.15 250)",
    "border": "oklch(0.922 0 0)",
    "input": "oklch(0.922 0 0)",
    "ring": "oklch(0.708 0 0)",
    "chart-1": "oklch(0.646 0.222 41.116)",
    "chart-2": "oklch(0.6 0.118 184.704)",
    "chart-3": "oklch(0.398 0.07 227.392)",
    "chart-4": "oklch(0.828 0.189 84.429)",
    "chart-5": "oklch(0.769 0.188 70.08)",
    "sidebar": "oklch(0.985 0 0)",
    "sidebar-foreground": "oklch(0.145 0 0)",
    "sidebar-accent": "oklch(0.95 0 0)",
    "sidebar-accent-foreground": "oklch(0.205 0 0)",
    "sidebar-border": "oklch(0.922 0 0)",
}

DARK: dict[str, str] = {
    "background": "oklch(0.145 0 0)",
    "foreground": "oklch(0.985 0 0)",
    "card": "oklch(0.205 0 0)",
    "card-foreground": "oklch(0.985 0 0)",
    "popover": "oklch(0.205 0 0)",
    "popover-foreground": "oklch(0.985 0 0)",
    "primary": "oklch(0.922 0 0)",
    "primary-foreground": "oklch(0.205 0 0)",
    "secondary": "oklch(0.269 0 0)",
    "secondary-foreground": "oklch(0.985 0 0)",
    "muted": "oklch(0.269 0 0)",
    "muted-foreground": "oklch(0.708 0 0)",
    "accent": "oklch(0.269 0 0)",
    "accent-foreground": "oklch(0.985 0 0)",
    "destructive": "oklch(0.704 0.191 22.216)",
    "destructive-foreground": "oklch(0.145 0 0)",
    "success": "oklch(0.72 0.17 149)",
    "warning": "oklch(0.8 0.15 80)",
    "info": "oklch(0.72 0.13 250)",
    "border": "oklch(1 0 0 / 10%)",
    "input": "oklch(1 0 0 / 15%)",
    "ring": "oklch(0.556 0 0)",
    "chart-1": "oklch(0.58 0.22 264.376)",
    "chart-2": "oklch(0.696 0.17 162.48)",
    "chart-3": "oklch(0.769 0.188 70.08)",
    "chart-4": "oklch(0.627 0.265 303.9)",
    "chart-5": "oklch(0.645 0.246 16.439)",
    "sidebar": "oklch(0.205 0 0)",
    "sidebar-foreground": "oklch(0.985 0 0)",
    "sidebar-accent": "oklch(0.269 0 0)",
    "sidebar-accent-foreground": "oklch(0.985 0 0)",
    "sidebar-border": "oklch(1 0 0 / 10%)",
}

# Text/background pairs checked: (text, background).
CONTRAST_PAIRS = (
    ("foreground", "background"),
    ("muted-foreground", "background"),
    ("card-foreground", "card"),
    ("primary-foreground", "primary"),
    ("secondary-foreground", "secondary"),
    ("destructive-foreground", "destructive"),
    ("sidebar-foreground", "sidebar"),
)
AA_TEXT = 4.5
_TOKEN_NAME = re.compile(r"^[a-z][a-z0-9-]*$")
_UNSAFE_VALUE = re.compile(r"[;{}<>]")


def _check_tokens(tokens: Mapping[str, str]) -> dict[str, str]:
    clean = {}
    for name, value in tokens.items():
        name = name.replace("_", "-")
        if not _TOKEN_NAME.match(name) or _UNSAFE_VALUE.search(str(value)):
            raise ValueError(f"invalid token: {name}={value!r}")
        clean[name] = str(value)
    return clean


def _declarations(values: Mapping[str, str]) -> str:
    """`--name:value;...`: the body of a rule of CSS variables."""
    return ";".join(f"--{k}:{v}" for k, v in values.items())


def theme_css(tokens: Mapping[str, str] | None = None, tokens_dark: Mapping[str, str] | None = None) -> str:
    """The CSS variables of both modes, with the user's overrides."""
    light = LIGHT | _check_tokens(tokens or {})
    dark = DARK | _check_tokens(tokens or {}) | _check_tokens(tokens_dark or {})
    return f"@layer tokens{{:root{{{_declarations(light)}}}:root.dark{{{_declarations(dark)}}}}}"


def contrast_warnings(
    tokens: Mapping[str, str] | None = None, tokens_dark: Mapping[str, str] | None = None
) -> list[str]:
    """Pairs with contrast below AA (4.5:1). Colors that are not oklch() or #hex are ignored."""
    light = LIGHT | _check_tokens(tokens or {})
    dark = DARK | _check_tokens(tokens or {}) | _check_tokens(tokens_dark or {})
    found = []
    for mode, values in (("light", light), ("dark", dark)):
        for text, back in CONTRAST_PAIRS:
            a, b = luminance(values.get(text, "")), luminance(values.get(back, ""))
            if a is None or b is None:
                continue
            ratio = (max(a, b) + 0.05) / (min(a, b) + 0.05)
            if ratio < AA_TEXT:
                found.append(f"{mode} theme: --{text} on --{back} has contrast {ratio:.1f}:1 (minimum 4.5:1)")
    return found


# ---------------------------------------------------------------- appearance chosen at run time

# base color = the neutral theme with a hue: (hue, max chroma), approximating shadcn's zinc/slate/stone/gray
BASES: dict[str, tuple[float, float]] = {
    "neutral": (0, 0),
    "zinc": (286, 0.016),
    "slate": (257, 0.046),
    "stone": (56, 0.016),
    "gray": (264, 0.028),
}
ACCENTS: dict[str, float] = {
    "blue": 262,
    "violet": 293,
    "pink": 354,
    "red": 27,
    "orange": 47,
    "yellow": 85,
    "green": 150,
}
RADII = (0.0, 0.3, 0.5, 0.625, 0.75, 1.0)
SCALES = (90, 100, 110, 125)
_GRAY = re.compile(r"oklch\(([\d.]+) 0 0(\s*/\s*[\d.]+%)?\)")


@dataclass(frozen=True, slots=True)
class Look:
    """What the `Appearance` panel picks: mode, base color, accent, radius (rem), scale (%) and animations."""

    mode: Literal["light", "dark", "system"] = "system"
    base: str = "neutral"
    accent: str = "default"
    radius: float = 0.625
    scale: int = 100
    motion: bool = True


def _tint(value: str, hue: float, chroma: float) -> str:
    """Gray oklch(L 0 0) gets the hue; chroma is highest in the mid tones and vanishes at white and black."""

    def tinted(m: re.Match[str]) -> str:
        light = float(m[1])
        c = chroma * max(0.0, 1 - abs(light - 0.55) / 0.45)
        return f"oklch({m[1]} {c:.3f} {hue}{m[2] or ''})"

    return _GRAY.sub(tinted, value)


def _accent(hue: float) -> dict[str, str]:
    if hue == ACCENTS["yellow"]:  # yellow is only legible light, with dark text
        primary, fg = f"oklch(0.8 0.16 {hue})", "oklch(0.21 0 0)"
    else:
        primary, fg = f"oklch(0.5 0.2 {hue})", "oklch(0.985 0 0)"  # L 0.5: green passes 4.5:1
    return {"primary": primary, "primary-foreground": fg, "ring": primary}


def look_css(look: Look) -> str:
    """CSS for the appearance; goes after the tokens (same layer), so it wins over them."""
    hue, chroma = BASES[look.base]
    light = {k: _tint(v, hue, chroma) for k, v in LIGHT.items()} if chroma else {}
    dark = {k: _tint(v, hue, chroma) for k, v in DARK.items()} if chroma else {}
    if look.accent in ACCENTS:
        light |= _accent(ACCENTS[look.accent])
        dark |= _accent(ACCENTS[look.accent])
    light |= {"radius": f"{look.radius}rem", "scale": str(look.scale / 100)}
    css = f":root{{{_declarations(light)}}}:root.dark{{{_declarations(dark)}}}"
    if not look.motion:  # !important in an earlier layer beats all the others
        off = "transition:none!important;animation:none!important"
        # separate rules: a selector the engine does not know drops the whole rule
        css += f"*,*::before,*::after{{{off}}}::backdrop{{{off}}}::details-content{{{off}}}"
    return f"@layer tokens{{{css}}}"


# ---------------------------------------------------------------- color → luminance (WCAG)

_OKLCH = re.compile(r"^oklch\(\s*([\d.]+)(%?)\s+([\d.]+)\s+([\d.]+)\s*\)$")
_HEX = re.compile(r"^#([0-9a-fA-F]{6})$")


def _linear_from_oklch(lightness: float, chroma: float, hue: float) -> tuple[float, float, float]:
    a, b = chroma * math.cos(math.radians(hue)), chroma * math.sin(math.radians(hue))
    l_ = (lightness + 0.3963377774 * a + 0.2158037573 * b) ** 3
    m_ = (lightness - 0.1055613458 * a - 0.0638541728 * b) ** 3
    s_ = (lightness - 0.0894841775 * a - 1.2914855480 * b) ** 3
    return (
        4.0767416621 * l_ - 3.3077115913 * m_ + 0.2309699292 * s_,
        -1.2684380046 * l_ + 2.6097574011 * m_ - 0.3413193965 * s_,
        -0.0041960863 * l_ - 0.7034186147 * m_ + 1.7076147010 * s_,
    )


def luminance(color: str) -> float | None:
    """Relative luminance (0 to 1) of `oklch(L C H)` or `#rrggbb`; None for anything else."""
    color = color.strip()
    if match := _OKLCH.match(color):
        lightness = float(match[1]) / (100 if match[2] else 1)
        rgb = _linear_from_oklch(lightness, float(match[3]), float(match[4]))
    elif match := _HEX.match(color):
        raw = [int(match[1][i : i + 2], 16) / 255 for i in (0, 2, 4)]
        rgb = tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in raw)
    else:
        return None
    r, g, b = (min(max(c, 0.0), 1.0) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b
