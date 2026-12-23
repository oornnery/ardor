"""The BlockEditor page."""

from __future__ import annotations

from ardor import (
    Badge,
    BarChart,
    Block,
    BlockEditor,
    Button,
    Code,
    Column,
    MenuItem,
    Row,
    Text,
    block_links,
    block_outline,
)

from ...components import demo, page
from ...registry import docs
from .samples import PEOPLE, TITLES
from .state import BlocksState

SMALL = (Block("a", "paragraph", "Read only: nothing here changes."), Block("b", "bullet", "Item"))
SALES = [("Jan", 42), ("Feb", 58), ("Mar", 51), ("Apr", 73)]


def words(blocks: tuple[Block, ...]) -> int:
    return sum(len(b.text.split()) for b in blocks if b.type != "divider")


def blocks_basic(s):
    with Row(gap=2, align="center"):
        yield Badge(f"{len(s.blocks.doc)} blocks", tone="secondary")
        yield Badge(f"{words(s.blocks.doc)} words", tone="secondary")
        yield Text(f"{s.blocks.changes} edits", muted=True, size="sm")
        yield Button("Export markdown", variant="outline", size="sm", on_click=BlocksState.export)
    yield BlockEditor(s.blocks.doc, on_change=BlocksState.edited, key="editor")
    if s.blocks.markdown:
        yield Code(s.blocks.markdown, lang="markdown")


def blocks_notes(s):
    n = s.blocks
    yield BlockEditor(
        n.notes,
        pages=n.shown_pages,
        mentions=PEOPLE,
        on_change=BlocksState.noted,
        on_page_query=BlocksState.find_page,
        on_open_page=BlocksState.open_page,
        on_create_link=BlocksState.create_page,
        key="notes",
    )
    with Row(gap=6, align="start"):
        with Column(gap=1):
            yield Text("Outline", weight="medium", size="sm")
            for level, title, _ in block_outline(n.notes):
                yield Row(Badge(f"H{level}", tone="secondary"), Text(title, size="sm"), gap=2, align="center")
        with Column(gap=1):
            yield Text("Links to", weight="medium", size="sm")
            with Row(gap=1, wrap=True):
                for page_id in block_links(n.notes):
                    yield Badge(TITLES.get(page_id, page_id), tone="outline")
            yield Text(f"Opened: {n.opened or 'nothing yet'}", muted=True, size="sm")


def blocks_files(s):
    yield BlockEditor(s.blocks.files, on_change=BlocksState.filed, on_open=BlocksState.file_open, key="files")
    yield Text(f"Opened: {s.blocks.file_opened or 'nothing yet'}", muted=True, size="sm")


def blocks_events(s):
    yield BlockEditor(s.blocks.stored, on_change=BlocksState.stored_edit, on_blocks=BlocksState.persist, key="stored")
    with Row(gap=1, wrap=True):
        yield Text("Last changes:", muted=True, size="sm")
        for entry in s.blocks.log or ("none yet",):
            yield Badge(entry, tone="outline")


def blocks_focus(s):
    yield BlockEditor(s.blocks.zoom, root=s.blocks.root, on_change=BlocksState.zoomed, on_root=BlocksState.focus)
    yield Text(f"Focused on: {s.blocks.root or 'the whole document'}", muted=True, size="sm")


def blocks_views(s):
    charts = [BarChart(SALES, label="Sales", key=b.id) for b in s.blocks.report if b.type == "view"]
    yield BlockEditor(
        s.blocks.report,
        *charts,
        on_change=BlocksState.reported,
        slash=[MenuItem("Insert chart", key="chart", icon="chart-column")],
        on_slash=BlocksState.insert_chart,
        actions=[MenuItem("Move to top", key="top", icon="arrow-up")],
        on_action=BlocksState.move_to_top,
        key="report",
    )


def blocks_selection(s):
    yield BlockEditor(
        s.blocks.review,
        on_change=BlocksState.reviewed,
        group_actions=[MenuItem("Merge the lines", key="merge", icon="combine")],
        on_group_action=BlocksState.merge,
        text_actions=[MenuItem("Quote below", key="quote", icon="quote")],
        on_text_action=BlocksState.quote,
        key="review",
    )


def blocks_synced(s):
    yield BlockEditor(
        s.blocks.synced,
        sources={"shared": s.blocks.shared},
        on_change=BlocksState.synced_edit,
        on_source=BlocksState.source_edit,
        key="synced",
    )
    yield Text("The other document, which owns the last block above:", muted=True, size="sm")
    yield BlockEditor(s.blocks.shared, on_change=BlocksState.shared_edit, key="shared")
    yield Text(f"Source edit: {s.blocks.source_log or 'none yet'}", muted=True, size="sm")


