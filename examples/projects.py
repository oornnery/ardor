"""Pilar: gestor de projetos pequeno, com quadro, equipe, revisão de código e anexos.

    uv run python examples/projects.py [--web]
    PROJECTS_PAGE=review PROJECTS_THEME=dark uv run python examples/projects.py --screenshot p.png --size 1280x800

Tudo fica em memória, no `State`: mover cartões, criar tarefas, mexer na equipe, aprovar a revisão e anexar
arquivos funcionam de verdade. Variáveis de ambiente (para fotografar): PROJECTS_PAGE (board, team, review,
files), PROJECTS_THEME (light, dark), PROJECTS_OPEN=1 abre a gaveta de nova tarefa e PROJECTS_TOUR=0 não abre o tour.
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
ALL = "todos"
LANES = (("todo", "A fazer"), ("doing", "Em andamento"), ("review", "Em revisão"), ("done", "Concluído"))
TAGS: dict[str, Tone] = {"Bug": "destructive", "Melhoria": "default", "Doc": "secondary", "Infra": "warning"}
MAX_FILE = 5 * 2**20


@dataclass(frozen=True, slots=True)
class Person:
    name: str
    role: str
    phone: str
    cpf: str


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
    Person("Marina Costa", "Gerente de produto", "(11) 98765-4321", "123.456.789-09"),
    Person("Rafael Nogueira", "Engenheiro de back-end", "(21) 99876-1234", "234.567.890-10"),
    Person("Juliana Pires", "Designer", "(31) 98123-4567", "345.678.901-21"),
    Person("Thiago Moreira", "Engenheiro de front-end", "(41) 99654-3210", "456.789.012-32"),
    Person("Beatriz Lima", "QA", "(51) 98234-5678", "567.890.123-43"),
    Person("Lucas Ferreira", "DevOps", "(81) 99345-6789", "678.901.234-54"),
)
TASKS = (
    Task(
        "t1", "Corrigir cálculo de frete com CEP rural", "Rafael Nogueira", date(2026, 12, 22), time(10), "Bug", "todo"
    ),
    Task("t2", "Documentar a API de pedidos", "Beatriz Lima", date(2026, 12, 28), time(15), "Doc", "todo"),
    Task("t3", "Novo fluxo de checkout", "Juliana Pires", date(2026, 12, 23), time(9, 30), "Melhoria", "doing"),
    Task("t4", "Tela de busca com filtros", "Thiago Moreira", date(2026, 12, 26), time(14), "Melhoria", "doing"),
    Task("t5", "Migrar banco para a nova região", "Lucas Ferreira", date(2026, 12, 30), time(8), "Infra", "review"),
    Task("t6", "Revisar textos do aplicativo", "Marina Costa", date(2026, 12, 18), time(17), "Doc", "done"),
)
BEFORE = """def frete(cep: str, peso: float) -> float:
    base = 12.0
    if cep.startswith("0"):
        base += 4.5
    return base + peso * 1.8
