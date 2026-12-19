"""FileDrop: o que chega a `on_pick` quando soltam arquivos (o transporte nativo entrega os caminhos reais)."""

import pytest

from ardor import App, FileDrop, State
from ardor.testing import Tester


class S(State):
    got: tuple[str, ...] = ()

    def picked(self, paths):
        self.got = tuple(paths)


def make(**kwargs):
    def view(s):
        yield FileDrop(on_pick=S.picked, key="drop", **kwargs)

    return Tester(App(S(), view))


@pytest.fixture
def files(tmp_path):
    names = {"a.png": "x", "b.png": "x", "c.txt": "x"}
    for name, text in names.items():
        (tmp_path / name).write_text(text)
    (tmp_path / "pasta").mkdir()
    return {name: str(tmp_path / name) for name in [*names, "pasta"]}


def test_dropped_files_reach_on_pick_in_order(files):
    t = make(multiple=True)
    t.drop("drop", [files["a.png"], files["c.txt"]])
    assert t.state.got == (files["a.png"], files["c.txt"])


def test_types_filter_the_dropped_files(files):
    t = make(types=("Imagens (*.png;*.jpg)",), multiple=True)
    t.drop("drop", [files["c.txt"], files["b.png"]])
    assert t.state.got == (files["b.png"],)


def test_nothing_accepted_toasts_and_skips_on_pick(files):
    t = make(types=("Imagens (*.png)",))
    t.drop("drop", [files["c.txt"]])
    assert t.state.got == ()
    assert t.toasts == ["Nenhum arquivo aceito"]


def test_several_files_without_multiple_are_refused(files):
    t = make()
    t.drop("drop", [files["a.png"], files["b.png"]])
    assert t.state.got == ()
    assert t.toasts == ["Solte um arquivo só"]


@pytest.mark.parametrize("bad", ["relativo.png", "/nao/existe.png", "", 42, None])
def test_names_that_are_not_real_absolute_files_are_dropped(files, bad):
    t = make(multiple=True)
    t.drop("drop", [bad, files["pasta"]])
    assert t.state.got == ()


def test_page_cannot_send_drop_through_the_event_bridge(files):
    t = make()
    node = t.find("drop")
    t.session.event(node.id, "drop", [files["a.png"]])
    t.settle()
    assert t.state.got == ()
