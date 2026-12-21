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
    DropdownMenu,
    MenuItem,
    NavAction,
    NavItem,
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


APPS: dict[str, Callable[[], App[Any]]] = {
    "event-calendar": lambda: _showcase("event-calendar"),
    "rail": lambda: App(Rail(), rail_view),
    "queue": lambda: App(Queue(), queue_view),
    **{slug: (lambda slug=slug: _showcase(slug)) for slug in KINDS},
}
SCENARIOS: dict[str, tuple[str, Callable[[Page], dict[str, Any]]]] = {
    "event-calendar-open": ("event-calendar", event_calendar_open),
    "row-action": ("rail", row_action),
    "queue-send": ("queue", queue_send),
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
