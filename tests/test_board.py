"""Kanban and Tour: move validated against the current data, step index, close and state keys."""

import pytest

from ardor import App, Kanban, KanbanCard, KanbanColumn, KanbanMove, State, Tour, TourStep
from ardor.testing import Tester

COLUMNS = (
    KanbanColumn("a", "A fazer", (KanbanCard("1", "Um"), KanbanCard("2", "Dois", badge="Alta", tone="info"))),
    KanbanColumn("b", "Done", (KanbanCard("3", "Three"),)),
    KanbanColumn("c", "Vazia"),
)
STEPS = (TourStep("x", "Primeiro", "Texto"), TourStep("y", "Segundo", side="top"), TourStep("z", "Terceiro"))


def ids(columns) -> dict[str, list[str]]:
    return {c.id: [k.id for k in c.cards] for c in columns}


class Board(State):
    columns: tuple[KanbanColumn, ...] = COLUMNS
    moved: int = 0
    step: int | None = None
    closed: int = 0
    seen: int | None = None

    def move(self, move: KanbanMove) -> None:
        self.columns = move.apply(self.columns)
        self.moved += 1

    def go(self, index: int) -> None:
        self.seen = index

    def close(self) -> None:
        self.closed += 1


def board_view(s: Board):
    yield Kanban(s.columns, on_move=Board.move, key="kb")
    yield Tour(STEPS, step=Board.step, key="tour")


def make_tester() -> Tester:
    return Tester(App(Board(), board_view))


def test_card_moves_inside_a_column_and_across_columns():
    t = make_tester()
    t.send("kb", "move", ["1", "a", 1])
    assert ids(t.state.columns) == {"a": ["2", "1"], "b": ["3"], "c": []}
    t.send("kb", "move", ["2", "c", 0])
    t.send("kb", "move", ["3", "a", 0])
    assert ids(t.state.columns) == {"a": ["3", "1"], "b": [], "c": ["2"]}
    assert t.find("kb").props["columns"][0]["cards"][0] == {"id": "3", "title": "Three", "tone": "secondary"}


@pytest.mark.parametrize(
    "bad",
    [
        ["9", "a", 0],  # card that does not exist
        ["1", "z", 0],  # column that does not exist
        ["1", "a", 2],  # only 0 and 1 fit without the card itself
        ["1", "b", 2],  # column b has 1 card: 0 and 1
        ["1", "a", -1],
        ["1", "a", True],
        ["1", "a", "0"],
        [["1"], "a", 0],
        ["1", "a"],
        "1",
        None,
    ],
)
def test_invalid_move_is_refused(bad):
    t = make_tester()
    t.send("kb", "move", bad)
    assert t.state.moved == 0
    assert ids(t.state.columns) == ids(COLUMNS)


def test_handler_gets_card_column_and_index():
    got = []

    class Spy(State):
        def move(self, move: KanbanMove) -> None:
            got.append(tuple(move))

    t = Tester(App(Spy(), lambda s: Kanban(COLUMNS, on_move=Spy.move, key="kb")))
    t.send("kb", "move", ["3", "a", 1])
    assert got == [(COLUMNS[1].cards[0], "a", 1)]


def test_without_on_move_the_board_is_read_only():
    t = Tester(App(Board(), lambda s: Kanban(COLUMNS, key="kb")))
    assert "movable" not in t.find("kb").props
    with pytest.raises(LookupError):
        t.send("kb", "move", ["1", "a", 0])


def test_on_open_receives_the_card_and_refuses_unknown_ids():
    opened = []

    class S(State):
        def open(self, card: KanbanCard) -> None:
            opened.append(card)

    t = Tester(App(S(), lambda s: Kanban(COLUMNS, on_open=S.open, key="kb")))
    card = COLUMNS[0].cards[0]
    t.send("kb", "open", card.id)
    assert opened == [card]
    t.send("kb", "open", "nope")
    assert opened == [card]


def test_duplicate_ids_raise():
    with pytest.raises(ValueError, match="unique"):
        Kanban([KanbanColumn("a", "A", (KanbanCard("1", "x"),)), KanbanColumn("b", "B", (KanbanCard("1", "y"),))])
    with pytest.raises(ValueError, match="unique"):
        Kanban([KanbanColumn("a", "A"), KanbanColumn("a", "B")])


def test_tour_is_closed_until_the_state_opens_it():
    t = make_tester()
    assert "step" not in t.find("tour").props
    assert t.find("tour").props["steps"][1] == {"target": "y", "title": "Segundo", "text": "", "side": "top"}


def test_tour_step_and_close_write_the_field():
    t = make_tester()
    t.send("tour", "step", 0)
    assert t.state.step == 0
    t.send("tour", "step", 2)
    assert t.find("tour").props["step"] == 2
    t.send("tour", "close", 99)  # the page's data does not matter: closing writes None
    assert t.state.step is None


@pytest.mark.parametrize("bad", [3, -1, True, "1", None, 1.0])
def test_tour_refuses_a_step_outside_the_steps(bad):
    t = make_tester()
    t.send("tour", "step", 1)
    t.send("tour", "step", bad)
    assert t.state.step == 1


def test_tour_with_handlers_uses_them():
    def view(s: Board):
        yield Tour(STEPS, step=s.step, on_step=Board.go, on_close=Board.close, key="tour")

    t = Tester(App(Board(step=1), view))
    assert t.find("tour").props["step"] == 1
    t.send("tour", "step", 2)
    t.send("tour", "close", 7)
    assert (t.state.seen, t.state.closed, t.state.step) == (2, 1, 1)
    t.send("tour", "step", 5)
    assert t.state.seen == 2


def test_invalid_tour_arguments_raise():
    with pytest.raises(ValueError, match="side"):
        TourStep("x", "t", side="middle")
    with pytest.raises(ValueError, match="target"):
        TourStep("", "t")
    with pytest.raises(ValueError, match="step"):
        Tour(STEPS, step=3)


def test_filter_hides_cards_and_keeps_the_index_in_the_whole_column():
    got = []

    class Spy(State):
        def move(self, move: KanbanMove) -> None:
            got.append((move.card.id, move.column, move.index))

    def view(s):
        return Kanban(COLUMNS, on_move=Spy.move, filter=lambda card: card.id != "1", key="kb")

    t = Tester(App(Spy(), view))
    assert [c["id"] for c in t.find("kb").props["columns"][0]["cards"]] == ["2"]
    t.send("kb", "move", ["3", "a", 0])  # before the "2", the only one in view: after the hidden "1"
    t.send("kb", "move", ["3", "a", 1])
    t.send("kb", "move", ["1", "b", 0])  # a hidden card does not move
    t.send("kb", "move", ["3", "a", 2])  # there is only one in view
    assert got == [("3", "a", 1), ("3", "a", 2)]


@pytest.mark.parametrize("bad", [1])
def test_ids_must_be_text(bad):
    with pytest.raises(ValueError, match="text"):
        Kanban([KanbanColumn("a", "A", (KanbanCard(bad, "Um"),))])
