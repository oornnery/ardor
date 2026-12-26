"""BlockEditor in the real (headless) window: selection, clipboard, new block types and the change events.

    uv run python tests/native_blocks.py selection

Used by tests/blocks/test_native.py (`uv run pytest -m native`). Each scenario runs in its own process.
"""

from __future__ import annotations

import contextlib
import json
import os
import sys
import time
import traceback
from collections.abc import Callable
from dataclasses import replace
from typing import Any

from native_driver import Page

from ardor import (
    App,
    Block,
    BlockChange,
    BlockEditor,
    Button,
    Field,
    Input,
    MarkdownEditor,
    MenuItem,
    Row,
    State,
    Text,
    block_goto,
    blocks_to_markdown,
)
from ardor.components.blocks.model import clean_blocks
from ardor.components.blocks.wire import merge
from ardor.transport.native import NativeTransport, run_native

DOC = (
    Block("a", "h1", "Title"),
    Block("b", "paragraph", "First **bold** line"),
    Block("c", "bullet", "one"),
    Block("d", "bullet", "two", indent=1),
    Block("t", "toggle", "More", open=True),
    Block("k", "paragraph", "inside", parent="t"),
    Block("e", "todo", "Done", checked=True),
    Block("f", "paragraph", "Last"),
)

HELPERS = """
window.MIME = 'application/x-ardor-blocks';
window.ed = () => document.querySelector('.ui-blocks');
window.txt = (id) => document.querySelector(`[data-id="${id}"] .ui-block-text`);
window.key = (target, key, opts = {}) =>
  target.dispatchEvent(new KeyboardEvent('keydown', {key, bubbles: true, cancelable: true, ...opts}));
window.ids = () => [...document.querySelectorAll('.ui-block')].map((d) => d.dataset.id);
window.picked = () => [...document.querySelectorAll('.ui-block.selected')].map((d) => d.dataset.id);
window.pick = (id) => { txt(id).focus(); key(txt(id), 'Escape'); };
window.menu = (label) => [...document.querySelectorAll('.ui-block-actions .ui-menu-item')]
  .find((i) => i.querySelector('.ui-menu-text').textContent === label).click();
window.grip = (id) => document.querySelector(`[data-id="${id}"] > .ui-block-grip`);
window.clip = (type) => {
  const dt = new DataTransfer();
  const ev = new ClipboardEvent(type, {clipboardData: dt, bubbles: true, cancelable: true});
  ed().dispatchEvent(ev);
  return dt;
};
window.paste = (target, data) => {
  const dt = new DataTransfer();
  for (const [k, v] of Object.entries(data)) dt.setData(k, v);
  target.dispatchEvent(new ClipboardEvent('paste', {clipboardData: dt, bubbles: true, cancelable: true}));
};
true
"""


class Doc(State):
    doc: tuple[Block, ...] = DOC
    events: int = 0

    def edited(self, blocks: tuple[Block, ...]) -> None:
        self.doc = blocks
        self.events += 1


def view(s: Doc):
    yield BlockEditor(s.doc, on_change=Doc.edited, key="ed")
    yield Text(",".join(b.id for b in s.doc), key="ids")
    yield Text(str(len(s.doc)), key="n")
    yield Text(str(s.events), key="events")
    yield Text(blocks_to_markdown(s.doc), key="md")


def app() -> App[Any]:
    return App(Doc(), view)


class Files(State):
    doc: tuple[Block, ...] = (
        Block("f", "file", name="report.xlsx", size=48_213, src="/data/report.xlsx"),
        Block("p", "pdf", name="Manual.pdf", size=2_000_000, src="https://example.invalid/manual.pdf"),
        Block("a", "audio", "Interview", src="https://example.invalid/a.mp3"),
        Block("v", "video", src="https://example.invalid/v.mp4"),
        Block("e", "audio"),
        Block("k", "bookmark", name="Example", description="A page", src="https://example.invalid/x"),
        Block("q", "equation", r"\frac{a}{b} + x^{2} + \sqrt{y_1}"),
        Block("r", "equation", r"\unknown{x}"),
    )
    opened: str = ""

    def got(self, blocks: tuple[Block, ...]) -> None:
        self.doc = blocks

    def open(self, block_id: str) -> None:
        self.opened = block_id


def files_view(s: Files):
    yield BlockEditor(s.doc, on_change=Files.got, on_open=Files.open, key="ed")
    yield Text(s.opened, key="opened")


def files_app() -> App[Any]:
    return App(Files(), files_view)


RICH = (
    Block("h1", "h1", "Title with [@ana](mention:ana)"),
    Block(
        "p",
        "paragraph",
        "Plain **bold** *it* ~~old~~ `code` [site](https://example.com) [x](color:success) [P](page:home)",
    ),
    Block("n1", "number", "one"),
    Block("n2", "number", "two"),
    Block("n3", "number", "nested", indent=1),
    Block("vw", "view"),
    Block("n4", "number", "three"),
    Block("b1", "bullet", "dot"),
    Block("t1", "todo", "open"),
    Block("t2", "todo", "done", checked=True),
    Block("q", "quote", "said"),
    Block("co", "callout", "heads up"),
    Block("cd", "code", "x = 1\ny = 2", language="python"),
    Block("cf", "code", "```\nx\n  ````", language="markdown"),
    Block("dv", "divider"),
    Block("tb", "table", rows=(("a", "b|c"), ("1", "2")), header=True),
    Block("tn", "table", rows=(("a", "b"),)),
    Block("im", "image", "cap", src="https://example.com/a.png"),
    Block("tg", "toggle", "More", open=True),
    Block("tk", "paragraph", "inside", parent="tg"),
    Block("tg2", "toggle", "Closed"),
    Block("cl", "columns", cols=3),
    Block("c0", "paragraph", "left", parent="cl"),
    Block("c0b", "number", "n", parent="cl"),
    Block("c2", "bullet", "right", parent="cl", col=2),
    Block("fi", "file", name="a [b].xlsx", src="/data/a.xlsx"),
    Block("fn", "file", name="no address"),
    Block("pd", "pdf", name="m.pdf", src="https://example.com/m.pdf"),
    Block("au", "audio", "cap", src="https://example.com/a.mp3"),
    Block("vi", "video", src="https://example.com/v.mp4"),
    Block("bk", "bookmark", name="Example", src="https://example.com/"),
    Block("eq", "equation", r"x^2"),
    Block("eq2", "equation"),
)


class Rich(Doc):
    doc: tuple[Block, ...] = RICH


def rich_app() -> App[Any]:
    return App(Rich(), view)


class Both(Doc):
    source: Field = Field("some text")
    live: Field = Field("more text")


def both_view(s: Both):
    yield BlockEditor(s.doc, on_change=Both.edited, key="ed")
    yield MarkdownEditor(s.source, mode="source", key="source")
    yield MarkdownEditor(s.live, mode="live", key="live")


def both_app() -> App[Any]:
    return App(Both(), both_view)


class Pressed(Doc):
    hits: int = 0

    def hit(self) -> None:
        self.hits += 1


def pressed_view(s: Pressed):
    yield BlockEditor(s.doc, on_change=Pressed.edited, key="ed")
    yield Text(str(s.hits), key="hits")


def pressed_app() -> App[Any]:
    return App(Pressed(), pressed_view, keys={"Ctrl+K": Pressed.hit})


class Zoom(Doc):
    root: str = ""

    def focus(self, block_id: str | None) -> None:
        self.root = block_id or ""


def zoom_view(s: Zoom):
    yield BlockEditor(s.doc, on_change=Zoom.edited, root=s.root or None, on_root=Zoom.focus, key="ed")
    yield Text(s.root, key="root")


def focus_app() -> App[Any]:
    return App(Zoom(), zoom_view)


class Acts(Doc):
    seen: str = ""

    def act(self, block_id: str, key: object) -> None:
        self.seen = f"{block_id} {key}"

    def slashed(self, block_id: str, key: object) -> None:
        text = next(b.text for b in self.doc if b.id == block_id)
        self.seen = f"slash {block_id} {key} [{text}]"

    def grouped(self, block_ids: tuple[str, ...], key: object) -> None:
        self.seen = f"{','.join(block_ids)} {key}"

    def rewrite(self, block_id: str, start: int, end: int, key: object) -> None:
        text = next(b.text for b in self.doc if b.id == block_id)
        self.seen = f"{block_id} {key} [{text[start:end]}]"


def acts_view(s: Acts):
    yield BlockEditor(
        s.doc,
        on_change=Acts.edited,
        actions=[MenuItem("Open as page", key="open")],
        on_action=Acts.act,
        slash=[MenuItem("Insert chart", key="chart")],
        on_slash=Acts.slashed,
        group_actions=[MenuItem("Merge", key="merge")],
        on_group_action=Acts.grouped,
        text_actions=[MenuItem("Rewrite", key="rewrite"), MenuItem("Off", disabled=True)],
        on_text_action=Acts.rewrite,
        key="ed",
    )
    yield Text(s.seen, key="seen")


def acts_app() -> App[Any]:
    return App(Acts(), acts_view)


class Goto(Doc):
    doc: tuple[Block, ...] = (
        Block("t", "toggle", "Closed"),
        Block("k", "paragraph", "deep inside", parent="t"),
        *(Block(f"p{n}", "paragraph", f"line {n}") for n in range(60)),
    )

    def go(self) -> None:
        block_goto("ed", "k")


def goto_view(s: Goto):
    yield BlockEditor(s.doc, on_change=Goto.edited, key="ed")
    yield Button("Go", on_click=Goto.go, key="go")


def goto_app() -> App[Any]:
    return App(Goto(), goto_view)


class Picks(Doc):
    doc: tuple[Block, ...] = (Block("a", "paragraph"), *(Block(c, "paragraph", c) for c in "bcd"))


def picks_view(s: Picks):
    pages = [(f"{'a-very-long-internal-id/' * 3}{n}", "Page title", None, "Folder/Sub folder") for n in range(3)]
    yield BlockEditor(s.doc, on_change=Picks.edited, pages=pages, key="ed")


def picks_app() -> App[Any]:
    return App(Picks(), picks_view)


class Embed(State):
    doc: tuple[Block, ...] = (
        Block("a", "paragraph", "before"),
        Block("form", "view"),
        Block("b", "paragraph", "after"),
        Block("t", "toggle", "More", open=True),
        Block("chart", "view", parent="t"),
        Block("s", "synced", ref="t"),
        Block("u", "toggle", "Other"),
    )
    note: Field = Field("")
    hits: int = 0
    turn: int = 0

    def got(self, blocks: tuple[Block, ...]) -> None:
        self.doc = blocks

    def hit(self) -> None:
        self.hits += 1

    def next_turn(self) -> None:
        self.turn += 1


def embed_view(s: Embed):
    views = {
        "form": lambda: Row(
            Button(f"Hit {s.hits}", on_click=Embed.hit, key="hit"), Input(s.note, key="note"), key="form"
        ),
        "chart": lambda: Text(f"chart {s.hits}", key="chart"),
    }
    children = [views[b.id]() for b in s.doc if b.type == "view"]
    yield BlockEditor(s.doc, *children, on_change=Embed.got, placeholder=f"Write {s.turn}", key="ed")
    yield Button("Turn", on_click=Embed.next_turn, key="turn")
    yield Text(s.note.value, key="said")
    yield Text(",".join(f"{b.id}:{b.parent}" for b in s.doc), key="ids")


