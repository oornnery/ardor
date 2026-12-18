"""Galeria de entrada e dados: todos os controles, uma tabela virtual de 50 mil linhas, lista, árvore e log.

uv run python examples/gallery_inputs.py          # janela nativa
uv run python examples/gallery_inputs.py --web    # no navegador
"""

from __future__ import annotations

from typing import Any

from ardor import (
    App,
    Button,
    Card,
    Column,
    Field,
    Grid,
    Header,
    Heading,
    Row,
    State,
    Switch,
    Text,
    ThemeToggle,
    toast,
)
from ardor.components.data import List, Log, Pagination, Table, TableColumn, Tree, TreeItem
from ardor.components.form import (
    Checkbox,
    Form,
    Input,
    Number,
    RadioGroup,
    Slider,
    TextArea,
    Toggle,
    ToggleGroup,
)
from ardor.components.pickers import (
    Calendar,
    ColorPicker,
    Combobox,
    DatePicker,
    InputOTP,
    Rating,
    Select,
    Tags,
)

_COUNT = 50_000
_ROWS: tuple[dict[str, Any], ...] = tuple(
    {
        "id": i,
        "name": f"Servidor {i:05d}",
        "status": ("online", "offline", "erro")[i % 3],
        "score": (i * 7919) % 101,
    }
    for i in range(_COUNT)
)
COLUMNS = [
    TableColumn("id", "ID", width=80, align="right", sortable=True),
    TableColumn("name", "Nome", sortable=True),
    TableColumn("status", "Status", width=110),
    TableColumn("score", "Nota", width=90, align="right", sortable=True),
]
FRUITS = [("alfa", "Alfa"), ("beta", "Beta"), ("gama", "Gama"), ("delta", "Delta")]
TREE = (
    TreeItem("db", "Banco", [TreeItem("tables", "Tabelas", [TreeItem("users", "users")])]),
    TreeItem("logs", "Logs"),
)


class Gallery(State):
    rows: tuple[dict[str, Any], ...] = _ROWS
    sort: tuple[str, bool] | None = None
    picked: str = "nenhuma"
    name: Field = Field()
    notes: Field = Field("Linha 1\nLinha 2")
    servers: int = 3
    ratio: float = 0.5
    enabled: bool = True
    mixed: bool = False
    env: str = "prod"
    volume: int = 40
    price: tuple[int, int] = (20, 80)
    region: str | None = "sul"
    one: str | None = None
    many: tuple[str, ...] = ()
    bold: bool = False
    align: str = "left"
    formats: tuple[str, ...] = ()
    tags: tuple[str, ...] = ("produção",)
    when: str = "2026-12-17"
    color: str = "#2563eb"
    otp: str = ""
    code_done: str = ""
    rating: int = 3
    page: int = 1
    list_sel: int | None = 0
    list_pick: str = "nada"
    expanded: tuple[str, ...] = ("db",)
    tree_sel: str | None = "users"
    log_lines: tuple[str, ...] = ("[ok] serviço iniciado", "[ok] 3 réplicas prontas")
    notify: bool = True

    def sort_rows(self, col: str, desc: bool) -> None:
        self.sort = (col, desc)
        self.rows = tuple(sorted(self.rows, key=lambda row: row[col], reverse=desc))

    def add_row(self) -> None:
        index = len(self.rows)
        row = {"id": index, "name": f"Servidor {index:05d}", "status": "online", "score": index % 101}
        self.rows = (*self.rows, row)

    def pick_row(self, row: object) -> None:
        if isinstance(row, dict):
            self.picked = f"{row['id']} — {row['name']}"

    def pick_list(self, item: object) -> None:
        if item is not None:
            self.list_pick = str(item)

    def submit(self) -> None:
        toast("Formulário enviado", tone="success", description=f"Nome: {self.name.value or '(vazio)'}")

    def otp_complete(self, code: str) -> None:
        self.code_done = code


