"""Native scenario for the live view of `MarkdownEditor`: the caret, select all and a task line in the real window."""

from __future__ import annotations

from typing import Any

from ardor import App, Button, MarkdownEditor, State

TEXT = "# Title\n\nintro\n```py\nx = 1\ny = 2\n```\noutro\n- [ ] task\nlast"
LINES = TEXT.split("\n")
BOX = "document.querySelector('[data-key=md] .ui-mdlive')"
CARET_LINE = (
    f"[...{BOX}.children].indexOf("
    "getSelection().anchorNode?.parentElement?.closest('.md-ln') ?? getSelection().anchorNode)"
)


class Live(State):
    text: str = TEXT

    def changed(self, value: str) -> None:
        self.text = value


def live_view(s: Live):
    yield Button("noop", key="noop")
    yield MarkdownEditor(s.text, mode="live", on_change=Live.changed, key="md")


def md_live_app() -> App[Any]:
    return App(Live(), live_view)


WALK = f"""(() => {{
  const box = {BOX};
  const first = box.children[0].querySelector('.md-t')?.firstChild ?? box.children[0].firstChild;
  box.focus();
  getSelection().setBaseAndExtent(first, 0, first, 0);
  const seen = [{CARET_LINE}];
  for (let n = 0; n < 14; n++) {{
    const ev = new KeyboardEvent('keydown', {{ key: 'ArrowDown', bubbles: true, cancelable: true }});
    box.dispatchEvent(ev);
    // a synthetic key does not move the caret: where the editor did not take the key, the browser's own step is a line
    if (!ev.defaultPrevented) getSelection().modify('move', 'forward', 'line');
    seen.push({CARET_LINE});
  }}
  return seen;
}})()"""

SELECT_ALL = f"""(() => {{
  const box = {BOX};
  box.focus();
  document.execCommand('selectAll');
  return true;
}})()"""

COPY = f"""(() => {{
  const box = {BOX};
  const dt = new DataTransfer();
  box.dispatchEvent(new ClipboardEvent('copy', {{ clipboardData: dt, bubbles: true, cancelable: true }}));
  return dt.getData('text/plain');
}})()"""


UP = f"""(() => {{
  const box = {BOX};
  const last = box.children[{len(LINES) - 1}].firstChild;
  box.focus();
  getSelection().setBaseAndExtent(last, 0, last, 0);
  const seen = [{CARET_LINE}];
  for (let n = 0; n < 14; n++) {{
    const ev = new KeyboardEvent('keydown', {{ key: 'ArrowUp', bubbles: true, cancelable: true }});
    box.dispatchEvent(ev);
    if (!ev.defaultPrevented) getSelection().modify('move', 'backward', 'line');
    seen.push({CARET_LINE});
  }}
  return seen;
}})()"""

TASK = f"""(() => {{
  const box = {BOX};
  const text = box.children[{LINES.index("- [ ] task")}].querySelector('.md-t').firstChild;
  box.focus();
  getSelection().setBaseAndExtent(text, 1, text, 1);
  box.dispatchEvent(new KeyboardEvent('keydown', {{ key: 'Enter', ctrlKey: true, bubbles: true, cancelable: true }}));
  return box.children[{LINES.index("- [ ] task")}].textContent;
}})()"""


TYPE = """(() => {{
  const box = {box};
  const line = box.children[{line}];
  box.focus();
  getSelection().setBaseAndExtent(line, 0, line, 0);
  document.execCommand('insertText', false, {text!r});
  return [...box.children].map((el) => el.className.match(/md-(open|close|code)/)?.[1] ?? '').join(' ').trim();
}})()"""


def md_live(page: Any) -> dict[str, Any]:
    """ArrowDown meets every line, the hidden fence lines included; Select all takes the marker of the first line; the
    toggle of a task is announced and the box tells about Ctrl+Enter. A longer fence takes the lines after it, and an
    escaped mark is text."""
    page.until(f"{BOX}?.children.length === {len(LINES)}")
    seen = page.js(WALK)
    walked = [n for i, n in enumerate(seen) if i == 0 or n != seen[i - 1]]
    assert walked[: len(LINES)] == list(range(len(LINES))), f"ArrowDown skipped a line: {seen}"
    up = page.js(UP)
    walked_up = [n for i, n in enumerate(up) if i == 0 or n != up[i - 1]]
    assert walked_up[: len(LINES)] == list(range(len(LINES) - 1, -1, -1)), f"ArrowUp skipped a line: {up}"
    page.js(SELECT_ALL)
    page.until(f"{BOX}.firstChild.classList.contains('act')")  # the markers show: the selection took them
    copied = page.js(COPY)
    assert copied == TEXT, f"Select all should take the whole text, the marker of the first line included: {copied!r}"
    assert page.js(TASK) == "- [x] task", "Ctrl+Enter should check the task of the caret line"
    status = "document.querySelector('[data-key=md] .ui-mdedit-status')"
    page.until(f"{status}.textContent === 'Task checked: task' && {status}.getAttribute('role') === 'status'")
    assert "Ctrl+Enter" in page.js(f"{BOX}.getAttribute('aria-description')")
    grown = page.js(TYPE.format(box=BOX, line=LINES.index("```py"), text="`"))
    assert grown == "open" + " code" * 6, f"three backticks should not end a block opened by four: {grown!r}"
    ended = page.js(TYPE.format(box=BOX, line=LINES.index("```"), text="`"))
    assert ended == "open code code close", f"four backticks should end it: {ended!r}"
    page.js(
        TYPE.format(
            box=BOX, line=LINES.index("intro"), text=r"\*a\* \[b\](https://c.d) *e\*f* [g\]](https://h.i) *j\ * "
        )
    )
    marks = page.js(f"[...{BOX}.children[2].querySelectorAll('.md-i, .md-a')].map((el) => el.textContent).join()")
    assert marks == r"*e\*f*,[g\]](https://h.i)", f"an escaped mark should stay text: {marks!r}"
    return {}
