"""The examples mount and respond to clicks without a window (catches an example broken by a lib change)."""

import importlib
import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest

from ardor import App, State
from ardor.testing import Tester
from ardor.tree import iter_nodes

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
    """The example's root state class: the last State defined in it."""
    classes = [v for v in vars(module).values() if isinstance(v, type) and issubclass(v, State) and v is not State]
    return [c for c in classes if c.__module__ == module.__name__][-1]


SINGLE_FILES = sorted(p.stem for p in EXAMPLES.glob("*.py") if p.stem != "__init__")
PACKAGES = sorted(p.name for p in EXAMPLES.iterdir() if (p / "__main__.py").exists())


@pytest.mark.parametrize("name", SINGLE_FILES)
def test_example_mounts(name):
    module = load(name)
    t = Tester(App(state_class(module)(), module.view))
    assert t.texts()
    assert not t.toasts, t.toasts  # no error on mount
    t.close()


@pytest.mark.parametrize("name", PACKAGES)
def test_package_example_mounts(name):
    t = Tester(importlib.import_module(f"examples.{name}.app").build_app())
    assert t.texts()
    assert not t.toasts, t.toasts  # no error on mount
    t.close()


def test_todo_flow():
    todo = load("todo")
    t = Tester(App(todo.Todo(), todo.view))
    t.type("entry", "Bread")
    t.click("Add")
    assert t.state.tasks[-1].title == "Bread"
    t.send(t.find("Bread"), "change", True)  # the item's checkbox uses the item's own handler
    assert t.state.tasks[-1].done is True
    t.change("filter", "todo")  # only active: "Bread" and "Answer emails" (done) disappear
    assert [n.props["label"] for n in iter_nodes(t.tree) if n.kind == "checkbox"] == ["Buy coffee"]
    t.close()


def test_counter_flow():
    counter = load("counter")
    t = Tester(App(counter.Counter(), counter.view))
    t.session.submit(t.session.apply_handler, counter.Counter.inc)
    t.settle()
    assert t.find("value").props["text"] == "1"
    t.change("theme", "dark")  # the moon sends the new mode; the bound field follows
    assert t.state.dark is True
    assert t.session.theme == "dark"
    t.close()


def test_logs_reads_only_new_lines_and_rereads_after_truncate(tmp_path):
    logs = load("logs")
    path = tmp_path / "app.log"
    path.write_text("2026-01-01 10:00:00 INFO api: came up\nloose stack trace\n", encoding="utf-8")
    t = Tester(App(logs.LogView(path=str(path), follow=False), logs.view, on_start=logs.LogView.start))
    assert [(e.level, e.message) for e in t.state.entries] == [("INFO", "came up"), ("INFO", "loose stack trace")]

    with path.open("a", encoding="utf-8") as fh:
        fh.write("2026-01-01 10:00:01 ERROR db: went down\n")
    t.session.submit(t.session.apply_handler, logs.LogView.tail)
    t.settle()
    assert [e.n for e in t.state.entries] == [1, 2, 3]
    assert t.state.counts == {"INFO": 2, "ERROR": 1}

    path.write_text("2026-01-01 11:00:00 WARN api: ran\n", encoding="utf-8")  # smaller than what was read: reread
    t.session.submit(t.session.apply_handler, logs.LogView.tail)
    t.settle()
    assert [(e.n, e.level) for e in t.state.entries] == [(1, "WARN")]
    t.close()
