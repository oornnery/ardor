"""Input and data controls: state binding, validation and the virtual table."""

from dataclasses import dataclass

from ardor import App, Button, Column, Field, Input, State, Text
from ardor.components.data import List, Log, Pagination, Table, TableColumn
from ardor.components.form import (
    Checkbox,
    Form,
    Number,
    RadioGroup,
    Slider,
    TextArea,
    Toggle,
    ToggleGroup,
)
from ardor.components.pickers import (
    ColorPicker,
    Combobox,
    DatePicker,
    InputOTP,
    Rating,
    Select,
    Tags,
)
from ardor.components.tree.tree import Tree, TreeItem
from ardor.testing import Tester

COLS = [
    TableColumn("name", "Name", sortable=True),
    TableColumn("score", "Nota", width=80, align="right", sortable=True),
]
TUPLE_ROWS = (("a", 1), ("b", 2))
TREE = (
    TreeItem("db", "Banco", [TreeItem("tables", "Tabelas", [TreeItem("users", "users")])]),
    TreeItem("logs", "Logs"),
)


@dataclass(frozen=True)
class Row:
    name: str
    score: int


OBJECT_ROWS = (Row("p", 1), Row("q", 2))


class Settings(State):
    name: Field = Field()
    notes: Field = Field("")
    volume: int = 30
    span: tuple[int, int] = (10, 80)
    count: int = 1
    ratio: float = 1.5
    agree: bool = False
    choice: str = "a"
    option: str | None = None
    single_pick: str | None = None
    picks: tuple[str, ...] = ()
    tags: tuple[str, ...] = ()
    when: str = ""
    color: str = "#112233"
    otp: str = ""
    code: str = ""
    rating: int = 0
    pressed: bool = False
    group: str = "a"
    group_multi: tuple[str, ...] = ()
    page: int = 1
    rows: tuple[dict[str, object], ...] = (
        {"name": "beta", "score": 2},
        {"name": "alpha", "score": 1},
        {"name": "gamma", "score": 3},
    )
    sort: tuple[str, bool] | None = None
    order: tuple[str, bool] | None = None
    picked: str | None = None
    item: str | None = None
    submitted: int = 0
    expanded: tuple[str, ...] = ()
    tree_sel: str | None = None

    def add_row(self) -> None:
        self.rows = (*self.rows, {"name": "delta", "score": 4})

    def sort_clicked(self, col: str, desc: bool) -> None:
        self.order = (col, desc)
        self.rows = tuple(sorted(self.rows, key=lambda row: str(row[col]), reverse=desc))

    def pick_row(self, row: object) -> None:
        if isinstance(row, dict):
            self.picked = str(row["name"])

    def pick_item(self, item: object) -> None:
        if item is not None:
            self.item = str(item)

    def submit(self) -> None:
        self.submitted += 1

    def otp_complete(self, code: str) -> None:
        self.code = code


def view(s: Settings):
    with Column(gap=2):
        yield Input(s.name, key="name")
        yield TextArea(s.notes, key="notes", rows=4)
        yield Number(Settings.count, min=0, max=10, step=1, key="count")
        yield Number(Settings.ratio, min=0, max=10, step=0.5, key="ratio")
        yield Checkbox(Settings.agree, "Aceito", key="agree")
        yield RadioGroup(Settings.choice, options=[("a", "A"), ("b", "B")], key="choice")
        yield Slider(Settings.volume, min=0, max=100, step=1, key="volume")
        yield Slider(Settings.span, min=0, max=100, step=1, key="span")
        yield Select(Settings.option, options=[("x", "X"), ("y", "Y")], placeholder="Escolha", key="select")
        yield Combobox(Settings.single_pick, options=[("x", "X"), ("y", "Y")], key="combo")
        yield Combobox(Settings.picks, options=[("x", "X"), ("y", "Y"), ("z", "Z")], multi=True, key="combo_multi")
        yield Toggle(Settings.pressed, "Negrito", key="toggle")
        yield ToggleGroup(Settings.group, options=[("a", "A"), ("b", "B")], key="tgroup")
        yield ToggleGroup(Settings.group_multi, options=[("a", "A"), ("b", "B")], multi=True, key="tgroup_multi")
        yield Tags(Settings.tags, key="tags")
        yield DatePicker(Settings.when, key="date")
        yield ColorPicker(Settings.color, key="color")
        yield InputOTP(Settings.otp, length=6, on_complete=Settings.otp_complete, key="otp")
        yield Rating(Settings.rating, max=5, key="rating")
        with Form(on_submit=Settings.submit, key="form"):
            yield Button("Send", submit=True, key="send")
        with Form(on_submit=Settings.submit, key="form2"):
            pass
        yield Pagination(Settings.page, pages=10, key="pages")
        yield Button("Linha", on_click=Settings.add_row, key="add")
        yield Table(s.rows, columns=COLS, sort=Settings.sort, on_pick=Settings.pick_row, key="table")
        yield Table(TUPLE_ROWS, columns=COLS, on_sort=Settings.sort_clicked, key="tuple_table")
        yield Table(OBJECT_ROWS, columns=COLS, key="object_table")
        yield List(["one", "two", "three"], on_pick=Settings.pick_item, selected=1, key="list")
        yield List([], render=lambda item: Text(f"@{item}"), empty="vazio", key="list_render")
        yield Log(["line 1", "line 2"], key="log")
        yield Tree(TREE, expanded=Settings.expanded, selected=Settings.tree_sel, key="tree")


def make() -> Tester:
    return Tester(App(Settings(), view))


