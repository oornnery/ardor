"""Sortable and FlowSteps in the real (headless) window: drag, keyboard, nested containers, content left alone, undo.

    uv run python tests/native_sortable.py sortable-drag

Used by tests/sortable/test_native.py and tests/flow/test_native.py (`uv run pytest -m native`). Each scenario runs in
its own process.
"""

from __future__ import annotations

import json
import os
import sys
import time
import traceback
from collections.abc import Callable
from dataclasses import field
from typing import Any

from native_controls import HELPERS
from native_driver import Page

from ardor import (
    App,
    Button,
    Card,
    Column,
    Field,
    FlowChange,
    FlowEditor,
    FlowNode,
    FlowStep,
    FlowSteps,
    Input,
    Kanban,
    KanbanCard,
    KanbanColumn,
    KanbanMove,
    Row,
    Sortable,
    SortableList,
    SortMove,
    State,
    Text,
)
from ardor.transport.native import NativeTransport, run_native

STEPS = (
    FlowStep("open", "Open the page"),
    FlowStep("loop", "Repeat", "repeat", steps=(FlowStep("click", "Click"),)),
    FlowStep("test", "If it fails", "if", steps=(), otherwise=()),
)
PALETTE = (FlowStep("x", "Wait", "wait"), FlowStep("x", "Loop", "repeat", steps=()))

# `__at(grip, x, y)` presses the grip of an item and moves there; `__drop()` releases.
DRAG = """
window.__item = (id) => document.querySelector(`.ui-sort-item[data-item="${id}"]`);
window.__grip = (id) => __item(id).querySelector('.ui-sort-grip');
window.__fire = (on, type, x, y) => on.dispatchEvent(new PointerEvent(type, {bubbles: true, cancelable: true,
  button: 0, buttons: 1, clientX: x, clientY: y}));
window.__press = (on) => {
  const r = on.getBoundingClientRect();
  __fire(on, 'pointerdown', r.left + 4, r.top + 4);
};
window.__over = (el, part) => {
  const r = el.getBoundingClientRect();
  __fire(document, 'pointermove', r.left + r.width / 2, r.top + r.height * part);
};
window.__drop = () => __fire(document, 'pointerup', 0, 0);
true
"""


class Demo(State):
    lists: dict[str, tuple[str, ...]] = field(
        default_factory=lambda: {"left": ("a", "b"), "b": ("b1", "b2"), "right": ("c",), "empty": ()}
    )
    frozen: bool = False
    note: Field = Field("hello")
    clicks: int = 0
    codecs: tuple[str, ...] = ("one", "two", "three")
    steps: tuple[FlowStep, ...] = STEPS
    board: tuple[KanbanColumn, ...] = (
        KanbanColumn("todo", "To do", (KanbanCard("k1", "First"), KanbanCard("k2", "Second"))),
        KanbanColumn("done", "Done", (KanbanCard("k3", "Third"),)),
    )
    nodes: tuple[FlowNode, ...] = (FlowNode("n1", "Start", 0, 0),)

    def move(self, move: SortMove) -> None:
        if not self.frozen:
            self.lists = move.apply(self.lists)

    def move_card(self, move: KanbanMove) -> None:
        self.board = move.apply(self.board)

    def rewire(self, change: FlowChange) -> None:
        self.nodes = change.nodes

    def click(self) -> None:
        self.clicks += 1

    def freeze_order(self) -> None:
        self.frozen = True

    def change(self, steps: tuple[FlowStep, ...]) -> None:
        if not self.frozen:
            self.steps = steps

    def trim(self) -> None:
        """The app itself changes the steps, as another user or a job would."""
        self.steps = self.steps[1:]


def container(s: Demo, key: str):
    with Sortable(key=key, group="demo", on_move=Demo.move, label=f"List {key}"):
        for name in s.lists[key]:
            with Card(key=name, pad=2, gap=1):
                yield Text(f"Card {name}")
                if name == "a":
                    yield Input(s.note)
                    yield Button("Count", on_click=Demo.click)
                if name == "b":
                    yield container(s, "b")


