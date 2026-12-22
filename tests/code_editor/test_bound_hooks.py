"""`CodeEditor` hooks given as a bound method (`doc.hover`) run on that very instance, like `item.toggle`."""

from __future__ import annotations

from typing import Any

from ardor import App, CodeEditor, CodePosition, State
from ardor.testing import Tester


class Doc(State):
    name: str = ""
    seen: tuple[str, ...] = ()

    def hover(self, pos: CodePosition) -> str:
        self.seen = (*self.seen, f"{self.name}:{pos.line}")
        return f"{self.name} line {pos.line}"


class Project(State):
    docs: tuple[Doc, ...] = (Doc(name="a"), Doc(name="b"))


def view(s: Project):
    for doc in s.docs:
        yield CodeEditor("x", key=f"ed-{doc.name}", on_hover=doc.hover)


def answers(t: Tester, key: str) -> list[Any]:
    return [p["data"] for patch in t.patches for p in patch if p.get("name") == "answer" and p.get("id") == key]


def test_a_hook_that_is_a_bound_method_runs_on_its_own_list_item():
    t = Tester(App(Project(), view))
    t.send("ed-b", "hover", {"id": 1, "line": 3, "column": 1})
    assert [doc.seen for doc in t.state.docs] == [(), ("b:3",)]
    t.send("ed-a", "hover", {"id": 2, "line": 5, "column": 1})
    assert [doc.seen for doc in t.state.docs] == [("a:5",), ("b:3",)]
    t.close()
