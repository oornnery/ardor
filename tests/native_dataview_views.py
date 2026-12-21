"""The DataView timeline, form and chart views in the real (headless) window.

    uv run python tests/native_dataview_views.py timeline-drag

Used by tests/test_dataview_views_native.py (`uv run pytest -m native`). Each scenario runs in its own process.
"""

from __future__ import annotations

import json
import os
import sys
import traceback
from collections.abc import Callable
from datetime import date
from typing import Any

from native_driver import Page

from ardor import App, DataField, DataQuery, DataView, RowChange, State, Text, ViewSpec
from ardor.transport.native import NativeTransport, run_native

STATUS = ("To do", "Doing", "Done")
FIELDS = (
    DataField("title", required=True),
    DataField("status", type="select", options=STATUS),
    DataField("start", type="date"),
    DataField("end", type="date"),
    DataField("hours", type="number"),
)
ROWS = (
    {"id": 1, "title": "Write", "status": "To do", "start": date(2026, 5, 4), "end": date(2026, 5, 8), "hours": 3},
    {"id": 2, "title": "Fix", "status": "Done", "start": date(2026, 5, 6), "end": None, "hours": 5},
    {"id": 3, "title": "Ship", "status": "To do", "start": None, "end": None, "hours": 4},
)
VIEWS = (
    ViewSpec("timeline", start="start", end="end", scale="day"),
    ViewSpec("form"),
    ViewSpec("chart", chart="bar", x="status", y="hours", agg="sum"),
)


class Plan(State):
    rows: tuple[dict, ...] = ROWS
    query: DataQuery = DataQuery()
    view: str = "timeline"
    last: str = ""
    added: str = ""

    def change(self, change: RowChange) -> None:
        self.rows = change.apply(self.rows)
        self.last = ",".join(f"{c.row}:{c.field}:{c.value}" for c in change.cells)

    def add(self, values: dict) -> None:
        self.rows = (*self.rows, {"id": len(self.rows) + 1, **values})
        self.added = json.dumps(values, default=str, sort_keys=True)


def view(s: Plan):
    yield DataView(
        s.rows,
        FIELDS,
        views=VIEWS,
        view=Plan.view,
        query=Plan.query,
        on_change=Plan.change,
        on_add=Plan.add,
        key="dv",
    )
    yield Text(s.last, key="last")
    yield Text(s.added, key="added")
    yield Text(str(len(s.rows)), key="count")
    yield Text(json.dumps([f.field for f in s.query.leaves()]), key="filters")


def app() -> App[Any]:
    return App(Plan(), view)


# ---------------------------------------------------------------- scenarios

DAY_PX = 28  # the gantt day scale
HELPERS = """
window.text = (k) => document.querySelector(`[data-key=${k}]`)?.textContent;
window.pointer = (target, type, x) =>
  target.dispatchEvent(new PointerEvent(type, {bubbles: true, button: 0, clientX: x}));
window.drag = (selector, dx, at) => {
  const el = document.querySelector(selector);
  const r = el.getBoundingClientRect();
  const x = r.left + at * r.width + 2;
  pointer(el, 'pointerdown', x);
  pointer(document, 'pointermove', x + dx);
  pointer(document, 'pointerup', x + dx);
  return true;
};
true
"""


def timeline_drag(page: Page) -> dict[str, Any]:
    """Dragging a bar three days right, then its right edge two days, writes the start and end fields."""
    page.js(HELPERS)
    page.until("document.querySelector('.ui-gantt-bar[data-task=\"1\"]')")
    page.js(f"drag('.ui-gantt-bar[data-task=\"1\"]', 3 * {DAY_PX}, 0.5)")
    page.until("text('last') === '1:start:2026-05-07,1:end:2026-05-11'", timeout=5)
    page.until("document.querySelector('.ui-gantt-bar[data-task=\"1\"] .ui-gantt-bar-text')")
    page.js(f"drag('.ui-gantt-bar[data-task=\"1\"] .ui-gantt-grip.end', 2 * {DAY_PX}, 0)")
    page.until("text('last') === '1:start:2026-05-07,1:end:2026-05-13'", timeout=5)
    return {}


def form_submit(page: Page) -> dict[str, Any]:
    """Submit with a required field empty shows the message and adds nothing; filled, it adds a typed row and clears."""
    page.js(HELPERS)
    page.js("document.querySelector('[data-key=dv-views] button:nth-child(2)').click(); true")
    page.until("document.querySelector('[data-key=dv-form]')")
    page.js("document.querySelector('[data-key=dv-submit]').click(); true")
    page.until("document.querySelector('.ui-dvform-error')", timeout=5)
    assert page.js("text('count')") == "3"
    page.js(
        "const f = document.querySelector('[data-key=dvf-title] input'); f.value = 'New thing';"
        "const h = document.querySelector('[data-key=dvf-hours] input'); h.value = '7'; true"
    )
    page.js("document.querySelector('[data-key=dv-submit]').click(); true")
    page.until("text('count') === '4'", timeout=5)
    added = json.loads(page.js("text('added')"))
    assert (added["title"], added["hours"], added["status"]) == ("New thing", 7, None), added
    page.until("document.querySelector('.ui-dvform-status.ok')?.textContent === 'Row added.'", timeout=5)
    assert page.js("document.querySelector('[data-key=dvf-title] input').value") == ""
    assert page.js("document.querySelectorAll('.ui-dvform-error').length") == 0
    return {}


def chart_pick(page: Page) -> dict[str, Any]:
    """Clicking a bar adds a filter for its status; the chip shows it and clicking the chip removes it."""
    page.js(HELPERS)
    page.js("document.querySelector('[data-key=dv-views] button:nth-child(3)').click(); true")
    page.until("document.querySelectorAll('[data-pick]').length === 2", timeout=5)
    page.js("document.querySelectorAll('[data-pick]')[1].dispatchEvent(new MouseEvent('click', {bubbles: true})); true")
    page.until("text('filters') === '[\"status\"]'", timeout=5)
    page.until("document.querySelector('[data-key=dv-chip-status]')", timeout=5)
    page.until("document.querySelectorAll('[data-pick]').length === 1", timeout=5)
    page.js("document.querySelector('[data-key=dv-chip-status]').click(); true")
    page.until("text('filters') === '[]'", timeout=5)
    page.until("document.querySelectorAll('[data-pick]').length === 2", timeout=5)
    return {}


SCENARIOS: dict[str, Callable[[Page], dict[str, Any]]] = {
    "timeline-drag": timeline_drag,
    "form-submit": form_submit,
    "chart-pick": chart_pick,
}


def run_scenario(name: str) -> dict[str, Any]:
    result: dict[str, Any] = {"scenario": name}

    def drive(transport: NativeTransport) -> None:
        try:
            page = Page(transport)
            page.until("document.querySelector('[data-key=dv-views]')", timeout=20)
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
