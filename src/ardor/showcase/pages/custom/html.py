"""The Html page."""

from __future__ import annotations

from ardor import Html, Input

from ...components import demo, page
from ...registry import docs
from .state import CustomState

PILL = "border:0;border-radius:999px;padding:.25rem .75rem;cursor:pointer;background:var(--accent)"


def html_basic(s):
    name = s.custom.name.value
    yield Input(s.custom.name, label="Type HTML: it shows as text and never runs")
    yield Html(t"""
        <div style="padding:.75rem;border:1px dashed var(--border);border-radius:var(--radius)">
          <p style="margin:0 0 .5rem">Hello, <strong>{name}</strong>!</p>
          <button onclick={CustomState.like} style={PILL}>Like ({s.custom.likes})</button>
        </div>
    """)


@docs("custom", "Html")
def html_page(s):
    yield page(
        "Html",
        "HTML as a t-string (PEP 750). What comes from `{...}` is escaped; `on*=` takes a Python function only.",
        demo(
            html_basic,
            "Default",
            "Tags inside the typed text show as text. `<script>` and `javascript:` are refused.",
            width=30,
        ),
        props={
            "template": 'A t-string: `Html(t"<p>{text}</p>")`.',
            "key": "Identity of the node across redraws.",
        },
    )
