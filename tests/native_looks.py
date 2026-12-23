"""Native scenarios for the look props: Chat and Workspace variants, action visibility, code block header, component
values, result counts, and the BlockEditor gutter, marks and "Create" row (see native_driver)."""

from __future__ import annotations

import time
from typing import Any

from ardor import (
    App,
    Badge,
    Block,
    BlockEditor,
    Chat,
    ChatMessage,
    Column,
    DescriptionList,
    Markdown,
    NoteHeader,
    SearchResults,
    State,
    Text,
    Workspace,
    WorkspaceLayout,
    WorkspacePane,
    WorkspaceTab,
)

LAYOUT = WorkspaceLayout(WorkspacePane(("a",), "a"))
CODE = "Look:\n\n```python\nx = 1\n```"


class Look(State):
    pass


def look_view(s: Look):
    with (
        Column(height=300, width=600, css={"border": "1px solid red"}),
        Chat(variant="flush", max_width="20rem", key="chat"),
    ):
        yield ChatMessage(CODE, key="code")
        yield ChatMessage("first", chat_message_button("one"), name="Bot", key="m1")
        yield ChatMessage("second", chat_message_button("two"), actions_visible="always", name="Bot", key="m2")
        yield ChatMessage("last", chat_message_button("three"), name="Bot", key="m3")
    yield Workspace(
        LAYOUT, Text("doc", key="a"), tabs=(WorkspaceTab("a", "A"),), variant="flush", tab_height="3rem", key="ws"
    )
    yield DescriptionList({"Status": Badge("Active", key="badge"), "Name": "Ann"}, key="dl")
    yield SearchResults([("p", "Page", ["one hit"])], "hit", key="found")
    yield Markdown(CODE, key="md")


def chat_message_button(label: str):
    from ardor import Button

    return Button(label, size="sm", variant="ghost", key=f"btn-{label}")


def look_app() -> App[Any]:
    return App(Look(), look_view)


def look_page(page: Any) -> dict[str, Any]:
    """Flush chat has no border and a centred 20rem column; custom actions hide until hover except the last and the
    `always` message; the code header never sits over the code; the workspace tab strip is 3rem."""
    page.until("document.querySelector('[data-key=found] .ui-search-count')")
    box = (
        "(s) => { const r = document.querySelector(s).getBoundingClientRect(); return {left: r.left, width: r.width}; }"
    )
    chat = page.js(f"({box})('[data-key=chat]')")
    lst = page.js(f"({box})('[data-key=chat] .ui-chat-list')")
    assert page.js("getComputedStyle(document.querySelector('[data-key=chat]')).borderTopWidth") == "0px"
    assert lst["width"] <= 321, lst  # 20rem
    assert abs((lst["left"] + lst["width"] / 2) - (chat["left"] + chat["width"] / 2)) < 12, (lst, chat)
    opacity = "getComputedStyle(document.querySelector('[data-key=btn-%s]')).opacity"
    assert page.js(opacity % "one") == "0"
    assert page.js(opacity % "two") == "1"
    assert page.js(opacity % "three") == "1"
    for where in ("[data-key=code]", "[data-key=md]"):
        gap = page.js(
            f"(() => {{ const b = document.querySelector('{where} .ui-code-block');"
            " const code = b.querySelector('code').getBoundingClientRect();"
            " const head = [...b.querySelectorAll('.ui-code-copy, .ui-code-lang')]"
            ".map(e => e.getBoundingClientRect().bottom);"
            " return code.top - Math.max(...head); })()"
        )
        assert gap >= 0, f"{where}: the code starts {gap}px above the header"
    bar = page.js("document.querySelector('[data-key=ws] .ui-ws-tabbar').getBoundingClientRect().height")
    assert bar == 48
    assert page.js("getComputedStyle(document.querySelector('[data-key=ws]')).borderTopWidth") == "0px"
    assert page.js("document.querySelector('[data-key=dl] dd [data-key=badge]') !== null")
    assert page.js("document.querySelector('[data-key=found] .ui-search-count').textContent") == "1 result"
    return {"tab_bar": bar}


class Notes(State):
    doc: tuple[Block, ...] = (Block("a", "paragraph", "hello world"),)
    made: str = ""

    def got(self, blocks: tuple[Block, ...]) -> None:
        self.doc = blocks

    def create(self, title: str) -> tuple[str, str]:
        self.made = title
        return "made-page", title


