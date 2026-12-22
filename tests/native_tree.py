"""Tree in the real (headless) window: row actions, the context menu, moving rows and the flush variant.

    uv run python tests/native_tree.py tree

Used by tests/tree/test_native.py (`uv run pytest -m native`). Each scenario runs in its own process.
"""

from __future__ import annotations

import json
import os
import sys
import time
import traceback
from collections.abc import Callable
from typing import Any

from native_controls import HELPERS
from native_driver import Page

from ardor import App, Column, MenuItem, NavItem, Sidebar, State, Text, Tree, TreeItem, TreeMove
from ardor.transport.native import NativeTransport, run_native

ITEMS = (
    TreeItem("src", "src", [TreeItem("app", "app.py"), TreeItem("lib", "lib", [TreeItem("util", "util.py")])]),
    TreeItem("docs", "docs", has_children=True),
    TreeItem("readme", "README.md"),
)


class Files(State):
    did: str = ""
    open: tuple[str, ...] = ("src", "lib")

    def menu(self, node: str, key: str) -> None:
        self.did = f"menu {node} {key}"

    def action(self, node: str, key: str) -> None:
        self.did = f"action {node} {key}"

    def move(self, move: TreeMove) -> None:
        self.did = f"move {move.id} {move.parent} {move.index}"


def view(s: Files):
    with Column(width=320):
        yield Tree(
            ITEMS,
            expanded=Files.open,
            menu=[MenuItem("Rename", key="rename")],
            on_menu=Files.menu,
            actions=[MenuItem("Delete", key="delete")],
            on_action=Files.action,
            on_move=Files.move,
            key="tree",
        )
        with Sidebar(title="Side"):
            yield NavItem("Home", icon="house")
            yield Tree(ITEMS, variant="flush", key="flush")
        yield Text(s.did, key="did")


ROW = "document.querySelector('[data-key=tree] .ui-tree-item[data-key=%s]')"
DID = "document.querySelector('[data-key=did]').textContent"


def _did(page: Page, text: str) -> None:
    page.until(f"{DID} === {json.dumps(text)}", timeout=5)


def _drag(page: Page, source: str, target: str, share: float) -> None:
    """Press on `source`, move over `target` at `share` of its height, release."""
    page.js(f"""{{
      const s = {ROW % source}.getBoundingClientRect(), t = {ROW % target}.getBoundingClientRect();
      const at = (x, y) => ({{clientX: x, clientY: y, button: 0, bubbles: true, pointerId: 1}});
      {ROW % source}.dispatchEvent(new PointerEvent('pointerdown', at(s.left + 40, s.top + s.height / 2)));
      document.dispatchEvent(new PointerEvent('pointermove', at(t.left + 40, t.top + t.height * {share})));
      window.__seen = {{inside: !!document.querySelector('.ui-tree-item.drop-inside'),
                        line: !!document.querySelector('.ui-tree-drop-line')}};
      document.dispatchEvent(new PointerEvent('pointerup', at(t.left + 40, t.top + t.height * {share})));
    }} true""")


def actions_and_menu(page: Page) -> dict[str, Any]:
    action = f"{ROW % 'app'}.querySelector('.ui-tree-action')"
    page.until(action)
    assert page.js(f"getComputedStyle({action}).opacity") == "0"
    assert page.js(f"{action}.closest('button') === {action}")  # the action is not inside another button
    page.js(f"{ROW % 'app'}.focus(); true")
    page.until(f"getComputedStyle({action}).opacity === '1'", timeout=3)
    assert page.js(f"{action}.tabIndex") == 0  # Tab from the active row reaches it
    page.js(f"{action}.click(); true")
    page.until("document.querySelector('.ui-menu:popover-open .ui-menu-item')", timeout=3)
    page.js("document.querySelector('.ui-menu:popover-open .ui-menu-item').click(); true")
    _did(page, "action app delete")
    page.js(
        f"{ROW % 'lib'}.focus(); {ROW % 'lib'}.dispatchEvent(new KeyboardEvent('keydown',"
        " {key: 'F10', shiftKey: true, bubbles: true})); true"
    )
    page.until("document.querySelector('.ui-menu:popover-open .ui-menu-item')", timeout=3)
    page.js("document.querySelector('.ui-menu:popover-open .ui-menu-item').click(); true")
    _did(page, "menu lib rename")
    page.js(HELPERS)
    for selector in (".ui-tree-item", ".ui-tree-action"):
        probe = page.js(f"probe({json.dumps(selector)})")
        assert probe["cursor"] == "pointer", (selector, probe)
        assert probe["hover"], (selector, probe)
    return {}


