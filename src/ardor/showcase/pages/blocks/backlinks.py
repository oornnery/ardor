"""The Backlinks page."""

from __future__ import annotations

import re

from ardor import (
    Backlinks,
    Block,
    BlockEditor,
    Column,
    Graph,
    Outline,
    Row,
    Scroll,
    Text,
    backlinks,
    block_links,
    block_outline,
    blocks_to_markdown,
    link_graph,
)

from ...components import demo, page
from ...registry import docs
from .state import BlocksState

PREVIEW_BLOCKS = 4  # blocks of a page that go in its hover card
PAGE_LINK = re.compile(r"\[\[([^|\]]+)\|?([^\]]*)\]\]")  # `[[id|label]]` in the exported Markdown


def preview(blocks: tuple[Block, ...]) -> str:
    """The first blocks of a page as Markdown, with `[[id|label]]` links shown as their label."""
    return PAGE_LINK.sub(lambda m: m[2] or m[1], blocks_to_markdown(blocks[:PREVIEW_BLOCKS]))


def backlinks_wiki(s):
    w = s.blocks
    pages = dict(w.wiki)
    here = pages[w.wiki_page]
    nodes, edges = link_graph(pages)
    titles = {n.id: n.label for n in nodes}
    previews = {pid: preview(pages[pid]) for pid in block_links(here) if pid in pages}
    with Row(gap=5, align="start"):
        with Column(gap=5, width="15rem"):
            yield Outline(block_outline(here), target="wiki", key="wiki-outline")
            yield Backlinks(
                backlinks(pages, w.wiki_page),
                w.wiki_page,
                titles=titles,
                on_open=BlocksState.wiki_open,
                key="wiki-back",
            )
        yield Scroll(
            BlockEditor(
                here,
                pages=[(pid, titles[pid]) for pid in pages],
                on_change=BlocksState.wiki_edit,
                on_open_page=BlocksState.wiki_open,
                previews=previews,
                key="wiki",
            ),
            height="20rem",
            grow=True,
        )
    yield Text(f"Page: {titles[w.wiki_page]}. Hover a link to preview it; click it to open.", muted=True, size="sm")
    yield Graph(nodes, edges, on_select=BlocksState.wiki_open, selected=w.wiki_page, height=60, label="Wiki links")


def backlinks_empty(s):
    yield Backlinks((), "lonely", titles={"lonely": "Lonely page"})


def backlinks_plain(s):
    yield Backlinks(
        (("roadmap", "Back to Home; loose thoughts are in Ideas."), ("ideas", "The good ones move to the Roadmap.")),
        "roadmap",
        titles={"roadmap": "Roadmap", "ideas": "Ideas"},
        on_open=BlocksState.wiki_open,
    )


@docs("blocks", "Backlinks")
def backlinks_page(s):
    yield page(
        "Backlinks",
        "The pages that link to the current one, each with the text around the link. `backlinks(documents, page_id)` "
        "reads the links, `link_graph(documents)` gives the same data as nodes and edges for `Graph`.",
        demo(
            backlinks_wiki,
            "A small wiki",
            "Three pages. The editor, the outline, the backlinks and the graph all read the same documents: link a "
            "page with `[[` and it appears in the list of the page it points to.",
            width=60,
        ),
        demo(backlinks_plain, "Plain list", "Clicking a row calls `on_open` with that page id.", width=22),
        demo(backlinks_empty, "No links", "With no pages the `empty` text shows.", width=22),
        props={
            "pages": "`(page_id, snippet)` pairs: what `backlinks()` returns. Each page once.",
            "current": "Id of the page shown; its title is highlighted inside each snippet.",
            "titles": "Maps a page id to the name shown (the id when missing).",
            "on_open": "Handler `(state, page_id)` for a click on a row; only ids from `pages`.",
            "label": "Accessible name of the list.",
            "empty": "Text shown when no page links here.",
        },
        also=("backlinks", "link_graph"),
    )