def embed_app() -> App[Any]:
    return App(Embed(), embed_view)


class Big(State):
    doc: tuple[Block, ...] = tuple(Block(f"b{n}", "paragraph", f"line number {n} with some words") for n in range(2000))
    edits: int = 0

    def got(self, blocks: tuple[Block, ...]) -> None:
        self.doc = blocks
        self.edits += 1


def big_view(s: Big):
    yield BlockEditor(s.doc, on_change=Big.got, key="ed")
    yield Text(str(s.edits), key="edits")


def big_app() -> App[Any]:
    return App(Big(), big_view)


def count(page: Page) -> int:
    return page.js("ids().length")


def python_has(page: Page, n: int) -> None:
    """The change reached Python (and came back): the state holds `n` blocks."""
    page.until(f"document.querySelector('[data-key=n]').textContent === '{n}'")


def selection(page: Page) -> dict[str, Any]:
    """Esc picks the block, Shift+Arrow grows it, the rest acts on the selection."""
    page.js(HELPERS)
    page.js("txt('b').focus(); key(txt('b'), 'Escape'); true")
    assert page.js("picked()") == ["b"], page.js("picked()")
    assert (
        page.js("document.activeElement === ed() && txt('b').closest('.ui-block').getAttribute('aria-selected')")
        == "true"
    )
    page.js("key(ed(), 'ArrowDown', {shiftKey: true}); true")
    assert page.js("picked()") == ["b", "c"]
    page.js("key(ed(), 'ArrowDown', {shiftKey: true}); true")
    assert page.js("picked()") == ["b", "c", "d"]
    page.js("key(ed(), 'Escape'); true")
    assert page.js("picked()") == []
    # Shift+Arrow past the last line of a block
    page.js("txt('c').focus(); key(txt('c'), 'ArrowDown', {shiftKey: true}); true")
    assert page.js("picked()") == ["c", "d"], page.js("picked()")
    # Ctrl+A twice
    page.js("txt('f').focus(); key(txt('f'), 'a', {ctrlKey: true}); true")
    assert page.js("picked()") == []  # the first press is the browser's: the text of the block
    page.js("getSelection().selectAllChildren(txt('f')); key(txt('f'), 'a', {ctrlKey: true}); true")
    assert page.js("picked().length") == count(page)
    return {}


def duplicate_copy_paste(page: Page) -> dict[str, Any]:
    page.js(HELPERS)
    page.js("txt('t').focus(); key(txt('t'), 'Escape'); true")  # a toggle brings its child
    assert page.js("picked()") == ["t", "k"]
    page.js("key(ed(), 'd', {ctrlKey: true}); true")
    python_has(page, len(DOC) + 2)
    ids = page.js("ids()")
    assert len(ids) == len(set(ids)) == len(DOC) + 2
    assert page.js("picked().length") == 2
    assert not set(page.js("picked()")) & {"t", "k"}
    page.js("key(ed(), 'Delete'); true")
    python_has(page, len(DOC))
    # copy: Markdown as text/plain, the blocks as JSON, and the text is what Python writes
    page.js("txt('b').focus(); key(txt('b'), 'Escape'); key(ed(), 'ArrowDown', {shiftKey: true}); true")
    got = page.js("(() => { const dt = clip('copy'); return ['text/plain', MIME].map((t) => dt.getData(t)); })()")
    expected = blocks_to_markdown(DOC[1:3])
    assert got[0] == expected, (got[0], expected)
    assert json.loads(got[1])["blocks"][0]["id"] == "b"
    page.js("key(ed(), 'ArrowDown'); true")
    page.js("paste(ed(), {'application/x-ardor-blocks': " + json.dumps(got[1]) + "}); true")
    python_has(page, len(DOC) + 2)
    ids = page.js("ids()")
    assert len(ids) == len(set(ids))
    page.js("key(ed(), 'x', {ctrlKey: true}); clip('cut'); true")
    python_has(page, len(DOC))
    return {}


WAITING = "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg'/%3E"  # what an app shows before "Load image"


class Held(State):
    doc: tuple[Block, ...] = (
        Block("a", "paragraph", "above"),
        Block("i", "image", src=WAITING),
        Block("f", "file", name="report.xlsx", src="/data/report.xlsx"),
        Block("z", "paragraph", "below"),
    )

    def got(self, blocks: tuple[Block, ...]) -> None:
        self.doc = blocks


def held_view(s: Held):
    yield BlockEditor(s.doc, on_change=Held.got, key="ed")
    yield Text("|".join(b.src or b.text for b in s.doc), key="held")


def held_app() -> App[Any]:
    return App(Held(), held_view)


def cut_keeps_addresses(page: Page) -> dict[str, Any]:
    """A picture and a file whose address only the app may give come back whole from a cut and a paste."""
    page.js(HELPERS)
    page.js("window.held = () => document.querySelector('[data-key=held]').textContent; true")
    page.js("blocksSelSet(ed(), ['i', 'f']); window.cut = clip('cut').getData(MIME); true")
    page.until("held() === 'above|below'")
    page.js("paste(txt('z'), {'application/x-ardor-blocks': cut}); true")
    page.until(f"held() === {json.dumps(f'above|below|{WAITING}|/data/report.xlsx')}")
    # an address that was never in the document is still left out
    page.js("""paste(txt('z'), {'application/x-ardor-blocks': cut.replaceAll('/data/report', '/etc/other')}); true""")
    page.until(f"held() === {json.dumps(f'above|below|{WAITING}||{WAITING}|/data/report.xlsx')}")
    return {}


def paste_refuses_bad_json(page: Page) -> dict[str, Any]:
    page.js(HELPERS)
    page.js("txt('f').focus(); true")
    for bad in (
        "not json",
        json.dumps({"v": 1, "blocks": [{"id": "x", "type": "paragraph", "evil": 1}]}),
        json.dumps({"v": 1, "blocks": [{"id": "x", "type": "nope"}]}),
        json.dumps({"v": 2, "blocks": [{"id": "x", "type": "paragraph"}]}),
        json.dumps({"v": 1, "blocks": [{"id": "x", "type": "paragraph", "text": 5}]}),
        json.dumps({"v": 1, "blocks": [{"id": "x", "type": "paragraph"}] * 3}),
        "x" * 5_000_000,
    ):
        page.js("paste(txt('f'), {'application/x-ardor-blocks': " + json.dumps(bad) + "}); true")
    assert count(page) == len(DOC)
    return {}


PASTE = """
window.md = () => document.querySelector('[data-key=md]').textContent;
window.events = () => Number(document.querySelector('[data-key=events]').textContent);
window.at = (id, n) => { const t = txt(id); t.focus(); blocksPlace(t, n); return t; };
window.fresh = (n) => ed()._blocks.slice(-n).map((b) => [b.type, b.text, b.indent, b.checked]);
window.html = (id, n, data) => paste(at(id, n), {'text/html': data});
true
"""

# counts in `parser` the milliseconds the browser spends reading HTML
PARSER_CLOCK = """
window.parser = 0;
for (const name of ['write', 'close']) {
  const own = Document.prototype[name];
  Document.prototype[name] = function (...args) {
    const start = performance.now();
    try { return own.apply(this, args); } finally { window.parser += performance.now() - start; }
  };
}
true
"""

WEB_PAGE = """<html><head><title>no</title><style>p{}</style></head><body><!--StartFragment-->
<h1>Plan</h1><h5>Small <b>title</b></h5>
<p>One <strong>bold</strong>, <em>it</em>, <s>old</s>, <code>x*y</code> and <a
href="https://example.com/a b">a link</a>.</p>
<ul><li>dot<ol><li>deep<ul><li>deeper<ul><li>deepest</li></ul></li></ul></li></ol></li>
<li><input type="checkbox" checked> done</li><li><input type="checkbox"> open</li></ul>
<blockquote><p>said</p></blockquote>
<pre><code class="language-python">if a:\n    b()\n</code></pre><hr>
<table><tr><th>A</th><th>B</th></tr><tr><td>1</td><td>2 <b>x</b></td></tr></table>
<!--EndFragment--></body></html>"""

WEB_BLOCKS = [
    ["h1", "Plan", 0, False],
    ["h3", "Small **title**", 0, False],
    ["paragraph", "One **bold**, *it*, ~~old~~, `x*y` and [a link](https://example.com/a%20b).", 0, False],
    ["bullet", "dot", 0, False],
    ["number", "deep", 1, False],
    ["bullet", "deeper", 2, False],
    ["bullet", "deepest", 2, False],
    ["todo", "done", 0, True],
    ["todo", "open", 0, False],
    ["quote", "said", 0, False],
    ["code", "if a:\n    b()", 0, False],
    ["divider", "", 0, False],
    ["table", "", 0, False],
]


def paste_html(page: Page) -> dict[str, Any]:
    """A web page becomes blocks: one change event, one undo step, and Python holds the same document."""
    page.js(HELPERS + PASTE)
    before = page.js("events()")
    page.js(f"html('f', 4, {json.dumps(WEB_PAGE)}); true")
    total = len(DOC) + len(WEB_BLOCKS)
    python_has(page, total)
    got = page.js(f"fresh({len(WEB_BLOCKS)})")
    assert got == WEB_BLOCKS, got
    last = page.js("(() => { const b = ed()._blocks; return [b.at(-1).rows, b.at(-1).header, b.at(-3).language]; })()")
    assert last == [[["A", "B"], ["1", "2 x"]], True, "python"], last
    page.until(f"events() === {before + 1}")
    page.js("key(txt('f'), 'z', {ctrlKey: true}); true")
    python_has(page, len(DOC))
    # in the middle of a line: the end of it goes on below what was pasted
    page.js("html('b', 6, '<h2>In</h2><p>two</p>'); true")
    python_has(page, len(DOC) + 3)
    texts = page.js("ed()._blocks.slice(1, 5).map((b) => [b.type, b.text])")
    assert texts == [["paragraph", "First "], ["h2", "In"], ["paragraph", "two"], ["paragraph", "**bold** line"]], texts
    return {}


def paste_inline(page: Page) -> dict[str, Any]:
    """A piece of a line stays in the line with its marks; the cursor ends after it."""
    page.js(HELPERS + PASTE)
    page.js(
        "html('f', 2, '<b style=\"font-weight:normal\"><span style=\"font-weight:700\">new</span> <i>x</i></b>'); true"
    )
    page.until("md().includes('La**new** *x*st')")
    assert page.js("ids().length") == len(DOC)
    assert (
        page.js("(() => { document.execCommand('insertText', false, '!'); return txt('f').textContent; })()")
        == "Lanew x!st"
    )
    # Ctrl+Shift+V: the text only; the next paste is an ordinary one
    page.js("key(at('a', 5), 'V', {ctrlKey: true, shiftKey: true}); true")
    page.js("paste(txt('a'), {'text/html': '<b>q</b>', 'text/plain': 'q'}); true")
    page.until("md().includes('# Titleq')")
    page.js("txt('a').dispatchEvent(new KeyboardEvent('keyup', {key: 'V', bubbles: true})); true")
    page.js("paste(at('a', 6), {'text/html': '<b>r</b>', 'text/plain': 'r'}); true")
    page.until("md().includes('# Titleq**r**')")
    # several lines of plain text: a paragraph each, and code stays as it is
    page.js("paste(at('f', 0), {'text/plain': 'one\\r\\n\\n  two\\nthree'}); true")
    python_has(page, len(DOC) + 3)
    assert page.js("fresh(4).map((b) => b[1])")[:3] == ["one", "two", "three"]
    # with whole blocks selected it goes after them
    page.js("pick('b'); paste(ed(), {'text/html': '<h3>After</h3><p>it</p>'}); true")
    page.until("ed()._blocks[2].text === 'After' && ed()._blocks[3].text === 'it'")
    python_has(page, len(DOC) + 5)
    return {}


