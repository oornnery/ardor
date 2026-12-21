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

from ardor import Code, Column, Heading, Tabs

from .prose import prose
from .style import STAGE
from .ui_state import DemoUi, mode_of


@dataclass(frozen=True, slots=True)
class Demo:
    fn: Callable[..., Any]
    title: str | None = None
    description: str | None = None
    width: int | None = None  # rem; without it the preview is as wide as its own content

    @property
    def id(self) -> str:
        """`<group>.<function>`: the group is the package that holds the page module."""
        parts = self.fn.__module__.split(".")
        return f"{parts[-2]}.{getattr(self.fn, '__name__', 'demo')}"


def demo(
    fn: Callable[..., Any], title: str | None = None, description: str | None = None, *, width: int | None = None
) -> Demo:
    """An example: `fn(s)` is a small view (with `yield`); the preview draws it and the Code tab shows its body.

    `width=` (in rem) sets the stage width for fields that fill the row."""
    return Demo(fn, title, description, width)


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


def _stage_content(d: Demo, state: Any) -> Any:
    return d.fn(state) if inspect.signature(d.fn).parameters else d.fn()


def _stage(d: Demo, state: Any):
    with Column(align="center", justify="center", gap=4, pad=8, css=STAGE, key=f"stage-{d.id}"):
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
        tabs = [(f"{d.id}:preview", "Preview"), (f"{d.id}:code", "Code")]
        with Tabs(
            value=f"{d.id}:{mode}", tabs=tabs, on_change=DemoUi.set_tab, label=d.title or d.id, key=f"tabs-{d.id}"
        ):
            if mode == "code":
                yield Code(source_of(d.fn), lang="python", key=f"code-{d.id}")
            else:
                yield _stage(d, state)
