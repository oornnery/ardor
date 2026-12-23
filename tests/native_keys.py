"""Native scenarios that need a real key press: a `KeyboardEvent` made in JS submits no form and writes no text."""

from __future__ import annotations

import time
from typing import Any

from ardor import App, Button, Column, Input, Shape, State, Text, TextArea, Whiteboard, confirm, prompt

WIDTHS = (320, 480, 640)


def press(page: Any, *names: str) -> None:
    """Presses keys in the page as the system does. `names`: a letter, or the name Qt gives the key (`Return`)."""
    from qtpy.QtCore import QEvent, Qt, QTimer
    from qtpy.QtGui import QKeyEvent
    from qtpy.QtWebEngineWidgets import QWebEngineView
    from qtpy.QtWidgets import QApplication

    native = page.transport.win.native

    def send() -> None:
        target = native.findChild(QWebEngineView).focusProxy()
        for name in names:
            code = getattr(Qt.Key, f"Key_{name.capitalize()}")
            text = {"Return": "\r"}.get(name, name if len(name) == 1 else "")
            for kind in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
                QApplication.sendEvent(target, QKeyEvent(kind, code, Qt.KeyboardModifier.NoModifier, text))

    QTimer.singleShot(0, native, send)
    time.sleep(0.4)


class Asked(State):
    log: tuple[str, ...] = ()

    def ask(self) -> None:
        prompt("New name", Asked.named)

    def sure(self) -> None:
        confirm("Delete?", Asked.deleted)

    def named(self, value: str) -> None:
        self.log = (*self.log, f"name={value}")

    def deleted(self) -> None:
        self.log = (*self.log, "deleted")


def asked_view(s: Asked):
    yield Button("ask", on_click=Asked.ask, key="ask")
    yield Button("sure", on_click=Asked.sure, key="sure")
    yield Text(",".join(s.log), key="log")


def asked_app() -> App[Any]:
    return App(Asked(), asked_view)


def prompt_enter(page: Any) -> dict[str, Any]:
    """Enter in the field of a prompt answers with the text; Esc and Cancel answer nothing; Enter confirms a confirm."""
    log = "document.querySelector('[data-key=log]').textContent"

    def opened(key: str) -> None:
        page.click(f"[data-key={key}]")
        page.until("document.querySelector('dialog[open]')")

    def closed() -> None:
        page.until("!document.querySelector('dialog')")

    opened("ask")
    press(page, "a", "b", "Return")
    page.until(f"{log} === 'name=ab'")
    closed()
    opened("ask")
    press(page, "c", "Escape")
    closed()
    opened("ask")
    page.click("dialog .ui-dialog-footer button")
    closed()
    opened("sure")
    press(page, "Return")
    page.until(f"{log} === 'name=ab,deleted'")
    closed()
    return {"log": page.js(log)}


class Board(State):
    shapes: tuple[Shape, ...] = (Shape("s1", "rect", 60, 60, 160, 80, text="Label"),)


def board_view(s: Board):
    yield Text(repr(s.shapes[0].text), key="label")
    for width in WIDTHS:
        with Column(css={"width": f"{width}px"}, key=f"w{width}"):
            yield Whiteboard(Board.shapes, height="20rem", key=f"wb{width}")


def board_app() -> App[Any]:
    return App(Board(), board_view)


BARS = """[...document.querySelectorAll('.ui-whiteboard')].map((board) => {
  const box = (el) => el.getBoundingClientRect();
  const outer = box(board);
  const bars = [...board.querySelectorAll('.ui-wb-bar')].map((bar) => [bar.className.split('-').at(-1), box(bar)]);
  const bad = bars.filter(([, r]) => r.left < outer.left || r.right > outer.right || r.top < outer.top
    || r.bottom > outer.bottom || r.height < 40).map(([name]) => name);
  bars.forEach(([name, r], i) => bars.slice(i + 1).forEach(([other, q]) => {
    if (r.left < q.right && q.left < r.right && r.top < q.bottom && q.top < r.bottom) bad.push(`${name} x ${other}`);
  }));
  return [bars.length, bad];
})"""


def board_keys(page: Any) -> dict[str, Any]:
    """Enter on a shape opens its text and changes nothing; the bars of a small board stay inside it and apart, and a
    press between them reaches the board."""
    page.until("document.querySelectorAll('.ui-whiteboard').length === 3")
    assert page.js(BARS) == [[4, []]] * len(WIDTHS)
    page.js("window.wb = document.querySelector('.ui-whiteboard'); wb.querySelector('[data-sid=s1]').focus(); true")
    press(page, "Return")
    assert page.js("[wb._ta.hidden, wb._ta.value]") == [False, "Label"]
    page.js("wb._ta.blur(); true")
    time.sleep(0.5)
    assert page.js("document.querySelector('[data-key=label]').textContent") == "'Label'"
    page.js("wb.querySelector('[data-sid=s1]').focus(); true")
    press(page, "Return", "X")
    page.js("wb._ta.blur(); true")
    page.until("document.querySelector('[data-key=label]').textContent === \"'X'\"")
    hit = """(() => { const r = wb.getBoundingClientRect();
      const el = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
      return el.closest('.ui-wb-svg') !== null; })()"""
    assert page.js(hit)
    return {}


class Grow(State):
    text: str = "one line"
    slow: str = ""
    seen: str = ""

    def more(self) -> None:
        self.text = "\n".join(f"line {n}" for n in range(12))

    def look(self) -> None:
        self.seen = self.slow

    def less(self) -> None:
        self.text = "one line"


def grow_view(s: Grow):
    yield Button("more", on_click=Grow.more, key="more")
    yield Button("less", on_click=Grow.less, key="less")
    yield TextArea(Grow.text, rows=2, auto_grow=True, key="ta")
    yield TextArea("", rows=2, key="fixed")
    yield Input(Grow.slow, debounce=3000, key="slow")
    yield Button("look", on_click=Grow.look, key="look")
    yield Text(s.seen, key="seen")


def grow_app() -> App[Any]:
    return App(Grow(), grow_view)


def text_area_grows(page: Any) -> dict[str, Any]:
    """A text the app sets makes the field as tall as a typed one does, and a short one brings it back."""
    size = "(() => { const t = document.querySelector('textarea'); return [t.clientHeight, t.scrollHeight]; })()"
    page.until("document.querySelector('textarea')")
    start = page.js(size)
    page.click("[data-key=more]")
    page.until("document.querySelector('textarea').value.includes('line 11')")
    tall = page.js(size)
    assert tall[0] == tall[1] > start[0] * 2, (start, tall, page.js("document.querySelector('textarea').style.height"))
    page.click("[data-key=less]")
    page.until("document.querySelector('textarea').value === 'one line'")
    assert page.js(size) == start
    page.js("window.fixed = document.querySelectorAll('textarea')[1]; fixed.style.height = '150px'; true")
    page.js("fixed.value = 'x'; fixed.dispatchEvent(new Event('input', {bubbles: true})); true")
    assert page.js("fixed.style.height") == "150px"  # dragged by the user
    return {"start": start, "tall": tall}


def debounce_click(page: Any) -> dict[str, Any]:
    """A click right after typing in a field with `debounce=` runs with the text."""
    page.until("document.querySelector('[data-key=look]')")
    page.type("input", "typed")
    page.click("[data-key=look]")
    page.until("document.querySelector('[data-key=seen]').textContent === 'typed'", timeout=2)
    return {}
