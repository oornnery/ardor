"""Wires the project manager together: state, pages, frame, theme and keys. PROJECTS_* are for screenshots."""

from __future__ import annotations

import os

from ardor import App

from .layout import shell
from .pages.board import board_page
from .pages.files import files_page
from .pages.review import review_page
from .pages.team import team_page
from .state import Projects

PAGES = {"board": board_page, "team": team_page, "review": review_page, "files": files_page}


def build_app() -> App[Projects]:
    """PROJECTS_THEME (light, dark), PROJECTS_PAGE (a page), PROJECTS_OPEN=1 (new task drawer), PROJECTS_TOUR=0."""
    theme = "dark" if os.environ.get("PROJECTS_THEME") == "dark" else "light"
    state = Projects(
        dark=theme == "dark",
        drawer=os.environ.get("PROJECTS_OPEN") == "1",
        tour=None if os.environ.get("PROJECTS_TOUR") == "0" else 0,
    )
    return App(
        state,
        pages=PAGES,
        layout=shell,
        start=os.environ.get("PROJECTS_PAGE"),
        title="Pillar",
        theme=theme,
        keys={"ctrl+b": Projects.toggle_sidebar, "ctrl+d": Projects.toggle_dark},
    )