def sortable_view(s: Demo):
    with Row(gap=4, align="start"):
        for key in ("left", "right", "empty"):
            with Column(width=56):
                yield container(s, key)
    yield SortableList(Demo.codecs, [("one", "One"), ("two", "Two"), ("three", "Three")])
    yield Button("Freeze", on_click=Demo.freeze_order)
    yield Text(" ".join(f"{k}:{','.join(v)}" for k, v in s.lists.items()), key="did")
    yield Text(f"clicks {s.clicks}", key="clicks")
    yield Text(",".join(s.codecs), key="codecs")


def _outline(steps: tuple[FlowStep, ...]) -> str:
    def one(step: FlowStep) -> str:
        inner = "" if step.steps is None else f"({_outline(step.steps)})"
        return step.title + inner + ("" if step.otherwise is None else f"/({_outline(step.otherwise)})")

    return ",".join(map(one, steps))


def steps_view(s: Demo):
    with Column(width=120):
        yield FlowSteps(s.steps, on_change=Demo.change, palette=PALETTE, key="flow")
        yield Button("Freeze", on_click=Demo.freeze_order)
        yield Button("Trim", on_click=Demo.trim)
        yield Text(_outline(s.steps), key="did")


def shared_view(s: Demo):
    """Kanban and FlowEditor, which share the drag, the announcements and the palette menu."""
    yield Kanban(s.board, on_move=Demo.move_card)
    yield FlowEditor(s.nodes, on_change=Demo.rewire, palette=[("action", "New job", "clock")], height=60)
    yield Text(" ".join(f"{c.id}:{','.join(k.id for k in c.cards)}" for c in s.board), key="did")
    yield Text(",".join(n.title for n in s.nodes), key="nodes")


def _shows(page: Page, key: str, text: str) -> None:
    page.until(f"document.querySelector('[data-key={key}]').textContent === {json.dumps(text)}")


def _said(page: Page, text: str) -> None:
    page.until(f"[...document.querySelectorAll('.ui-live')].some(e => e.textContent.includes({json.dumps(text)}))")


def _drag(page: Page, item: str, to: str, part: float) -> None:
    """Presses the grip of `item` and moves to `part` of the height of the element `to` (a JS expression)."""
    page.js(f"{{ __press(__grip('{item}')); __over({to}, {part}); }} true")


def _keys(page: Page, *keys: str) -> None:
    for key in keys:
        page.js(
            "document.activeElement.dispatchEvent(new KeyboardEvent('keydown', "
            f"{{key: {json.dumps(key)}, bubbles: true, cancelable: true}})); true"
        )


def _undo(page: Page, *, redo: bool = False) -> None:
    page.js(
        "document.activeElement.dispatchEvent(new KeyboardEvent('keydown', "
        f"{{key: 'z', ctrlKey: true, shiftKey: {json.dumps(redo)}, bubbles: true, cancelable: true}})); true"
    )


def sortable_drag(page: Page) -> dict[str, Any]:
    page.js(DRAG)
    page.js(HELPERS)
    page.until("__grip('b1')")
    seen = page.js("probe('.ui-sort-grip')")
    assert seen == {"cursor": "grab", "hover": True}, seen
    _drag(page, "a", "__item('c')", 0.9)
    assert page.js("document.querySelectorAll('.ui-sort-line').length") == 1
    page.js("__drop(); true")
    _shows(page, "did", "left:b b:b1,b2 right:c,a empty:")
    _drag(page, "c", "document.querySelector('[data-key=empty]')", 0.5)
    assert page.js("document.querySelector('[data-key=empty]').classList.contains('over')")
    page.js("__drop(); true")
    _shows(page, "did", "left:b b:b1,b2 right:a empty:c")
    _drag(page, "a", "__item('b2')", 0.1)  # into the container inside b
    page.js("__drop(); true")
    _shows(page, "did", "left:b b:b1,a,b2 right: empty:c")
    _drag(page, "b", "__item('b1')", 0.9)  # b inside itself: its own container is no target
    page.js("__drop(); true")
    time.sleep(0.2)
    _shows(page, "did", "left:b b:b1,a,b2 right: empty:c")
    assert page.js("!document.querySelector('.ui-sort-line, .ui-sort-item.dragging, .ui-sort.over')")
    return {}


