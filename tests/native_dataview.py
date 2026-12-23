"""DataView in the real (headless) window: the table window, and the timeline drag.

    uv run python tests/native_dataview.py window-scroll

Used by tests/dataview/test_native.py (`uv run pytest -m native`). Each scenario runs in its own process.
"""

from __future__ import annotations

import json
import os
import sys
import traceback
from collections.abc import Callable
from datetime import date, timedelta
from typing import Any

from native_driver import Page

from ardor import App, DataField, DataQuery, DataView, RowChange, State, Text, ViewSpec
from ardor.transport.native import NativeTransport, run_native

ROWS = int(os.environ.get("DV_ROWS", "10000"))
STATUS = ("To do", "Doing", "Done")

HELPERS = """
window.scroller = () => document.querySelector('.ui-grid-scroll');
window.head = () => document.querySelector('.ui-grid-head').offsetHeight;
window.drawn = () => [...document.querySelectorAll('.ui-grid-row')].map((r) => r._r);
window.cell = (r, c) => [...document.querySelectorAll('.ui-grid-row')].find((x) => x._r === r)?.children[c + 1];
window.key = (target, key, opts = {}) =>
  target.dispatchEvent(new KeyboardEvent('keydown', {key, bubbles: true, cancelable: true, ...opts}));
window.focusCell = (r, c) => {
  const x = cell(r, c);
  x.dispatchEvent(new PointerEvent('pointerdown', {bubbles: true, button: 0}));
  document.dispatchEvent(new PointerEvent('pointerup', {bubbles: true}));
};
window.text = (k) => document.querySelector(`[data-key=${k}]`)?.textContent;
true
"""


class Tasks(State):
    rows: tuple[dict, ...] = tuple(
        {
            "id": i,
            "title": f"Task {i}",
            "status": STATUS[i % 3],
            "due": date(2026, 1, 1) + timedelta(days=i % 300),
            "hours": i % 40,
        }
        for i in range(ROWS)
    )
    query: DataQuery = DataQuery()
    edits: int = 0
    last: str = ""
    deleted: int = 0

    def change(self, change: RowChange) -> None:
        self.rows = change.apply(self.rows)
        self.edits += 1
        self.last = f"{change.row}:{change.field}:{change.value}"

    def delete(self, keys: tuple[int, ...]) -> None:
        self.deleted = len(keys)
        gone = set(keys)
        self.rows = tuple(r for r in self.rows if r["id"] not in gone)


FIELDS = (
    DataField("title"),
    DataField("status", type="select", options=STATUS),
    DataField("due", type="date"),
    DataField("hours", type="number"),
)


def view(s: Tasks):
    yield DataView(
        s.rows,
        FIELDS,
        views=[ViewSpec("table")],
        query=Tasks.query,
        on_change=Tasks.change,
        on_delete=Tasks.delete,
        key="dv",
    )
    yield Text(str(s.edits), key="edits")
    yield Text(s.last, key="last")
    yield Text(str(s.deleted), key="deleted")
    yield Text(str(len(s.rows)), key="count")


def app() -> App[Any]:
    return App(Tasks(), view)


# ---------------------------------------------------------------- scenarios


def window_scroll(page: Page) -> dict[str, Any]:
    """Only the rows in view are drawn; scrolling far draws the rows there, and it is quick."""
    page.js(HELPERS)
    page.until(f"document.querySelector('.ui-grid-body').offsetHeight === {ROWS} * head()")  # laid out
    first = page.js("drawn().length")
    assert 0 < first < 80, first
    target = ROWS // 2
    page.js(f"window.__t0 = performance.now(); scroller().scrollTop = {target} * head(); true")
    page.until(f"drawn().includes({target}) && cell({target}, 0).textContent === 'Task {target}'", timeout=5)
    ms = page.js("performance.now() - __t0")
    return {"drawn": first, "rows": ROWS, "scroll_to_painted_ms": round(ms)}


