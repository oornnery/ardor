"""O exemplo projects: mover cartão, filtrar, criar tarefa, mudar a equipe, aprovar e anexar."""

import importlib.util
import sys
from pathlib import Path

from ardor import App
from ardor.testing import Tester

PATH = Path(__file__).resolve().parent.parent / "examples" / "projects.py"


def load():
    spec = importlib.util.spec_from_file_location("example_projects", PATH)
    assert spec
    assert spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


projects = load()


def open_app() -> Tester:
    return Tester(App(projects.Projects(), pages=projects.PAGES, layout=projects.shell))


def column_of(t: Tester, task_id: str) -> str:
    return next(x.column for x in t.state.tasks if x.id == task_id)


def test_move_card_changes_column_and_toasts():
    t = open_app()
    t.send("board", "move", ["t1", "doing", 0])
    assert column_of(t, "t1") == "doing"
    assert next(x.id for x in t.state.tasks if x.column == "doing") == "t1"  # topo da coluna
    assert t.toasts[-1] == "“Corrigir cálculo de frete com CEP rural” foi para Em andamento"
    t.close()


def test_move_while_filtered_keeps_hidden_cards():
    t = open_app()
    t.change("who", "Marina Costa")
    assert [c["id"] for col in t.find("board").props["columns"] for c in col["cards"]] == ["t6"]
    t.send("board", "move", ["t6", "todo", 0])
    assert column_of(t, "t6") == "todo"
    assert len(t.state.tasks) == len(projects.TASKS)
    t.close()


def test_new_task_validates_then_creates():
    t = open_app()
    t.click("new-task")
    assert t.state.drawer
    t.send("task-form", "submit")
    assert t.state.drawer  # vazio: continua aberto, com os dois erros
    assert t.find("task-title").props["error"] == "Dê um título à tarefa."
    assert t.find("task-due").props["error"] == "Escolha o prazo."
    t.type("task-title", "Ajustar o carrinho")
    t.change("task-due", "2026-12-24")
    t.send("task-form", "submit")
    assert not t.state.drawer
    task = t.state.tasks[-1]
    assert (task.title, task.column, task.due.isoformat()) == ("Ajustar o carrinho", "todo", "2026-12-24")
    assert t.toasts[-1] == "Tarefa criada"
    t.close()


def test_team_change_and_new_person():
    t = open_app()
    t.click("Equipe")
    assert t.page == "team"
    t.change("members-transfer", ["Marina Costa"])
    assert t.state.members == ("Marina Costa",)
    t.type("person-name", "Maria Souza")
    t.type("person-phone", "(11) 91234-5678")
    t.type("person-cpf", "111.222.333-44")
    t.send("person-form", "submit")
    assert t.state.people[-1].name == "Maria Souza"
    assert t.toasts[-1] == "Maria Souza foi cadastrada"
    t.close()


def test_review_verdict_and_files():
    t = open_app()
    t.click("Revisão")
    t.click("approve")
    assert t.state.verdict == "approved"
    t.change("diff-mode", "split")
    assert t.find("diff").props["mode"] == "split"
    t.click("Anexos")
    t.send("uploads", "files", [{"name": "plano.pdf", "size": 2048, "type": "application/pdf"}])
    assert [f["name"] for f in t.state.files][-1] == "plano.pdf"
    t.send("uploads", "remove", 0)
    assert [f["name"] for f in t.state.files] == ["plano.pdf"]
    t.close()


def test_tour_opens_closes_and_reopens():
    t = open_app()
    assert t.state.tour == 0
    t.send("tour", "close")
    assert t.state.tour is None
    t.click("tour-button")
    assert t.state.tour == 0
    t.close()
