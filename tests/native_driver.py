"""Runs an example in the real native window, clicks through JS and checks the screen. One scenario per process.

    uv run python tests/native_driver.py todo        # prints {"ok": true, ...} as JSON
    uv run python tests/native_driver.py bench-counter

Used by tests/test_native.py (`uv run pytest -m native`). Each step waits for the round trip to Python.
"""

from __future__ import annotations

import gc
import importlib.util
import json
import os
import statistics
import struct
import sys
import tempfile
import time
import traceback
import tracemalloc
from collections.abc import Callable
from pathlib import Path
from typing import Any

from native_board import (
    board_app_changes_while_editing,
    board_keeps_what_the_app_sets,
    board_merge_agrees,
    board_send_fails,
    board_tells,
    linked_app,
    raced_app,
    told_app,
)
from native_close import ask_app, close_app, close_asks, close_hides, close_quit
from native_code_editor import code_editor, code_editor_app, code_toml, code_toml_app
from native_code_options import code_options, code_options_app
from native_desktop import desktop, desktop_app
from native_export import export, export_app
from native_keys import asked_app, board_app, board_keys, debounce_click, grow_app, prompt_enter, text_area_grows
from native_l10n import l10n, l10n_app
from native_looks import look_app, look_blocks, look_page, notes_app, path_row
from native_md_live import md_live, md_live_app
from native_page import chat_app, chat_stream, push, push_app
from native_pdf_view import pdf_view, pdf_view_app
from native_popover import drift_app, popover_follow
from native_shell import bottom_nav, phone_app, shell_app, shell_narrow
from native_showcase import frame, shell, stepper, table_click
from native_terminal import terminal, terminal_app

from ardor import Alert, App, Button, Column, Dialog, Field, FileDrop, Input, Popover, State, Text
from ardor.transport.native import NativeTransport, run_native

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
POLL_S = 0.02
BENCH_CLICKS = 150
KEYS = 30
MAX_PY_GROWTH_KB = 256  # measured: ~100 KB over 2000 events; the pywebview evaluate_js leak gave 400 to 750 KB
MEM_CHUNK = 500  # clicks between one memory reading and the next


class Page:
    def __init__(self, transport: NativeTransport) -> None:
        assert transport.win is not None
        self.win = transport.win
        self.transport = transport

    def js(self, code: str) -> Any:
        try:
            return self.win.evaluate_js(code)
        finally:  # pywebview 6.2 evaluate_js never deletes the `_callbacks` item: without this the reading is inflated
            for key in [k for k, v in self.win._callbacks.items() if v is None]:
                del self.win._callbacks[key]

    def until(self, condition: str, timeout: float = 5.0) -> Any:
        deadline = time.monotonic() + timeout
        last_error = ""
        while time.monotonic() < deadline:
            try:
                value = self.js(condition)
            except Exception as exc:  # the element does not exist yet: keep waiting
                value, last_error = None, str(exc)[:200]
            if value:
                return value
            time.sleep(POLL_S)
        raise AssertionError(f"did not happen within {timeout:.0f} s: {condition} {last_error}".strip())

    def click(self, selector: str) -> None:
        self.js(f"document.querySelector({json.dumps(selector)}).click()")

    def click_text(self, selector: str, text: str) -> None:
        self.js(
            f"[...document.querySelectorAll({json.dumps(selector)})]"
            f".find(e => e.textContent.trim() === {json.dumps(text)}).click()"
        )

    def type(self, selector: str, text: str, index: int = 0) -> None:
        self.js(
            f"(() => {{ const el = document.querySelectorAll({json.dumps(selector)})[{index}]; el.focus();"
            f" el.value = {json.dumps(text)}; el.dispatchEvent(new Event('input', {{bubbles: true}})); }})()"
        )

    def key(self, selector: str, key: str) -> None:
        self.js(
            f"document.querySelector({json.dumps(selector)})"
            f".dispatchEvent(new KeyboardEvent('keydown', {{key: {json.dumps(key)}, bubbles: true}}))"
        )

    def texts(self, selector: str) -> list[str]:
        return self.js(f"[...document.querySelectorAll({json.dumps(selector)})].map(e => e.textContent.trim())")

    def bench(self, click_js: str, clicks: int = BENCH_CLICKS) -> dict[str, float]:
        """Time from the click until the DOM changes (trip to Python, diff, patch applied), in ms."""
        self.js(f"""
            window.__bench = {{times: [], done: false}};
            (async () => {{
              const root = document.getElementById('root');
              for (let i = 0; i < {clicks}; i++) {{
                const changed = new Promise(ok => {{
                  const mo = new MutationObserver(() => {{ mo.disconnect(); ok(); }});
                  mo.observe(root, {{subtree: true, childList: true, characterData: true, attributes: true}});
                }});
                const t0 = performance.now();
                ({click_js})(i);
                // a click that changes nothing must not stall the measurement: give up after 2 s (the p95 shows it)
                await Promise.race([changed, new Promise(r => setTimeout(r, 2000))]);
                window.__bench.times.push(performance.now() - t0);
                await new Promise(r => setTimeout(r, 5));
              }}
              window.__bench.done = true;
            }})();
            true
        """)
        self.until("window.__bench && window.__bench.done", timeout=60)
        times = sorted(self.js("window.__bench.times"))
        return {
            "p50_ms": round(statistics.median(times), 1),
            "p95_ms": round(times[int(len(times) * 0.95) - 1], 1),
            "max_ms": round(times[-1], 1),
            "clicks": len(times),
        }


