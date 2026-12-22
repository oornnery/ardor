"""TreeTable: rows that load their children on demand, with a loading row."""

from ardor import App, State, TableColumn, TreeRow, TreeTable
from ardor.testing import Tester

COLUMNS = (TableColumn("name", "Name"),)


class Files(State):
    opened: tuple[str, ...] = ()
    loading: bool = False
    loaded: bool = False

    def expand(self, node: str, open_: bool) -> None:
        self.opened = (node,) if open_ else ()
        self.loading = open_ and not self.loaded


def view(s: Files):
    kids = (TreeRow("a.py", {"name": "a.py"}),) if s.loaded else ()
    folder = TreeRow("src", {"name": "src"}, kids, has_children=True, loading=s.loading)
    yield TreeTable([folder], COLUMNS, expanded=Files.opened, on_expand=Files.expand, key="tt")


def rows(t: Tester) -> list[dict]:
    return t.find("tt").props["rows"]


def test_a_lazy_row_without_children_still_has_the_arrow_and_opens():
    t = Tester(App(Files(), view))
    assert rows(t)[0]["kids"] is True
    assert "loading" not in rows(t)[0]
    t.send("tt", "toggle", ["src", True])
    assert t.state.opened == ("src",)
    assert rows(t)[0]["open"] is True


def test_the_loading_flag_reaches_the_page_and_the_children_follow():
    t = Tester(App(Files(), view))
    t.send("tt", "toggle", ["src", True])
    assert rows(t)[0]["loading"] is True
    t = Tester(App(Files(opened=("src",), loaded=True), view))
    assert [r["id"] for r in rows(t)] == ["src", "a.py"]
    assert rows(t)[1]["level"] == 2


def test_a_plain_row_without_children_has_no_arrow():
    t = Tester(App(Files(), lambda s: TreeTable([TreeRow("x", {"name": "x"})], COLUMNS, key="tt")))
    assert rows(t)[0]["kids"] is False
