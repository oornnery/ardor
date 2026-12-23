"""Select-like controls, the event calendar and the sidebar row action in the real (headless) window.

    uv run python tests/native_controls.py select-kinds

Used by tests/test_controls_native.py (`uv run pytest -m native`). Each scenario runs in its own process.
"""

from __future__ import annotations

import json
import os
import sys
import time
import traceback
from collections.abc import Callable
from typing import Any

from native_driver import Page

from ardor import (
    App,
    ChatInput,
    Column,
    DataGrid,
    DropdownMenu,
    Field,
    GridColumn,
    Item,
    KeyCapture,
    MenuItem,
    MenuSeparator,
    MenuSub,
    NavAction,
    NavItem,
    Number,
    Sidebar,
    State,
    Text,
)
from ardor.transport.native import NativeTransport, run_native

# Does a CSS rule change the background of `el` on :hover? (The headless window cannot move a real pointer.)
HELPERS = """
window.hoverRule = (el) => {
  const walk = (rules) => [...rules].some((r) => {
    if (!r.selectorText) return r.cssRules ? walk(r.cssRules) : false;
    if (!r.selectorText.includes(':hover') || !/background/.test(r.style.cssText)) return false;
    return r.selectorText.split(',').some((sel) => {
      if (!sel.includes(':hover')) return false;
      try { return el.matches(sel.replace(/:hover/g, ':not(.never)').trim()); } catch { return false; }
    });
  });
  return [...document.styleSheets].some((sheet) => walk(sheet.cssRules));
};
window.probe = (selector) => {
  const el = [...document.querySelectorAll(selector)].find((e) => e.getBoundingClientRect().width > 0);
  return el && { cursor: getComputedStyle(el).cursor, hover: hoverRule(el) };
};
true
"""

BUTTON = "[...document.querySelectorAll('.ui-button')].find(b => b.textContent.trim() === '%s').click()"
# page: the steps that open the controls (one JS each, with a pause between), then what must show a pointer and lift
KINDS = {
    "select": (["document.querySelector('.ui-select-trigger').click()"], [".ui-select-trigger", ".ui-option"]),
    "combobox": (
        [
            "const i = document.querySelector('.ui-combobox-input'); i.focus();"
            " i.dispatchEvent(new KeyboardEvent('keydown', {key: 'ArrowDown', bubbles: true}))"
        ],
        [".ui-option"],
    ),
    "dropdown-menu": (
        ["document.querySelector('.ui-menu-wrap > button').click()"],
        [".ui-menu-wrap > button", ".ui-menu-item"],
    ),
    "menubar": (["document.querySelector('.ui-menubar-trigger').click()"], [".ui-menubar-trigger", ".ui-menu-item"]),
    "data-view": (
        [
            BUTTON % "Filter",
            "[...document.querySelectorAll('[popover]:popover-open .ui-button')]"
            ".find(b => /Filter/.test(b.textContent)).click()",
            "document.querySelector('[popover]:popover-open .ui-select-trigger').click()",
        ],
        ["[popover]:popover-open .ui-select-trigger", "[popover]:popover-open .ui-option"],
    ),
}


def _showcase(page: str) -> App[Any]:
    from ardor.showcase.app import build_app

    os.environ["SHOWCASE_PAGE"] = page
    return build_app()


def select_kinds(page: Page, slug: str) -> dict[str, Any]:
    """Triggers and options of every kind of select-like control show the pointer and have a hover background."""
    steps, selectors = KINDS[slug]
    page.js(HELPERS)
    for step in steps:
        page.js(f"{{ {step}; }} true")
        time.sleep(0.4)
    found = {}
    for selector in selectors:
        page.until(f"probe({json.dumps(selector)})", timeout=5)
        found[selector] = page.js(f"probe({json.dumps(selector)})")
    bad = {k: v for k, v in found.items() if v["cursor"] != "pointer" or not v["hover"]}
    assert not bad, f"{slug}: {bad}"
    return {"checked": found}


def event_calendar_open(page: Page) -> dict[str, Any]:
    """Clicking an event runs `on_open` (a dialog in the demo); the chip has the pointer and a hover background."""
    page.js(HELPERS)
    page.until("document.querySelector('.ui-evcal-event')")
    seen = page.js("probe('.ui-evcal-event')")
    assert seen["cursor"] == "pointer", seen
    assert seen["hover"], seen
    title = page.js("document.querySelector('.ui-evcal-event .ui-evcal-name').textContent")
    page.js("document.querySelector('.ui-evcal-event').click(); true")
    page.until(f"[...document.querySelectorAll('dialog[open]')].some(d => d.textContent.includes({json.dumps(title)}))")
    return {"title": title}


