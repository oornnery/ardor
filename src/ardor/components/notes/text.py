"""Pure text helpers for notes: `search_snippets`, `search_documents`, `match_segments` and `text_stats`."""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from math import ceil

from ..blocks.inline import inline_plain
from ..blocks.model import NO_INLINE, Block, ordered
from .notes import _title

__all__ = ["WORDS_PER_MINUTE", "match_segments", "search_documents", "search_snippets", "text_stats"]
WORDS_PER_MINUTE = 200  # the reading speed `text_stats` uses for the minutes
MAX_QUERY_WORDS = 8  # words of a query that count; the rest is ignored
MAX_QUERY = 200  # characters of a query that count
MAX_RESULTS = 200  # pages `search_documents` returns (and `SearchResults` lists)
SNIPPET_GAP = 20  # characters a snippet edge may move to land on a space
ELLIPSIS = "…"


def _pattern(query: str) -> re.Pattern[str] | None:
    """The words of `query` (longest first, so a long word wins over its own prefix) as a case-insensitive regex."""
    words = sorted(set(query[:MAX_QUERY].casefold().split()), key=len, reverse=True)[:MAX_QUERY_WORDS]
    return re.compile("|".join(map(re.escape, words)), re.IGNORECASE) if words else None


def _edge(text: str, at: int, limit: int, *, forward: bool) -> int:
    """Move the cut `at` to a space up to `SNIPPET_GAP` characters toward `limit`, so a word is not cut in two."""
    span = text[at : min(limit, at + SNIPPET_GAP)] if forward else text[max(limit, at - SNIPPET_GAP) : at]
    gap = span.find(" ") if forward else span.rfind(" ")
    if gap < 0:
        return at
    return at + gap + 1 if forward else max(limit, at - SNIPPET_GAP) + gap


def search_snippets(text: str, query: str, *, radius: int = 60, limit: int = 3) -> tuple[str, ...]:
    """Pieces of `text` around the matches of the words of `query` (case-insensitive), up to `limit`.

    Each piece has up to `radius` characters on each side of a match; matches close to each other share one piece;
    a cut edge shows `…`. No query word in `text` gives `()`.
    """
    if radius < 0 or limit < 1:
        raise ValueError("search_snippets: radius is 0 or more and limit is 1 or more")
    pattern = _pattern(query)
    spans: list[list[int]] = []
    for m in pattern.finditer(text) if pattern else ():
        start, end = max(0, m.start() - radius), min(len(text), m.end() + radius)
        if spans and start <= spans[-1][1]:
            spans[-1][1] = end
        else:
            spans.append([start, end])
    out = []
    for start, end in spans[:limit]:
        head, tail = start > 0, end < len(text)
        start = _edge(text, start, start + radius, forward=True) if head else start
        end = _edge(text, end, end - radius, forward=False) if tail else end
        out.append(f"{ELLIPSIS if head else ''}{text[start:end].strip()}{ELLIPSIS if tail else ''}")
    return tuple(out)


def match_segments(text: str, query: str) -> list[tuple[str, bool]]:
    """`text` cut into `(piece, is_match)` where a piece matches a word of `query`; the pieces join back to `text`."""
    pattern = _pattern(query)
    out: list[tuple[str, bool]] = []
    last = 0
    for m in pattern.finditer(text) if pattern else ():
        if m.start() > last:
            out.append((text[last : m.start()], False))
        out.append((m[0], True))
        last = m.end()
    if last < len(text):
        out.append((text[last:], False))
    return out


def block_text(block: Block) -> str:
    """The text of a block as a reader sees it: marks stripped; code as it is; a table as its cells."""
    if block.type == "table":
        return "\n".join(" ".join(row) for row in block.rows)
    if block.type in NO_INLINE:
        return block.text if block.type == "code" else ""
    return inline_plain(block.text)


def search_documents(
    documents: Mapping[str, tuple[Block, ...]], query: str, *, titles: Mapping[str, str] | None = None
) -> tuple[tuple[str, str, tuple[str, ...]], ...]:
    """Search `page_id -> blocks`: `(page_id, title, snippets)` of each page that matches, ready for `SearchResults`.

    The title is `titles[page_id]` or the page's first heading (the id when it has none). Ranking: pages whose title
    matches first, then the more matches in the text, then the order of `documents`. Up to `MAX_RESULTS` pages.
    """
    pattern = _pattern(query)
    if not pattern:
        return ()
    names = titles or {}
    ranked = []
    for order, (page, blocks) in enumerate(documents.items()):
        title = names.get(page) or _title(blocks, page)
        texts = [t for b in ordered(blocks) if (t := block_text(b)) != title]  # the title is not a snippet
        hits = sum(len(pattern.findall(t)) for t in texts)
        in_title = bool(pattern.search(title))
        if not hits and not in_title:
            continue
        snippets = [s for t in texts for s in search_snippets(t, query, limit=3)][:3]
        ranked.append((not in_title, -hits, order, (page, title, tuple(snippets))))
    return tuple(item for *_, item in sorted(ranked)[:MAX_RESULTS])


def text_stats(content: str | Iterable[Block]) -> tuple[int, int, int]:
    """`(words, characters, minutes)` of a text or of blocks (marks stripped; a divider has no text).

    Characters are those of the text without line breaks; minutes is the reading time at `WORDS_PER_MINUTE`, rounded
    up, and 0 when there are no words.
    """
    text = content if isinstance(content, str) else "\n".join(block_text(b) for b in ordered(tuple(content)))
    words = len(text.split())
    return words, len(text.replace("\n", "")), ceil(words / WORDS_PER_MINUTE)
