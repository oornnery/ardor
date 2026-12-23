import pytest

from ardor import App, DataTable, MenuItem, State, Table, TableColumn, TableState
from ardor.testing import Tester

COLUMNS = (
    TableColumn("name", "Name", sortable=True, searchable=True),
    TableColumn("total", "Total", sortable=True, format="money"),
    TableColumn("status", "Status", badge={"ok": "success"}),
)


class Dash(State):
    rows: tuple[dict, ...] = tuple(
        {"name": n, "total": t, "status": "ok"} for n, t in (("Bia", 10.5), ("ana", 3), ("Caio", 1234.5), ("Dani", 7))
    )
    table: TableState = TableState()
    paged: TableState = TableState()
    last: str = ""

    def edit(self, row: dict) -> None:
        self.last = row["name"]


def view(s: Dash):
    yield DataTable(s.rows, COLUMNS, state=Dash.table, actions=[MenuItem("Edit", Dash.edit)], key="dt")
    yield DataTable(s.rows, COLUMNS, state=Dash.paged, page_size=2, key="paged")


def table_of(t: Tester, key: str):
    return t.find(f"{key}-table")


def names(t: Tester, key: str) -> list[str]:
    return [r["name"] for r in table_of(t, key).slice_rows(0, 99)["rows"]]


def test_formats_and_badge():
    t = Tester(App(Dash(), view))
    row = table_of(t, "dt").slice_rows(0, 1)["rows"][0]
    assert row["total"] == "$10.50"
    assert row["status"] == {"t": "ok", "tone": "success"}
    assert [c["align"] for c in table_of(t, "dt").props["columns"]] == ["left", "right", "left"]


def test_sort_and_filter_in_python():
    t = Tester(App(Dash(), view))
    t.send("dt-table", "sort", ["total", True])
    assert names(t, "dt") == ["Caio", "Bia", "Dani", "ana"]
    t.change("dt-filter", "DAN")
    assert names(t, "dt") == ["Dani"]
    assert t.state.table.page == 1


def test_selection_and_footer():
    t = Tester(App(Dash(), view))
    t.send("dt-table", "check", [1, True])
    assert t.state.table.selected == (1,)
    t.send("dt-table", "check_all", True)
    assert t.state.table.selected == (0, 1, 2, 3)
    assert "4 of 4 row(s) selected." in t.texts()
    t.send("dt-table", "check", [99, True])  # unknown row is rejected
    assert t.state.table.selected == (0, 1, 2, 3)


def test_pagination():
    t = Tester(App(Dash(), view))
    assert names(t, "paged") == ["Bia", "ana"]
    t.click("Next")
    assert t.state.paged.page == 2
    assert names(t, "paged") == ["Caio", "Dani"]


def test_row_action_gets_the_row():
    t = Tester(App(Dash(), view))
    t.send("dt-table", "action:0", 2)
    assert t.state.last == "Caio"


def test_requires_table_state():
    t = Tester(App(Dash(), lambda s: DataTable(s.rows, COLUMNS, state=Dash.last)))
    assert t.tree.kind == "alert"  # the view fails: the window shows the error, not a table


def test_bad_format_name():
    with pytest.raises(ValueError, match="unknown"):
        TableColumn("x", "X", format="nope")


def test_dragging_a_header_reorders_columns_and_rows_keep_their_values():
    t = Tester(App(Dash(), view))
    t.send("dt-table", "reorder", ["status", "name"])
    assert t.state.table.order == ("status", "name", "total")
    assert [c["name"] for c in table_of(t, "dt").props["columns"]] == ["status", "name", "total"]
    assert table_of(t, "dt").slice_rows(0, 1)["rows"][0]["total"] == "$10.50"
    t.send("dt-table", "reorder", ["status", "nope"])  # column that does not exist: rejected, nothing changes
    assert t.state.table.order == ("status", "name", "total")


def test_column_filter_narrows_rows_and_combines_with_the_search():
    t = Tester(App(Dash(), view))
    t.send("dt-table", "filter", ["name", "A"])
    assert names(t, "dt") == ["Bia", "ana", "Caio", "Dani"]
    t.send("dt-table", "filter", ["name", "an"])
    assert names(t, "dt") == ["ana", "Dani"]
    assert table_of(t, "dt").props["filters"] == {"name": "an"}
    t.change("dt-filter", "dani")
    assert names(t, "dt") == ["Dani"]
    t.send("dt-table", "filter", ["name", ""])
    assert t.state.table.filters == ()
    t.send("dt-table", "filter", ["name", 3])  # filter that is not text: rejected
    assert t.state.table.filters == ()