def event_calendar_more(page: Page) -> dict[str, Any]:
    """ "+N more" opens a popover with the day's events; Esc closes it and the button gets the focus back;
    a chip in it still fires `on_open`."""
    page.js(HELPERS)
    page.until("document.querySelector('.ui-evcal-more')")
    assert page.js("probe('.ui-evcal-more')") == {"cursor": "pointer", "hover": True}
    more = "document.querySelector('.ui-evcal-more')"
    hidden = page.js(f"{more}.textContent.match(/\\d+/)[0]")
    page.js(f"{more}.focus(); {more}.click(); true")
    page.until("document.querySelector('.ui-evcal-pop:popover-open')", timeout=3)
    inside = page.js("document.activeElement.closest('.ui-evcal-pop') !== null")
    chips = page.js("document.querySelectorAll('.ui-evcal-pop .ui-evcal-event').length")
    cell_chips = page.js(f"{more}.closest('.ui-evcal-events').querySelectorAll('.ui-evcal-event').length")
    assert inside, "the focus did not move into the popover"
    assert chips == cell_chips + int(hidden), (chips, cell_chips, hidden)
    assert page.js(f"{more}.getAttribute('aria-expanded')") == "true"
    page.js("document.activeElement.dispatchEvent(new KeyboardEvent('keydown', {key: 'Escape', bubbles: true})); true")
    page.until("!document.querySelector('.ui-evcal-pop:popover-open')", timeout=3)
    assert page.js(f"document.activeElement === {more}")
    page.js(f"{more}.click(); true")
    page.until("document.querySelector('.ui-evcal-pop:popover-open')", timeout=3)
    title = page.js("document.querySelector('.ui-evcal-pop .ui-evcal-name').textContent")
    page.js("document.querySelector('.ui-evcal-pop .ui-evcal-event').click(); true")
    page.until(f"[...document.querySelectorAll('dialog[open]')].some(d => d.textContent.includes({json.dumps(title)}))")
    assert page.js("!document.querySelector('.ui-evcal-pop:popover-open')")
    return {"title": title}


class Rail(State):
    done: str = ""

    def read(self) -> None:
        self.done = "read"


def rail_view(s: Rail):
    menu = DropdownMenu(
        trigger_icon="ellipsis", variant="ghost", size="sm", items=[MenuItem("Mark as read", Rail.read)]
    )
    with Column(width=240):
        with Sidebar(title="Mail"):
            yield NavAction(NavItem("A rather long label that has to be cut before it reaches the action"), menu)
            yield NavItem("Plain")
        yield Text(s.done, key="done")


def row_action(page: Page) -> dict[str, Any]:
    """A NavItem with an action beside it: no horizontal overflow, the action hides until hover or focus, works."""
    page.until("document.querySelector('.ui-nav-row')")
    over = page.js(
        "[...document.querySelectorAll('.ui-sidebar, .ui-sidebar-body, .ui-nav-row')]"
        ".map(e => e.scrollWidth - e.clientWidth)"
    )
    assert all(n <= 0 for n in over), over
    action = ".ui-nav-row > :not(.ui-nav-item)"
    assert page.js(f"getComputedStyle(document.querySelector('{action}')).opacity") == "0"
    page.js(f"document.querySelector('{action} button').focus(); true")
    page.until(f"getComputedStyle(document.querySelector('{action}')).opacity === '1'", timeout=3)
    page.js(f"document.querySelector('{action} button').click(); true")
    page.until("document.querySelector('.ui-menu:popover-open')", timeout=3)
    page.js("document.querySelector('.ui-menu-item').click(); true")
    page.until("document.querySelector('[data-key=done]')?.textContent === 'read'", timeout=5)
    return {}


def row_action_width(page: Page) -> dict[str, Any]:
    """The item of a row with an action is as wide as a plain NavItem: the action does not take room."""
    page.until("document.querySelector('.ui-nav-row')")
    widths = page.js(
        "['.ui-nav-row > .ui-nav-item', '.ui-sidebar-body > .ui-nav-item']"
        ".map(q => document.querySelector(q).getBoundingClientRect().width)"
    )
    assert widths[0] == widths[1], widths
    return {}


class Queue(State):
    sent: str = ""

    def send(self, text: str) -> None:
        self.sent += text + ";"


def queue_view(s: Queue):
    yield ChatInput("", loading=True, queue=True, on_submit=Queue.send, key="in")
    yield Text(s.sent, key="sent")


def queue_send(page: Page) -> dict[str, Any]:
    """With `queue`, a running input shows Stop and Send together; Enter and the Send button both send."""
    page.until("document.querySelector('.ui-chat-send:not([hidden])')")
    assert page.js("document.querySelectorAll('.ui-chat-send:not([hidden])').length") == 2
    page.type(".ui-chat-textarea", "one")
    page.key(".ui-chat-textarea", "Enter")
    page.until("document.querySelector('[data-key=sent]').textContent === 'one;'", timeout=5)
    page.type(".ui-chat-textarea", "two")
    page.js("document.querySelector('.ui-chat-send').click(); true")
    page.until("document.querySelector('[data-key=sent]').textContent === 'one;two;'", timeout=5)
    return {}


