"""Native scenario of the `AppShell` in a narrow window: the sidebar as a drawer, and back in the row when wide."""

from __future__ import annotations

from typing import Any

from ardor import (
    App,
    AppShell,
    BottomNav,
    Button,
    Column,
    Dialog,
    Fab,
    Header,
    Kanban,
    KanbanCard,
    KanbanColumn,
    KanbanMove,
    NavItem,
    Page,
    Sidebar,
    SidebarFooter,
    SidebarInset,
    SidebarTrigger,
    State,
    StatusBar,
    Text,
    toast,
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


def fills(page: Any, edge: str, window: str) -> None:
    """A scaled screen gives fractions of a pixel, which `innerWidth` and `innerHeight` round."""
    got, whole = page.js(edge), page.js(window)
    assert abs(got - whole) < 1, f"{edge} is {got}, {window} is {whole}, scale {page.js('devicePixelRatio')}"


def shell_narrow(page: Any) -> dict[str, Any]:
    width = "document.querySelector('.ui-inset').getBoundingClientRect().width"
    status = "document.querySelector('[data-key=status]').textContent"
    # on Windows `size` includes the frame, so the page is a little narrower than 390
    assert 320 <= page.js("innerWidth") <= 390
    fills(page, width, "innerWidth")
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
    page.until(f"innerWidth > 1100 && !{BAR}.hasAttribute('popover')")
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
    page.until(f"{BAR}.offsetWidth === 0 && Math.abs({width} - innerWidth) < 1")  # it slides out first
    page.click("[data-key=drop]")  # only the trigger inside the bar is left: the bar goes back to the row
    page.until(f"!{BAR}.hasAttribute('popover') && {BAR}.offsetWidth > 0")
    return {}


class Phone(State):
    collapsed: bool = False
    place: str = "home"
    asking: bool = False
    moved: str = ""

    def go(self, place: str) -> None:
        self.place = place

    def ask(self) -> None:
        self.asking = True
        toast("Saved")

    def move(self, move: KanbanMove) -> None:
        self.moved = f"{move.card.id} to {move.column}"


def phone_view(s: Phone):
    with AppShell():
        with Sidebar(title="Orders", collapsed=s.collapsed):
            yield NavItem("archive", on_click=Phone.go, value="archive", key="archive")
        with SidebarInset():
            with Header():
                yield SidebarTrigger(Phone.collapsed)
            with Page():
                yield Text(f"place={s.place} moved={s.moved}", key="status")
                yield Kanban(
                    [
                        KanbanColumn("a", "To do", (KanbanCard("one", "One"), KanbanCard("two", "Two"))),
                        KanbanColumn("b", "Done"),
                    ],
                    on_move=Phone.move,
                )
                with Column(width=75, height=50), AppShell():  # a preview inside the page keeps its own trigger
                    with Sidebar(title="Inner", key="inner-bar"):
                        yield NavItem("inside")
                    with SidebarInset(), Header():
                        yield SidebarTrigger(Phone.collapsed, key="inner")
            yield Fab("plus", "Add", on_click=Phone.ask)
        with BottomNav():
            yield NavItem("home", icon="house", on_click=Phone.go, value="home", active=s.place == "home", key="home")
            yield NavItem(
                "cart", icon="box", badge=3, on_click=Phone.go, value="cart", active=s.place == "cart", key="cart"
            )
            yield SidebarTrigger(Phone.collapsed, text="More", icon="menu")
    with Dialog(open=Phone.asking, title="Add an order"):
        yield Text("What is in it?")


def phone_app() -> App:
    return App(state=Phone(), view=phone_view, size=(390, 844), min_size=(320, 480))


def bottom_nav(page: Any) -> dict[str, Any]:
    nav = "document.querySelector('.ui-bottom-nav')"
    status = "document.querySelector('[data-key=status]').textContent"
    box = "getBoundingClientRect()"
    inner = "document.querySelector('[data-key=inner]')"
    page.until(f"{nav}?.offsetHeight >= 64")
    fills(page, f"{nav}.{box}.bottom", "innerHeight")
    assert page.js(f"[{nav}.tagName, {nav}.getAttribute('aria-label')].join()") == "NAV,Main pages"
    assert page.js(f"{TRIGGER}.offsetWidth") == 0, "the trigger of the bar takes the place of the one in the header"
    assert page.js(f"{nav}.querySelector('[aria-current=page]').dataset.key") == "home"
    assert page.js(f"{inner}.offsetWidth > 0 && {inner}.popoverTargetElement?.dataset.key") == "inner-bar"
    page.click("[data-key=cart]")
    page.until(f"{status} === 'place=cart moved=' && {nav}.querySelector('[aria-current=page]').dataset.key === 'cart'")
    page.click(".ui-bottom-nav .ui-sidebar-trigger")
    page.until(f"{OPEN} && {BAR}.{box}.left === 0")
    page.click("[data-key=archive]")
    page.until(f"!{OPEN} && {status} === 'place=archive moved='")
    top = f"{nav}.{box}.top"
    assert page.js(f"document.querySelector('.ui-fab').{box}.bottom < {top}")
    # a finger that swipes over a card scrolls: only one that rests on it first takes the card along
    page.js(TOUCH)
    page.js("void (window.swipe = touch(), 0)")
    page.until("window.swipe === 'done'")
    assert page.js(status) == "place=archive moved="
    page.js("void (window.swipe = touch(400), 0)")
    page.until(f"window.swipe === 'done' && {status} === 'place=archive moved=one to b'")
    page.click(".ui-fab")
    page.until(f"Math.abs(document.querySelector('dialog[open]')?.{box}.bottom - innerHeight) < 1")
    fills(page, f"document.querySelector('dialog[open]').{box}.width", "innerWidth")
    page.until(f"document.querySelector('.ui-toast')?.{box}.bottom < {top}")
    page.win.resize(1200, 800)
    page.until(f"innerWidth > 1100 && {nav}.offsetHeight === 0 && {TRIGGER}.offsetWidth > 0")
    assert page.js(f"{inner}.offsetWidth > 0 && {inner}.popoverTargetElement?.dataset.key") == "inner-bar"
    return {}


# a finger on the card "one", held for `rest` ms, that then goes to the column "Done"
TOUCH = """
void (window.touch = (rest = 0) => {
  const card = document.querySelector('[data-card=one]');
  const from = card.getBoundingClientRect();
  const to = document.querySelector('[data-col=b]').getBoundingClientRect();
  const at = (type, x, y) => card.dispatchEvent(new PointerEvent(type, {
    bubbles: true, cancelable: true, pointerType: 'touch', button: 0, clientX: x, clientY: y }));
  const [x, y] = [from.left + 20, from.top + 20];
  at('pointerdown', x, y);
  setTimeout(() => {
    for (const k of [0.3, 0.6, 1]) at('pointermove', x + (to.left + 40 - from.left) * k, y);
    at('pointerup', to.left + 60, y);
    window.swipe = 'done';
  }, rest);
  return '';
})
"""