"""
AFTER = '''def frete(cep: str, peso: float, rural: bool = False) -> float:
    """Valor do frete em reais; CEP rural paga a taxa de entrega estendida."""
    base = 12.0
    if cep.startswith("0"):
        base += 4.5
    if rural:
        base += 9.9
    return round(base + peso * 1.8, 2)
'''
TOUR = (
    TourStep("nav", "Menu do projeto", "Troque entre quadro, equipe, revisão e anexos.", side="right"),
    TourStep("new-task", "Nova tarefa", "Abre a gaveta para criar uma tarefa com responsável e prazo.", side="bottom"),
    TourStep("theme", "Tema", "Alterna entre claro e escuro.", side="bottom"),
    TourStep("tour-button", "Tour", "Reabre este passo a passo quando quiser.", side="bottom"),
)
SCREENS = {
    "board": ("Quadro", "kanban", "Arraste os cartões entre as colunas."),
    "team": ("Equipe", "users", "Quem trabalha no projeto."),
    "review": ("Revisão", "git-pull-request", "Mudança aguardando aprovação."),
    "files": ("Anexos", "paperclip", "Documentos do projeto."),
}


class Projects(State):
    tasks: tuple[Task, ...] = TASKS
    people: tuple[Person, ...] = PEOPLE
    members: tuple[str, ...] = tuple(p.name for p in PEOPLE[:5])
    who: str = ALL
    collapsed: bool = False
    dark: bool = os.environ.get("PROJECTS_THEME") == "dark"
    tour: int | None = None if os.environ.get("PROJECTS_TOUR") == "0" else 0
    # nova tarefa
    drawer: bool = os.environ.get("PROJECTS_OPEN") == "1"
    title: Field = Field()
    assignee: str = PEOPLE[0].name
    tag: str = "Melhoria"
    due: str = ""
    at: time | None = time(9)
    errors: tuple[str, str] = ("", "")  # título, prazo
    # equipe
    person_name: Field = Field()
    person_phone: Field = Field()
    person_cpf: Field = Field()
    person_error: str = ""
    # revisão e anexos
    diff_mode: str = "unified"
    verdict: str = ""
    files: tuple[dict, ...] = ({"name": "especificacao-checkout.pdf", "size": 1_450_000, "type": "application/pdf"},)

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
        target = [t for t in rest if t.column == move.column]  # o Kanban já conta o índice na coluna inteira
        at = rest.index(target[move.index]) if move.index < len(target) else len(rest)
        rest.insert(at, replace(task, column=move.column))
        self.tasks = tuple(rest)
        if move.column != task.column:
            toast(f"“{task.title}” foi para {dict(LANES)[move.column]}")

    def create_task(self) -> None:
        title = self.title.value.strip()
        self.errors = ("" if title else "Dê um título à tarefa.", "" if self.due else "Escolha o prazo.")
        if any(self.errors):
            return
        task = Task(
            f"t{len(self.tasks) + 1}", title, self.assignee, date.fromisoformat(self.due), self.at or time(9), self.tag
        )
        self.tasks = (*self.tasks, task)
        self.drawer, self.title, self.due = False, Field(), ""
        toast("Tarefa criada", tone="success", description=f"{title} · {self.assignee}")

    def set_members(self, names: tuple[str, ...]) -> None:
        self.members = names
        if self.who not in (ALL, *names):
            self.who = ALL

    def add_person(self) -> None:
        name, phone, cpf = self.person_name.value.strip(), self.person_phone.value, self.person_cpf.value
        if len(name.split()) < 2:
            self.person_error = "Informe nome e sobrenome."
        elif len(unmask(phone)) not in (10, 11):
            self.person_error = "Telefone incompleto."
        elif len(unmask(cpf)) != 11:
            self.person_error = "CPF incompleto."
        elif any(p.cpf == cpf for p in self.people):
            self.person_error = "Já existe uma pessoa com este CPF."
        else:
            self.people = (*self.people, Person(name, "Colaborador(a)", phone, cpf))
            self.person_name, self.person_phone, self.person_cpf = Field(), Field(), Field()
            self.person_error = ""
            toast(f"{name} foi cadastrada", tone="success")
        if self.person_error:
            toast(self.person_error, tone="warning")

    def answer(self, approved: bool) -> None:
        self.verdict = "approved" if approved else "changes"
        toast("Mudança aprovada" if approved else "Ajustes solicitados", tone="success" if approved else "warning")

    def add_files(self, files: tuple[dict, ...]) -> None:
        self.files = (*self.files, *files)
        toast(f"{len(files)} arquivo(s) anexado(s)", tone="success")

    def drop_file(self, index: int) -> None:
        name = self.files[index]["name"]
        self.files = (*self.files[:index], *self.files[index + 1 :])
        toast(f"{name} removido")

    def open_tour(self) -> None:
        self.tour = 0

    def toggle_sidebar(self) -> None:
        self.collapsed = not self.collapsed


# ---------------------------------------------------------------- quadro


def board_page(s: Projects):
    names = [(ALL, "Todos")] + [(n, n) for n in s.members]
    with Row(gap=3, align="end"):
        yield Select(Projects.who, names, label="Responsável", key="who")
        yield Spacer()
        yield Text(f"{sum(s.visible(t) for t in s.tasks)} tarefas", muted=True, size="sm")
    columns = [
        KanbanColumn(
            key,
            title,
            tuple(
                KanbanCard(t.id, t.title, f"{t.assignee} · {t.due:%d/%m} às {t.at:%H:%M}", t.tag, TAGS[t.tag])
                for t in s.tasks
                if t.column == key
            ),
        )
        for key, title in LANES
    ]
    hidden = {t.id for t in s.tasks if not s.visible(t)}
    yield Kanban(
        columns, on_move=Projects.move, filter=lambda c: c.id not in hidden, label="Quadro de tarefas", key="board"
    )


def task_drawer(s: Projects):
    with (
        Drawer(
            open=s.drawer,
            on_change=Projects.set_drawer,
            title="Nova tarefa",
            description="Ela entra na coluna A fazer.",
            key="task-drawer",
        ),
        Form(on_submit=Projects.create_task, key="task-form"),
    ):
        yield Input(
            s.title,
            label="Título",
            placeholder="Ex.: Ajustar o layout do carrinho",
            error=s.errors[0] or None,
            key="task-title",
        )
        with Grid(cols=2, gap=3):
            yield Select(Projects.assignee, [(n, n) for n in s.members], label="Responsável", key="task-assignee")
            yield Select(Projects.tag, [(t, t) for t in TAGS], label="Tipo", key="task-tag")
            yield DatePicker(
                Projects.due,
                min=TODAY.isoformat(),
                label="Prazo",
                placeholder="dd/mm/aaaa",
                error=s.errors[1] or None,
                key="task-due",
            )
            yield TimePicker(Projects.at, step=15, label="Hora", key="task-time")
        with Row(justify="end", gap=2):
            yield Button("Cancelar", variant="outline", on_click=Projects.set_drawer, value=False)
            yield Button("Criar tarefa", icon="plus", submit=True, key="create-task")


# ---------------------------------------------------------------- equipe


def team_page(s: Projects):
    members = [p for p in s.people if p.name in s.members]
    with Grid(cols=2, gap=4):
        with Card(title="No projeto", description=f"{len(members)} de {len(s.people)} pessoas", key="members"):
            yield AvatarGroup(*(Avatar(name=p.name) for p in members), max=5, key="members-avatars")
            yield TransferList(
                [(p.name, p.name) for p in s.people],
                s.members,
                on_change=Projects.set_members,
                titles=("Fora do projeto", "No projeto"),
                key="members-transfer",
            )
        with Column(gap=4):
            with (
                Card(title="Nova pessoa", description="Cadastra e deixa disponível para o projeto.", key="person"),
                Form(on_submit=Projects.add_person, key="person-form"),
            ):
                yield Input(s.person_name, label="Nome completo", placeholder="Maria Souza", key="person-name")
                with Grid(cols=2, gap=3):
                    yield Input(
                        s.person_phone,
                        label="Telefone",
                        mask="phone",
                        placeholder="(11) 91234-5678",
                        key="person-phone",
                    )
                    yield Input(s.person_cpf, label="CPF", mask="cpf", placeholder="000.000.000-00", key="person-cpf")
                with Row(justify="end"):
                    yield Button("Cadastrar", icon="user-plus", submit=True, key="add-person")
            with Card(title="Contatos", key="contacts"), ItemGroup():
                for p in members:
                    yield Item(
                        title=p.name,
                        description=f"{p.role} · {p.phone}",
                        media=Avatar(name=p.name),
                        size="sm",
                        key=p.cpf,
                    )


# ---------------------------------------------------------------- revisão e anexos


def review_page(s: Projects):
    verdict = {"approved": ("Aprovada", "success"), "changes": ("Ajustes pedidos", "warning")}.get(s.verdict)
    with Card(title="Frete com CEP rural", description="Rafael Nogueira pediu revisão de 1 arquivo.", key="review"):
        with Row(gap=3, align="center"):
            yield ToggleGroup(Projects.diff_mode, [("unified", "Unificado"), ("split", "Lado a lado")], key="diff-mode")
            yield Spacer()
            if verdict:
                yield Badge(verdict[0], tone=cast("Tone", verdict[1]), dot=True)
            yield Button(
                "Pedir ajustes",
                icon="message-square",
                variant="outline",
                on_click=Projects.answer,
                value=False,
                key="changes",
            )
            yield Button("Aprovar", icon="check", on_click=Projects.answer, value=True, key="approve")
        yield Diff(
            BEFORE,
            AFTER,
            language="python",
            filename="frete.py",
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
        title="Solte os anexos aqui",
        key="uploads",
    )
    if not s.files:
        yield Empty(icon="paperclip", title="Nenhum anexo", description="Os arquivos do projeto aparecem aqui.")


# ---------------------------------------------------------------- moldura


def sidebar(s: Projects):
    with Sidebar(title="Pilar", subtitle="Loja online", icon="layers", collapsed=s.collapsed, key="nav"):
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
                    yield Breadcrumb([("Pilar", "board"), (title, page)], to=True)
                    yield Spacer()
                    yield Button(
                        "Tour", icon="circle-help", variant="ghost", on_click=Projects.open_tour, key="tour-button"
                    )
                    yield ThemeToggle(Projects.dark, key="theme")
                with PageHeader(title, description=description, key=f"head-{page}"):
                    yield Button("Nova tarefa", icon="plus", on_click=Projects.set_drawer, value=True, key="new-task")
                yield Outlet()
        with StatusBar():
            yield Text(f"{len(s.tasks)} tarefas · {len(s.members)} pessoas", size="xs", muted=True)
            yield Spacer()
            yield Badge(f"{sum(t.column == 'done' for t in s.tasks)} concluídas", tone="outline", dot="success")
    yield task_drawer(s)
    yield Tour(TOUR, step=Projects.tour, key="tour")


PAGES = {"board": board_page, "team": team_page, "review": review_page, "files": files_page}


if __name__ == "__main__":
    App(
        Projects(),
        pages=PAGES,
        layout=shell,
        start=os.environ.get("PROJECTS_PAGE"),
        title="Pilar",
        theme="dark" if os.environ.get("PROJECTS_THEME") == "dark" else "light",
        keys={"ctrl+b": Projects.toggle_sidebar, "ctrl+d": Projects.toggle_dark},
    ).run()