class Level(State):
    n: int = 255


def level_view(s: Level):
    yield Number(Level.n, min=1, max=255, key="n")


def number_clamp(page: Page) -> dict[str, Any]:
    """The field shows what Python stored: the clamp on leaving it, and a clamp the page did not make (the echo)."""
    page.type("[data-key=n] input", "500")
    page.js("document.querySelector('[data-key=n] input').dispatchEvent(new Event('change', {bubbles: true})); true")
    page.until("document.querySelector('[data-key=n] input').value === '255'", timeout=5)
    page.js(  # a page that sent 500 as it is: Python clamps to the state it already has and tells the field
        "const i = document.querySelector('[data-key=n] input'); i.value = '500';"
        " UI.emit(Number(document.querySelector('[data-key=n]').dataset.id), 'change', 500); true"
    )
    page.until("document.querySelector('[data-key=n] input').value === '255'", timeout=5)
    return {}


class Caps(State):
    combo: Field = Field("shift+p")
    hits: int = 0

    def hit(self) -> None:
        self.hits += 1


def caps_view(s: Caps):
    yield KeyCapture(s.combo, aria_label="Open", key="cap")
    yield Text(s.combo.value, key="combo")
    yield Text(str(s.hits), key="hits")


def key_capture(page: Page) -> dict[str, Any]:
    """The focused field takes the next combo, keeps it from the app's shortcut; Esc, Backspace and Tab work."""
    page.js("""window.press = (key, opts = {}) => {
      const ev = new KeyboardEvent('keydown', {key, bubbles: true, cancelable: true, ...opts});
      document.querySelector('.ui-keycapture').dispatchEvent(ev);
      return ev.defaultPrevented;
    }; document.querySelector('.ui-keycapture').focus(); true""")
    page.until("document.querySelector('.ui-keycapture').textContent.includes('Press')")
    assert page.js("press('Control', {ctrlKey: true})")  # a modifier alone waits for the key
    assert page.js("press('k', {ctrlKey: true})")
    page.until("document.querySelector('[data-key=combo]').textContent === 'ctrl+k'", timeout=5)
    assert page.js("document.querySelector('[data-key=hits]').textContent") == "0"  # the app's Ctrl+K did not fire
    page.js("document.querySelector('.ui-keycapture').click(); true")
    assert page.js("press('Escape')")
    assert page.js("document.querySelector('[data-key=combo]').textContent") == "ctrl+k"
    page.js("document.querySelector('.ui-keycapture').click(); true")
    assert not page.js("press('Tab')")  # Tab is never taken
    assert page.js("press('Backspace')")
    page.until("document.querySelector('[data-key=combo]').textContent === ''", timeout=5)
    return {}


class Cells(State):
    rows: tuple = ({"id": 1, "name": "Ana"},)


def grid_view(s: Cells):
    yield DataGrid(s.rows, [GridColumn("name", "Name")], key="g")


def grid_text_color(page: Page) -> dict[str, Any]:
    """A grid that cannot be edited at all keeps the normal text colour; muting is for a read-only column."""
    page.until("document.querySelector('.ui-grid-cell')")
    color = page.js("getComputedStyle(document.querySelector('.ui-grid-cell')).color")
    root = page.js("getComputedStyle(document.querySelector('.ui-datagrid')).getPropertyValue('--foreground').trim()")
    assert color == root, (color, root)
    return {}


def flush_view(s: Rail):
    yield Item(title="Plain", key="plain")
    yield Item(title="Flush", variant="flush", key="flush")


def item_flush(page: Page) -> dict[str, Any]:
    """An `Item` with `variant="flush"` has no side padding, a plain one keeps it."""
    page.until("document.querySelector('[data-key=flush]')")
    pad = "getComputedStyle(document.querySelector('[data-key=%s]')).paddingLeft"
    assert page.js(pad % "plain") != "0px"
    assert page.js(pad % "flush") == "0px"
    return {}


def long_menu_view(s: Rail):
    rows = [MenuItem(f"Row {i}", Rail.read) for i in range(60)]
    wide = "Export the whole quarterly report as a spreadsheet file"
    top = [MenuSub("More", rows), MenuItem(wide, Rail.read, shortcut="ctrl+e"), MenuSeparator()]
    yield DropdownMenu("Open", items=[*top, *rows], key="menu")
    yield Text(s.done, key="done")


