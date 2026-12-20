"""BlockEditor: block-based text editor (paragraph, headings, lists, task, quote, code, callout, divider).

The text of each block goes back and forth as restricted inline markdown (bold, italic, code and link): never HTML.
A link only becomes a link on the page with http, https or mailto; any other (`javascript:`, relative) stays as text.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any, Literal, cast

from ..icons import icon_svg
from ..tree import Node, bind
from .markdown import highlight

type Handler = Callable[..., Any]
type BlockType = Literal[
    "paragraph", "h1", "h2", "h3", "bullet", "number", "todo", "quote", "code", "callout", "divider"
]

BLOCK_TYPES = ("paragraph", "h1", "h2", "h3", "bullet", "number", "todo", "quote", "code", "callout", "divider")
LISTS = ("bullet", "number", "todo")
MAX_BLOCKS = 500  # blocks per document
MAX_TEXT = 20_000  # characters per block
MAX_ID = 64  # characters of the id
MAX_INDENT = 2  # indent levels of a list item
_LANGUAGE = re.compile(r"[\w+#.-]{0,32}")
_MD_PREFIX = {"h1": "# ", "h2": "## ", "h3": "### ", "bullet": "- ", "todo": "- [ ] ", "quote": "> "}


@dataclass(frozen=True, slots=True)
class Block:
    """A `BlockEditor` block. `id` is unique in the document; `text` is inline markdown (code accepts several lines).

    `checked` only applies to `todo`, `language` only to `code` and `indent` (0 to `MAX_INDENT`) only to lists.
    """

    id: str
    type: BlockType = "paragraph"
    text: str = ""
    checked: bool = False
    language: str = ""
    indent: int = 0

    def __post_init__(self) -> None:
        _check_block(self)


def _check_block(b: Block) -> None:
    if not isinstance(b.id, str) or not 0 < len(b.id) <= MAX_ID:
        raise ValueError(f"invalid block id: use a text of 1 to {MAX_ID} characters")
    if b.type not in BLOCK_TYPES:
        raise ValueError(f"unknown block type: {b.type!r}")
    if not isinstance(b.text, str) or len(b.text) > MAX_TEXT:
        raise ValueError(f"invalid block text (at most {MAX_TEXT} characters)")
    if b.type != "code" and "\n" in b.text:
        raise ValueError("only the code block has several lines")
    if not isinstance(b.checked, bool) or (b.checked and b.type != "todo"):
        raise ValueError("`checked` only applies to a task")
    if not isinstance(b.language, str) or not _LANGUAGE.fullmatch(b.language) or (b.language and b.type != "code"):
        raise ValueError("invalid `language` (only on code, up to 32 letters, digits or + # . -)")
    if isinstance(b.indent, bool) or not isinstance(b.indent, int) or not 0 <= b.indent <= MAX_INDENT:
        raise ValueError(f"indent outside 0 to {MAX_INDENT}")
    if b.indent and b.type not in LISTS:
        raise ValueError("indent only on list items")


def _clean_blocks(data: object) -> tuple[Block, ...]:
    """Validate the list that comes from the page (dicts) and return the `Block`s; any defect raises ValueError."""
    if not isinstance(data, (list, tuple)) or len(data) > MAX_BLOCKS:
        raise ValueError(f"blocks are a list of up to {MAX_BLOCKS}")
    out = tuple(b if isinstance(b, Block) else _from_dict(b) for b in data)
    if len({b.id for b in out}) != len(out):
        raise ValueError("duplicate block ids")
    return out


def _from_dict(item: object) -> Block:
    keys = {"id", "type", "text", "checked", "language", "indent"}
    if not isinstance(item, dict) or not item.keys() <= keys:
        raise ValueError("invalid block")
    try:
        return Block(**item)
    except TypeError as exc:  # missing field (e.g. no `id`)
        raise ValueError("invalid block") from exc


def _json(b: Block) -> dict[str, Any]:
    return {
        k: v for k, v in (("text", b.text), ("checked", b.checked), ("language", b.language), ("indent", b.indent)) if v
    } | {
        "id": b.id,
        "type": b.type,
    }


def blocks_to_markdown(blocks: Iterable[Block]) -> str:
    """The document as markdown (task is `- [x]`, callout is `> [!NOTE]`, items indent 2 spaces per level)."""
    out: list[str] = []
    runs: dict[int, int] = {}  # numbering per indent, across the sequence of numbered items
    prev = ""
    for b in blocks:
        runs = runs if b.type == "number" else {}
        pad = "  " * b.indent
        if b.type == "number":
            runs = {k: v for k, v in runs.items() if k <= b.indent}
            runs[b.indent] = runs.get(b.indent, 0) + 1
            text = f"{pad}{runs[b.indent]}. {b.text}"
        elif b.type == "code":
            text = f"```{b.language}\n{b.text}\n```"
        elif b.type == "divider":
            text = "---"
        elif b.type == "callout":
            text = f"> [!NOTE] {b.text}"
        else:
            prefix = "- [x] " if b.checked else _MD_PREFIX.get(b.type, "")
            text = f"{pad}{prefix}{b.text}"
        out.append(("\n" if b.type in LISTS and b.type == prev else "\n\n") + text if out else text)
        prev = b.type
    return "".join(out)


_MD_LINE = [  # (regex, type): the first that matches wins
    (re.compile(r"^(?P<i> *)(?:- \[(?P<c>[ xX])\] )(?P<t>.*)$"), "todo"),
    (re.compile(r"^(?P<i> *)[-*] (?P<t>.*)$"), "bullet"),
    (re.compile(r"^(?P<i> *)\d+[.)] (?P<t>.*)$"), "number"),
    (re.compile(r"^(?P<h>#{1,3}) (?P<t>.*)$"), "h"),
    (re.compile(r"^> \[!\w+\] ?(?P<t>.*)$"), "callout"),
    (re.compile(r"^> ?(?P<t>.*)$"), "quote"),
]


def markdown_to_blocks(text: str) -> tuple[Block, ...]:
    """Read the markdown that `blocks_to_markdown` writes (and similar): one line, one block; a ``` fence becomes
    code."""
    lines = text.replace("\r\n", "\n").split("\n")
    out: list[Block] = []
    i = 0
    while i < len(lines):
        line, i = lines[i], i + 1
        if not line.strip():
            continue
        new = f"b{len(out) + 1}"
        if line.startswith("```"):
            body = []
            while i < len(lines) and not lines[i].startswith("```"):
                body, i = [*body, lines[i]], i + 1
            out.append(Block(new, "code", "\n".join(body), language=line[3:].strip()))
            i += 1
        elif re.fullmatch(r"-{3,}", line.strip()):
            out.append(Block(new, "divider"))
        else:
            out.append(_line_block(new, line))
    return _clean_blocks(out)


