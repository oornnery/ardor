"""Dados: tabela virtual (fatias vindas do Python), lista, paginação, log e árvore.

As linhas de uma `Table` nunca vão para a árvore: ficam em `node.data`, e o JS pede só as visíveis com
`UI.transport.rows(id, start, end)`. `slice_rows` devolve `{"rows": [dict por coluna], "count": n}`.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal

from ..icons import icon_svg
from ..tree import UNSET, Node, Text, bind, coerce, current_builder
from .content import Tone
from .layout import _clean_scroll
from .overlay import MenuEntry, MenuItem, _menu_data

type Handler = Callable[..., Any]
type Align = Literal["left", "center", "right"]


def _group(text: str) -> str:
    """Troca os separadores de `1,234.50` para o padrão brasileiro `1.234,50`."""
    return text.replace(",", "\0").replace(".", ",").replace("\0", ".")


def _number(value: Any) -> str:
    return _group(f"{value:,}" if isinstance(value, int) else f"{value:,.2f}")


def _date(value: Any) -> str:
    return value.strftime("%d/%m/%Y") if hasattr(value, "strftime") else str(value)


# atalhos de `TableColumn(format=...)`; um valor que não casa com o formato aparece como texto
FORMATS: dict[str, Callable[[Any], str]] = {
    "number": _number,
    "money": lambda value: f"R$ {_group(f'{value:,.2f}')}",
    "percent": lambda value: f"{_group(f'{value:,.1f}')}%",
    "date": _date,
    "datetime": lambda value: value.strftime("%d/%m/%Y %H:%M") if hasattr(value, "strftime") else str(value),
}
_NUMERIC = frozenset({"number", "money", "percent"})


@dataclass(frozen=True, slots=True)
class TableColumn:
    """Coluna da `Table`. `name` é a chave da linha (ou o índice, se a linha for tupla).

    `format` é um atalho (`"number"`, `"money"`, `"percent"`, `"date"`, `"datetime"`) ou uma função do valor
    para texto; números ficam à direita. `badge` (mapa valor -> tom, ou função) mostra o valor num `Badge`.
    `searchable` marca as colunas que o filtro do `DataTable` olha (nenhuma marcada = todas).
    """

    name: str
    label: str
    width: str | int | None = None
    align: Align | None = None
    sortable: bool = False
    format: str | Callable[[Any], Any] | None = None
    badge: Mapping[Any, Tone] | Callable[[Any], Tone] | None = None
    searchable: bool = False

    def __post_init__(self) -> None:
        if isinstance(self.format, str) and self.format not in FORMATS:
            raise ValueError(f"formato {self.format!r} desconhecido; use {', '.join(FORMATS)} ou uma função")

    def to_json(self) -> dict[str, Any]:
        align = self.align or ("right" if self.format in _NUMERIC else "left")
        out: dict[str, Any] = {"name": self.name, "label": self.label, "align": align, "sortable": self.sortable}
        if self.width is not None:
            out["width"] = self.width
        return out

    def raw(self, row: Any, index: int) -> Any:
        """Valor cru da célula; `index` é a posição da coluna (para linhas em tupla)."""
        if isinstance(row, dict):
            return row.get(self.name)
        if isinstance(row, (tuple, list)):
            return row[index] if index < len(row) else None
        return getattr(row, self.name, None)

    def text(self, value: Any) -> str:
        if value is None:
            return ""
        if isinstance(self.format, str):
            try:
                return FORMATS[self.format](value)
            except TypeError, ValueError:
                return str(value)
        return str(self.format(value) if self.format else value)

    def cell(self, value: Any) -> str | dict[str, Any]:
        """O que vai ao JS: o texto, ou `{"t": texto, "tone": tom}` numa coluna com badge."""
        text = self.text(value)
        if self.badge is None or not text:
            return text
        tone = self.badge(value) if callable(self.badge) else self.badge.get(value, "outline")
        return {"t": text, "tone": tone}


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


MAX_FILTER = 200  # caracteres de um filtro de coluna


def _column_handler(fn: Handler, names: set[str], shape: str) -> Handler:
    """Valida o que o cabeçalho manda: `pair` = duas colunas, `text` = coluna e texto, `name` = só a coluna."""

    def handler(state: Any, data: Any) -> None:
        if shape == "name":
            if data not in names:
                raise ValueError("coluna inválida")
            fn(state, data)
            return
        if not isinstance(data, (list, tuple)) or len(data) != 2 or data[0] not in names:
            raise ValueError("coluna inválida")
        if shape == "pair" and data[1] not in names:
            raise ValueError("coluna inválida")
        if shape == "text" and not isinstance(data[1], str):
            raise ValueError("filtro inválido")
        fn(state, data[0], data[1][:MAX_FILTER] if shape == "text" else data[1])

    return handler


def _picks_handler(fn: Handler, facets: Mapping[str, Sequence[tuple[str, int]]]) -> Handler:
    """Valores marcados no menu de uma coluna: só passam os que a coluna oferece."""

    def handler(state: Any, data: Any) -> None:
        if not isinstance(data, (list, tuple)) or len(data) != 2 or data[0] not in facets:
            raise ValueError("coluna inválida")
        known = {text for text, _ in facets[data[0]]}
        if not isinstance(data[1], (list, tuple)) or not all(value in known for value in data[1]):
            raise ValueError("opção de filtro inválida")
        fn(state, data[0], tuple(dict.fromkeys(data[1])))

    return handler


def _check_handler(valid: Callable[[Any], bool], on_check: Handler) -> Handler:
    def handler(state: Any, data: Any) -> None:
        if not isinstance(data, (list, tuple)) or len(data) != 2 or not isinstance(data[1], bool) or not valid(data[0]):
            raise ValueError("seleção de linha inválida")
        on_check(state, data[0], data[1])

    return handler


def _bool_handler(fn: Handler) -> Handler:
    def handler(state: Any, data: Any) -> None:
        if not isinstance(data, bool):
            raise ValueError("seleção inválida")
        fn(state, data)

    return handler


_MENU_ICONS = {"search": "search", "filter": "list-filter", "hide": "eye-off", "grip": "grip-vertical"}


class Table(Node):
    """Tabela virtual: 50 mil linhas sem pôr nenhuma delas na árvore.

    `Table(s.rows, columns=[TableColumn("name", "Nome", sortable=True)], sort=Dash.sort, on_pick=Dash.pick)`.
    Clique no cabeçalho ordenável emite `sort` com `[coluna, desc]` (o estado ordena as linhas); clique numa
    linha ou Enter emite `pick` com o índice, trocado pela própria linha antes do handler. Teclado: setas
    cima/baixo mudam a seleção; Enter escolhe. Arrastar a borda do cabeçalho muda a largura da coluna.

    - `checked=[ids]` liga a coluna de caixas de marcar (`ids` dá o id de cada linha; sem ele, o índice);
      `on_check(state, id, marcada)` e `on_check_all(state, marcada)` tratam os cliques.
    - `actions=[MenuItem("Editar", Dash.edit)]` põe um menu ⋯ em cada linha; o handler recebe a linha.
    - `hidden` esconde colunas pelo nome; `order` diz a ordem delas (as não citadas vêm depois);
      `fit=True` tira o teto de altura (tabelas paginadas).
    - `on_reorder(state, coluna, alvo)`: segurar e arrastar um cabeçalho para cima de outro.
    - `filters={coluna: texto}` troca o clique de ordenar por um menu no cabeçalho, com ordem crescente e
      decrescente, busca na coluna (`on_filter(state, coluna, texto)`) e ocultar (`on_hide(state, coluna)`).
      `facets={coluna: [(valor, quantas linhas), ...]}` lista no menu os valores da coluna, com caixas de marcar;
      `picks={coluna: [valores marcados]}` e `on_picks(state, coluna, valores)`. Filtrar e ordenar as linhas é do
      estado, como no `sort`.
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
        ids: Sequence[int] | None = None,
        checked: Iterable[int] | None = None,
        on_check: Handler | None = None,
        on_check_all: Handler | None = None,
        actions: Iterable[MenuEntry] = (),
        hidden: Iterable[str] = (),
        order: Iterable[str] = (),
        on_reorder: Handler | None = None,
        filters: Mapping[str, str] | None = None,
        on_filter: Handler | None = None,
        on_hide: Handler | None = None,
        facets: Mapping[str, Sequence[tuple[str, int]]] | None = None,
        picks: Mapping[str, Sequence[str]] | None = None,
        on_picks: Handler | None = None,
        fit: bool = False,
        **props: Any,
    ) -> None:
        cols = tuple(columns)
        data: Any = rows if isinstance(rows, (list, tuple)) else tuple(rows)
        if ids is not None and len(ids) != len(data):
            raise ValueError("`ids` precisa ter uma entrada por linha")
        version = current_builder().table_version(data)
        current_sort, setter = bind(sort, kind="Table")
        sortable = {col.name for col in cols if col.sortable}
        sort_prop = _sort_prop(current_sort, sortable)
        hide = set(hidden)
        menu = tuple(actions)
        rank = {name: position for position, name in enumerate(order)}
        self.shown = sorted(  # sorted é estável: as colunas fora de `order` ficam na ordem em que vieram
            ((index, col) for index, col in enumerate(cols) if col.name not in hide),
            key=lambda pair: rank.get(pair[1].name, len(rank)),
        )
        names = {col.name for _, col in self.shown}
        menu_mode = filters is not None
        shown_facets = {k: v for k, v in (facets or {}).items() if k in names}
        super().__init__(
            count=len(data),
            columns=[col.to_json() for _, col in self.shown],
            version=version,
            row_height=row_height,
            empty=empty,
            selected=selected,
            sort=list(sort_prop) if sort_prop is not None else None,
            checked=None if checked is None else list(checked),
            actions=_menu_data(menu) if menu else None,
            actions_icon=icon_svg("ellipsis") if menu else None,
            fit=fit or None,
            reorder=on_reorder is not None or None,
            filters={k: v for k, v in filters.items() if k in names and v} if filters is not None else None,
            hide=(menu_mode and on_hide is not None) or None,
            menu_icons={name: icon_svg(icon) for name, icon in _MENU_ICONS.items()}
            if menu_mode or on_reorder is not None
            else None,
            facets={k: [list(pair) for pair in v] for k, v in shown_facets.items()} if menu_mode else None,
            picks={k: list(v) for k, v in (picks or {}).items() if k in shown_facets and v} if menu_mode else None,
            **props,
        )
        if on_picks is not None:
            self.on("picks", _picks_handler(on_picks, shown_facets))
        if on_reorder is not None:
            self.on("reorder", _column_handler(on_reorder, names, "pair"))
        if on_filter is not None:
            self.on("filter", _column_handler(on_filter, names, "text"))
        if on_hide is not None:
            self.on("hide", _column_handler(on_hide, names, "name"))
        self.data = data
        self.ids = ids
        self.columns = cols
        self.on("pick", on_pick)
        if on_sort is not None or setter is not None:
            self.on("sort", _sort_handler(on_sort, setter, sortable))
        if on_check is not None:
            self.on("check", _check_handler(self._known_id, on_check))
        if on_check_all is not None:
            self.on("check_all", _bool_handler(on_check_all))
        calls = {index: item.on_click for index, item in enumerate(menu) if isinstance(item, MenuItem)}
        if any(calls.values()):
            self.on("action", self._action_handler(calls))

    def _known_id(self, row_id: Any) -> bool:
        if isinstance(row_id, bool) or not isinstance(row_id, int):
            return False
        return row_id in self.ids if self.ids is not None else 0 <= row_id < len(self.data)

    def _action_handler(self, calls: dict[int, Handler | None]) -> Handler:
        def handler(state: Any, data: Any) -> None:
            if not isinstance(data, (list, tuple)) or len(data) != 2 or not all(type(n) is int for n in data):
                raise ValueError("ação de linha inválida")
            row, item = data
            if not 0 <= row < len(self.data) or calls.get(item) is None:
                raise ValueError("ação de linha inválida")
            calls[item](state, self.data[row])  # ty: ignore[not-callable]

        return handler

    def slice_rows(self, start: int, end: int) -> dict[str, Any]:
        """Fatia `[start, end)` como dicts por coluna (`_id` leva o id, se houver `ids`); o JS pede ao rolar."""
        count = len(self.data)
        first = max(0, min(int(start), count))
        last = max(first, min(int(end), count))
        rows = []
        for position in range(first, last):
            row = self.data[position]
            cells: dict[str, Any] = {col.name: col.cell(col.raw(row, index)) for index, col in self.shown}
            if self.ids is not None:
                cells["_id"] = self.ids[position]
            rows.append(cells)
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

    def __init__(self, content: Node, index: int, disabled: bool = False) -> None:
        super().__init__(content, index=index, key=index, disabled=disabled or None)


