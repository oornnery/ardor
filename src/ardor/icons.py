"""Lucide icons (the same as shadcn's). The package ships all of them; the page only receives the ones the view uses."""

from __future__ import annotations

import difflib
import json
from functools import cache
from pathlib import Path

ICONS_FILE = Path(__file__).resolve().parent / "static" / "icons.json"


@cache
def _all() -> dict[str, str]:
    return json.loads(ICONS_FILE.read_text(encoding="utf-8"))


def icon_svg(name: str) -> str:
    """The inner content of the SVG (24×24, stroke) of icon `name`, for example "server" or "layout-dashboard"."""
    icons = _all()
    try:
        return icons[name]
    except KeyError:
        close = difflib.get_close_matches(name, icons, n=3)
        hint = f" Similar: {', '.join(close)}." if close else ""
        raise KeyError(f"icon {name!r} does not exist in Lucide.{hint}") from None


def icon_names() -> tuple[str, ...]:
    return tuple(sorted(_all()))
