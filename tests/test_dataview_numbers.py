"""DataView numbers: money, numeric rollups and formulas are right-aligned and formatted in every view."""

import pytest

from ardor import App, DataField, DataView, State, ViewSpec
from ardor.components.dataview_fields import check_fields
from ardor.components.dataview_records import records
from ardor.components.dataview_views import ViewKind
from ardor.testing import Tester
from ardor.tree import iter_nodes

ITEMS = ({"id": 1, "name": "A", "hours": 3}, {"id": 2, "name": "B", "hours": 4}, {"id": 3, "name": "C", "hours": 1})
PEOPLE = ({"id": "a", "name": "Ann", "rate": 50}, {"id": "b", "name": "Ben", "rate": 75.5})
ROWS = (
    {"id": 1, "name": "Alpha", "price": 1234.5, "qty": 2, "team": ("a", "b"), "note": "x"},
    {"id": 2, "name": "Beta", "price": 10, "qty": 0, "team": (), "note": "y"},
)
FIELDS = (
    DataField("name"),
    DataField("price", type="money"),
    DataField("qty", type="number"),
    DataField("team", type="relation", to=PEOPLE, to_label="name", many=True),
    DataField("pay", type="rollup", relation="team", field="rate", fn="sum"),
    DataField("mean", type="rollup", relation="team", field="rate", fn="avg"),
    DataField("people", type="rollup", relation="team", fn="count"),
    DataField("names", type="rollup", relation="team", field="name", fn="list"),
    DataField("total", type="formula", formula="price * qty", format="money"),
    DataField("share", type="formula", formula="qty * 100 / 3", format="percent"),
    DataField("double", type="formula", formula="qty * 2"),
    DataField("label", type="formula", formula=lambda row: f"{row['name']}!"),
    DataField("broken", type="formula", formula="price *"),
    DataField("note"),
)


def make(view: ViewKind) -> Tester:
    return Tester(App(State(), lambda s: DataView(ROWS, FIELDS, views=(ViewSpec(view),), view=view, key="dv")))


def columns(t: Tester) -> dict:
    return {c["key"]: c for c in t.find("dv-table").props["columns"]}


def test_table_columns_say_which_go_right_and_which_are_money():
    cols = columns(make("table"))
    assert cols["price"]["format"] == "money"
    assert cols["qty"].get("align") is None  # a number column is already on the right
    for name in ("pay", "mean", "people", "total", "share", "double"):
        assert cols[name]["align"] == "right", name
    for name in ("names", "label", "broken", "name"):
        assert "align" not in cols[name], name


def test_a_formula_without_format_goes_right_only_when_its_values_are_numbers():
    t = make("table")
    assert columns(t)["double"]["align"] == "right"
    assert "align" not in columns(t)["broken"]  # nothing but #ERR
    assert t.find("dv-table").props["rows"][0]["v"]["broken"] == "#ERR"


def test_table_cells_of_computed_numbers_hold_the_formatted_text_and_money_keeps_the_raw_number():
    rows = {r["id"]: r for r in make("table").find("dv-table").props["rows"]}
    assert rows[1]["v"]["price"] == 1234.5  # sorted, edited and copied as a number
    assert rows[1]["v"]["pay"] == "125.50"
    assert rows[1]["v"]["mean"] == "62.75"
    assert rows[1]["v"]["total"] == "R$ 2.469,00"
    assert rows[1]["v"]["share"] == "66,7%"
    assert rows[2]["v"]["total"] == "R$ 0,00"
    assert rows[1]["v"]["double"] == "4"


def test_gallery_shows_the_same_text():
    spec = ViewSpec("gallery", fields=("price", "pay", "total"))
    t = Tester(App(State(), lambda s: DataView(ROWS, FIELDS, views=(spec,), view="gallery", key="dv")))
    first = dict(map(tuple, t.find("dv-gallery").props["items"][0]["fields"]))
    assert first == {"Price": "R$ 1.234,50", "Pay": "125.50", "Total": "R$ 2.469,00"}


def test_list_shows_the_same_text():
    spec = ViewSpec("list", fields=("price", "total"))
    t = Tester(App(State(), lambda s: DataView(ROWS, FIELDS, views=(spec,), view="list", key="dv")))
    text = " ".join(str(n.props.get("text", "")) for n in iter_nodes(t.tree))
    assert "R$ 1.234,50" in text
    assert "R$ 2.469,00" in text


def test_sorting_and_filtering_still_see_the_raw_values():
    recs = records(ROWS, FIELDS)
    assert [r.values["price"] for r in recs] == [1234.5, 10]
    assert [r.values["total"] for r in recs] == [2469.0, 0]
    assert [r.values["pay"] for r in recs] == [125.5, None]


def test_a_rollup_over_a_money_field_of_the_view_is_money_by_itself():
    fields = (
        DataField("name"),
        DataField("rate", type="money"),
        DataField("sum", type="rollup", reverse=(ITEMS, "item"), field="rate", fn="sum"),
        DataField("count", type="rollup", reverse=(ITEMS, "item"), field="rate", fn="count"),
    )
    by_name = check_fields(fields)
    assert by_name["sum"].format == "money"
    assert by_name["count"].format is None
    assert by_name["sum"].show(1500) == "R$ 1.500,00"
    assert by_name["count"].show(2) == "2"


def test_money_and_formats_show_numbers_and_leave_text_alone():
    money = DataField("m", type="money")
    assert money.show(1234.5) == "R$ 1.234,50"
    assert money.show(None) == ""
    assert money.show("#ERR") == "#ERR"
    pct = DataField("p", type="formula", formula="1", format="percent")
    assert pct.show(12.5) == "12,5%"
    assert pct.show("#CYCLE") == "#CYCLE"
    assert DataField("n", type="formula", formula="1", format="number").show(1234) == "1.234"


def test_avg_shows_two_decimals_at_most():
    avg = DataField("a", type="rollup", relation="r", field="x", fn="avg")
    assert avg.show(10 / 3) == "3.33"
    assert avg.show(4.0) == "4"
    assert DataField("a", type="rollup", relation="r", field="x", fn="avg", format="number").show(10 / 3) == "3,33"


@pytest.mark.parametrize(
    "kwargs",
    [
        {"type": "number", "format": "money"},  # only rollups and formulas
        {"type": "formula", "formula": "1", "format": "date"},
        {"type": "rollup", "relation": "r", "fn": "count", "format": "bogus"},
    ],
)
def test_format_is_only_for_computed_fields_and_known_names(kwargs):
    with pytest.raises(ValueError, match="format"):
        DataField("x", **kwargs)