HOSTILE = """<p onclick="hit()">safe<script>hit()</script><img src="x" onerror="hit()"><style>x</style></p>
<iframe src="https://example.invalid/"></iframe><object data="x">obj</object><svg onload="hit()"><text>svg</text></svg>
<form action="https://example.invalid/"><input value="secret"><button>Go</button><p>in form</p></form>
<p><a href="javascript:hit()">js</a> <a href=" JaVa&#10;Script:hit()">js2</a> <a href="data:text/html,x">data</a>
<a href="file:///etc/passwd">file</a> <a href="//example.invalid/x">bare</a></p>
<p style="display: none">hidden</p><p hidden>hidden</p><p aria-hidden="true">hidden</p><template><p>tpl</p></template>
<p>[x](color:zzz) [y](page:a/../b) [z](javascript:hit())</p>
<p><span data-color="zzz">c</span><a data-page="no such id!">p</a><a data-mention="">m</a></p>
<p><img alt="pic" src="https://example.invalid/pic.png"></p>
<p><code>ls<span hidden>; hidden</span><script>hit()</script></code></p>
<table><tbody hidden><tr><td>hidden</td><td>hidden</td></tr></tbody><tr><td>c1</td><td>c2</td></tr></table>
<p style="display:/**/none">hidden</p><form><input name="childNodes"><input name="style"><p>named</p></form>
<math><mtext></form><p>after</p><form data-page="zz"><input name="getAttribute"></form>"""


def paste_hostile(page: Page) -> dict[str, Any]:
    """Nothing of a hostile page runs, loads or gets in but its text, and Python takes the change."""
    page.js(HELPERS + PASTE)
    page.js("window.hits = 0; window.hit = () => { hits += 1; }; true")
    page.js(f"html('f', 4, {json.dumps(HOSTILE)}); true")
    page.until(f"ids().length > {len(DOC)}")
    python_has(page, page.js("ids().length"))
    texts = page.js(f"ed()._blocks.slice({len(DOC)}).map((b) => b.text)")
    joined = "\n".join(texts)
    assert texts[:3] == ["safe", "in form", "js js2 data file bare"], texts
    for word in ("hit()</", "hidden", "tpl", "secret", "svg", "obj", "Go"):
        assert word not in joined, (word, texts)
    assert "[pic](https://example.invalid/pic.png)" in joined, texts
    assert "`ls`" in texts, texts
    assert "named" in texts, texts
    assert page.js("ed()._blocks.find((b) => b.type === 'table').rows") == [["c1", "c2"]]
    assert page.js("hits") == 0
    bad = page.js(
        "[...ed().querySelectorAll('script,iframe,object,svg text,form,img,[onclick],[onerror]')].length"
        " + [...ed().querySelectorAll('a[href]')].filter((a) => !/^(https?|mailto):/.test(a.href)).length"
    )
    assert bad == 0
    # half of a mark in the block and half in the paste: it stays as text, and Python takes this and what comes after
    page.js("at('f', 4); document.execCommand('insertText', false, '(see )'); html('f', 9, '[x](color:zz'); true")
    page.until("md().includes('Last(see [x] (color:zz)')")
    page.js("at('a', 0); document.execCommand('insertText', false, '[x](color:zz) '); true")
    page.until("md().includes('# [x] (color:zz) Title')")
    return {"texts": texts}


def paste_limits(page: Page) -> dict[str, Any]:
    """What passes a limit is cut with a notice, and what came in is a valid document."""
    page.js(HELPERS + PASTE)
    said = "ed().querySelector('.ui-blocks-live').textContent"
    page.js("html('f', 4, `<p>${'x'.repeat(25000)}</p><p>y</p>`); true")
    python_has(page, len(DOC) + 2)
    assert page.js("fresh(2)[0][1].length") == page.js("ed()._node.p.max_text")
    page.until(f"{said}.includes('too long')")
    page.js("key(txt('f'), 'z', {ctrlKey: true}); true")
    python_has(page, len(DOC))
    row = "'<tr>' + '<td>c</td>'.repeat(12) + '</tr>'"
    page.js(f"html('f', 4, '<table>' + ({row}).repeat(80) + '</table>'); true")
    python_has(page, len(DOC) + 1)
    assert page.js("[ed()._blocks.at(-1).rows.length, ed()._blocks.at(-1).rows[0].length]") == [50, 8]
    page.js("html('f', 4, '<p>z</p>'.repeat(3000)); true")
    most = page.js("ed()._node.p.max_blocks")
    python_has(page, most)
    page.js("html('f', 4, '<p>z</p><p>z</p>'); true")
    page.until(f"{said}.includes('{most}')")  # a full document says so and stays as it was
    page.js("key(txt('f'), 'z', {ctrlKey: true}); true")
    python_has(page, len(DOC) + 1)
    page.js("html('f', 2, '<p>z</p>'.repeat(3000)); true")  # in the middle of a line, whose end keeps its place
    python_has(page, most)
    assert page.js("ed()._blocks.at(-2).text") == "st"  # the table of before is the last one
    page.until(f"{said}.includes('too long')")
    # deep nesting and long runs of spaces and marks end soon
    page.js(PARSER_CLOCK)
    page.js("window.t0 = performance.now(); true")
    page.js(
        "html('f', 0, '<div><b>'.repeat(20000) + 'x' + ' '.repeat(200000) + '*'.repeat(200000) + 'y');"
        "html('f', 0, '<pre>' + '\\n'.repeat(200000) + 'x</pre>'); true"
    )
    took, parser = page.js("((all) => [all - window.parser, window.parser])(performance.now() - t0)")
    assert parser > 0
    assert took < 1000, (took, parser)  # without the browser's parser, whose time varies with the machine
    # tags left open come back in every block after them, whatever hides that from a reader of the text
    for shut in ("", "</b>", "<!--</b>-->", "<style></b></style>"):
        page.js("window.t0 = performance.now(); true")
        page.js(
            f"html('f', 0, '<div>' + Array.from({{length: 19000}}, (_, i) => `<b x=${{i}}>{shut}`).join('')"
            " + '</div>' + '<div>a</div>'.repeat(19000)); true"
        )
        slow = page.js("performance.now() - t0")
        assert slow < 6000, (shut, slow)
    page.js("t0 = performance.now(); true")
    page.js(
        "html('f', 0, '<span>'.repeat(450) + '<i></i>'.repeat(100000) + '<p>x</p>');"
        "html('f', 0, `<p style=\"${'text-decoration:'.repeat(12000)}\">x</p>`);"
        "paste(at('f', 0), {'text/plain': 'a' + ' '.repeat(200000) + 'b'}); true"
    )
    more = page.js("performance.now() - t0")
    assert more < 10000, more
    return {"ms": round(took), "more": round(more)}


class Copies(State):
    doc: tuple[Block, ...] = (
        Block("t", "toggle", "Rules", open=True),
        Block("k", "bullet", "see [Plan](page:plan)", parent="t"),
        Block("s", "synced", ref="t"),
        Block("x", "synced", ref="far"),
        Block("g", "table", rows=(("a", "b"), ("c", "d"))),
        Block("f", "paragraph", "Last"),
    )
    far: tuple[Block, ...] = (Block("far", "paragraph", "from [Ann](mention:ann)"),)

    def got(self, blocks: tuple[Block, ...]) -> None:
        self.doc = blocks

    def source(self, source_id: str, changes: list[BlockChange]) -> None:
        self.far = tuple(c.block for c in changes if c.block)


def copies_view(s: Copies):
    pages = [("roadmap", "Roadmap")]
    yield BlockEditor(s.doc, on_change=Copies.got, sources={"far": s.far}, on_source=Copies.source, pages=pages)
    yield Text(json.dumps([[b.id, b.type, b.text, b.parent] for b in s.doc]), key="held")
    yield Text(json.dumps([[list(r) for r in b.rows] for b in s.doc if b.rows]), key="rows")
    yield Text(s.far[0].text, key="far")


def copies_app() -> App[Any]:
    return App(Copies(), copies_view)


COPIES = """
window.said = (name) => document.querySelector(`[data-key=${name}]`).textContent;
window.held = () => JSON.parse(said('held'));
window.copy = (id, of) => document.querySelector(`[data-id="${id}"] .ui-blocks-sub [data-id="${of}"] .ui-block-text`);
window.cell = (r, c) => document.querySelector(`[data-id=g] [data-r="${r}"][data-c="${c}"]`);
window.inCell = (r, c, data) => { cell(r, c).focus(); blocksPlace(cell(r, c), 1); paste(cell(r, c), data); };
true
"""


def paste_synced(page: Page) -> dict[str, Any]:
    """Several lines pasted in a synced copy become blocks under it; one line goes in the text, at the source."""
    page.js(HELPERS + PASTE + COPIES)
    page.js("paste(copy('s', 'k'), {'text/plain': 'one\\ntwo'}); true")
    page.until("held().length === 8")
    assert [b[1:] for b in page.js("held()")][2:5] == [
        ["synced", "", ""],
        ["paragraph", "one", ""],
        ["paragraph", "two", ""],
    ]
    page.js("key(txt('f'), 'z', {ctrlKey: true}); true")
    page.until("held().length === 6")
    page.js("paste(copy('x', 'far'), {'text/html': '<h2>A</h2><p>b</p>', 'text/plain': 'A\\nb'}); true")
    page.until("held().length === 8 && held()[4][1] === 'h2'")
    assert page.js("said('far')") == "from [Ann](mention:ann)"
    page.js("{ const t = copy('x', 'far'); t.focus(); blocksPlace(t, 0); paste(t, {'text/plain': 'now '}); } true")
    page.until("said('far') === 'now from [Ann](mention:ann)'")
    # a link the document has stays a link in the copy
    page.js("{ const t = copy('x', 'far'); paste(t, {'text/plain': '[b](page:plan) '}); } true")
    page.until("said('far').includes('[b](page:plan)')")
    page.js("paste(copy('x', 'far'), {'text/html': '<a data-page=plan>c</a>', 'text/plain': 'c'}); true")
    page.until("said('far').includes('[c](page:plan)')")
    # whole blocks go under the copy too
    page.js("pick('f'); window.dt = clip('copy'); paste(copy('s', 't'), {[MIME]: dt.getData(MIME)}); true")
    page.until("held().length === 9 && held()[3][2] === 'Last'")
    # a table shown in a copy is read-only: a paste there changes nothing
    page.js("blocksSyncedMake(ed(), ed()._blocks[blocksFind(ed(), 'g')]); true")
    page.until("held().length === 10")
    page.js("paste(document.querySelector('.ui-blocks-sub td'), {'text/plain': '1\\t2\\t3'}); true")
    # a source and its copy pasted together follow each other; a copy inside its own source stays out, with a notice
    page.js("blocksSelSet(ed(), ['t', 'k', 's']); window.dt = clip('cut'); true")
    page.until("held().length === 7")
    page.js("paste(txt('f'), {[MIME]: dt.getData(MIME)}); true")
    page.until("held().length === 10")
    assert page.js("said('rows')") == '[[["a", "b"], ["c", "d"]]]'
    [top, kid, twin] = page.js("held()")[-3:]
    assert (kid[3], twin[1]) == (top[0], "synced")
    assert page.js("ed()._blocks.at(-1).ref") == top[0]
    twins = [{"id": "1", "type": "synced", "ref": top[0]}, {"id": "2", "type": "paragraph", "text": "in"}]
    same = json.dumps({"v": 1, "blocks": twins})
    page.js(f"paste(txt({json.dumps(kid[0])}), {{[MIME]: {json.dumps(same)}}}); true")
    page.until("held().length === 11 && held().some((b) => b[2] === 'in')")
    page.until("ed().querySelector('.ui-blocks-live').textContent === 'Source removed'")
    # nor does Tab put it there, and the menu makes no copy of a block that would hold one
    [top, kid, twin] = [b[0] for b in page.js("held()") if b[1] in ("toggle", "bullet") or b[1] == "synced"][-3:]
    before = page.js("said('held')")
    page.js(f"blocksSelPick(ed(), {json.dumps(twin)}); key(ed(), 'Tab'); true")
    page.until("ed().querySelector('.ui-blocks-live').textContent.includes('cannot hold a synced block')")
    page.js(f"blocksSyncedMake(ed(), ed()._blocks[blocksFind(ed(), {json.dumps(kid)})]); true")
    assert page.js("said('held')") == before
    return {}


