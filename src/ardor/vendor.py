"""Third-party JS libs (mermaid, leaflet, xterm, codemirror, pdf.js) ship in the package (`libs/`) and load when used.

The transports tell the page where to fetch them (`urls`).
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

ROOT = Path(__file__).parent / "libs"
LIBS = ("mermaid", "leaflet", "xterm", "codemirror", "pdfjs")  # lib name in the renderer = folder name


def path(lib: str) -> Path:
    """The lib's folder."""
    return ROOT / lib


def urls(url_of: Callable[[str, Path], str]) -> dict[str, str]:
    """URL of each lib, in the form the transport can serve."""
    return {lib: url_of(lib, path(lib)) for lib in LIBS}
