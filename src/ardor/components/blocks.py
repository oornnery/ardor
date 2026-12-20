"""BlockEditor: editor de texto em blocos (parágrafo, títulos, listas, tarefa, citação, código, aviso, divisor).

O texto de cada bloco vai e volta como markdown restrito de linha (negrito, itálico, código e link): nunca HTML.
Link só vira link na página com http, https ou mailto; qualquer outro (`javascript:`, relativo) fica como texto.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any, Literal, cast

from ..icons import icon_svg
from ..tree import Node, bind
from .markdown import highlight

type Handler = Callable[..., Any]
type BlockType = Literal[
    "paragraph", "h1", "h2", "h3", "bullet", "number", "todo", "quote", "code", "callout", "divider"
]

BLOCK_TYPES = ("paragraph", "h1", "h2", "h3", "bullet", "number", "todo", "quote", "code", "callout", "divider")
LISTS = ("bullet", "number", "todo")
MAX_BLOCKS = 500  # blocos por documento
MAX_TEXT = 20_000  # caracteres por bloco
MAX_ID = 64  # caracteres do id
MAX_INDENT = 2  # níveis de recuo de um item de lista
_LANGUAGE = re.compile(r"[\w+#.-]{0,32}")
_MD_PREFIX = {"h1": "# ", "h2": "## ", "h3": "### ", "bullet": "- ", "todo": "- [ ] ", "quote": "> "}


@dataclass(frozen=True, slots=True)
class Block:
    """Um bloco do `BlockEditor`. `id` é único no documento; `text` é markdown de linha (código aceita várias).

    `checked` só vale em `todo`, `language` só em `code` e `indent` (0 a `MAX_INDENT`) só em listas.
    """

    id: str
    type: BlockType = "paragraph"
    text: str = ""
    checked: bool = False
    language: str = ""
    indent: int = 0

    def __post_init__(self) -> None:
        _check_block(self)


def _check_block(b: Block) -> None:
    if not isinstance(b.id, str) or not 0 < len(b.id) <= MAX_ID:
        raise ValueError(f"id de bloco inválido: use um texto de 1 a {MAX_ID} caracteres")
    if b.type not in BLOCK_TYPES:
        raise ValueError(f"tipo de bloco desconhecido: {b.type!r}")
    if not isinstance(b.text, str) or len(b.text) > MAX_TEXT:
        raise ValueError(f"texto do bloco inválido (no máximo {MAX_TEXT} caracteres)")
    if b.type != "code" and "\n" in b.text:
        raise ValueError("só o bloco de código tem várias linhas")
    if not isinstance(b.checked, bool) or (b.checked and b.type != "todo"):
        raise ValueError("`checked` só vale em tarefa")
    if not isinstance(b.language, str) or not _LANGUAGE.fullmatch(b.language) or (b.language and b.type != "code"):
        raise ValueError("`language` inválida (só em código, até 32 letras, números ou + # . -)")
    if isinstance(b.indent, bool) or not isinstance(b.indent, int) or not 0 <= b.indent <= MAX_INDENT:
        raise ValueError(f"recuo fora de 0 a {MAX_INDENT}")
    if b.indent and b.type not in LISTS:
        raise ValueError("recuo só em itens de lista")


def _clean_blocks(data: object) -> tuple[Block, ...]:
    """Valida a lista que vem da página (dicionários) e devolve os `Block`; qualquer defeito levanta ValueError."""
    if not isinstance(data, (list, tuple)) or len(data) > MAX_BLOCKS:
        raise ValueError(f"os blocos são uma lista de até {MAX_BLOCKS}")
    out = tuple(b if isinstance(b, Block) else _from_dict(b) for b in data)
    if len({b.id for b in out}) != len(out):
        raise ValueError("ids de bloco repetidos")
    return out


def _from_dict(item: object) -> Block:
    keys = {"id", "type", "text", "checked", "language", "indent"}
    if not isinstance(item, dict) or not item.keys() <= keys:
        raise ValueError("bloco inválido")
    try:
        return Block(**item)
    except TypeError as exc:  # campo faltando (ex.: sem `id`)
        raise ValueError("bloco inválido") from exc


def _json(b: Block) -> dict[str, Any]:
    return {
        k: v for k, v in (("text", b.text), ("checked", b.checked), ("language", b.language), ("indent", b.indent)) if v
    } | {
        "id": b.id,
        "type": b.type,
    }


def blocks_to_markdown(blocks: Iterable[Block]) -> str:
    """O documento como markdown (tarefa é `- [x]`, aviso é `> [!NOTE]`, itens recuam 2 espaços por nível)."""
    out: list[str] = []
    runs: dict[int, int] = {}  # numeração por recuo, na sequência de itens numerados
    prev = ""
    for b in blocks:
        runs = runs if b.type == "number" else {}
        pad = "  " * b.indent
        if b.type == "number":
            runs = {k: v for k, v in runs.items() if k <= b.indent}
            runs[b.indent] = runs.get(b.indent, 0) + 1
            text = f"{pad}{runs[b.indent]}. {b.text}"
        elif b.type == "code":
            text = f"```{b.language}\n{b.text}\n```"
        elif b.type == "divider":
            text = "---"
        elif b.type == "callout":
            text = f"> [!NOTE] {b.text}"
        else:
            prefix = "- [x] " if b.checked else _MD_PREFIX.get(b.type, "")
            text = f"{pad}{prefix}{b.text}"
        out.append(("\n" if b.type in LISTS and b.type == prev else "\n\n") + text if out else text)
        prev = b.type
    return "".join(out)


_MD_LINE = [  # (regex, tipo): a primeira que casar vence
    (re.compile(r"^(?P<i> *)(?:- \[(?P<c>[ xX])\] )(?P<t>.*)$"), "todo"),
    (re.compile(r"^(?P<i> *)[-*] (?P<t>.*)$"), "bullet"),
    (re.compile(r"^(?P<i> *)\d+[.)] (?P<t>.*)$"), "number"),
    (re.compile(r"^(?P<h>#{1,3}) (?P<t>.*)$"), "h"),
    (re.compile(r"^> \[!\w+\] ?(?P<t>.*)$"), "callout"),
    (re.compile(r"^> ?(?P<t>.*)$"), "quote"),
]


def markdown_to_blocks(text: str) -> tuple[Block, ...]:
    """Lê o markdown que `blocks_to_markdown` escreve (e o parecido): uma linha, um bloco; cerca ``` vira código."""
    lines = text.replace("\r\n", "\n").split("\n")
    out: list[Block] = []
    i = 0
    while i < len(lines):
        line, i = lines[i], i + 1
        if not line.strip():
            continue
        new = f"b{len(out) + 1}"
        if line.startswith("```"):
            body = []
            while i < len(lines) and not lines[i].startswith("```"):
                body, i = [*body, lines[i]], i + 1
            out.append(Block(new, "code", "\n".join(body), language=line[3:].strip()))
            i += 1
        elif re.fullmatch(r"-{3,}", line.strip()):
            out.append(Block(new, "divider"))
        else:
            out.append(_line_block(new, line))
    return _clean_blocks(out)


