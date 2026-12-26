"""Markdown and code highlighting, done in Python. The output is HTML ready for `innerHTML`.

All user text goes through `html.escape` before entering; only the tags written here are trusted.
Links accept only http, https and mailto: the rest stays as text.
"""

from __future__ import annotations

import html
import re
from collections.abc import Iterable

from ..l10n import t


def _words(text: str) -> str:
    return r"\b(?:" + "|".join(text.split()) + r")\b"


_NUMBER = r"\b0[xXbBoO][\da-fA-F_]+\b|\b\d[\d_]*(?:\.\d+)?(?:[eE][+-]?\d+)?\b"
_QUOTED = r"\"(?:\\.|[^\"\\\n])*\"|'(?:\\.|[^'\\\n])*'"
_TRIPLE = r"\"\"\".*?\"\"\"|'''.*?'''"
_HASH = r"#[^\n]*"
_PY_KEYWORDS = (
    "and as assert async await break class continue def del elif else except finally for from global if import in is "
    "lambda nonlocal not or pass raise return try while with yield match case"
)
_JS_KEYWORDS = (
    "async await break case catch class const continue default delete do else export extends finally for function if "
    "import in instanceof let new of return static super switch throw try typeof var void while yield"
)
_SQL_KEYWORDS = (
    "select from where and or not in is null as join left right inner outer on group by order having limit offset "
    "insert into values update set delete create table drop alter add index primary key foreign references unique "
    "distinct union all case when then else end like between exists asc desc default"
)

