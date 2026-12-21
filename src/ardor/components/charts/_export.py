"""A chart as a standalone SVG (theme colours resolved) and the effect that saves it as a PNG or an SVG file."""

from __future__ import annotations

import math
import re
from typing import Any

from ...theme import DARK, LIGHT
from ...tree import Node, iter_nodes
from ..svg_export import ExportFormat, check_export, export_svg

THEMES = {"light": LIGHT, "dark": DARK}
FONT = "system-ui, -apple-system, 'Segoe UI', sans-serif"
# The page CSS of `.ui-chart`, as a standalone SVG needs it: the hover parts (dots, cursor) are not drawn.
STYLE = (
    f"text{{font-family:{FONT}}}"
    ".grid{stroke:var(--border);stroke-width:1}"
    ".tick,.caption,.key{fill:var(--muted-foreground);font-size:12px}.caption{font-size:13px}"
    ".key{dominant-baseline:central}.big{fill:var(--foreground);font-size:30px;font-weight:700}"
    ".dot,.cursor{display:none}.slice{stroke:var(--card);stroke-width:2;stroke-linejoin:round}"
    ".dot[data-sel]{display:inline;stroke:var(--foreground);stroke-width:2}"
    ".bar[data-sel],.slice[data-sel]{stroke:var(--foreground);stroke-width:2}"
)
_OKLCH = re.compile(r"oklch\(\s*([\d.]+)\s+([\d.]+)\s+([\d.]+)(?:\s*/\s*([\d.]+)%)?\s*\)")
_VAR = re.compile(r"var\(--([\w-]+)\)")
_VIEWBOX = re.compile(r'viewBox="0 0 ([\d.]+) ([\d.]+)"')
_DROP = re.compile(r' (?:data-tip|data-pick)="[^"]*"| tabindex="0"')  # page-only attributes
_SRGB_GAMMA = 1 / 2.4


def _gamma(v: float) -> float:
    v = max(0.0, min(1.0, v))
    return 12.92 * v if v <= 0.0031308 else 1.055 * v**_SRGB_GAMMA - 0.055


def _rgb(light: float, chroma: float, hue: float) -> tuple[float, float, float]:
    """OKLCH to sRGB (0..1), through Oklab."""
    a, b = chroma * math.cos(math.radians(hue)), chroma * math.sin(math.radians(hue))
    l_, m_, s_ = (
        light + 0.3963377774 * a + 0.2158037573 * b,
        light - 0.1055613458 * a - 0.0638541728 * b,
        light - 0.0894841775 * a - 1.2914855480 * b,
    )
    l3, m3, s3 = l_**3, m_**3, s_**3
    return (
        _gamma(4.0767416621 * l3 - 3.3077115913 * m3 + 0.2309699292 * s3),
        _gamma(-1.2684380046 * l3 + 2.6097574011 * m3 - 0.3413193965 * s3),
        _gamma(-0.0041960863 * l3 - 0.7034186147 * m3 + 1.7076147010 * s3),
    )


def _hex(color: str, under: tuple[float, ...] = (1.0, 1.0, 1.0)) -> tuple[str, tuple[float, ...]]:
    """`#rrggbb` of an `oklch(...)` token (an alpha is mixed over `under`) and its 0..1 channels."""
    match = _OKLCH.fullmatch(color.strip())
    if match is None:
        raise ValueError(f"chart_svg: cannot read the theme colour {color!r}")
    light, chroma, hue, alpha = match.groups()
    mix = float(alpha) / 100 if alpha else 1.0
    channels = tuple(
        mix * c + (1 - mix) * u for c, u in zip(_rgb(float(light), float(chroma), float(hue)), under, strict=True)
    )
    return "#" + "".join(f"{round(c * 255):02x}" for c in channels), channels


def chart_svg(chart: Node, *, theme: str = "light") -> str:
    """The chart as a standalone SVG document: the theme colours (`theme` "light" or "dark") are written in as hex,
    so it opens anywhere, with no CSS or script. Raises `ValueError` for a node that is not a chart."""
    tokens = THEMES.get(theme)
    if tokens is None:
        raise ValueError(f"chart_svg: theme must be 'light' or 'dark', got {theme!r}")
    svg: str = chart.props.get("svg", "") if isinstance(chart, Node) and chart.kind == "chart" else ""
    box = _VIEWBOX.search(svg)
    if box is None:
        raise ValueError(f"chart_svg: not a chart: {chart!r:.60}")
    card = _hex(tokens["card"])[1]

    def token(match: re.Match[str]) -> str:
        name = match.group(1)
        if name not in tokens:
            raise ValueError(f"chart_svg: unknown theme colour --{name}")
        return _hex(tokens[name], card)[0]

    width, height = box.groups()
    head = f'<svg width="{width}" height="{height}" '
    inner = _DROP.sub("", svg).replace("<svg ", head, 1)
    start = inner.index(">") + 1
    back = '<rect width="100%" height="100%" fill="var(--card)"/>'
    return _VAR.sub(token, f"{inner[:start]}<style>{STYLE}</style>{back}{inner[start:]}")


def export_chart(
    key: str | int, *, name: str = "chart.png", format: ExportFormat = "png", scale: float = 2, theme: str | None = None
) -> None:
    """Saves the chart with this `key=` as a PNG (or, with `format="svg"`, the `chart_svg` text), in any mode: native
    mode asks where to save it, `--web` downloads `name`. `scale` is pixels per drawing unit (the viewBox is 480
    wide); `theme` is "light" or "dark", by default the app's (light for "system"). Call it from a handler."""
    check_export(name, scale, format)
    if theme not in (None, *THEMES):
        raise ValueError(f"export_chart: theme must be 'light' or 'dark', got {theme!r}")

    def make(session: Any) -> str:
        found = next((n for n in iter_nodes(session.screen.tree) if n.key == key and n.kind == "chart"), None)
        if found is None:
            raise ValueError(f"export_chart({key!r}): no chart with that key on screen")
        return chart_svg(found, theme=theme or ("dark" if session.theme == "dark" else "light"))

    export_svg(make, name=name, scale=scale, format=format, effect="export_chart")