def paste_synced_edges(page: Page) -> dict[str, Any]:
    """What a paste or Ctrl+D adds is always a document Python takes: the next edit still arrives."""
    page.js(HELPERS + PASTE + COPIES)
    # a copy pasted in its own empty source: the source stays
    page.js("blocksFocus(ed(), 'f'); ed()._blocks.at(-1).text = ''; blocksSync(ed()); blocksCommit(ed(), true); true")
    page.js("blocksSyncedMake(ed(), ed()._blocks.at(-1)); true")
    page.until("held().length === 7 && held()[5][2] === ''")
    page.js("blocksSelSet(ed(), [held()[6][0]]); window.dt = clip('copy'); true")
    page.js("paste(txt('f'), {[MIME]: dt.getData(MIME)}); true")
    page.until("held().length === 8 && held()[5][0] === 'f'")
    # the source goes: its copies stay as they are and Ctrl+D makes no other
    page.js("blocksDelete(ed(), 'f'); true")
    page.until("held().length === 7")
    page.js("blocksSelSet(ed(), [held()[6][0]]); key(ed(), 'd', {ctrlKey: true}); true")
    page.until("ed().querySelector('.ui-blocks-live').textContent === 'Source removed'")
    # a text at the limit whose link becomes text
    page.js("""window.long = {id: '1', type: 'paragraph', text: '[a](page:evil)'.padEnd(ed()._node.p.max_text, 'x')};
      paste(txt('k'), {[MIME]: JSON.stringify({v: 1, blocks: [long]})}); true""")
    page.until("held().length === 8 && held().some((b) => b[2].startsWith('[a] (page:evil)'))")
    page.until("ed().querySelector('.ui-blocks-live').textContent.includes('too long')")
    assert page.js("held().map((b) => b[0]).join() === ed()._blocks.map((b) => b.id).join()")
    return {}


def readonly_view(s: Copies):
    yield BlockEditor(s.doc, sources={"far": s.far}, readonly=True)


def readonly_app() -> App[Any]:
    return App(Copies(), readonly_view)


def paste_readonly(page: Page) -> dict[str, Any]:
    """A paste in a read-only editor changes nothing on the page."""
    page.js(HELPERS + PASTE + COPIES)
    page.js("window.all = () => JSON.stringify(ed()._blocks) + ed()._list.textContent; window.was = all(); true")
    page.js("""const web = {'text/plain': '1\\t2\\n3\\t4', 'text/html': '<h2>x</h2><p>y</p>'};
      const own = {[MIME]: JSON.stringify({v: 1, blocks: [{id: '1', type: 'paragraph', text: 'z'}]})};
      const all = [txt('f'), copy('s', 'k'), copy('x', 'far'), cell(0, 0)];
      for (const t of all) { paste(t, web); paste(t, own); }; true""")
    assert page.js("all() === was")
    return {}


def paste_links(page: Page) -> dict[str, Any]:
    """A link to a page or a person comes in only when the document or the app knows it."""
    page.js(HELPERS + PASTE + COPIES)
    links = "".join(
        f'<{tag} data-{kind}="{name}">{name}</{tag}> '
        for tag, kind, names in (("a", "page", ("plan", "roadmap", "evil")), ("span", "mention", ("ann", "bob")))
        for name in names
    )
    page.js(f"html('f', 4, {json.dumps(f'<h2>x</h2><p>{links}</p>')}); true")
    page.until("held().length === 8")
    known = "[plan](page:plan) [roadmap](page:roadmap) evil [ann](mention:ann) bob"
    got = page.js("held().at(-1)[2]")
    assert got == known, got
    page.js("paste(at('f', 4), {'text/plain': ' [a](page:evil) [b](page:plan)'}); true")
    page.until("held().some((b) => b[2] === 'Last [a] (page:evil) [b](page:plan)')")
    # blocks another page wrote to the clipboard: unknown links stay as text, a copy with no source stays out
    blocks = [{"id": "1", "type": "paragraph", "text": "[a](page:evil)"}, {"id": "2", "type": "synced", "ref": "nope"}]
    page.js(f"paste(txt('f'), {{[MIME]: JSON.stringify({{v: 1, blocks: {json.dumps(blocks)}}})}}); true")
    page.until("held().length === 9 && held().some((b) => b[2] === '[a] (page:evil)')")
    # the same blocks from this app keep the link
    page.js(f"window.same = {{v: 1, app: ed()._node.p.clip, blocks: {json.dumps(blocks[:1])}}}; true")
    page.js("paste(txt('f'), {[MIME]: JSON.stringify(same)}); true")
    page.until("held().length === 10 && held().some((b) => b[2] === '[a](page:evil)')")
    return {}


def paste_cells(page: Page) -> dict[str, Any]:
    """A range of a spreadsheet fills the cells and grows the table; one value goes in the cell."""
    page.js(HELPERS + PASTE + COPIES)
    page.js("window.rows = () => JSON.parse(said('rows'))[0]; true")
    page.js("inCell(1, 1, {'text/plain': '1\\t2\\r\\n3\\t4\\r\\n'}); true")
    page.until("rows().length === 3")
    assert page.js("rows()") == [["a", "b", ""], ["c", "1", "2"], ["", "3", "4"]]
    page.js("key(document.activeElement, 'z', {ctrlKey: true}); true")
    page.until("rows().length === 2")
    assert page.js("rows()") == [["a", "b"], ["c", "d"]]
    table = "<table><tr><td>x</td></tr><tr><td>y</td></tr></table>"
    page.js(f"inCell(0, 0, {{'text/html': {json.dumps(table)}, 'text/plain': 'x\\ny'}}); true")
    page.until("rows()[1][0] === 'y'")
    page.js("inCell(0, 1, {'text/plain': ' one\\n two\\n'}); true")
    page.until("rows()[0][1] === 'bone two'")
    page.js("inCell(1, 1, {'text/plain': '😀'.repeat(5000)}); true")
    page.until("rows()[1][1].length > 100")
    assert page.js("rows()[1][1].isWellFormed()")
    # past the limits it is cut, with a notice, and long runs of spaces end soon
    page.js("inCell(0, 0, {'text/plain': ('v\\t'.repeat(11) + 'v\\n').repeat(80)}); true")
    page.until("rows().length === 50 && rows()[0].length === 8")
    page.until("ed().querySelector('.ui-blocks-live').textContent.includes('too long')")
    page.js("window.t0 = performance.now(); inCell(0, 0, {'text/plain': 'a' + ' '.repeat(200000) + 'b'}); true")
    took = page.js("performance.now() - t0")
    assert took < 5000, took
    return {"ms": round(took)}


def group_move(page: Page) -> dict[str, Any]:
    """Alt+Arrow moves the selected blocks together, in order."""
    page.js(HELPERS)
    page.js("pick('b'); key(ed(), 'ArrowDown', {shiftKey: true}); key(ed(), 'ArrowUp', {altKey: true}); true")
    page.until("ids().slice(0, 3).join() === 'b,c,d' || ids().slice(0, 3).join() === 'b,c,a'", timeout=5)
    return {"ids": page.js("ids()")}


MOUSE = """
window.mouse = (target, type, x, y, opts = {}) => target.dispatchEvent(
  new MouseEvent(type, {bubbles: true, cancelable: true, clientX: x, clientY: y, button: 0, ...opts}));
window.mid = (id) => {
  const r = document.querySelector(`[data-id="${id}"] > .ui-block-body`).getBoundingClientRect();
  return [r.left + 40, r.top + r.height / 2];
};
window.pointer = (target, type, x, y) => target.dispatchEvent(
  new PointerEvent(type, {bubbles: true, cancelable: true, clientX: x, clientY: y, button: 0, pointerId: 1}));
window.click = (g) => { pointer(g, 'pointerdown', 5, 5); pointer(document, 'pointerup', 5, 5); };
true
"""


def mouse_and_menu(page: Page) -> dict[str, Any]:
    """Shift and Ctrl click, a rectangle in the margin, the handle (click, menu, drag) and the menu actions."""
    page.js(HELPERS)
    page.js(MOUSE)
    page.js("txt('b').focus(); const [x, y] = mid('e'); mouse(txt('e'), 'mousedown', x, y, {shiftKey: true}); true")
    assert page.js("picked()") == ["b", "c", "d", "t", "k", "e"], page.js("picked()")
    page.js("const [x, y] = mid('f'); mouse(txt('f'), 'mousedown', x, y, {ctrlKey: true}); true")
    assert page.js("picked().includes('f')")
    page.js("key(ed(), 'Escape'); true")
    # a rectangle that starts in the margin
    page.js("""const box = ed().getBoundingClientRect(); const [, y1] = mid('c'); const [, y2] = mid('e');
      mouse(ed(), 'mousedown', box.left + 6, y1); mouse(document, 'mousemove', box.left + 200, y2);
      mouse(document, 'mouseup', box.left + 200, y2); mouse(ed(), 'click', box.left + 200, y2); true""")
    assert page.js("picked()") == ["c", "d", "t", "k", "e"], page.js("picked()")
    assert page.js("document.querySelectorAll('.ui-blocks-marquee').length") == 0
    # the handle: a click picks the block and opens the menu
    page.js("key(ed(), 'Escape'); click(grip('f')); true")
    assert page.js("picked()") == ["f"]
    assert page.js("document.querySelector('.ui-block-actions').matches(':popover-open')")
    page.js("menu('Heading 2'); true")
    page.until("document.querySelector('[data-id=f]').dataset.type === 'h2'")
    page.js("click(grip('f')); menu('Red'); true")
    page.until("document.querySelector('[data-id=f] .ui-block-tone.t-destructive')")
    # dragging the handle of a selected block moves the whole selection
    page.js("""key(ed(), 'Escape'); pick('c'); key(ed(), 'ArrowDown', {shiftKey: true}); const [, y] = mid('f');
      pointer(grip('c'), 'pointerdown', 5, 5); pointer(document, 'pointermove', 5, y + 40);
      pointer(document, 'pointerup', 5, y + 40); true""")
    page.until("ids().join() === 'a,b,t,k,e,f,c,d'", timeout=5)
    return {"ids": page.js("ids()")}