# ---------------------------------------------------------------- apps for the measurements only


class Typing(State):
    text: Field = Field()


def typing_view(s: Typing):
    yield Input(s.text, key="entry")
    yield Text(s.text.value, key="echo")


class Rotor(State):
    items: tuple[str, ...] = tuple(f"item {i}" for i in range(20))
    turns: int = 0

    def rotate(self) -> None:
        self.turns += 1
        self.items = (*self.items[1:], f"item {self.turns + 19}")


def rotor_view(s: Rotor):
    yield Button("rotate", on_click=Rotor.rotate, key="rotate")
    yield Column(*(Text(t) for t in s.items))


class Dropzone(State):
    got: tuple[str, ...] = ()

    def picked(self, paths: tuple[str, ...]) -> None:
        self.got = tuple(paths)


def dropzone_view(s: Dropzone):
    yield FileDrop(on_pick=Dropzone.picked, types=("Images (*.png)",), key="zone")
    yield Text(", ".join(s.got), key="echo")


class Motion(State):
    dialog: bool = False
    popover: bool = False
    alert: bool = True
    gone: bool = True

    def toggle_dialog(self) -> None:
        self.dialog = not self.dialog

    def toggle_alert(self) -> None:
        self.alert = not self.alert

    def drop_gone(self) -> None:
        self.gone = False


def motion_view(s: Motion):
    yield Button("open", on_click=Motion.toggle_dialog, key="open-dialog")
    yield Button("toggle alert", on_click=Motion.toggle_alert, key="toggle-alert")
    yield Button("remove", on_click=Motion.drop_gone, key="drop-gone")
    yield Dialog(Text("Inside"), open=Motion.dialog, title="Test", key="dlg")
    yield Popover(Text("Panel"), trigger_text="More", open=Motion.popover, key="pop")
    if s.alert:
        yield Alert("Notice", "fades out", key="alert")
    if s.gone:
        yield Dialog(Text("Removable"), open=True, title="Removable", key="gone")


def windows_app() -> App[Any]:
    module = _import_example("windows")
    return App(module.Board(), module.view, windows=module.WINDOWS, title="Windows", frameless=True)


def showcase_app() -> App[Any]:
    return importlib.import_module("ardor.showcase.app").build_app()


LOCAL_APPS: dict[str, Callable[[], App[Any]]] = {
    "close": close_app,
    "close-ask": ask_app,
    "showcase": showcase_app,
    "typing": lambda: App(Typing(), typing_view),
    "rotor": lambda: App(Rotor(), rotor_view),
    "dropzone": lambda: App(Dropzone(), dropzone_view),
    "windows": windows_app,
    "motion": lambda: App(Motion(), motion_view),
    "terminal": terminal_app,
    "code-editor": code_editor_app,
    "code-toml": code_toml_app,
    "code-options": code_options_app,
    "pdf-view": pdf_view_app,
    "md-live": md_live_app,
    "push": push_app,
    "l10n": l10n_app,
    "chat-stream": chat_app,
    "desktop": desktop_app,
    "shell": shell_app,
    "phone": phone_app,
    "export": export_app,
    "popover-follow": drift_app,
    "look": look_app,
    "look-notes": notes_app,
    "asked": asked_app,
    "board": board_app,
    "raced-board": raced_app,
    "linked-board": linked_app,
    "told-board": told_app,
    "grow": grow_app,
}


def rss_mb() -> float:
    """Resident memory of this process (the app Python; Chromium is another process), in MB."""
    with open("/proc/self/status", encoding="utf-8") as status:
        kb = next(int(line.split()[1]) for line in status if line.startswith("VmRSS:"))
    return round(kb / 1024, 1)


