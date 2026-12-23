"""`demo`: one example with a Preview and a Code tab.

    demo(sizes, "Sizes")       # `sizes(s)` is a small view; the Code tab shows its body

The code shown is the body of the demo function itself (`inspect.getsource`), so it never drifts from what runs.
"""

from __future__ import annotations

import ast
import inspect
import textwrap
from collections.abc import Callable
from dataclasses import dataclass
from functools import cache
from typing import Any

import ardor
from ardor import Code, Column, Heading, Row, Tabs

from .prose import prose
from .style import PHONE, ROOMY, SCREEN, STAGE
from .ui_state import DemoUi, mode_of


@dataclass(frozen=True, slots=True)
class Demo:
    fn: Callable[..., Any]
    title: str | None = None
    description: str | None = None
    width: int | None = None  # rem; without it the preview is as wide as its own content
    phone: bool = False  # a third tab draws the same view in a frame as narrow as a phone
    height: int | None = None  # rem; the view is a whole screen and the preview is its window
    parts: tuple[Callable[..., Any], ...] = ()  # the state and the smaller views the Code tab shows with it

    @property
    def id(self) -> str:
        """`<group>.<function>`: the group is the package that holds the page module."""
        parts = self.fn.__module__.split(".")
        return f"{parts[-2]}.{getattr(self.fn, '__name__', 'demo')}"


def demo(
    fn: Callable[..., Any],
    title: str | None = None,
    description: str | None = None,
    *,
    width: int | None = None,
    phone: bool = False,
    height: int | None = None,
    parts: tuple[Callable[..., Any], ...] = (),
) -> Demo:
    """An example: `fn(s)` is a small view (with `yield`); the preview draws it and the Code tab shows its body.

    `width=` (in rem) sets the stage width for fields that fill the row. `phone=True` adds a tab with the same view
    in a frame as wide as a phone. `height=` (in rem) is for a whole screen (an `AppShell`, a `Page`): the preview is a
    window of that height, without the stage around it. `parts=(FeedState, entry_row)` puts those classes and
    functions in the Code tab, before the view, which then shows whole."""
    return Demo(fn, title, description, width, phone, height, parts)


@cache
def source_of(fn: Callable[..., Any]) -> str:
    """The body of `fn`: without the `def`, the docstring and the indent."""
    lines, _ = inspect.getsourcelines(fn)
    func = ast.parse(textwrap.dedent("".join(lines))).body[0]
    if not isinstance(func, ast.FunctionDef | ast.AsyncFunctionDef):
        raise TypeError(f"{fn!r} is not a function")
    body = func.body
    if (
        isinstance(body[0], ast.Expr)
        and isinstance(body[0].value, ast.Constant)
        and isinstance(body[0].value.value, str)
    ):
        body = body[1:]
    return textwrap.dedent("".join(lines[body[0].lineno - 1 : func.end_lineno])).rstrip()


@cache
def code_of(d: Demo) -> str:
    """What the Code tab shows: the body of the view or, with `parts`, the imports, each part and the view, whole."""
    if not d.parts:
        return source_of(d.fn)
    code = "\n\n\n".join(inspect.getsource(part).rstrip() for part in (*d.parts, d.fn))
    used = {node.id for node in ast.walk(ast.parse(code)) if isinstance(node, ast.Name)}
    names = "".join(f"    {name},\n" for name in sorted(used & set(ardor.__all__)))
    typing = "from typing import NamedTuple\n\n" if "NamedTuple" in used else ""
    return f"{typing}from ardor import (\n{names})\n\n\n{code}"


def _stage_content(d: Demo, state: Any) -> Any:
    return d.fn(state) if inspect.signature(d.fn).parameters else d.fn()


def _stage_phone(d: Demo, state: Any):
    with Column(align="center", pad=ROOMY, css=STAGE, key=f"phone-{d.id}"), Column(gap=0, css=PHONE):
        yield _stage_content(d, state)


def _stage(d: Demo, state: Any):
    if d.height:
        with Row(gap=0, height=f"{d.height}rem", width="100%", align="stretch", css=SCREEN, key=f"stage-{d.id}"):
            yield _stage_content(d, state)
        return
    with Column(align="center", justify="center", gap=4, pad=ROOMY, css=STAGE, key=f"stage-{d.id}"):
        if d.width:
            with Column(width="100%", css={"max-width": f"{d.width}rem"}, gap=4):
                yield _stage_content(d, state)
        else:
            yield _stage_content(d, state)


def render_demo(d: Demo, ui: DemoUi, state: Any):
    """The title, the description and the Preview/Code tabs of one demo."""
    mode = mode_of(ui, d.id)
    with Column(gap=3, key=f"demo-{d.id}"):
        if d.title:
            yield Heading(d.title, level=3)
        if d.description:
            yield prose(d.description)
        names = ("Preview", "Phone", "Code") if d.phone else ("Preview", "Code")
        tabs = [(f"{d.id}:{name.lower()}", name) for name in names]
        with Tabs(
            value=f"{d.id}:{mode}", tabs=tabs, on_change=DemoUi.set_tab, label=d.title or d.id, key=f"tabs-{d.id}"
        ):
            if mode == "code":
                yield Code(code_of(d), lang="python", key=f"code-{d.id}")
            elif mode == "phone":
                yield _stage_phone(d, state)
            else:
                yield _stage(d, state)
