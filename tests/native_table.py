"""Table in the real (headless) window: new rows replace the old ones without an empty frame.

    uv run python tests/native_table.py table-refresh

Used by tests/test_table_native.py (`uv run pytest -m native`). Each scenario runs in its own process.
"""

from __future__ import annotations

import json
import os
import sys
import traceback
from collections.abc import Callable
from typing import Any

from native_driver import Page

from ardor import App, Button, Column, State, Table, TableColumn, TreeRow, TreeTable
from ardor.transport.native import NativeTransport, run_native

COLUMNS = (TableColumn("name", "Name"),)
WIDE = (TableColumn("name", "Name", width=300), TableColumn("note", "Note", width=300))
LONG = "a long text that does not fit in its column, not even in a wide one like this"
SIZES = {"a": 30, "b": 5, "c": 0}


class Rows(State):
    kind: str = "a"

    def swap(self) -> None:
        self.kind = {"a": "b", "b": "c"}[self.kind]


def view(s: Rows):
    with Column(width=100):  # 400 px, narrower than WIDE
        yield Button("Swap", on_click=Rows.swap, key="swap")
        yield Table([{"name": f"{s.kind}{i}"} for i in range(SIZES[s.kind])], COLUMNS, key="table")
        yield Table([{"name": LONG, "note": "short"}], WIDE, key="wide")
        yield TreeTable([TreeRow("one", {"name": LONG, "note": "short"})], WIDE, key="tree")


ROWS = "document.querySelectorAll('[data-key=table] .ui-table-row')"
FIRST = f"{ROWS}[0]?.textContent"
# Samples the body count after every mutation: the smallest count it ever shows after the click.
WATCH = """(() => {
  const layer = document.querySelector('[data-key=table] .ui-table-layer');
  window.__min = layer.children.length;
  new MutationObserver(() => { window.__min = Math.min(window.__min, layer.children.length); })
    .observe(layer, {childList: true});
  document.querySelector('[data-key=swap]').click();
  return true;
})()"""


def refresh(page: Page) -> dict[str, Any]:
    page.until(f"{ROWS}.length > 0 && {FIRST} === 'a0'")
    page.js(WATCH)
    page.until(f"{FIRST} === 'b0'", timeout=5)
    assert page.js("window.__min") > 0, "the body was empty between the two states"
    assert page.js(f"{ROWS}.length") == 5
    page.js("document.querySelector('[data-key=swap]').click(); true")
    page.until(f"{ROWS}.length === 0", timeout=5)  # an empty result still clears
    return {}


# For each text of the first row: the row and scroll widths, whether it is cut, and its title once pointed at.
CELL = """(() => {
  const root = document.querySelector('[data-key=%s]'), body = root.querySelector('.ui-table-body');
  const row = root.querySelector('.ui-tt-row, .ui-table-row'), texts = row.querySelectorAll('.ui-table-text');
  return [...texts].map((text) => {
    text.dispatchEvent(new PointerEvent('pointerover', {bubbles: true}));
    return {row: row.offsetWidth, scroll: body.scrollWidth, cut: text.scrollWidth > text.clientWidth,
            overflow: getComputedStyle(text).textOverflow, display: getComputedStyle(text).display, title: text.title};
  });
})()"""


def wide(page: Page) -> dict[str, Any]:
    page.until("document.querySelector('[data-key=wide] .ui-table-row') !== null")
    long, short = page.js(CELL % "wide")
    assert long["row"] == long["scroll"] == 600, long  # the separator goes as far as the columns
    assert long["cut"], long
    assert (long["overflow"], long["display"], long["title"]) == ("ellipsis", "block", LONG), long
    assert not short["cut"], short
    assert short["title"] == "", short
    tree = page.js(CELL % "tree")[0]
    assert tree["row"] == tree["scroll"] == 600, tree
    assert tree["cut"], tree
    assert (tree["overflow"], tree["title"]) == ("ellipsis", LONG), tree
    for key in ("wide", "tree"):  # scrolled sideways, the header follows the columns
        page.js(f"document.querySelector('[data-key={key}] .ui-table-body').scrollLeft = 150; 1")
        page.until(f"document.querySelector('[data-key={key}] .ui-table-head').scrollLeft === 150", timeout=5)
    return {}


SCENARIOS: dict[str, Callable[[Page], dict[str, Any]]] = {"table-refresh": refresh, "table-wide": wide}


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

    run_native(App(Rows(), view), driver=drive, headless=not os.environ.get("ARDOR_SHOW"))
    return result


def child(name: str, queue: Any) -> None:
    """Runs in a process of its own (Qt wants one window system per process) and sends the result back."""
    queue.put(run_scenario(name))


if __name__ == "__main__":
    print(json.dumps(run_scenario(sys.argv[1]), ensure_ascii=False))
