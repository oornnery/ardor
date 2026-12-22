"""The SearchResults page."""

from __future__ import annotations

from ardor import Column, Input, SearchResults, Text, search_documents, search_snippets

from ...components import demo, page
from ...registry import docs
from .note.samples import DOCS
from .note.state import NoteState

LONG = (
    "The coast road is long and the sea is on the left the whole way, so a hat helps; "
    "at the end of the road there is a small hotel near the sea."
)


def search_live(s):
    n = s.note
    yield Input(
        n.query, on_change=NoteState.search, debounce=150, icon="search", placeholder="Search the notes", key="q"
    )
    yield SearchResults(search_documents(DOCS, n.query), n.query, NoteState.open_result, key="results")
    yield Text(f"Opened: {n.opened or 'nothing yet'}", muted=True, size="sm")


def search_fixed():
    results = [("trip", "Trip plan", search_snippets(LONG, "sea hat"))]
    yield SearchResults(results, "sea hat")


def search_empty():
    yield SearchResults([], "zebra")


def search_helper(s):
    with Column(gap=1):
        for snippet in search_snippets(LONG, s.note.query, radius=20):
            yield Text(snippet, size="sm", mono=True)


@docs("blocks", "SearchResults")
def search_results_page(s):
    yield page(
        "SearchResults",
        "The pages that match a search, with the matched words marked in the title and the snippets. Up and Down move "
        "between the results, Enter opens one. `search_documents` ranks the pages: title matches first, then the "
        "number of matches.",
        demo(
            search_live,
            "Search the notes",
            "Four pages. Try `sea`, `hat` or `car hotel`; several words match any of them.",
            width=36,
        ),
        demo(
            search_fixed,
            "Snippets",
            "`search_snippets` cuts around each match; far matches become separate pieces.",
            width=36,
        ),
        demo(
            search_helper,
            "The helper alone",
            "The snippets of one text for the query above, 20 characters around.",
            width=36,
        ),
        demo(search_empty, "No results", width=36),
        props={
            "results": "`(id, title, snippets)` tuples: what `search_documents` returns. Each id once.",
            "query": "The text searched; its words are marked.",
            "on_open": "Handler `(state, id)`; only an id from `results`.",
            "label": "Accessible name of the list.",
            "empty": "Text shown with no results.",
        },
        also=("search_documents", "search_snippets"),
    )
