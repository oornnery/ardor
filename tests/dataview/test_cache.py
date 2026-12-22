"""DataView keeps the records of its rows between renders, and never serves them for other rows."""

from typing import Any

import pytest

from ardor import DataField, DataQuery, DataView, State
from ardor.components.dataview import cache
from ardor.tree import build, iter_nodes

FIELDS = (DataField("title"), DataField("hours", type="number"), DataField("cost", type="formula", formula="hours * 2"))
ROWS = tuple({"id": i, "title": f"Task {i}", "hours": i} for i in range(1, 6))


class Probe(State):
    pass


@pytest.fixture
def reads(monkeypatch: pytest.MonkeyPatch) -> list[Any]:
    """The rows `records` was asked to build, one entry per call."""
    calls: list[Any] = []
    real = cache.records

    def counting(rows: Any, *args: Any, **kwargs: Any) -> Any:
        calls.append(rows)
        return real(rows, *args, **kwargs)

    cache._cache.clear()
    monkeypatch.setattr(cache, "records", counting)
    return calls


def render(rows: Any, query: DataQuery | None = None, fields: Any = FIELDS) -> DataView:
    box: list[DataView] = []

    def view(s: Probe) -> DataView:
        box.append(DataView(rows, fields, query=query or DataQuery(), on_query=lambda s, q: None))
        return box[0]

    build(view, Probe())
    return box[0]


def test_same_rows_are_not_rebuilt_by_a_new_filter_or_search(reads: list[Any]) -> None:
    render(ROWS)
    render(ROWS, DataQuery(search="task 3"))
    render(ROWS, DataQuery(sort="hours"))
    assert len(reads) == 1


def test_changed_rows_are_rebuilt(reads: list[Any]) -> None:
    render(ROWS)
    edited = (*ROWS[:2], {**ROWS[2], "hours": 40}, *ROWS[3:])
    view = render(edited)
    assert len(reads) == 2
    assert table_rows(view)[3]["cost"] == "80"


def test_search_reads_the_new_rows_after_a_change(reads: list[Any]) -> None:
    render(ROWS, DataQuery(search="renamed"))
    edited = (*ROWS[:2], {**ROWS[2], "title": "Renamed"}, *ROWS[3:])
    assert list(table_rows(render(edited, DataQuery(search="renamed")))) == [3]


def test_changed_fields_are_rebuilt(reads: list[Any]) -> None:
    render(ROWS)
    render(ROWS, fields=(*FIELDS[:2], DataField("cost", type="formula", formula="hours * 3")))
    assert len(reads) == 2


def test_equal_fields_made_again_hit_the_cache(reads: list[Any]) -> None:
    render(ROWS, fields=(DataField("title"), DataField("hours", type="number")))
    render(ROWS, fields=(DataField("title"), DataField("hours", type="number")))
    assert len(reads) == 1


def test_a_list_is_read_again_because_it_may_change_in_place(reads: list[Any]) -> None:
    rows = [dict(r) for r in ROWS]
    render(rows)
    rows[0]["title"] = "Changed"
    assert table_rows(render(rows))[1]["title"] == "Changed"
    assert len(reads) == 2


def test_cache_keeps_a_few_entries_only(reads: list[Any]) -> None:
    for n in range(cache.CACHE_SIZE + 3):
        render(tuple({"id": i, "title": f"T{n}", "hours": 1} for i in range(3)))
    assert len(cache._cache) == cache.CACHE_SIZE


def table_rows(view: DataView) -> dict[Any, dict[str, Any]]:
    grid = next(n for n in iter_nodes(view) if n.kind == "datagrid")
    return {r["id"]: r["v"] for r in grid.props["rows"]}
