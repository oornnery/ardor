"""Native scenario for `Terminal`: the xterm in the real window, the bridge and Python together (see native_driver)."""

from __future__ import annotations

import time
from typing import Any

from ardor import App, Button, State, Terminal, Text, terminal_write

FLOOD_BYTES = 5 * 1024 * 1024
FLOOD_CHUNK = 4096
FLOOD_LIMIT_S = 20
LINE0 = "document.querySelector('[data-key=t]')._x.term.buffer.active.getLine(0).translateToString(true)"
TERM = "document.querySelector('[data-key=t]')._x.term"


class Term(State):
    typed: str = ""
    size: str = "none"
    show: bool = True
    wide: bool = True

    def hello(self) -> None:
        terminal_write("t", b"\x1b[31mhello\x1b[0m \xc3\xa9\r\n")

    def flood(self) -> None:
        block = b"x" * (FLOOD_CHUNK - 2) + b"\r\n"
        for _ in range(FLOOD_BYTES // FLOOD_CHUNK):
            terminal_write("t", block)
        terminal_write("t", "END\r\n")

    def got(self, data: str) -> None:
        self.typed += data

    def resized(self, cols: int, rows: int) -> None:
        self.size = f"{cols}x{rows}"

    def toggle(self) -> None:
        self.show = not self.show


def term_view(s: Term):
    yield Button("hello", on_click=Term.hello, key="hello")
    yield Button("flood", on_click=Term.flood, key="flood")
    yield Button("toggle", on_click=Term.toggle, key="toggle")
    yield Text(s.typed, key="typed")
    yield Text(s.size, key="size")
    if s.show:
        yield Terminal("t", on_input=Term.got, on_resize=Term.resized, height="12rem", scrollback=100)


def terminal_app() -> App[Any]:
    return App(Term(), term_view)


KEYS_PROBE = """(() => {
  const seen = [];
  const on = (ev) => seen.push(ev.key + (ev.ctrlKey ? '+ctrl' : '') + (ev.shiftKey ? '+shift' : ''));
  document.addEventListener('keydown', on);
  const area = document.querySelector('[data-key=t] textarea');
  const press = (init) =>
    area.dispatchEvent(new KeyboardEvent('keydown', { bubbles: true, cancelable: true, ...init }));
  press({ key: 'k', keyCode: 75, ctrlKey: true });
  press({ key: 'P', keyCode: 80, ctrlKey: true, shiftKey: true });
  document.removeEventListener('keydown', on);
  return seen;
})()"""


# a terminal that leaves the page right after it opened and got its size, before the timer xterm.js set in `open`
LEAVE_EARLY = """(() => {
  window.__late = [];
  addEventListener('error', (e) => window.__late.push(e.message));
  const el = UI.build({ ...document.querySelector('[data-key=t]')._node, id: 'early', k: 'early' });
  document.body.append(el);
  UI.load('xterm').then(() => {
    el._x.term.resize(30, 6);
    el._spec.removed(el);
    el.remove();
    window.__left = true;
  });
  return 1;
})()"""


def terminal(page: Any) -> dict[str, Any]:
    """Output reaches xterm with colours and UTF-8; keys, a paste and a resize reach Python; the output comes back after
    the terminal is rebuilt; the shell's keys do not reach the app; Ctrl+F6 and Ctrl+Shift+F6 leave the terminal by
    keyboard; 5 MB in 4 KB writes does not take long."""
    page.until("!!document.querySelector('[data-key=t]')?._x")
    page.until("document.querySelector('[data-key=size]').textContent !== 'none'")  # the resize after mount
    page.click("[data-key=hello]")
    page.until(f"{LINE0} === 'hello é'")
    red = page.js(f"{TERM}.buffer.active.getLine(0).getCell(0).getFgColor()")
    assert red == 1, f"the first letter should be ANSI red (1), got {red}"
    fonts = page.js(f"{TERM}.options.fontFamily")
    assert "Geist Mono" in fonts.split(",")[0], f"the text keeps the theme's font: {fonts}"
    assert "Symbols Nerd Font Mono" in fonts, f"the icon fonts are named: {fonts}"
    area = "document.querySelector('[data-key=t] textarea')"
    for ch in "ls":  # keys: keypress carries the character, Enter is a keydown
        page.js(
            f"{area}.dispatchEvent(new KeyboardEvent('keypress', {{key: '{ch}', charCode: {ord(ch)}, bubbles: true}}))"
        )
    page.js(f"{area}.dispatchEvent(new KeyboardEvent('keydown', {{key: 'Enter', keyCode: 13, bubbles: true}}))")
    page.until("document.querySelector('[data-key=typed]').textContent === 'ls\\r'")
    page.js(  # the browser's paste event
        f"(() => {{ const dt = new DataTransfer(); dt.setData('text/plain', 'pasted'); "
        f"{area}.dispatchEvent(new ClipboardEvent('paste', {{clipboardData: dt, bubbles: true}})); }})()"
    )
    page.until("document.querySelector('[data-key=typed]').textContent === 'ls\\rpasted'")
    page.js("document.querySelector('[data-key=t]').style.width = '420px'")
    page.until(
        "document.querySelector('[data-key=size]').textContent !== '"
        + page.js("document.querySelector('[data-key=size]').textContent")
        + "'"
    )
    keys = page.js(KEYS_PROBE)
    assert keys == ["P+ctrl+shift"], f"only the Ctrl+Shift combo should reach the app, got {keys}"
    for combo, name in (("ctrlKey: true", "forward"), ("ctrlKey: true, shiftKey: true", "back")):
        page.js(f"{area}.focus()")
        page.js(
            f"{area}.dispatchEvent(new KeyboardEvent('keydown', {{key: 'F6', keyCode: 117, {combo}, bubbles: true}}))"
        )
        outside = page.js("!document.querySelector('[data-key=t]').contains(document.activeElement)")
        assert outside, f"Ctrl+F6 ({name}) should leave the terminal, the focus stayed inside"
    assert page.js(f"{area}.getAttribute('aria-description')") == "Ctrl+F6 leaves the terminal; Ctrl+Shift+F6 goes back"
    page.click("[data-key=toggle]")  # destroy the terminal ...
    page.until("!document.querySelector('[data-key=t]')")
    page.click("[data-key=toggle]")  # ... and rebuild it with the same key: the output is replayed
    page.until(f"!!document.querySelector('[data-key=t]')?._x && {LINE0} === 'hello é'")
    start = time.monotonic()
    page.click("[data-key=flood]")
    buf = f"{TERM}.buffer.active"
    rows = f"[...Array({buf}.length).keys()].map(i => {buf}.getLine(i).translateToString(true))"
    page.until(f"{rows}.includes('END')", timeout=FLOOD_LIMIT_S)
    flood_s = round(time.monotonic() - start, 2)
    page.js(LEAVE_EARLY)
    page.until("window.__left")
    time.sleep(0.5)
    assert page.js("window.__late") == [], "xterm.js ran on a terminal that was already disposed"
    return {"size": page.js("document.querySelector('[data-key=size]').textContent"), "flood_s": flood_s}
