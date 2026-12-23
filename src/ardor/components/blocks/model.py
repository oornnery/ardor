"""The `BlockEditor` document: the `Block` record, its limits and the validation of what the page sends.

Children model: the list stays flat. A block belongs to a `toggle` or `columns` block through `parent` (its id) and,
under `columns`, to one of its columns through `col`. Siblings keep the order they have in the list; where a child
sits in the list otherwise does not matter. A flat list keeps old documents, ids and the diff as they were.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, fields
from types import MappingProxyType
from typing import Any, Literal

from .inline import check_inline, inline_links, inline_plain
from .media import check_media

type BlockType = Literal[
    "paragraph",
    "h1",
    "h2",
    "h3",
    "bullet",
    "number",
    "todo",
    "quote",
    "code",
    "callout",
    "divider",
    "toggle",
    "table",
    "image",
    "columns",
    "file",
    "audio",
    "video",
    "pdf",
    "bookmark",
    "equation",
    "synced",
    "view",
]

BLOCK_TYPES = (
    "paragraph",
    "h1",
    "h2",
    "h3",
    "bullet",
    "number",
    "todo",
    "quote",
    "code",
    "callout",
    "divider",
    "toggle",
    "table",
    "image",
    "columns",
    "file",
    "audio",
    "video",
    "pdf",
    "bookmark",
    "equation",
    "synced",
    "view",
)
MEDIA = ("image", "file", "audio", "video", "pdf", "bookmark")  # blocks that point at something through `src`
LISTS = ("bullet", "number", "todo")
CONTAINERS = ("toggle", "columns")
NO_INLINE = ("code", "divider", "table", "columns", "equation")  # blocks whose `text` is not inline markdown
NO_TEXT = (
    "table",
    "columns",
    "bookmark",
    "file",
    "pdf",
    "synced",
    "view",
)  # blocks that have no `text` (a file shows its `name`)
MAX_BLOCKS = 2_000  # blocks per document
MAX_TEXT = 20_000  # characters per block
MAX_ID = 64  # characters of the id
MAX_INDENT = 2  # indent levels of a list item
MAX_DEPTH = 3  # toggles and columns inside each other
MAX_ROWS = 50  # rows of a table
MAX_TABLE_COLS = 8  # columns of a table
MAX_CELL = 500  # characters of a table cell
COLUMN_COUNTS = (2, 3, 4)  # columns of a `columns` block
WIDTHS = (25, 50, 75, 100)  # image width presets, in percent
_LANGUAGE = re.compile(r"[\w+#.-]{0,32}")


@dataclass(frozen=True, slots=True)
class Block:
    """A `BlockEditor` block. `id` is unique in the document; `text` is inline markdown (code accepts several lines).

    `checked` only applies to `todo`, `language` only to `code` and `indent` (0 to `MAX_INDENT`) only to lists;
    `BLOCK_FIELDS` maps each such field to the types that may set it (a `Block` that sets it on another type raises
    ValueError, except `open`: a block that is not a toggle cannot fold, so `open=True` on it is dropped and the block
    is equal to one built without it).
    `toggle` (`text` is its title, `open` its state) and `columns` (`cols` of 2 to 4) hold other blocks: those name
    them in `parent`, and under `columns` pick the column in `col`. `table` has `rows` of plain text cells (all rows
    the same length; the first is a header when `header`). `image` has `src` (checked like `Image`; empty shows a
    placeholder), `text` as its caption and `width` in percent (25, 50, 75 or 100).

    `file` and `pdf` are cards: `name`, `size` in bytes and `src` (a path, `file:` or an address the app holds; the
    document has no bytes). A `pdf` card has an Open button that shows the file in a `PdfView` (nothing loads until
    then). `audio` and `video` are native players (`src` as for a file; `text` is the caption). The page loads a
    local `src` through `media_url`, so it must be inside a folder of `App(media=[...])`.
    `synced` shows another block (`ref`, its id) and what is inside it at this place; editing it there edits the
    source. The source is a block of the document or one the editor gets in `sources`; a synced block has no `text`,
    cannot point at itself, at one of its ancestors or at another synced block, and a source holds no synced block.
    `bookmark` is a link card: `src` (an http or https address), `name` as its title, `description` and `image`
    (a preview picture); the app fills them, the library never fetches the network. `equation` keeps TeX in `text`.
    `view` is the place of a component of the app: the child of the `BlockEditor` whose `key=` is the id of the block.
    It has no other field, and only Python makes one.
    """

    id: str
    type: BlockType = "paragraph"
    text: str = ""
    checked: bool = False
    language: str = ""
    indent: int = 0
    open: bool = False
    parent: str = ""
    col: int = 0
    cols: int = 2
    rows: tuple[tuple[str, ...], ...] = ()
    header: bool = False
    src: str = ""
    width: int = 100
    name: str = ""
    size: int = 0
    description: str = ""
    image: str = ""
    ref: str = ""

    def __post_init__(self) -> None:
        if self.open is True and self.type != "toggle":
            object.__setattr__(self, "open", False)
        if isinstance(self.rows, list):  # a list of lists is accepted and kept as tuples
            object.__setattr__(self, "rows", tuple(tuple(r) if isinstance(r, list) else r for r in self.rows))
        _check_block(self)


_DEFAULTS = {f.name: f.default for f in fields(Block) if f.name != "id"}
BLOCK_FIELDS = MappingProxyType(  # field -> the only types that may change it from its default
    {
        "checked": ("todo",),
        "language": ("code",),
        "indent": LISTS,
        "open": ("toggle",),
        "cols": ("columns",),
        "rows": ("table",),
        "header": ("table",),
        "src": MEDIA,
        "width": ("image",),
        "name": ("file", "pdf", "bookmark"),
        "size": ("file", "pdf"),
        "description": ("bookmark",),
        "image": ("bookmark",),
        "ref": ("synced",),
    }
)
_ONLY = BLOCK_FIELDS  # the old private name


def _check_block(b: Block) -> None:
    _check_kind(b)
    _check_text(b)
    _check_values(b)
    _check_place(b)
    _check_rows(b)
    check_media(b)
    _check_ref(b)


def _check_kind(b: Block) -> None:
    """The id, the type, and no field that belongs to another type."""
    if not isinstance(b.id, str) or not 0 < len(b.id) <= MAX_ID:
        raise ValueError(f"invalid block id: use a text of 1 to {MAX_ID} characters")
    if b.type not in BLOCK_TYPES:
        raise ValueError(f"unknown block type: {b.type!r}")
    for name, types in BLOCK_FIELDS.items():
        if getattr(b, name) != _DEFAULTS[name] and b.type not in types:
            raise ValueError(f"`{name}` only applies to {', '.join(types)}")


def _check_values(b: Block) -> None:
    if not isinstance(b.checked, bool) or not isinstance(b.open, bool) or not isinstance(b.header, bool):
        raise ValueError("`checked`, `open` and `header` are booleans")
    if not isinstance(b.language, str) or not _LANGUAGE.fullmatch(b.language):
        raise ValueError("invalid `language` (only on code, up to 32 letters, digits or + # . -)")
    if _bad_int(b.indent) or not 0 <= b.indent <= MAX_INDENT:
        raise ValueError(f"indent outside 0 to {MAX_INDENT}")


def _check_place(b: Block) -> None:
    """Where the block sits among the others and how wide it is."""
    if _bad_int(b.cols) or b.cols not in COLUMN_COUNTS:
        raise ValueError(f"`cols` is one of {COLUMN_COUNTS}")
    if _bad_int(b.col) or not 0 <= b.col < max(COLUMN_COUNTS) or (b.col and not b.parent):
        raise ValueError("invalid `col`")
    if not isinstance(b.parent, str) or len(b.parent) > MAX_ID or b.parent == b.id:
        raise ValueError("invalid `parent`")
    if _bad_int(b.width) or b.width not in WIDTHS:
        raise ValueError(f"`width` is one of {WIDTHS}")


def _check_ref(b: Block) -> None:
    if not isinstance(b.ref, str) or len(b.ref) > MAX_ID or (b.type == "synced" and not b.ref):
        raise ValueError(f"a synced block has a `ref`: the id of its source (1 to {MAX_ID} characters)")
    if b.ref == b.id:
        raise ValueError("a synced block cannot point at itself")


def _bad_int(value: object) -> bool:
    return isinstance(value, bool) or not isinstance(value, int)


def _check_text(b: Block) -> None:
    if not isinstance(b.text, str) or len(b.text) > MAX_TEXT:
        raise ValueError(f"invalid block text (at most {MAX_TEXT} characters)")
    if b.type != "code" and "\n" in b.text:
        raise ValueError("only the code block has several lines")
    if b.text and b.type in NO_TEXT:
        raise ValueError(f"a {b.type} has no `text`")
    if b.type not in NO_INLINE:
        check_inline(b.text)


def _check_rows(b: Block) -> None:
    if b.type != "table":
        return
    rows = b.rows
    if not isinstance(rows, tuple) or not 1 <= len(rows) <= MAX_ROWS:
        raise ValueError(f"a table has 1 to {MAX_ROWS} rows")
    if (
        not all(isinstance(r, tuple) and len(r) == len(rows[0]) for r in rows)
        or not 1 <= len(rows[0]) <= MAX_TABLE_COLS
    ):
        raise ValueError(f"the rows of a table have the same length, 1 to {MAX_TABLE_COLS} cells")
    if not all(isinstance(c, str) and len(c) <= MAX_CELL and "\n" not in c for r in rows for c in r):
        raise ValueError(f"a cell is one line of at most {MAX_CELL} characters")


def clean_blocks(data: object) -> tuple[Block, ...]:
    """Validate the list that comes from the page (dicts) and return the `Block`s; any defect raises ValueError."""
    if not isinstance(data, (list, tuple)) or len(data) > MAX_BLOCKS:
        raise ValueError(f"blocks are a list of up to {MAX_BLOCKS}")
    out = tuple(b if isinstance(b, Block) else _from_dict(b) for b in data)
    if len({b.id for b in out}) != len(out):
        raise ValueError("duplicate block ids")
    check_tree({b.id: b for b in out})
    return out


def check_tree(by_id: dict[str, Block]) -> None:
    for b in by_id.values():
        parent = by_id.get(b.parent) if b.parent else None
        if b.parent and (parent is None or parent.type not in CONTAINERS):
            raise ValueError("`parent` is the id of a toggle or columns block")
        if parent and b.col >= (parent.cols if parent.type == "columns" else 1):
            raise ValueError("`col` is outside the columns of the parent")
    for b in by_id.values():
        node, depth = b, 0
        while node.parent:
            node, depth = by_id[node.parent], depth + 1
            if depth > MAX_DEPTH:
                raise ValueError(f"blocks nest up to {MAX_DEPTH} levels")
    _check_synced(by_id)


def _check_synced(by_id: dict[str, Block]) -> None:
    """A source is a block that is not synced and holds no synced block, and not an ancestor of its copy. A source that
    is gone (or lives in `sources`) is fine: the page shows a placeholder."""
    kids = children(tuple(by_id.values()))

    def has_synced(b: Block) -> bool:
        return b.type == "synced" or any(has_synced(k) for k in kids.get(b.id, ()))

    for b in by_id.values():
        target = by_id.get(b.ref) if b.type == "synced" else None
        if target is None:
            continue
        if target.type == "view":
            raise ValueError("a synced block cannot point at a view")
        node = b
        while node.parent:
            node = by_id[node.parent]
            if node is target:
                raise ValueError("a synced block cannot point at one of its ancestors")
        if has_synced(target):
            raise ValueError("a synced block points at a block that holds no synced block (no chains)")


def _from_dict(item: object) -> Block:
    if not isinstance(item, dict) or not item.keys() <= {f.name for f in fields(Block)}:
        raise ValueError("invalid block")
    try:
        return Block(**item)
    except TypeError as exc:  # missing field (e.g. no `id`)
        raise ValueError("invalid block") from exc


def block_json(b: Block) -> dict[str, Any]:
    """What goes to the page: `id`, `type` and every field that is not its default."""
    return {"id": b.id, "type": b.type} | {
        k: v for k, d in _DEFAULTS.items() if k != "type" and (v := getattr(b, k)) != d
    }


def children(blocks: tuple[Block, ...]) -> dict[str, list[Block]]:
    """The blocks by `parent` (`""` is the top level), each list in document order and, in columns, by column."""
    out: dict[str, list[Block]] = {}
    for b in sorted(blocks, key=lambda x: x.col):  # stable: the list order stays within a column
        out.setdefault(b.parent, []).append(b)
    return out


def ordered(blocks: tuple[Block, ...]) -> list[Block]:
    """The blocks as read top to bottom: each container followed by its children (columns by column)."""
    kids, out = children(blocks), []

    def walk(parent: str) -> None:
        for b in kids.get(parent, ()):
            out.append(b)
            walk(b.id)

    walk("")
    return out


def block_links(blocks: tuple[Block, ...]) -> tuple[str, ...]:
    """The page ids a document links to (`[[page]]` marks), in reading order, each once."""
    seen: dict[str, None] = {}
    for b in ordered(blocks):
        if b.type not in NO_INLINE:
            seen.update(dict.fromkeys(inline_links(b.text)))
    return tuple(seen)


def block_outline(blocks: tuple[Block, ...]) -> tuple[tuple[int, str, str], ...]:
    """The headings in reading order as `(level, text, block_id)`; the text has no marks."""
    return tuple((int(b.type[1]), inline_plain(b.text), b.id) for b in ordered(blocks) if b.type in ("h1", "h2", "h3"))
