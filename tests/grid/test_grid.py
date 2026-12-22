"""DataGrid: edits validated and converted by the column type, batch paste, add, delete and columns."""

from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

import pytest

from ardor import App, DataGrid, GridColumn, GridEdit, State, Text
from ardor.testing import Tester

COLUMNS = (
    GridColumn("title", "Title", required=True),
    GridColumn("status", "Status", "select", ("To do", "Done")),
    GridColumn("tags", "Etiquetas", "multi", ("Bug", "Docs")),
    GridColumn("due", "Prazo", "date"),
    GridColumn("hours", "Horas", "number"),
    GridColumn("done", "Done", "checkbox"),
    GridColumn("link", "Link", "url"),
    GridColumn("code", "Code", editable=False),
)


def make_rows() -> tuple[dict, ...]:
    return (
        {"id": 1, "title": "Um", "status": "To do", "tags": (), "due": None, "hours": 1, "done": False, "link": ""},
        {"id": 2, "title": "Dois", "status": None, "tags": ("Bug",), "due": None, "hours": None, "done": True},
    )


class Sheet(State):
    rows: tuple[dict, ...] = make_rows()
    edits: int = 0
    deleted: tuple[int, ...] = ()
    layout: tuple[tuple[str, int | None], ...] = ()
    added: int = 0

    def edit(self, edit: GridEdit) -> None:
        self.rows = edit.apply(self.rows)
        self.edits += 1

    def add(self) -> None:
        self.rows = (*self.rows, {"id": 3 + self.added, "title": ""})
        self.added += 1

    def delete(self, ids: tuple[int, ...]) -> None:
        self.deleted = ids
        self.rows = tuple(r for r in self.rows if r["id"] not in ids)

    def columns(self, layout: tuple[tuple[str, int | None], ...]) -> None:
        self.layout = layout


def view(s: Sheet):
    yield DataGrid(
        s.rows,
        COLUMNS,
        on_edit=Sheet.edit,
        on_add=Sheet.add,
        on_delete=Sheet.delete,
        on_columns=Sheet.columns,
        key="g",
    )


def make_tester() -> Tester:
    return Tester(App(Sheet(), view))


def row(t: Tester, n: int) -> dict:
    return next(r for r in t.state.rows if r["id"] == n)


@pytest.mark.parametrize(
    ("key", "raw", "expected"),
    [
        ("title", "New", "New"),
        ("hours", 2.5, 2.5),
        ("hours", 3.0, 3),
        ("hours", None, None),
        ("done", True, True),
        ("status", "Done", "Done"),
        ("status", None, None),
        ("tags", ["Docs", "Bug"], ("Docs", "Bug")),
        ("due", "2026-12-24", date(2026, 12, 24)),
        ("due", "", None),
        ("link", "https://exemplo.com/a", "https://exemplo.com/a"),
        ("link", "mailto:a@b.co", "mailto:a@b.co"),
    ],
)
def test_edit_arrives_converted_by_the_column_type(key, raw, expected):
    t = make_tester()
    t.send("g", "edit", [[1, key, raw]])
    assert row(t, 1)[key] == expected
    assert type(row(t, 1)[key]) is type(expected)


@pytest.mark.parametrize(
    "bad",
    [
        [[1, "hours", "3"]],  # text where a number fits
        [[1, "hours", True]],
        [[1, "hours", float("inf")]],
        [[1, "status", "Inexistente"]],
        [[1, "tags", ["Bug", "Bug"]]],
        [[1, "tags", "Bug"]],
        [[1, "due", "31/12/2026"]],
        [[1, "due", 5]],
        [[1, "link", "javascript:alert(1)"]],
        [[1, "link", "https://"]],
        [[1, "done", "sim"]],
        [[1, "title", ""]],  # required
        [[1, "title", 7]],
        [[1, "code", "x"]],  # read-only
        [[1, "nothing", "x"]],  # column that does not exist
        [[9, "title", "x"]],  # row that does not exist
        [["1", "title", "x"]],
        [[1, "title"]],
        [],
        "1",
        None,
    ],
)
def test_invalid_edit_is_refused_and_changes_nothing(bad):
    t = make_tester()
    t.send("g", "edit", bad)
    assert t.state.edits == 0
    assert t.state.rows == make_rows()


def test_paste_is_one_event_with_every_cell_and_is_all_or_nothing():
    t = make_tester()
    t.send("g", "edit", [[1, "title", "A"], [1, "hours", 9], [2, "title", "B"], [2, "status", "Done"]])
    assert t.state.edits == 1
    assert (row(t, 1)["title"], row(t, 1)["hours"], row(t, 2)["title"], row(t, 2)["status"]) == ("A", 9, "B", "Done")
    t.send("g", "edit", [[1, "title", "C"], [2, "hours", "x"]])
    assert t.state.edits == 1
    assert row(t, 1)["title"] == "A"