def sortable_content(page: Page) -> dict[str, Any]:
    """Pressing and moving anywhere but the grip never drags; the button and the field work; a refusal is said."""
    page.js(DRAG)
    page.until("__grip('a')")
    for inside in (".ui-text", "input", "button.ui-button", ".ui-card"):
        page.js(f"{{ __press(__item('a').querySelector('{inside}')); __over(__item('c'), 0.9); }} true")
        assert page.js("!document.querySelector('.ui-sort-line, .dragging')"), inside
        page.js("__drop(); true")
    page.js(
        "getSelection().selectAllChildren(__item('a').querySelector('.ui-text'));"
        " __item('a').querySelector('button.ui-button').click(); true"
    )
    assert page.js("getSelection().toString()") == "Card a"
    _shows(page, "clicks", "clicks 1")
    page.type("[data-item=a] input", "typed")
    _drag(page, "a", "__item('c')", 0.1)
    page.js("__drop(); true")
    _shows(page, "did", "left:b b:b1,b2 right:a,c empty:")
    page.until("__item('a').querySelector('input').value === 'typed'")
    page.click_text(".ui-button", "Freeze")
    time.sleep(0.2)
    _drag(page, "a", "__item('c')", 0.9)
    page.js("__drop(); true")
    _said(page, "Card a did not change place.")
    # the older list shares the drag code
    page.js(
        "{ const rows = document.querySelectorAll('.ui-sortable-item'); __press(rows[0]); __over(rows[2], 0.9);"
        " __drop(); } true"
    )
    _shows(page, "codecs", "two,three,one")
    return {}


def sortable_keyboard(page: Page) -> dict[str, Any]:
    page.js(DRAG)
    page.until("__grip('a')")
    page.js("__grip('a').focus(); true")
    assert page.js("__grip('a').getAttribute('aria-label')").startswith("Move Card a")
    _keys(page, " ")
    _said(page, "Card a, position 1 of 2 in List left. Picked up.")
    _keys(page, "ArrowDown")  # the first place after b's own start is inside b
    _said(page, "position 1 of 3 in List b.")
    _keys(page, "ArrowDown", "Escape")
    _said(page, "Move cancelled. Card a returned to its place.")
    _shows(page, "did", "left:a,b b:b1,b2 right:c empty:")
    _keys(page, " ", "ArrowDown", "ArrowDown", " ")
    _shows(page, "did", "left:b b:b1,a,b2 right:c empty:")
    _said(page, "position 2 of 3 in List b. Dropped.")
    page.until("document.activeElement === __grip('a')")  # another element, the same item
    _keys(page, " ", "ArrowRight", "ArrowRight", " ")
    _shows(page, "did", "left:b b:b1,b2 right:c empty:a")
    page.until("document.activeElement === __grip('a')")
    _keys(page, " ", "ArrowLeft", " ")
    _shows(page, "did", "left:b b:b1,b2 right:a,c empty:")
    page.until("document.activeElement === __grip('a')")
    _keys(page, " ")
    page.js("document.activeElement.blur(); true")
    _said(page, "Move cancelled.")
    return {}


def shared_parts(page: Page) -> dict[str, Any]:
    page.js(DRAG)
    page.js("window.__card = (id) => document.querySelector(`.ui-kanban-card[data-card=${id}]`); true")
    page.until("__card('k1')")
    page.js("{ __press(__card('k1')); __over(__card('k3'), 0.9); __drop(); } true")
    _shows(page, "did", "todo:k2 done:k3,k1")
    page.js("__card('k1').focus(); true")
    _keys(page, " ", "ArrowLeft", " ")
    _said(page, "Dropped.")
    page.until("document.querySelector('[data-key=did]').textContent.endsWith('done:k3')")
    page.js("document.querySelector('.ui-flow button[aria-haspopup=menu]').click(); true")
    page.click_text(".ui-menu-item", "New job")
    _shows(page, "nodes", "Start,New job")
    return {}


