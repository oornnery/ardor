"""Monta o `App` da vitrine. Variáveis de ambiente (para fotografar): SHOWCASE_PAGE, SHOWCASE_THEME, SHOWCASE_TAB."""

from __future__ import annotations

import os
from typing import Literal, cast

from ardor import App, Look

from . import pages  # noqa: F401 - registra as páginas dos grupos
from .kit import DemoUi
from .registry import DOCS, FIXED
from .shell import shell
from .site import home, settings, shortcuts, themes
from .state import Showcase, app_keys

FIXED_VIEWS = {"inicio": home, "temas": themes, "atalhos": shortcuts, "ajustes": settings}


def build_app() -> App[Showcase]:
    page = os.environ.get("SHOWCASE_PAGE", "inicio")
    theme = cast("Literal['light', 'dark']", os.environ.get("SHOWCASE_THEME", "light"))
    tab = os.environ.get("SHOWCASE_TAB", "preview")
    views = {**FIXED_VIEWS, **{d.slug: d.view for d in DOCS.values()}}
    assert set(FIXED) <= set(views)  # noqa: S101
    state = Showcase(look=Look(mode=theme), ui=DemoUi(page=page, default_tab=tab))
    return App(state, pages=views, layout=shell, start=page, title="ardor · vitrine", theme=theme, keys=app_keys())
