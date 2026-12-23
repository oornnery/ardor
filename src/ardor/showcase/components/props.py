"""`props_table`: the parameters of a component, read from its signature."""

from __future__ import annotations

import inspect
import types
import typing
from collections.abc import Mapping
from functools import cache

import ardor
from ardor import Column, Grid, Heading, Text

from .prose import prose

_NO_DEFAULT = "—"


def fmt_type(t: typing.Any) -> str:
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


BREAK = {"overflow-wrap": "anywhere"}  # a long name or type stays in its cell


@cache
def _parameters(name: str) -> Mapping[str, inspect.Parameter]:
    try:
        return inspect.signature(getattr(ardor, name), eval_str=True).parameters
    except ValueError, TypeError, AttributeError:  # no signature (`raw`, or a page that is no name): empty
        return {}


def props_rows(name: str, props: Mapping[str, str]) -> list[tuple[str, str, str, str]]:
    """(name, type, default, description) of each parameter in `props`, read from the component signature.
    A page with several owners writes `"Owner.param"` (`"notify.title"`) to read it from that one's signature."""
    rows = []
    for pname, text in props.items():
        owner, _, param = pname.rpartition(".")
        p = _parameters(owner or name).get(param or pname)
        rows.append((pname, fmt_type(p.annotation) if p else _NO_DEFAULT, fmt_default(p) if p else _NO_DEFAULT, text))
    return rows


def props_table(name: str, props: Mapping[str, str]):
    columns = "9rem 1.3fr 6rem 2fr"
    narrow = "minmax(0, 1fr) minmax(0, 1.6fr)"  # name and type, then default and text
    with Column(gap=3, key="props"):
        yield Heading("Props", level=2)
        with Column(gap=0, css={"border": "1px solid var(--border)", "border-radius": "var(--radius)"}):
            with Grid(cols=columns, narrow=narrow, gap=4, pad=3, css={"border-bottom": "1px solid var(--border)"}):
                for head in ("Name", "Type", "Default", "What it does"):
                    yield Text(head, size="xs", weight="medium", muted=True, key=f"h-{head}")
            for i, (pname, ptype, default, text) in enumerate(props_rows(name, props)):
                border = {} if i == len(props) - 1 else {"border-bottom": "1px solid var(--border)"}
                with Grid(cols=columns, narrow=narrow, gap=4, pad=3, css=border, key=f"p-{pname}"):
                    yield Text(pname, mono=True, size="sm", weight="medium", css=BREAK)
                    yield Text(ptype, mono=True, size="xs", muted=True, css=BREAK)
                    yield Text(default, mono=True, size="xs", muted=True, css=BREAK)
                    yield prose(text, muted=False)
