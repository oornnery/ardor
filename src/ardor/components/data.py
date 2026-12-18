"""Dados: tabela virtual (fatias vindas do Python), lista, paginação, log e árvore.

As linhas de uma `Table` nunca vão para a árvore: ficam em `node.data`, e o JS pede só as visíveis com
`UI.transport.rows(id, start, end)`. `slice_rows` devolve `{"rows": [dict por coluna], "count": n}`.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from typing import Any, Literal

from ..tree import UNSET, Node, Text, bind, coerce, current_builder

type Handler = Callable[..., Any]
type Align = Literal["left", "center", "right"]


@dataclass(frozen=True, slots=True)
class TableColumn:
    """Coluna da `Table`. `name` é a chave da linha (ou o índice, se a linha for tupla)."""

    name: str
    label: str
    width: str | int | None = None
    align: Align = "left"
    sortable: bool = False

    def to_json(self) -> dict[str, Any]:
        out: dict[str, Any] = {"name": self.name, "label": self.label, "align": self.align, "sortable": self.sortable}
        if self.width is not None:
            out["width"] = self.width
        return out


def _cell(row: Any, column: TableColumn, index: int) -> str:
    if isinstance(row, dict):
        value = row.get(column.name)
    elif isinstance(row, (tuple, list)):
        value = row[index] if index < len(row) else None
    else:
        value = getattr(row, column.name, None)
    return "" if value is None else str(value)


def _validated(clean: Callable[[Any], Any], setter: Any) -> Handler | None:
    if setter is None:
        return None

    def handler(state: Any, data: Any) -> None:
        setter(state, clean(data))

    return handler


# ---------------------------------------------------------------- tabela virtual


def _sort_prop(value: Any, sortable: set[str]) -> tuple[str, bool] | None:
    if isinstance(value, (list, tuple)) and len(value) == 2:
        col, desc = value
        if isinstance(col, str) and col in sortable and isinstance(desc, bool):
            return (col, desc)
    return None


def _sort_handler(on_sort: Handler | None, setter: Any, sortable: set[str]) -> Handler:
    def handler(state: Any, data: Any) -> None:
        if not isinstance(data, (list, tuple)) or len(data) != 2:
            raise ValueError("ordenação inválida")
        col, desc = data
        if not isinstance(col, str) or col not in sortable or not isinstance(desc, bool):
            raise ValueError("coluna de ordenação inválida")
        if on_sort is not None:
            on_sort(state, col, desc)
        else:
            setter(state, (col, desc))

    return handler


class Table(Node):
    """Tabela virtual: 50 mil linhas sem pôr nenhuma delas na árvore.

    `Table(s.rows, columns=[TableColumn("name", "Nome", sortable=True)], sort=Dash.sort, on_pick=Dash.pick)`.
    Clique no cabeçalho ordenável emite `sort` com `[coluna, desc]` (o estado ordena as linhas); clique numa
    linha ou Enter emite `pick` com o índice, trocado pela própria linha antes do handler. Teclado: setas
    cima/baixo mudam a seleção; Enter escolhe.
    """

    kind = "table"

    def __init__(
        self,
        rows: Iterable[Any] = (),
        columns: Iterable[TableColumn] = (),
        *,
        sort: Any = None,
        on_sort: Handler | None = None,
        on_pick: Handler | None = None,
        selected: int | None = None,
        row_height: int = 40,
        empty: str = "Nenhum resultado",
        **props: Any,
    ) -> None:
        cols = tuple(columns)
        data: Any = rows if isinstance(rows, (list, tuple)) else tuple(rows)
        version = current_builder().table_version(data)
        current_sort, setter = bind(sort, kind="Table")
        sortable = {col.name for col in cols if col.sortable}
        sort_prop = _sort_prop(current_sort, sortable)
        super().__init__(
            count=len(data),
            columns=[col.to_json() for col in cols],
            version=version,
            row_height=row_height,
            empty=empty,
            selected=selected,
            sort=list(sort_prop) if sort_prop is not None else None,
            **props,
        )
        self.data = data
        self.columns = cols
        self.on("pick", on_pick)
        if on_sort is not None or setter is not None:
            self.on("sort", _sort_handler(on_sort, setter, sortable))

    def slice_rows(self, start: int, end: int) -> dict[str, Any]:
        """Fatia `[start, end)` como dicts por coluna; é isso que o JS pede ao rolar."""
        data = self.data
        count = len(data)
        first = max(0, min(int(start), count))
        last = max(first, min(int(end), count))
        rows = [
            {col.name: _cell(row, col, index) for index, col in enumerate(self.columns)} for row in data[first:last]
        ]
        return {"rows": rows, "count": count}

    def transform_event(self, name: str, data: Any) -> Any:
        if name != "pick":
            return data
        if isinstance(data, bool) or not isinstance(data, int) or not 0 <= data < len(self.data):
            return None
        return self.data[data]


# ---------------------------------------------------------------- lista simples


class _ListItem(Node):
    kind = "listitem"

    def __init__(self, content: Node, index: int) -> None:
        super().__init__(content, index=index, key=index)


class List(Node):
    """Lista simples (não virtual) com escolha: `List(s.items, on_pick=..., selected=0)`.

    `render(item)` pode devolver um componente ou texto; sem ele, o item vira texto. Clique ou Enter emite
    `pick` com o índice, trocado pelo item antes do handler.
    """

    kind = "list"

    def __init__(
        self,
        items: Iterable[Any] = (),
        render: Callable[[Any], Any] | None = None,
        *,
        on_pick: Handler | None = None,
        selected: int | None = None,
        empty: str = "Nenhum item",
        **props: Any,
    ) -> None:
        data = tuple(items)
        children: list[Node] = []
        for index, item in enumerate(data):
            content = render(item) if render is not None else item
            children.append(_ListItem(coerce("" if content is None else content), index=index))
        if not children and empty:
            children.append(Text(empty, muted=True, key="empty"))
        super().__init__(*children, selected=selected, **props)
        self.data = data
        self.on("pick", on_pick)

    def transform_event(self, name: str, data: Any) -> Any:
        if name != "pick":
            return data
        if isinstance(data, bool) or not isinstance(data, int) or not 0 <= data < len(self.data):
            return None
        return self.data[data]


# ---------------------------------------------------------------- paginação, log e árvore


class Pagination(Node):
    """Páginas numeradas; `page` liga ao estado como os outros controles (`Pagination(Dash.page, pages=10)`)."""

    kind = "pagination"

    def __init__(
        self,
        target: Any = 1,
        *,
        pages: int = 1,
        on_change: Handler | None = None,
        value: Any = UNSET,
        **props: Any,
    ) -> None:
        total = max(1, int(pages))
        current, setter = bind(target, kind="Pagination")
        shown = current if isinstance(current, int) and not isinstance(current, bool) else 1
        page = max(1, min(shown, total))

        def clean(data: Any) -> int:
            if isinstance(data, bool) or not isinstance(data, int):
                raise ValueError("página esperada")
            return max(1, min(data, total))

        super().__init__(page=page, pages=total, **props)
        self.on("change", on_change or _validated(clean, setter), value)


class Log(Node):
    """Linhas em monospace; com `follow=True` (padrão) rola sozinho para o fim quando chegam novas."""

    kind = "log"

    def __init__(self, lines: str | Iterable[Any] = (), *, follow: bool = True, **props: Any) -> None:
        text = lines.splitlines() if isinstance(lines, str) else [str(line) for line in lines]
        super().__init__(lines=text, follow=follow, **props)


@dataclass(frozen=True, slots=True)
class TreeItem:
    """Nó da `Tree`: `TreeItem("db", "Banco", [TreeItem("tables", "Tabelas")])`."""

    id: str
    label: str
    children: tuple[TreeItem, ...] = ()

    def __init__(self, id: str, label: str, children: Iterable[TreeItem] = ()) -> None:
        object.__setattr__(self, "id", id)
        object.__setattr__(self, "label", label)
        object.__setattr__(self, "children", tuple(children))

    def to_json(self) -> dict[str, Any]:
        return {"id": self.id, "label": self.label, "children": [child.to_json() for child in self.children]}


def _walk_items(items: Iterable[TreeItem]) -> Iterator[TreeItem]:
    for item in items:
        yield item
        yield from _walk_items(item.children)


def _tree_pick_handler(by_key: dict[str, Any], on_pick: Handler | None, setter: Any) -> Handler | None:
    if on_pick is None and setter is None:
        return None

    def handler(state: Any, data: Any) -> None:
        if not isinstance(data, str) or data not in by_key:
            raise ValueError("nó da árvore inválido")
        item_id = by_key[data]
        if on_pick is not None:
            on_pick(state, item_id)
        else:
            setter(state, item_id)

    return handler


def _tree_toggle_handler(
    by_key: dict[str, Any], on_toggle: Handler | None, setter: Any, current: list[Any]
) -> Handler | None:
    if on_toggle is None and setter is None:
        return None

    def handler(state: Any, data: Any) -> None:
        if not isinstance(data, (list, tuple)) or len(data) != 2:
            raise ValueError("expansão inválida")
        key, open_ = data
        if not isinstance(key, str) or key not in by_key or not isinstance(open_, bool):
            raise ValueError("expansão inválida")
        item_id = by_key[key]
        if on_toggle is not None:
            on_toggle(state, item_id, open_)
            return
        ids = list(current)
        if open_ and not any(str(value) == key for value in ids):
            ids.append(item_id)
        elif not open_:
            ids = [value for value in ids if str(value) != key]
        setter(state, tuple(ids))

    return handler


class Tree(Node):
    """Árvore ARIA (setas, Home/End, Enter). `expanded` e `selected` ligam ao estado como nos outros controles.

    `Tree(items, expanded=Dash.expanded, selected=Dash.selected)`: eventos `pick` (id do nó) e
    `toggle` (`[id, aberto]`). Sem ligação, JS ainda abre/fecha e seleciona localmente.
    """

    kind = "tree"

    def __init__(
        self,
        nodes: Iterable[TreeItem] = (),
        *,
        expanded: Any = (),
        selected: Any = None,
        on_pick: Handler | None = None,
        on_toggle: Handler | None = None,
        **props: Any,
    ) -> None:
        items = tuple(nodes)
        by_key = {str(item.id): item.id for item in _walk_items(items)}
        current_expanded, expanded_setter = bind(expanded, kind="Tree")
        current_selected, selected_setter = bind(selected, kind="Tree")
        opened = list(current_expanded) if isinstance(current_expanded, (list, tuple, set)) else []
        chosen = current_selected if str(current_selected) in by_key else None
        super().__init__(
            nodes=[item.to_json() for item in items],
            expanded=opened,
            selected=chosen,
            **props,
        )
        self.on("pick", _tree_pick_handler(by_key, on_pick, selected_setter))
        self.on("toggle", _tree_toggle_handler(by_key, on_toggle, expanded_setter, opened))
