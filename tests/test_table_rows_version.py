"""A `Table` keeps its rows version while equal rows come back, so a click does not refetch every row."""

from ardor import App, Button, State, Table, TableColumn, Text
from ardor.testing import Tester
from ardor.tree import iter_nodes

NAMES = ("ana", "bia", "caio")


class Picks(State):
    names: tuple[str, ...] = NAMES
    clicks: int = 0

    def bump(self) -> None:
        self.clicks += 1

    def rename(self) -> None:
        self.names = ("zoe", *self.names[1:])


def view(s: Picks):
    yield Button("Bump", on_click=Picks.bump)
    yield Button("Rename", on_click=Picks.rename)
    yield Text(str(s.clicks))
    yield Table([{"name": n} for n in s.names][:2], [TableColumn("name", "Name")])  # a new, equal list every build


def version(t: Tester) -> int:
    return next(n.props["version"] for n in iter_nodes(t.tree) if n.kind == "table")


def test_equal_rows_rebuilt_as_a_new_list_keep_the_version():
    t = Tester(App(Picks(), view))
    before = version(t)
    t.click("Bump")
    assert version(t) == before
    assert not [p for p in t.patches if p[2:3] == ["version"]]
    t.close()


def test_changed_rows_get_a_new_version():
    t = Tester(App(Picks(), view))
    before = version(t)
    t.click("Rename")
    assert version(t) != before
    t.close()
