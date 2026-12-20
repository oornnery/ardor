"""DataGrid: grade editável com colunas tipadas (texto, número, caixa, seleção, etiquetas, data e link).

As linhas ficam no estado da app; cada edição da página chega ao Python já validada e convertida pelo tipo da
coluna (`GridEdit`), e o handler grava as linhas novas com `edit.apply(rows)`. O JS só desenha e navega.
"""

from __future__ import annotations

import copy
import dataclasses
import math
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Literal
from urllib.parse import urlsplit

from ..icons import icon_svg
from ..tree import Node

type Handler = Callable[..., Any]
type GridType = Literal["text", "number", "checkbox", "select", "multi", "date", "url"]

GRID_TYPES = ("text", "number", "checkbox", "select", "multi", "date", "url")
MAX_EDITS = 2000  # células num evento `edit`; a página corta a colagem e divide o Delete em lotes desse tamanho
MAX_TEXT = 10_000  # caracteres de uma célula de texto ou de link
MAX_WIDTH = 2000  # px de uma coluna
URL_SCHEMES = frozenset({"http", "https", "mailto"})


@dataclass(frozen=True, slots=True)
class GridColumn:
    """Coluna do `DataGrid`. `key` é o campo da linha; `type` diz como a célula se mostra, edita e valida.

    `select` guarda uma das `options` (aparece como `Badge` colorido) e `multi`, várias (como etiquetas);
    `date` guarda `datetime.date` (um `datetime` vira a data); `number`, int ou float; `url`, só `http`, `https`
    e `mailto`.
    `required` recusa o valor vazio; `editable=False` deixa a coluna só de leitura; `width` é em px.
    """

    key: str
    title: str
    type: GridType = "text"
    options: tuple[str, ...] = ()
    width: int | None = None
    editable: bool = True
    required: bool = False

    def __post_init__(self) -> None:
        if self.type not in GRID_TYPES:
            raise ValueError(f"tipo {self.type!r} desconhecido; use {', '.join(GRID_TYPES)}")
        object.__setattr__(self, "options", tuple(self.options))
        picks = self.type in ("select", "multi")
        if picks and not self.options:
            raise ValueError(f"a coluna {self.key!r} ({self.type}) precisa de options")
        if len(set(self.options)) != len(self.options) or not all(isinstance(o, str) and o for o in self.options):
            raise ValueError(f"as options da coluna {self.key!r} são textos únicos e não vazios")
        if self.width is not None and not 0 < self.width <= MAX_WIDTH:
            raise ValueError(f"width da coluna {self.key!r} fora de 1..{MAX_WIDTH}")

    def to_json(self) -> dict[str, Any]:
        out: dict[str, Any] = {"key": self.key, "title": self.title, "type": self.type, "editable": self.editable}
        if self.options:
            out["options"] = list(self.options)
        if self.width is not None:
            out["width"] = self.width
        if self.required:
            out["required"] = True
        return out

    def wire(self, value: Any) -> Any:
        """O valor inicial como vai ao JS (datas em ISO, vários em lista); `ValueError` se não serve ao tipo."""
        if value is None:
            return None
        if self.type == "multi":
            if not isinstance(value, (list, tuple)) or not all(isinstance(o, str) for o in value):
                raise ValueError(f"a coluna {self.key!r} (multi) quer uma lista ou tupla de textos")
            return list(value)
        if self.type == "date":
            day = value.date() if isinstance(value, datetime) else value
            if not isinstance(day, date):
                raise ValueError(f"a coluna {self.key!r} (date) quer `datetime.date`")
            return day.isoformat()
        if self.type == "checkbox" and not isinstance(value, bool):
            raise ValueError(f"a coluna {self.key!r} (checkbox) quer bool")
        if self.type == "number":
            return self._clean_number(value)
        return value

    def clean(self, raw: Any) -> Any:
        """Valida e converte o que a página mandou para o tipo da coluna; `ValueError` se não serve."""
        value = getattr(self, f"_clean_{self.type}")(raw)
        if self.required and value in (None, "", ()):
            raise ValueError(f"a coluna {self.key!r} é obrigatória")
        return value

    def _clean_text(self, raw: Any) -> str:
        if raw is None:
            return ""
        if not isinstance(raw, str) or len(raw) > MAX_TEXT:
            raise ValueError("texto inválido")
        return raw

    def _clean_number(self, raw: Any) -> int | float | None:
        if raw is None or raw == "":
            return None
        try:
            finite = isinstance(raw, (int, float)) and not isinstance(raw, bool) and math.isfinite(raw)
        except OverflowError:  # int grande demais para float
            finite = False
        if not finite:
            raise ValueError("número inválido")
        return int(raw) if isinstance(raw, float) and raw.is_integer() else raw

    def _clean_checkbox(self, raw: Any) -> bool:
        if not isinstance(raw, bool):
            raise ValueError("valor de caixa inválido")
        return raw

    def _clean_select(self, raw: Any) -> str | None:
        if raw is None or raw == "":
            return None
        if raw not in self.options:
            raise ValueError(f"{raw!r} não é uma opção da coluna {self.key!r}")
        return raw

    def _clean_multi(self, raw: Any) -> tuple[str, ...]:
        if raw is None:
            return ()
        if not isinstance(raw, (list, tuple)) or not all(isinstance(o, str) and o in self.options for o in raw):
            raise ValueError(f"opções inválidas na coluna {self.key!r}")
        if len(set(raw)) != len(raw):
            raise ValueError(f"opções repetidas na coluna {self.key!r}")
        return tuple(raw)

    def _clean_date(self, raw: Any) -> date | None:
        if raw is None or raw == "":
            return None
        if not isinstance(raw, str):
            raise ValueError("data inválida")
        return date.fromisoformat(raw)

    def _clean_url(self, raw: Any) -> str:
        text = self._clean_text(raw)
        if not text:
            return ""
        parts = urlsplit(text)
        if parts.scheme not in URL_SCHEMES or (parts.scheme != "mailto" and not parts.netloc):
            raise ValueError("link inválido: use http, https ou mailto")
        return text


