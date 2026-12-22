"""Fixed today, toast action, field sizes, progress label, capped column and a failing first view, in the window.

    uv run python tests/native_polish.py toast-action

Used by tests/test_polish_native.py (`uv run pytest -m native`). Each scenario runs in its own process.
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

from ardor import App, Button, Calendar, Column, Input, Progress, State, Text, toast
from ardor.transport.native import NativeTransport, run_native


class Lab(State):
    undone: int = 0

    def delete(self) -> None:
        toast("Deleted", action=("Undo", Lab.undo))

    def undo(self) -> None:
        self.undone += 1


def lab_view(s: Lab):
    yield Calendar("", today=date(2026, 1, 15))
    yield Button("Delete", on_click=Lab.delete)
    yield Text(f"undone={s.undone}", key="undone")
    for size in ("sm", "md", "lg"):
        yield Input("", size=size, key=f"in-{size}")
    yield Progress(40, label="Upload", show_label=True, show_value=True)
    with Column(align="center", width="100%"):
        yield Column(Text("capped"), max_width=280, key="capped")


def broken_view(s: Lab):
    raise ValueError("boom")


def fixed_today(page: Page) -> dict[str, Any]:
    """The calendar marks the day it was given as today, not the browser clock's."""
    page.until("document.querySelector('.ui-calendar-day.today')")
    assert page.js("document.querySelector('.ui-calendar-day.today').dataset.iso") == "2026-01-15"
    return {}


def toast_action(page: Page) -> dict[str, Any]:
    """The toast has an Undo button the keyboard reaches; a click runs the handler and closes the toast."""
    page.click_text(".ui-button", "Delete")
    page.until("document.querySelector('.ui-toast-action')")
    assert page.js("document.querySelector('.ui-toast-action').tabIndex") == 0
    assert page.js("getComputedStyle(document.querySelector('.ui-toast-action')).cursor") == "pointer"
    page.js("document.querySelector('.ui-toast-action').click(); true")
    page.until("document.querySelector('[data-key=undone]').textContent === 'undone=1'", timeout=5)
    page.until("!document.querySelector('.ui-toast')", timeout=5)
    return {}


def sizes(page: Page) -> dict[str, Any]:
    """Input sizes match the Button ones; the progress label is on screen; the capped column is narrow and centred."""
    page.until("document.querySelector('[data-key=in-lg]')")
    heights = page.js(
        "['sm', 'md', 'lg'].map(s => document.querySelector(`[data-key=in-${s}] .ui-input`).offsetHeight)"
    )
    assert heights == [32, 36, 40], heights
    assert page.js("document.querySelector('.ui-progress-label').textContent") == "Upload"
    assert page.js("document.querySelector('.ui-progress-value').textContent") == "40%"
    box = page.js(
        "const r = document.querySelector('[data-key=capped]').getBoundingClientRect();"
        " const p = document.querySelector('[data-key=capped]').parentElement.getBoundingClientRect();"
        " ({w: r.width, left: r.left - p.left, right: p.right - r.right})"
    )
    assert box["w"] == 280, box
    assert abs(box["left"] - box["right"]) <= 1, box
    return {}


def failing_view(page: Page) -> dict[str, Any]:
    """A view that fails on the first render leaves the error on the window, not a white page."""
    page.until("document.querySelector('.ui-alert')", timeout=10)
    assert "boom" in page.js("document.querySelector('.ui-alert').textContent")
    return {}


APPS: dict[str, Callable[[], App[Any]]] = {
    "lab": lambda: App(Lab(), lab_view),
    "broken": lambda: App(Lab(), broken_view, dev=True),
}
SCENARIOS: dict[str, tuple[str, Callable[[Page], dict[str, Any]]]] = {
    "fixed-today": ("lab", fixed_today),
    "toast-action": ("lab", toast_action),
    "sizes": ("lab", sizes),
    "failing-view": ("broken", failing_view),
}


def run_scenario(name: str) -> dict[str, Any]:
    result: dict[str, Any] = {"scenario": name}
    app_name, scenario = SCENARIOS[name]

    def drive(transport: NativeTransport) -> None:
        try:
            page = Page(transport)
            page.until("document.querySelectorAll('[data-id]').length > 0", timeout=20)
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