def notes_view(s: Notes):
    yield NoteHeader("Title", inset="2rem", key="head")
    yield BlockEditor(
        s.doc,
        gutter="2rem",
        pages=[("home", "Home", None, "Team/Projects/Deep/Folder")],
        on_change=Notes.got,
        on_create_link=Notes.create,
        key="ed",
    )
    yield Text("|".join(b.text for b in s.doc), key="text")
    yield Text(s.made, key="made")


def notes_app() -> App[Any]:
    return App(Notes(), notes_view)


def look_blocks(page: Any) -> dict[str, Any]:
    """The title lines up with the text of the blocks; Ctrl+U and the bar's highlight write `<u>` and `==`; the
    `[[` list shows the path and a Create row whose result becomes the link."""
    txt = "document.querySelector('[data-id=a] .ui-block-text')"
    page.until(f"!!{txt}")
    title = page.js("document.querySelector('[data-key=head] .ui-note-title').getBoundingClientRect().left")
    text = page.js(f"{txt}.getBoundingClientRect().left")
    assert abs(title - text) <= 4, (title, text)
    page.js(f"{txt}.focus(); getSelection().selectAllChildren({txt}); 1")
    page.js(
        f"{txt}.dispatchEvent(new KeyboardEvent('keydown',"
        " {key: 'u', ctrlKey: true, bubbles: true, cancelable: true}))"
    )
    page.until("document.querySelector('[data-key=text]').textContent === '<u>hello world</u>'")
    page.js(f"{txt}.focus(); getSelection().selectAllChildren({txt}); 1")
    page.until("document.querySelector('.ui-blocks-bar:popover-open')")
    bar = page.js(
        "(() => { const b = document.querySelector('.ui-blocks-bar'); return [b.scrollWidth, b.clientWidth]; })()"
    )
    assert bar[0] <= bar[1], bar  # every button inside the bar
    page.js("document.querySelector('.ui-blocks-bar-highlight').click()")
    page.until("document.querySelector('[data-key=text]').textContent === '==<u>hello world</u>=='")
    page.js(
        f"{txt}.focus(); {txt}.textContent = 'see [[brand new'; getSelection().collapse({txt}.firstChild, 15);"
        f" {txt}.dispatchEvent(new Event('input', {{bubbles: true}})); 1"
    )
    page.until("document.querySelector('.ui-blocks-menu .ui-menu-item')")
    last = "[...document.querySelectorAll('.ui-blocks-menu .ui-menu-item')].at(-1)"
    assert "brand new" in page.js(f"{last}.textContent")
    page.js(f"{last}.click()")
    page.until("document.querySelector('[data-key=made]').textContent === 'brand new'")
    page.until("document.querySelector('[data-key=text]').textContent.includes('[brand new](page:made-page)')")
    time.sleep(0.1)
    return {}


def path_row(page: Any) -> dict[str, Any]:
    """A page with a `path` shows it muted in the `[[` list."""
    txt = "document.querySelector('[data-id=a] .ui-block-text')"
    page.until(f"!!{txt}")
    page.js(
        f"{txt}.focus(); {txt}.textContent = '[['; getSelection().collapse({txt}.firstChild, 2);"
        f" {txt}.dispatchEvent(new Event('input', {{bubbles: true}})); 1"
    )
    page.until("document.querySelector('.ui-blocks-menu .ui-blocks-path')")
    assert page.js("document.querySelector('.ui-blocks-path').textContent") == "Team/Projects/Deep/Folder"
    cut, gap = page.js("""(() => {
      const path = document.querySelector('.ui-blocks-path'), title = path.parentElement.querySelector('.ui-menu-text');
      const width = () => title.getBoundingClientRect().width;
      title.textContent = 'A page title of a usual size';
      const row = path.parentElement, edge = row.getBoundingClientRect().right - path.getBoundingClientRect().right;
      const now = width(), gap = edge - parseFloat(getComputedStyle(row).paddingRight);
      title.style.flexShrink = 0;
      return [width() - now, gap];
    })()""")
    assert cut == 0, cut  # a fraction of a pixel is enough for an ellipsis: the path takes only what the title leaves
    assert abs(gap) < 1, gap  # and stays at the right edge (the enter zoom takes a fraction)
    return {}