# ---------------------------------------------------------------- scenarios


def todo(page: Page) -> dict[str, Any]:
    page.until("document.querySelector('input')")
    page.type("input", "Pay the power bill")
    page.key("input", "Enter")
    page.until("[...document.querySelectorAll('.ui-checkbox-label')].some(e => e.textContent === 'Pay the power bill')")
    assert page.js("document.querySelector('input').value") == "", "the field should clear"
    page.click(".ui-checkbox")  # mark the first task as done
    page.until("document.querySelector('.ui-checkbox').checked")
    page.click_text(".ui-button", "Clear completed")
    page.until("document.querySelector('dialog[open]')")
    page.click_text("dialog[open] button", "Delete")
    page.until("[...document.querySelectorAll('.ui-toast')].some(t => t.textContent.includes('deleted'))")
    return {"tasks": page.texts(".ui-checkbox-label")}


def debounce(page: Page) -> dict[str, Any]:
    """With debounce, three keys become one send; Enter sends the pending one right away."""
    page.until("document.querySelector('input')")
    page.js(
        "(() => { const w = document.querySelector('input').closest('.ui-field'); w._node.p.debounce = 300;"
        " window.sent = []; const emit = UI.emit;"
        " UI.emit = (...a) => { sent.push(a.slice(1)); return emit(...a); }; })()"
    )
    for text in ("a", "ab", "abc"):
        page.type("input", text)
    assert page.js("sent.length") == 0, "the send should wait"
    page.until("sent.length === 1", timeout=2)
    assert page.js("sent[0][1]") == "abc"
    page.type("input", "abcd")
    page.key("input", "Enter")
    sent = page.js("sent.slice(1).map(s => s[0])")
    assert sent == ["change", "submit"], "Enter sends the pending one before the submit"
    return {}


def dashboard(page: Page) -> dict[str, Any]:
    page.until("document.querySelectorAll('.ui-card').length >= 7")
    page.click('button[title="New server"]')
    page.until("document.querySelector('dialog[open] input')")
    page.type("dialog[open] input", "backup", 0)
    page.type("dialog[open] input", "10.0.0.99", 1)
    page.click_text("dialog[open] .ui-button", "Add")
    page.until("!document.querySelector('dialog[open]')")
    page.until("[...document.querySelectorAll('.ui-card-title')].some(e => e.textContent === 'backup')")
    page.click_text("[role=tab]", "Table")
    page.until("document.querySelectorAll('.ui-table-body [role=row]').length === 5")
    page.js("[...document.querySelectorAll('.ui-table-sort')].find(b => b.textContent.startsWith('Name')).click()")
    page.until("document.querySelector('.ui-table-body [role=row]').textContent.startsWith('api')")
    # one step: the sorted rows may still be on their way when the first row already reads `api`
    page.until(
        "((r) => r?.textContent.startsWith('backup') && (r.click(), true))"
        "(document.querySelectorAll('.ui-table-body [role=row]')[1])"
    )
    page.until("[...document.querySelectorAll('.ui-text')].some(e => e.textContent === 'Selected: backup')")
    return {"rows": page.texts(".ui-table-body [role=row]")}


def gallery_layout(page: Page) -> dict[str, Any]:
    page.until("document.querySelector('[role=tab]')")
    page.click_text("[role=tab]", "Layout")
    page.until(
        "[...document.querySelectorAll('[role=tab]')].find(t => t.textContent === 'Layout')"
        ".getAttribute('aria-selected') === 'true'"
    )
    page.until("document.querySelector('[role=separator][aria-valuenow]')")
    before = page.js("document.querySelector('[role=separator][aria-valuenow]').getAttribute('aria-valuenow')")
    page.key("[role=separator][aria-valuenow]", "ArrowRight")
    page.until(
        f"document.querySelector('[role=separator][aria-valuenow]').getAttribute('aria-valuenow') !== '{before}'"
    )
    for _ in range(2):  # open, close with Esc and open again: the bound field went back to False in Python
        page.click('button[title="Dialog"]')
        page.until("document.querySelector('dialog.ui-modal[open]')")
        page.js("document.querySelector('dialog.ui-modal[open]').close()")
        page.until("!document.querySelector('dialog.ui-modal[open]')")
        time.sleep(0.2)
    return {"ratio_before": before}


