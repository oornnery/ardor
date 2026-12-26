"""Native scenarios of a `Whiteboard` whose app changes the shapes while the user edits them."""

from __future__ import annotations

import time
from dataclasses import replace
from typing import Any

from ardor import App, BoardView, Button, Shape, State, Text, Whiteboard, whiteboard_goto
from ardor.components.whiteboard.whiteboard import _check_all, _merge

THREE = tuple(Shape(i, "rect", 20 + 140 * n, 60, 100, 60) for n, i in enumerate("abc"))


class Board(State):
    shapes: tuple[Shape, ...] = THREE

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


class Told(State):
    shapes: tuple[Shape, ...] = (*THREE, Shape("far", "rect", 5000, 4000, 2000, 100))
    log: tuple[str, ...] = ()
    shown: bool = True

    def change(self, shapes: tuple[Shape, ...]) -> None:
        self.shapes = shapes
        self.log = (*self.log, f"change {len(shapes)}")

    def select(self, ids: tuple[str, ...]) -> None:
        self.log = (*self.log, f"select {','.join(ids)}")

    def view(self, view: BoardView) -> None:
        self.log = (*self.log, f"view {view.x:.0f} {view.y:.0f} {view.zoom:g}")

    def edit(self, editing: bool) -> None:
        self.log = (*self.log, f"edit {editing}")

    def go(self) -> None:
        whiteboard_goto("wb", "far")

    def drop(self) -> None:
        self.shapes = tuple(s for s in self.shapes if s.id != "far")

    def leave(self) -> None:
        self.shown = False


def told_view(s: Told):
    if s.shown:
        yield Whiteboard(
            s.shapes,
            on_change=Told.change,
            on_select=Told.select,
            on_view=Told.view,
            on_edit=Told.edit,
            view=BoardView(-10, -20, 0.5),
            height="24rem",
            key="wb",
        )
    yield Button("go", on_click=Told.go, key="go")
    yield Button("drop", on_click=Told.drop, key="drop")
    yield Button("leave", on_click=Told.leave, key="leave")
    yield Text(" | ".join(s.log), key="py")


def told_app() -> App[Any]:
    return App(Told(), told_view)


def board_tells(page: Any) -> dict[str, Any]:
    """The selection, the view and an open edit reach Python once each, after the change that goes with them."""
    page.until("document.querySelector('.ui-whiteboard')")
    page.js(HELPERS)
    seen = 0

    def said_next(*lines: str) -> None:
        nonlocal seen
        seen += len(lines)
        page.until(f"py() !== '' && py().split(' | ').length >= {seen}")
        time.sleep(0.6)  # longer than every pause of the page: nothing else comes
        assert page.js(f"py().split(' | ').slice({seen - len(lines)})") == list(lines)

    assert page.js("[wb._view.x, wb._view.y, wb._view.z, py()]") == [5, 10, 0.5, ""]
    page.js("""window.move = (type, on, dx = 0) => { const r = at('b').getBoundingClientRect();
      window.from ??= [r.left + r.width / 2, r.top + r.height / 2];
      on.dispatchEvent(new PointerEvent(type, {pointerId: 1, button: 0, buttons: 1, clientX: from[0] + dx,
        clientY: from[1], bubbles: true})); };
      move('pointerdown', at('b').firstElementChild); true""")
    said_next("edit True")
    page.js("move('pointermove', wb._svg, 20); move('pointermove', wb._svg, 50); move('pointerup', wb._svg, 50); true")
    said_next("change 4", "edit False", "select b")
    page.js("at('b').focus(); key('b', 'a', {ctrlKey: true}); true")
    said_next("select a,b,c,far")
    page.js("key('a', 'Escape'); true")
    said_next("select ")
    page.js("write('c', 'hi'); true")
    said_next("edit True")
    page.js("wb._ta.blur(); true")
    said_next("change 4", "edit False", "select c")
    page.js("press('go'); true")
    page.until("wb._sel.has('far') && wb._sel.size === 1")
    middle = page.js("""(() => { const [r, w] = [at('far'), wb._svg].map((e) => e.getBoundingClientRect());
      return [r.left + r.width / 2 - w.left - w.width / 2, r.top + r.height / 2 - w.top - w.height / 2,
        r.width / w.width];
      })()""")
    assert abs(middle[0]) < 2, middle
    assert abs(middle[1]) < 2, middle
    assert middle[2] < 1, middle
    view = page.js("[-wb._view.x / wb._view.z, -wb._view.y / wb._view.z, wb._view.z]")
    page.until("py().includes('view ')")
    time.sleep(0.6)
    lines = page.js(f"py().split(' | ').slice({seen})")
    assert lines == ["select far", f"view {view[0]:.0f} {view[1]:.0f} {view[2]:g}"], lines
    seen += 2
    page.js("press('drop'); true")  # the app removes what is selected
    said_next("select ")

    page.js("wb.style.display = 'none'; UI.wb.goto(wb, 'b'); true")  # as in a document tab that is not in front
    said_next("select b")
    page.js("wb.style.display = ''; true")
    page.until("""(() => { const [r, w] = [at('b'), wb._svg].map((e) => e.getBoundingClientRect());
      return Math.abs(r.left + r.width / 2 - w.left - w.width / 2) < 2; })()""")
    assert page.js("wb._view.z") == view[2]
    page.until("py().split(' | ').at(-1).startsWith('view')")
    seen += 1

    page.js("key('b', 'Escape'); true")
    said_next("select ")
    page.js("""wb._svg.dispatchEvent(new WheelEvent('wheel', {deltaY: 8, bubbles: true, cancelable: true}));
      delete window.from; move('pointerdown', at('b').firstElementChild); true""")
    time.sleep(0.08)
    page.js("move('pointerup', wb._svg); true")  # a click right after a pan: each event waits for the view
    page.until(f"py().split(' | ').length >= {seen + 4}")
    lines = page.js(f"py().split(' | ').slice({seen})")
    assert [line for line in lines if not line.startswith("view")] == ["edit True", "edit False", "select b"], lines
    assert len(lines) == 4, lines
    seen += 4
    page.js("""wb.dispatchEvent(new WheelEvent('wheel', {deltaY: 40, bubbles: true, cancelable: true}));
      wb._svg.dispatchEvent(new WheelEvent('wheel', {deltaY: 40, bubbles: true, cancelable: true}));
      press('leave'); true""")  # the pan of just before is told first
    page.until("!document.querySelector('.ui-whiteboard')")
    last = page.js(f"py().split(' | ').slice({seen})")
    assert len(last) == 1, last
    assert last[0].startswith("view"), last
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
