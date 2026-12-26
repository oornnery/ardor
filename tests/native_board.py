"""Native scenarios of a `Whiteboard` whose app changes the shapes while the user edits them."""

from __future__ import annotations

import time
from dataclasses import replace
from typing import Any

from ardor import App, Button, Shape, State, Text, Whiteboard
from ardor.components.whiteboard.whiteboard import _check_all, _merge


class Board(State):
    shapes: tuple[Shape, ...] = tuple(Shape(i, "rect", 20 + 140 * n, 60, 100, 60) for n, i in enumerate("abc"))

    def add(self) -> None:
        self.shapes = (*self.shapes, Shape(f"n{len(self.shapes)}", "rect", 40, 200, 60, 40))

    def slow(self) -> None:
        time.sleep(1)
        self.add()

    def drop(self) -> None:
        time.sleep(1)
        self.shapes = tuple(s for s in self.shapes if s.id != "c")


def said(shapes: tuple[Shape, ...]) -> str:
    return " ".join(f"{s.id}:{s.x:g}:{s.text}" for s in shapes)


def view(s: Board):
    yield Whiteboard(Board.shapes, height="24rem", key="wb")
    for name in ("add", "slow", "drop"):
        yield Button(name, on_click=getattr(Board, name), key=name)
    yield Text(said(s.shapes), key="py")


def raced_app() -> App[Any]:
    return App(Board(), view)


HELPERS = """window.wb = document.querySelector('.ui-whiteboard');
  window.press = (key) => document.querySelector(`[data-key=${key}]`).click();
  window.at = (id) => wb.querySelector(`[data-sid=${id}]`);
  window.key = (id, k, more = {}) => { at(id).focus();
    at(id).dispatchEvent(new KeyboardEvent('keydown', {key: k, bubbles: true, cancelable: true, ...more})); };
  window.write = (id, text) => { key(id, 'Enter'); wb._ta.value = text;
    wb._ta.dispatchEvent(new Event('input', {bubbles: true})); };
  window.shown = () => wb._shapes.map((s) => `${s.id}:${s.x}:${s.text}`).join(' ');
  window.py = () => document.querySelector('[data-key=py]').textContent; true"""


def settles(page: Any, text: str) -> None:
    """The page and Python show `text`, and still do after the pauses of both."""
    page.until(f"shown() === {text!r} && py() === {text!r}")
    time.sleep(0.5)
    assert page.js("[shown(), py()]") == [text, text]


def board_app_changes_while_editing(page: Any) -> dict[str, Any]:
    """What the user does stays and reaches Python, and so does what the app changed at that moment."""
    page.until("document.querySelector('.ui-whiteboard')")
    page.js(HELPERS)
    page.js("write('a', 'typed'); press('add'); true")  # a text is open
    page.until("py().includes('n3')")
    assert page.js("[wb._ta.hidden, wb._ta.value]") == [False, "typed"]
    page.js("wb._ta.blur(); true")
    settles(page, "a:20:typed b:160: c:300: n3:40:")

    page.js("""(() => { const r = at('b').getBoundingClientRect(); window.y = r.top + r.height / 2;
      window.x = r.left + r.width / 2; window.move = (type, dx, on = wb._svg) => on.dispatchEvent(new PointerEvent(type,
        {pointerId: 1, button: 0, buttons: 1, clientX: x + dx, clientY: y, bubbles: true}));
      move('pointerdown', 0, at('b').firstElementChild); move('pointermove', 20); move('pointermove', 50);
      press('add'); })(); true""")  # a gesture is on
    page.until("py().includes('n4')")
    assert page.js("wb._busy")
    page.js("move('pointerup', 50); true")
    page.until("!py().includes('b:160:')")
    settles(page, page.js("shown()"))
    moved = page.js("wb._shapes.find((s) => s.id === 'b').x")
    assert moved > 160
    assert page.js("wb._shapes.map((s) => s.id).join()") == "a,b,c,n3,n4"

    page.js("key('a', 'ArrowRight'); press('add'); true")  # not sent yet
    settles(page, f"a:21:typed b:{moved:g}: c:300: n3:40: n4:40: n5:40:")

    page.js("press('slow'); key('a', 'ArrowRight'); true")  # sent, and Python is still in the first handler
    time.sleep(0.5)
    page.js("key('a', 'ArrowLeft'); true")  # back to what Python holds, after a change it has yet to read
    settles(page, f"a:21:typed b:{moved:g}: c:300: n3:40: n4:40: n5:40: n6:40:")

    page.js("press('drop'); key('a', 'd', {ctrlKey: true}); true")  # a new shape, and one the app removes
    time.sleep(0.5)
    page.js("key('c', 'ArrowRight'); true")  # the user moves the one the app is removing
    page.until(r"!/\bc:/.test(py()) && !/\bc:/.test(shown())")  # not the end of a random id
    time.sleep(0.5)
    assert page.js("shown() === py()")
    ids = page.js("wb._shapes.map((s) => s.id)")
    assert ids[:6] == ["a", "b", "n3", "n4", "n5", "n6"], ids
    assert len(ids) == 7, ids
    return {}


class Linked(State):
    shapes: tuple[Shape, ...] = (
        Shape("a", "rect", 20, 20, 100, 60),
        Shape("b", "rect", 300, 20, 100, 60),
        Shape("l", "arrow", start="a", end="b"),  # as an app writes it: the page works the ends out
        Shape("half", "line", 0, 200, 50, 50, start="a"),
    )
    calls: int = 0

    def draw(self, shapes: tuple[Shape, ...]) -> None:
        self.calls += 1
        self.shapes = tuple(replace(s, id=f"srv{s.id}") if len(s.id) > 6 and s.id[:3] != "srv" else s for s in shapes)

    def free(self) -> None:
        links = {"l": {"end": "", "x": 400, "y": 10, "w": 50, "h": 50}, "half": {"w": 333, "h": 111}}
        self.shapes = tuple(replace(s, **links.get(s.id, {})) for s in self.shapes)

    def slow(self) -> None:
        time.sleep(1)


