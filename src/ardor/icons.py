"""Ícones Lucide (os mesmos do shadcn). O pacote leva todos; a página só recebe os que a view usa."""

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
    """O conteúdo interno do SVG (24×24, traço) do ícone `name`, por exemplo "server" ou "layout-dashboard"."""
    icons = _all()
    try:
        return icons[name]
    except KeyError:
        close = difflib.get_close_matches(name, icons, n=3)
        hint = f" Parecidos: {', '.join(close)}." if close else ""
        raise KeyError(f"ícone {name!r} não existe no Lucide.{hint}") from None


def icon_names() -> tuple[str, ...]:
    return tuple(sorted(_all()))
