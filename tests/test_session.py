"""The whole app without a window: events, diff, effects, async and errors."""

import asyncio
import time

from ardor import App, Button, Column, Field, Input, Row, State, Switch, Text, background, confirm, prompt, toast
from ardor.testing import Tester


class Item(State):
    title: str = ""
    done: bool = False

    def toggle(self) -> None:
        self.done = not self.done


class Prefs(State):
    compact: bool = False

    def flip(self) -> None:
        self.compact = not self.compact


class Todo(State):
    items: tuple[Item, ...] = ()
    entry: Field = Field()
    dark: bool = False
    progress: tuple[int, ...] = ()
    result: str = ""
    loading: bool = False
    prefs: Prefs = Prefs()

    def add(self) -> None:
        text = self.entry.value.strip()
        if text:
            self.items += (Item(text),)
            self.entry = Field()

    def remove(self, item: Item) -> None:
        self.items = tuple(i for i in self.items if i is not item)

    def ask_clear(self) -> None:
        confirm("Apagar tudo?", Todo.clear, destructive=True)

    def clear(self) -> None:
        self.items = ()
        toast("Apagado")

    def rename(self) -> None:
        prompt("New name", Todo.set_result)

    def set_result(self, text: str) -> None:
        self.result = text

    def crash(self) -> None:
        self.dark = True
        raise RuntimeError("boom")

    def work(self) -> None:
        background(_count, 3, on_progress=Todo.on_progress, on_done=Todo.set_result)

    def on_progress(self, n: int) -> None:
        self.progress += (n,)

    async def fetch(self) -> None:
        self.loading = True
        await asyncio.sleep(0.01)
        self.loading = False
        self.result = "ok"


def _count(n: int):
    yield from range(n)
    return "fim"


def view(s: Todo):
    with Column():
        yield Input(s.entry, key="entry", on_submit=Todo.add)
        yield Button("Adicionar", on_click=Todo.add)
        yield Switch(Todo.dark, "Escuro", key="dark")
        for item in s.items:
            with Row(key=item.title):
                yield Switch(item.done, on_change=item.toggle, key=f"done-{item.title}")
                yield Text(item.title)
                yield Button("x", on_click=Todo.remove, value=item, key=f"rm-{item.title}")
        yield Text(f"{len(s.items)} itens", key="count")
        yield Button("Compacto", on_click=Prefs.flip)


def make() -> Tester:
    return Tester(App(Todo(), view))


def test_mount_renders_the_view():
    t = make()
    assert "0 itens" in t.texts()


def test_field_binding_and_submit():
    t = make()
    t.type("entry", "leite")
    t.send("entry", "submit", "leite")
    assert [i.title for i in t.state.items] == ["leite"]
    assert t.state.entry.value == ""


def test_class_field_binding_writes_the_value_sent():
    t = make()
    t.change("dark", True)
    assert t.state.dark is True


def test_value_is_passed_to_item_actions_and_diff_is_small():
    t = make()
    for name in ("a", "b", "c"):
        t.type("entry", name)
        t.click("Adicionar")
    before = len(t.patches)
    t.click("rm-b")
    assert [i.title for i in t.state.items] == ["a", "c"]
    ops = {p[0] for p in t.patches[before:]}
    assert ops <= {"remove", "set", "$on"}  # removing a row does not rebuild the list


def test_bound_item_handler_changes_only_that_item():
    t = make()
    for name in ("a", "b"):
        t.type("entry", name)
        t.click("Adicionar")
    t.change("done-b", True)
    assert [i.done for i in t.state.items] == [False, True]


def test_class_handler_of_a_unique_sub_state():
    t = make()
    t.click("Compacto")
    assert t.state.prefs.compact is True


def test_confirm_runs_handler_only_on_yes():
    t = make()
    t.type("entry", "a")
    t.click("Adicionar")
    t.session.submit(t.session.apply_handler, Todo.ask_clear)
    t.settle()
    t.answer("no")
    assert len(t.state.items) == 1
    t.session.submit(t.session.apply_handler, Todo.ask_clear)
    t.settle()
    t.answer("yes")
    assert t.state.items == ()
    assert t.toasts == ["Apagado"]


def test_prompt_passes_the_text():
    t = make()
    t.session.submit(t.session.apply_handler, Todo.rename)
    t.settle()
    t.answer("yes", "novo")
    assert t.state.result == "novo"


def test_error_discards_the_draft_and_shows_a_toast():
    t = make()
    t.session.submit(t.session.apply_handler, Todo.crash)
    t.settle()
    assert t.state.dark is False
    assert len(t.toasts) == 1


def test_background_generator_reports_progress_then_result():
    t = make()
    t.session.submit(t.session.apply_handler, Todo.work)
    t.settle()
    assert t.state.progress == (0, 1, 2)
    assert t.state.result == "fim"


def test_async_handler_commits_at_each_await():
    t = make()
    t.session.submit(t.session.apply_handler, Todo.fetch)
    deadline = time.monotonic() + 2
    while not t.state.loading and t.state.result != "ok" and time.monotonic() < deadline:
        time.sleep(0.001)
    t.settle()
    assert t.state.loading is False
    assert t.state.result == "ok"


def test_repeated_keys_are_reported_and_the_screen_stays():
    def bad_view(s: Todo):
        yield Text("a", key="x")
        if s.dark:
            yield Text("b", key="x")
        yield Switch(Todo.dark, key="dark")

    t = Tester(App(Todo(), bad_view))
    t.change("dark", True)
    assert len(t.toasts) == 1
    assert t.texts() == ["a"]
