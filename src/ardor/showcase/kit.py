"""The blocks of a showcase page: `demo` (an example with Preview and Code) and `page` (the whole page).

    @docs("actions", "Button")
    def button(s):
        yield page("Button", "Triggers an action.", demo(basic, "Default"), demo(sizes, "Sizes"), props={...})

The code shown is the body of the demo function itself (`inspect.getsource`), so it never drifts from what runs.
"""

from __future__ import annotations

import ast
import inspect
import textwrap
import types
import typing
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from functools import cache
from typing import Any

import ardor
from ardor import (
    Button,
    Code,
    Column,
    Grid,
    Heading,
    Look,
    Markdown,
    Row,
    Separator,
    State,
    Tabs,
    Text,
    current_page,
    navigate,
    set_theme,
)
from ardor.tree import current_builder

from .registry import Doc, all_slugs, neighbours

READING = {"max-width": "56rem", "width": "100%", "margin": "0 auto"}  # reading width of the page
STAGE = {
    "min-height": "10rem",
    "border": "1px solid var(--border)",
    "border-radius": "var(--radius)",
    "background": "var(--background)",
}
MODES = ("preview", "code")


class DemoUi(State):
    """The state the demos need: the open tab of each one and the showcase preferences."""

    default_tab: str = "preview"
    show_import: bool = True
    show_props: bool = True
    picked: tuple[str, ...] = ()  # "<demo>:<tab>" of the demos the user touched

    def set_tab(self, value: str) -> None:
        demo_id, _, mode = value.rpartition(":")
        if mode not in MODES or not demo_id:
            raise ValueError(f"invalid tab: {value!r}")
        self.picked = (*(p for p in self.picked if not p.startswith(f"{demo_id}:")), value)

    def set_default_tab(self, tab: str) -> None:
        self.default_tab = tab
        self.picked = ()

    def step(self, delta: int) -> None:
        slugs = all_slugs()
        navigate(slugs[(slugs.index(current_page()) + delta) % len(slugs)])

    def previous_page(self) -> None:
        self.step(-1)

    def next_page(self) -> None:
        self.step(1)


def set_app_mode(state: Any, mode: str) -> None:
    """The only way to change the showcase theme: the state `Look` and the window move together.

    It is a loose handler (runs at the root), so the `set_theme` and `ThemeToggle` demos never desync the app."""
    state.look = replace(state.look, mode=mode)
    set_theme(mode)  # ty: ignore[invalid-argument-type]


def reset_look(state: Any) -> None:
    """Resets the app `Look` to the default, keeping the mode (loose handler: runs at the root)."""
    state.look = Look(mode=state.look.mode)


def mode_of(ui: DemoUi, demo_id: str) -> str:
    for entry in reversed(ui.picked):
        picked_id, _, mode = entry.rpartition(":")
        if picked_id == demo_id:
            return mode
    return ui.default_tab


def prose(text: str, *, muted: bool = True, size: str = "sm", **props: Any) -> Markdown:
    """Running text with inline `code` (Markdown), in the color and size of a documentation paragraph."""
    color = "var(--muted-foreground)" if muted else "var(--foreground)"
    return Markdown(text, css={"color": color, "font-size": f"var(--text-{size})"}, **props)


# ---------------------------------------------------------------- demo


@dataclass(frozen=True, slots=True)
class Demo:
    fn: Callable[..., Any]
    title: str | None = None
    description: str | None = None
    width: int | None = None  # rem; without it the preview is as wide as its own content

    @property
    def id(self) -> str:
        return f"{self.fn.__module__.rpartition('.')[2]}.{getattr(self.fn, '__name__', 'demo')}"


def demo(
    fn: Callable[..., Any], title: str | None = None, description: str | None = None, *, width: int | None = None
) -> Demo:
    """An example: `fn(s)` is a small view (with `yield`); the preview draws it and the Code tab shows its body.

    `width=` (in rem) sets the stage width for fields that fill the row."""
    return Demo(fn, title, description, width)


class Dice:
    """Sample data that is always the same: a simple congruential generator, without the `random` module."""

    def __init__(self, seed: int) -> None:
        self.state = seed

    def random(self) -> float:
        self.state = (self.state * 1103515245 + 12345) % 2**31
        return self.state / 2**31

    def randrange(self, stop: int) -> int:
        return int(self.random() * stop)

    def randint(self, low: int, high: int) -> int:
        return low + self.randrange(high - low + 1)

    def uniform(self, low: float, high: float) -> float:
        return low + self.random() * (high - low)

    def choice[T](self, items: Sequence[T]) -> T:
        return items[self.randrange(len(items))]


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


def _demo(d: Demo, ui: DemoUi, state: Any):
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


# ---------------------------------------------------------------- props

_NO_DEFAULT = "—"


