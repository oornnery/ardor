"""Monta o `App` da vitrine. Variáveis de ambiente (para fotografar): SHOWCASE_PAGE, SHOWCASE_THEME, SHOWCASE_TAB,
SHOWCASE_COLLAPSED=1 (barra recolhida) e SHOWCASE_OPEN=temas|atalhos|paleta (abre o flutuante)."""

from __future__ import annotations

import os
from typing import Any, Literal, cast

from ardor import App, Look

from . import pages  # noqa: F401 - registra as páginas dos grupos
from .kit import DemoUi
from .pages.windows import INSPECTOR, inspector
from .registry import DOCS, FIXED
from .shell import shell
from .site import home, settings
from .state import Showcase, app_keys

FIXED_VIEWS = {"inicio": home, "ajustes": settings}
OPEN_FIELDS = {"temas": "themes_open", "atalhos": "shortcuts_open", "paleta": "palette"}


def build_app() -> App[Showcase]:
    page = os.environ.get("SHOWCASE_PAGE", "inicio")
    theme = cast("Literal['light', 'dark']", os.environ.get("SHOWCASE_THEME", "light"))
    tab = os.environ.get("SHOWCASE_TAB", "preview")
    views = {**FIXED_VIEWS, **{d.slug: d.view for d in DOCS.values()}}
    if missing := set(FIXED) - set(views):
        raise LookupError(f"páginas fixas sem view: {sorted(missing)}")
    opened: dict[str, Any] = {OPEN_FIELDS[o]: True} if (o := os.environ.get("SHOWCASE_OPEN")) in OPEN_FIELDS else {}
    state = Showcase(
        look=Look(mode=theme),
        ui=DemoUi(default_tab=tab),
        collapsed=bool(os.environ.get("SHOWCASE_COLLAPSED")),
        **opened,
    )
    return App(
        state,
        pages=views,
        layout=shell,
        start=page,
        title="ardor · vitrine",
        theme=theme,
        keys=app_keys(),
        windows={INSPECTOR: inspector},
    )
