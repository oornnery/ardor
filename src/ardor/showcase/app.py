"""Builds the showcase `App`. Environment variables (for screenshots): SHOWCASE_PAGE, SHOWCASE_THEME, SHOWCASE_TAB,
SHOWCASE_LOCALE=pt-BR (a locale preset), SHOWCASE_COLLAPSED=1 (collapsed sidebar) and
SHOWCASE_OPEN=themes|shortcuts|palette (opens the floating panel)."""

from __future__ import annotations

import os
from typing import Any, Literal, cast

from ardor import App, Locale, Look

from .bindings import app_keys
from .components import DemoUi, RegionUi, start_region
from .data.media import sample_folder
from .pages.chat.ticker import bind
from .pages.effects.open_window import INSPECTOR, inspector
from .pages.embeds.code_editor_demo import bind_server
from .pages.embeds.state import EmbedsState
from .pages.home import home
from .pages.settings import settings
from .registry import DOCS, FIXED
from .shell import shell
from .state import Showcase

FIXED_VIEWS = {"home": home, "settings": settings}
OPEN_FIELDS = {"themes": "themes_open", "shortcuts": "shortcuts_open", "palette": "palette"}


def build_app() -> App[Showcase]:
    page = os.environ.get("SHOWCASE_PAGE", "home")
    theme = cast("Literal['light', 'dark']", os.environ.get("SHOWCASE_THEME", "light"))
    tab = os.environ.get("SHOWCASE_TAB", "preview")
    views = {**FIXED_VIEWS, **{d.slug: d.view for d in DOCS.values()}}
    if missing := set(FIXED) - set(views):
        raise LookupError(f"fixed pages without a view: {sorted(missing)}")
    opened: dict[str, Any] = {OPEN_FIELDS[o]: True} if (o := os.environ.get("SHOWCASE_OPEN")) in OPEN_FIELDS else {}
    state = Showcase(
        look=Look(mode=theme),
        ui=DemoUi(default_tab=tab),
        region=RegionUi(region=start_region(), clock="12" if Locale.of(start_region()).hour12 else "24"),
        collapsed=bool(os.environ.get("SHOWCASE_COLLAPSED")),
        **opened,
    )
    app = App(
        state,
        pages=views,
        layout=shell,
        start=page,
        title="ardor · showcase",
        theme=theme,
        locale=start_region(),
        keys=app_keys(),
        windows={INSPECTOR: inspector},
        media=[sample_folder()],
        on_close=EmbedsState.shell_close,  # the Terminal page's shell and the CodeEditor page's ruff die with it
    )
    bind(app)
    bind_server(app)
    return app
