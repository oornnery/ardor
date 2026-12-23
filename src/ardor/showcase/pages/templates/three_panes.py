"""The Three panes page: explorer, content and inspector."""

from __future__ import annotations

from ardor import (
    Avatar,
    Column,
    DescriptionList,
    Fit,
    Header,
    Heading,
    Page,
    Resizable,
    Row,
    Select,
    Tabs,
    Text,
    TextArea,
    Tree,
    TreeItem,
    lazy,
)

from ...components import demo, page
from ...registry import docs
from .state import Document, PanesState


def explorer(p: PanesState):
    with Page(pad=2):
        yield Tree(
            [
                TreeItem(
                    folder,
                    folder,
                    [TreeItem(d.id, d.title, icon="file-text") for d in p.documents if d.folder == folder],
                    icon="folder",
                )
                for folder in ("Handbook", "Projects")
            ],
            expanded=PanesState.folders,
            selected=p.picked,
            on_pick=PanesState.open,
            variant="flush",
        )


def editor(document: Document):
    with Page(pad=4, gap=3, key=document.id):
        yield Heading(document.title, level=3)
        yield TextArea(
            document.text, on_change=PanesState.write, auto_grow=True, rows=12, aria_label="Text", key="text"
        )


def inspector(document: Document):
    with Page(pad=4, gap=4):
        yield Text("Details", weight="medium")
        statuses = [(name, name) for name in ("Draft", "In review", "Published")]
        yield Select(document.status, statuses, label="Status", on_change=PanesState.set_status)
        with Row(gap=2):
            yield Avatar(name=document.owner, size="sm")
            yield Text(document.owner)
        yield DescriptionList(
            {
                "Folder": document.folder,
                "Words": len(document.text.split()),
                "Characters": len(document.text),
            },
            orientation="vertical",
        )


def side_by_side(p: PanesState, document: Document):
    with Resizable(sizes=PanesState.sizes, minimum=(18, 35, 22), height="100%"):
        yield explorer(p)
        yield editor(document)
        yield inspector(document)


def one_at_a_time(p: PanesState, document: Document):
    panes = [("files", "Files"), ("document", "Document"), ("details", "Details")]
    with Column(gap=0, height="100%"):
        with Column(css={"padding": "0.75rem 1rem", "border-bottom": "1px solid var(--border)"}):
            yield Tabs(value=PanesState.pane, tabs=panes, label="Pane")
        if p.pane == "files":
            yield explorer(p)
        elif p.pane == "document":
            yield editor(document)
        else:
            yield inspector(document)


def three_panes(s):
    p = s.panes
    document = next(d for d in p.documents if d.id == p.picked)
    with Column(gap=0, grow=True):
        yield Header(title="Team documents")
        yield Fit({0: lazy(one_at_a_time, p, document), 640: lazy(side_by_side, p, document)}, grow=True)


@docs("templates", "Three panes")
def three_panes_page(s):
    yield page(
        "Three panes",
        "What there is, what is open and what is known about it. On a phone one pane shows at a time.",
        demo(
            three_panes,
            "Explorer, content and inspector",
            "Drag the dividers; the sizes stay in the state. Picking a file on a phone goes to the document.",
            height=36,
            phone=True,
            parts=(Document, PanesState, explorer, editor, inspector, side_by_side, one_at_a_time),
        ),
        also=("Resizable", "Fit", "Tree", "Tabs", "DescriptionList", "lazy"),
    )
