"""The NavigationMenu page."""

from __future__ import annotations

from ardor import NavGroup, NavigationMenu, NavLink, Text

from ...components import demo, page
from ...registry import docs
from .state import LayoutState


def navmenu_basic(s):
    yield NavigationMenu(
        [
            NavGroup(
                "Get started",
                [
                    NavLink(
                        "Installation",
                        LayoutState.pick_menu,
                        "install",
                        "How to install the lib with uv.",
                        icon="download",
                    ),
                    NavLink("First app", LayoutState.pick_menu, "first", "A window with a counter.", icon="rocket"),
                ],
            ),
            NavGroup(
                "Components",
                [
                    NavLink(
                        "Buttons", LayoutState.pick_menu, "buttons", "Actions and toggles.", icon="mouse-pointer-click"
                    ),
                    NavLink("Tables", LayoutState.pick_menu, "tables", "DataTable with filter.", icon="table"),
                ],
            ),
            NavLink("Changelog", LayoutState.pick_menu, "changelog"),
        ]
    )
    yield Text(f"Chosen: {s.layout.menu_pick or 'nothing yet'}", muted=True, size="sm")


@docs("layout", "NavigationMenu")
def navigation_menu_page(s):
    yield page(
        "NavigationMenu",
        "A top navigation menu: groups open a panel of links and standalone links navigate directly.",
        demo(navmenu_basic, "Default", "Hover or click a group. Arrows move; Esc closes."),
        props={
            "items": "List of `NavGroup` (opens a panel) and `NavLink` (navigates).",
            "label": "Name of the menu for screen readers.",
        },
        also=("NavGroup", "NavLink"),
    )