def new_types(page: Page) -> dict[str, Any]:
    """Each new type draws what it should, from text and attributes only, and a file opens through `on_open`."""
    page.js(HELPERS)
    card = "document.querySelector('[data-id=f] .ui-block-file')"
    assert page.js(f"{card}.querySelector('.ui-block-file-name').textContent") == "report.xlsx"
    assert page.js(f"{card}.querySelector('.ui-block-file-meta').textContent") == "XLSX · 48 KB"
    assert page.js(f"{card}.querySelector('svg')") is not None
    assert page.js("document.querySelector('[data-id=p] .ui-block-file-meta').textContent") == "PDF · 2.0 MB"
    assert page.js("document.querySelector('[data-id=a] audio').controls")
    assert page.js("document.querySelector('[data-id=a] audio').getAttribute('src')") == "https://example.invalid/a.mp3"
    assert page.js("document.querySelector('[data-id=v] video').controls")
    assert page.js(
        "!!document.querySelector('[data-id=e] .ui-block-pic-url')"
    )  # no source yet: an address can be typed
    link = "document.querySelector('[data-id=k] a.ui-block-bookmark')"
    assert page.js(f"{link}.getAttribute('href')") == "https://example.invalid/x"
    assert page.js(f"{link}.rel") == "noopener noreferrer"
    assert page.js("document.querySelector('[data-id=q] math mfrac') !== null")
    assert page.js("document.querySelector('[data-id=q] math msup') !== null")
    assert page.js("document.querySelector('[data-id=q] math .ui-block-radicand') !== null")
    assert page.js("document.querySelector('[data-id=r] .ui-block-eq-out').classList.contains('plain')")
    assert page.js("document.querySelector('[data-id=r] .ui-block-eq-out').textContent") == "\\unknown{x}"
    page.js(f"{card}.click(); true")
    page.until("document.querySelector('[data-key=opened]').textContent === 'f'")
    # typing an address into an empty player fills it, and Python holds it
    page.js("""const i = document.querySelector('[data-id=e] .ui-block-pic-url'); i.value = 'https://example.invalid/b.mp3';
      i.dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter', bubbles: true, cancelable: true})); true""")
    page.until("document.querySelector('[data-id=e] audio')")
    return {}


def markdown_mirror(page: Page) -> dict[str, Any]:
    """The Markdown the page puts on the clipboard is the text `blocks_to_markdown` writes in Python."""
    page.js(HELPERS)
    got = page.js("blocksMarkdown(ed()._blocks)")
    expected = blocks_to_markdown(RICH)
    assert got == expected, f"\n{got}\n---\n{expected}"
    return {"chars": len(got)}


def ctrl_k_stays_in_the_editor(page: Page) -> dict[str, Any]:
    """Ctrl+K in a text editor opens its link prompt and goes no further: the palette listens on the document."""
    page.js(HELPERS)
    page.js("""window.__k = 0; document.addEventListener('keydown', (e) => { if (e.key === 'k') __k++; });
      window.ctrlK = (t) => t.dispatchEvent(new KeyboardEvent('keydown',
        {key: 'k', ctrlKey: true, bubbles: true, cancelable: true})); true""")
    page.js("txt('b').focus(); getSelection().selectAllChildren(txt('b')); ctrlK(txt('b')); true")
    page.until("document.querySelector('.ui-blocks-bar.linking')")
    page.js("ctrlK(document.querySelector('.ui-blocks-bar-url')); true")  # and again, in the prompt itself
    assert page.js("__k") == 0
    page.js(
        """const ta = document.querySelector('[data-key=source] textarea'); ta.focus(); ta.select(); ctrlK(ta); true"""
    )
    assert page.js("document.querySelector('[data-key=source] textarea').value").startswith("[some text](")
    assert page.js("__k") == 0
    page.js(
        """const live = document.querySelector('[data-key=live] [contenteditable]'); live.focus(); ctrlK(live); true"""
    )
    assert page.js("__k") == 0
    return {}


def app_key_wins_in_the_editor(page: Page) -> dict[str, Any]:
    """An app shortcut on Ctrl+K runs from inside a text block; Ctrl+B, with none registered, still makes bold."""
    page.js(HELPERS)
    page.js("txt('b').focus(); getSelection().selectAllChildren(txt('b')); key(txt('b'), 'k', {ctrlKey: true}); true")
    page.until("document.querySelector('[data-key=hits]').textContent === '1'", timeout=5)
    assert not page.js("document.querySelector('.ui-blocks-bar.linking')")
    page.js("key(txt('b'), 'b', {ctrlKey: true}); true")
    page.until("txt('b').querySelector('strong, b')", timeout=5)
    return {}


def focus_on_a_block(page: Page) -> dict[str, Any]:
    """The menu entry Focus shows only that block and what is in it, with a breadcrumb back."""
    page.js(HELPERS)
    page.js(MOUSE)
    page.js("pick('t'); click(grip('t')); menu('Focus'); true")
    page.until("ids().join() === 't,k'", timeout=5)
    assert page.js("document.querySelector('.ui-blocks-crumbs').textContent") == "Document/More"
    page.js("txt('k').focus(); key(txt('k'), 'Enter'); true")  # a new block is born inside, not outside
    page.until("ids().length === 3")
    page.until("document.querySelector('[data-key=root]').textContent === 't'")
    page.js("document.querySelector('.ui-blocks-crumb').click(); true")
    page.until("ids().length === 9", timeout=5)
    page.until("document.querySelector('[data-key=root]').textContent === ''")
    assert page.js("document.querySelector('.ui-blocks-crumbs').hidden")
    return {}


def app_menu_entry(page: Page) -> dict[str, Any]:
    """The app's own entry sits after a separator in the handle menu and reports the block it was opened on."""
    page.js(HELPERS)
    page.js(MOUSE)
    page.js("pick('b'); click(grip('b')); true")
    page.until("document.querySelector('.ui-block-actions').matches(':popover-open')", timeout=5)
    kids = page.js(
        "[...document.querySelectorAll('.ui-block-actions > *')]"
        ".map((e) => (e.classList.contains('ui-menu-sep') ? '-' : e.textContent.trim()))"
    )
    assert kids[-2:] == ["-", "Open as page"], kids
    page.js("menu('Open as page'); true")
    page.until("document.querySelector('[data-key=seen]').textContent === 'b open'", timeout=5)
    return {}


def app_group_entry(page: Page) -> dict[str, Any]:
    """With several blocks selected the menu has the group entries only, and the app gets every id in order."""
    page.js(HELPERS)
    page.js("blocksSelSet(ed(), ['t', 'b']); key(ed(), '/', {ctrlKey: true}); true")
    page.until("document.querySelector('.ui-block-actions')?.matches(':popover-open')", timeout=5)
    labels = page.js("[...document.querySelectorAll('.ui-block-actions .ui-menu-text')].map((e) => e.textContent)")
    assert labels[-1] == "Merge", labels
    assert "Open as page" not in labels
    page.js("menu('Merge'); true")
    page.until("document.querySelector('[data-key=seen]').textContent === 'b,t,k merge'", timeout=5)
    return {}


SELECT = """
window.seen = () => document.querySelector('[data-key=seen]').textContent;
window.select = (id, from, to) => {
  const t = txt(id);
  t.focus();
  const [a, b] = [blocksRangeAt(t, from), blocksRangeAt(t, to)];
  getSelection().setBaseAndExtent(a.startContainer, a.startOffset, b.startContainer, b.startOffset);
};
window.app = (label) => [...document.querySelectorAll('.ui-blocks-bar-app')].find((b) => b.textContent === label);
true
"""


def app_text_entry(page: Page) -> dict[str, Any]:
    """A button of the app in the bar gets the block and the selected piece of its text, with text just typed."""
    page.js(HELPERS)
    page.js(SELECT)
    bar = "document.querySelector('.ui-blocks-bar').matches(':popover-open')"
    # b is "First **bold** line"; the offsets given here count what is seen
    for ends, want in (((0, 5), "First"), ((7, 9), "ol"), ((8, 13), "**bold** li"), ((13, 8), "**bold** li")):
        page.js(f"getSelection().removeAllRanges(); select('b', {ends[0]}, {ends[1]}); true")
        page.until(bar)
        page.js("app('Rewrite').click(); true")
        page.until(f"seen() === {json.dumps(f'b rewrite [{want}]')}")
    assert page.js("app('Off').disabled")
    page.js("""const t = txt('f'); t.focus(); t.textContent = '\U0001f600 new text';
      t.dispatchEvent(new Event('input', {bubbles: true})); select('f', 3, 6); true""")
    page.until(bar)
    page.js("key(txt('f'), 'F10', {altKey: true}); app('Rewrite').focus(); app('Rewrite').click(); true")
    page.until("seen() === 'f rewrite [new]'")
    return {}


def arrow_keeps_the_column(page: Page) -> dict[str, Any]:
    """ArrowDown at the end of a block lands in the next one near the same column, not at its start."""
    page.js(HELPERS)
    page.js("const t = txt('e'); t.focus(); getSelection().collapse(t.firstChild, 4); key(t, 'ArrowDown'); true")
    page.until("document.activeElement === txt('f')", timeout=5)
    assert page.js("getSelection().anchorOffset") > 0
    return {}


def rebuild_keeps_typed_text(page: Page) -> dict[str, Any]:
    """Text typed and already taken by Python stays when a prop the editor cannot update rebuilds it."""
    page.js(HELPERS)
    page.js("""const t = txt('a'); t.focus(); t.textContent = 'before!';
      t.dispatchEvent(new Event('input', {bubbles: true})); true""")
    page.until("!ed()._timer", timeout=5)
    time.sleep(0.5)  # the change reaches Python, which sends no echo for typing
    page.js("window.old = ed(); document.querySelector('[data-key=turn]').click(); true")
    page.until("ed() !== old", timeout=5)
    assert page.js("txt('a').textContent") == "before!"
    return {}


class Race(State):
    """An app that changes the document on its own while the user types in block `a`."""

    doc: tuple[Block, ...] = (
        Block("a", "paragraph", "one"),
        Block("b", "paragraph", "two"),
        Block("c", "paragraph", "three"),
        Block("v", "view"),
    )
    strict: bool = False
    log: tuple[str, ...] = ()

    def got(self, blocks: tuple[Block, ...]) -> None:
        self.log = (*self.log, "change")
        if not self.strict:
            self.doc = blocks

    def rule(self) -> None:
        self.doc = tuple(replace(b, text=b.text + "!") if b.id == "b" else b for b in self.doc)

    def slow(self) -> None:
        time.sleep(1.2)
        self.rule()

    def add(self) -> None:
        time.sleep(1.2)
        self.doc = (Block("new", "paragraph", "from the app"), *self.doc)

    def drop(self) -> None:
        time.sleep(1.2)
        self.doc = tuple(b for b in self.doc if b.id != "b")

    def heading(self) -> None:
        self.doc = tuple(replace(b, type="h1") if b.id == "a" else b for b in self.doc)

    def lock(self) -> None:
        self.strict = True

    def seen(self) -> None:
        self.log = (*self.log, f"seen {self.doc[0].text}")


