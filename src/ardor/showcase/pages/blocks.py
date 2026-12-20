"""BlockEditor: editor de texto em blocos."""

from __future__ import annotations

from ardor import (
    Badge,
    Block,
    BlockEditor,
    Button,
    Code,
    Row,
    State,
    Text,
    blocks_to_markdown,
)

from ..kit import demo, page
from ..registry import docs

DOC = (
    Block("t", "h1", "Notas do sprint"),
    Block(
        "p",
        "paragraph",
        "Escreva em **blocos**: *itálico*, `código` e [links](https://example.com) cabem em cada linha.",
    ),
    Block("c", "callout", "Digite / num bloco vazio para escolher o tipo, ou use # , - , 1. , [] , > e ---."),
    Block("h", "h2", "Para fazer"),
    Block("k1", "todo", "Revisar o menu de tipos", checked=True),
    Block("k2", "todo", "Arrastar um bloco pela alça à esquerda"),
    Block("l1", "bullet", "Itens de lista"),
    Block("l2", "bullet", "Tab recua, Shift+Tab volta", indent=1),
    Block("q", "quote", "Quem escreve em blocos nunca perde o lugar."),
    Block("x", "code", 'def ola(nome):\n    return f"Olá, {nome}"', language="python"),
    Block("d", "divider"),
    Block("e", "paragraph", "Fim."),
)
SMALL = (Block("a", "paragraph", "Só leitura: nada aqui muda."), Block("b", "bullet", "Item"))


class BlocksState(State):
    doc: tuple[Block, ...] = DOC
    markdown: str = ""
    changes: int = 0

    def edited(self, blocks: tuple[Block, ...]) -> None:
        self.doc = blocks
        self.changes += 1

    def export(self) -> None:
        self.markdown = blocks_to_markdown(self.doc)


def words(blocks: tuple[Block, ...]) -> int:
    return sum(len(b.text.split()) for b in blocks if b.type != "divider")


def blocks_basic(s):
    with Row(gap=2, align="center"):
        yield Badge(f"{len(s.blocks.doc)} blocos", tone="secondary")
        yield Badge(f"{words(s.blocks.doc)} palavras", tone="secondary")
        yield Text(f"{s.blocks.changes} edições", muted=True, size="sm")
        yield Button("Exportar markdown", variant="outline", size="sm", on_click=BlocksState.export)
    yield BlockEditor(s.blocks.doc, on_change=BlocksState.edited, key="editor")
    if s.blocks.markdown:
        yield Code(s.blocks.markdown, lang="markdown")


def blocks_bound(s):
    yield BlockEditor(BlocksState.doc, placeholder="Escreva aqui…")


def blocks_readonly(s):
    yield BlockEditor(SMALL, readonly=True)


@docs("blocks", "BlockEditor")
def block_editor(s):
    yield page(
        "BlockEditor",
        "Editor de texto em blocos: cada parágrafo é um bloco. Enter cria o próximo, Backspace no começo volta a "
        "parágrafo e depois junta com o de cima, as setas passam de um bloco ao outro, `/` abre o menu de tipos e "
        "a alça à esquerda arrasta (ou Alt+setas).",
        demo(
            blocks_basic,
            "Padrão",
            "`on_change(state, blocks)` recebe a tupla nova, já validada; a contagem e o markdown saem do estado.",
        ),
        demo(
            blocks_bound, "Ligado a um campo", "`BlockEditor(Dash.doc)` grava sozinho: as duas telas dividem o texto."
        ),
        demo(blocks_readonly, "Só leitura", "`readonly=True` mostra os blocos sem editar."),
        props={
            "blocks": "Tupla de `Block(id, type, text, checked, language, indent)` (um campo do estado ou um valor).",
            "on_change": "Handler `(state, blocks)`; o Python valida tipos, ids, tamanhos e links.",
            "placeholder": "Texto do bloco de parágrafo vazio.",
            "readonly": "Só mostra; sem alças, menu nem edição.",
        },
        also=("Block", "blocks_to_markdown", "markdown_to_blocks"),
    )