class List(Node):
    """Lista simples (não virtual) com escolha: `List(s.items, on_pick=..., selected=0)`.

    `render(item)` pode devolver um componente ou texto; sem ele, o item vira texto. Clique ou Enter emite
    `pick` com o índice, trocado pelo item antes do handler. `disabled(item)` devolve True para o item que não
    pode ser escolhido (as setas pulam). Setas, Home/End, PageUp/PageDown e a primeira letra navegam.
    """

    kind = "list"

    def __init__(
        self,
        items: Iterable[Any] = (),
        render: Callable[[Any], Any] | None = None,
        *,
        on_pick: Handler | None = None,
        selected: int | None = None,
        disabled: Callable[[Any], bool] | None = None,
        empty: str = "Nenhum item",
        **props: Any,
    ) -> None:
        data = tuple(items)
        off = frozenset(i for i, item in enumerate(data) if disabled is not None and disabled(item))
        children: list[Node] = []
        for index, item in enumerate(data):
            content = render(item) if render is not None else item
            children.append(_ListItem(coerce("" if content is None else content), index, index in off))
        if not children and empty:
            children.append(Text(empty, muted=True, key="empty"))
        super().__init__(*children, selected=selected, **props)
        self.data = data
        self.off = off
        self.on("pick", on_pick)

    def transform_event(self, name: str, data: Any) -> Any:
        if name != "pick":
            return data
        if isinstance(data, bool) or not isinstance(data, int) or not 0 <= data < len(self.data):
            return None
        if data in self.off:
            raise ValueError("item desabilitado")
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
    """Linhas em monospace; com `follow=True` (padrão) rola sozinho para o fim quando chegam novas.

    `on_scroll(state, evento)` é o do `Scroll`: recebe um `ScrollEvent`.
    """

    kind = "log"

    def __init__(
        self, lines: str | Iterable[Any] = (), *, follow: bool = True, on_scroll: Handler | None = None, **props: Any
    ) -> None:
        text = lines.splitlines() if isinstance(lines, str) else [str(line) for line in lines]
        super().__init__(lines=text, follow=follow, **props)
        self.on("scroll", on_scroll, clean=_clean_scroll)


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
