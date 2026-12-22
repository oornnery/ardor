"""Input and data gallery: every control, a virtual table of 50,000 rows, a list, a tree and a log.

uv run python examples/gallery_inputs.py          # native window
uv run python examples/gallery_inputs.py --web    # in the browser
"""

from __future__ import annotations

from typing import Any

from ardor import (
    App,
    Button,
    Card,
    Column,
    Field,
    Grid,
    Header,
    Row,
    State,
    Switch,
    Tabs,
    Text,
    ThemeToggle,
    toast,
)
from ardor.components.data import List, Log, Pagination, Table, TableColumn
from ardor.components.form import (
    Checkbox,
    Form,
    Input,
    Number,
    RadioGroup,
    Slider,
    TextArea,
    Toggle,
    ToggleGroup,
)
from ardor.components.pickers import (
    Calendar,
    ColorPicker,
    Combobox,
    DatePicker,
    InputOTP,
    Rating,
    Select,
    Tags,
)
from ardor.components.tree.tree import Tree, TreeItem

_COUNT = 50_000
_ROWS: tuple[dict[str, Any], ...] = tuple(
    {
        "id": i,
        "name": f"Server {i:05d}",
        "status": ("online", "offline", "error")[i % 3],
        "score": (i * 7919) % 101,
    }
    for i in range(_COUNT)
)
COLUMNS = [
    TableColumn("id", "ID", width=80, align="right", sortable=True),
    TableColumn("name", "Name", sortable=True),
    TableColumn("status", "Status", width=110),
    TableColumn("score", "Score", width=90, align="right", sortable=True),
]
FRUITS = [("alpha", "Alpha"), ("beta", "Beta"), ("gamma", "Gamma"), ("delta", "Delta")]
TREE = (
    TreeItem("db", "Database", [TreeItem("tables", "Tables", [TreeItem("users", "users")])]),
    TreeItem("logs", "Logs"),
)


class Gallery(State):
    rows: tuple[dict[str, Any], ...] = _ROWS
    sort: tuple[str, bool] | None = None
    picked: str = "none"
    name: Field = Field()
    notes: Field = Field("Line 1\nLine 2")
    servers: int = 3
    ratio: float = 0.5
    enabled: bool = True
    mixed: bool = False
    env: str = "prod"
    volume: int = 40
    price: tuple[int, int] = (20, 80)
    region: str | None = "south"
    one: str | None = None
    many: tuple[str, ...] = ()
    bold: bool = False
    align: str = "left"
    formats: tuple[str, ...] = ()
    tags: tuple[str, ...] = ("production",)
    when: str = "2026-12-17"
    color: str = "#2563eb"
    otp: str = ""
    code_done: str = ""
    rating: int = 3
    page: int = 1
    list_sel: int | None = 0
    list_pick: str = "nothing"
    expanded: tuple[str, ...] = ("db",)
    tree_sel: str | None = "users"
    log_lines: tuple[str, ...] = ("[ok] service started", "[ok] 3 replicas ready")
    notify: bool = True
    tab: str = "form"

    def sort_rows(self, col: str, desc: bool) -> None:
        self.sort = (col, desc)
        self.rows = tuple(sorted(self.rows, key=lambda row: row[col], reverse=desc))

    def add_row(self) -> None:
        index = len(self.rows)
        row = {"id": index, "name": f"Server {index:05d}", "status": "online", "score": index % 101}
        self.rows = (*self.rows, row)

    def pick_row(self, row: object) -> None:
        if isinstance(row, dict):
            self.picked = f"{row['id']} — {row['name']}"

    def pick_list(self, item: object) -> None:
        if item is not None:
            self.list_pick = str(item)

    def submit(self) -> None:
        toast("Form submitted", tone="success", description=f"Name: {self.name.value or '(empty)'}")

    def otp_complete(self, code: str) -> None:
        self.code_done = code


