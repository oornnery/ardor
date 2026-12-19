"""`--dev`: recarregar ao salvar, sem janela (projeto numa pasta temporária, sessão com transporte falso)."""

import os
import sys
import types
from itertools import count
from pathlib import Path

import pytest

from ardor import reload as ardor_reload
from ardor.testing import Tester

HELPER = 'LABEL = "antes"\n'
MAIN = """
from ardor import App, Button, State, Text
from helper_mod import LABEL

class Counter(State):
    n: int = 0
    def inc(self):
        self.n += 1

def view(s):
    yield Text(f"{LABEL} {s.n}", key="out")
    yield Button("mais", on_click=Counter.inc, key="inc")

if __name__ == "__main__":
    App(Counter(), view).run()
"""
clock = count(10)


def save(path: Path, text: str) -> None:
    """Grava e empurra o mtime para a frente (dois salvamentos no mesmo instante passariam batido)."""
    path.write_text(text, encoding="utf-8")
    stamp = (1_700_000_000 + next(clock) * 10) * 10**9
    os.utime(path, ns=(stamp, stamp))


@pytest.fixture
def project(tmp_path, monkeypatch):
    before = set(sys.modules)
    save(tmp_path / "helper_mod.py", HELPER)
    save(tmp_path / "app_main.py", MAIN)
    monkeypatch.syspath_prepend(str(tmp_path))
    main = types.ModuleType("__main__")
    main.__file__ = str(tmp_path / "app_main.py")
    monkeypatch.setitem(sys.modules, "__main__", main)
    app, _ = ardor_reload.import_app(tmp_path.resolve())
    app.dev = True
    tester = Tester(app)
    yield tmp_path, tester, ardor_reload.Reloader(tester.session, tmp_path.resolve())
    tester.close()
    for name in set(sys.modules) - before:
        sys.modules.pop(name, None)


def test_unchanged_files_do_not_reload(project):
    _, t, reloader = project
    assert reloader.check() is False
    assert t.find("out").props["text"] == "antes 0"


def test_saving_a_module_swaps_the_view_and_keeps_the_state(project):
    root, t, reloader = project
    t.click("inc")
    t.click("inc")
    save(root / "helper_mod.py", 'LABEL = "depois"\n')
    assert reloader.check() is True
    assert t.find("out").props["text"] == "depois 2"
    assert t.toasts == ["Recarregado"]
    t.click("inc")  # o handler novo (classe nova) roda no estado que veio do antigo
    assert t.find("out").props["text"] == "depois 3"


def test_saving_the_main_script_reloads_without_a_second_app(project):
    root, t, reloader = project
    t.click("inc")
    save(root / "app_main.py", MAIN.replace("self.n += 1", "self.n += 10"))
    reloader.check()
    t.click("inc")
    assert t.state.n == 11


def test_new_state_shape_restarts_from_the_initial_state_and_says_so(project):
    root, t, reloader = project
    t.click("inc")
    save(root / "app_main.py", MAIN.replace("n: int = 0", "n: int = 0\n    extra: int = 0"))
    reloader.check()
    assert t.state.n == 0
    assert t.toasts[-1] == "Recarregado; o estado recomeçou"
    assert "Counter" in t.patches[-1][1]["description"]


@pytest.mark.parametrize(
    ("broken", "error"),
    [("def view(s:\n", "SyntaxError"), ("import modulo_que_nao_existe\n", "ModuleNotFoundError")],
)
def test_broken_file_shows_the_error_and_keeps_the_old_version(project, broken, error):
    root, t, reloader = project
    t.click("inc")
    save(root / "helper_mod.py", broken)
    reloader.check()
    last = t.patches[-1][1]
    assert last["tone"] == "destructive"
    assert error in last["description"]
    assert t.find("out").props["text"] == "antes 1"
    t.click("inc")  # a app antiga continua viva
    assert t.find("out").props["text"] == "antes 2"
    assert reloader.check() is False  # o arquivo quebrado não é tentado de novo até salvar outra vez
    save(root / "helper_mod.py", 'LABEL = "consertado"\n')
    reloader.check()
    assert t.find("out").props["text"] == "consertado 2"


def test_view_that_fails_to_render_rolls_back(project):
    root, t, reloader = project
    save(root / "app_main.py", MAIN.replace('yield Text(f"{LABEL} {s.n}", key="out")', "raise ValueError('quebrou')"))
    reloader.check()
    assert "quebrou" in str(t.patches[-1][1])
    assert t.find("out").props["text"] == "antes 0"
    t.click("inc")
    assert t.find("out").props["text"] == "antes 1"
    assert "app_main" in str(sys.modules["__main__"].__file__)
    assert sys.modules["helper_mod"].LABEL == "antes"


def test_only_project_modules_are_watched(project):
    root, _, _ = project
    names = set(ardor_reload._project_files(root.resolve()))
    assert {"__main__", "helper_mod"} <= names
    assert not any(n.startswith(("ardor", "pytest", "_pytest")) for n in names)
