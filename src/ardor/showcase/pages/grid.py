"""DataGrid: grade editável com colunas tipadas."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from ardor import DataGrid, GridColumn, GridEdit, State, Text

from ..kit import demo, page
from ..registry import docs

STATUS = ("A fazer", "Em andamento", "Revisão", "Feito")
TAGS = ("Design", "Backend", "Bug", "Docs", "Urgente")
OWNERS = ("Ana", "Bruno", "Carla", "Diego")


@dataclass(frozen=True, slots=True)
class Task:
    id: int
    title: str
    status: str | None = "A fazer"
    tags: tuple[str, ...] = ()
    owner: str | None = None
    due: date | None = None
    estimate: float | None = None
    done: bool = False
    link: str = ""


TASKS = (
    Task(1, "Desenhar a tela de login", "Em andamento", ("Design",), "Ana", date(2026, 12, 28), 5, False),
    Task(2, "Migrar a tabela de pedidos", "A fazer", ("Backend", "Urgente"), "Bruno", date(2026, 12, 22), 8.5),
    Task(3, "Corrigir o filtro de datas", "Revisão", ("Bug",), "Carla", date(2026, 12, 21), 2, False),
    Task(
        4,
        "Escrever o guia de início",
        "Feito",
        ("Docs",),
        "Diego",
        date(2026, 12, 15),
        3,
        True,
        "https://example.com/guia",
    ),
)
COLUMNS = (
    GridColumn("title", "Título", width=240, required=True),
    GridColumn("status", "Status", "select", STATUS, width=140),
    GridColumn("tags", "Etiquetas", "multi", TAGS, width=200),
    GridColumn("owner", "Responsável", "select", OWNERS, width=130),
    GridColumn("due", "Prazo", "date", width=120),
    GridColumn("estimate", "Estimativa (h)", "number", width=130),
    GridColumn("done", "Feito", "checkbox", width=80),
    GridColumn("link", "Link", "url", width=200),
)


class GridState(State):
    rows: tuple[Task, ...] = TASKS
    next_id: int = 5
    last: str = "Clique numa célula e digite, ou use as setas e Enter."
    order: str = ""

    def edit(self, edit: GridEdit) -> None:
        self.rows = edit.apply(self.rows)
        cells = edit.cells
        self.last = f"{len(cells)} célula(s): {edit.key} = {edit.value!r}"

    def add(self) -> None:
        self.rows = (*self.rows, Task(self.next_id, ""))
        self.next_id += 1

    def delete(self, ids: tuple[int, ...]) -> None:
        self.rows = tuple(r for r in self.rows if r.id not in ids)
        self.last = f"{len(ids)} linha(s) apagada(s)"

    def columns(self, layout: tuple[tuple[str, int | None], ...]) -> None:
        self.order = ", ".join(f"{k}:{w or 'auto'}" for k, w in layout)


def grid_basic(s):
    yield DataGrid(
        s.grid.rows,
        COLUMNS,
        on_edit=GridState.edit,
        on_add=GridState.add,
        on_delete=GridState.delete,
        on_columns=GridState.columns,
        label="Tarefas",
        key="tasks-grid",
    )
    yield Text(s.grid.last, muted=True, size="sm")
    yield Text(f"{len(s.grid.rows)} tarefa(s) · colunas: {s.grid.order or 'ordem original'}", muted=True, size="sm")


def grid_readonly(s):
    cols = (
        GridColumn("title", "Título"),
        GridColumn("status", "Status", "select", STATUS),
        GridColumn("done", "Feito", "checkbox"),
    )
    yield DataGrid(s.grid.rows, cols, label="Tarefas, só leitura")


@docs("data", "DataGrid")
def data_grid(s):
    yield page(
        "DataGrid",
        "Grade editável no estilo de uma tabela de banco de dados de app de notas: cada coluna tem um tipo e a "
        "célula se edita no lugar. Teclado de planilha, intervalo, copiar e colar TSV, e largura e ordem de colunas "
        "que se arrastam.",
        demo(
            grid_basic,
            "Tarefas",
            "Clique numa célula; setas, Tab e Enter andam; digitar edita; Esc cancela; Delete limpa; Shift+setas ou "
            "arrastar escolhem um intervalo; Ctrl+C e Ctrl+V copiam e colam TSV. Marque linhas e use Delete (ou o "
            "botão direito) para apagar. Na data, o botão abre o calendário; no link, Ctrl+clique abre a página. "
            "Seta para cima no primeiro item vai ao cabeçalho: Alt+←/→ move a coluna e Alt+Shift+←/→ muda a largura; "
            "seta para a esquerda vai à caixa de marcar e Espaço marca. Valor recusado pelo Python volta ao anterior.",
        ),
        demo(grid_readonly, "Só de leitura", "Sem `on_edit` nada se edita; a navegação e a cópia continuam."),
        props={
            "rows": "Tupla de dicts ou de objetos com `id` (texto ou inteiro, único).",
            "columns": "Lista de `GridColumn(key, title, type, options, width, editable, required)`.",
            "on_edit": "Handler `(state, edit)`: um `GridEdit` já validado e convertido; `edit.apply(rows)` grava.",
            "on_add": 'Handler `(state)` da linha "+ Nova".',
            "on_delete": "Handler `(state, ids)` das linhas marcadas (Delete ou o menu da linha).",
            "on_columns": "Handler `(state, ((chave, largura), ...))` depois de arrastar ou redimensionar uma coluna.",
            "label": "Nome da grade para leitores de tela.",
        },
        also=("GridColumn", "GridEdit"),
    )
