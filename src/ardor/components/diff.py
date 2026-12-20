"""Diff: diferença entre dois textos, calculada com `difflib`; o JS só desenha.

O código de cada linha vai ao JS já escapado e com o destaque de sintaxe (`highlight`), como no `Code`.
"""

from __future__ import annotations

import difflib
import re
from typing import Any, Literal

from ..tree import Node
from .markdown import highlight

type DiffMode = Literal["unified", "split"]

# Acima disto (caracteres nas duas versões) não se marca o trecho alterado dentro da linha: o custo cresce rápido.
MAX_INTRALINE_CHARS = 10_000
_MAX_INTRALINE_LINE = 200  # e linhas maiores que isto também ficam sem a marca (12 de 2 mil levavam 4,5 s)
_AUTOJUNK_LINES = 2_000  # acima disto o difflib descarta linhas muito repetidas: sem isso o custo é quadrático
_HTML_PART = re.compile(r"<[^>]*>|&[#\w]+;|.", re.DOTALL)


def _mark(html: str, spans: list[tuple[int, int]]) -> str:
    """Envolve em `<mark>` os caracteres (do texto, não das tags) dentro de `spans`, fechando em volta de cada tag."""
    out: list[str] = []
    pos = 0
    on = False
    for part in _HTML_PART.findall(html):
        if part.startswith("<"):
            out.append("</mark>" * on + part + "<mark>" * on)  # a tag não pode ficar cortada ao meio da marca
            continue
        want = any(a <= pos < b for a, b in spans)
        if want != on:
            out.append("<mark>" if want else "</mark>")
            on = want
        out.append(part)
        pos += 1
    out.append("</mark>" * on)
    return "".join(out).replace("<mark></mark>", "")


def _changed(old: str, new: str) -> tuple[list[tuple[int, int]], list[tuple[int, int]]]:
    """Os trechos que diferem entre duas linhas, em posições do texto de cada uma."""
    matcher = difflib.SequenceMatcher(None, old, new, autojunk=False)
    left, right = [], []
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag != "equal":
            left.append((i1, i2))
            right.append((j1, j2))
    return left, right


def _line(kind: str, text: str, lang: str, a: int | None, b: int | None, spans=None) -> dict[str, Any]:
    html = highlight(text, lang)
    return {"k": kind, "a": a, "b": b, "h": _mark(html, spans) if spans else html}


def _replace(old: list[str], new: list[str], i: int, j: int, lang: str, intra: bool) -> list[dict[str, Any]]:
    """Bloco trocado: remoções e depois adições; as linhas pareadas (1ª com 1ª...) ganham a marca de trecho."""
    dels, adds = [], []
    for n in range(max(len(old), len(new))):
        spans = ([], [])
        if intra and n < len(old) and n < len(new) and max(len(old[n]), len(new[n])) <= _MAX_INTRALINE_LINE:
            spans = _changed(old[n], new[n])
        if n < len(old):
            dels.append(_line("del", old[n], lang, i + n + 1, None, spans[0]))
        if n < len(new):
            adds.append(_line("add", new[n], lang, None, j + n + 1, spans[1]))
    return dels + adds


def _fold(rows: list[dict[str, Any]], start: int, stop: int) -> dict[str, Any]:
    return {"k": "fold", "n": stop - start, "rows": rows[start:stop]}


def _collapse(rows: list[dict[str, Any]], context: int) -> list[dict[str, Any]]:
    """Troca por uma dobra (`fold`) cada sequência de linhas iguais além do `context` junto às mudanças."""
    out: list[dict[str, Any]] = []
    n = len(rows)
    i = 0
    while i < n:
        if rows[i]["k"] != "ctx":
            out.append(rows[i])
            i += 1
            continue
        j = i
        while j < n and rows[j]["k"] == "ctx":
            j += 1
        head = 0 if i == 0 else context  # o que fica visível antes da mudança anterior e depois dela
        tail = 0 if j == n else context
        if j - i > head + tail:
            out += [*rows[i : i + head], _fold(rows, i + head, j - tail), *rows[j - tail : j]]
        else:
            out += rows[i:j]
        i = j
    return out


def _hidden_change(before: str, after: str) -> str | None:
    """O que mudou quando as linhas são iguais mas o texto não: `splitlines` não vê o fim de linha."""
    if before == after or before.splitlines() != after.splitlines():
        return None
    if before.replace("\r\n", "\n") != after.replace("\r\n", "\n"):
        return "Only the line break at the end of the file changed"
    return "Only the line endings changed (CRLF and LF)"


def diff_rows(before: str, after: str, lang: str = "", context: int = 3) -> list[dict[str, Any]]:
    """As linhas do diff: `ctx`, `del`, `add` e `fold` (com as linhas iguais escondidas em `rows`)."""
    old, new = before.splitlines(), after.splitlines()
    intra = len(before) + len(after) <= MAX_INTRALINE_CHARS
    rows: list[dict[str, Any]] = []
    junk = len(old) + len(new) > _AUTOJUNK_LINES
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, old, new, autojunk=junk).get_opcodes():
        if tag == "equal":
            rows += [_line("ctx", old[i1 + n], lang, i1 + n + 1, j1 + n + 1) for n in range(i2 - i1)]
        else:
            rows += _replace(old[i1:i2], new[j1:j2], i1, j1, lang, intra)
    return _collapse(rows, context)


class Diff(Node):
    """Diferença entre `before` e `after` (texto ou código), com números das duas versões.

    - `language`: linguagem do destaque de sintaxe (as do `Code`).
    - `filename`: nome mostrado no cabeçalho, ao lado de `+n −m` e do botão de copiar o texto novo.
    - `mode`: "unified" (padrão, uma coluna) ou "split" (antes e depois lado a lado).
    - `context`: linhas iguais mantidas em volta de cada mudança; o resto vira "N linhas iguais" e abre ao clicar.
    - `wrap`: quebra linhas longas em vez de rolar na horizontal.

    Textos acima de `MAX_INTRALINE_CHARS` não ganham a marca do trecho alterado dentro da linha. Quando só o
    fim das linhas mudou (CRLF e LF, ou a quebra no fim do arquivo), o cabeçalho diz isso.
    """

    kind = "diff"

    def __init__(
        self,
        before: str = "",
        after: str = "",
        *,
        language: str = "",
        filename: str = "",
        mode: DiffMode = "unified",
        context: int = 3,
        wrap: bool = False,
        **props: Any,
    ) -> None:
        if mode not in ("unified", "split"):
            raise ValueError(f"Diff: mode é 'unified' ou 'split', veio {mode!r}")
        if isinstance(context, bool) or not isinstance(context, int) or context < 0:
            raise ValueError(f"Diff: context deve ser um inteiro >= 0, veio {context!r}")
        rows = diff_rows(before, after, language, context)
        flat = [r for row in rows for r in (row["rows"] if row["k"] == "fold" else [row])]
        super().__init__(
            rows=rows,
            mode=mode,
            wrap=bool(wrap),
            filename=filename or None,
            added=sum(r["k"] == "add" for r in flat),
            removed=sum(r["k"] == "del" for r in flat),
            copy=after,
            note=_hidden_change(before, after),
            **props,
        )