def _line_block(new: str, line: str) -> Block:
    for pattern, kind in _MD_LINE:
        if m := pattern.match(line):
            g = m.groupdict()
            if kind == "h":
                return Block(new, cast(BlockType, f"h{len(g['h'])}"), g["t"])
            indent = min(len(g.get("i") or "") // 2, MAX_INDENT)
            done = kind == "todo" and (g.get("c") or " ") in "xX"
            return Block(new, cast(BlockType, kind), g["t"], checked=done, indent=indent)
    return Block(new, "paragraph", line.strip())


class BlockEditor(Node):
    """Editor de texto em blocos: cada parágrafo é um bloco (título, lista, tarefa, citação, código, aviso, divisor).

    `BlockEditor(Dash.doc)` com `doc: tuple[Block, ...]` no estado grava sozinho; com um valor, `on_change(state,
    blocks)` recebe a tupla nova, já validada (tipos conhecidos, ids únicos, tamanhos); o que não vale levanta
    ValueError. Link que não é http, https ou mailto fica como texto. Digite `/` num bloco vazio para escolher o tipo,
    ou use os atalhos de markdown (`# `, `- `, `1. `, `[] `, `> `, três crases, `---`). A alça à esquerda arrasta o
    bloco; Alt+setas também o movem. Esc e depois Tab saem do editor. Ctrl+B, Ctrl+I, Ctrl+E (código) e Ctrl+K
    (link) formatam o trecho selecionado. `readonly=True` só mostra.
    """

    kind = "block_editor"

    def __init__(
        self,
        blocks: Any,
        *,
        on_change: Handler | None = None,
        placeholder: str = "Digite “/” para ver os blocos",
        readonly: bool = False,
        **props: Any,
    ) -> None:
        current, setter = bind(blocks, kind="BlockEditor")
        items = _clean_blocks(current)
        hl = {b.id: [b.text, highlight(b.text, b.language)] for b in items if b.type == "code"}
        super().__init__(
            blocks=[_json(b) for b in items],
            hl=hl,
            placeholder=placeholder,
            readonly=readonly or None,
            max_indent=MAX_INDENT,
            max_blocks=MAX_BLOCKS,
            max_text=MAX_TEXT,
            grip_icon=icon_svg("grip-vertical"),
            plus_icon=icon_svg("plus"),
            **props,
        )
        if not readonly:
            self.on("change", on_change or setter, clean=_clean_blocks)