def race_view(s: Race):
    for name in ("rule", "slow", "add", "drop", "heading", "lock"):
        yield Button(name, on_click=getattr(Race, name), key=name)
    yield BlockEditor(s.doc, Button("Act", on_click=Race.seen, key="v"), on_change=Race.got, key="ed")
    yield Text("|".join(b.text for b in s.doc), key="py")
    yield Text(",".join(s.log), key="log")


def race_app() -> App[Any]:
    return App(Race(), race_view, keys={"ctrl+s": Race.seen})


RACE = """
window.put = (id, text) => { const t = txt(id); t.focus(); t.textContent = text;
  getSelection().collapse(t.firstChild, text.length); t.dispatchEvent(new Event('input', {bubbles: true})); };
window.press = (name) => document.querySelector(`[data-key=${name}]`).click();
window.py = () => document.querySelector('[data-key=py]').textContent;
window.enter = (id, text) => { txt(id).focus(); blocksPlace(txt(id), txt(id).textContent.length); key(txt(id), 'Enter');
  if (text) put(document.activeElement.closest('.ui-block').dataset.id, text); };
window.back = () => { key(document.activeElement, 'z', {ctrlKey: true}); };
window.shown = () => [...document.querySelectorAll('.ui-block-text')].map((t) => t.textContent).join('|');
window.log = () => document.querySelector('[data-key=log]').textContent;
true
"""


def settles(page: Page, text: str) -> None:
    """The page and Python come to show the same, and stay so."""
    with contextlib.suppress(AssertionError):  # the assert below shows both sides
        page.until(f"py() === {json.dumps(text + '|')} && shown() === {json.dumps(text)}", timeout=6)
    time.sleep(0.5)  # nothing arrives later that takes it back
    shown = page.js("[shown(), py()]")
    assert shown == [text, text + "|"], shown


def app_removes_while_typing(page: Page) -> dict[str, Any]:
    """A block the app removes stays out, and what was typed in the others at that moment stays in."""
    page.js(HELPERS)
    page.js(RACE)
    page.js("put('b', 'bee'); true")
    settles(page, "one|bee|three")
    page.js("press('drop'); put('c', 'sea'); true")
    settles(page, "one|sea")
    page.js("enter('c', 'new line'); true")
    settles(page, "one|sea|new line")
    return {}


def app_adds_while_writing(page: Page) -> dict[str, Any]:
    """A block the app adds stays, with a block made, or made and undone, at that moment."""
    page.js(HELPERS)
    page.js(RACE)
    page.js("press('add'); enter('c', 'next line'); true")
    settles(page, "from the app|one|two|three|next line")
    page.js("press('slow'); enter('a', ''); true")  # undone before Python took it
    time.sleep(0.2)
    page.js("back(); true")
    settles(page, "from the app|one|two!|three|next line")
    page.js("press('drop'); enter('a', 'here'); true")
    settles(page, "from the app|one|here|three|next line")
    return {}


def app_changes_while_moving(page: Page) -> dict[str, Any]:
    """A move, and a removal taken back, made while the app is busy stay after its documents and the next edit."""
    page.js(HELPERS)
    page.js(RACE)
    page.js("press('slow'); press('slow'); txt('c').focus(); key(txt('c'), 'ArrowUp', {altKey: true}); true")
    assert page.js("shown()") == "one|three|two"
    page.until("shown().includes('two!')")
    assert page.js("shown()") == "one|three|two!"
    page.js("put('a', 'ONE'); true")
    settles(page, "ONE|three|two!!")
    page.js("press('slow'); pick('c'); key(ed(), 'Delete'); true")
    time.sleep(0.2)
    page.js("back(); true")
    settles(page, "ONE|three|two!!!")
    return {}


# `count` random cases of a document, the change of the user and the document of the app, both made from the same one
MERGES = """((count) => {
  let seed = 7;
  const upTo = (n) => { seed = (seed * 48271) % 2147483647; return seed % (n + 1); };
  const pick = (list) => list[upTo(list.length - 1)];
  const types = ['paragraph', 'todo', 'code', 'toggle', 'divider', 'columns'];
  const block = (id) => blocksFrom([{id, type: 'paragraph', text: `new ${id}`}])[0];
  const edits = (side) => ({
    text: (out, b, n) => { b.text = `${side} ${n}`; },
    type: (out, b) => { b.type = pick(types); },
    put: (out, b) => { b.parent = pick(out).id; b.col = upTo(1); },
    remove: (out, b) => { out.splice(out.indexOf(b), 1); },
    move: (out, b) => { out.splice(out.indexOf(b), 1); out.splice(upTo(out.length), 0, b); },
    add: (out, b, n) => { out.splice(upTo(out.length), 0, block(`${side}${n}`)); },
  });
  const edited = (doc, side, times) => {
    const out = blocksFrom(doc);
    for (let n = 0; n < times; n++) {
      const kind = out.length ? pick(['text', 'type', 'put', 'remove', 'move', 'add']) : 'add';
      edits(side)[kind](out, pick(out), n);
    }
    const boxes = new Map(out.filter((b) => ['toggle', 'columns'].includes(b.type)).map((b) => [b.id, b.type]));
    for (const b of out) {
      if (boxes.has(b.id) || !boxes.has(b.parent)) b.parent = '';
      if (boxes.get(b.parent) !== 'columns') b.col = 0;
      b.checked = b.type === 'todo';
      if (['divider', 'columns'].includes(b.type)) b.text = '';
    }
    return out;
  };
  return Array.from({length: count}, () => {
    const base = edited(['a', 'b', 'c', 'd', 'e', 'f'].map(block), 'z', upTo(6));
    const app = edited(base, 'x', upTo(5));
    const change = blocksDeltaOf(blocksBaseOf(base), edited(base, 'p', 1 + upTo(4)));
    return change && [app, change, blocksOver(blocksFrom(app), [change])];
  }).filter(Boolean);
})(600)"""


def merge_agrees(page: Page) -> dict[str, Any]:
    """The page and Python reach the same document from a change of the user over one of the app."""
    page.until("typeof blocksOver === 'function'")
    cases = page.js(MERGES)
    for app, change, shown in cases:
        assert merge(clean_blocks(app), change) == clean_blocks(shown), (app, change)
    assert len(cases) > 500
    return {"cases": len(cases)}


def change_as_it_was(page: Page) -> dict[str, Any]:
    """Each change says what the document was when it was made, not what was typed before it left."""
    page.js(HELPERS)
    page.js(RACE)
    page.js("""window.told = []; const event = UI.transport.event;
      UI.transport.event = (...a) => { if (a[1] === 'change') told.push(a[2].blocks.map((b) => b.text));
        return event.apply(UI.transport, a); }; true""")
    page.js("enter('a', 'new'); true")
    settles(page, "one|new|two|three")
    assert page.js("told") == [[""], ["new"]]
    return {}


def undo_after_app_change(page: Page) -> dict[str, Any]:
    """The steps from before a document of the app stay, when it came while the user wrote; not on what it changed."""
    page.js(HELPERS)
    page.js(RACE)
    page.js("put('a', 'typed'); true")
    settles(page, "typed|two|three")
    page.js("put('b', 'too'); true")
    settles(page, "typed|too|three")
    page.js("enter('a', 'line'); true")
    settles(page, "typed|line|too|three")
    page.js("put('c', 'sea'); press('rule'); true")  # still held back
    settles(page, "typed|line|too!|sea")
    time.sleep(0.5)  # past the pause that makes two edits one step
    page.js("press('slow'); put('c', 'seas'); true")  # sent and not taken
    settles(page, "typed|line|too!!|seas")
    for step in ("typed|line|too!!|sea", "typed|line|too!!|three", "typed||too!!|three", "typed|too!!|three"):
        page.js("back(); true")
        settles(page, step)
    page.js("back(); true")
    settles(page, "one|too!!|three")  # the text of `b` is the app's: that step is gone
    page.js("back(); true")
    settles(page, "one|too!!|three")
    page.js("key(document.activeElement, 'y', {ctrlKey: true}); true")
    settles(page, "typed|too!!|three")
    return {}


def app_change_while_typing(page: Page) -> dict[str, Any]:
    """The app changes the document: what was typed and not yet sent, or sent and not taken, stays, with the cursor."""
    page.js(HELPERS)
    page.js(RACE)

    page.js("put('a', 'typed'); press('rule'); true")  # still held back by the pause in the typing
    settles(page, "typed|two!|three")
    assert page.js("document.activeElement === txt('a') && blocksCaret(txt('a'))") == 5
    page.js("press('slow'); put('a', 'typed more'); true")  # sent while the handler of the app runs
    time.sleep(0.6)
    assert page.js("!ed()._timer && ed()._waiting.length === 1 && !shown().includes('!!')")
    page.js("put('c', 'and here'); true")
    settles(page, "typed more|two!!|and here")
    page.js("put('a', 'typed'); true")  # back to what the document of the app had
    settles(page, "typed|two!!|and here")
    page.js("press('heading'); put('a', 'title'); true")
    settles(page, "title|two!!|and here")
    assert page.js("!!document.querySelector('[data-id=a] .ui-block-text').closest('.ui-block.h1, [data-type=h1]')")
    page.js(
        "press('slow'); getSelection().collapse(txt('c').firstChild, 8); key(txt('c'), 'Enter'); true"
    )  # a new block on its way, and text typed in it
    page.js("put(document.activeElement.closest('.ui-block').dataset.id, 'next line'); true")
    settles(page, "title|two!!!|and here|next line")
    page.js("press('add'); put('b', 'middle'); true")
    time.sleep(0.6)
    page.js("put('c', 'the end'); true")
    settles(page, "from the app|title|middle|the end|next line")
    return {}


class Shared(State):
    """A document with a copy of a block that lives in another one, which the app changes on its own."""

    doc: tuple[Block, ...] = (Block("a"), Block("b"), Block("c"), Block("s", "synced", ref="far"))
    far: tuple[Block, ...] = (Block("far", "toggle", "box", open=True), Block("k", "paragraph", "kid", parent="far"))

    def got(self, blocks: tuple[Block, ...]) -> None:
        self.doc = blocks

    def source(self, source_id: str, changes: list[BlockChange]) -> None:
        new = {c.id: c.block for c in changes}
        self.far = tuple(new.get(b.id) or b for b in self.far)

    def slow(self) -> None:
        time.sleep(1)
        self.rule()

    def rule(self) -> None:
        self.far = (replace(self.far[0], text=self.far[0].text + "!"), *self.far[1:])


def shared_view(s: Shared):
    yield Button("rule", on_click=Shared.rule, key="rule")
    yield Button("slow", on_click=Shared.slow, key="slow")
    yield BlockEditor(s.doc, on_change=Shared.got, sources={"far": s.far}, on_source=Shared.source, key="ed")
    yield Text("|".join(b.text for b in s.far), key="far")


def shared_app() -> App[Any]:
    return App(Shared(), shared_view)


SHARED = """window.kid = () => document.querySelector('.ui-blocks-sub [data-id=k] .ui-block-text');
      window.far = () => document.querySelector('[data-key=far]').textContent;
      window.type = (text) => { kid().focus(); kid().textContent = text;
        kid().dispatchEvent(new Event('input', {bubbles: true})); }; true"""