def fmt_type(t: Any) -> str:
    """The type of a parameter, readable: `"a" | "b"`, `str | None`, `Handler`."""
    if isinstance(t, typing.TypeAliasType):
        return t.__name__ if t.__name__ == "Handler" else fmt_type(t.__value__)
    origin = typing.get_origin(t)
    args = typing.get_args(t)
    if origin is typing.Literal:
        return " | ".join(f'"{a}"' if isinstance(a, str) else repr(a) for a in args)
    if origin in (typing.Union, types.UnionType):
        return " | ".join(fmt_type(a) for a in args)
    if t is type(None):
        return "None"
    if origin is not None:
        return f"{getattr(origin, '__name__', str(origin))}[{', '.join(fmt_type(a) for a in args)}]"
    return getattr(t, "__name__", str(t))


def fmt_default(p: inspect.Parameter) -> str:
    if p.default is inspect.Parameter.empty:
        return "required"
    if isinstance(p.default, float):
        return f"{p.default:.4g}"  # 16/9 becomes 1.778, not 1.7777777777777777
    if p.default is None or isinstance(p.default, bool | int):
        return str(p.default)
    if isinstance(p.default, str):
        return f'"{p.default}"' if p.default else '""'
    return _NO_DEFAULT  # internal value (UNSET...) or object: nothing useful to show


def props_rows(name: str, props: Mapping[str, str]) -> list[tuple[str, str, str, str]]:
    """(name, type, default, description) of each parameter in `props`, read from the component signature."""
    try:
        params = inspect.signature(getattr(ardor, name), eval_str=True).parameters
    except ValueError, TypeError:  # no readable signature (`raw` is a builtin type): type and default come out empty
        params = {}
    rows = []
    for pname, text in props.items():
        p = params.get(pname)
        rows.append((pname, fmt_type(p.annotation) if p else _NO_DEFAULT, fmt_default(p) if p else _NO_DEFAULT, text))
    return rows


def props_table(name: str, props: Mapping[str, str]):
    columns = "9rem 1.3fr 6rem 2fr"
    with Column(gap=3, key="props"):
        yield Heading("Props", level=2)
        with Column(gap=0, css={"border": "1px solid var(--border)", "border-radius": "var(--radius)"}):
            with Grid(cols=columns, gap=4, pad=3, css={"border-bottom": "1px solid var(--border)"}):
                for head in ("Name", "Type", "Default", "What it does"):
                    yield Text(head, size="xs", weight="medium", muted=True, key=f"h-{head}")
            for i, (pname, ptype, default, text) in enumerate(props_rows(name, props)):
                border = {} if i == len(props) - 1 else {"border-bottom": "1px solid var(--border)"}
                with Grid(cols=columns, gap=4, pad=3, css=border, key=f"p-{pname}"):
                    yield Text(pname, mono=True, size="sm", weight="medium")
                    yield Text(ptype, mono=True, size="xs", muted=True)
                    yield Text(default, mono=True, size="xs", muted=True)
                    yield prose(text, muted=False)


# ---------------------------------------------------------------- page


def _pager(slug: str):
    before, after = neighbours(slug)
    with Row(justify="between", key="pager"):
        yield _pager_button(before, "chevron-left", "left")
        yield _pager_button(after, "chevron-right", "right")


def _pager_button(doc: Doc | None, icon: str, side: str):
    if doc is None:
        return Row(key=f"pager-{side}")
    key = f"pager-{side}"
    if side == "left":
        return Button(doc.name, variant="outline", icon=icon, to=doc.slug, key=key)
    return Button(doc.name, variant="outline", icon_right=icon, to=doc.slug, key=key)


IMPORT_WIDTH = 70  # characters of names that fit on the import line


def page(name: str, description: str, *demos: Demo, props: Mapping[str, str] | None = None, also: tuple[str, ...] = ()):
    """The page of a component: title, description, import, the demos, the props table and previous/next.

    `also=("ItemGroup",)` adds parts to the import. `props` maps a parameter to its description; the type and
    default come from the signature.
    """
    state = current_builder().state
    ui: DemoUi = state.ui  # ty: ignore[missing-attribute]
    parts = [n for n in (name, *also) if hasattr(ardor, n)]  # a page that is a whole demo has no name of its own
    names = ", ".join(parts)
    if len(names) > IMPORT_WIDTH:  # many names: one per line, as ruff formats
        names = "(\n" + "".join(f"    {n},\n" for n in parts) + ")"
    with Column(gap=8, css=READING, key=f"page-{current_page()}"):
        with Column(gap=2, key="intro"):
            yield Heading(name, level=1)
            yield prose(description, size="base")
        if ui.show_import:
            yield Code(f"from ardor import {names}", lang="python", key="import")
        for d in demos:
            yield _demo(d, ui, state)
        if props and ui.show_props:
            yield props_table(name, props)
        yield Separator()
        yield _pager(current_page())
