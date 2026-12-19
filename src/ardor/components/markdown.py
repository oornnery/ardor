"""Markdown e destaque de código, feitos no Python. A saída é HTML pronto para `innerHTML`.

Todo texto do usuário passa por `html.escape` antes de entrar; só as tags escritas aqui são confiáveis.
Links aceitam só http, https e mailto: o resto fica como texto.
"""

from __future__ import annotations

import html
import re

_KEYWORDS = {
    "python": "and as assert async await break class continue def del elif else except finally for from global if "
    "import in is lambda None nonlocal not or pass raise return try while with yield True False match case",
    "js": "async await break case catch class const continue default delete do else export extends finally for "
    "function if import in instanceof let new of return static super switch this throw try typeof var void while "
    "yield null undefined true false",
    "json": "true false null",
    "bash": "if then else elif fi for while do done case esac function in return export local echo cd",
}
_ALIASES = {
    "py": "python",
    "javascript": "js",
    "ts": "js",
    "typescript": "js",
    "sh": "bash",
    "shell": "bash",
    "zsh": "bash",
}
_COMMENT = {"python": r"#[^\n]*", "bash": r"#[^\n]*", "js": r"//[^\n]*|/\*.*?\*/", "json": r"(?!)"}
_STRING = r"\"\"\".*?\"\"\"|'''.*?'''|\"(?:\\.|[^\"\\\n])*\"|'(?:\\.|[^'\\\n])*'"
_NUMBER = r"\b\d+(?:\.\d+)?\b"


def _pattern(lang: str) -> re.Pattern[str]:
    strings = _STRING + ("|`(?:\\\\.|[^`\\\\])*`" if lang == "js" else "")
    words = "|".join(_KEYWORDS[lang].split())
    return re.compile(f"(?P<c>{_COMMENT[lang]})|(?P<s>{strings})|(?P<n>{_NUMBER})|(?P<k>\\b(?:{words})\\b)", re.DOTALL)


_PATTERNS = {lang: _pattern(lang) for lang in _KEYWORDS}


def highlight(text: str, lang: str = "") -> str:
    """Escapa o código e envolve comentário, string, número e palavra-chave em `<span class="tk-…">`.

    Só python, js, json e bash têm destaque; outra linguagem sai só escapada.
    """
    lang = _ALIASES.get(lang.lower(), lang.lower())
    pattern = _PATTERNS.get(lang)
    if pattern is None:
        return html.escape(text)
    out: list[str] = []
    last = 0
    for m in pattern.finditer(text):
        out.append(html.escape(text[last : m.start()]))
        out.append(f'<span class="tk-{m.lastgroup}">{html.escape(m.group())}</span>')
        last = m.end()
    out.append(html.escape(text[last:]))
    return "".join(out)


def code_block(text: str, lang: str = "") -> str:
    """Bloco de código com botão de copiar (o JS liga o clique em `.ui-code-copy`)."""
    label = f'<span class="ui-code-lang">{html.escape(lang)}</span>' if lang else ""
    return (
        '<div class="ui-code-block">'
        f'{label}<button type="button" class="ui-code-copy" aria-label="Copiar código"></button>'
        f'<pre class="ui-code"><code>{highlight(text, lang)}</code></pre></div>'
    )


_INLINE = re.compile(
    r"`(?P<code>[^`]+)`|\*\*(?P<b>.+?)\*\*|\*(?P<i>[^*\s](?:[^*]*[^*\s])?)\*|\[(?P<t>[^\]]+)\]\((?P<u>[^)\s]+)\)"
)
_SAFE_LINK = re.compile(r"^(?:https?:|mailto:)", re.IGNORECASE)


def _link(m: re.Match[str]) -> str:
    if not _SAFE_LINK.match(m["u"]):
        return html.escape(m.group())  # esquema não permitido: vira texto
    url = html.escape(m["u"], quote=True)
    return f'<a href="{url}" target="_blank" rel="noopener noreferrer">{inline(m["t"])}</a>'


def inline(text: str) -> str:
    """Negrito, itálico, código e link dentro de uma linha."""
    out: list[str] = []
    last = 0
    for m in _INLINE.finditer(text):
        out.append(html.escape(text[last : m.start()]))
        if m["code"]:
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
    """HTML de `inline(text)` só quando há marcação; texto puro dá `None` (o JS usa `textContent`)."""
    if not text:
        return None
    out = inline(text)
    return out if out != html.escape(text) else None


_HEADING = re.compile(r"^(#{1,4})\s+(.*?)\s*#*\s*$")
_BULLET = re.compile(r"^\s*[-*]\s+(.*)")
_ORDERED = re.compile(r"^\s*\d+[.)]\s+(.*)")
_RULE = re.compile(r"^\s*(?:-{3,}|\*{3,}|_{3,})\s*$")
_FENCE = re.compile(r"^```\s*(\w*)")


def _is_block_start(line: str) -> bool:
    return bool(
        _HEADING.match(line)
        or _FENCE.match(line)
        or _RULE.match(line)
        or _BULLET.match(line)
        or _ORDERED.match(line)
        or line.startswith(">")
    )


def _take(lines: list[str], i: int, pattern: re.Pattern[str]) -> tuple[list[str], int]:
    items: list[str] = []
    while i < len(lines) and (m := pattern.match(lines[i])):
        items.append(m[1])
        i += 1
    return items, i


def _fence(lines: list[str], i: int) -> tuple[str, int]:
    m = _FENCE.match(lines[i])
    lang = m[1] if m else ""
    body: list[str] = []
    i += 1
    while i < len(lines) and not lines[i].startswith("```"):
        body.append(lines[i])
        i += 1
    code = "\n".join(body)
    if lang == "mermaid":  # o JS do Markdown desenha o diagrama (components/embeds.py)
        return f'<div class="ui-mermaid" data-mermaid="{html.escape(code, quote=True)}"></div>', i + 1
    return code_block(code, lang), i + 1


def _block(lines: list[str], i: int) -> tuple[str, int]:
    line = lines[i]
    if _FENCE.match(line):
        return _fence(lines, i)
    if m := _HEADING.match(line):
        level = len(m[1])
        return f"<h{level}>{inline(m[2])}</h{level}>", i + 1
    if _RULE.match(line):
        return "<hr>", i + 1
    for pattern, tag in ((_BULLET, "ul"), (_ORDERED, "ol")):
        if pattern.match(line):
            items, i = _take(lines, i, pattern)
            return f"<{tag}>" + "".join(f"<li>{inline(t)}</li>" for t in items) + f"</{tag}>", i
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


def render_markdown(text: str) -> str:
    """Subconjunto de Markdown → HTML seguro."""
    lines = text.replace("\r\n", "\n").split("\n")
    out: list[str] = []
    i = 0
    while i < len(lines):
        if not lines[i].strip():
            i += 1
            continue
        chunk, i = _block(lines, i)
        out.append(chunk)
    return "".join(out)