def window_keys(page: Page) -> dict[str, Any]:
    """PageDown and ctrl+End cross the edge of the window: the rows are fetched and the cell keeps the focus."""
    page.js(HELPERS)
    page.js("focusCell(0, 0); true")
    page.until("document.activeElement === cell(0, 0)")
    for _ in range(8):  # 80 rows: well past the rows drawn
        page.js("key(document.activeElement, 'PageDown'); true")
    page.until("document.activeElement._r === 80 && document.activeElement._c === 0")
    assert page.js("drawn().length") < 80
    page.js("key(document.activeElement, 'ArrowDown', {ctrlKey: true}); true")
    page.until(f"document.activeElement._r === {ROWS - 1}", timeout=5)
    page.until(f"document.activeElement.parentElement.textContent.includes('Task {ROWS - 1}')")
    page.js("key(document.activeElement, 'ArrowUp'); true")
    page.until(f"document.activeElement._r === {ROWS - 2}")
    return {}


def window_edit(page: Page) -> dict[str, Any]:
    """A cell far down is edited in place and Python gets the change."""
    page.js(HELPERS)
    target = ROWS // 3
    page.until(f"document.querySelector('.ui-grid-body').offsetHeight === {ROWS} * head()")  # laid out
    page.js(f"scroller().scrollTop = {target} * head(); true")
    page.until(f"cell({target}, 3)")
    page.js(
        f"focusCell({target}, 3); cell({target}, 3).dispatchEvent(new MouseEvent('dblclick', {{bubbles: true}})); true"
    )
    page.until("document.querySelector('.ui-grid-input')")
    page.js("const i = document.querySelector('.ui-grid-input'); i.value = '77'; key(i, 'Enter'); true")
    page.until(f"text('last') === '{target}:hours:77'", timeout=5)
    assert page.js("text('edits')") == "1"
    page.until(f"cell({target}, 3)?.textContent === '77'")  # the window asked again and still shows it
    return {}


def window_delete_all(page: Page) -> dict[str, Any]:
    """ "Select all" ticks rows that are not drawn; Delete (and the confirmation) sends every one of them."""
    page.js(HELPERS)
    page.js("document.querySelector('.ui-grid-head .ui-checkbox').click(); true")
    page.until("document.querySelector('.ui-grid-head .ui-checkbox').checked")
    page.js("document.querySelector('.ui-grid-row .ui-checkbox').click(); true")  # leave the first row out
    page.js("focusCell(1, 1); key(document.activeElement, 'Delete'); true")
    page.until("document.querySelector('dialog, [role=alertdialog], [role=dialog]')", timeout=5)
    page.js(
        "[...document.querySelectorAll('dialog button, [role=alertdialog] button, [role=dialog] button')]"
        ".find((b) => b.textContent.trim() === 'Delete').click(); true"
    )
    page.until(f"text('deleted') === '{ROWS - 1}'", timeout=10)
    assert page.js("text('count')") == "1"
    return {}


SCENARIOS: dict[str, Callable[[Page], dict[str, Any]]] = {
    "window-scroll": window_scroll,
    "window-keys": window_keys,
    "window-edit": window_edit,
    "window-delete-all": window_delete_all,
}


def run_scenario(name: str) -> dict[str, Any]:
    result: dict[str, Any] = {"scenario": name}

    def drive(transport: NativeTransport) -> None:
        try:
            page = Page(transport)
            page.until("document.querySelectorAll('.ui-grid-row').length > 3", timeout=20)
            result.update(SCENARIOS[name](page), ok=True)
        except Exception as exc:  # the report goes back for the test to show
            result.update(ok=False, error=f"{type(exc).__name__}: {exc}", trace=traceback.format_exc(limit=3))
        finally:
            transport.close()

    run_native(app(), driver=drive, headless=not os.environ.get("ARDOR_SHOW"))
    return result


def child(name: str, queue: Any) -> None:
    """Runs in a process of its own (Qt wants one window system per process) and sends the result back."""
    queue.put(run_scenario(name))


if __name__ == "__main__":
    print(json.dumps(run_scenario(sys.argv[1]), ensure_ascii=False))
