"""`BlockEditor` documents as markdown and back.

Task is `- [x]`, callout is `> [!NOTE]`, a toggle is `<details>` with a `<summary>` and its blocks, a table is a GFM
table (a table without a header gets an empty header row), an image is `![caption](src)`. Page links are `[[id]]` and
mentions `@name`. Columns are not markdown: their blocks come out in order, so a round trip loses the columns; text
colours and image widths are lost too.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from typing import cast

from .blocks_inline import inline_from_markdown, inline_to_markdown
from .blocks_model import LISTS, MAX_INDENT, Block, BlockType, children, clean_blocks

_PREFIX = {"h1": "# ", "h2": "## ", "h3": "### ", "bullet": "- ", "todo": "- [ ] ", "quote": "> "}
_SEPARATOR = re.compile(r"^\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)*\|?$")
_CELL_SPLIT = re.compile(r"(?<!\\)\|")
_IMAGE = re.compile(r"^!\[(?P<caption>[^\][]*)\]\((?P<src>\S+)\)$")
_DETAILS = re.compile(r"^<details(?P<open> open)?>$")
_SUMMARY = re.compile(r"^<summary>(?P<title>.*)</summary>$")
_MD_LINE = [  # (regex, type): the first that matches wins
    (re.compile(r"^(?P<i> *)(?:- \[(?P<c>[ xX])\] )(?P<t>.*)$"), "todo"),
    (re.compile(r"^(?P<i> *)[-*] (?P<t>.*)$"), "bullet"),
    (re.compile(r"^(?P<i> *)\d+[.)] (?P<t>.*)$"), "number"),
    (re.compile(r"^(?P<h>#{1,3}) (?P<t>.*)$"), "h"),
    (re.compile(r"^> \[!\w+\] ?(?P<t>.*)$"), "callout"),
    (re.compile(r"^> ?(?P<t>.*)$"), "quote"),
]


def _table(rows: tuple[tuple[str, ...], ...], header: bool) -> str:
    lines = [*([] if header else [("",) * len(rows[0])]), *rows]
    out = ["| " + " | ".join(c.replace("|", "\\|") for c in r) + " |" for r in lines]
    return "\n".join([out[0], f"|{' --- |' * len(rows[0])}", *out[1:]])


def _text(b: Block, runs: dict[int, int]) -> str:
    text = b.text if b.type == "code" else inline_to_markdown(b.text)
    pad = "  " * b.indent
    if b.type == "number":
        for k in [k for k in runs if k > b.indent]:
            del runs[k]
        runs[b.indent] = runs.get(b.indent, 0) + 1
        return f"{pad}{runs[b.indent]}. {text}"
    simple = {
        "code": f"```{b.language}\n{text}\n```",
        "divider": "---",
        "callout": f"> [!NOTE] {text}",
        "table": _table(b.rows, b.header) if b.rows else "",
        "image": f"![{text}]({b.src})" if b.src else text,
    }
    if b.type in simple:
        return simple[b.type]
    return f"{pad}{'- [x] ' if b.checked else _PREFIX.get(b.type, '')}{text}"


def _emit(kids: dict[str, list[Block]], parent: str, out: list[tuple[str, str]]) -> None:
    runs: dict[int, int] = {}
    for b in kids.get(parent, ()):
        if b.type != "number":
            runs = {}
        if b.type == "toggle":
            out.append(
                ("toggle", f"<details{' open' if b.open else ''}>\n<summary>{inline_to_markdown(b.text)}</summary>")
            )
            _emit(kids, b.id, out)
            out.append(("toggle", "</details>"))
        elif b.type == "columns":
            _emit(kids, b.id, out)
        else:
            out.append((b.type, _text(b, runs)))


def blocks_to_markdown(blocks: Iterable[Block]) -> str:
    """The document as markdown (task, callout, toggle, table and image forms; the columns are lost)."""
    pieces: list[tuple[str, str]] = []
    _emit(children(tuple(blocks)), "", pieces)
    out, prev = "", ""
    for kind, text in pieces:
        out += (("\n" if kind in LISTS and kind == prev else "\n\n") if out else "") + text
        prev = kind
    return out


def _cells(line: str) -> list[str]:
    inner = line.strip().removeprefix("|")
    if inner.endswith("|") and not inner.endswith("\\|"):
        inner = inner[:-1]
    return [c.strip().replace("\\|", "|") for c in _CELL_SPLIT.split(inner)]


def _read_table(lines: list[str], i: int, new: str, parent: str) -> tuple[Block, int]:
    """The table that starts at `lines[i]` (header, separator, rows) and the index after it."""
    end = i + 2
    while end < len(lines) and lines[end].strip().startswith("|"):
        end += 1
    rows = [_cells(lines[i]), *(_cells(x) for x in lines[i + 2 : end])]
    width = max(map(len, rows))
    rows = [r + [""] * (width - len(r)) for r in rows]
    header = any(rows[0])
    body = rows if header else rows[1:] or rows
    return Block(new, "table", rows=tuple(tuple(r) for r in body), header=header, parent=parent), end


def markdown_to_blocks(text: str) -> tuple[Block, ...]:
    """Read the markdown that `blocks_to_markdown` writes (and similar): one line, one block; a ``` fence becomes
    code, a `<details>` a toggle with the blocks up to its `</details>` and a GFM table a table."""
    lines = text.replace("\r\n", "\n").split("\n")
    out: list[Block] = []
    toggles: list[str] = []  # the open toggles
    i = 0
    while i < len(lines):
        line, i = lines[i], i + 1
        new, parent = f"b{len(out) + 1}", (toggles[-1] if toggles else "")
        if not line.strip():
            continue
        if line.strip() == "</details>":
            toggles = toggles[:-1]
        elif m := _DETAILS.match(line.strip()):
            title = _SUMMARY.match(lines[i].strip()) if i < len(lines) else None
            i += bool(title)
            out.append(
                Block(
                    new,
                    "toggle",
                    inline_from_markdown(title["title"]) if title else "",
                    open=bool(m["open"]),
                    parent=parent,
                )
            )
            toggles.append(new)
        elif line.startswith("```"):
            body = []
            while i < len(lines) and not lines[i].startswith("```"):
                body, i = [*body, lines[i]], i + 1
            out.append(Block(new, "code", "\n".join(body), language=line[3:].strip(), parent=parent))
            i += 1
        elif line.lstrip().startswith("|") and i < len(lines) and _SEPARATOR.match(lines[i].strip()):
            block, i = _read_table(lines, i - 1, new, parent)
            out.append(block)
        else:
            out.append(_line_block(new, line, parent))
    return clean_blocks(out)


def _line_block(new: str, line: str, parent: str) -> Block:
    if re.fullmatch(r"-{3,}", line.strip()):
        return Block(new, "divider", parent=parent)
    if m := _IMAGE.match(line.strip()):
        try:
            return Block(new, "image", inline_from_markdown(m["caption"]), src=m["src"], parent=parent)
        except ValueError:  # an address the editor refuses stays as text
            return Block(new, "paragraph", line.strip(), parent=parent)
    for pattern, kind in _MD_LINE:
        if m := pattern.match(line):
            g = m.groupdict()
            text = inline_from_markdown(g["t"])
            if kind == "h":
                return Block(new, cast(BlockType, f"h{len(g['h'])}"), text, parent=parent)
            indent = min(len(g.get("i") or "") // 2, MAX_INDENT)
            done = kind == "todo" and (g.get("c") or " ") in "xX"
            return Block(new, cast(BlockType, kind), text, checked=done, indent=indent, parent=parent)
    return Block(new, "paragraph", inline_from_markdown(line.strip()), parent=parent)
