"""A windowed DataView table in the real (headless) window: copy, paste and clear over a range, the top after a filter,
the row menu, column reorder and the select editor on rows far down.

    uv run python tests/native_grid_range.py range-copy

Used by tests/grid/test_native.py (`uv run pytest -m native`). Each scenario runs in its own process.
"""

from __future__ import annotations

import json
import os
import sys
import traceback
from collections.abc import Callable
from typing import Any

from native_dataview import HELPERS, STATUS
from native_driver import Page

from ardor import App, DataField, DataGrid, DataQuery, DataView, GridColumn, RowChange, State, Text, ViewSpec
from ardor.transport.native import NativeTransport, run_native

ROWS = 4000  # with three columns, "select all" is above the cap of cells
FAR = 2000  # a row the page never loads unless it scrolls there

EXTRA = """
window.__clip = null;
Object.defineProperty(navigator, 'clipboard', {configurable: true, value: {writeText: (t) => { window.__clip = t; }}});
window.grid = () => document.querySelector('.ui-datagrid');
window.toRow = (r) => { scroller().scrollTop = r * head(); };
window.send = (type, text) => {
  const data = new DataTransfer();
  if (text !== undefined) data.setData('text/plain', text);
  grid().dispatchEvent(new ClipboardEvent(type, {clipboardData: data, bubbles: true, cancelable: true}));
};
true
"""


class Tasks(State):
    rows: tuple[dict, ...] = tuple(
        {"id": i, "title": f"Task {i}", "status": STATUS[i % 3], "hours": i % 40, "done": False} for i in range(ROWS)
    )
    spec: ViewSpec = ViewSpec("table")
    query: DataQuery = DataQuery()
    last: str = ""
    deleted: str = ""
    opened: str = ""

    def change(self, change: RowChange) -> None:
        self.rows = change.apply(self.rows)
        self.last = ";".join(f"{c.row}:{c.field}:{c.value}" for c in change.cells)

    def delete(self, keys: tuple[int, ...]) -> None:
        self.deleted = ",".join(map(str, keys))
        self.rows = tuple(r for r in self.rows if r["id"] not in set(keys))

    def open(self, key: int) -> None:
        self.opened = str(key)

    def views(self, spec: ViewSpec) -> None:
        self.spec = spec


FIELDS = (
    DataField("title"),
    DataField("status", type="select", options=STATUS),
    DataField("hours", type="number"),
    DataField("done", type="checkbox"),
)


def view(s: Tasks):
    yield DataView(
        s.rows,
        FIELDS,
        views=[s.spec],
        query=Tasks.query,
        on_change=Tasks.change,
        on_delete=Tasks.delete,
        on_open=Tasks.open,
        on_views=Tasks.views,
        key="dv",
    )
    yield Text(s.last, key="last")
    yield Text(s.deleted, key="deleted")
    yield Text(s.opened, key="opened")
    yield Text(
        str(sum(1 for r in s.rows if r["title"] == "")),
        key="blank",
    )
    yield Text(",".join(s.spec.order), key="order")
    yield Text(str(sum(1 for r in s.rows if r["done"])), key="ticked")


def app() -> App[Any]:
    return App(Tasks(), view)


class Footed(State):
    rows: tuple[dict, ...] = tuple({"id": i, "title": f"Task {i}"} for i in range(ROWS))


def footed(s: Footed):
    yield DataGrid(s.rows, [GridColumn("title", "Title")], Text(f"{len(s.rows)} rows", key="total"), key="g")


def ready(page: Page) -> None:
    page.js(HELPERS)
    page.js(EXTRA)


