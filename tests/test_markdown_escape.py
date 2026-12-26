"""`markdown_escape`: a text the app did not write comes out as it is."""

import html
import itertools

import pytest

from ardor import markdown_escape
from ardor.components.markdown import inline, render_markdown

TEXTS = [
    "C:\\new\\*.txt",
    "\\\\server\\share",
    "**bold** *it* `code`",
    "[here](https://example.com)",
    "[here\\](https://example.com)",
    "# title",
    "- item",
    "* item",
    "12. item",
    "3) item",
    "> quote",
    "---",
    "***",
    "___",
    "~~~",
    "```python",
    "<b>x</b> & y",
    "a \\",
    "",
]


@pytest.mark.parametrize("text", TEXTS)
def test_text_is_drawn_as_it_is(text):
    assert inline(markdown_escape(text)) == html.escape(text)
    assert render_markdown(markdown_escape(text)) == (f"<p>{html.escape(text)}</p>" if text else "")


def test_every_short_mix_of_marks_is_drawn_as_it_is():
    pieces = ("\\", "`", "*", "[", "]", "](a)", "a", " ", "#", "-", "1.")
    for mix in itertools.product(pieces, repeat=4):
        text = "".join(mix).strip()
        assert inline(markdown_escape(text)) == html.escape(text), text
        assert render_markdown(markdown_escape(text)) == (f"<p>{html.escape(text)}</p>" if text else ""), text


def test_each_line_stays_text():
    assert render_markdown(markdown_escape("a\n# b\n- c\n1. d")) == "<p>a # b - c 1. d</p>"


def test_ordinary_text_is_unchanged():
    for text in ("Ann Smith", "report-2026_final.pdf", "Total: $1.50 (paid)", "a@b.c"):
        assert markdown_escape(text) == text


def test_the_text_does_not_end_or_move_the_link_around_it():
    for text in ("x](https://evil.example)", "a]b", "[draft]", "a\\"):
        out = inline(f"[{markdown_escape(text)}](https://good.example)")
        assert out.count("<a ") == 1, text
        assert out.startswith('<a href="https://good.example"'), text
        assert out.endswith(f">{html.escape(text)}</a>"), text


def test_a_text_that_ends_in_a_number_does_not_open_a_list():
    for text in ("1.", "2)"):
        assert render_markdown(f"{markdown_escape(text)} joined") == f"<p>{text} joined</p>"


def test_escaped_text_keeps_the_marks_around_it():
    assert inline(f"**{markdown_escape('a*b')}** opened it") == "<strong>a*b</strong> opened it"
