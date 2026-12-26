"""DataView columns per view: hide, resize, reorder (kept in the ViewSpec) and the Properties menu."""

import pytest

from ardor import App, DataField, DataView, State, ViewSpec
from ardor.testing import Tester
from ardor.tree import iter_nodes

from .data import FIELDS, ROWS


class Db(State):
    table: ViewSpec = ViewSpec("table")
    board: ViewSpec = ViewSpec("board", group_by="status", fields=("hours", "due", "tags"))
    view: str = "table"
    saved: int = 0

    def save(self, spec: ViewSpec) -> None:
        setattr(self, spec.kind, spec)
        self.saved += 1


def make(*, persist: bool = True) -> Tester:
    fields = (*FIELDS[:3], DataField("due", type="date", width=120), *FIELDS[4:])

    def page(s: Db):
        views = (s.table, s.board, ViewSpec("list", group_by="status"), ViewSpec("gallery", hidden=("hours",)))
        yield DataView(ROWS, fields, views=views, view=Db.view, on_views=Db.save if persist else None, key="dv")

    return Tester(App(Db(), page))


def keys_of(t: Tester) -> list[str]:
    return [c["key"] for c in t.find("dv-table").props["columns"]]


def test_hidden_fields_leave_the_table_and_order_moves_the_rest():
    t = Tester(
        App(
            Db(table=ViewSpec("table", hidden=("tags", "cost"), order=("hours", "title"), widths={"hours": 77})),
            lambda s: [DataView(ROWS, FIELDS, views=(s.table,), key="dv")],
        )
    )
    cols = t.find("dv-table").props["columns"]
    assert [c["key"] for c in cols] == ["hours", "title", "status", "due", "done", "project"]
    assert cols[0]["width"] == 77


def test_a_resize_reaches_on_views_as_a_view_with_the_new_width():
    t = make()
    t.send("dv-table", "columns", [[k, 90 if k == "hours" else None] for k in keys_of(t)])
    assert t.state.table.width_of == {"hours": 90}
    assert [c["width"] for c in t.find("dv-table").props["columns"] if c["key"] == "hours"] == [90]


def test_a_width_the_field_has_by_itself_is_not_kept_and_none_drops_a_width_of_the_view():
    t = make()
    layout = [[k, 120 if k == "due" else None] for k in keys_of(t)]  # 120 is the width of `due`
    t.send("dv-table", "columns", layout)
    assert t.state.table.widths == ()
    t.send("dv-table", "columns", [[k, 50 if k == "title" else None] for k in keys_of(t)])
    assert t.state.table.width_of == {"title": 50}
    t.send("dv-table", "columns", [[k, None] for k in keys_of(t)])  # double click on the edge: reset
    assert t.state.table.widths == ()


def test_dragging_a_column_reaches_on_views_as_the_new_order_and_the_table_follows():
    t = make()
    order = ["hours", *[k for k in keys_of(t) if k != "hours"]]
    t.send("dv-table", "columns", [[k, None] for k in order])
    assert t.state.table.order[0] == "hours"
    assert keys_of(t) == order


def test_a_hidden_field_keeps_its_place_in_the_order_when_columns_move():
    t = make()
    t.send("dv-prop-status", "change", False)
    visible = keys_of(t)
    t.send("dv-table", "columns", [[k, None] for k in reversed(visible)])
    assert set(t.state.table.order) == {f.name for f in FIELDS}
    assert t.state.table.order[-1] == "status"


@pytest.mark.parametrize(
    "bad",
    [
        [["title", None]],  # not every column
        [["nope", None]],
        [["title", -3]] + [[k, None] for k in ("status", "tags", "due", "hours", "done", "project", "cost")],
        "title",
        None,
    ],
)
def test_a_bad_column_layout_is_refused(bad):
    t = make()
    t.send("dv-table", "columns", bad)
    assert t.state.saved == 0


def test_the_properties_menu_hides_and_shows_a_field_in_the_current_view():
    t = make()
    t.send("dv-prop-hours", "change", False)
    assert t.state.table.hidden == ("hours",)
    assert "hours" not in keys_of(t)
    t.send("dv-prop-hours", "change", True)
    assert t.state.table.hidden == ()
    assert "hours" in keys_of(t)


def test_the_title_field_has_no_switch_to_turn_it_off_and_a_bad_value_is_refused():
    t = make()
    assert t.find("dv-prop-title").props["disabled"] is True
    t.send("dv-prop-hours", "change", "no")
    assert t.state.saved == 0
    with pytest.raises(ValueError, match="cannot be hidden"):
        DataView(ROWS, FIELDS, views=(ViewSpec("table", hidden=("title",)),))


def test_there_is_no_properties_menu_without_on_views():
    t = make(persist=False)
    assert not any("dv-prop" in str(n.key) for n in iter_nodes(t.tree))


def test_hidden_fields_leave_the_cards_of_the_board_the_list_and_the_gallery():
    t = make()
    t.send("dv-views", "change", "board")
    card = next(c for col in t.find("dv-board").props["columns"] for c in col["cards"] if c["id"] == "1")
    assert "3" in card["description"]  # hours of row 1
    t.send("dv-prop-hours", "change", False)
    card = next(c for col in t.find("dv-board").props["columns"] for c in col["cards"] if c["id"] == "1")
    assert "3" not in card["description"]
    assert "2026-05-06" in card["description"]


def test_the_list_draws_the_values_of_a_row_as_they_are():
    rows = ({"id": 1, "title": "C:\\new\\*a*"}, {"id": 2, "title": "**b** [c](https://x.com)"})
    t = Tester(App(Db(), lambda s: [DataView(rows, FIELDS[:1], views=(ViewSpec("list"),), key="dv")]))
    drawn = [n.props["text_html"] for n in reversed(list(iter_nodes(t.tree))) if n.kind == "item-title"]
    assert drawn == ["C:\\new\\*a*", "**b** [c](https://x.com)"]


def test_the_gallery_uses_its_own_hidden_list():
    t = make()
    t.send("dv-views", "change", "gallery")
    labels = {name for item in t.find("dv-gallery").props["items"] for name, _ in item["fields"]}
    assert "Hours" not in labels
    assert "Status" in labels


def test_a_view_checks_the_fields_it_names():
    with pytest.raises(ValueError, match="unknown field"):
        ViewSpec("table", hidden=("nope",)).check({"title": DataField("title")})
    with pytest.raises(ValueError, match="once"):
        ViewSpec("table", order=("a", "a"))
    with pytest.raises(ValueError, match="width"):
        ViewSpec("table", widths={"a": 0})
    assert ViewSpec("table", widths=(("a", 40),)).width_of == {"a": 40}
