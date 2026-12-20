"""Libs JS de fora (mermaid, leaflet) vivem em pacotes extras: `pip install 'pyardor[mermaid]'` / `'pyardor[map]'`.

Cada pacote expõe `PATH`, a pasta com os arquivos. Os transportes dizem à página onde buscar (`urls`).
"""

from __future__ import annotations

from collections.abc import Callable
from importlib import import_module
from pathlib import Path

# nome da lib no renderizador -> (módulo do pacote extra, nome do extra)
LIBS = {"mermaid": ("ardor_mermaid", "mermaid"), "leaflet": ("ardor_leaflet", "map")}


def path(lib: str) -> Path | None:
    """Pasta da lib, ou None se o extra não está instalado."""
    try:
        return Path(import_module(LIBS[lib][0]).PATH)
    except ImportError:
        return None


def require(lib: str, component: str) -> None:
    """Falha ao criar o componente, com o comando de instalação, se o extra não está instalado."""
    if path(lib) is None:
        raise ImportError(f"{component} precisa do extra: pip install 'pyardor[{LIBS[lib][1]}]'")


def urls(url_of: Callable[[str, Path], str]) -> dict[str, str]:
    """URL de cada lib instalada, no formato que o transporte sabe servir."""
    return {lib: url_of(lib, folder) for lib in LIBS if (folder := path(lib)) is not None}
