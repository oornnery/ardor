"""Native scenario of the `AppShell` in a narrow window: the sidebar as a drawer, and back in the row when wide."""

from __future__ import annotations

from typing import Any

from ardor import (
    App,
    AppShell,
    Button,
    Header,
    NavItem,
    Page,
    Sidebar,
    SidebarFooter,
    SidebarInset,
    SidebarTrigger,
    State,
    StatusBar,
    Text,
)

BAR = "document.querySelector('.ui-sidebar')"
TRIGGER = "document.querySelector('.ui-header .ui-sidebar-trigger')"
OPEN = f"{BAR}.matches(':popover-open')"


class Shell(State):
    collapsed: bool = False
    place: str = "home"
    header: bool = True

    def go(self, place: str) -> None:
        self.place = place

    def drop_header(self) -> None:
        self.header = False


def shell_view(s: Shell):
    with AppShell():
        with Sidebar(title="Orders", collapsed=s.collapsed):
            for place in ("home", "orders"):
                yield NavItem(place, on_click=Shell.go, value=place, active=s.place == place, key=place)
            with SidebarFooter():
                yield SidebarTrigger(Shell.collapsed)
        with SidebarInset():
            if s.header:
                with Header():
                    yield SidebarTrigger(Shell.collapsed)
                    yield SidebarTrigger(Shell.collapsed, key="second")
            with Page():
                yield Text(f"place={s.place} collapsed={s.collapsed}", key="status")
                yield Button("No header", on_click=Shell.drop_header, key="drop")
        yield StatusBar("ready")


def shell_app() -> App[Any]:
    return App(Shell(), shell_view, size=(390, 844), min_size=(320, 480))


def shell_narrow(page: Any) -> dict[str, Any]:
    width = "document.querySelector('.ui-inset').getBoundingClientRect().width"
    status = "document.querySelector('[data-key=status]').textContent"
    assert page.js("innerWidth") == 390
    assert page.js(width) == 390, "the panel takes the whole window"
    assert page.js("document.querySelector('.ui-statusbar').offsetHeight") == 0
    assert page.js(f"{BAR}.offsetWidth") == 0
    assert page.js(f"{TRIGGER}.getAttribute('aria-expanded')") == "false"
    page.click(".ui-header .ui-sidebar-trigger")
    page.until(f"{OPEN} && {TRIGGER}.getAttribute('aria-expanded') === 'true'")
    page.until("document.activeElement.dataset.key === 'home'")
    page.until(f"{BAR}.getBoundingClientRect().left === 0")
    page.click("[data-key=orders]")
    page.until(f"!{OPEN} && {status} === 'place=orders collapsed=False'")
    assert page.js(f"{TRIGGER}.getAttribute('aria-expanded')") == "false"
    page.click(".ui-header .ui-sidebar-trigger")
    page.until(OPEN)
    page.click(".ui-sidebar-footer .ui-sidebar-trigger")  # the one inside closes it
    page.until(f"!{OPEN}")
    page.click("[data-key=second]")  # and any of the header opens it
    page.until(OPEN)
    page.win.resize(1200, 800)  # wide again, with the drawer open: it goes back to the row
    page.until(f"innerWidth === 1200 && !{BAR}.hasAttribute('popover')")
    page.until(f"{BAR}.offsetWidth > 200 && {width} < 1000")
    page.click(".ui-header .ui-sidebar-trigger")  # and the trigger collapses again
    page.until(f"{status} === 'place=orders collapsed=True' && {BAR}.classList.contains('collapsed')")
    page.win.resize(390, 844)  # collapsed in the wide window: the drawer still shows the names
    page.until(f"{BAR}.hasAttribute('popover') && !{BAR}.classList.contains('collapsed')")
    # an app with its own menu for narrow windows hides the trigger: the drawer stays shut and nothing covers the page
    page.js(f"void ({TRIGGER}.style.display = 'none')")
    page.win.resize(1200, 800)
    page.until(f"!{BAR}.hasAttribute('popover')")
    page.win.resize(390, 844)
    page.until(f"{BAR}.hasAttribute('popover')")
    page.until(f"{BAR}.offsetWidth === 0 && {width} === 390")  # it slides out first
    page.click("[data-key=drop]")  # only the trigger inside the bar is left: the bar goes back to the row
    page.until(f"!{BAR}.hasAttribute('popover') && {BAR}.offsetWidth > 0")
    return {}
