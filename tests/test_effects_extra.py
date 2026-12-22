import threading

from ardor import App, Button, Column, State, Text, background
from ardor.effects.effects import cancel, choose
from ardor.testing import Tester


class Lab(State):
    picked: str = ""
    done: str = ""
    closed: bool = False
    key: object = None

    def ask(self) -> None:
        choose("Qual?", ["a", "b"], Lab.pick, title="Escolha")

    def pick(self, option: str) -> None:
        self.picked = option

    def start(self) -> None:
        self.key = background(WAIT.wait, on_done=Lab.finish, key="job")

    def stop_job(self) -> None:
        cancel("job")

    def finish(self, _: object) -> None:
        self.done = "ok"

    def bye(self) -> None:
        self.closed = True


WAIT = threading.Event()


def view(s: Lab) -> Column:
    return Column(
        Text(s.picked), Button("Perguntar", on_click=Lab.ask), Button("Rodar", on_click=Lab.start),
        Button("Parar", on_click=Lab.stop_job),
    )  # fmt: skip


def test_choose_returns_the_picked_option():
    t = Tester(App(Lab(), view))
    t.click("Perguntar")
    assert t.dialogs[-1]["options"] == ["a", "b"]
    t.answer("yes", "b")
    assert t.state.picked == "b"
    t.close()


def test_choose_cancel_runs_nothing():
    t = Tester(App(Lab(), view))
    t.click("Perguntar")
    t.answer("no")
    assert t.state.picked == ""
    t.close()


def test_cancelled_running_task_drops_its_result():
    WAIT.clear()
    t = Tester(App(Lab(), view))
    t.session.submit(t.session.apply_handler, Lab.start)
    t.session.submit(t.session.apply_handler, Lab.stop_job).result()
    WAIT.set()
    t.settle()
    assert t.state.done == ""
    t.close()


def test_task_not_cancelled_still_reports():
    WAIT.set()
    t = Tester(App(Lab(), view))
    t.click("Rodar")
    assert t.state.done == "ok"
    t.close()


def test_background_returns_its_key():
    keys = []

    def start(self: Lab) -> None:
        keys.append(background(lambda: None))
        keys.append(background(lambda: None, key="x"))

    t = Tester(App(Lab(), view))
    t.session.submit(t.session.apply_handler, start)
    t.settle()
    assert keys[1] == "x"
    assert isinstance(keys[0], int)
    t.close()


def test_on_close_runs_when_the_app_ends():
    t = Tester(App(Lab(), view, on_close=Lab.bye))
    t.close()
    assert t.state.closed is True
