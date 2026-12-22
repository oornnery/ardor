"""`page`: the whole page of a component.

@docs("actions", "Button")
def button(s):
    yield page("Button", "Triggers an action.", demo(basic, "Default"), demo(sizes, "Sizes"), props={...})
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol, runtime_checkable

import ardor
from ardor import Button, Code, Column, Row, Separator, current_page
from ardor.tree import current_builder

from ..registry import Doc, neighbours
from .demo import Demo, render_demo
from .intro import intro
from .props import props_table
from .style import READING
from .ui_state import DemoUi

IMPORT_WIDTH = 70  # characters of names that fit on the import line


@runtime_checkable
class _ShowcaseState(Protocol):
    ui: DemoUi


def _pager_button(doc: Doc | None, icon: str, side: str):
    key = f"pager-{side}"
    if doc is None:
        return Row(key=key)
    if side == "left":
        return Button(doc.name, variant="outline", icon=icon, to=doc.slug, key=key)
    return Button(doc.name, variant="outline", icon_right=icon, to=doc.slug, key=key)


def pager(slug: str):
    """The previous and next page buttons."""
    before, after = neighbours(slug)
    with Row(justify="between", key="pager"):
        yield _pager_button(before, "chevron-left", "left")
        yield _pager_button(after, "chevron-right", "right")


def import_line(name: str, also: tuple[str, ...]) -> str:
    """`from ardor import A, B`; one name per line, as ruff formats, when the line is long."""
    parts = [n for n in (name, *also) if hasattr(ardor, n)]  # a page that is a whole demo has no name of its own
    names = ", ".join(parts)
    if len(names) > IMPORT_WIDTH:
        names = "(\n" + "".join(f"    {n},\n" for n in parts) + ")"
    return f"from ardor import {names}"


def page(name: str, description: str, *demos: Demo, props: Mapping[str, str] | None = None, also: tuple[str, ...] = ()):
    """The page of a component: title, description, import, the demos, the props table and previous/next.

    `also=("ItemGroup",)` adds parts to the import. `props` maps a parameter to its description; the type and
    default come from the signature.
    """
    state = current_builder().state
    if not isinstance(state, _ShowcaseState):
        raise TypeError("a showcase page needs the showcase state (with `ui`)")
    ui = state.ui
    with Column(gap=8, css=READING, key=f"page-{current_page()}"):
        yield from intro(name, description)
        if ui.show_import:
            yield Code(import_line(name, also), lang="python", key="import")
        for d in demos:
            yield render_demo(d, ui, state)
        if props and ui.show_props:
            yield props_table(name, props)
        yield Separator()
        yield pager(current_page())