def gallery_inputs(page: Page) -> dict[str, Any]:
    page.until("document.querySelector('[aria-haspopup=listbox]')")
    first = page.js("document.querySelector('[aria-haspopup=listbox]').textContent")
    page.key("[aria-haspopup=listbox]", "ArrowDown")
    page.until("document.querySelector('[aria-haspopup=listbox]').getAttribute('aria-expanded') === 'true'")
    page.key("[aria-haspopup=listbox]", "ArrowDown")
    page.key("[aria-haspopup=listbox]", "Enter")
    page.until(f"document.querySelector('[aria-haspopup=listbox]').textContent !== {json.dumps(first)}")
    page.click_text("[role=tab]", "Data")  # the table lives in the second tab
    page.until("document.querySelector('.ui-table')")
    page.js(
        "document.querySelector('.ui-table').scrollIntoView();"
        " document.querySelector('.ui-table-body').scrollTop = 40 * 30000"
    )
    page.until("[...document.querySelectorAll('.ui-table-body [role=row]')].some(r => r.textContent.includes('30001'))")
    page.js(
        "[...document.querySelectorAll('.ui-table-body [role=row]')].find(r => r.textContent.includes('30001')).click()"
    )
    page.until("[...document.querySelectorAll('.ui-text')].some(e => e.textContent.includes('Server 30001'))")
    return {"select_before": first}


def bench_counter(page: Page) -> dict[str, Any]:
    page.until("document.querySelector('button[title=Increase]')")
    result = page.bench("() => document.querySelector('button[title=Increase]').click()")
    nodes = page.js("document.querySelectorAll('[data-id]').length")
    return {**result, "dom_nodes": nodes}


def bench_dashboard(page: Page) -> dict[str, Any]:
    page.until("document.querySelectorAll('.ui-card').length >= 7")
    # switch tabs: each click remounts the card grid or the whole table
    tab = (
        "i => [...document.querySelectorAll('[role=tab]')]"
        ".find(t => t.textContent === (i % 2 ? 'Cards' : 'Table')).click()"
    )
    result = page.bench(tab)
    nodes = page.js("document.querySelectorAll('[data-id]').length")
    return {**result, "dom_nodes": nodes}


def _type_burst(page: Page, text: str, gap_ms: int) -> dict[str, Any]:
    """Types `text` key by key (one `input` per key, `gap_ms` apart) and waits for Python to send everything back."""
    page.js(f"""
        window.__typing = {{done: false, stale: 0, writes: 0, stale_values: []}};
        (async () => {{
          const el = document.querySelector('input');
          const native = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value');
          let typed = '';
          delete el.value;  // remove the spy from the previous round
          Object.defineProperty(el, 'value', {{
            configurable: true,
            get() {{ return native.get.call(this); }},
            set(v) {{  // only the renderer comes through here: writing anything but the typed text is a jump
              window.__typing.writes++;
              if (v !== typed) {{ window.__typing.stale++; window.__typing.stale_values.push([v, typed]); }}
              native.set.call(this, v);
            }},
          }});
          el.focus();
          for (const ch of {json.dumps(text)}) {{
            typed += ch;
            native.set.call(el, typed);  // o navegador deixa o cursor no fim ao digitar
            el.dispatchEvent(new Event('input', {{bubbles: true}}));
            await new Promise(r => setTimeout(r, {gap_ms}));
          }}
          window.__typing.final = typed;
          window.__typing.done = true;
        }})();
        true
    """)
    page.until("window.__typing.done", timeout=30)
    page.until(f"document.querySelector('[data-key=echo]').textContent === {json.dumps(text)}", timeout=10)
    time.sleep(0.3)  # leftover late patches that could still rewrite the field
    seen = page.js(
        "(() => { const el = document.querySelector('input');"
        " return {value: el.value, start: el.selectionStart, end: el.selectionEnd, ...window.__typing}; })()"
    )
    assert seen["value"] == text, f"the field ended as {seen['value']!r}, typed {text!r}"
    assert seen["start"] == seen["end"] == len(text), f"cursor at {seen['start']}-{seen['end']}, should be at the end"
    assert seen["stale"] == 0, f"{seen['stale']} stale writes to the field (value, typed): {seen['stale_values'][:3]}"
    return {"gap_ms": gap_ms, "keys": len(text), "stale_writes": seen["stale"], "renderer_writes": seen["writes"]}


def typing(page: Page) -> dict[str, Any]:
    page.until("document.querySelector('input')")
    text = "".join(chr(ord("a") + i % 26) for i in range(KEYS))
    runs = []
    for gap in (0, 5, 20):  # burst, very fast typing, fast typing
        runs.append(_type_burst(page, text, gap))
        page.js(
            "(() => { const el = document.querySelector('input'); el.value = '';"
            " el.dispatchEvent(new Event('input', {bubbles: true})); })()"
        )
        page.until("document.querySelector('[data-key=echo]').textContent === ''")
    return {"runs": runs}