# Per language, in priority order: (token, regex). Token: c comment, s string, n number, k keyword,
# f function or class name, d decorator, b constant or builtin, t tag, a attribute or key.
_SPECS: dict[str, tuple[tuple[str, str], ...]] = {
    "python": (
        ("c", _HASH),
        ("s", rf"(?<!\w)[rRbBuUfF]{{0,2}}(?:{_TRIPLE}|{_QUOTED})"),
        ("d", r"^[ \t]*@[\w.]+"),
        ("n", _NUMBER),
        ("k", _words(_PY_KEYWORDS)),
        (
            "b",
            _words(
                "None True False self cls print len range int str float list dict set tuple bool type isinstance super "
                "open enumerate zip map filter sorted min max sum any all abs round repr"
            ),
        ),
        ("f", r"(?<=def )\w+|(?<=class )\w+|\b[A-Za-z_]\w*(?=\()"),
        ("a", r"\b[A-Za-z_]\w*(?==[^=])"),
    ),
    "js": (
        ("c", r"//[^\n]*|/\*.*?\*/"),
        ("s", rf"{_QUOTED}|`(?:\\.|[^`\\])*`"),
        ("n", _NUMBER),
        ("k", _words(_JS_KEYWORDS)),
        (
            "b",
            _words("null undefined true false this console document window Math JSON Promise Array Object Map Set"),
        ),
        ("f", r"(?<=function )\w+|(?<=class )\w+|\b[A-Za-z_$][\w$]*(?=\()"),
    ),
    "json": (
        ("a", r"\"(?:\\.|[^\"\\\n])*\"(?=\s*:)"),
        ("s", _QUOTED),
        ("n", _NUMBER),
        ("b", _words("true false null")),
    ),
    "bash": (
        ("c", r"(?<![\w$])#[^\n]*"),
        ("s", _QUOTED),
        ("b", r"\$\{?\w+\}?|\$[@#?!*]"),
        ("n", _NUMBER),
        ("k", _words("if then else elif fi for while do done case esac function in return export local echo cd")),
        (
            "f",
            r"^[ \t]*[\w./-]+|(?<=[|;&(] )[\w./-]+|(?<=[|;&(])[\w./-]+",
        ),  # the command: start of line or after | ; & (
        ("a", r"(?<=\s)--?[A-Za-z][\w-]*"),
    ),
    "html": (
        ("c", r"<!--.*?-->"),
        ("t", r"</?[A-Za-z][\w-]*|<!DOCTYPE"),
        ("s", r"\"[^\"\n]*\"|'[^'\n]*'"),
        ("a", r"(?<=\s)[\w:@.-]+(?==)"),
    ),
    "css": (
        ("c", r"/\*.*?\*/"),
        ("s", _QUOTED),
        ("k", r"@[\w-]+"),
        ("a", r"--[\w-]+|[\w-]+(?=\s*:[^:{}]*[;}])"),
        ("n", r"#[\da-fA-F]{3,8}\b|\d*\.?\d+(?:px|rem|em|%|vh|vw|s|ms|deg|fr)?\b"),
        ("t", r"\.[A-Za-z_][\w-]*"),
    ),
    "toml": (
        ("c", _HASH),
        ("s", rf"{_TRIPLE}|{_QUOTED}"),
        ("t", r"^[ \t]*\[[^\]\n]+\]"),
        ("a", r"^[ \t]*[\w.-]+(?=[ \t]*=)"),
        ("n", _NUMBER),
        ("b", _words("true false")),
    ),
    "yaml": (
        ("c", r"(?<![\w])#[^\n]*"),
        ("s", _QUOTED),
        ("a", r"(?<![\w\"'])[\w.-]+(?=\s*:(?:\s|$))"),
        ("n", _NUMBER),
        ("b", _words("true false null yes no")),
    ),
    "sql": (
        ("c", r"--[^\n]*|/\*.*?\*/"),
        ("s", _QUOTED),
        ("n", _NUMBER),
        ("k", _words(_SQL_KEYWORDS)),
    ),
}
_ALIASES = {
    "py": "python",
    "javascript": "js",
    "ts": "js",
    "typescript": "js",
    "jsx": "js",
    "tsx": "js",
    "sh": "bash",
    "shell": "bash",
    "zsh": "bash",
    "htm": "html",
    "xml": "html",
    "svg": "html",
    "yml": "yaml",
    "postgresql": "sql",
    "sqlite": "sql",
}
_FLAGS = {"sql": re.DOTALL | re.MULTILINE | re.IGNORECASE}
_PATTERNS = {
    lang: re.compile("|".join(f"(?P<{tk}>{rx})" for tk, rx in spec), _FLAGS.get(lang, re.DOTALL | re.MULTILINE))
    for lang, spec in _SPECS.items()
}
_INTERPOLATION = re.compile(r"(?<!\{)\{[^{}]+\}(?!\})")
_F_PREFIX = re.compile(r"[a-zA-Z]*[fF][a-zA-Z]*(?=[\"'])")


def _token(kind: str, text: str, lang: str) -> str:
    body = html.escape(text)
    if (
        lang == "python" and kind == "s" and _F_PREFIX.match(text)
    ):  # f-string: what is inside {} goes back to the text color
        body = _INTERPOLATION.sub(lambda m: f'<span class="tk-i">{m.group()}</span>', body)
    return f'<span class="tk-{kind}">{body}</span>'


MAX_HIGHLIGHT_CHARS = 200_000  # above this the code goes out escaped only
MAX_HIGHLIGHT_LINE = 2_000  # and also if any line exceeds this


def highlight(text: str, lang: str = "") -> str:
    """Escape the code and wrap each token in `<span class="tk-…">` (c s n k f d b t a, see `_SPECS`).

    Python, js (and ts), json, bash, html, css, toml, yaml and sql; another language goes out escaped only.
    """
    lang = _ALIASES.get(lang.lower(), lang.lower())
    pattern = _PATTERNS.get(lang)
    # a huge line without a closing quote costs quadratic time in the regexes and freezes the session: no highlight
    if (
        pattern is None
        or len(text) > MAX_HIGHLIGHT_CHARS
        or any(len(line) > MAX_HIGHLIGHT_LINE for line in text.split("\n"))
    ):
        return html.escape(text)
    out: list[str] = []
    last = 0
    for m in pattern.finditer(text):
        out.append(html.escape(text[last : m.start()]))
        out.append(_token(m.lastgroup or "", m.group(), lang))
        last = m.end()
    out.append(html.escape(text[last:]))
    return "".join(out)


