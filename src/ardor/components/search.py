"""`SearchResults`: pages that match a search, with the matched words highlighted."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from ..l10n import pick
from ..tree import Node
from ._validate import Handler
from .blocks.model import MAX_ID
from .notes.notes import MAX_TITLE, _picked, _text
from .notes.text import MAX_RESULTS, match_segments

__all__ = ["SearchResults"]
MAX_SNIPPETS = 5  # snippets of a result
MAX_SNIPPET_TEXT = 400  # characters of a snippet


def _segments(text: str, query: str) -> list[list[Any]]:
    return [[piece, hit] for piece, hit in match_segments(text, query)]


class SearchResults(Node):
    """List of search results: `SearchResults(search_documents(docs, query), query, on_open=Notes.open)`.

    `results` are `(id, title, snippets)`: what `search_documents` returns. The words of `query` are highlighted in the
    titles and snippets (the page draws them as text: nothing in them is read as HTML). Arrows, Home and End move
    between the results; Enter or a click calls `on_open(state, id)`, only for an id in the list. A count is announced
    and, with no results, `empty` is shown.
    """

    kind = "search-results"

    def __init__(
        self,
        results: Iterable[tuple[str, str, Iterable[str]]],
        query: str,
        on_open: Handler | None = None,
        *,
        label: str | None = None,
        empty: str | None = None,
        **props: Any,
    ) -> None:
        if not isinstance(query, str):
            raise ValueError("SearchResults: query is a text")
        rows = [self._row(r, query) for r in results]
        ids = [r["id"] for r in rows]
        if len(rows) > MAX_RESULTS or len(set(ids)) != len(ids):
            raise ValueError(f"SearchResults: up to {MAX_RESULTS} results, each id once")
        super().__init__(items=rows, label=pick(label, "search.label"), empty=pick(empty, "search.empty"), **props)
        self.on("open", on_open, clean=_picked(set(ids)))

    @staticmethod
    def _row(result: Any, query: str) -> dict[str, Any]:
        if not isinstance(result, (tuple, list)) or len(result) != 3:
            raise ValueError("SearchResults: each result is (id, title, snippets)")
        ident, title, snippets = result
        snips = [_text(s, "SearchResults: snippet", MAX_SNIPPET_TEXT) for s in snippets]
        if not _text(ident, "SearchResults: id", MAX_ID) or len(snips) > MAX_SNIPPETS:
            raise ValueError(f"SearchResults: an id and up to {MAX_SNIPPETS} snippets")
        title = _text(title, "SearchResults: title", MAX_TITLE)
        return {"id": ident, "title": _segments(title, query), "snippets": [_segments(s, query) for s in snips]}