def _mark(page: Page, events: int) -> dict[str, Any]:
    gc.collect()
    heap = page.js("performance.memory ? performance.memory.usedJSHeapSize : 0") or 0
    return {
        "events": events,
        "py_traced_kb": round(tracemalloc.get_traced_memory()[0] / 1024),
        "py_rss_mb": rss_mb(),
        "js_heap_kb": round(heap / 1024),
        "dom_nodes": page.js("document.getElementsByTagName('*').length"),
    }


def filedrop(page: Page) -> dict[str, Any]:
    """Drags and drops a file (synthetic DOM event) on the area. Qt, on receiving the system drag, records
    (name, path) in `_dnd_state['paths']`; here the test does that step, and the rest (the document `drop`, the target,
    `pywebviewFullPath`, the session, `on_pick`) is the real path. It does not cover the system drag into Chromium."""
    import tempfile

    from webview.dom import _dnd_state

    page.until("document.querySelector('.ui-file-drop')")
    page.until(
        "window.pywebview && window.pywebview._eventHandlers && Object.keys(window.pywebview._eventHandlers).length"
    )
    with tempfile.TemporaryDirectory() as tmp:
        good, other = Path(tmp) / "photo.png", Path(tmp) / "note.txt"
        good.write_bytes(b"\x89PNG")
        other.write_text("x")
        delivered = _dnd_state["paths"]
        assert isinstance(delivered, list)
        for path in (other, good):
            delivered.append((path.name, str(path)))
        page.js(
            f"""(() => {{
              const dt = new DataTransfer();
              for (const name of [{json.dumps(other.name)}, {json.dumps(good.name)}])
                dt.items.add(new File(['x'], name));
              const zone = document.querySelector('.ui-file-drop');
              const init = {{dataTransfer: dt, bubbles: true, cancelable: true}};
              const fire = (type) => zone.dispatchEvent(new DragEvent(type, init));
              fire('dragenter'); fire('dragover');
              window.__dropOver = zone.hasAttribute('data-over');
              window.__dropTitle = zone.textContent;
              fire('drop');
            }})()"""
        )
        assert page.js("window.__dropOver"), "the area should be highlighted during the drag"
        assert "Drop to upload" in page.js("window.__dropTitle")
        # the .txt does not match "Images (*.png)": only the photo reaches on_pick
        page.until(f"document.querySelector('[data-key=echo]').textContent === {json.dumps(str(good))}")
        assert not page.js("document.querySelector('.ui-file-drop').hasAttribute('data-over')")
    return {"delivered": 1}


def _memory(page: Page, click_js: str, total: int) -> dict[str, Any]:
    """`total` events in batches; after each batch records Python memory, JS memory and DOM nodes."""
    page.bench(click_js, clicks=MEM_CHUNK)  # warm-up: caches, lazy imports and the heap settle
    marks = [_mark(page, 0)]
    for done in range(MEM_CHUNK, total + 1, MEM_CHUNK):
        page.bench(click_js, clicks=MEM_CHUNK)
        marks.append(_mark(page, done))
    first, last = marks[0], marks[-1]
    grew = {k: last[k] - first[k] for k in ("py_traced_kb", "py_rss_mb", "js_heap_kb", "dom_nodes")}
    assert grew["dom_nodes"] == 0, f"the DOM grew {grew['dom_nodes']} nodes in {total} events"
    assert grew["py_traced_kb"] < MAX_PY_GROWTH_KB, f"Python grew {grew['py_traced_kb']} KB in {total} events"
    return {"events": total, "growth": grew, "marks": marks}


def mem_counter(page: Page) -> dict[str, Any]:
    page.until("document.querySelector('button[title=Increase]')")
    return _memory(page, "() => document.querySelector('button[title=Increase]').click()", 2000)


def mem_list(page: Page) -> dict[str, Any]:
    page.until("document.querySelector('[data-key=rotate]')")
    return _memory(page, "() => document.querySelector('[data-key=rotate]').click()", 3000)


def _other_window(page: Page) -> Page:
    """The window that is not the `page` one (the inspector), already mounted."""
    import webview

    page.until("document.querySelectorAll('.ui-titlebar').length")
    deadline = time.monotonic() + 5
    while len(webview.windows) < 2 and time.monotonic() < deadline:
        time.sleep(POLL_S)
    other = Page.__new__(Page)
    other.win = next(w for w in webview.windows if w is not page.win)
    other.until("document.querySelectorAll('[data-id]').length > 1", timeout=15)
    return other