def test_column_menu_hides_a_column_but_never_the_last_one():
    t = Tester(App(Dash(), view))
    t.send("dt-table", "hide", "total")
    t.send("dt-table", "hide", "status")
    assert t.state.table.hidden == ("total", "status")
    t.send("dt-table", "hide", "name")
    assert [c["name"] for c in table_of(t, "dt").props["columns"]] == ["name"]


def test_column_menu_lists_values_and_picking_some_keeps_only_those_rows():
    t = Tester(App(Dash(), view))
    facets = table_of(t, "dt").props["facets"]
    assert facets["status"] == [["ok", 4]]
    assert [text for text, _ in facets["name"]] == ["ana", "Bia", "Caio", "Dani"]
    t.send("dt-table", "picks", ["name", ["ana", "Dani"]])
    assert names(t, "dt") == ["ana", "Dani"]
    assert table_of(t, "dt").props["picks"] == {"name": ["ana", "Dani"]}
    t.send("dt-table", "picks", ["name", ["Zé"]])  # value the column does not have: rejected
    assert t.state.table.picks == (("name", ("ana", "Dani")),)
    t.send("dt-table", "picks", ["name", []])
    assert t.state.table.picks == ()
    assert len(names(t, "dt")) == 4


class Orders(State):
    rows: tuple[dict, ...] = ({"name": "Bia", "total": 1}, {"name": "Caio", "total": 2})
    log: tuple = ()

    def sort(self, column: str, descending: bool) -> None:
        self.log = (*self.log, ("sort", column, descending))

    def move(self, column: str, target: str) -> None:
        self.log = (*self.log, ("move", column, target))

    def filter(self, column: str, text: str) -> None:
        self.log = (*self.log, ("filter", column, text))

    def hide(self, column: str) -> None:
        self.log = (*self.log, ("hide", column))

    def check(self, row: int, on: bool) -> None:
        self.log = (*self.log, ("check", row, on))

    def check_all(self, on: bool) -> None:
        self.log = (*self.log, ("all", on))

    async def send(self, row: dict) -> None:
        self.log = (*self.log, ("send", row["name"]))


class Shop(State):
    orders: Orders = Orders()


def shop_view(s: Shop):
    yield Table(
        s.orders.rows,
        COLUMNS[:2],
        key="t",
        filters={},
        checked=(),
        actions=[MenuItem("Send", Orders.send)],
        on_sort=Orders.sort,
        on_reorder=Orders.move,
        on_filter=Orders.filter,
        on_hide=Orders.hide,
        on_check=Orders.check,
        on_check_all=Orders.check_all,
    )


def test_table_handlers_run_on_the_sub_state_they_belong_to():
    t = Tester(App(Shop(), shop_view))
    sent = [
        ("sort", ["name", True], ("sort", "name", True)),
        ("reorder", ["total", "name"], ("move", "total", "name")),
        ("filter", ["name", "bi"], ("filter", "name", "bi")),
        ("hide", "total", ("hide", "total")),
        ("check", [1, True], ("check", 1, True)),
        ("check_all", True, ("all", True)),
        ("action:0", 1, ("send", "Caio")),
    ]
    for event, data, _ in sent:
        t.send("t", event, data)
    t.settle()
    assert t.state.orders.log == tuple(logged for _, _, logged in sent)


@pytest.mark.parametrize("row", [-1, 2, True, "0", None, [0, 0]])
def test_a_row_action_on_an_unknown_row_is_refused(row):
    t = Tester(App(Shop(), shop_view))
    t.send("t", "action:0", row)
    t.settle()
    assert t.state.orders.log == ()


class Rows(State):
    last: tuple = ()

    def sort(self, col: str, desc: bool = False) -> None:
        self.last = (col, desc)

    def edit(self, row) -> None:
        self.last = ("edit", row[0])


def rows_view(_s: Rows):
    actions = [MenuItem("Edit", Rows.edit, key="edit"), MenuItem("Delete", Rows.edit, disabled=True)]
    yield Table(
        [("Ana",), ("Bia",)],
        columns=[TableColumn("name", "Name", sortable=True)],
        on_sort=Rows.sort,
        actions=actions,
        key="t",
    )


def test_a_default_in_the_handler_still_gets_the_value_of_the_event():
    t = Tester(App(Rows(), rows_view))
    t.send("t", "sort", ["name", True])
    assert t.state.last == ("name", True)


def test_a_row_action_answers_by_its_key_and_a_disabled_one_never():
    t = Tester(App(Rows(), rows_view))
    t.send("t", "action:edit", 1)
    assert t.state.last == ("edit", "Bia")
    assert "action:1" not in t.find("t").events