def test_paste_limit_is_enforced():
    t = make_tester()
    t.send("g", "edit", [[1, "hours", 1]] * 2001)
    assert t.state.edits == 0


def test_apply_keeps_the_originals_and_works_with_objects():
    @dataclass(frozen=True)
    class Item:
        id: int
        name: str = ""

    items = (Item(1), Item(2, "b"))
    edit = GridEdit(2, "name", "c", more=(GridEdit(1, "name", "a"),))
    assert [i.name for i in edit.apply(items)] == ["a", "c"]
    assert items[1].name == "b"


def test_add_and_delete_rows():
    t = make_tester()
    t.send("g", "add")
    assert [r["id"] for r in t.state.rows] == [1, 2, 3]
    t.send("g", "delete", [1, 3])
    assert t.state.deleted == (1, 3)
    assert [r["id"] for r in t.state.rows] == [2]


@pytest.mark.parametrize("bad", [[], [9], [1, 1], ["1"], [True], "1", None])
def test_invalid_delete_is_refused(bad):
    t = make_tester()
    t.send("g", "delete", bad)
    assert t.state.deleted == ()
    assert len(t.state.rows) == 2


def test_columns_layout_is_validated_and_rounded():
    t = make_tester()
    names = [c.key for c in COLUMNS]
    layout = [[k, 120.4 if k == "title" else None] for k in reversed(names)]
    t.send("g", "columns", layout)
    assert t.state.layout[0] == ("code", None)
    assert dict(t.state.layout)["title"] == 120
    for bad in ([["title", 100]], [[k, -1] for k in names], [[k, None] for k in names[:-1]] + [["title", None]]):
        t.send("g", "columns", bad)
    assert dict(t.state.layout)["title"] == 120


def test_wire_format_and_read_only_without_on_edit():
    t = make_tester()
    props = t.find("g").props
    assert (props["editable"], props["addable"], props["deletable"]) == (True, True, True)
    assert props["rows"][1]["v"]["tags"] == ["Bug"]
    assert props["columns"][3] == {"key": "due", "title": "Prazo", "type": "date", "editable": True}
    ro = Tester(App(Sheet(), lambda s: DataGrid(s.rows, COLUMNS, key="g")))
    assert "editable" not in ro.find("g").props


def test_construction_errors():
    unknown: Any = "cor"
    with pytest.raises(ValueError, match="type"):
        GridColumn("a", "A", unknown)
    with pytest.raises(ValueError, match="options"):
        GridColumn("a", "A", "select")
    with pytest.raises(ValueError, match="key"):
        DataGrid([], [GridColumn("a", "A"), GridColumn("a", "B")])
    with pytest.raises(ValueError, match="id"):
        DataGrid([{"title": "x"}], COLUMNS)
    with pytest.raises(ValueError, match="unique"):
        DataGrid([{"id": 1}, {"id": 1}], COLUMNS)


@pytest.mark.parametrize(
    "bad",
    [
        [[1, "tags", [["a"]]]],  # list inside the list: used to be a TypeError
        [[1, "tags", [1]]],
        [[1, "hours", 10**400]],  # used to be OverflowError
        [[True, "title", "x"]],  # True is not the id 1
    ],
)
def test_odd_page_values_are_value_errors_not_other_exceptions(bad):
    t = make_tester()
    t.send("g", "edit", bad)
    assert t.state.edits == 0
    with pytest.raises(ValueError, match="options"):
        COLUMNS[2].clean([["a"]])
    with pytest.raises(ValueError, match="number"):
        COLUMNS[4].clean(10**400)


def test_initial_rows_are_checked_by_column_type():
    def grid(row: dict) -> DataGrid:
        return DataGrid([{"id": 1, "title": "x", **row}], COLUMNS)

    assert grid({"due": datetime(2026, 12, 24, 10, 30)}).props["rows"][0]["v"]["due"] == "2026-12-24"
    for bad in (
        {"tags": "Bug"},
        {"tags": [1]},
        {"done": "sim"},
        {"hours": float("nan")},
        {"hours": True},
        {"due": "x"},
    ):
        with pytest.raises(ValueError, match=r"column|invalid"):
            grid(bad)


def test_date_column_gets_the_calendar_icon_only_when_present():
    assert DataGrid([], COLUMNS).props["calendar_icon"]
    assert DataGrid([], [GridColumn("a", "A")]).props.get("calendar_icon") is None


def test_components_after_the_columns_are_the_footer_and_follow_the_state():
    def footed(s: Sheet):
        yield DataGrid(s.rows, COLUMNS, Text(f"{len(s.rows)} rows", key="foot"), on_delete=Sheet.delete, key="g")

    t = Tester(App(Sheet(), footed))
    assert [c.props["text"] for c in t.find("g").children] == ["2 rows"]
    t.send("g", "delete", [1])
    assert t.find("foot").props["text"] == "1 rows"
