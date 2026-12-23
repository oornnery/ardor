"""Inline marks of a `BlockEditor` text: what `text` may hold, checked here and drawn by the page with DOM nodes.

The text is restricted inline markdown: `**bold**`, `*italic*`, `~~strike~~`, `<u>underline</u>`, `==highlight==`,
`` `code` `` and `[label](target)`. The
target is an http(s) or mailto link, or one of three marks of the editor: `color:<tone>`, `page:<id>` and
`mention:<id>`. Any other target is left as plain text by the page. Nothing here is HTML.
"""

from __future__ import annotations

import re
from collections.abc import Iterator

TONES = ("muted", "destructive", "success", "warning", "info")  # theme tones a text may take
REF = re.compile(r"[\w.~:/@+-]{1,128}")  # an id: no spaces, brackets or parentheses
_INLINE = re.compile(
    r"`(?P<code>[^`]+)`|\*\*(?P<bold>\*[^*]+\*|.+?)\*\*|~~(?P<strike>.+?)~~|\*(?P<italic>[^*\s](?:[^*]*[^*\s])?)\*"
    r"|<u>(?P<under>(?:(?!<u>).)+?)</u>|==(?P<mark>[^=\s](?:[^=]*[^=\s])?)=="
    r"|\[(?P<label>[^\][]{1,500})\]\((?P<url>[^)\s(]{1,2048})\)"
)
_WRAPS = {  # the marks that wrap text, with their markdown
    "bold": ("**", "**"),
    "strike": ("~~", "~~"),
    "italic": ("*", "*"),
    "under": ("<u>", "</u>"),
    "mark": ("==", "=="),
}
_IMPORT = re.compile(  # code and links pass through; `[[id|label]]` and `@name` become marks
    r"`[^`]+`|\[[^\][]*\]\([^)\s(]*\)|\[\[(?P<page>[^\][|]{1,128})(?:\|(?P<alias>[^\][]{1,500}))?\]\]"
    r"|(?<![\w@])@(?P<who>\w(?:[\w.-]{0,62}\w)?)"
)


def _wrapped(m: re.Match[str]) -> str | None:
    """What a bold, italic, strike, underline or highlight mark wraps."""
    return m["bold"] or m["strike"] or m["italic"] or m["under"] or m["mark"]


def _marks(text: str) -> Iterator[tuple[str, str, str]]:
    """`(kind, value, label)` of each mark in `text`, inside bold and italic too; code spans are skipped."""
    for m in _INLINE.finditer(text):
        if inner := _wrapped(m):
            yield from _marks(inner)
        elif m["label"]:
            kind, _, value = m["url"].partition(":")
            if kind in ("color", "page", "mention"):
                yield kind, value, m["label"]
            yield from _marks(m["label"])


def check_inline(text: str) -> None:
    """Raise ValueError for a `color:`, `page:` or `mention:` target that is not valid."""
    for kind, value, _ in _marks(text):
        if kind == "color" and value not in TONES:
            raise ValueError(f"unknown text colour: {value!r} (use one of {', '.join(TONES)})")
        if kind != "color" and not REF.fullmatch(value):
            raise ValueError(f"invalid {kind} id: {value!r}")


def inline_links(text: str) -> tuple[str, ...]:
    """The page ids `text` links to, in order."""
    return tuple(value for kind, value, _ in _marks(text) if kind == "page")


def inline_span(text: str, start: int, end: int) -> tuple[int, int]:
    """`start` and `end` in `text`, moved out to the ends of a mark they cut: `text[start:end]` has only whole marks."""
    for m in _INLINE.finditer(text):
        a, b = m.span()
        if b <= start or end <= a or (start <= a and b <= end):
            continue
        i, j = m.span("label") if m["label"] else m.span(m.lastgroup or 0)
        if i <= start and end <= j:
            if m["code"]:
                return start, end
            s, e = inline_span(m.string[i:j], start - i, end - i)
            return i + s, i + e
        start, end = min(start, a), max(end, b)
    return start, end


def inline_plain(text: str) -> str:
    """`text` without marks: what a reader sees."""
    return _INLINE.sub(lambda m: m["code"] or inline_plain(_wrapped(m) or m["label"]), text)


def inline_to_markdown(text: str) -> str:
    """`text` for plain markdown: a page link is `[[id]]` (`[[id|label]]`), a mention `@id`, a colour only its label."""

    def one(m: re.Match[str]) -> str:
        for name, (head, tail) in _WRAPS.items():
            if m[name]:
                return f"{head}{inline_to_markdown(m[name])}{tail}"
        if not m["label"]:
            return m[0]
        label, (kind, _, value) = inline_to_markdown(m["label"]), m["url"].partition(":")
        if kind == "page":
            return f"[[{value}]]" if label == value else f"[[{value}|{label}]]"
        return {"mention": f"@{value}", "color": label}.get(kind, f"[{label}]({m['url']})")

    return _INLINE.sub(one, text)


def inline_from_markdown(text: str) -> str:
    """The reverse: `[[id|label]]` and `@name` (not in code or a link) become marks."""

    def one(m: re.Match[str]) -> str:
        if m["page"] and REF.fullmatch(m["page"]):
            return f"[{m['alias'] or m['page']}](page:{m['page']})"
        if m["who"]:
            return f"[@{m['who']}](mention:{m['who']})"
        return m[0]

    return _IMPORT.sub(one, text)