ERROR_HOOK = """(() => { window.__errs = []; const log = console.error;
  console.error = (...a) => { window.__errs.push(a.map(String).join(' ').slice(0, 300)); log(...a); };
  addEventListener('error', (e) => window.__errs.push('onerror: ' + e.message)); return 1; })()"""
PAGE_PROBE = """(() => { const main = document.querySelector('.ui-page');
  document.querySelector('dialog[open]')?.close();
  const out = {head: main.innerText.slice(0, 60), len: main.innerText.length, top: main.scrollTop,
    errs: window.__errs.splice(0)};
  main.scrollTop = main.scrollHeight; return out; })()"""
MIN_PAGE_TEXT = 80  # characters: a real page has a title, a description and a demo


def showcase_pages(page: Page) -> dict[str, Any]:
    """Clicks each sidebar item in order: every page draws, with no JS error, and starts at the top
    (each step leaves the previous one scrolled to the end)."""
    page.js(ERROR_HOOK)
    count = page.js("document.querySelectorAll('.ui-nav-item').length")
    bad = []
    head = ""
    for index in range(count):
        label = page.js(
            f"(() => {{ const el = document.querySelectorAll('.ui-nav-item')[{index}]; el.click();"
            " return el.textContent.trim(); })()"
        )
        time.sleep(0.15)
        seen = page.js(PAGE_PROBE)
        moved = seen["head"] != head  # an item that opens a dialog does not change the page
        head = seen["head"]
        if seen["errs"] or seen["len"] < MIN_PAGE_TEXT or (moved and seen["top"] != 0):
            bad.append({"page": label, **seen})
    assert not bad, f"{len(bad)} of {count} pages with a problem: {bad[:3]}"
    return {"pages": count}


PLAN_PROBE = """(() => {
  const shape = (id, more = {}) => ({ id, type: 'rect', x: 0, y: 0, w: 10, h: 10, points: [], text: '',
    color: 'default', fill: false, src: '', start: '', end: '', group: '', embed: '', locked: false,
    hidden: false, ...more });
  const pic = 'data:image/png;base64,' + 'A'.repeat(600000);
  const [a, p] = [shape('a'), shape('p', { type: 'image', src: pic })];
  const base = new Map([[a.id, a], [p.id, p]]);
  const moved = UI.wb.plan(base, [shape('a', { x: 5 }), { ...p }], { body: 1000000 });
  const two = [shape('a'), p, shape('q', { type: 'image', src: pic }), shape('r', { type: 'image', src: pic })];
  const added = UI.wb.plan(base, two, { body: 1000000 });
  return { moved, added: added.map((m) => [m.order, m.shapes.map((s) => s.id)]),
    sizes: added.map((m) => JSON.stringify(m).length), same: UI.wb.plan(base, [a, p], { body: 1000000 }) };
})()"""


def whiteboard(page: Page) -> dict[str, Any]:
    """The whiteboard page tells Python only what changed (a move is a few bytes next to a 600 KB image; a change
    too big for one request splits in valid boards), and the PNG the page draws is saved through Python."""
    page.click_text(".ui-nav-item", "Whiteboard")
    page.until("document.querySelector('[data-key=wb-export]')")
    seen = page.js(PLAN_PROBE)
    assert seen["moved"] == [{"order": None, "shapes": [{"id": "a", "x": 5}], "gone": [], "again": []}], seen["moved"]
    assert seen["same"] == [], "a board equal to what Python holds sends nothing"
    assert seen["added"] == [[["a", "p", "q"], ["q"]], [["a", "p", "q", "r"], ["r"]]], seen["added"]
    assert max(seen["sizes"]) < 1_000_000, seen["sizes"]
    target = Path(tempfile.mkdtemp()) / "board.png"
    NativeTransport.file_dialog = lambda self, kind, options: str(target)  # the user picks `target`
    page.click_text("button", "PNG")
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline and not (target.exists() and target.stat().st_size):
        time.sleep(POLL_S)
    data = target.read_bytes()
    assert data.startswith(b"\x89PNG\r\n\x1a\n"), data[:8]
    return {"png": struct.unpack(">II", data[16:24])}