# Token classes accepted in `Code(tokens=...)`, with the theme `tk-…` letter. "name" has no color (plain text).
TOKEN_CLASSES = {
    "name": "",
    "keyword": "k",
    "string": "s",
    "number": "n",
    "comment": "c",
    "function": "f",
    "builtin": "b",
    "decorator": "d",
    "tag": "t",
    "attribute": "a",
    "punctuation": "p",
}


def highlight_tokens(tokens: Iterable[tuple[str, str]]) -> str:
    """Highlight from outside: `(text, class)` with the class in `TOKEN_CLASSES`. The text always goes out escaped."""
    out: list[str] = []
    for token in tokens:
        if not (isinstance(token, tuple | list) and len(token) == 2 and all(isinstance(x, str) for x in token)):
            raise ValueError("tokens: each item is (text, class)")
        text, name = token
        if name not in TOKEN_CLASSES:
            raise ValueError(f"tokens: unknown class {name!r}; use {', '.join(TOKEN_CLASSES)}")
        body = html.escape(text)
        out.append(f'<span class="tk-{TOKEN_CLASSES[name]}">{body}</span>' if TOKEN_CLASSES[name] else body)
    return "".join(out)


def code_block(text: str, lang: str = "", body: str | None = None) -> str:
    """Code block with a copy button (the JS binds the click on `.ui-code-copy`). `body`: already highlighted HTML."""
    label = f'<span class="ui-code-lang">{html.escape(lang)}</span>' if lang else ""
    return (
        '<div class="ui-code-block">'
        f'{label}<button type="button" class="ui-code-copy" aria-label="{html.escape(t("code.copy"))}"></button>'
        f'<pre class="ui-code"><code>{highlight(text, lang) if body is None else body}</code></pre></div>'
    )


_INLINE = re.compile(  # a backslash makes the ASCII punctuation after it literal, inside the marks too
    r"\\(?P<esc>[!-/:-@\[-`{-~])|`(?P<code>[^`]+)`|\*\*(?P<b>(?:\\.|[^\\\n])+?)\*\*"
    r"|\*(?!\s)(?P<i>(?:\\.|[^*\\])+)(?<!\s)\*"
    r"|\[(?P<t>(?:\\.|[^\]\[\\]){1,500})\]\((?P<u>[^)\s(]{1,2048})\)"
)
_SAFE_LINK = re.compile(r"^(?:https?:|mailto:)", re.IGNORECASE)


def _link(m: re.Match[str]) -> str:
    if not _SAFE_LINK.match(m["u"]):
        return f"[{inline(m['t'])}]({html.escape(m['u'])})"  # scheme not allowed: becomes text
    url = html.escape(m["u"], quote=True)
    return f'<a href="{url}" target="_blank" rel="noopener noreferrer">{inline(m["t"])}</a>'


def inline(text: str) -> str:
    """Bold, italic, code, link and backslash escapes inside a line."""
    out: list[str] = []
    last = 0
    for m in _INLINE.finditer(text):
        out.append(html.escape(text[last : m.start()]))
        if m["esc"]:
            out.append(html.escape(m["esc"]))
        elif m["code"]:
            out.append(f"<code>{html.escape(m['code'])}</code>")
        elif m["b"]:
            out.append(f"<strong>{inline(m['b'])}</strong>")
        elif m["i"]:
            out.append(f"<em>{inline(m['i'])}</em>")
        else:
            out.append(_link(m))
        last = m.end()
    out.append(html.escape(text[last:]))
    return "".join(out)


def inline_html(text: str | None) -> str | None:
    """HTML of `inline(text)` only when there is markup; plain text gives `None` (the JS uses `textContent`)."""
    if not text:
        return None
    out = inline(text)
    return out if out != html.escape(text) else None


