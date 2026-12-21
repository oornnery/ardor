"""Native scenarios for `send` and `chat_append`: the page's `receive`, the streaming tail and the selection."""

from __future__ import annotations

from typing import Any

from ardor import App, Button, Chat, ChatMessage, Node, State, Text, chat_append, chat_append_end, send

PROBE_JS = """UI.kind("probe", {
  leaf: true,
  create() { const el = UI.h("div", "probe"); el._hits = 0; return el; },
  receive(el, name, data) { el._hits += 1; el.textContent = `${name}:${JSON.stringify(data)}:${el._hits}`; },
});"""


class Probe(Node):
    kind = "probe"


class Push(State):
    def hit(self) -> None:
        send("probe", "hit", {"n": 5})

    def ghost(self) -> None:
        send("nobody", "hit", 1)  # no such component: ignored


def push_view(s: Push):
    yield Button("hit", on_click=Push.hit, key="hit")
    yield Button("ghost", on_click=Push.ghost, key="ghost")
    yield Probe(key="probe")


def push_app() -> App[Any]:
    return App(Push(), push_view, js=[PROBE_JS])


def push(page: Any) -> dict[str, Any]:
    """`send` reaches the `receive` of the kind with the name and the data; the tree is not touched."""
    nodes = page.js("UI.els.size")
    page.click("[data-key=hit]")
    page.until("document.querySelector('[data-key=probe]').textContent === 'hit:{\"n\":5}:1'")
    page.click("[data-key=ghost]")
    page.click("[data-key=hit]")
    page.until("document.querySelector('[data-key=probe]').textContent === 'hit:{\"n\":5}:2'")
    assert page.js("UI.els.size") == nodes
    return {"nodes": nodes}


class Talk(State):
    text: str = ""
    streaming: bool = False
    shown: bool = True
    tagged: bool = False

    def start(self) -> None:
        self.streaming = True

    def add(self) -> None:
        chat_append("answer", "Hello ")

    def code(self) -> None:
        chat_append("answer", "``")
        chat_append("answer", "`py\nx = 1\n```\nbye")

    def finish(self) -> None:
        self.text, self.streaming = "**Hello** world", False
        chat_append_end("answer")

    def tag(self) -> None:
        self.tagged = True

    def toggle(self) -> None:
        self.shown = not self.shown


def talk_view(s: Talk):
    yield Button("start", on_click=Talk.start, key="start")
    yield Button("add", on_click=Talk.add, key="add")
    yield Button("code", on_click=Talk.code, key="code")
    yield Button("finish", on_click=Talk.finish, key="finish")
    yield Button("tag", on_click=Talk.tag, key="tag")
    yield Button("toggle", on_click=Talk.toggle, key="toggle")
    yield Text(str(s.tagged), key="tagged")
    with Chat():
        yield ChatMessage("Static **words** here", key="static", meta=["tagged"] if s.tagged else ())
        if s.shown:
            yield ChatMessage(s.text, key="answer", streaming=s.streaming)


def chat_app() -> App[Any]:
    return App(Talk(), talk_view)


TAIL = "document.querySelector('[data-key=answer] .ui-chat-tail')"
SELECT = """((node, start, end) => {
  const range = document.createRange();
  range.setStart(node, start);
  range.setEnd(node, end);
  const sel = getSelection();
  sel.removeAllRanges();
  sel.addRange(range);
})"""


def chat_stream(page: Any) -> dict[str, Any]:
    """The tail grows by text only (a selection in it and in another message stays), a fence is monospace, a rebuilt
    message gets its text back and the end renders the Markdown once."""
    page.click("[data-key=start]")
    page.click("[data-key=add]")
    page.until(f"{TAIL}?.textContent === 'Hello '")
    page.js(f"{SELECT}({TAIL}.firstChild.firstChild, 0, 5)")
    assert page.js("getSelection().toString()") == "Hello"
    page.click("[data-key=add]")
    page.until(f"{TAIL}.textContent === 'Hello Hello '")
    assert page.js("getSelection().toString()") == "Hello", "an append must not drop the selection"
    page.click("[data-key=code]")  # the fence is split in two deltas: it still opens a code block
    page.until(f"{TAIL}.querySelector('.ui-chat-tail-code')?.textContent === 'x = 1\\n'")
    assert page.js(f"{TAIL}.lastChild.textContent") == "\nbye"
    assert page.js("document.querySelector('[data-key=answer]').hasAttribute('data-streaming')")
    # another message: a prop that changes (meta) does not redraw its text, so its selection stays
    static = "document.querySelector('[data-key=static] .ui-chat-text')"
    page.js(f"{SELECT}({static}.querySelector('strong').firstChild, 0, 5)")
    assert page.js("getSelection().toString()") == "words"
    page.click("[data-key=tag]")
    page.until("document.querySelector('[data-key=static] .ui-chat-foot-item')?.textContent === 'tagged'")
    assert page.js("getSelection().toString()") == "words", "a prop change must not redraw the text"
    page.click("[data-key=toggle]")  # destroy the message ...
    page.until("!document.querySelector('[data-key=answer]')")
    page.click("[data-key=toggle]")  # ... and build it again: Python sends the text it kept
    page.until(f"{TAIL}?.textContent.startsWith('Hello Hello ')")
    assert page.js(f"{TAIL}.querySelector('.ui-chat-tail-code')?.textContent") == "x = 1\n"
    page.click("[data-key=finish]")  # final text: Markdown once, no tail, no caret
    page.until("document.querySelector('[data-key=answer] .ui-chat-text strong')?.textContent === 'Hello'")
    assert page.js(f"{TAIL}") is None
    assert not page.js("document.querySelector('[data-key=answer]').hasAttribute('data-streaming')")
    return {}
