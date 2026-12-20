"""TreeTable: tabela com linhas em árvore."""

from __future__ import annotations

from datetime import date

from ardor import State, TableColumn, Text, TreeRow, TreeTable

from ..kit import demo, page
from ..registry import docs


def file(name: str, size: int, day: int, kind: str = "Arquivo") -> TreeRow:
    return TreeRow(name, {"name": name, "size": size, "date": date(2026, 12, day), "kind": kind})


def folder(name: str, day: int, *children: TreeRow) -> TreeRow:
    size = sum(row.cells["size"] for row in children)
    return TreeRow(name, {"name": name, "size": size, "date": date(2026, 12, day), "kind": "Pasta"}, children)


FILES = (
    folder(
        "src",
        18,
        folder("ardor", 18, file("app.py", 12400, 18), file("tree.py", 31800, 17), file("theme.py", 8200, 12)),
        file("main.py", 940, 5),
    ),
    folder("docs", 14, file("guia.md", 5600, 14), file("api.md", 22100, 9)),
    file("pyproject.toml", 2300, 19),
)
COLUMNS = (
    TableColumn("name", "Nome"),
    TableColumn("size", "Tamanho", width=110, format=lambda n: f"{n / 1024:.1f} KB"),
    TableColumn("date", "Modificado", width=130, format="date"),
    TableColumn("kind", "Tipo", width=100, badge={"Pasta": "secondary"}),
)


class TreeTableState(State):
    open: tuple[str, ...] = ("src",)
    picked: str | None = "main.py"
    open_all: tuple[str, ...] = ("src", "ardor", "docs")


def treetable_basic(s):
    yield TreeTable(FILES, COLUMNS, expanded=TreeTableState.open, selected=TreeTableState.picked, label="Arquivos")
    yield Text(
        f"Abertas: {', '.join(s.treetable.open) or 'nenhuma'} | selecionada: {s.treetable.picked}",
        muted=True,
        size="sm",
    )


def treetable_open(s):
    yield TreeTable(FILES, COLUMNS, expanded=TreeTableState.open_all, label="Tudo aberto")


def treetable_local(s):
    yield TreeTable(FILES, COLUMNS, label="Sem estado")


@docs("data", "TreeTable")
def treetable_page(s):
    yield page(
        "TreeTable",
        "Tabela com linhas em árvore: recuo e seta na primeira coluna, o resto como na `Table`.",
        demo(
            treetable_basic,
            "Pastas e arquivos",
            "Setas: cima/baixo andam, direita abre ou desce ao filho, esquerda fecha ou sobe; Enter seleciona.",
            width=48,
        ),
        demo(treetable_open, "Começando aberta", "`expanded` com os ids que já nascem abertos.", width=48),
        demo(
            treetable_local,
            "Sem estado",
            "Sem `expanded` ligado a um campo, a página abre e fecha as linhas sozinha.",
            width=48,
        ),
        props={
            "rows": "Lista de `TreeRow(id, cells, children)`; `cells` é dict, tupla ou objeto, como na `Table`.",
            "columns": "Lista de `TableColumn`; a primeira leva o recuo e a seta.",
            "expanded": (
                "Ids abertos; liga a um campo do estado, que a tabela grava ao abrir e fechar. "
                "Sem ligação, só define as que nascem abertas e a página abre e fecha sozinha."
            ),
            "selected": "Id da linha selecionada; liga a um campo do estado.",
            "on_expand": "`on_expand(state, id, aberto)`: troca a gravação automática de `expanded`.",
            "on_select": "`on_select(state, id)`: troca a gravação automática de `selected`.",
        },
    )