# the inline marks anywhere, and what opens a block at the start of a word (`# `, `- `, `> `, `~~~`, `1. `)
_MARKS = re.compile(r"[\\`*\[\]]|(?<!\S)[#>~_-]|(?<=\d)[.)](?=\s|$)")


def markdown_escape(text: str) -> str:
    """`text` with a backslash before what Markdown would read as a mark, so it is drawn as it is.

    For text the app did not write (a name someone typed, a Windows path), in `Markdown` and in the titles and
    descriptions that take inline marks: `Alert(f"**{markdown_escape(name)}** joined")`. It can stand inside bold,
    italic and the text of a link, but not between backticks, where a backslash is a character like any other.
    """
    return _MARKS.sub(r"\\\g<0>", text)


_HEADING = re.compile(r"^(#{1,4})[ \t]+(.*)$")  # the closing `#` goes out with rstrip: in one regex it costs cubic time
_BULLET = re.compile(r"^\s*[-*]\s+(.*)")
_ORDERED = re.compile(r"^\s*\d+[.)]\s+(.*)")
_RULE = re.compile(r"^\s*(?:-{3,}|\*{3,}|_{3,})\s*$")
# indented: a fence inside a list item; the fence character again in the line makes it text (```a```), not a block
FENCE = re.compile(r"^(?P<indent>\s*)(?P<mark>`{3,}(?=[^`]*$)|~{3,}(?=[^~]*$))\s*(?P<lang>\w*)")
_START = re.compile(r"\s*(\d{1,9})")


def closes_fence(mark: str, line: str) -> bool:
    """Whether `line` ends the block that the fence `mark` opened: the same character, at least as long, alone."""
    line = line.strip()
    return line.startswith(mark) and not line.strip(mark[0])


def _is_block_start(line: str) -> bool:
    return bool(
        _HEADING.match(line)
        or FENCE.match(line)
        or _RULE.match(line)
        or _BULLET.match(line)
        or _ORDERED.match(line)
        or line.startswith(">")
    )


def _next_filled(lines: list[str], i: int) -> int:
    while i < len(lines) and not lines[i].strip():
        i += 1
    return i


def _indent(line: str) -> int:
    return len(line) - len(line.lstrip())


def _continued(lines: list[str], i: int, column: int) -> tuple[str, int]:
    """After a blank line: the lines indented to the item's content `column` belong to the item (CommonMark). They
    render as blocks: a paragraph, a fence, a nested list."""
    block: list[str] = []
    while (j := _next_filled(lines, i)) < len(lines) and _indent(lines[j]) >= column:
        block += [line[column:] for line in lines[i : j + 1]]
        i = j + 1
    return render_markdown("\n".join(block)), i


def _list(lines: list[str], i: int, pattern: re.Pattern[str], tag: str) -> tuple[str, int]:
    """`<ul>` or `<ol>` (with `start`, as in the source). An item goes on with the lines that are not a block start (a
    lazy continuation, as in CommonMark), with fenced code that is indented, and with the blocks indented to its
    content after a blank line. A blank line between items keeps the list."""
    first = _START.match(lines[i]) if tag == "ol" else None
    start = f' start="{int(first[1])}"' if first and int(first[1]) != 1 else ""
    items: list[str] = []
    while i < len(lines) and (m := pattern.match(lines[i])):
        text, out = [m[1]], ""
        i += 1
        while i < len(lines) and lines[i].strip():
            if lines[i][0].isspace() and (fence := FENCE.match(lines[i])):
                code, i = _fence(lines, i, fence)
                out += inline(" ".join(text)) + code
                text = []
            elif _is_block_start(lines[i]):
                break
            else:
                text.append(lines[i].strip())
                i += 1
        body, i = _continued(lines, i, m.start(1))
        items.append(f"<li>{out}{inline(' '.join(text))}{body}</li>")
        if (j := _next_filled(lines, i)) < len(lines) and pattern.match(lines[j]):
            i = j
    return f"<{tag}{start}>{''.join(items)}</{tag}>", i