def chart_export(page: Page) -> dict[str, Any]:
    """The chart page picks a bar (the handler runs with the mark Python holds) and saves the chart as a PNG, drawn by
    the page from the resolved SVG, and as an SVG, written by Python."""
    page.click_text(".ui-nav-item", "BarChart")
    page.until("document.querySelector('[data-key=regions]')")
    page.js(
        "document.querySelectorAll('.ui-chart [data-pick]')[5].dispatchEvent(new MouseEvent('click', {bubbles: true}))"
    )
    page.until("[...document.querySelectorAll('.ui-text')].some((e) => e.textContent === 'Picked East, Actual: 295')")
    saved: dict[str, bytes] = {}
    for label, name in (("Save PNG", "regions.png"), ("Save SVG", "regions.svg")):
        target = Path(tempfile.mkdtemp()) / name
        NativeTransport.file_dialog = lambda self, kind, options, target=target: str(target)  # the user picks `target`
        page.click_text("button", label)
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline and not (target.exists() and target.stat().st_size):
            time.sleep(POLL_S)
        saved[name] = target.read_bytes()
    assert saved["regions.png"].startswith(b"\x89PNG\r\n\x1a\n"), saved["regions.png"][:8]
    assert saved["regions.svg"].startswith(b"<svg width="), saved["regions.svg"][:20]
    return {"png": struct.unpack(">II", saved["regions.png"][16:24])}


def windows(page: Page) -> dict[str, Any]:
    """Opens the inspector: it starts hidden (headless applies to every window), follows the main state,
    sends events back and closes from the TitleBar X, which the main window learns about."""
    from qtpy.QtGui import QGuiApplication

    labels = page.js("[...document.querySelectorAll('.ui-titlebar-button')].map(b => b.getAttribute('aria-label'))")
    assert labels == ["Minimize", "Maximize", "Close"], labels
    assert page.js("!!document.querySelector('.ui-titlebar-drag.pywebview-drag-region')")
    page.click_text("button", "Open inspector")
    inspector = _other_window(page)
    platform = QGuiApplication.platformName()
    assert os.environ.get("ARDOR_SHOW") or platform == "offscreen", f"the second window showed on screen ({platform})"
    assert inspector.js("document.querySelector('.ui-titlebar-title').textContent") == "Inspector"
    page.click("button[aria-label=Increase]")
    inspector.until("document.querySelector('.ui-code').textContent.includes('\"count\": 1')")
    inspector.click_text("button", "Reset from here")
    page.until("document.querySelector('[data-key=value]').textContent === '0'")
    from shiboken6 import isValid

    widget = inspector.win.native
    inspector.click(".ui-titlebar-button.close")
    page.until("[...document.querySelectorAll('button')].some(b => b.textContent.trim() === 'Open inspector')")
    deadline = time.monotonic() + 5  # the closed window is deleted by Qt on its own thread, not left to Python's GC
    while isValid(widget) and time.monotonic() < deadline:
        time.sleep(POLL_S)
    assert not isValid(widget), "the closed window's Qt widget is still alive"
    return {"platform": platform}


def motion(page: Page) -> dict[str, Any]:
    """Animated exits: the <dialog> and the popover close and reopen; a removed node leaves the DOM and the map only
    after the animation; a node reinserted during the exit is not duplicated; no id is left in UI.els."""
    page.until("document.querySelector('[data-key=gone]')?.open")  # opened by the app (open=True)
    page.click("[data-key=drop-gone]")
    page.until("!document.querySelector('[data-key=gone]') && !document.querySelector('dialog[open]')")
    dlg = "document.querySelector('[data-key=dlg]')"
    for _ in range(2):  # open, close from the X, reopen: <dialog> only gets display:none at the end of the transition
        page.click("[data-key=open-dialog]")
        page.until(f"{dlg}.open && getComputedStyle({dlg}).opacity === '1'")
        page.click("[data-key=dlg] .ui-modal-close")
        page.until(f"getComputedStyle({dlg}).display === 'none'")
    panel = "document.querySelector('[data-key=pop] .ui-popover-panel')"
    for _ in range(2):  # popover: opens and closes from the trigger
        page.click("[data-key=pop] .ui-popover-trigger")
        page.until(f"{panel}.matches(':popover-open') && getComputedStyle({panel}).opacity === '1'")
        page.click("[data-key=pop] .ui-popover-trigger")
        page.until(f"getComputedStyle({panel}).display === 'none'")
    page.click("[data-key=toggle-alert]")  # the alert leaves: it vanishes from the DOM at the end of the animation
    page.until("!document.querySelector('.ui-alert')")
    page.click("[data-key=toggle-alert]")
    page.click("[data-key=toggle-alert]")  # leaves and returns during the exit: only one is left
    page.click("[data-key=toggle-alert]")
    page.until("document.querySelectorAll('.ui-alert').length >= 1")
    page.until(
        "document.querySelectorAll('.ui-alert').length === 1 && !document.querySelector('.ui-alert[data-state=closed]')"
    )
    page.until("document.querySelectorAll('[data-id]').length === UI.els.size")  # no orphan id in the map or the DOM
    return {"nodes": page.js("UI.els.size")}


