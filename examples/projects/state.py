"""The app state: every field the screens read and every handler they call."""

from __future__ import annotations

from dataclasses import replace
from datetime import date, time

from ardor import Field, KanbanMove, State, set_theme, toast, unmask

from .data import ALL, LANES, PEOPLE, TASKS, Person, Task


class Projects(State):
    tasks: tuple[Task, ...] = TASKS
    people: tuple[Person, ...] = PEOPLE
    members: tuple[str, ...] = tuple(p.name for p in PEOPLE[:5])
    who: str = ALL
    collapsed: bool = False
    dark: bool = False
    tour: int | None = 0
    # new task
    drawer: bool = False
    title: Field = Field()
    assignee: str = PEOPLE[0].name
    tag: str = "Improvement"
    due: str = ""
    at: time | None = time(9)
    errors: tuple[str, str] = ("", "")  # title, due date
    # team
    person_name: Field = Field()
    person_phone: Field = Field()
    person_id: Field = Field()
    person_error: str = ""
    # review and attachments
    diff_mode: str = "unified"
    verdict: str = ""
    files: tuple[dict, ...] = ({"name": "checkout-spec.pdf", "size": 1_450_000, "type": "application/pdf"},)

    def toggle_dark(self) -> None:
        self.dark = not self.dark
        set_theme("dark" if self.dark else "light")

    def set_drawer(self, opened: bool) -> None:
        self.drawer = opened
        if not opened:
            self.errors = ("", "")

    def visible(self, task: Task) -> bool:
        return self.who in (ALL, task.assignee)

    def move(self, move: KanbanMove) -> None:
        task = next(t for t in self.tasks if t.id == move.card.id)
        rest = [t for t in self.tasks if t.id != task.id]
        target = [
            t for t in rest if t.column == move.column
        ]  # the Kanban already counts the index over the whole column
        at = rest.index(target[move.index]) if move.index < len(target) else len(rest)
        rest.insert(at, replace(task, column=move.column))
        self.tasks = tuple(rest)
        if move.column != task.column:
            toast(f"“{task.title}” moved to {dict(LANES)[move.column]}")

    def create_task(self) -> None:
        title = self.title.value.strip()
        self.errors = ("" if title else "Give the task a title.", "" if self.due else "Pick a due date.")
        if any(self.errors):
            return
        task = Task(
            f"t{len(self.tasks) + 1}", title, self.assignee, date.fromisoformat(self.due), self.at or time(9), self.tag
        )
        self.tasks = (*self.tasks, task)
        self.drawer, self.title, self.due = False, Field(), ""
        toast("Task created", tone="success", description=f"{title} · {self.assignee}")

    def set_members(self, names: tuple[str, ...]) -> None:
        self.members = names
        if self.who not in (ALL, *names):
            self.who = ALL

    def add_person(self) -> None:
        name, phone, id_number = self.person_name.value.strip(), self.person_phone.value, self.person_id.value
        if len(name.split()) < 2:
            self.person_error = "Enter a first and last name."
        elif len(unmask(phone)) not in (10, 11):
            self.person_error = "Phone number incomplete."
        elif len(unmask(id_number)) != 9:
            self.person_error = "ID number incomplete."
        elif any(p.id_number == id_number for p in self.people):
            self.person_error = "Someone with this ID number already exists."
        else:
            self.people = (*self.people, Person(name, "Contributor", phone, id_number))
            self.person_name, self.person_phone, self.person_id = Field(), Field(), Field()
            self.person_error = ""
            toast(f"{name} was added", tone="success")
        if self.person_error:
            toast(self.person_error, tone="warning")

    def answer(self, approved: bool) -> None:
        self.verdict = "approved" if approved else "changes"
        toast("Change approved" if approved else "Changes requested", tone="success" if approved else "warning")

    def add_files(self, files: tuple[dict, ...]) -> None:
        self.files = (*self.files, *files)
        toast(f"{len(files)} file(s) attached", tone="success")

    def drop_file(self, index: int) -> None:
        name = self.files[index]["name"]
        self.files = (*self.files[:index], *self.files[index + 1 :])
        toast(f"{name} removed")

    def open_tour(self) -> None:
        self.tour = 0

    def toggle_sidebar(self) -> None:
        self.collapsed = not self.collapsed
