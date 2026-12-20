"""The Outlet page."""

from __future__ import annotations

from ardor import Alert, Code

from ...components import demo, page
from ...registry import docs

OUTLET_SNIPPET = """def layout(s):
    with Row():
        yield Sidebar(...)
        with Column():
            yield Header(...)
            yield Outlet()   # the current page goes here


App(State(), pages={"home": home, "orders": orders}, layout=layout)"""


def outlet_layout(s):
    yield Alert(
        "This page is inside an Outlet",
        "The showcase layout draws the sidebar and the header. `Outlet()` puts the current page here.",
        icon="layout-panel-left",
    )
    yield Code(OUTLET_SNIPPET, lang="python")


@docs("effects", "Outlet")
def outlet_page(s):
    yield page(
        "Outlet",
        "The place of the current page inside the `layout` of `App(pages=..., layout=...)`.",
        demo(
            outlet_layout,
            "Default",
            "Works only in the layout; outside it, `Outlet()` raises an error. See `shell.py` of this showcase.",
            width=34,
        ),
        props={},
    )