SCENARIOS: dict[str, tuple[str, Callable[[Page], dict[str, Any]]]] = {
    "todo": ("todo", todo),
    "debounce": ("todo", debounce),
    "dashboard": ("dashboard", dashboard),
    "gallery-layout": ("gallery_layout", gallery_layout),
    "gallery-inputs": ("gallery_inputs", gallery_inputs),
    "bench-counter": ("counter", bench_counter),
    "bench-dashboard": ("dashboard", bench_dashboard),
    "typing": ("typing", typing),
    "filedrop": ("dropzone", filedrop),
    "showcase-pages": ("showcase", showcase_pages),
    "mem-counter": ("counter", mem_counter),
    "mem-list": ("rotor", mem_list),
    "whiteboard": ("showcase", whiteboard),
    "chart-export": ("showcase", chart_export),
    "windows": ("windows", windows),
    "motion": ("motion", motion),
    "terminal": ("terminal", terminal),
    "code-editor": ("code-editor", code_editor),
    "code-toml": ("code-toml", code_toml),
    "code-options": ("code-options", code_options),
    "pdf-view": ("pdf-view", pdf_view),
    "md-live": ("md-live", md_live),
    "push": ("push", push),
    "l10n": ("l10n", l10n),
    "chat-stream": ("chat-stream", chat_stream),
    "desktop": ("desktop", desktop),
    "shell-narrow": ("shell", shell_narrow),
    "bottom-nav": ("phone", bottom_nav),
    "export-page": ("export", export),
    "popover-follow": ("popover-follow", popover_follow),
    "close-hides": ("close", close_hides),
    "close-quit": ("close", close_quit),
    "close-asks": ("close-ask", close_asks),
    "showcase-stepper": ("showcase", stepper),
    "showcase-table": ("showcase", table_click),
    "showcase-frame": ("showcase", frame),
    "showcase-shell": ("showcase", shell),
    "look-page": ("look", look_page),
    "look-blocks": ("look-notes", look_blocks),
    "look-path": ("look-notes", path_row),
    "prompt-enter": ("asked", prompt_enter),
    "board-keys": ("board", board_keys),
    "board-app-changes": ("raced-board", board_app_changes_while_editing),
    "board-app-values": ("linked-board", board_keeps_what_the_app_sets),
    "board-tells": ("told-board", board_tells),
    "board-send-fails": ("raced-board", board_send_fails),
    "board-merge-agrees": ("raced-board", board_merge_agrees),
    "text-area-grows": ("grow", text_area_grows),
    "debounce-click": ("grow", debounce_click),
}


def _import_example(example: str) -> Any:
    spec = importlib.util.spec_from_file_location(f"example_{example}", EXAMPLES / f"{example}.py")
    assert spec
    assert spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _load_app(example: str) -> App[Any]:
    if example in LOCAL_APPS:
        return LOCAL_APPS[example]()
    module = _import_example(example)
    name = module.__name__
    states = [v for v in vars(module).values() if isinstance(v, type) and issubclass(v, State) and v.__module__ == name]
    state = states[-1](hosts=module._seed()) if example == "dashboard" else states[-1]()
    return App(state, module.view, menu=getattr(module, "MENU", ()))


def main() -> None:
    example, scenario = SCENARIOS[sys.argv[1]]
    result: dict[str, Any] = {"scenario": sys.argv[1]}
    if sys.argv[1].startswith("mem-"):
        tracemalloc.start()

    def drive(transport: NativeTransport) -> None:
        try:
            page = Page(transport)
            page.until("document.querySelectorAll('[data-id]').length > 1", timeout=15)
            result.update(scenario(page), ok=True)
        except Exception as exc:  # the report goes as JSON for the test to show
            result.update(ok=False, error=f"{type(exc).__name__}: {exc}", trace=traceback.format_exc(limit=3))
        finally:
            transport.close()

    # headless by default, so no window opens over whoever is using the PC; ARDOR_SHOW=1 shows it
    run_native(_load_app(example), driver=drive, headless=not os.environ.get("ARDOR_SHOW"))
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