def source_change_after_sending(page: Page) -> dict[str, Any]:
    """Text typed in a synced copy and sent while the app was busy is never taken off the page, nor written over."""
    page.js(HELPERS)
    page.js(SHARED)
    page.until("kid()")
    page.js("""window.texts = []; new MutationObserver(() => texts.push(kid().textContent))
      .observe(ed(), {subtree: true, childList: true, characterData: true}); true""")
    page.js("for (const _ of 'ab') document.querySelector('[data-key=slow]').click(); type('typed'); true")
    time.sleep(0.5)  # sent, and Python is still in the first handler
    assert not page.js("ed()._timer")
    page.until("far().startsWith('box!|')")
    assert page.js("[far(), kid().textContent]") == ["box!|kid", "typed"]
    page.js("type(`${kid().textContent} more`); true")
    page.until("far() === 'box!!|typed more'")
    time.sleep(0.5)
    assert page.js("[far(), kid().textContent]") == ["box!!|typed more", "typed more"]
    assert set(page.js("texts")) == {"typed", "typed more"}
    return {}


def source_change_while_typing(page: Page) -> dict[str, Any]:
    """Text typed in a synced copy and not yet sent stays when the app changes another block of its source."""
    page.js(HELPERS)
    page.js(SHARED)
    page.until("kid()")
    page.js("type('typed'); true")
    time.sleep(0.05)
    page.js("window.held = !!ed()._timer; document.querySelector('[data-key=rule]').click(); true")
    assert page.js("held")
    page.until("far() === 'box!|typed' && kid().textContent === 'typed'")
    time.sleep(0.5)
    assert page.js("[far(), kid().textContent]") == ["box!|typed", "typed"]
    return {}


def app_refuses_typing(page: Page) -> dict[str, Any]:
    """A change Python took and the app did not keep is not sent again by the next document of the app."""
    page.js(HELPERS)
    page.js(RACE)
    page.js("press('lock'); put('a', 'refused'); true")
    page.until("shown() === 'one|two|three'", timeout=5)
    page.js("press('rule'); true")
    page.until("shown() === 'one|two!|three'", timeout=5)
    time.sleep(1)
    assert page.js("log()") == "change"
    return {}


def typing_before_events(page: Page) -> dict[str, Any]:
    """A button inside the document and a shortcut of the app run after the text typed just before them."""
    page.js(HELPERS)
    page.js(RACE)
    page.js("put('a', 'first'); press('v'); true")
    page.until("log() === 'change,seen first'", timeout=5)
    page.js("put('a', 'second'); key(txt('a'), 's', {ctrlKey: true}); true")
    page.until("log() === 'change,seen first,change,seen second'", timeout=5)
    return {}


def app_slash_entry(page: Page) -> dict[str, Any]:
    """The app's own entry sits after the block types in the "/" list; picking it clears the search and tells Python,
    which by then holds the clean text."""
    page.js(HELPERS)
    page.js("""const t = txt('a'); t.focus(); t.textContent = '/';
      getSelection().collapse(t.firstChild, 1); t.dispatchEvent(new Event('input', {bubbles: true})); true""")
    page.until("document.querySelectorAll('.ui-blocks-menu:popover-open .ui-menu-item').length > 10", timeout=5)
    assert page.js("document.querySelector('.ui-blocks-menu').offsetHeight") == 18 * 16  # its own cap, not the menus'
    page.js("""const t = txt('a'); t.textContent = '/chart';
      getSelection().collapse(t.firstChild, 6); t.dispatchEvent(new Event('input', {bubbles: true})); true""")
    page.until("document.querySelectorAll('.ui-blocks-menu:popover-open .ui-menu-item').length === 1", timeout=5)
    labels = page.js("[...document.querySelectorAll('.ui-blocks-menu .ui-menu-text')].map((e) => e.textContent)")
    assert labels == ["Insert chart"], labels
    page.js("document.querySelector('.ui-blocks-menu .ui-menu-item').click(); true")
    page.until("document.querySelector('[data-key=seen]').textContent === 'slash a chart []'", timeout=5)
    assert page.js("txt('a').textContent") == ""
    return {}


def goto_a_block(page: Page) -> dict[str, Any]:
    """`block_goto` opens the toggle above the block, scrolls to it and puts the cursor in it."""
    page.js(HELPERS)
    page.js("document.querySelector('[data-key=go]').click(); true")
    page.until("document.activeElement === txt('k')", timeout=5)
    assert page.js("document.querySelector('[data-id=t]').classList.contains('open')")
    box = page.js("(() => { const r = txt('k').getBoundingClientRect(); return [r.top, r.bottom, innerHeight]; })()")
    assert box[0] >= 0, box
    assert box[1] <= box[2], box
    return {}


def page_list_hides_ids(page: Page) -> dict[str, Any]:
    """The `[[` list shows the title and the path, never the id, and it does not scroll sideways."""
    page.js(HELPERS)
    page.js("""const t = txt('a'); t.focus(); t.textContent = '[[';
      getSelection().collapse(t.firstChild, 2); t.dispatchEvent(new Event('input', {bubbles: true})); true""")
    page.until("document.querySelector('.ui-blocks-menu:popover-open .ui-menu-item')", timeout=5)
    panel = ".ui-blocks-menu"
    assert not page.js(f"document.querySelector('{panel}').textContent.includes('internal-id')")
    assert page.js(f"document.querySelector('{panel}').scrollWidth <= document.querySelector('{panel}').clientWidth")
    assert page.js(f"document.querySelector('{panel} .ui-blocks-path').getBoundingClientRect().width > 0")
    return {}


def typing_in_a_big_document(page: Page) -> dict[str, Any]:
    """One letter in a 2,000 block document is one small event, and Python has it a moment later."""
    page.js(HELPERS)
    page.js("""window.__sent = []; const event = UI.transport.event;
      UI.transport.event = (id, name, data) => {
        __sent.push([name, JSON.stringify(data).length]);
        return event(id, name, data);
      }; true""")
    page.js("""const t = txt('b1000'); t.focus(); t.textContent = 'line number 1000 with some words!';
      window.__t0 = performance.now(); t.dispatchEvent(new Event('input', {bubbles: true})); true""")
    page.until("document.querySelector('[data-key=edits]').textContent === '1'", timeout=10)
    sent = page.js("__sent")
    ms = page.js("performance.now() - __t0")
    assert sent[0][0] == "change"
    assert sent[0][1] < 200, sent
    return {"event_bytes": sent[0][1], "events": len(sent), "typed_to_python_ms": round(ms)}


EMBED = """
window.at = (id) => document.querySelector(`.ui-block[data-id="${id}"] > .ui-block-body > .ui-block-view`);
window.box = () => at('form').querySelector('[data-key=note]');
window.field = () => box().matches('input') ? box() : box().querySelector('input');
window.held = () => at('form')?.querySelector('[data-key=hit]')?.textContent.trim();
window.said = (k) => document.querySelector(`[data-key=${k}]`).textContent;
true
"""


def embedded_view(page: Page) -> dict[str, Any]:
    """A component in a `view` block works as anywhere else, and it stays through redraws, rebuilds and moves."""
    page.js(HELPERS)
    page.js(MOUSE)
    page.js(EMBED)
    start = "a:,form:,b:,t:,chart:t,s:,u:"
    assert page.js("held()") == "Hit 0"
    assert page.js("at('chart').textContent") == "chart 0"
    assert page.js("document.querySelectorAll('[data-key=chart]').length") == 1  # the synced copy has none
    # a click runs the handler and the child is drawn again in its place
    page.js("at('form').querySelector('[data-key=hit]').click(); true")
    page.until("held() === 'Hit 1' && at('chart').textContent === 'chart 1'")
    # typing reaches the state; keys and the mouse inside the view are not the editor's
    page.js("""field().focus(); field().value = '/hello'; field().dispatchEvent(new Event('input', {bubbles: true}));
      for (const k of ['Enter', 'ArrowDown', 'ArrowUp', 'Delete', 'Backspace', 'Escape']) key(field(), k);
      for (const k of ['a', 'b']) key(field(), k, {ctrlKey: true});
      key(field(), 'ArrowDown', {shiftKey: true});
      const r = field().getBoundingClientRect(); mouse(field(), 'mousedown', r.left + 5, r.top + 5, {shiftKey: true});
      mouse(field(), 'mousedown', r.left + 5, r.top + 5, {ctrlKey: true});
      mouse(document, 'mousemove', r.left + 90, r.top + 90); mouse(document, 'mouseup', r.left + 90, r.top + 90);
      field().select(); true""")
    page.until("said('said') === '/hello'")
    assert page.js("document.activeElement === field()")
    assert page.js("picked()") == []
    assert page.js("document.querySelectorAll('.ui-blocks-menu:popover-open, .ui-blocks-bar:popover-open').length") == 0
    assert page.js("said('ids')") == start
    # the editor is built again: the same child goes to the new block
    page.js("field().focus(); window.old = ed(); document.querySelector('[data-key=turn]').click(); true")
    page.until("ed() !== old && held() === 'Hit 1' && at('chart').textContent === 'chart 1'")
    assert page.js("field().value") == "/hello"
    # the keyboard moves it up, the handle drags it past the toggle, Tab puts it inside
    page.js("grip('form').focus(); key(grip('form'), 'ArrowUp'); true")
    page.until("said('ids').startsWith('form:,a:') && held() === 'Hit 1'")
    page.js("""const rect = (id) => grip(id).parentElement.getBoundingClientRect();
      const center = (id) => rect(id).top + rect(id).height / 2;
      const y = 5 + center('t') - center('form') + 6; pointer(grip('form'), 'pointerdown', 5, 5);
      pointer(document, 'pointermove', 5, y); pointer(document, 'pointerup', 5, y); true""")
    page.until("ids().slice(0, 5).join() === 'a,b,t,chart,form' && held() === 'Hit 1'")
    page.js("blocksSelPick(ed(), 'form'); key(ed(), 'Tab'); true")
    page.until("said('ids').includes('form:t') && held() === 'Hit 1'")
    # a closed toggle keeps them, and they still follow the state
    page.js(
        "document.querySelector('[data-id=t] .ui-block-chev').click(); at('form').querySelector('button').click(); true"
    )
    page.js("document.querySelector('[data-id=t] .ui-block-chev').click(); true")
    page.until("held() === 'Hit 2' && at('chart').textContent === 'chart 2'")
    # the focus on another block hides them; the way back shows them, as Python has them now
    page.js("pick('u'); click(grip('u')); menu('Focus'); true")
    page.until("ids()[0] === 'u' && !at('form')")
    page.js("document.querySelector('[data-key=hit]').click(); true")
    page.until("document.querySelector('[data-key=hit]').textContent.trim() === 'Hit 3'")
    page.js("document.querySelector('.ui-blocks-crumb').click(); true")
    page.until("at('form') && held() === 'Hit 3' && at('chart').textContent === 'chart 3'")
    # it is never copied, and the handle deletes it
    page.js("key(ed(), 'Escape'); click(grip('form')); true")
    labels = page.js("[...document.querySelectorAll('.ui-block-actions .ui-menu-text')].map((e) => e.textContent)")
    assert "Delete" in labels, labels
    assert not {"Duplicate", "Copy and sync"} & set(labels), labels
    before = page.js("ids().length")
    page.js("key(ed(), 'd', {ctrlKey: true}); true")
    assert page.js("ids().length") == before
    assert page.js("clip('copy').types.length") == 0
    page.js("clip('cut'); true")
    pasted = json.dumps({"v": 1, "blocks": [{"id": "x", "type": "view"}]})
    page.js("paste(ed(), {'application/x-ardor-blocks': " + json.dumps(pasted) + "}); true")
    assert page.js("ids().length") == before
    assert not page.js("BLOCKS_MENU.some(([type]) => type === 'view') || BLOCKS_TURN.includes('view')")
    page.js("click(grip('form')); menu('Delete'); true")
    page.until("!said('ids').includes('form') && !document.querySelector('[data-key=hit]')")
    assert page.js("at('chart').textContent") == "chart 3"
    return {"ids": page.js("said('ids')")}


