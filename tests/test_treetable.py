"""TreeTable: only the visible rows, open/close, selection and validation of what comes from the page."""

import pytest

from ardor import App, State, TableColumn, TreeRow, TreeTable
from ardor.testing import Tester

COLS = [TableColumn("name", "Name"), TableColumn("size", "Size", format="number")]
ROWS = (
    TreeRow("src", {"name": "src", "size": 1500}, [TreeRow("app", {"name": "app.py", "size": 12})]),
    TreeRow("readme", {"name": "README", "size": 3}),
)


class S(State):
    open: tuple[str, ...] = ()
    picked: str | None = None


def view(s: S):
    yield TreeTable(ROWS, COLS, expanded=S.open, selected=S.picked, key="tt")


def fresh() -> Tester[S]:
    return Tester(App(S(), view))


def ids(t: Tester[S]) -> list[str]:
    return [r["id"] for r in t.find("tt").props["rows"]]


def test_only_visible_rows_and_cells_are_formatted():
    t = fresh()
    assert ids(t) == ["src", "readme"]
    assert t.find("tt").props["rows"][0]["cells"] == ["src", "1.500"]
    t.send("tt", "toggle", ["src", True])
    assert t.state.open == ("src",)
    assert ids(t) == ["src", "app", "readme"]
    assert t.find("tt").props["rows"][1]["level"] == 2
    assert t.find("tt").props["rows"][1]["parent"] == "src"
    t.send("tt", "toggle", ["src", False])
    assert ids(t) == ["src", "readme"]


def test_select_writes_state():
    t = fresh()
    t.send("tt", "pick", "readme")
    assert t.state.picked == "readme"
    assert t.find("tt").props["selected"] == "readme"


@pytest.mark.parametrize("data", [["nada", True], ["src", "sim"], ["src"], "src", None])
def test_rejects_bad_toggle(data):
    t = fresh()
    t.send("tt", "toggle", data)
    assert t.state.open == ()


@pytest.mark.parametrize("data", ["nada", 3, None])
def test_rejects_unknown_pick(data):
    t = fresh()
    t.send("tt", "pick", data)
    assert t.state.picked is None


def test_duplicate_ids_raise():
    with pytest.raises(ValueError, match="duplicate"):
        TreeTable([TreeRow("a"), TreeRow("b", children=[TreeRow("a")])], COLS)


def test_no_selection_does_not_pick_a_row_called_none():
    assert TreeTable([TreeRow("None", ["x"])], COLS[:1]).props.get("selected") is None


def test_unbound_expanded_sends_every_row_and_opens_locally():
    tt = TreeTable(ROWS, COLS, expanded=("src",))
    assert tt.props["local"] is True
    assert [(r["id"], r["level"], r["parent"], r["open"]) for r in tt.props["rows"]] == [
        ("src", 1, None, True),
        ("app", 2, "src", False),
        ("readme", 1, None, False),
    ]
    assert [r["id"] for r in TreeTable(ROWS, COLS).props["rows"]] == ["src", "app", "readme"]


def test_bound_or_on_expand_keeps_only_visible_rows():
    assert fresh().find("tt").props["local"] is False
    assert TreeTable(ROWS, COLS, on_expand=lambda s, i, o: None).props["local"] is False
