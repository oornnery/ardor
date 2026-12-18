"""Tema: tokens com os nomes do shadcn, que viram variáveis CSS (`--primary`, `--radius`...).

Os valores padrão são o tema "neutral" do shadcn (aproximados). `App(tokens={...})` troca os tokens nos dois
modos; `tokens_dark={...}` só no escuro. Ao gerar o tema, os pares texto/fundo são conferidos (contraste AA).
"""

from __future__ import annotations

import logging
import math
import re
from collections.abc import Mapping

log = logging.getLogger("leve")

LIGHT: dict[str, str] = {
    "radius": "0.625rem",
    # Geist (fonte do shadcn) quando instalada no sistema; senão a do sistema. O escuro herda estas.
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
    "sidebar": "oklch(0.205 0 0)",
    "sidebar-foreground": "oklch(0.985 0 0)",
    "sidebar-accent": "oklch(0.269 0 0)",
    "sidebar-accent-foreground": "oklch(0.985 0 0)",
    "sidebar-border": "oklch(1 0 0 / 10%)",
}

# Pares texto/fundo conferidos: (texto, fundo).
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
            raise ValueError(f"token inválido: {name}={value!r}")
        clean[name] = str(value)
    return clean


def theme_css(tokens: Mapping[str, str] | None = None, tokens_dark: Mapping[str, str] | None = None) -> str:
    """As variáveis CSS dos dois modos, com as trocas do usuário."""
    light = LIGHT | _check_tokens(tokens or {})
    dark = DARK | _check_tokens(tokens or {}) | _check_tokens(tokens_dark or {})
    body = lambda values: ";".join(f"--{k}:{v}" for k, v in values.items())  # noqa: E731
    return f"@layer tokens{{:root{{{body(light)}}}:root.dark{{{body(dark)}}}}}"


def contrast_warnings(
    tokens: Mapping[str, str] | None = None, tokens_dark: Mapping[str, str] | None = None
) -> list[str]:
    """Pares com contraste abaixo de AA (4,5:1). Cores que não são oklch() ou #hex são ignoradas."""
    light = LIGHT | _check_tokens(tokens or {})
    dark = DARK | _check_tokens(tokens or {}) | _check_tokens(tokens_dark or {})
    found = []
    for mode, values in (("claro", light), ("escuro", dark)):
        for text, back in CONTRAST_PAIRS:
            a, b = luminance(values.get(text, "")), luminance(values.get(back, ""))
            if a is None or b is None:
                continue
            ratio = (max(a, b) + 0.05) / (min(a, b) + 0.05)
            if ratio < AA_TEXT:
                found.append(f"tema {mode}: --{text} sobre --{back} tem contraste {ratio:.1f}:1 (mínimo 4,5:1)")
    return found


# ---------------------------------------------------------------- cor → luminância (WCAG)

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
    """Luminância relativa (0 a 1) de `oklch(L C H)` ou `#rrggbb`; None para o resto."""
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
