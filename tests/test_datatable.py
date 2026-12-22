import pytest

from ardor import App, DataTable, MenuItem, State, TableColumn, TableState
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
    t.send("dt-table", "action", [2, 0])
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
