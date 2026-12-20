"""Pillar: a small project manager with a board, team, code review and attachments.

    uv run python examples/projects.py [--web]
    PROJECTS_PAGE=review PROJECTS_THEME=dark uv run python examples/projects.py --screenshot p.png --size 1280x800

Everything lives in memory, in the `State`: moving cards, creating tasks, editing the team, approving the review and
attaching files all work. Environment variables (for screenshots): PROJECTS_PAGE (board, team, review,
files), PROJECTS_THEME (light, dark), PROJECTS_OPEN=1 opens the new task drawer and PROJECTS_TOUR=0 skips the tour.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, replace
from datetime import date, time
from typing import Literal, cast

from ardor import (
    App,
    Avatar,
    AvatarGroup,
    Badge,
    Breadcrumb,
    Button,
    Card,
    Column,
    DatePicker,
    Diff,
    Drawer,
    Empty,
    Field,
    FileUpload,
    Form,
    Grid,
    Header,
    Input,
    Item,
    ItemGroup,
    Kanban,
    KanbanCard,
    KanbanColumn,
    KanbanMove,
    NavItem,
    Outlet,
    Page,
    PageHeader,
    Row,
    Select,
    Separator,
    Sidebar,
    SidebarFooter,
    SidebarTrigger,
    Spacer,
    State,
    StatusBar,
    Text,
    ThemeToggle,
    TimePicker,
    ToggleGroup,
    Tour,
    TourStep,
    TransferList,
    current_page,
    set_theme,
    toast,
    unmask,
)
from ardor.components.content import Tone

TODAY = date(2026, 12, 20)
ALL = "all"
LANES = (("todo", "To do"), ("doing", "In progress"), ("review", "In review"), ("done", "Done"))
TAGS: dict[str, Tone] = {"Bug": "destructive", "Improvement": "default", "Docs": "secondary", "Infra": "warning"}
MAX_FILE = 5 * 2**20


@dataclass(frozen=True, slots=True)
class Person:
    name: str
    role: str
    phone: str
    id_number: str


@dataclass(frozen=True, slots=True)
class Task:
    id: str
    title: str
    assignee: str
    due: date
    at: time
    tag: str
    column: str = "todo"


PEOPLE = (
    Person("Marina Costa", "Product manager", "(212) 555-0101", "123-45-6789"),
    Person("Rafael Nogueira", "Back-end engineer", "(212) 555-0102", "234-56-7890"),
    Person("Juliana Pires", "Designer", "(212) 555-0103", "345-67-8901"),
    Person("Thiago Moreira", "Front-end engineer", "(212) 555-0104", "456-78-9012"),
    Person("Beatriz Lima", "QA", "(212) 555-0105", "567-89-0123"),
    Person("Lucas Ferreira", "DevOps", "(212) 555-0106", "678-90-1234"),
)
TASKS = (
    Task("t1", "Fix shipping cost for rural zip codes", "Rafael Nogueira", date(2026, 12, 22), time(10), "Bug", "todo"),
    Task("t2", "Document the orders API", "Beatriz Lima", date(2026, 12, 28), time(15), "Docs", "todo"),
    Task("t3", "New checkout flow", "Juliana Pires", date(2026, 12, 23), time(9, 30), "Improvement", "doing"),
    Task("t4", "Search screen with filters", "Thiago Moreira", date(2026, 12, 26), time(14), "Improvement", "doing"),
    Task("t5", "Move the database to the new region", "Lucas Ferreira", date(2026, 12, 30), time(8), "Infra", "review"),
    Task("t6", "Review the app copy", "Marina Costa", date(2026, 12, 18), time(17), "Docs", "done"),
)
BEFORE = """def shipping(zip_code: str, weight: float) -> float:
    base = 12.0
    if zip_code.startswith("0"):
        base += 4.5
    return base + weight * 1.8
