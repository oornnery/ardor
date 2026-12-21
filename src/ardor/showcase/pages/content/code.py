"""The Code page."""

from __future__ import annotations

from ardor import Code

from ...components import demo, page
from ...registry import docs


def code_python():
    yield Code(
        "from ardor import App, Button\n\n\ndef view():\n    yield Button('Hi')\n\n\nApp(None, view).run()",
        lang="python",
    )


def code_json():
    yield Code('{\n  "name": "ardor",\n  "version": "0.0.13",\n  "active": true\n}', lang="json")


def code_shell():
    yield Code("uv add ardor\nuv run python app.py", lang="bash")


def code_plain():
    yield Code("No language: just the block, no colors.")


def code_tokens():
    yield Code(
        tokens=[
            ("-- query", "comment"),
            ("\n", "name"),
            ("SELECT", "keyword"),
            (" ", "name"),
            ("count", "function"),
            ("(", "punctuation"),
            ("*", "name"),
            (")", "punctuation"),
            (" ", "name"),
            ("FROM", "keyword"),
            (" users ", "name"),
            ("WHERE", "keyword"),
            (" age > ", "name"),
            ("18", "number"),
            (" ", "name"),
            ("AND", "keyword"),
            (" name = ", "name"),
            ("'<b>Ana</b>'", "string"),
        ],
        lang="sql",
    )


@docs("content", "Code")
def code_doc(s):
    yield page(
        "Code",
        "A code block with syntax highlighting and a copy button.",
        demo(code_python, "Python", width=34),
        demo(code_json, "JSON", width=34),
        demo(code_shell, "Terminal", width=34),
        demo(code_plain, "No language", width=34),
        demo(
            code_tokens,
            "Python tokens",
            "For a language the lib does not know: each piece comes with its class; the text is always escaped.",
            width=34,
        ),
        props={
            "text": "The code.",
            "lang": "`python`, `js`, `json` or `bash` turns on highlighting; with no value, plain text.",
            "tokens": (
                "List of `(text, class)`, instead of `text`. Classes: `name` (no color), `keyword`, `string`, "
                "`number`, `comment`, `function`, `builtin`, `decorator`, `tag`, `attribute`, `punctuation`; "
                "any other raises `ValueError`."
            ),
        },
    )