UNDO = """
window.put = (id, text) => {
  const t = txt(id);
  t.focus();
  t.textContent = text;
  getSelection().selectAllChildren(t);
  getSelection().collapseToEnd();
  t.dispatchEvent(new Event('input', {bubbles: true}));
};
window.undo = () => key(document.activeElement, 'z', {ctrlKey: true});
window.redo = () => key(document.activeElement, 'z', {ctrlKey: true, shiftKey: true});
window.md = () => document.querySelector('[data-key=md]').textContent;
true
"""


def undo_and_redo(page: Page) -> dict[str, Any]:
    """Ctrl+Z goes back over typing, removals, moves, types and opened menus alike, and Python follows."""
    page.js(HELPERS)
    page.js(UNDO)
    start, first = page.js("ids()"), page.js("md()")
    # a text typed back to what it was, after Python took the other one, reaches Python too
    page.js("put('a', 'Titles'); true")
    page.until("md().startsWith('# Titles')")
    page.js("put('a', 'Title'); true")
    page.until(f"md() === {json.dumps(first)}")
    page.js("ed()._undo = blocksUndoNew(ed()); true")
    # typing without a pause is one step; the cursor goes to where the text changed
    page.js("put('f', 'Last o'); put('f', 'Last on'); put('f', 'Last one'); true")
    page.until("md().endsWith('Last one')")
    page.js("undo(); true")
    assert page.js("txt('f').textContent") == "Last"
    assert page.js("document.activeElement === txt('f') && blocksCaret(txt('f'))") == 4
    page.until("md().endsWith('Last')")
    page.js("redo(); true")
    assert page.js("txt('f').textContent") == "Last one"
    page.js("undo(); true")
    # a toggle and its child, removed as a selection
    page.js("pick('t'); key(ed(), 'Delete'); true")
    python_has(page, len(DOC) - 2)
    page.js("undo(); true")
    assert page.js("ids()") == start
    assert page.js("document.activeElement === txt('t')")
    python_has(page, len(DOC))
    # a move and a change of type are two steps; Ctrl+Y redoes
    page.js("pick('b'); key(ed(), 'ArrowUp', {altKey: true}); blocksSelTurn(ed(), 'quote'); true")
    assert page.js("ids()[0]") == "b"
    page.js("undo(); true")
    assert page.js("document.querySelector('[data-id=b]').dataset.type") == "paragraph"
    page.js("undo(); true")
    assert page.js("ids()") == start
    page.js("key(document.activeElement, 'y', {ctrlKey: true}); true")
    assert page.js("ids()[0]") == "b"
    page.js("undo(); undo(); undo(); undo(); true")  # past the first step nothing happens
    page.until(f"md() === {json.dumps(first)}")
    # opening a toggle is no step, and what is in it stays reachable
    page.js("put('k', 'inside!'); document.querySelector('[data-id=t] .ui-block-chev').click(); true")
    page.js("txt('a').focus(); undo(); true")
    assert (
        page.js("document.querySelector('[data-id=t]').classList.contains('open') && txt('k').textContent") == "inside"
    )
    page.until(f"md() === {json.dumps(first)}")
    # a new change drops what could be redone
    page.js("put('a', 'New'); redo(); true")
    assert page.js("txt('k').textContent") == "inside"
    return {}


class Side(Doc):
    doc: tuple[Block, ...] = (
        Block("a", "paragraph", "before"),
        Block("cl", "columns"),
        Block("chart", "view", parent="cl"),
        Block("c", "paragraph", "right", parent="cl", col=1),
        Block("form", "view"),
        Block("b", "paragraph", "after"),
    )
    hits: int = 0
    turn: int = 0

    def hit(self) -> None:
        self.hits += 1

    def next_turn(self) -> None:
        self.turn += 1

    def other(self) -> None:
        self.doc = (Block("z", "paragraph", "another document"),)


def side_view(s: Side):
    children = [
        Button(f"{b.id} {s.hits}", on_click=Side.hit, key=b.id, css={"width": "100px"})
        for b in s.doc
        if b.type == "view"
    ]
    yield BlockEditor(s.doc, *children, on_change=Side.edited, placeholder=f"Write {s.turn}", key="ed")
    yield Button("Turn", on_click=Side.next_turn, key="turn")
    yield Button("Other", on_click=Side.other, key="other")
    yield Text(",".join(b.id for b in s.doc), key="ids")


def side_app() -> App[Any]:
    return App(Side(), side_view)


def undo_a_view(page: Page) -> dict[str, Any]:
    """A view in a column works, moves with a group, and comes back with its component after a removal is undone."""
    page.js(HELPERS)
    page.js(MOUSE)
    page.js(UNDO)
    page.js("""window.at = (id) =>
      document.querySelector(`.ui-block[data-id="${id}"] > .ui-block-body > .ui-block-view`);
      window.held = (id) => at(id)?.textContent.trim();
      window.has = () => document.querySelector('[data-key=ids]').textContent; true""")
    start = page.js("has()")
    page.js("at('chart').querySelector('button').click(); true")
    page.until("held('chart') === 'chart 1' && held('form') === 'form 1'")
    # the group: the view and the paragraph after it, over the columns
    page.js("blocksSelSet(ed(), ['form', 'b']); key(ed(), 'ArrowUp', {altKey: true}); true")
    page.until("has() === 'a,form,b,cl,chart,c' && held('form') === 'form 1'")
    page.js("undo(); true")
    page.until(f"has() === '{start}' && held('form') === 'form 1'")
    # the columns with a view in them, removed and brought back
    page.js("blocksSelPick(ed(), 'cl'); key(ed(), 'Delete'); true")
    page.until("has() === 'a,form,b' && !document.querySelector('[data-key=chart]')")
    page.js("undo(); true")
    page.until(f"has() === '{start}' && held('chart') === 'chart 1'")
    page.js("at('chart').querySelector('button').click(); true")
    page.until("held('chart') === 'chart 2'")
    # the history survives a rebuild of the editor
    page.js("blocksSelPick(ed(), 'form'); key(ed(), 'Delete'); true")
    page.until("!has().includes('form')")
    page.js("window.old = ed(); document.querySelector('[data-key=turn]').click(); true")
    page.until("ed() !== old")
    page.js("txt('a').focus(); undo(); true")
    page.until(f"has() === '{start}' && held('form') === 'form 2'")
    # another document from the app: nothing of the old one comes back
    page.js("document.querySelector('[data-key=other]').click(); true")
    page.until("ids().join() === 'z'")
    page.js("txt('z').focus(); undo(); true")
    assert page.js("ids()") == ["z"]
    return {}


SCENARIOS: dict[str, Callable[[Page], dict[str, Any]]] = {
    "ctrl-k": ctrl_k_stays_in_the_editor,
    "app-key-wins": app_key_wins_in_the_editor,
    "markdown-mirror": markdown_mirror,
    "new-types": new_types,
    "focus-on-a-block": focus_on_a_block,
    "typing-in-a-big-document": typing_in_a_big_document,
    "selection": selection,
    "duplicate-copy-paste": duplicate_copy_paste,
    "cut-keeps-addresses": cut_keeps_addresses,
    "paste-refuses-bad-json": paste_refuses_bad_json,
    "paste-html": paste_html,
    "paste-inline": paste_inline,
    "paste-hostile": paste_hostile,
    "paste-limits": paste_limits,
    "paste-synced": paste_synced,
    "paste-links": paste_links,
    "paste-synced-edges": paste_synced_edges,
    "paste-readonly": paste_readonly,
    "paste-cells": paste_cells,
    "group-move": group_move,
    "mouse-and-menu": mouse_and_menu,
    "app-menu-entry": app_menu_entry,
    "app-group-entry": app_group_entry,
    "app-text-entry": app_text_entry,
    "app-slash-entry": app_slash_entry,
    "arrow-keeps-the-column": arrow_keeps_the_column,
    "rebuild-keeps-typed-text": rebuild_keeps_typed_text,
    "goto-a-block": goto_a_block,
    "page-list-hides-ids": page_list_hides_ids,
    "embedded-view": embedded_view,
    "undo": undo_and_redo,
    "undo-view": undo_a_view,
    "app-change-while-typing": app_change_while_typing,
    "app-refuses-typing": app_refuses_typing,
    "app-removes-while-typing": app_removes_while_typing,
    "app-adds-while-writing": app_adds_while_writing,
    "undo-after-app-change": undo_after_app_change,
    "app-changes-while-moving": app_changes_while_moving,
    "merge-agrees": merge_agrees,
    "source-change-while-typing": source_change_while_typing,
    "source-change-after-sending": source_change_after_sending,
    "change-as-it-was": change_as_it_was,
    "typing-before-events": typing_before_events,
}


def run_scenario(name: str) -> dict[str, Any]:
    result: dict[str, Any] = {"scenario": name}

    def drive(transport: NativeTransport) -> None:
        try:
            page = Page(transport)
            page.until("document.querySelectorAll('[data-id]').length > 3", timeout=15)
            result.update(SCENARIOS[name](page), ok=True)
        except Exception as exc:  # the report goes back for the test to show
            result.update(ok=False, error=f"{type(exc).__name__}: {exc}", trace=traceback.format_exc(limit=3))
        finally:
            transport.close()

    apps = {
        "ctrl-k": both_app,
        "cut-keeps-addresses": held_app,
        "app-key-wins": pressed_app,
        "markdown-mirror": rich_app,
        "focus-on-a-block": focus_app,
        "new-types": files_app,
        "app-menu-entry": acts_app,
        "app-group-entry": acts_app,
        "app-text-entry": acts_app,
        "app-slash-entry": acts_app,
        "goto-a-block": goto_app,
        "page-list-hides-ids": picks_app,
        "typing-in-a-big-document": big_app,
        "embedded-view": embed_app,
        "undo-view": side_app,
        "paste-synced": copies_app,
        "paste-links": copies_app,
        "paste-synced-edges": copies_app,
        "paste-readonly": readonly_app,
        "paste-cells": copies_app,
        "rebuild-keeps-typed-text": embed_app,
        "app-change-while-typing": race_app,
        "app-refuses-typing": race_app,
        "app-removes-while-typing": race_app,
        "app-adds-while-writing": race_app,
        "undo-after-app-change": race_app,
        "app-changes-while-moving": race_app,
        "merge-agrees": race_app,
        "source-change-while-typing": shared_app,
        "source-change-after-sending": shared_app,
        "change-as-it-was": race_app,
        "typing-before-events": race_app,
    }
    run_native(apps.get(name, app)(), driver=drive, headless=not os.environ.get("ARDOR_SHOW"))
    return result


def child(name: str, queue: Any) -> None:
    """Runs in a process of its own (Qt wants one window system per process) and sends the result back."""
    queue.put(run_scenario(name))


if __name__ == "__main__":
    print(json.dumps(run_scenario(sys.argv[1]), ensure_ascii=False))
