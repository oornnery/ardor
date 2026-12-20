"""Dados: DataTable, Table, List, Pagination, Log e Tree."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from ardor import (
    Avatar,
    Badge,
    Button,
    Column,
    DataTable,
    List,
    Log,
    MenuItem,
    Pagination,
    Row,
    State,
    Table,
    TableColumn,
    TableState,
    Text,
    Tree,
    TreeItem,
    toast,
)

from ..kit import Dice, demo, page
from ..registry import docs

CUSTOMERS = (
    "Ana Souza",
    "Bruno Lima",
    "Carla Dias",
    "Diego Reis",
    "Elisa Prado",
    "Fábio Nunes",
    "Gabi Alves",
    "Hugo Melo",
)
STATUS = ("Pago", "Pendente", "Cancelado", "Reembolsado")


@dataclass(frozen=True, slots=True)
class Order:
    number: int
    customer: str
    status: str
    total: float
    day: date


def make_orders(count: int = 40) -> tuple[Order, ...]:
    rng = Dice(7)
    start = date(2026, 1, 1)
    return tuple(
        Order(
            1000 + n,
            rng.choice(CUSTOMERS),
            rng.choice(STATUS),
            round(rng.uniform(40, 2800), 2),
            start + timedelta(days=rng.randrange(300)),
        )
        for n in range(count)
    )


PROJECT = (
    TreeItem(
        "src",
        "src",
        [
            TreeItem("app", "app", [TreeItem("main", "main.py"), TreeItem("views", "views.py")]),
            TreeItem("models", "models.py"),
        ],
    ),
    TreeItem("tests", "tests", [TreeItem("t1", "test_views.py"), TreeItem("t2", "test_models.py")]),
    TreeItem("readme", "README.md"),
)
BOOT_LOG = (
    "10:02:11 INFO  servidor iniciado na porta 8000",
    "10:02:11 INFO  conectado ao banco ardor_dev",
    "10:02:14 WARN  cache vazio, aquecendo",
    "10:02:15 INFO  GET /pedidos 200 12ms",
    "10:02:19 ERROR POST /pagamentos 502 cartão recusado",
)


class DataState(State):
    orders: tuple[Order, ...] = make_orders()
    table: TableState = TableState()
    table_plain: TableState = TableState()
    table_virtual: TableState = TableState()
    sort: tuple[str, bool] | None = ("number", False)
    picked: int | None = None
    checked: tuple[int, ...] = (2,)
    list_sel: int | None = 1
    list_names: tuple[str, ...] = ()
    page: int = 3
    page_small: int = 1
    log: tuple[str, ...] = BOOT_LOG
    expanded: tuple[str, ...] = ("src", "app")
    tree_sel: str | None = "views"

    def pick(self, row: Order) -> None:
        self.picked = row.number

    def copy_number(self, row: Order) -> None:
        toast(f"Pedido {row.number} copiado")

    def cancel(self, row: Order) -> None:
        toast(f"Pedido {row.number} cancelado", tone="destructive")

    def check(self, row_id: int, on: bool) -> None:
        self.checked = tuple(sorted({*self.checked, row_id} if on else set(self.checked) - {row_id}))

    def check_all(self, on: bool) -> None:
        self.checked = tuple(range(8)) if on else ()

    def pick_fruit(self, name: str) -> None:
        self.list_names = (*self.list_names, name)[-3:]

    def pick_row(self, index: int) -> None:
        self.list_sel = index

    def add_log(self) -> None:
        n = len(self.log)
        self.log = (*self.log, f"10:03:{n:02d} INFO  GET /clientes/{n} 200 {8 + n}ms")

    def clear_log(self) -> None:
        self.log = ()

    def pick_node(self, node: str) -> None:
        self.tree_sel = node


# ---------------------------------------------------------------- DataTable


def datatable_basic(s):
    columns = [
        TableColumn("number", "Pedido", width="6rem", sortable=True),
        TableColumn("customer", "Cliente", sortable=True, searchable=True),
        TableColumn("status", "Status", width="9rem", sortable=True, badge={"Pago": "success", "Pendente": "warning"}),
        TableColumn("total", "Total", width="8rem", sortable=True, format="money"),
    ]
    yield DataTable(s.data.orders, columns, state=DataState.table, page_size=6, key="orders")
    marked = [s.data.orders[i] for i in s.data.table.selected]
    total = f"{sum(o.total for o in marked):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    yield Text(f"Soma das marcadas: R$ {total}", muted=True, size="sm")


def datatable_actions(s):
    columns = [
        TableColumn("number", "Pedido", width="6rem"),
        TableColumn("customer", "Cliente"),
        TableColumn("day", "Data", width="8rem", format="date"),
    ]
    yield DataTable(
        s.data.orders[:12],
        columns,
        state=DataState.table_plain,
        page_size=5,
        select=False,
        actions=[MenuItem("Copiar número", DataState.copy_number), MenuItem("Cancelar", DataState.cancel)],
        placeholder="Buscar cliente...",
        key="orders-actions",
    )


def datatable_virtual(s):
    columns = [TableColumn("number", "Pedido", width="6rem", sortable=True), TableColumn("customer", "Cliente")]
    yield DataTable(
        s.data.orders, columns, state=DataState.table_virtual, select=False, on_pick=DataState.pick, key="v"
    )


@docs("data", "DataTable")
def data_table_page(s):
    yield page(
        "DataTable",
        "A tabela de dados do shadcn pronta: filtro, colunas visíveis, ordenação, seleção, rodapé e paginação.",
        demo(
            datatable_basic,
            "Completa",
            "Clique num cabeçalho para ordenar ou buscar só naquela coluna; segure e arraste para trocar a coluna "
            "de lugar. O `TableState` guarda tudo.",
            width=44,
        ),
        demo(
            datatable_actions,
            "Com menu por linha",
            "`actions` põe um menu ⋯ em cada linha; sem `select` some a coluna de caixas.",
            width=40,
        ),
        demo(
            datatable_virtual,
            "Sem paginação",
            "Sem `page_size` a tabela rola. `on_pick` recebe a linha clicada.",
            width=34,
        ),
        props={
            "rows": "As linhas: dataclasses, dicts ou tuplas.",
            "columns": "Lista de `TableColumn`.",
            "state": "Campo `TableState` do estado: filtro, ordem das linhas, colunas (visíveis, posição, filtro) "
            "e página.",
            "page_size": "Linhas por página; sem valor a tabela rola.",
            "select": "Mostra as caixas de seleção.",
            "actions": "Itens do menu ⋯ de cada linha; o handler recebe a linha.",
            "on_pick": "Handler chamado com a linha clicada.",
            "placeholder": "Texto do campo de filtro.",
        },
        also=("TableState",),
    )


# ---------------------------------------------------------------- Table


def table_sort(s):
    column, desc = s.data.sort or ("number", False)
    rows = sorted(s.data.orders[:8], key=lambda o: getattr(o, column), reverse=desc)
    columns = [
        TableColumn("number", "Pedido", width="6rem", sortable=True),
        TableColumn("customer", "Cliente", sortable=True),
        TableColumn("total", "Total", width="8rem", sortable=True, format="money"),
    ]
    yield Table(rows, columns, sort=DataState.sort, on_pick=DataState.pick, fit=True)
    yield Text(f"Pedido escolhido: {s.data.picked or 'nenhum'}", muted=True, size="sm")


def table_format(s):
    columns = [
        TableColumn("customer", "Cliente"),
        TableColumn(
            "status",
            "Status",
            width="9rem",
            badge={"Pago": "success", "Pendente": "warning", "Cancelado": "destructive"},
        ),
        TableColumn("total", "Total", width="8rem", format="money"),
        TableColumn("day", "Data", width="8rem", format="date"),
    ]
    yield Table(s.data.orders[:6], columns, fit=True)


def table_check(s):
    rows = s.data.orders[:8]
    columns = [TableColumn("number", "Pedido", width="6rem"), TableColumn("customer", "Cliente")]
    yield Table(
        rows, columns, checked=s.data.checked, on_check=DataState.check, on_check_all=DataState.check_all, fit=True,
    )  # fmt: skip
    yield Text(f"{len(s.data.checked)} de {len(rows)} marcados", muted=True, size="sm")


def table_empty():
    yield Table([], [TableColumn("name", "Nome")], empty="Nenhum cliente cadastrado", fit=True)


@docs("data", "Table")
def table_page(s):
    yield page(
        "Table",
        "Tabela virtual: 50 mil linhas sem pôr nenhuma na árvore. É a base do `DataTable`.",
        demo(table_sort, "Ordenável", "O cabeçalho emite `sort`; quem ordena as linhas é o seu estado.", width=36),
        demo(table_format, "Formatos e badges", "`format` e `badge` formatam a coluna sem código extra.", width=40),
        demo(table_check, "Com seleção", "`checked`, `on_check` e `on_check_all` ligam as caixas.", width=30),
        demo(table_empty, "Vazia", "`empty` é o texto quando não há linhas.", width=26),
        props={
            "rows": "Dataclasses, dicts ou tuplas.",
            "columns": "Lista de `TableColumn`.",
            "sort": "Campo `(coluna, decrescente)` do estado.",
            "on_pick": "Handler chamado com a linha clicada.",
            "checked": "Ids das linhas marcadas; liga a coluna de caixas.",
            "actions": "Itens do menu ⋯ por linha.",
            "fit": "Tira o teto de altura (tabelas curtas ou paginadas).",
            "empty": "Texto quando não há linhas.",
        },
        also=("TableColumn",),
    )


# ---------------------------------------------------------------- List

FRUITS = ("Maçã", "Banana", "Laranja", "Manga", "Uva")


def list_basic(s):
    yield List(FRUITS, on_pick=DataState.pick_fruit, selected=None, width="100%")
    yield Text(f"Escolhidos: {', '.join(s.data.list_names) or 'nenhum'}", muted=True, size="sm")


def list_render(s):
    people = ("Ana Souza", "Bruno Lima", "Carla Dias")
    yield List(
        range(len(people)),
        lambda i: Row(Avatar(name=people[i]), Text(people[i]), Badge("ativo", tone="success", dot=True), gap=3),
        on_pick=DataState.pick_row,
        selected=s.data.list_sel,
        width="100%",
    )


def list_disabled(s):
    yield List(FRUITS, disabled=lambda fruit: fruit in ("Laranja", "Uva"), on_pick=DataState.pick_fruit, width="100%")
    yield Text(
        "Setas e PageUp/PageDown pulam os desabilitados; digite uma letra para ir ao item.", muted=True, size="sm"
    )


def list_empty():
    yield List([], empty="Nenhuma tarefa por aqui", width="100%")


@docs("data", "List")
def list_doc(s):
    yield page(
        "List",
        "Lista simples com escolha por clique, Enter e setas. Para listas enormes, use `Table`.",
        demo(list_basic, "Padrão", "O item vira texto; `on_pick` recebe o próprio item.", width=20),
        demo(list_render, "Itens ricos", "`render(item)` devolve qualquer componente; `selected` marca um.", width=30),
        demo(list_disabled, "Desabilitados e busca por letra", "`disabled(item)` bloqueia o item.", width=30),
        demo(list_empty, "Vazia", width=20),
        props={
            "items": "Os itens, de qualquer tipo.",
            "render": "Função item -> componente ou texto.",
            "on_pick": "Handler chamado com o item clicado.",
            "selected": "Índice do item marcado.",
            "disabled": "Função item -> bool; os itens que dão True não podem ser escolhidos.",
            "empty": "Texto quando não há itens.",
        },
    )


# ---------------------------------------------------------------- Pagination


def pagination_basic(s):
    first = (s.data.page - 1) * 5
    with Column(gap=1):
        for n in range(first, first + 5):
            yield Text(f"Pedido #{1000 + n}", size="sm", key=f"p{n}")
    yield Pagination(DataState.page, pages=12)


def pagination_few(s):
    yield Pagination(DataState.page_small, pages=4)


def pagination_handler(s):
    yield Pagination(1, pages=6, on_change=DataState.pick_row)
    yield Text(f"Último índice recebido: {s.data.list_sel}", muted=True, size="sm")


@docs("data", "Pagination")
def pagination_page(s):
    yield page(
        "Pagination",
        "Páginas numeradas com anterior e próxima, e reticências quando são muitas.",
        demo(pagination_basic, "Padrão", "`Pagination(Estado.campo, pages=12)` lê e grava a página sozinho."),
        demo(pagination_few, "Poucas páginas"),
        demo(
            pagination_handler, "Com handler", "`on_change` recebe o número escolhido, no lugar da gravação automática."
        ),
        props={
            "target": "O campo `int` com a página atual (começa em 1).",
            "pages": "Quantas páginas existem.",
            "on_change": "Handler que recebe a página.",
        },
    )


# ---------------------------------------------------------------- Log


def log_basic(s):
    with Row(gap=2):
        yield Button("Nova requisição", size="sm", variant="outline", icon="plus", on_click=DataState.add_log)
        yield Button("Limpar", size="sm", variant="ghost", on_click=DataState.clear_log)
    yield Log(s.data.log, follow=True, height=36, width="100%")


def log_text():
    yield Log("Compilando...\nLinkando...\nPronto em 1,2s", height=24, width="100%")


@docs("data", "Log")
def log_page(s):
    yield page(
        "Log",
        "Linhas em fonte monoespaçada, com rolagem automática para o fim quando chegam linhas novas.",
        demo(log_basic, "Padrão", "Com `follow=True` (o padrão) a área acompanha o que chega.", width=44),
        demo(log_text, "De um texto", "Uma `str` com quebras de linha também serve.", width=30),
        props={
            "lines": "Uma lista de linhas ou uma `str` com quebras.",
            "follow": "Rola sozinho para o fim quando chegam linhas novas.",
            "on_scroll": "O mesmo do `Scroll`: `on_scroll(state, evento)` com um `ScrollEvent`.",
            "height": "Altura da área: número na escala ou CSS.",
        },
    )


# ---------------------------------------------------------------- Tree


def tree_basic(s):
    yield Tree(PROJECT, expanded=DataState.expanded, selected=DataState.tree_sel, label="Projeto", width="100%")
    yield Text(f"Selecionado: {s.data.tree_sel or 'nada'}", muted=True, size="sm")


def tree_handler(s):
    yield Tree(PROJECT, on_pick=DataState.pick_node, label="Arquivos", width="100%")
    yield Text(f"Clicou em: {s.data.tree_sel}", muted=True, size="sm")


def tree_closed():
    yield Tree(PROJECT[:2], label="Pastas", width="100%")


@docs("data", "Tree")
def tree_page(s):
    yield page(
        "Tree",
        "Árvore acessível: setas navegam, Enter escolhe, direita e esquerda abrem e fecham.",
        demo(
            tree_basic,
            "Com estado",
            "`expanded` e `selected` ligam a campos; o estado sabe o que está aberto.",
            width=22,
        ),
        demo(tree_handler, "Com handler", "`on_pick` recebe o id do nó.", width=22),
        demo(tree_closed, "Sem ligação", "Sem estado, a árvore ainda abre, fecha e seleciona localmente.", width=22),
        props={
            "nodes": "Lista de `TreeItem(id, rótulo, filhos)`.",
            "expanded": "Campo com a tupla de ids abertos.",
            "selected": "Campo com o id selecionado.",
            "on_pick": "Handler que recebe o id do nó escolhido.",
            "on_toggle": "Handler que recebe `(id, aberto)`.",
        },
        also=("TreeItem",),
    )
