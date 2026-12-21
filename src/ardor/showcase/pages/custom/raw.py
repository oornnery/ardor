"""The raw page."""

from __future__ import annotations

from ardor import Html, Text, raw

from ...components import demo, page
from ...registry import docs

SNIPPET = "<strong>bold</strong> and <em>italic</em>"


def raw_basic(s):
    yield Text("Without raw (escaped):", muted=True, size="sm")
    yield Html(t"<p style='margin:0'>{SNIPPET}</p>")
    yield Text("With raw (trusted):", muted=True, size="sm")
    yield Html(t"<p style='margin:0'>{raw(SNIPPET)}</p>")


@docs("custom", "raw")
def raw_page(s):
    yield page(
        "raw",
        "Marks a text as trusted HTML. It is the only way to skip escaping: use it only with text you wrote.",
        demo(
            raw_basic,
            "Default",
            "The text is the same; only the second turns bold and italic. Never pass a person's input through `raw`.",
            width=30,
        ),
        props={"value": "The HTML text to trust. It is a subclass of `str`."},
    )
