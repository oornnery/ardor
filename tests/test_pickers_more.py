"""Select e Combobox (grupos, desabilitada, criar, carregando), Calendar e DatePicker (intervalo, limites, 1º dia)."""

import pytest

from ardor import App, Calendar, Combobox, DatePicker, Select, State
from ardor.testing import Tester

FOODS = [
    ("Frutas", [("apple", "Maçã"), ("fig", "Figo", {"disabled": True})]),
    ("Legumes", [("beet", "Beterraba", "leaf", {"disabled": False})]),
    ("rice", "Arroz"),
]


class S(State):
    food: str | None = None
    topics: tuple[str, ...] = ()
    lang: str | None = None
    day: str = "2026-12-10"
    span: tuple[str, str] = ("", "")


def view(s: S):
    yield Select(S.food, FOODS, size="sm", max_height="9rem", key="select")
    yield Combobox(S.topics, [("a", "A"), ("b", "B", {"disabled": True})], multi=True, allow_create=True, key="multi")
    yield Combobox(S.lang, [("py", "Python")], loading=True, key="single")
    yield Calendar(S.day, min="2026-12-05", max="2026-12-20", first_day=1, key="cal")
    yield DatePicker(S.span, mode="range", min="2026-12-01", max="2026-12-31", key="range")


def fresh() -> Tester[S]:
    return Tester(App(S(), view))


def test_select_options_carry_group_and_disabled():
    props = fresh().find("select").props
    assert props["size"] == "sm"
    assert props["max_height"] == "9rem"
    by_value = {o["value"]: o for o in props["options"]}
    assert by_value["apple"]["group"] == "Frutas"
    assert by_value["fig"]["disabled"] is True
    assert "disabled" not in by_value["beet"]
    assert by_value["beet"]["icon"]
    assert "group" not in by_value["rice"]


def test_select_accepts_enabled_and_rejects_disabled():
    t = fresh()
    t.change("select", "apple")
    assert t.state.food == "apple"
    t.change("select", "fig")
    assert t.state.food == "apple"


def test_select_rejects_bad_size():
    with pytest.raises(ValueError, match="size"):
        Select(None, [], size="lg")


def test_combobox_create_adds_trimmed_text_and_dedupes():
    t = fresh()
    t.change("multi", ["a", "  novo ", "novo"])
    assert t.state.topics == ("a", "novo")
    assert t.find("multi").props["allow_create"] is True


@pytest.mark.parametrize("data", [["b"], [""], ["x" * 101], [5]])
def test_combobox_create_rejects_disabled_empty_long_and_non_text(data):
    t = fresh()
    t.change("multi", data)
    assert t.state.topics == ()


def test_combobox_without_create_rejects_unknown_text():
    t = fresh()
    t.change("single", "py")
    assert t.state.lang == "py"
    t.change("single", "novo")
    assert t.state.lang == "py"
    assert t.find("single").props["loading"] is True


def test_calendar_limits_and_first_day():
    t = fresh()
    assert t.find("cal").props["first_day"] == 1
    t.change("cal", "2026-12-20")
    assert t.state.day == "2026-12-20"
    for bad in ("2026-12-04", "2026-12-21", "20/12/2026"):
        t.change("cal", bad)
        assert t.state.day == "2026-12-20"


def test_range_value_is_a_pair_and_respects_limits():
    t = fresh()
    assert t.find("range").props["value"] == ["", ""]
    t.change("range", ["2026-12-10", "2026-12-14"])
    assert t.state.span == ("2026-12-10", "2026-12-14")
    assert t.find("range").props["value"] == ["2026-12-10", "2026-12-14"]
    for bad in (["2026-12-14", "2026-12-10"], ["2026-12-10", ""], ["2026-11-30", "2026-12-02"], "2026-12-10"):
        t.change("range", bad)
        assert t.state.span == ("2026-12-10", "2026-12-14")
    t.change("range", ["", ""])
    assert t.state.span == ("", "")


@pytest.mark.parametrize(
    "make",
    [
        lambda: Calendar(mode="week"),
        lambda: DatePicker(first_day=2),
        lambda: Calendar(min="26/12/2026"),
    ],
)
def test_invalid_arguments_raise(make):
    with pytest.raises(ValueError, match=r"mode|first_day|data"):
        make()