def view(s: Gallery):
    with Header("Galeria de entrada"):
        yield ThemeToggle()
    with Column(gap=6, pad=6, grow=True, css={"overflow_y": "auto"}):
        yield Heading("Entrada", level=2)
        with Grid(cols=3, gap=8):
            with Column(gap=3):
                yield Input(s.name, label="Nome", placeholder="servidor-01", key="name")
                yield TextArea(s.notes, label="Notas", rows=3, auto_grow=True, key="notes")
                yield Number(Gallery.servers, label="Servidores", min=1, max=20, key="servers")
                yield Number(Gallery.ratio, label="Proporção", min=0, max=1, step=0.05, key="ratio")
                yield Checkbox(Gallery.enabled, "Ativo", key="enabled")
                yield Checkbox(Gallery.mixed, "Parcial", indeterminate=True, key="mixed")
                yield RadioGroup(Gallery.env, [("dev", "Dev"), ("prod", "Prod")], label="Ambiente", key="env")
                yield Slider(Gallery.volume, label="Volume", key="volume")
                yield Slider(Gallery.price, label="Faixa", min=0, max=100, key="price")
            with Column(gap=3):
                yield Select(
                    Gallery.region,
                    [("norte", "Norte"), ("sul", "Sul"), ("leste", "Leste")],
                    placeholder="Região",
                    label="Região",
                    key="region",
                )
                yield Combobox(Gallery.one, FRUITS, label="Buscar", placeholder="Digite...", key="combo")
                yield Combobox(Gallery.many, FRUITS, multi=True, label="Múltiplo", key="combo_multi")
                yield Toggle(Gallery.bold, "Negrito", icon="bold", key="bold")
                yield ToggleGroup(
                    Gallery.align,
                    [("left", "Esq."), ("center", "Centro"), ("right", "Dir.")],
                    label="Alinhamento",
                    key="tgroup",
                )
                yield ToggleGroup(
                    Gallery.formats,
                    [("negrito", "Negrito", "bold"), ("italico", "Itálico", "italic")],
                    multi=True,
                    label="Formato",
                    key="tgroup_multi",
                )
                yield Tags(Gallery.tags, label="Etiquetas", placeholder="Enter adiciona", key="tags")
                yield DatePicker(Gallery.when, label="Data", key="date")
                yield ColorPicker(Gallery.color, label="Cor", key="color")
            with Column(gap=3):
                yield InputOTP(Gallery.otp, label="Código", on_complete=Gallery.otp_complete, key="otp")
                if s.code_done:
                    yield Text(s.code_done, muted=True, size="sm", key="code")
                yield Rating(Gallery.rating, label="Avaliação", key="rating")
                with Card(pad=0, key="calendar-card"):
                    yield Calendar(Gallery.when, key="calendar")
                with Form(on_submit=Gallery.submit, key="form"):
                    yield Button("Enviar", submit=True, key="submit")
                yield Switch(Gallery.notify, "Notificações", description="Avisa quando um servidor cai.", key="notify")
                yield Pagination(Gallery.page, pages=12, key="pages")
        yield Heading("Dados", level=2)
        with Row(gap=2, wrap=True):
            yield Button("Adicionar linha", on_click=Gallery.add_row, key="add")
            yield Text(f"{len(s.rows)} linhas — escolhida: {s.picked}", muted=True, key="status")
        yield Table(
            s.rows,
            COLUMNS,
            sort=Gallery.sort,
            on_sort=Gallery.sort_rows,
            on_pick=Gallery.pick_row,
            selected=0,
            height="360px",
            key="table",
        )
        with Grid(cols=4, gap=4):
            yield List(["um", "dois", "três"], on_pick=Gallery.pick_list, selected=s.list_sel, key="list")
            yield List(["alfa", "beta"], render=lambda item: Text(f"@ {item}"), key="list_render")
            yield Tree(TREE, expanded=Gallery.expanded, selected=Gallery.tree_sel, label="Explorador", key="tree")
            yield Log(s.log_lines, height="10rem", key="log")
        yield Text(f"Lista: {s.list_pick}", muted=True, key="list_pick")


if __name__ == "__main__":
    App(Gallery(), view, title="Galeria de entrada", theme="light").run()
