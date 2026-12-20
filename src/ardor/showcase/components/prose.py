"""`prose`: running text with inline code."""

from __future__ import annotations

from typing import Any

from ardor import Markdown


def prose(text: str, *, muted: bool = True, size: str = "sm", **props: Any) -> Markdown:
    """Running text with inline `code` (Markdown), in the color and size of a documentation paragraph."""
    color = "var(--muted-foreground)" if muted else "var(--foreground)"
    return Markdown(text, css={"color": color, "font-size": f"var(--text-{size})"}, **props)
