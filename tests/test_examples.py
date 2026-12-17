"""Os exemplos montam e respondem a cliques sem janela (pega exemplo quebrado por mudança na lib)."""

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest

from leve import App, State
from leve.testing import Tester

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def load(name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(f"example_{name}", EXAMPLES / f"{name}.py")
    assert spec
    assert spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def state_class(module: ModuleType) -> type[State]:
    """A classe de estado raiz do exemplo: a última State definida nele."""
    classes = [v for v in vars(module).values() if isinstance(v, type) and issubclass(v, State) and v is not State]
    return [c for c in classes if c.__module__ == module.__name__][-1]


@pytest.mark.parametrize("name", sorted(p.stem for p in EXAMPLES.glob("*.py")))
def test_example_mounts(name):
    module = load(name)
    t = Tester(App(state_class(module)(), module.view))
    assert t.texts()
    assert not t.toasts, t.toasts  # nenhum erro na montagem
    t.close()


def test_todo_flow():
    todo = load("todo")
    t = Tester(App(todo.Todo(), todo.view))
    t.type("entry", "Pão")
    t.click("Adicionar")
    assert t.state.tasks[-1].title == "Pão"
    t.close()


def test_counter_flow():
    counter = load("counter")
    t = Tester(App(counter.Counter(), counter.view))
    t.session.submit(t.session.apply_handler, counter.Counter.inc)
    t.settle()
    assert t.find("value").props["text"] == "1"
    t.close()