def text_column(s: Gallery):
    with Column(gap=3):
        yield Input(s.name, label="Name", placeholder="server-01", key="name")
        yield TextArea(s.notes, label="Notes", rows=3, auto_grow=True, key="notes")
        yield Number(Gallery.servers, label="Servers", min=1, max=20, key="servers")
        yield Number(Gallery.ratio, label="Ratio", min=0, max=1, step=0.05, key="ratio")
        yield Checkbox(Gallery.enabled, "Active", key="enabled")
        yield Checkbox(Gallery.mixed, "Partial", indeterminate=True, key="mixed")
        yield RadioGroup(Gallery.env, [("dev", "Dev"), ("prod", "Prod")], label="Environment", key="env")
        yield Slider(Gallery.volume, label="Volume", key="volume")
        yield Slider(Gallery.price, label="Range", min=0, max=100, key="price")


def choice_column():
    with Column(gap=3):
        yield Select(
            Gallery.region,
            [("north", "North"), ("south", "South"), ("east", "East")],
            placeholder="Region",
            label="Region",
            key="region",
        )
        yield Combobox(Gallery.one, FRUITS, label="Search", placeholder="Type...", key="combo")
        yield Combobox(Gallery.many, FRUITS, multi=True, label="Multiple", key="combo_multi")
        yield Toggle(Gallery.bold, "Bold", icon="bold", key="bold")
        yield ToggleGroup(
            Gallery.align,
            [("left", "Left"), ("center", "Center"), ("right", "Right")],
            label="Alignment",
            key="tgroup",
        )
        yield ToggleGroup(
            Gallery.formats,
            [("bold", "Bold", "bold"), ("italic", "Italic", "italic")],
            multi=True,
            label="Format",
            key="tgroup_multi",
        )
        yield Tags(Gallery.tags, label="Labels", placeholder="Enter adds", key="tags")
        yield DatePicker(Gallery.when, label="Date", key="date")
        yield ColorPicker(Gallery.color, label="Color", key="color")


def special_column(s: Gallery):
    with Column(gap=3):
        yield InputOTP(Gallery.otp, label="Code", on_complete=Gallery.otp_complete, key="otp")
        if s.code_done:
            yield Text(s.code_done, muted=True, size="sm", key="code")
        yield Rating(Gallery.rating, label="Rating", key="rating")
        with Card(pad=0, key="calendar-card"):
            yield Calendar(Gallery.when, key="calendar")
        with Form(on_submit=Gallery.submit, key="form"):
            yield Button("Submit", submit=True, key="submit")
        yield Switch(Gallery.notify, "Notifications", description="Warns when a server goes down.", key="notify")
        yield Pagination(Gallery.page, pages=12, key="pages")


def form_tab(s: Gallery):
    with Grid(cols=3, gap=8):
        yield text_column(s)
        yield choice_column()
        yield special_column(s)


def data_tab(s: Gallery):
    with Row(gap=2, wrap=True):
        yield Button("Add row", on_click=Gallery.add_row, key="add")
        yield Text(f"{len(s.rows)} rows — picked: {s.picked}", muted=True, key="status")
    yield Table(
        s.rows,
        COLUMNS,
        sort=Gallery.sort,
        on_sort=Gallery.sort_rows,
        on_pick=Gallery.pick_row,
        selected=0,
        height="360px",
        key="table",
    )
    with Grid(cols=4, gap=4):
        yield List(["one", "two", "three"], on_pick=Gallery.pick_list, selected=s.list_sel, key="list")
        yield List(["alpha", "beta"], render=lambda item: Text(f"@ {item}"), key="list_render")
        yield Tree(TREE, expanded=Gallery.expanded, selected=Gallery.tree_sel, label="Explorer", key="tree")
        yield Log(s.log_lines, height="10rem", key="log")
    yield Text(f"List: {s.list_pick}", muted=True, key="list_pick")


def view(s: Gallery):
    with Header("Input gallery"):
        yield ThemeToggle()
    with (
        Column(gap=6, pad=6, grow=True, css={"overflow_y": "auto"}),
        Tabs(value=Gallery.tab, tabs=[("form", "Form"), ("data", "Data")]),
    ):
        yield from (form_tab(s) if s.tab == "form" else data_tab(s))


if __name__ == "__main__":
    App(Gallery(), view, title="Input gallery", theme="light").run()