def steps_edit(page: Page) -> dict[str, Any]:
    page.js(DRAG)
    page.js(HELPERS)
    page.until("__grip('open')")
    start = "Open the page,Repeat(Click),If it fails()/()"
    _shows(page, "did", start)
    for selector in (".ui-steps-title", ".ui-steps-add", ".ui-flow-btn"):
        assert page.js(f"probe('{selector}')")["hover"], selector
    states = [start]

    def changed(text: str) -> None:
        _shows(page, "did", text)
        states.append(text)

    # move: into the else branch by drag, then into the loop by keyboard
    _drag(page, "open", "__item('test').querySelectorAll('.ui-sort')[1]", 0.5)
    page.js("__drop(); true")
    changed("Repeat(Click),If it fails()/(Open the page)")
    page.js("__grip('open').focus(); true")
    _keys(page, " ", "ArrowLeft", "ArrowLeft", "ArrowDown", " ")
    changed("Repeat(Click,Open the page),If it fails()/()")
    page.until("document.activeElement === __grip('open')")
    # rename
    page.js("__item('click').querySelector('.ui-steps-title').click(); true")
    page.js("document.activeElement.value = 'Press'; true")
    _keys(page, "Enter")
    changed("Repeat(Press,Open the page),If it fails()/()")
    # add, at the end of the then branch
    page.js("__item('test').querySelector('.ui-steps-add').click(); true")
    page.click_text(".ui-menu-item", "Loop")
    changed("Repeat(Press,Open the page),If it fails(Loop())/()")
    # remove a block with what it holds
    page.js("__grip('loop').focus(); true")
    _keys(page, "Delete")
    changed("If it fails(Loop())/()")
    for text in reversed(states[:-1]):
        _undo(page)
        _shows(page, "did", text)
    for text in states[1:]:
        _undo(page, redo=True)
        _shows(page, "did", text)
    return {}


def steps_refused(page: Page) -> dict[str, Any]:
    """Python did not take the change: the page goes back, and the refused change is not in the history."""
    page.js(DRAG)
    page.until("__grip('open')")
    _drag(page, "loop", "__item('click')", 0.9)  # inside itself
    assert page.js("!document.querySelector('.ui-sort-line, .ui-sort.over')")
    page.js("__drop(); true")
    page.click_text(".ui-button", "Freeze")
    time.sleep(0.2)
    page.js("__grip('open').focus(); true")
    _keys(page, "Delete")
    page.until("!__item('open')")
    _said(page, "Change refused")
    page.until("__item('open')")
    assert page.js("document.querySelector('.ui-steps-bar button').getAttribute('aria-disabled')") == "true"
    return {}


def steps_history(page: Page) -> dict[str, Any]:
    """A menu left open while the app changes the steps still adds; a refusal keeps the changes already confirmed."""
    page.js(DRAG)
    page.until("__grip('open')")
    page.js("__item('test').querySelector('.ui-steps-add').click(); true")
    page.click_text(".ui-button", "Trim")
    _shows(page, "did", "Repeat(Click),If it fails()/()")
    page.click_text(".ui-menu-item", "Loop")
    _shows(page, "did", "Repeat(Click),If it fails(Loop())/()")
    # refused right after a confirmed one, before the page stops waiting for it
    page.click_text(".ui-button", "Freeze")
    page.js("__grip('loop').focus(); true")
    _keys(page, "Delete")
    _said(page, "Change refused")
    page.until("__item('loop')")
    assert page.js("document.querySelector('.ui-steps-bar button').getAttribute('aria-disabled')") == "false"
    return {}


SCENARIOS: dict[str, tuple[Callable[[Any], Any], Callable[[Page], dict[str, Any]]]] = {
    "sortable-drag": (sortable_view, sortable_drag),
    "sortable-content": (sortable_view, sortable_content),
    "sortable-keyboard": (sortable_view, sortable_keyboard),
    "shared-parts": (shared_view, shared_parts),
    "steps-edit": (steps_view, steps_edit),
    "steps-refused": (steps_view, steps_refused),
    "steps-history": (steps_view, steps_history),
}


def run_scenario(name: str) -> dict[str, Any]:
    result: dict[str, Any] = {"scenario": name}
    view, scenario = SCENARIOS[name]

    def drive(transport: NativeTransport) -> None:
        try:
            page = Page(transport)
            page.until("document.querySelectorAll('[data-id]').length > 1", timeout=20)
            result.update(scenario(page), ok=True)
        except Exception as exc:  # the report goes back for the test to show
            result.update(ok=False, error=f"{type(exc).__name__}: {exc}", trace=traceback.format_exc(limit=3))
        finally:
            transport.close()

    run_native(App(Demo(), view), driver=drive, headless=not os.environ.get("ARDOR_SHOW"))
    return result


def child(name: str, queue: Any) -> None:
    """Runs in a process of its own (Qt wants one window system per process) and sends the result back."""
    queue.put(run_scenario(name))


if __name__ == "__main__":
    print(json.dumps(run_scenario(sys.argv[1]), ensure_ascii=False))