# The open panel at `index` stays in the window; its last item is reached by scrolling it, not cut by it.
PANEL = """(() => {
  const panel = document.querySelectorAll('.ui-menu:popover-open')[%d];
  const box = panel.getBoundingClientRect(), item = [...panel.querySelectorAll(':scope > .ui-menu-item')].at(-1);
  const heights = [...panel.querySelectorAll(':scope > .ui-menu-item')].map((e) => e.offsetHeight);
  panel.scrollTop = 1e6;
  const at = item.getBoundingClientRect();
  const hit = document.elementFromPoint(at.left + at.width / 2, at.top + at.height / 2);
  const result = {top: box.top, bottom: box.bottom, window: innerHeight, scrolls: panel.scrollTop > 0,
                  hit: item.contains(hit), low: Math.min(...heights), text: item.textContent};
  panel.scrollTop = 0;
  return result;
})()"""


def long_menu(page: Page) -> dict[str, Any]:
    """A menu and a submenu longer than the window stay inside it and scroll to their last item."""
    page.until("document.querySelector('[data-key=menu] button')")
    page.js("document.querySelector('[data-key=menu] button').click(); true")
    page.until("document.querySelector('.ui-menu:popover-open')", timeout=3)
    page.js("document.querySelector('.ui-menu:popover-open .ui-menu-item').click(); true")
    page.until("document.querySelectorAll('.ui-menu:popover-open').length === 2", timeout=3)
    time.sleep(0.4)  # the enter zoom changes the measures
    ends = page.js("""(() => {
      const panel = document.querySelector('.ui-menu:popover-open');
      const text = panel.querySelectorAll(':scope > * > .ui-menu-text')[1];
      const right = (el) => el.getBoundingClientRect().right;
      return [right(panel.querySelector('.ui-menu-shortcut')), right(panel), text.scrollWidth > text.clientWidth,
              panel.scrollWidth - panel.clientWidth];
    })()""")
    assert ends[0] <= ends[1], ends  # a long label is cut, its shortcut is not
    assert ends[2], ends
    assert ends[3] == 0, ends
    for index in (1, 0):
        panel = page.js(PANEL % index)
        assert panel["top"] >= 0, panel
        assert panel["bottom"] <= panel["window"], panel
        assert panel["scrolls"], panel
        assert panel["hit"], panel
        assert panel["low"] >= 24, panel  # the items keep their height
        assert panel["text"] == "Row 59", panel
    return {}


APPS: dict[str, Callable[[], App[Any]]] = {
    "event-calendar": lambda: _showcase("event-calendar"),
    "rail": lambda: App(Rail(), rail_view),
    "queue": lambda: App(Queue(), queue_view),
    "level": lambda: App(Level(), level_view),
    "caps": lambda: App(Caps(), caps_view, keys={"ctrl+k": Caps.hit}),
    "flush": lambda: App(Rail(), flush_view),
    "long-menu": lambda: App(Rail(), long_menu_view),
    "cells": lambda: App(Cells(), grid_view),
    **{slug: (lambda slug=slug: _showcase(slug)) for slug in KINDS},
}
SCENARIOS: dict[str, tuple[str, Callable[[Page], dict[str, Any]]]] = {
    "event-calendar-open": ("event-calendar", event_calendar_open),
    "event-calendar-more": ("event-calendar", event_calendar_more),
    "row-action": ("rail", row_action),
    "row-action-width": ("rail", row_action_width),
    "queue-send": ("queue", queue_send),
    "number-clamp": ("level", number_clamp),
    "key-capture": ("caps", key_capture),
    "grid-text-color": ("cells", grid_text_color),
    "item-flush": ("flush", item_flush),
    "long-menu": ("long-menu", long_menu),
    **{f"select-{slug}": (slug, lambda page, slug=slug: select_kinds(page, slug)) for slug in KINDS},
}


def run_scenario(name: str) -> dict[str, Any]:
    result: dict[str, Any] = {"scenario": name}
    app_name, scenario = SCENARIOS[name]

    def drive(transport: NativeTransport) -> None:
        try:
            page = Page(transport)
            page.until("document.querySelectorAll('[data-id]').length > 1", timeout=20)
            result.update(scenario(page), ok=True)
        except Exception as exc:  # the report goes back for the test to show
            result.update(ok=False, error=f"{type(exc).__name__}: {exc}", trace=traceback.format_exc(limit=3))
        finally:
            transport.close()

    run_native(APPS[app_name](), driver=drive, headless=not os.environ.get("ARDOR_SHOW"))
    return result


def child(name: str, queue: Any) -> None:
    """Runs in a process of its own (Qt wants one window system per process) and sends the result back."""
    queue.put(run_scenario(name))


if __name__ == "__main__":
    print(json.dumps(run_scenario(sys.argv[1]), ensure_ascii=False))
