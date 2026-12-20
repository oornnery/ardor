"""Libs JS de fora (mermaid, leaflet) vão dentro do pacote, em `libs/`, e só são carregadas quando aparecem.

Os transportes dizem à página onde buscar (`urls`).
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

ROOT = Path(__file__).parent / "libs"
LIBS = ("mermaid", "leaflet")  # nome da lib no renderizador = nome da pasta


def path(lib: str) -> Path:
    """Pasta da lib."""
    return ROOT / lib


def urls(url_of: Callable[[str, Path], str]) -> dict[str, str]:
    """URL de cada lib, no formato que o transporte sabe servir."""
    return {lib: url_of(lib, path(lib)) for lib in LIBS}
