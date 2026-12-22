"""`toast(action=)`: a button on the toast that runs a handler."""

from typing import Any

from ardor import App, Button, State, Text, toast
from ardor.testing import Tester


class Notes(State):
    deleted: bool = False
    restored: int = 0

    def delete(self) -> None:
        self.deleted = True
        toast("Deleted", action=("Undo", Notes.restore))

    def restore(self) -> None:
        self.deleted = False
        self.restored += 1

    def bad(self) -> None:
        label: Any = "Undo"
        toast("Deleted", action=label)


def view(s: Notes):
    yield Text(f"deleted={s.deleted}", key="status")
    yield Button("Delete", on_click=Notes.delete)
    yield Button("Bad", on_click=Notes.bad)


def test_the_toast_action_runs_the_handler_once():
    t = Tester(App(Notes(), view))
    t.click("Delete")
    assert t.find("status").props["text"] == "deleted=True"
    t.click_toast_action()
    assert (t.state.deleted, t.state.restored) == (False, 1)
    t.click_toast_action()  # the answer is taken once
    assert t.state.restored == 1


def test_the_toast_tells_the_page_the_label_of_its_action():
    t = Tester(App(Notes(), view))
    t.click("Delete")
    toast_props = next(p[1] for p in t.patches if p[0] == "toast")
    assert toast_props["action"] == "Undo"


def test_an_action_that_is_not_a_label_and_handler_pair_is_refused(caplog):
    t = Tester(App(Notes(), view))
    t.click("Bad")
    assert "action is a" in caplog.text
    assert "Deleted" not in t.toasts
