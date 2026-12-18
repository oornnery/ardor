"""Lista de tarefas: Field ligado ao Input, checkbox com o handler do próprio item, filtro, confirmação e atalhos.

uv run python examples/todo.py [--web]
"""

from ardor import (
    App,
    Button,
    Checkbox,
    Column,
    Field,
    Header,
    Input,
    Row,
    State,
    Text,
    ThemeToggle,
    ToggleGroup,
    confirm,
    focus,
    toast,
)


class Task(State):
    title: str = ""
    done: bool = False

    def toggle(self) -> None:
        self.done = not self.done


class Todo(State):
    tasks: tuple[Task, ...] = (Task("Comprar café"), Task("Responder e-mails", done=True))
    entry: Field = Field()
    show: str = "all"  # all, todo ou done

    def add(self) -> None:
        title = self.entry.value.strip()
        if not title:
            toast("Escreva alguma coisa primeiro", tone="warning")
            return
        self.tasks += (Task(title),)
        self.entry = Field()
        focus("entry")

    def remove(self, task: Task) -> None:
        self.tasks = tuple(t for t in self.tasks if t is not task)

    def ask_clear_done(self) -> None:
        done = sum(t.done for t in self.tasks)
        if done:
            confirm(f"Apagar {done} tarefa(s) concluída(s)?", Todo.clear_done, destructive=True, yes="Apagar")

    def clear_done(self) -> None:
        self.tasks = tuple(t for t in self.tasks if not t.done)
        toast("Concluídas apagadas", tone="success")


def task_row(task: Task):
    with Row(key=id(task), gap=3, align="center"):
        done = {"text_decoration": "line-through", "color": "var(--muted-foreground)"} if task.done else {}
        yield Checkbox(task.done, task.title, on_change=task.toggle, grow=True, css=done)
        yield Button(icon="trash-2", on_click=Todo.remove, value=task, variant="ghost", size="sm", tooltip="Apagar")


def view(s: Todo):
    visible = [t for t in s.tasks if s.show == "all" or t.done == (s.show == "done")]
    left = sum(not t.done for t in s.tasks)
    with Header("Tarefas"):
        yield ThemeToggle()
    with Column(gap=4, pad=6, width="min(560px, 100%)", css={"margin": "0 auto"}):
        with Row(gap=2):
            yield Input(s.entry, key="entry", placeholder="O que precisa ser feito?", on_submit=Todo.add, grow=True)
            yield Button("Adicionar", icon="plus", on_click=Todo.add, variant="primary")
        with Column(gap=1):
            for task in visible:
                yield task_row(task)
            if not visible:
                yield Text("Nada por aqui.", muted=True)
        with Row(justify="between", align="center"):
            yield Text(f"{left} pendente(s)", muted=True, size="sm")
            yield ToggleGroup(Todo.show, [("all", "Todas"), ("todo", "Pendentes"), ("done", "Feitas")], key="filter")
            yield Button("Limpar concluídas", on_click=Todo.ask_clear_done, variant="outline", size="sm")


if __name__ == "__main__":
    App(Todo(), view, title="Tarefas", keys={"ctrl+l": Todo.ask_clear_done}).run()