"""
AFTER = '''def shipping(zip_code: str, weight: float, rural: bool = False) -> float:
    """Shipping cost in dollars; rural zip codes pay the extended delivery fee."""
    base = 12.0
    if zip_code.startswith("0"):
        base += 4.5
    if rural:
        base += 9.9
    return round(base + weight * 1.8, 2)
'''
TOUR = (
    TourStep("nav", "Project menu", "Switch between board, team, review and attachments.", side="right"),
    TourStep(
        "new-task", "New task", "Opens the drawer to create a task with an assignee and a due date.", side="bottom"
    ),
    TourStep("theme", "Theme", "Switches between light and dark.", side="bottom"),
    TourStep("tour-button", "Tour", "Reopens this walkthrough whenever you want.", side="bottom"),
)
SCREENS = {
    "board": ("Board", "kanban", "Drag the cards between columns."),
    "team": ("Team", "users", "Who works on the project."),
    "review": ("Review", "git-pull-request", "Change waiting for approval."),
    "files": ("Attachments", "paperclip", "Project documents."),
}


class Projects(State):
    tasks: tuple[Task, ...] = TASKS
    people: tuple[Person, ...] = PEOPLE
    members: tuple[str, ...] = tuple(p.name for p in PEOPLE[:5])
    who: str = ALL
    collapsed: bool = False
    dark: bool = os.environ.get("PROJECTS_THEME") == "dark"
    tour: int | None = None if os.environ.get("PROJECTS_TOUR") == "0" else 0
    # new task
    drawer: bool = os.environ.get("PROJECTS_OPEN") == "1"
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


# ---------------------------------------------------------------- board


def board_page(s: Projects):
    names = [(ALL, "Everyone")] + [(n, n) for n in s.members]
    with Row(gap=3, align="end"):
        yield Select(Projects.who, names, label="Assignee", key="who")
        yield Spacer()
        yield Text(f"{sum(s.visible(t) for t in s.tasks)} tasks", muted=True, size="sm")
    columns = [
        KanbanColumn(
            key,
            title,
            tuple(
                KanbanCard(t.id, t.title, f"{t.assignee} · {t.due:%m/%d} at {t.at:%H:%M}", t.tag, TAGS[t.tag])
                for t in s.tasks
                if t.column == key
            ),
        )
        for key, title in LANES
    ]
    hidden = {t.id for t in s.tasks if not s.visible(t)}
    yield Kanban(columns, on_move=Projects.move, filter=lambda c: c.id not in hidden, label="Task board", key="board")


def task_drawer(s: Projects):
    with (
        Drawer(
            open=s.drawer,
            on_change=Projects.set_drawer,
            title="New task",
            description="It goes into the To do column.",
            key="task-drawer",
        ),
        Form(on_submit=Projects.create_task, key="task-form"),
    ):
        yield Input(
            s.title,
            label="Title",
            placeholder="E.g. Fix the cart layout",
            error=s.errors[0] or None,
            key="task-title",
        )
        with Grid(cols=2, gap=3):
            yield Select(Projects.assignee, [(n, n) for n in s.members], label="Assignee", key="task-assignee")
            yield Select(Projects.tag, [(t, t) for t in TAGS], label="Type", key="task-tag")
            yield DatePicker(
                Projects.due,
                min=TODAY.isoformat(),
                label="Due date",
                placeholder="mm/dd/yyyy",
                error=s.errors[1] or None,
                key="task-due",
            )
            yield TimePicker(Projects.at, step=15, label="Time", key="task-time")
        with Row(justify="end", gap=2):
            yield Button("Cancel", variant="outline", on_click=Projects.set_drawer, value=False)
            yield Button("Create task", icon="plus", submit=True, key="create-task")


# ---------------------------------------------------------------- team


def team_page(s: Projects):
    members = [p for p in s.people if p.name in s.members]
    with Grid(cols=2, gap=4):
        with Card(title="On the project", description=f"{len(members)} of {len(s.people)} people", key="members"):
            yield AvatarGroup(*(Avatar(name=p.name) for p in members), max=5, key="members-avatars")
            yield TransferList(
                [(p.name, p.name) for p in s.people],
                s.members,
                on_change=Projects.set_members,
                titles=("Off the project", "On the project"),
                key="members-transfer",
            )
        with Column(gap=4):
            with (
                Card(
                    title="New person", description="Adds them and makes them available to the project.", key="person"
                ),
                Form(on_submit=Projects.add_person, key="person-form"),
            ):
                yield Input(s.person_name, label="Full name", placeholder="Maria Souza", key="person-name")
                with Grid(cols=2, gap=3):
                    yield Input(
                        s.person_phone,
                        label="Phone",
                        mask="(000) 000-0000",
                        placeholder="(212) 555-0147",
                        key="person-phone",
                    )
                    yield Input(
                        s.person_id, label="ID number", mask="000-00-0000", placeholder="000-00-0000", key="person-id"
                    )
                with Row(justify="end"):
                    yield Button("Add person", icon="user-plus", submit=True, key="add-person")
            with Card(title="Contacts", key="contacts"), ItemGroup():
                for p in members:
                    yield Item(
                        title=p.name,
                        description=f"{p.role} · {p.phone}",
                        media=Avatar(name=p.name),
                        size="sm",
                        key=p.id_number,
                    )


# ---------------------------------------------------------------- review and attachments


def review_page(s: Projects):
    verdict = {"approved": ("Approved", "success"), "changes": ("Changes requested", "warning")}.get(s.verdict)
    with Card(
        title="Shipping with rural zip codes", description="Rafael Nogueira asked for a review of 1 file.", key="review"
    ):
        with Row(gap=3, align="center"):
            yield ToggleGroup(Projects.diff_mode, [("unified", "Unified"), ("split", "Side by side")], key="diff-mode")
            yield Spacer()
            if verdict:
                yield Badge(verdict[0], tone=cast("Tone", verdict[1]), dot=True)
            yield Button(
                "Request changes",
                icon="message-square",
                variant="outline",
                on_click=Projects.answer,
                value=False,
                key="changes",
            )
            yield Button("Approve", icon="check", on_click=Projects.answer, value=True, key="approve")
        yield Diff(
            BEFORE,
            AFTER,
            language="python",
            filename="shipping.py",
            mode=cast("Literal['unified', 'split']", s.diff_mode),
            key="diff",
        )


def files_page(s: Projects):
    yield FileUpload(
        s.files,
        on_files=Projects.add_files,
        on_remove=Projects.drop_file,
        multiple=True,
        accept=(".pdf", ".png", ".jpg", ".md", ".txt"),
        max_size=MAX_FILE,
        title="Drop attachments here",
        key="uploads",
    )
    if not s.files:
        yield Empty(icon="paperclip", title="No attachments", description="The project files show up here.")


# ---------------------------------------------------------------- frame


def sidebar(s: Projects):
    with Sidebar(title="Pillar", subtitle="Online store", icon="layers", collapsed=s.collapsed, key="nav"):
        for page, (title, icon, _) in SCREENS.items():
            yield NavItem(title, icon=icon, to=page)
        with SidebarFooter():
            yield AvatarGroup(*(Avatar(name=n) for n in s.members), max=3, size="sm")


def shell(s: Projects):
    page = current_page()
    title, _, description = SCREENS[page]
    with Column(gap=0, grow=True):
        with Row(gap=0, grow=True, align="stretch"):
            yield sidebar(s)
            with Page(gap=5):
                with Header():
                    yield SidebarTrigger(Projects.collapsed)
                    yield Separator(orientation="vertical", height=4)
                    yield Breadcrumb([("Pillar", "board"), (title, page)], to=True)
                    yield Spacer()
                    yield Button(
                        "Tour", icon="circle-help", variant="ghost", on_click=Projects.open_tour, key="tour-button"
                    )
                    yield ThemeToggle(Projects.dark, key="theme")
                with PageHeader(title, description=description, key=f"head-{page}"):
                    yield Button("New task", icon="plus", on_click=Projects.set_drawer, value=True, key="new-task")
                yield Outlet()
        with StatusBar():
            yield Text(f"{len(s.tasks)} tasks · {len(s.members)} people", size="xs", muted=True)
            yield Spacer()
            yield Badge(f"{sum(t.column == 'done' for t in s.tasks)} done", tone="outline", dot="success")
    yield task_drawer(s)
    yield Tour(TOUR, step=Projects.tour, key="tour")


PAGES = {"board": board_page, "team": team_page, "review": review_page, "files": files_page}


if __name__ == "__main__":
    App(
        Projects(),
        pages=PAGES,
        layout=shell,
        start=os.environ.get("PROJECTS_PAGE"),
        title="Pillar",
        theme="dark" if os.environ.get("PROJECTS_THEME") == "dark" else "light",
        keys={"ctrl+b": Projects.toggle_sidebar, "ctrl+d": Projects.toggle_dark},
    ).run()
