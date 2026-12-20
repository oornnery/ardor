"""TreeTable: tabela com linhas em árvore (padrão `treegrid` da WAI-ARIA).

Com `expanded` ligado a um campo (ou `on_expand`), só as linhas visíveis (as raízes e os filhos das linhas
abertas) vão para a página. Sem isso, vão todas e a página abre e fecha sozinha.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass
from typing import Any

from ..tree import Node, bind
from .data import Handler, TableColumn, _tree_pick_handler, _tree_toggle_handler


@dataclass(frozen=True, slots=True)
class TreeRow:
    """Linha da `TreeTable`: `TreeRow("src", {"name": "src", "size": 0}, [TreeRow(...)])`.

    `cells` é o que a `Table` aceita como linha (dict, tupla ou objeto): cada `TableColumn` lê a sua parte.
    """

    id: Any
    cells: Any = ()
    children: Sequence[TreeRow] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "children", tuple(self.children))


def _walk(rows: Iterable[TreeRow]) -> Iterator[TreeRow]:
    for row in rows:
        yield row
        yield from _walk(row.children)


class TreeTable(Node):
    """Tabela em árvore: a primeira coluna leva o recuo por nível e a seta de abrir/fechar.

    `TreeTable(rows, columns, expanded=Files.open, selected=Files.picked)`: `rows` são `TreeRow`; as colunas
    são `TableColumn` (formato, alinhamento e `badge` como na `Table`). `expanded` (ids abertos) e `selected`
    (id da linha) ligam ao estado e gravam sozinhos; `on_expand(state, id, aberto)` e `on_select(state, id)`
    os substituem. Sem `expanded` ligado a um campo nem `on_expand`, a página abre e fecha as linhas sozinha
    (como a `Tree`) e `expanded` só diz quais nascem abertas.

    Teclado: cima/baixo andam; direita abre ou desce ao primeiro filho; esquerda fecha ou sobe ao pai;
    Home/End; Enter ou Espaço seleciona. Ids repetidos levantam `ValueError`.
    """

    kind = "treetable"

    def __init__(
        self,
        rows: Iterable[TreeRow] = (),
        columns: Iterable[TableColumn] = (),
        *,
        expanded: Any = (),
        selected: Any = None,
        on_expand: Handler | None = None,
        on_select: Handler | None = None,
        **props: Any,
    ) -> None:
        roots = tuple(rows)
        cols = tuple(columns)
        by_key: dict[str, Any] = {}
        for row in _walk(roots):
            if str(row.id) in by_key:
                raise ValueError(f"id de linha repetido: {row.id!r}")
            by_key[str(row.id)] = row.id
        current_expanded, expanded_setter = bind(expanded, kind="TreeTable")
        current_selected, selected_setter = bind(selected, kind="TreeTable")
        opened = list(current_expanded) if isinstance(current_expanded, (list, tuple, set, frozenset)) else []
        local = expanded_setter is None and on_expand is None
        shown = self._visible(roots, cols, {str(v) for v in opened}, everything=local)
        chosen = str(current_selected) if current_selected is not None and str(current_selected) in by_key else None
        super().__init__(columns=[col.to_json() for col in cols], rows=shown, selected=chosen, local=local, **props)
        self.on("pick", _tree_pick_handler(by_key, on_select, selected_setter))
        self.on("toggle", _tree_toggle_handler(by_key, on_expand, expanded_setter, opened))

    @staticmethod
    def _visible(
        roots: Sequence[TreeRow], cols: tuple[TableColumn, ...], opened: set[str], *, everything: bool = False
    ) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []

        def walk(items: Sequence[TreeRow], level: int, parent: str | None) -> None:
            for row in items:
                key = str(row.id)
                open_ = bool(row.children) and key in opened
                out.append(
                    {
                        "id": key,
                        "level": level,
                        "parent": parent,
                        "kids": bool(row.children),
                        "open": open_,
                        "cells": [col.cell(col.raw(row.cells, i)) for i, col in enumerate(cols)],
                    }
                )
                if open_ or everything:
                    walk(row.children, level + 1, key)

        walk(roots, 1, None)
        return out