def _row_id(row: Any) -> str | int:
    value = row.get("id") if isinstance(row, dict) else getattr(row, "id", None)
    if isinstance(value, bool) or not isinstance(value, (str, int)):
        raise ValueError("toda linha do DataGrid precisa de um `id` (texto ou inteiro)")
    return value


def _field(row: Any, key: str) -> Any:
    return row.get(key) if isinstance(row, dict) else getattr(row, key, None)


def _with(row: Any, key: str, value: Any) -> Any:
    """A linha com um campo trocado, sem mexer na original (dict, dataclass ou objeto qualquer)."""
    if isinstance(row, dict):
        return {**row, key: value}
    if dataclasses.is_dataclass(row) and not isinstance(row, type):
        return dataclasses.replace(row, **{key: value})
    clone = copy.copy(row)
    setattr(clone, key, value)
    return clone


@dataclass(frozen=True, slots=True)
class GridEdit:
    """Uma edição: a célula (`row` = id da linha, `key` = coluna) e o `value` já convertido pelo tipo da coluna.

    Uma colagem chega num evento só: a primeira célula fica aqui e as demais em `more`. `cells` lista todas.
    """

    row: str | int
    key: str
    value: Any
    more: tuple[GridEdit, ...] = ()

    @property
    def cells(self) -> tuple[GridEdit, ...]:
        return (dataclasses.replace(self, more=()), *self.more)

    def apply(self, rows: Iterable[Any]) -> tuple[Any, ...]:
        """As linhas com a(s) edição(ões) aplicada(s); as originais não mudam."""
        wanted: dict[str | int, dict[str, Any]] = {}
        for cell in self.cells:
            wanted.setdefault(cell.row, {})[cell.key] = cell.value
        out = []
        for row in rows:
            for key, value in wanted.get(_row_id(row), {}).items():
                row = _with(row, key, value)
            out.append(row)
        return tuple(out)


def _clean_edit(data: Any, rows: dict[str | int, Any], cols: dict[str, GridColumn]) -> GridEdit:
    if not isinstance(data, (list, tuple)) or not 0 < len(data) <= MAX_EDITS:
        raise ValueError("edição inválida")
    cells: list[GridEdit] = []
    for item in data:
        if not isinstance(item, (list, tuple)) or len(item) != 3:
            raise ValueError("edição inválida")
        row_id, key, raw = item
        col = cols.get(key) if isinstance(key, str) else None
        if col is None or isinstance(row_id, bool) or not isinstance(row_id, (str, int)) or row_id not in rows:
            raise ValueError("linha ou coluna desconhecidas")
        if not col.editable:
            raise ValueError(f"a coluna {key!r} é só de leitura")
        cells.append(GridEdit(row_id, key, col.clean(raw)))
    return dataclasses.replace(cells[0], more=tuple(cells[1:]))