def _line_block(new: str, line: str) -> Block:
    for pattern, kind in _MD_LINE:
        if m := pattern.match(line):
            g = m.groupdict()
            if kind == "h":
                return Block(new, cast(BlockType, f"h{len(g['h'])}"), g["t"])
            indent = min(len(g.get("i") or "") // 2, MAX_INDENT)
            done = kind == "todo" and (g.get("c") or " ") in "xX"
            return Block(new, cast(BlockType, kind), g["t"], checked=done, indent=indent)
    return Block(new, "paragraph", line.strip())


class BlockEditor(Node):
    """Block-based text editor: each paragraph is a block (heading, list, task, quote, code, callout, divider).

    `BlockEditor(Dash.doc)` with `doc: tuple[Block, ...]` in state writes on its own; with a value, `on_change(state,
    blocks)` receives the new tuple, already validated (known types, unique ids, sizes); anything invalid raises
    ValueError. A link that is not http, https or mailto stays as text. Type `/` in an empty block to pick the type,
    or use the markdown shortcuts (`# `, `- `, `1. `, `[] `, `> `, three backticks, `---`). The handle on the left
    drags the block; Alt+arrows also move it. Esc then Tab leave the editor. Ctrl+B, Ctrl+I, Ctrl+E (code) and Ctrl+K
    (link) format the selected span. `readonly=True` only displays.
    """

    kind = "block_editor"

    def __init__(
        self,
        blocks: Any,
        *,
        on_change: Handler | None = None,
        placeholder: str = "Type “/” to see the blocks",
        readonly: bool = False,
        **props: Any,
    ) -> None:
        current, setter = bind(blocks, kind="BlockEditor")
        items = _clean_blocks(current)
        hl = {b.id: [b.text, highlight(b.text, b.language)] for b in items if b.type == "code"}
        super().__init__(
            blocks=[_json(b) for b in items],
            hl=hl,
            placeholder=placeholder,
            readonly=readonly or None,
            max_indent=MAX_INDENT,
            max_blocks=MAX_BLOCKS,
            max_text=MAX_TEXT,
            grip_icon=icon_svg("grip-vertical"),
            plus_icon=icon_svg("plus"),
            **props,
        )
        if not readonly:
            self.on("change", on_change or setter, clean=_clean_blocks)