def linked_view(s: Linked):
    yield Whiteboard(s.shapes, on_change=Linked.draw, height="24rem", key="wb")
    yield Button("free", on_click=Linked.free, key="free")
    yield Button("slow", on_click=Linked.slow, key="slow")
    yield Text(said(s.shapes), key="py")
    yield Text(str(s.calls), key="calls")


def linked_app() -> App[Any]:
    return App(Linked(), linked_view)


def board_keeps_what_the_app_sets(page: Any) -> dict[str, Any]:
    """A connector the page moves to its shapes is no edit, and a new shape the app renames comes once."""
    page.until("document.querySelector('.ui-whiteboard')")
    page.js(HELPERS)
    page.js("""window.calls = () => document.querySelector('[data-key=calls]').textContent;
      window.link = (id) => wb._shapes.find((s) => s.id === id); press('free'); true""")
    page.until("link('l').end === ''")
    time.sleep(0.5)
    assert page.js("calls()") == "0"
    assert page.js("[link('half').x + link('half').w, link('half').y + link('half').h]") == [333, 311]
    page.js("key('b', 'ArrowRight'); true")
    page.until("calls() === '1' && py().includes('b:301')")
    assert page.js("link('half').x + link('half').w") == 333

    page.js("press('slow'); key('b', 'd', {ctrlKey: true}); true")
    time.sleep(0.4)  # sent, and Python is still in the first handler
    page.js("key('a', 'ArrowRight'); true")
    page.until("calls() === '3'")
    time.sleep(0.5)
    ids = page.js("wb._shapes.map((s) => s.id)")
    assert len(ids) == 5, ids
    assert ids[-1].startswith("srv"), ids
    assert page.js("shown() === py()")
    return {}


def board_send_fails(page: Any) -> dict[str, Any]:
    """A shape whose send fails, with an error or as the web does (told, and over), goes with the next change."""
    page.until("document.querySelector('.ui-whiteboard')")
    page.js(HELPERS)
    page.js("""window.event = UI.transport.event; window.fail = (how) => { UI.transport.event = (...a) => {
      UI.transport.event = event; return how(); }; }; true""")
    page.js("fail(() => Promise.resolve()); key('a', 'd', {ctrlKey: true}); true")
    time.sleep(0.5)
    assert page.js("py().split(' ').length") == 3
    page.js("key('b', 'ArrowRight'); true")
    page.until("py().split(' ').length === 4 && shown() === py()")
    page.js("""fail(() => new Promise((ok, no) => setTimeout(() => no(new Error('down')), 600)));
      key('a', 'd', {ctrlKey: true}); true""")
    time.sleep(0.4)
    page.js("key('b', 'ArrowRight'); true")  # queued behind the one that fails
    page.until("py().split(' ').length === 5 && shown() === py()")
    return {}


# `count` random cases of a board, the change of the user and the board of the app, both made from the same one
MERGES = """((count) => {
  let seed = 7;
  const upTo = (n) => { seed = (seed * 48271) % 2147483647; return seed % (n + 1); };
  const pick = (list) => list[upTo(list.length - 1)];
  const shape = (id) => ({ id, type: 'rect', x: 0, y: 0, w: 10, h: 10, points: [], text: '', color: 'default',
    fill: false, src: '', start: '', end: '', group: '', embed: '', locked: false, hidden: false });
  const edited = (list, side, times) => {
    const out = [...list];
    for (let n = 0; n < times; n++) {
      const [kind, at] = [out.length ? upTo(3) : 0, upTo(Math.max(out.length - 1, 0))];
      if (kind === 0) out.splice(upTo(out.length), 0, shape(`${side}${n}`));
      else if (kind === 1) out[at] = { ...out[at], [pick(['x', 'y'])]: 1 + upTo(90) };
      else if (kind === 2) out.splice(at, 1);
      else out.splice(upTo(out.length - 1), 0, ...out.splice(at, 1));
    }
    return out;
  };
  const byId = (list) => new Map(list.map((s) => [s.id, s]));
  return Array.from({length: count}, () => {
    const base = edited(['a', 'b', 'c', 'd', 'e'].map(shape), 'z', upTo(4));
    const app = edited(base, 'x', upTo(4));
    const one = edited(base, 'p', 1 + upTo(3));
    const last = edited(one, 'q', 1 + upTo(3));
    const first = UI.wb.delta(byId(base), one);
    const changes = [first, UI.wb.delta(byId(base), last, first ? [first] : [])].filter(Boolean);
    return { base, app, last, changes, shown: UI.wb.over(app, changes) };
  });
})(500)"""


def board_merge_agrees(page: Any) -> dict[str, Any]:
    """Two changes on their way, over a board of the app or not, give the same board on the page and in Python."""
    page.until("document.querySelector('.ui-whiteboard')")
    cases = page.js(MERGES)

    def read(shapes: Any) -> tuple[Shape, ...]:
        return _check_all(tuple(Shape(**s) for s in shapes))

    for case in cases:
        for start, end in (("base", "last"), ("app", "shown")):
            held = read(case[start])
            for change in case["changes"]:
                held = _check_all(_merge(held, change))
            assert held == read(case[end]), (start, case)
    return {"cases": len(cases)}