def select_rows(page: Page, first: int, count: int, col: int = 0) -> None:
    """Focus the cell of `first` and extend the range `count` rows down with Shift+PageDown / Shift+ArrowDown."""
    page.until(f"(toRow({first}), cell({first}, {col}))")
    page.js(f"focusCell({first}, {col}); true")
    page.until(f"document.activeElement === cell({first}, {col})")
    for _ in range(count // 10):
        row = page.js("document.activeElement._r")
        page.js("key(document.activeElement, 'PageDown', {shiftKey: true}); true")
        page.until(f"document.activeElement._r > {row}")
    for _ in range(count % 10):
        row = page.js("document.activeElement._r")
        page.js("key(document.activeElement, 'ArrowDown', {shiftKey: true}); true")
        page.until(f"document.activeElement._r > {row}")


# ---------------------------------------------------------------- scenarios


def range_copy(page: Page) -> dict[str, Any]:
    """A range taller than the rows drawn is copied by Python: the clipboard gets every row of it."""
    ready(page)
    select_rows(page, FAR, 120)
    page.js("send('copy'); true")
    page.until("window.__clip !== null")
    lines = page.js("window.__clip").split("\n")
    assert len(lines) == 121, len(lines)
    assert lines[0].startswith(f"Task {FAR}"), lines[0]
    assert lines[-1].startswith(f"Task {FAR + 120}"), lines[-1]
    return {}


def range_copy_cap(page: Page) -> dict[str, Any]:
    """Select all (more cells than the cap): nothing is copied and a toast says why."""
    ready(page)
    page.js("focusCell(0, 0); key(document.activeElement, 'a', {ctrlKey: true}); send('copy'); true")
    page.until("document.querySelector('.ui-toast-title')?.textContent.includes('Too many cells')")
    assert page.js("window.__clip") is None
    return {}


def range_paste(page: Page) -> dict[str, Any]:
    """Pasting at a row far down writes the cells through `on_change`, as one change."""
    ready(page)
    page.until(f"(toRow({FAR}), cell({FAR}, 0))")
    page.js(f"focusCell({FAR}, 0); send('paste', 'Alpha\\tDone\\t7\\nBeta\\tDoing\\t8'); true")
    one, two = f"{FAR}:title:Alpha;{FAR}:status:Done;{FAR}:hours:7", f"{FAR + 1}:title:Beta;{FAR + 1}:status:Doing"
    page.until(f"text('last') === '{one};{two};{FAR + 1}:hours:8'", timeout=5)
    page.until(f"cell({FAR + 1}, 0)?.textContent === 'Beta'")
    return {}


def range_clear(page: Page) -> dict[str, Any]:
    """Backspace over a range taller than the drawn rows empties every row of it."""
    ready(page)
    select_rows(page, FAR, 120)
    page.js("key(document.activeElement, 'Backspace'); true")
    page.until("text('blank') === '121'", timeout=5)
    return {}


def range_toggle(page: Page) -> dict[str, Any]:
    """Space over a range of checkbox cells taller than the drawn rows ticks every row of it."""
    ready(page)
    select_rows(page, FAR, 120, 3)
    page.js("key(document.activeElement, ' '); true")
    page.until("text('ticked') === '121'", timeout=5)
    return {}


def footer_pinned(page: Page) -> dict[str, Any]:
    """The footer of a windowed grid sits under the scroll area and stays put while the rows scroll."""
    page.until("document.querySelector('.ui-grid-foot')?.textContent === '4000 rows'")
    foot = "document.querySelector('.ui-grid-foot').getBoundingClientRect()"
    page.js("const s = document.querySelector('.ui-grid-scroll'); s.scrollTop = 5000; true")
    page.until("document.querySelector('.ui-grid-scroll').scrollTop > 0")
    scroll = "document.querySelector('.ui-grid-scroll').getBoundingClientRect()"
    assert page.js(f"{foot}.top >= {scroll}.bottom - 1"), "footer is not under the rows"
    assert page.js(f"{foot}.width") == page.js("document.querySelector('.ui-datagrid').clientWidth")
    return {}


def filter_top(page: Page) -> dict[str, Any]:
    """After scrolling down, a new search starts at the first row."""
    ready(page)
    page.until(f"(toRow({FAR}), drawn().includes({FAR}))")
    page.js(
        "const i = document.querySelector('[data-key=dv-search] input'); i.focus(); i.value = 'Task 1';"
        " i.dispatchEvent(new Event('input', {bubbles: true})); true"
    )
    page.until("scroller().scrollTop === 0 && cell(0, 0)?.textContent === 'Task 1'", timeout=5)
    return {}


def row_menu(page: Page) -> dict[str, Any]:
    """The context menu of a row far down opens it or deletes it."""
    ready(page)
    page.until(f"(toRow({FAR}), cell({FAR}, 0))")
    page.js(f"cell({FAR}, 0).dispatchEvent(new MouseEvent('contextmenu', {{bubbles: true, cancelable: true}})); true")
    page.until("document.querySelector('.ui-grid-menu .ui-menu-item')")
    page.js("document.querySelector('.ui-grid-menu .ui-menu-item').click(); true")
    page.until(f"text('opened') === '{FAR}'")
    page.js(f"cell({FAR}, 0).dispatchEvent(new MouseEvent('contextmenu', {{bubbles: true, cancelable: true}})); true")
    page.until("document.querySelector('.ui-grid-menu .destructive')")
    page.js("document.querySelector('.ui-grid-menu .destructive').click(); true")
    page.until(f"text('deleted') === '{FAR}'", timeout=5)
    return {}


def column_reorder(page: Page) -> dict[str, Any]:
    """Alt+Right on a header moves the column; the rows far down still draw it, and a copy follows the new order."""
    ready(page)
    page.js("document.querySelectorAll('.ui-grid-head > *')[1].focus(); true")
    page.js("key(document.activeElement, 'ArrowRight', {altKey: true}); true")
    page.until("text('order').startsWith('status,title')", timeout=5)
    page.until(f"(toRow({FAR}), cell({FAR}, 0))")
    assert page.js(f"cell({FAR}, 1).textContent") == f"Task {FAR}"
    select_rows(page, FAR, 1, 0)
    page.js("key(document.activeElement, 'ArrowRight', {shiftKey: true}); send('copy'); true")
    page.until("window.__clip !== null")
    assert page.js("window.__clip").split("\n")[0].split("\t")[:2] == [STATUS[FAR % 3], f"Task {FAR}"]
    return {}


def select_editor(page: Page) -> dict[str, Any]:
    """The option picker of a select cell far down writes the choice to that row."""
    ready(page)
    page.until(f"(toRow({FAR}), cell({FAR}, 1))")
    page.js(f"focusCell({FAR}, 1); key(document.activeElement, 'Enter'); true")
    page.until("document.querySelector('.ui-grid-picker .ui-option')")
    other = STATUS[(FAR + 1) % 3]
    page.js(
        "[...document.querySelectorAll('.ui-grid-picker .ui-option')]"
        f".find((o) => o.textContent.includes('{other}'))"
        ".dispatchEvent(new PointerEvent('pointerdown', {bubbles: true})); true"
    )
    page.until(f"text('last') === '{FAR}:status:{other}'", timeout=5)
    return {}


SCENARIOS: dict[str, Callable[[Page], dict[str, Any]]] = {
    "range-copy": range_copy,
    "range-copy-cap": range_copy_cap,
    "range-paste": range_paste,
    "range-clear": range_clear,
    "range-toggle": range_toggle,
    "footer-pinned": footer_pinned,
    "filter-top": filter_top,
    "row-menu": row_menu,
    "column-reorder": column_reorder,
    "select-editor": select_editor,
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

    run_native(
        App(Footed(), footed) if name == "footer-pinned" else app(),
        driver=drive,
        headless=not os.environ.get("ARDOR_SHOW"),
    )
    return result


def child(name: str, queue: Any) -> None:
    """Runs in a process of its own (Qt wants one window system per process) and sends the result back."""
    queue.put(run_scenario(name))


if __name__ == "__main__":
    print(json.dumps(run_scenario(sys.argv[1]), ensure_ascii=False))