def _clean_ids(data: Any, rows: dict[str | int, Any]) -> tuple[str | int, ...]:
    if not isinstance(data, (list, tuple)) or not 0 < len(data) <= len(rows):
        raise ValueError("lista de linhas inválida")
    known = all(not isinstance(i, bool) and isinstance(i, (str, int)) and i in rows for i in data)
    if not known or len(set(data)) != len(data):
        raise ValueError("linha desconhecida")
    return tuple(data)


def _clean_layout(data: Any, cols: dict[str, GridColumn]) -> tuple[tuple[str, int | None], ...]:
    if not isinstance(data, (list, tuple)) or not all(isinstance(i, (list, tuple)) and len(i) == 2 for i in data):
        raise ValueError("ordem de colunas inválida")
    out = []
    for key, width in data:
        valid = width is None or (
            not isinstance(width, bool) and isinstance(width, (int, float)) and 0 < width <= MAX_WIDTH
        )
        if not isinstance(key, str) or key not in cols or not valid:
            raise ValueError("coluna ou largura inválidas")
        out.append((key, None if width is None else round(width)))
    if sorted(k for k, _ in out) != sorted(cols):
        raise ValueError("a ordem precisa listar cada coluna uma vez")
    return tuple(out)


class DataGrid(Node):
    """Grade editável no estilo de uma tabela de banco de dados de app de notas: cada coluna tem um tipo e as
    células se editam no lugar.

    `DataGrid(Tasks.rows, [GridColumn("title", "Título"), GridColumn("done", "Feito", "checkbox")], on_edit=Tasks.edit)`

    `rows` é uma tupla de dicts ou de objetos com `id` (texto ou inteiro, único). `on_edit(state, edit)` recebe um
    `GridEdit` já validado e convertido pelo tipo; o handler grava `edit.apply(rows)`. Se o handler não grava (ou a
    página mandou um valor inválido, que levanta `ValueError`), a célula volta ao valor anterior.
    `on_add(state)` liga a linha "+ Nova"; `on_delete(state, ids)` recebe os ids das linhas marcadas (Delete, ou o
    menu da linha); `on_columns(state, ordem)` recebe `((chave, largura), ...)` depois de arrastar ou redimensionar
    uma coluna. Teclado de planilha: setas, Tab, Enter, F2, Esc, Delete, Espaço (caixa), Shift+setas (intervalo),
    Ctrl+C e Ctrl+V (TSV, colado num `GridEdit` só). No cabeçalho (seta para cima): Alt+←/→ move a coluna e
    Alt+Shift+←/→ muda a largura. Coluna `url`: Ctrl+clique (ou Enter, se não editável) abre o link. Valor inicial
    que não serve ao tipo da coluna levanta `ValueError`. Sem `on_edit` a grade é só de leitura.
    """

    kind = "datagrid"

    def __init__(
        self,
        rows: Iterable[Any],
        columns: Sequence[GridColumn],
        *,
        on_edit: Handler | None = None,
        on_add: Handler | None = None,
        on_delete: Handler | None = None,
        on_columns: Handler | None = None,
        label: str | None = None,
        **props: Any,
    ) -> None:
        cols = {c.key: c for c in columns}
        if not cols or len(cols) != len(columns):
            raise ValueError("DataGrid precisa de colunas com `key` únicas")
        items = tuple(rows)
        by_id = {_row_id(row): row for row in items}
        if len(by_id) != len(items):
            raise ValueError("os `id` das linhas do DataGrid precisam ser únicos")
        data = [{"id": _row_id(r), "v": {k: c.wire(_field(r, k)) for k, c in cols.items()}} for r in items]
        super().__init__(
            columns=[c.to_json() for c in columns],
            rows=data,
            editable=True if on_edit else None,
            addable=True if on_add else None,
            deletable=True if on_delete else None,
            add_icon=icon_svg("plus") if on_add else None,
            calendar_icon=icon_svg("calendar") if any(c.type == "date" for c in cols.values()) else None,
            label=label,
            **props,
        )
        self.on("edit", on_edit, clean=lambda d: _clean_edit(d, by_id, cols))
        self.on("add", on_add, clean=lambda d: None)
        self.on("delete", on_delete, clean=lambda d: _clean_ids(d, by_id))
        self.on("columns", on_columns, clean=lambda d: _clean_layout(d, cols))
