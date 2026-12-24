"""BlockEditor: block-based text editor (text, headings, lists, task, quote, code, callout, divider, toggle, table,
image and columns).

The text of each block goes back and forth as restricted inline markdown (bold, italic, strike, code, link, text colour,
page link and mention): never HTML. A link only becomes a link on the page with http, https or mailto; any other
(`javascript:`, relative) stays as text. The document model is in `model.py`, the marks in `inline.py` and
the markdown in `markdown.py`.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from functools import wraps
from secrets import token_hex
from typing import Any

from ...effects.page import send
from ...icons import icon_svg
from ...l10n import pick
from ...tree import Node, bind
from ..chat.llm import _entries
from ..groups import _css_length
from ..markdown import highlight, render_markdown
from ..overlay import MenuItem, _clean_query
from ..pdf_view import _ICONS as PDF_ICONS
from .actions import AppEntries
from .inline import REF, TONES
from .markdown import blocks_to_markdown, markdown_to_blocks
from .media import (
    MAX_DESCRIPTION,
    MAX_FILE_SIZE,
    MAX_HELD_SRC,
    MAX_IMAGE_BYTES,
    MAX_MEDIA_SRC,
    MAX_NAME,
    MAX_SRC,
    media_urls,
)
from .model import (
    BLOCK_FIELDS,
    BLOCK_TYPES,
    COLUMN_COUNTS,
    CONTAINERS,
    LISTS,
    MAX_BLOCKS,
    MAX_CELL,
    MAX_DEPTH,
    MAX_ID,
    MAX_INDENT,
    MAX_ROWS,
    MAX_TABLE_COLS,
    MAX_TEXT,
    WIDTHS,
    Block,
    BlockType,
    block_json,
    block_links,
    block_outline,
    clean_blocks,
)
from .wire import BlockChange, Removed, changes_cleaner, page_cleaner, source_cleaner

type Handler = Callable[..., Any]

__all__ = [
    "BLOCK_FIELDS",
    "BLOCK_TYPES",
    "COLUMN_COUNTS",
    "LISTS",
    "MAX_BLOCKS",
    "MAX_CELL",
    "MAX_DEPTH",
    "MAX_DESCRIPTION",
    "MAX_FILE_SIZE",
    "MAX_HELD_SRC",
    "MAX_ID",
    "MAX_IMAGE_BYTES",
    "MAX_INDENT",
    "MAX_MEDIA_SRC",
    "MAX_NAME",
    "MAX_PREVIEW",
    "MAX_ROWS",
    "MAX_SRC",
    "MAX_TABLE_COLS",
    "MAX_TEXT",
    "TONES",
    "WIDTHS",
    "Block",
    "BlockChange",
    "BlockEditor",
    "BlockType",
    "block_links",
    "block_outline",
    "blocks_to_markdown",
    "markdown_to_blocks",
]
FILE_TYPES = ("file", "pdf")  # blocks `on_open` can open
FILE_ICONS = (  # the icons a file card picks from, by the type of the file
    "file",
    "file-text",
    "file-image",
    "file-audio",
    "file-video",
    "file-archive",
    "file-code",
    "file-spreadsheet",
    "external-link",
)
MAX_PICKS = 200  # pages or people listed in the `[[` and `@` lists
MAX_PREVIEW = 1_000  # characters of the Markdown of a page preview
ECHO_FREE_MAX = 8  # blocks of a change the page sent that Python does not send back (see `_page_holds`)
MAX_SOURCES = 200  # blocks from other documents a document may show as synced
MAX_LINK_TITLE = 500  # characters of the text of a link `on_create_link` makes
CLIP_TOKEN = token_hex(8)  # marks the blocks copied in this app: a web page can write the same clipboard type


def _picks(items: Iterable[Any] | None, owner: str) -> list[dict[str, Any]] | None:
    """The entries of a `[[` or `@` list; an id must be one a mark can hold."""
    entries = _entries(() if items is None else items, owner, MAX_PICKS, path=True)
    if bad := next((e["name"] for e in entries if not REF.fullmatch(e["name"])), None):
        raise ValueError(f"{owner}: {bad!r} cannot be linked (letters, digits and . _ - : / @ + ~ only)")
    return entries or None


def _bare(data: Any) -> Any:
    """A change without its name `n`."""
    return {k: v for k, v in data.items() if k != "n"} if isinstance(data, dict) else data


def _clean_page(data: object, linked: tuple[str, ...]) -> str:
    """A page id the page asks to open: only one the document links to."""
    if not isinstance(data, str) or data not in linked:
        raise ValueError("not a page this document links to")
    return data


def _clean_new_page(data: object) -> str:
    """The text a new page is made from: the query, never blank."""
    query = _clean_query(data)
    if not query.strip():
        raise ValueError("a new page needs a title")
    return query


def _created(handler: Handler, key: Any) -> Handler:
    """`on_create_link`: runs the app's handler, then sends the page the link to insert: the page id the handler
    returns, or `(id, title)`; `None` inserts nothing."""

    @wraps(handler)
    def run(state: Any, query: str) -> None:
        made = handler(state, query)
        if made is None:
            return
        page, title = (made, query) if isinstance(made, str) else made
        if not REF.fullmatch(page) or not title.strip() or len(title) > MAX_LINK_TITLE:
            raise ValueError("on_create_link returns the id of the new page, or (id, title), both text a link can hold")
        send(key, "link", {"page": page, "title": title})

    return run


def block_goto(key: str | int, block_id: str) -> None:
    """Scroll the `BlockEditor(key=...)` to the block `block_id` and focus it. It leaves a focus root that hides the
    block and opens the toggles above it. An id the document does not hold does nothing. Straight to the page, no
    `State`: only works inside a handler."""
    if not isinstance(block_id, str) or not 0 < len(block_id) <= MAX_ID:
        raise ValueError(f"block_goto: block_id must be a text of 1 to {MAX_ID} characters, got {block_id!r}")
    send(key, "goto", block_id)


def _root(root: object, items: tuple[Block, ...]) -> str | None:
    """The block the editor focuses on: a toggle or columns block of the document; any other id shows everything."""
    if root is not None and not isinstance(root, str):
        raise ValueError("BlockEditor root: the id of a block, or None")
    return root if any(b.id == root and b.type in CONTAINERS for b in items) else None


def _clean_open(data: object, items: tuple[Block, ...]) -> str:
    """The id of a file or pdf block the page asks to open: only one the document holds now."""
    if not isinstance(data, str) or not any(b.id == data and b.type in FILE_TYPES and b.src for b in items):
        raise ValueError("not a file this document holds")
    return data


def _clean_focus(data: object, items: tuple[Block, ...]) -> str | None:
    """The block the page wants to focus on (`None` for the whole document): a toggle or columns the document holds."""
    if data is None:
        return None
    if not isinstance(data, str) or not any(b.id == data and b.type in CONTAINERS for b in items):
        raise ValueError("not a toggle or columns block this document holds")
    return data


def _previews(previews: Mapping[str, str] | None, linked: tuple[str, ...]) -> dict[str, str] | None:
    """The preview of each linked page as HTML (Markdown text in, `render_markdown`): ids the document does not link
    to are dropped, so the page never has a preview for them."""
    out = {}
    for page_id, text in (previews or {}).items():
        if not isinstance(page_id, str) or not isinstance(text, str):
            raise ValueError("BlockEditor previews: page id and Markdown text, both strings")
        if page_id in linked:
            out[page_id] = render_markdown(text[:MAX_PREVIEW])
    return out or None


def _sources(sources: Mapping[str, Iterable[Block]] | None, items: tuple[Block, ...]) -> dict[str, tuple[Block, ...]]:
    """The source subtrees of other documents, by the id of their top block: the first level is that block (no
    `parent`) and everything else sits inside it. The id is not one of the document's, and no source holds a synced
    block."""
    held = {b.id for b in items}
    out = {}
    if len(sources or {}) > MAX_SOURCES:
        raise ValueError(f"BlockEditor sources: at most {MAX_SOURCES}")
    for key, part in (sources or {}).items():
        blocks = clean_blocks(tuple(part))
        if [b.id for b in blocks if not b.parent] != [key] or key in held or any(b.type == "synced" for b in blocks):
            raise ValueError(f"BlockEditor sources: {key!r} is the id of a top block, not in the document, no synced")
        if blocks[0].type == "view":
            raise ValueError(f"BlockEditor sources: {key!r} is a view, which has no synced copy")
        out[key] = blocks
    return out


def _abilities(
    on_page_query: Handler | None,
    on_mention_query: Handler | None,
    on_open_page: Handler | None,
    on_create_link: Handler | None,
    on_open: Handler | None,
) -> dict[str, bool | None]:
    """The props that tell the page what the app listens to."""
    return {
        "search_pages": bool(on_page_query) or None,
        "search_mentions": bool(on_mention_query) or None,
        "opens_pages": bool(on_open_page) or None,
        "creates_pages": bool(on_create_link) or None,
        "opens_files": bool(on_open) or None,
    }


def _highlighted(items: tuple[Block, ...]) -> dict[str, list[str]]:
    """The code blocks as the page colours them: the text and its HTML, by id."""
    return {b.id: [b.text, highlight(b.text, b.language)] for b in items if b.type == "code"}


def _sources_json(held: dict[str, tuple[Block, ...]]) -> dict[str, list[dict[str, Any]]] | None:
    return {k: [block_json(b) for b in v] for k, v in held.items()} or None


class BlockEditor(Node):
    """Block-based text editor: each paragraph is a block (heading, list, task, quote, code, callout, divider, toggle,
    table, image or columns).

    `BlockEditor(Dash.doc)` with `doc: tuple[Block, ...]` in state writes on its own; with a value, `on_change(state,
    blocks)` receives the new tuple, already validated (known types, unique ids, sizes, marks); anything invalid raises
    ValueError. Type `/` in an empty block to pick the type, or use the markdown shortcuts (`# `, `- `, `1. `, `[] `,
    `> `, three backticks, `---`). The handle on the left drags the block; Alt+arrows also move it; Delete on the
    handle removes it. Esc then Tab leave the editor. Ctrl+Z undoes and Ctrl+Shift+Z or Ctrl+Y redoes, over text and
    blocks alike (200 steps); a document that changes from Python starts a new history. Selecting text shows a bar:
    bold, italic, strike, code, colour and link (Ctrl+B, Ctrl+I, Ctrl+E for code, Ctrl+K for a link). `readonly=True`
    only displays.

    A pasted web page or document becomes blocks: its headings, lists, tasks, quotes, code, tables and paragraphs, with
    the marks and the http, https and mailto links. Several lines of plain text make a paragraph each. Ctrl+Shift+V
    pastes only the text. No HTML gets into the document, and a picture comes in as a link. A pasted link to a page or a
    person stays only when the document, `pages=` or `mentions=` has it, or it was copied from an editor in this window.
    A range of a spreadsheet pasted in a table cell fills the cells from there on.

    Blocks of other types: a toggle (Tab puts a block inside the one above, Shift+Tab takes it out), a table (Tab moves
    between cells), an image (paste or drop one; `MAX_IMAGE_BYTES`, about 640 KB so it fits a web request; over it a
    toast and nothing is added) and columns of 2 to 4.

    `pages` and `mentions` fill the lists that `[[` and `@` open, as `"id"`, `(id, description)` or `(id,
    description, icon)` with no spaces in the id; a page is shown by its description when it has one. Picking stores a
    `[title](page:id)` or `[@id](mention:id)` mark. `on_page_query(state, text)` and `on_mention_query(state, text)`
    receive what follows `[[` or `@` (after a pause) so the app can search and update the lists, which the page then
    does not filter. `on_open_page(state, page_id)` runs when a page link is clicked, only for an id the document
    links to; the id comes from the page, so look it up and never use it as a path. `previews` maps a page id to the
    Markdown of a short preview (`blocks_to_markdown(doc)` of that page, cut to `MAX_PREVIEW` characters):
    hovering or focusing a link to that page shows it in a card after a short pause, Esc closes it, and ids the document
    does not link to are ignored. `block_links(blocks)` and `block_outline(blocks)` read a document for backlinks and an
    outline.

    A `synced` block (`Block(id, "synced", ref=source_id)`) shows its source block, and what is inside it, in place,
    with a thin outline and a "Synced" chip on hover; typing, ticking a task or opening a toggle there edits the
    source (the page sends the change on the source id, so `on_blocks` reports the source). Blocks are added, removed
    or moved at the source only; blocks pasted in a copy go under it. The page makes one only from the block menu
    ("Copy and sync"). When its source is gone it shows "Source removed". `sources={block_id: [Block, ...]}` supplies
    sources from other documents (the top block, then what is inside it); edits to them go to `on_source(state,
    source_id, changes)` (a list of `BlockChange`) and never change this document. The app keeps the source and passes
    it again. A copy leaves out the view blocks of its source.

    `actions=[MenuItem("Open as page", key="open"), ...]` adds the app's entries to the block menu, after the built-in
    ones, when one block is selected; `on_action(state, block_id, key)` gets the block id and the item's `key=` (or its
    index), like `Tree(actions=...)`.

    `group_actions=[MenuItem("Merge", key="merge"), ...]` adds entries to the same menu when several blocks are
    selected; `on_group_action(state, block_ids, key)` gets a tuple with every selected id (what is inside a selected
    toggle too), in the order of the document.

    `text_actions=[MenuItem("Rewrite", key="rewrite", icon="sparkles"), ...]` adds buttons to the bar over selected
    text, after the link. `on_text_action(state, block_id, start, end, key)` gets the selection as offsets in the
    `text` of the block, so `block.text[start:end]` is what was selected, marks included. A selection that cuts a mark
    (half of a bold word and what follows) is widened to the whole mark: replacing that piece never breaks one.

    `slash=[MenuItem("Insert chart", key="chart"), ...]` adds the app's entries to the list `/` opens, after the block
    types. Picking one removes the `/search` from the block and calls `on_slash(state, block_id, key)`; the app then
    changes the document as it wants (the block keeps its type and the text that followed the cursor).

    A `view` block (`Block("c1", "view")`) holds a component of the app between the text blocks: the child after
    `blocks` (or in the `with` block) whose `key=` is the id of the block, as in `BlockEditor(s.doc, *(chart(b) for b
    in s.doc if b.type == "view"), on_change=...)` where `chart(b)` passes `key=b.id`. Events inside it are its own. The
    page moves and removes a view block; only Python makes one, and it is never copied or written to Markdown.
    """

    kind = "block_editor"

    def __init__(
        self,
        blocks: Any,
        *views: Any,
        on_change: Handler | None = None,
        placeholder: str | None = None,
        readonly: bool = False,
        pages: Iterable[Any] | None = None,
        mentions: Iterable[Any] | None = None,
        on_page_query: Handler | None = None,
        on_mention_query: Handler | None = None,
        on_open_page: Handler | None = None,
        on_create_link: Handler | None = None,
        on_open: Handler | None = None,
        on_blocks: Handler | None = None,
        root: str | None = None,
        on_root: Handler | None = None,
        previews: Mapping[str, str] | None = None,
        sources: Mapping[str, Iterable[Block]] | None = None,
        on_source: Handler | None = None,
        gutter: float | str | None = None,
        actions: Iterable[MenuItem] | None = None,
        on_action: Handler | None = None,
        slash: Iterable[MenuItem] | None = None,
        on_slash: Handler | None = None,
        group_actions: Iterable[MenuItem] | None = None,
        on_group_action: Handler | None = None,
        text_actions: Iterable[MenuItem] | None = None,
        on_text_action: Handler | None = None,
        **props: Any,
    ) -> None:
        entries = AppEntries(
            actions=(actions, on_action),
            slash=(slash, on_slash),
            group_actions=(group_actions, on_group_action),
            text_actions=(text_actions, on_text_action),
        )
        if on_create_link and props.get("key") is None:
            raise ValueError("BlockEditor: on_create_link needs key=, the page uses it to get the new link")
        if gutter is not None:
            props["css"] = {**props.get("css", {}), "--blocks-gutter": _css_length(gutter, "BlockEditor: gutter")}
        current, setter = bind(blocks, kind="BlockEditor")
        items = clean_blocks(current)
        held = _sources(sources, items)
        links = block_links(items)
        super().__init__(
            *views,
            blocks=[block_json(b) for b in items],
            hl=_highlighted(items),
            placeholder=pick(placeholder, "blocks.placeholder"),
            readonly=readonly or None,
            pages=_picks(pages, "BlockEditor pages"),
            mentions=_picks(mentions, "BlockEditor mentions"),
            **_abilities(on_page_query, on_mention_query, on_open_page, on_create_link, on_open),
            root=_root(root, items),
            icons={name: icon_svg(name) for name in FILE_ICONS},
            pdf_icons={name: icon_svg(icon) for name, icon in PDF_ICONS.items()},
            media=media_urls(items) or None,
            max_src=MAX_MEDIA_SRC,
            previews=_previews(previews, links),
            sources=_sources_json(held),
            clip=CLIP_TOKEN,
            max_indent=MAX_INDENT,
            max_blocks=MAX_BLOCKS,
            max_text=MAX_TEXT,
            max_rows=MAX_ROWS,
            max_cols=MAX_TABLE_COLS,
            max_cell=MAX_CELL,
            max_depth=MAX_DEPTH,
            max_image=MAX_IMAGE_BYTES,
            tones=TONES,
            grip_icon=icon_svg("grip-vertical"),
            plus_icon=icon_svg("plus"),
            chevron_icon=icon_svg("chevron-right"),
            **entries.props(),
            **props,
        )
        self._check_views()
        self._removed = Removed(items)
        self._took: str | None = None  # the last change of the page that arrived
        self.on("page_query", on_page_query, clean=_clean_query)
        self.on("mention_query", on_mention_query, clean=_clean_query)
        self.on("open_page", on_open_page, clean=lambda data: _clean_page(data, links))
        self.on("create_link", _created(on_create_link, self.key) if on_create_link else None, clean=_clean_new_page)
        self.on("open", on_open, clean=lambda data: _clean_open(data, items))
        self.on("root", on_root, clean=lambda data: _clean_focus(data, items))
        if not readonly:
            entries.listen(self, items)
            self._on_edits(items, held, on_change or setter, on_blocks, on_source)

    def _on_edits(
        self,
        items: tuple[Block, ...],
        held: dict[str, tuple[Block, ...]],
        on_change: Handler | None,
        on_blocks: Handler | None,
        on_source: Handler | None,
    ) -> None:
        """The events that change a document: this one or a source."""
        clean = page_cleaner(items, held.keys(), self._removed)
        self.on("change", on_change, clean=self._page_holds(clean))
        changes = changes_cleaner(items, held.keys(), self._removed)
        self.on("blocks", on_blocks, clean=lambda data: changes(self._take(data) if on_change is None else _bare(data)))
        source = source_cleaner(held)
        self.on("source", on_source, clean=lambda data: source(self._take(data)))

    def follow(self, old: Node) -> None:
        if isinstance(old, BlockEditor):
            self._removed.follow(old._removed)
            self._took = old._took
            # Only a new document or source says what it already counts (before it): typing still sends nothing back.
            new = any(self.props.get(name) != old.props.get(name) for name in ("blocks", "sources"))
            took = self._took if new else old.props.get("took")
            if took is not None:
                self.props = {"took": took, **self.props}

    def __exit__(self, *exc: object) -> None:
        super().__exit__(*exc)
        if exc[0] is None:
            self._check_views()

    def _check_views(self) -> None:
        """Each child goes in the `view` block its `key=` names."""
        held = {b["id"] for b in self.props["blocks"] if b["type"] == "view"}
        if bad := next((c for c in self.children if c.key not in held), None):
            raise ValueError(f"BlockEditor: a child needs the id of a view block as its key=, got key={bad.key!r}")

    def _take(self, data: Any) -> Any:
        """Notes which change of the page this is (`n`), refused or not, and gives the change without it. A document the
        app sends names the last one (`took`), and the page puts the later ones over it (blocks/merge.js)."""
        if isinstance(data, dict) and isinstance(n := data.get("n"), str) and len(n) <= MAX_ID:
            self._took = n
        return _bare(data)

    def _page_holds(self, clean: Callable[[Any], tuple[Block, ...]]) -> Callable[[Any], tuple[Block, ...]]:
        """What the page sends and Python accepts is already on the page: the `blocks` prop of this node becomes that
        document, so the render that follows sends it back only if the app changed it. Only for typing in blocks that
        exist (no `order`, up to `ECHO_FREE_MAX` blocks; the page makes the same test, `BLOCKS_ECHO_FREE_MAX`): a change
        of structure, or of more blocks, goes back whole, which is what tells the page what Python holds (`el._base`
        in blocks/wire.js). Until then the page tells each change against the older base: a few blocks more."""

        def run(data: Any) -> tuple[Block, ...]:
            data = self._take(data)
            merged = clean(data)
            if isinstance(data, dict) and data["order"] is None and len(data["blocks"]) <= ECHO_FREE_MAX:
                self.props["blocks"] = [block_json(b) for b in merged]
            return merged

        return run