def blocks_bound(s):
    yield BlockEditor(BlocksState.doc, placeholder="Write here…")


def blocks_readonly(s):
    yield BlockEditor(SMALL, readonly=True)


@docs("blocks", "BlockEditor")
def block_editor(s):
    yield page(
        "BlockEditor",
        "A block-based text editor: each paragraph is a block. Enter creates the next one, Backspace at the start "
        "turns it back into a paragraph and then merges with the one above, the arrows move between blocks, `/` "
        "opens the type menu and the handle on the left drags (or Alt+arrows). Esc selects the block; Shift+click, "
        "Shift+Arrow past the edge, a rectangle dragged in the margin and Ctrl+A twice select several. With a "
        "selection: Delete removes, Ctrl+D duplicates, Ctrl+C, Ctrl+X and Ctrl+V copy, cut and paste (Markdown as "
        "text and the blocks themselves for another editor), Tab indents, Alt+arrows and the handle move them, and "
        "the handle menu (also Ctrl+/) turns them into another type, colours or removes them. "
        "Ctrl+Z undoes and Ctrl+Shift+Z or Ctrl+Y redoes, over text and blocks alike. "
        "A pasted web page or document becomes blocks, several lines of text become a paragraph each, and "
        "Ctrl+Shift+V pastes only the text. "
        "`BLOCK_FIELDS` maps each optional field of `Block` to the types that may set it.",
        demo(
            blocks_basic,
            "Default",
            "`on_change(state, blocks)` gets the new, validated tuple; the count and the markdown come from the state.",
        ),
        demo(
            blocks_notes,
            "Notes page",
            "A toggle, a table, an image and columns, with formatted text, a `[[` page link and an `@` mention: "
            "type `[[` or `@`, select text for the bar (bold, italic, underline, strike, highlight, code, colour, "
            "link), "
            "press `/` for the blocks. Pages show a muted `path`, and typing a title nobody has adds a "
            '"Create" row that runs `on_create_link`. The outline and the links under the editor come from '
            "`block_outline` and `block_links`; clicking a page link runs `on_open_page`.",
            width=44,
        ),
        demo(
            blocks_files,
            "Files, media, bookmark and equation",
            "`file` and `pdf` are cards (name, size, icon by type) that run `on_open(state, block_id)`; the app gives "
            "the path and the document holds no bytes. `audio` and `video` are native players, `bookmark` is a link "
            "card the app fills (title, description, image) and `equation` keeps TeX in `text` and draws it as "
            "MathML for the common subset (fractions, roots, scripts, Greek, operators); other TeX shows as source. "
            "A `pdf` card has an Open button that shows the file in a `PdfView` (nothing loads until then); a local "
            "`src` of a `pdf`, `audio` or `video` must be inside `App(media=[...])`.",
            width=44,
        ),
        demo(
            blocks_events,
            "Per-block events",
            "`on_blocks(state, changes)` gets a `BlockChange(kind, id, block, index)` for each block that was added, "
            "updated, removed or moved: type in the editor and the list below shows only what you touched.",
            width=44,
        ),
        demo(
            blocks_focus,
            "Focus on a block",
            "`root=` shows only that toggle or columns block with what is inside it, under a breadcrumb that goes "
            "back up. Pick a toggle with its handle, then choose Focus in the menu: `on_root(state, id)` runs, and "
            "with `None` when the breadcrumb returns to the document.",
            width=44,
        ),
        demo(
            blocks_views,
            "App components and menu entries",
            "A `view` block shows the child whose `key=` is its id. `slash=` adds entries to the `/` list and "
            "`actions=` to the handle menu; both handlers get `(state, block_id, key)` and change the document. "
            "Only the app makes a view: here Insert chart does.",
            width=44,
        ),
        demo(
            blocks_selection,
            "Actions on a selection",
            "`group_actions=` shows in the handle menu when several blocks are selected (Esc, then Shift+Arrow, then "
            "Ctrl+/) and `text_actions=` in the bar over selected text. The handlers get "
            "`(state, block_ids, key)` and `(state, block_id, start, end, key)`; `block.text[start:end]` is the "
            "selected piece.",
            width=44,
        ),
        demo(
            blocks_synced,
            "Synced blocks",
            "A `synced` block shows its source (here the toggle) and what is inside it, in place; type, tick a task or "
            "open the toggle there and the source changes too. The block menu has Copy and sync. The last block "
            "comes from another document through `sources=`: its edits run `on_source(state, source_id, changes)`.",
            width=44,
        ),
        demo(
            blocks_bound,
            "Bound to a field",
            "`BlockEditor(BlocksState.doc)` writes by itself: both views share the text.",
        ),
        demo(blocks_readonly, "Read only", "`readonly=True` shows the blocks without editing."),
        props={
            "blocks": "Tuple of `Block` (a state field or a value). Types: text, `h1`-`h3`, lists, `todo`, `quote`, "
            "`code`, `callout`, `divider`, `toggle`, `table`, `image`, `columns`, `file`, `pdf`, `audio`, `video`, "
            "`bookmark`, `equation`, `synced` (a copy of another block, by `ref`) and `view` (a component of the app); "
            "a toggle or columns holds blocks through `parent` (and `col`).",
            "*views": "One component per `view` block, with its id as `key=`. Also as children in a `with`.",
            "slash": "Entries of the app for the `/` list, after the block types: `MenuItem`s with no `on_click`.",
            "on_slash": "Handler `(state, block_id, key)` for a pick in `slash`; the `/search` is already gone.",
            "actions": "Entries of the app for the menu of the handle, shown when one block is selected.",
            "on_action": "Handler `(state, block_id, key)` for a pick in `actions`.",
            "group_actions": "Entries of the app for the same menu, shown when several blocks are selected.",
            "on_group_action": "Handler `(state, block_ids, key)`: every selected id, in the order of the document.",
            "text_actions": "Buttons of the app in the bar over selected text, after the link.",
            "on_text_action": "Handler `(state, block_id, start, end, key)`: offsets in the `text` of the block, moved "
            "out to the ends of a mark the selection cuts.",
            "on_change": "Handler `(state, blocks)`; Python validates types, ids, sizes and links.",
            "placeholder": "Text of the empty paragraph block.",
            "readonly": "Display only; no handles, menu or editing. Page links still open.",
            "pages": 'What `[[` lists: `"id"`, `(id, title)`, `(id, title, icon)` or `(id, title, icon, path)`; the id '
            "has no spaces and the path is shown muted, cut at its start when it does not fit.",
            "mentions": "What `@` lists, in the same shape (`(id, description)`).",
            "on_page_query": "Handler `(state, text)` with what follows `[[`; update `pages` to answer.",
            "on_mention_query": "The same for `@` and `mentions`.",
            "root": "Id of a toggle or columns block to focus on: only it and its children show, with a breadcrumb "
            "back. Any other id shows the whole document.",
            "on_root": "Handler `(state, id | None)` when the menu entry Focus or the breadcrumb changes the root; "
            "without it the editor keeps the root itself.",
            "on_open": "Handler `(state, block_id)` for a click or Enter on a file or pdf card; only ids the document "
            "holds. Without it the card is not a button.",
            "on_blocks": "Handler `(state, changes)` with a list of `BlockChange(kind, id, block, index)`, for an app "
            "that stores each block. The page sends only what changed: the change event is `{order, blocks}`.",
            "on_create_link": 'Handler `(state, title)` for the "Create" row of `[[`, shown when the typed text is no '
            "page's title. It returns the new page's id, or `(id, title)`, and the editor inserts that link; "
            "`None` inserts nothing. Needs a `key=`.",
            "gutter": "Space left of the text for the handles, a CSS length (default `3.25rem`; keep it at least "
            "`3rem` to show both handles). Also the CSS variable `--blocks-gutter`.",
            "on_open_page": "Handler `(state, page_id)` for a click on a page link; only ids the document links to.",
            "sources": "Maps a block id to `[Block, ...]` (that block, then what is inside it) from another document, "
            "for `synced` blocks that point at it. The id is not one of the document's.",
            "on_source": "Handler `(state, source_id, changes)` with a list of `BlockChange` for an edit made to a "
            "source from `sources`. The document is not changed: the app stores it and passes `sources` again.",
            "previews": "Maps a page id to the Markdown shown in a card when its link is hovered or focused (the "
            "Backlinks page demo); ids the document does not link to are ignored.",
        },
        also=(
            "Block",
            "BlockChange",
            "BLOCK_FIELDS",
            "blocks_to_markdown",
            "markdown_to_blocks",
            "block_links",
            "block_outline",
        ),
    )