def test_slider_binding_and_validation():
    t = make()
    t.send("volume", "input", 60)
    assert t.state.volume == 60
    t.send("span", "input", [20, 70])
    assert t.state.span == (20, 70)
    t.send("span", "input", [90, 10])
    assert t.state.span == (10, 90)
    t.send("volume", "input", "sessenta")
    assert t.state.volume == 60
    t.send("volume", "input", 500)
    assert t.state.volume == 100


def test_select_and_combobox_binding_and_validation():
    t = make()
    t.change("select", "y")
    assert t.state.option == "y"
    t.change("select", "nope")
    assert t.state.option == "y"
    t.change("combo", "x")
    assert t.state.single_pick == "x"
    t.change("combo_multi", ["x", "z", "x"])
    assert t.state.picks == ("x", "z")
    t.change("combo_multi", ["x", "bad"])
    assert t.state.picks == ("x", "z")


def test_checkbox_number_tags_binding_and_validation():
    t = make()
    t.change("agree", True)
    assert t.state.agree is True
    t.change("agree", "sim")
    assert t.state.agree is True
    t.change("count", 7)
    assert t.state.count == 7
    assert isinstance(t.state.count, int)
    t.change("count", 99)
    assert t.state.count == 10
    t.change("ratio", 2.5)
    assert t.state.ratio == 2.5
    assert isinstance(t.state.ratio, float)
    t.change("ratio", "x")
    assert t.state.ratio == 2.5
    t.change("tags", [" azul ", "verde", "azul"])
    assert t.state.tags == ("azul", "verde")
    t.change("tags", "azul")
    assert t.state.tags == ("azul", "verde")


def test_textarea_is_field_bound():
    t = make()
    t.type("notes", "line 1\nline 2")
    assert t.state.notes.value == "line 1\nline 2"


def test_other_value_controls_and_events():
    t = make()
    t.change("choice", "b")
    assert t.state.choice == "b"
    t.change("choice", "zzz")
    assert t.state.choice == "b"
    t.change("toggle", True)
    assert t.state.pressed is True
    t.change("tgroup", "b")
    assert t.state.group == "b"
    t.change("tgroup_multi", ["a", "b"])
    assert t.state.group_multi == ("a", "b")
    t.change("date", "2026-12-16")
    assert t.state.when == "2026-12-16"
    t.change("date", "16/12/2026")
    assert t.state.when == "2026-12-16"
    t.change("color", "#AABBCC")
    assert t.state.color == "#aabbcc"
    t.change("color", "red")
    assert t.state.color == "#aabbcc"
    t.change("otp", "123456")
    assert t.state.otp == "123456"
    t.change("otp", "12a")
    assert t.state.otp == "123456"
    t.send("otp", "complete", "654321")
    assert t.state.code == "654321"
    t.change("rating", 4)
    assert t.state.rating == 4
    t.change("rating", 9)
    assert t.state.rating == 4


def test_pagination_form_and_log():
    t = make()
    t.change("pages", 5)
    assert t.state.page == 5
    t.change("pages", 99)
    assert t.state.page == 10
    t.change("pages", "duas")
    assert t.state.page == 10
    t.send("form", "submit")
    t.send("form2", "submit")
    assert t.state.submitted == 2
    assert t.find("log").props["lines"] == ["line 1", "line 2"]
    assert t.find("pages").props["page"] == 10


def _table(t: Tester, key: str) -> Table:
    node = t.find(key)
    assert isinstance(node, Table)
    return node


def test_table_slice_rows_for_dicts_tuples_and_objects():
    t = make()
    table = _table(t, "table")
    assert table.slice_rows(1, 3) == {
        "rows": [{"name": "alpha", "score": "1"}, {"name": "gamma", "score": "3"}],
        "count": 3,
    }
    assert table.slice_rows(-5, 99)["count"] == 3
    assert _table(t, "tuple_table").slice_rows(0, 2)["rows"] == [
        {"name": "a", "score": "1"},
        {"name": "b", "score": "2"},
    ]
    assert _table(t, "object_table").slice_rows(1, 2)["rows"] == [{"name": "q", "score": "2"}]


def test_table_pick_gives_the_row_and_rejects_bad_index():
    t = make()
    t.send("table", "pick", 1)
    assert t.state.picked == "alpha"
    t.send("table", "pick", 99)
    assert t.state.picked == "alpha"


def test_table_sort_bound_and_handler():
    t = make()
    t.send("table", "sort", ["name", True])
    assert t.state.sort == ("name", True)
    t.send("table", "sort", ["nao_existe", False])
    assert t.state.sort == ("name", True)
    t.send("tuple_table", "sort", ["score", False])
    assert t.state.order == ("score", False)
    assert [row["name"] for row in t.state.rows] == ["alpha", "beta", "gamma"]


def test_table_version_changes_only_when_rows_change():
    t = make()
    before = t.find("table")
    assert "rows" not in before.props
    assert before.props["count"] == 3
    version = before.props["version"]
    t.send("volume", "input", 55)
    assert t.find("table").props["version"] == version
    t.click("add")
    after = t.find("table")
    assert after.props["count"] == 4
    assert after.props["version"] != version


def test_list_pick_tree_and_props():
    t = make()
    t.send("list", "pick", 1)
    assert t.state.item == "two"
    t.send("list", "pick", 9)
    assert t.state.item == "two"
    assert "vazio" in t.texts()
    tree = t.find("tree")
    assert tree.props.get("selected") is None
    t.send("tree", "pick", "tables")
    assert t.state.tree_sel == "tables"
    t.send("tree", "pick", "nao_existe")
    assert t.state.tree_sel == "tables"
    t.send("tree", "toggle", ["db", True])
    assert t.state.expanded == ("db",)
    t.send("tree", "toggle", ["db", False])
    assert t.state.expanded == ()
