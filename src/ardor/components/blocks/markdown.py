"""`BlockEditor` documents as markdown and back.

Task is `- [x]`, callout is `> [!NOTE]`, a toggle is `<details>` with a `<summary>` and its blocks, a table is a GFM
table (a table without a header gets an empty header row), an image is `![caption](src)`. Page links are `[[id]]` and
mentions `@name`. Columns are `<!-- columns -->`, `<!-- column -->` between the columns and `<!-- /columns -->`:
comments that markdown shows as nothing and `markdown_to_blocks` reads back. A synced block is written as its source
content (once at each place, nothing marks it) and reads back as plain blocks. File, audio, video and bookmark blocks
are links, an equation is `$$ tex $$` (only the equation comes back as a block). A view block writes nothing. Text
colours and image widths are lost.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import replace
from typing import Any, cast

from ..markdown import FENCE, closes_fence
from .inline import inline_from_markdown, inline_to_markdown
from .model import COLUMN_COUNTS, LANGUAGE, LISTS, MAX_INDENT, Block, BlockType, children, clean_blocks

COLUMNS_OPEN, COLUMN_NEXT, COLUMNS_CLOSE = "<!-- columns -->", "<!-- column -->", "<!-- /columns -->"
_PREFIX = {"h1": "# ", "h2": "## ", "h3": "### ", "bullet": "- ", "todo": "- [ ] ", "quote": "> "}
_SEPARATOR = re.compile(r"^\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)*\|?$")
_CELL_SPLIT = re.compile(r"(?<!\\)\|")
_IMAGE = re.compile(r"^!\[(?P<caption>[^\][]*)\]\((?P<src>\S+)\)$")
_EQUATION = re.compile(r"^\$\$ ?(?P<tex>[^$]+?) ?\$\$$")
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


_TICKS = re.compile(r"^[ \t]*(`{3,})", re.MULTILINE)


def _table(rows: tuple[tuple[str, ...], ...], header: bool) -> str:
    lines = [*([] if header else [("",) * len(rows[0])]), *rows]
    out = ["| " + " | ".join(c.replace("|", "\\|") for c in r) + " |" for r in lines]
    return "\n".join([out[0], f"|{' --- |' * len(rows[0])}", *out[1:]])


def _link(label: str, src: str) -> str:
    """A file, audio, video or bookmark as a link (just the label when it has no address)."""
    label = label.translate({ord("["): None, ord("]"): None})
    return f"[{label}]({src})" if src else label


def _text(b: Block, runs: dict[int, int]) -> str:
    text = b.text if b.type == "code" else inline_to_markdown(b.text)
    pad = "  " * b.indent
    if b.type == "number":
        for k in [k for k in runs if k > b.indent]:
            del runs[k]
        runs[b.indent] = runs.get(b.indent, 0) + 1
        return f"{pad}{runs[b.indent]}. {text}"
    fence = "`" * max([3, *(len(run) + 1 for run in _TICKS.findall(b.text))])  # longer than any fence in the code
    simple = {
        "code": f"{fence}{b.language}\n{text}\n{fence}",
        "divider": "---",
        "callout": f"> [!NOTE] {text}",
        "table": _table(b.rows, b.header) if b.rows else "",
        "image": f"![{text}]({b.src})" if b.src else text,
        "file": _link(b.name or b.src, b.src),
        "pdf": _link(b.name or b.src, b.src),
        "bookmark": _link(b.name or b.src, b.src),
        "audio": _link(text or b.src, b.src),
        "video": _link(text or b.src, b.src),
        "equation": f"$$ {b.text} $$" if b.text else "",
    }
    if b.type in simple:
        return simple[b.type]
    return f"{pad}{'- [x] ' if b.checked else _PREFIX.get(b.type, '')}{text}"


def _emit(
    kids: dict[str, list[Block]],
    parent: str,
    out: list[tuple[str, str]],
    held: dict[str, Block],
    col: int | None = None,
) -> None:
    runs: dict[int, int] = {}
    for item in kids.get(parent, ()):
        if col is not None and item.col != col:
            continue
        b = held.get(item.ref) if item.type == "synced" else item  # a synced block gives way to its source
        if b is None or b.type == "view":
            continue
        if b.type != "number":
            runs = {}
        if b.type == "toggle":
            out.append(
                ("toggle", f"<details{' open' if b.open else ''}>\n<summary>{inline_to_markdown(b.text)}</summary>")
            )
            _emit(kids, b.id, out, held)
            out.append(("toggle", "</details>"))
        elif b.type == "columns":
            out.append(("columns", COLUMNS_OPEN))
            for n in range(b.cols):
                if n:
                    out.append(("columns", COLUMN_NEXT))
                _emit(kids, b.id, out, held, n)
            out.append(("columns", COLUMNS_CLOSE))
        else:
            out.append((b.type, _text(b, runs)))


def blocks_to_markdown(blocks: Iterable[Block], sources: Mapping[str, Iterable[Block]] | None = None) -> str:
    """The document as markdown (task, callout, toggle, table, image and columns forms; see the module doc).
    `sources` are the blocks of other documents that synced blocks point at (as given to `BlockEditor`)."""
    items = tuple(blocks)
    extra = tuple(b for part in (sources or {}).values() for b in part)
    held = {b.id: b for b in (*items, *extra)}
    pieces: list[tuple[str, str]] = []
    _emit(children((*items, *(b for b in extra if b.parent))), "", pieces, held)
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


def _structure(line: str, stack: list[dict[str, Any]], out: list[Block], new: str) -> bool:
    """A line that opens or closes a toggle or the columns: handles it (returns `True`) or leaves it to the reader."""
    text = line.strip()
    top = stack[-1] if stack else None
    if text == "</details>" and top and top["kind"] == "toggle":
        stack.pop()
    elif text == COLUMNS_OPEN:
        stack.append({"id": new, "kind": "columns", "col": 0, "at": len(out)})
        out.append(Block(new, "columns", **_where(top)))
    elif text == COLUMN_NEXT and top and top["kind"] == "columns":
        top["col"] = min(top["col"] + 1, max(COLUMN_COUNTS) - 1)
    elif text == COLUMNS_CLOSE and top and top["kind"] == "columns":
        stack.pop()
        cols = min(max(top["col"] + 1, min(COLUMN_COUNTS)), max(COLUMN_COUNTS))
        out[top["at"]] = replace(out[top["at"]], cols=cols)
    else:
        return False
    return True


def _where(top: dict[str, Any] | None) -> dict[str, Any]:
    """`parent` (and `col`) for a block read inside the open toggle or column `top`."""
    if not top:
        return {"parent": ""}
    return {"parent": top["id"], "col": top["col"] if top["kind"] == "columns" else 0}


def markdown_to_blocks(text: str) -> tuple[Block, ...]:
    """Read the markdown that `blocks_to_markdown` writes (and similar): one line, one block; a ``` or ~~~ fence becomes
    code, a `<details>` a toggle with the blocks up to its `</details>`, the column comments columns and a GFM table
    a table."""
    lines = text.replace("\r\n", "\n").split("\n")
    out: list[Block] = []
    stack: list[dict[str, Any]] = []  # the open toggles and columns
    i = 0
    while i < len(lines):
        line, i = lines[i], i + 1
        new = f"b{len(out) + 1}"
        where = _where(stack[-1] if stack else None)
        if not line.strip() or _structure(line, stack, out, new):
            continue
        if m := _DETAILS.match(line.strip()):
            title = _SUMMARY.match(lines[i].strip()) if i < len(lines) else None
            i += bool(title)
            out.append(
                Block(
                    new, "toggle", inline_from_markdown(title["title"]) if title else "", open=bool(m["open"]), **where
                )
            )
            stack.append({"id": new, "kind": "toggle", "col": 0, "at": len(out) - 1})
        elif (m := FENCE.match(line)) and not m["indent"]:
            mark = m["mark"]
            end = next(
                (n for n in range(i, len(lines)) if lines[n].startswith(mark) and closes_fence(mark, lines[n])),
                len(lines),
            )
            out.append(Block(new, "code", "\n".join(lines[i:end]), language=_language(line[len(mark) :]), **where))
            i = end + 1
        elif line.lstrip().startswith("|") and i < len(lines) and _SEPARATOR.match(lines[i].strip()):
            block, i = _read_table(lines, i - 1, new, where["parent"])
            out.append(replace(block, col=where.get("col", 0)))
        else:
            out.append(replace(_line_block(new, line, where["parent"]), col=where.get("col", 0)))
    return clean_blocks(out)


def _language(info: str) -> str:
    """The first word after a fence, when it can be a language."""
    word = next(iter(info.split()), "")
    return word if LANGUAGE.fullmatch(word) else ""


def _line_block(new: str, line: str, parent: str) -> Block:
    if re.fullmatch(r"-{3,}", line.strip()):
        return Block(new, "divider", parent=parent)
    if m := _EQUATION.match(line.strip()):
        return Block(new, "equation", m["tex"], parent=parent)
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