def _fence(lines: list[str], i: int, m: re.Match[str]) -> tuple[str, int]:
    indent, lang = len(m["indent"]), m["lang"]
    body: list[str] = []
    i += 1
    while i < len(lines) and not closes_fence(m["mark"], lines[i]):
        body.append(lines[i][min(indent, len(lines[i]) - len(lines[i].lstrip())) :])  # the indent of the fence goes out
        i += 1
    code = "\n".join(body)
    if lang == "mermaid":  # the Markdown JS draws the diagram (components/embeds.py)
        return f'<div class="ui-mermaid" data-mermaid="{html.escape(code, quote=True)}"></div>', i + 1
    return code_block(code, lang), i + 1


_TAGS = re.compile(r"<[^>]+>")
MAX_SLUG = 48  # characters of a heading id after `md-`


def _heading(level: int, text: str, seen: dict[str, int] | None) -> str:
    """`<hN>`; with `seen` it gets a stable id `md-<slug>` (`-2`, `-3`... for a repeated title)."""
    text = text.rstrip()
    bare = text.rstrip("#")
    body = inline(bare.rstrip() if not bare or bare[-1].isspace() else text)  # `## Title ##`, but not `# C#`
    if seen is None:
        return f"<h{level}>{body}</h{level}>"
    plain = html.unescape(_TAGS.sub("", body)).lower()
    slug = re.sub(r"\W+", "-", plain).strip("-")[:MAX_SLUG].strip("-") or "section"
    seen[slug] = seen.get(slug, 0) + 1
    return f'<h{level} id="md-{slug}{"" if seen[slug] == 1 else f"-{seen[slug]}"}">{body}</h{level}>'


def _block(lines: list[str], i: int, seen: dict[str, int] | None = None) -> tuple[str, int]:
    line = lines[i]
    if m := FENCE.match(line):
        return _fence(lines, i, m)
    if m := _HEADING.match(line):
        return _heading(len(m[1]), m[2], seen), i + 1
    if _RULE.match(line):
        return "<hr>", i + 1
    for pattern, tag in ((_BULLET, "ul"), (_ORDERED, "ol")):
        if pattern.match(line):
            return _list(lines, i, pattern, tag)
    if line.startswith(">"):
        quote: list[str] = []
        while i < len(lines) and lines[i].startswith(">"):
            quote.append(lines[i][1:].strip())
            i += 1
        return f"<blockquote>{inline(' '.join(quote))}</blockquote>", i
    para = [line.strip()]
    i += 1
    while i < len(lines) and lines[i].strip() and not _is_block_start(lines[i]):
        para.append(lines[i].strip())
        i += 1
    return f"<p>{inline(' '.join(para))}</p>", i


def render_markdown(text: str, *, ids: bool = False) -> str:
    """Subset of Markdown → safe HTML. `ids=True` gives each heading an id (`markdown_outline` lists them)."""
    lines = text.replace("\r\n", "\n").split("\n")
    out: list[str] = []
    seen: dict[str, int] | None = {} if ids else None
    i = 0
    while i < len(lines):
        if not lines[i].strip():
            i += 1
            continue
        chunk, i = _block(lines, i, seen)
        out.append(chunk)
    return "".join(out)


_HEADING_TAG = re.compile(r'<h([1-4]) id="([^"]+)">(.*?)</h\1>')


def markdown_outline(text: str) -> tuple[tuple[int, str, str], ...]:
    """The headings of a Markdown text as `(level, text, id)`; the ids are the ones `Markdown` puts on its headings."""
    return tuple(
        (int(level), html.unescape(_TAGS.sub("", body)), ident)
        for level, ident, body in _HEADING_TAG.findall(render_markdown(text, ids=True))
    )
