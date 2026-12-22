"""Notes: `Outline` (table of contents with scroll spy), `Backlinks` (pages that link here) and the pure helpers over
a set of documents: `backlinks` and `link_graph`."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping
from typing import Any

from ...l10n import pick
from ...tree import Node
from ..blocks.inline import REF, inline_links, inline_plain
from ..blocks.model import MAX_ID, NO_INLINE, Block, block_outline, ordered
from ..graph import GraphNode

type Handler = Callable[..., Any]

__all__ = ["MAX_SNIPPET", "Backlinks", "Outline", "backlinks", "link_graph"]
MAX_SNIPPET = 160  # characters of a backlink snippet
MAX_ITEMS = 500  # headings in an outline, pages in a backlink list
MAX_TITLE = 200  # characters of an outline item or a page title
MAX_LEVEL = 6
MAX_GRAPH_SIZE = 4.0  # a page linked from many others grows up to this size in the graph


def _page_ids(documents: Mapping[str, tuple[Block, ...]]) -> None:
    if bad := next((p for p in documents if not isinstance(p, str) or not REF.fullmatch(p)), None):
        raise ValueError(f"invalid page id: {bad!r}")


def backlinks(documents: Mapping[str, tuple[Block, ...]], page_id: str) -> tuple[tuple[str, str], ...]:
    """The pages that link to `page_id` as `(source_id, snippet)`, in the order of `documents`; one entry per page.

    The snippet is the text of the first block that holds the link, with its marks stripped, up to `MAX_SNIPPET`.
    """
    _page_ids(documents)
    out = []
    for source, blocks in documents.items():
        if source == page_id:
            continue
        hit = next((b for b in ordered(blocks) if b.type not in NO_INLINE and page_id in inline_links(b.text)), None)
        if hit:
            text = inline_plain(hit.text)
            out.append((source, text if len(text) <= MAX_SNIPPET else text[: MAX_SNIPPET - 1].rstrip() + "…"))
    return tuple(out)


def _title(blocks: tuple[Block, ...], page_id: str) -> str:
    return next((text for _, text, _ in block_outline(blocks) if text), page_id)


def link_graph(
    documents: Mapping[str, tuple[Block, ...]],
) -> tuple[tuple[GraphNode, ...], tuple[tuple[str, str], ...]]:
    """`(nodes, edges)` for `Graph`: a node per page (its first heading is the label; the more pages link to it, the
    bigger it is) and an edge per pair of pages that link to each other or one way. Links to unknown pages and to
    the page itself are left out."""
    _page_ids(documents)
    pairs: dict[frozenset[str], tuple[str, str]] = {}
    inbound = dict.fromkeys(documents, 0)
    for source, blocks in documents.items():
        for target in {t for b in ordered(blocks) if b.type not in NO_INLINE for t in inline_links(b.text)}:
            if target in documents and target != source:
                inbound[target] += 1
                pairs.setdefault(frozenset((source, target)), (source, target))
    nodes = tuple(
        GraphNode(page, _title(blocks, page)[:MAX_TITLE], size=min(1 + inbound[page] * 0.5, MAX_GRAPH_SIZE))
        for page, blocks in documents.items()
    )
    return nodes, tuple(pairs.values())


def _text(value: object, what: str, limit: int) -> str:
    if not isinstance(value, str) or len(value) > limit:
        raise ValueError(f"{what} is a text of up to {limit} characters")
    return value


def _picked(ids: set[str]) -> Callable[[Any], str]:
    def clean(data: Any) -> str:
        if not isinstance(data, str) or data not in ids:
            raise ValueError("not an item of the list")
        return data

    return clean


class Outline(Node):
    """Table of contents: `Outline(block_outline(doc), target="doc")` or `Outline(markdown_outline(text), ...)`.

    `items` are `(level, text, id)`. Clicking one scrolls the heading with that id into view inside the component
    whose `key=` is `target` (a `BlockEditor` or `Markdown`, or the `Scroll` that holds it) and calls
    `on_select(state, id)`. While the page scrolls, the item of the heading at the top is highlighted by the page
    itself, with no round trip; `active` is the item shown before that. Items indent by level.
    """

    kind = "outline"

    def __init__(
        self,
        items: Iterable[tuple[int, str, str]],
        active: str | None = None,
        *,
        on_select: Handler | None = None,
        target: str | None = None,
        label: str | None = None,
        **props: Any,
    ) -> None:
        rows = [self._row(item) for item in items]
        if len(rows) > MAX_ITEMS or len({r[2] for r in rows}) != len(rows):
            raise ValueError(f"Outline: up to {MAX_ITEMS} items with different ids")
        ids = {r[2] for r in rows}
        if active is not None and active not in ids:
            raise ValueError(f"Outline: active {active!r} is not an item")
        super().__init__(
            items=rows,
            active=active,
            target=None if target is None else str(target),
            label=pick(label, "outline.label"),
            **props,
        )
        self.on("select", on_select, clean=_picked(ids))

    @staticmethod
    def _row(item: Any) -> list[Any]:
        if not isinstance(item, (tuple, list)) or len(item) != 3:
            raise ValueError("Outline: each item is (level, text, id)")
        level, text, ident = item
        if isinstance(level, bool) or not isinstance(level, int) or not 1 <= level <= MAX_LEVEL:
            raise ValueError(f"Outline: level is an integer from 1 to {MAX_LEVEL}")
        if not _text(ident, "Outline: id", MAX_ID):
            raise ValueError("Outline: id cannot be empty")
        return [level, _text(text, "Outline: text", MAX_TITLE), ident]


class Backlinks(Node):
    """The pages that link here: `Backlinks(backlinks(docs, "home"), "home", titles=TITLES, on_open=Wiki.open)`.

    `pages` is what `backlinks()` returns, `(page_id, snippet)` pairs; a page listed twice keeps its
    first. `titles` maps a page id to the name shown (the id when missing). The title of `current` is highlighted
    inside each snippet. Clicking a row calls `on_open(state, page_id)`, only for a listed page. With no pages,
    `empty` is shown.
    """

    kind = "backlinks"

    def __init__(
        self,
        pages: Iterable[tuple[str, str]],
        current: str,
        *,
        titles: Mapping[str, str] | None = None,
        on_open: Handler | None = None,
        label: str | None = None,
        empty: str | None = None,
        **props: Any,
    ) -> None:
        names = titles or {}
        unique: dict[str, dict[str, str]] = {}
        for page in pages:
            row = self._row(page, names)
            unique.setdefault(row["id"], row)  # a page listed twice keeps its first row
        rows = list(unique.values())
        if len(rows) > MAX_ITEMS:
            raise ValueError(f"Backlinks: up to {MAX_ITEMS} pages")
        mark = _text(names.get(current, current), "Backlinks: title", MAX_TITLE)
        for row in rows:
            row["before"], row["hit"], row["after"] = self._split(row.pop("snippet"), mark)
        super().__init__(
            items=rows, label=pick(label, "backlinks.label"), empty=pick(empty, "backlinks.empty"), **props
        )
        self.on("open", on_open, clean=_picked({r["id"] for r in rows}))

    @staticmethod
    def _row(page: Any, names: Mapping[str, str]) -> dict[str, str]:
        if not isinstance(page, (tuple, list)) or len(page) != 2:
            raise ValueError("Backlinks: each page is (page_id, snippet)")
        ident, snippet = page
        if not isinstance(ident, str) or not REF.fullmatch(ident):
            raise ValueError(f"Backlinks: invalid page id {ident!r}")
        title = names.get(ident, ident)
        return {
            "id": ident,
            "title": _text(title, "Backlinks: title", MAX_TITLE),
            "snippet": _text(snippet, "Backlinks: snippet", MAX_SNIPPET),
        }

    @staticmethod
    def _split(snippet: str, title: str) -> tuple[str, str, str]:
        """The snippet around the first (case-insensitive) occurrence of `title`: `(before, hit, after)`."""
        m = re.search(re.escape(title), snippet, re.IGNORECASE) if title else None
        return (snippet[: m.start()], m[0], snippet[m.end() :]) if m else (snippet, "", "")
