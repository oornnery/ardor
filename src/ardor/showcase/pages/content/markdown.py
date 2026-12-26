"""The Markdown page."""

from __future__ import annotations

from ardor import Grid, Item, Markdown, TextArea, markdown_escape

from ...components import demo, page
from ...registry import docs


def markdown_basic():
    yield Markdown(
        "## Getting started\n\nInstall with `uv add ardor` and open your **first window** in a few lines.\n\n"
        "- Write the view in Python\n- Run with `uv run`\n\nSee also the [guide](https://example.com)."
    )


def markdown_code():
    yield Markdown(
        "A view is a function that yields components:\n\n"
        "```python\ndef view(s):\n    yield Text('Hello')\n```\n\n> No HTML or JavaScript.",
    )


def markdown_as_is():
    name = r"C:\new\*draft*.md"
    yield Item(title=markdown_escape(name), description=f"**{markdown_escape(name)}** was saved", icon="file")


def markdown_live(s):
    with Grid(cols=2, gap=4, align="start", width="100%"):
        yield TextArea(s.content.md, label="Markdown", rows=9)
        yield Markdown(s.content.md.value)


@docs("content", "Markdown")
def markdown_page(s):
    yield page(
        "Markdown",
        "Markdown text: headings, lists, code, quotes and links. What is not Markdown becomes escaped text.",
        demo(markdown_live, "Default", "Edit on the left; the preview follows every keystroke.", width=48),
        demo(markdown_basic, "Plain text", width=34),
        demo(markdown_code, "With code and a quote", width=34),
        demo(
            markdown_as_is,
            "Text as it is",
            "`markdown_escape` keeps the marks of a text the app did not write, here and in titles and descriptions.",
            width=34,
        ),
        props={"text": "The Markdown. Links only accept `http`, `https` and `mailto`."},
    )
