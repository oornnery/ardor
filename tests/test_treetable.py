"""TreeTable: só as linhas visíveis, abrir/fechar, seleção e validação do que vem da página."""

import pytest

from ardor import App, State, TableColumn, TreeRow, TreeTable
from ardor.testing import Tester

COLS = [TableColumn("name", "Nome"), TableColumn("size", "Tamanho", format="number")]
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
    with pytest.raises(ValueError, match="repetido"):
        TreeTable([TreeRow("a"), TreeRow("b", children=[TreeRow("a")])], COLS)


def test_no_selection_does_not_pick_a_row_called_none():
    assert TreeTable([TreeRow("None", ["x"])], COLS[:1]).props.get("selected") is None