def moving(page: Page) -> dict[str, Any]:
    page.until(ROW % "util")
    page.js(
        f"{ROW % 'readme'}.focus(); {ROW % 'readme'}.dispatchEvent(new KeyboardEvent('keydown',"
        " {key: 'ArrowUp', altKey: true, bubbles: true})); true"
    )
    _did(page, "move readme None 1")
    page.js(
        f"{ROW % 'util'}.focus(); {ROW % 'util'}.dispatchEvent(new KeyboardEvent('keydown',"
        " {key: 'ArrowLeft', altKey: true, bubbles: true})); true"
    )
    _did(page, "move util src 2")
    _drag(page, "readme", "app", 0.5)  # onto a row: it becomes a child
    assert page.js("window.__seen") == {"inside": True, "line": False}
    _did(page, "move readme app 0")
    _drag(page, "readme", "docs", 0.1)  # the top edge: before it
    assert page.js("window.__seen") == {"inside": False, "line": True}
    _did(page, "move readme None 1")
    _drag(page, "src", "util", 0.5)  # into its own descendant: nothing shows, nothing moves
    assert page.js("window.__seen") == {"inside": False, "line": False}
    time.sleep(0.3)
    assert page.js(DID) == "move readme None 1"
    return {}


def moving_into_a_collapsed_branch(page: Page) -> dict[str, Any]:
    """A drop into a closed branch lands at the end of its children, as into an open one."""
    page.until(ROW % "app")
    page.js(
        f"{ROW % 'src'}.focus(); {ROW % 'src'}.dispatchEvent(new KeyboardEvent('keydown',"
        " {key: 'ArrowLeft', bubbles: true})); true"
    )
    page.until(f"!{ROW % 'app'}", timeout=3)  # src is closed: its two children are not drawn
    _drag(page, "readme", "src", 0.5)
    _did(page, "move readme src 2")
    page.js(
        f"{ROW % 'docs'}.focus(); {ROW % 'docs'}.dispatchEvent(new KeyboardEvent('keydown',"
        " {key: 'ArrowRight', altKey: true, bubbles: true})); true"
    )
    _did(page, "move docs src 2")
    return {}


def moving_into_an_unloaded_lazy_branch(page: Page) -> dict[str, Any]:
    """Into a lazy branch whose children are not loaded the index is None: at the end, whatever loads later."""
    page.until(ROW % "docs")
    _drag(page, "readme", "docs", 0.5)
    _did(page, "move readme docs None")
    _drag(page, "readme", "app", 0.5)  # another text, so the keyboard move below is seen on its own
    _did(page, "move readme app 0")
    page.js(
        f"{ROW % 'readme'}.focus(); {ROW % 'readme'}.dispatchEvent(new KeyboardEvent('keydown',"
        " {key: 'ArrowRight', altKey: true, bubbles: true})); true"
    )
    _did(page, "move readme docs None")
    return {}


def flush(page: Page) -> dict[str, Any]:
    page.until("document.querySelector('[data-key=flush] .ui-tree-item')")
    sizes = page.js(
        "[...document.querySelectorAll('.ui-sidebar .ui-nav-item, [data-key=flush] .ui-tree-item')]"
        ".slice(0, 2).map(e => { const c = getComputedStyle(e); return [e.offsetHeight, c.paddingRight,"
        " c.borderRadius, c.fontSize]; })"
    )
    assert sizes[0] == sizes[1], sizes
    flat = page.js(
        "(() => { const c = getComputedStyle(document.querySelector('[data-key=flush]'));"
        " return [c.borderTopWidth, c.maxHeight, c.paddingTop]; })()"
    )
    assert flat == ["0px", "none", "0px"], flat
    return {}


SCENARIOS: dict[str, Callable[[Page], dict[str, Any]]] = {
    "tree-actions": actions_and_menu,
    "tree-move": moving,
    "tree-move-collapsed": moving_into_a_collapsed_branch,
    "tree-move-lazy": moving_into_an_unloaded_lazy_branch,
    "tree-flush": flush,
}


def run_scenario(name: str) -> dict[str, Any]:
    result: dict[str, Any] = {"scenario": name}

    def drive(transport: NativeTransport) -> None:
        try:
            page = Page(transport)
            page.until("document.querySelectorAll('[data-id]').length > 1", timeout=20)
            result.update(SCENARIOS[name](page), ok=True)
        except Exception as exc:  # the report goes back for the test to show
            result.update(ok=False, error=f"{type(exc).__name__}: {exc}", trace=traceback.format_exc(limit=3))
        finally:
            transport.close()

    run_native(App(Files(), view), driver=drive, headless=not os.environ.get("ARDOR_SHOW"))
    return result


def child(name: str, queue: Any) -> None:
    """Runs in a process of its own (Qt wants one window system per process) and sends the result back."""
    queue.put(run_scenario(name))


if __name__ == "__main__":
    print(json.dumps(run_scenario(sys.argv[1]), ensure_ascii=False))
