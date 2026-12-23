"""The Grid page."""

from __future__ import annotations

from ardor import Badge, Card, Grid, Input, Span, Stat, Text

from ...components import demo, page
from ...registry import docs


def grid_cols():
    with Grid(cols=3, gap=3):
        yield Stat("Revenue", "$48.2k", delta="+12%", tone="success")
        yield Stat("Orders", "1,284", delta="+4%", tone="success")
        yield Stat("Returns", "37", delta="-8%", tone="destructive")


def grid_template():
    with Grid(cols="7rem 1fr", gap=3, align="center"):
        yield Text("Name", muted=True, size="sm")
        yield Input("Ann Smith")
        yield Text("Email", muted=True, size="sm")
        yield Input("ann@example.com")
        yield Text("Role", muted=True, size="sm")
        yield Input("Engineer")


def grid_min_cell():
    with Grid(min_cell=44, gap=3):
        for name, role in (("Ann", "Design"), ("Ben", "Backend"), ("Cara", "Data"), ("Dan", "Mobile")):
            with Card(title=name, description=role):
                yield Badge("active", tone="success", dot=True)


def grid_span():
    with Grid(cols=3, gap=3):
        yield Span(Card(Text("Visits per day", muted=True), title="Traffic"), cols=2)
        yield Card(Text("12 open", muted=True), title="Tickets")
        yield Card(Text("98.7%", muted=True), title="Uptime")
        yield Span(Card(Text("Updated 3 min ago", muted=True), title="Summary"), cols=2)


def grid_narrow():
    with Grid(cols=4, narrow=2, gap=3):
        for label, value in (("Revenue", "$48.2k"), ("Orders", "1,284"), ("Returns", "37"), ("Visitors", "9,120")):
            yield Stat(label, value)


@docs("layout", "Grid")
def grid_page(s):
    yield page(
        "Grid",
        "A grid of cells. Equal columns, a CSS template or as many as fit the width.",
        demo(grid_cols, "Equal columns", "`cols=3` splits the width into three equal parts.", width=44),
        demo(
            grid_template,
            "CSS template",
            '`cols="7rem 1fr"` fixes the first column: the way to align labels and fields.',
            width=30,
        ),
        demo(
            grid_min_cell,
            "As many as fit",
            "`min_cell=44` (11rem) creates columns while they fit; the grid adapts to the width.",
            width=44,
        ),
        demo(grid_span, "Larger cell", "`Span(child, cols=2)` takes two columns.", width=44),
        demo(
            grid_narrow,
            "Columns on a phone",
            "`narrow=2` is what the columns become below 48rem: four in a row here, two by two on a phone.",
            width=44,
        ),
        props={
            "cols": 'Number of equal columns, or a CSS template (`"240px 1fr"`).',
            "min_cell": "Minimum width of each cell; creates as many columns as fit.",
            "narrow": "Number of columns, or a CSS template, below 48rem.",
            "gap": "Space between cells (default 4 = 1rem).",
            "align": "Vertical alignment of the cells.",
        },
        also=("Span",),
    )
