"""Os blocos de uma página da vitrine: `demo` (um exemplo com Preview e Código) e `page` (a página inteira).

    @docs("actions", "Button")
    def button(s):
        yield page("Button", "Dispara uma ação.", demo(basic, "Padrão"), demo(sizes, "Tamanhos"), props={...})

O código mostrado é o corpo da própria função da demo (`inspect.getsource`), então nunca diverge do que roda.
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

READING = {"max-width": "56rem", "width": "100%", "margin": "0 auto"}  # largura de leitura da página
STAGE = {
    "min-height": "10rem",
    "border": "1px solid var(--border)",
    "border-radius": "var(--radius)",
    "background": "var(--background)",
}
MODES = ("preview", "code")


class DemoUi(State):
    """O que as demos precisam de estado: a aba aberta de cada uma e as preferências da vitrine."""

    default_tab: str = "preview"
    show_import: bool = True
    show_props: bool = True
    picked: tuple[str, ...] = ()  # "<demo>:<aba>" das demos em que o usuário mexeu

    def set_tab(self, value: str) -> None:
        demo_id, _, mode = value.rpartition(":")
        if mode not in MODES or not demo_id:
            raise ValueError(f"aba inválida: {value!r}")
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
    """O único jeito de mudar o tema da vitrine: o `Look` do estado e a janela andam juntos.

    É um handler solto (roda na raiz), para as demos de `set_theme` e `ThemeToggle` não desencontrarem o app."""
    state.look = replace(state.look, mode=mode)
    set_theme(mode)  # ty: ignore[invalid-argument-type]


def reset_look(state: Any) -> None:
    """Volta o `Look` do app ao padrão, mantendo o modo (handler solto: roda na raiz)."""
    state.look = Look(mode=state.look.mode)


def mode_of(ui: DemoUi, demo_id: str) -> str:
    for entry in reversed(ui.picked):
        picked_id, _, mode = entry.rpartition(":")
        if picked_id == demo_id:
            return mode
    return ui.default_tab


def prose(text: str, *, muted: bool = True, size: str = "sm", **props: Any) -> Markdown:
    """Texto corrido com `código` em linha (Markdown), na cor e no tamanho de um parágrafo de documentação."""
    color = "var(--muted-foreground)" if muted else "var(--foreground)"
    return Markdown(text, css={"color": color, "font-size": f"var(--text-{size})"}, **props)


# ---------------------------------------------------------------- demo


@dataclass(frozen=True, slots=True)
class Demo:
    fn: Callable[..., Any]
    title: str | None = None
    description: str | None = None
    width: int | None = None  # rem; sem isso o preview tem a largura do próprio conteúdo

    @property
    def id(self) -> str:
        return f"{self.fn.__module__.rpartition('.')[2]}.{getattr(self.fn, '__name__', 'demo')}"


def demo(
    fn: Callable[..., Any], title: str | None = None, description: str | None = None, *, width: int | None = None
) -> Demo:
    """Um exemplo: `fn(s)` é uma view pequena (com `yield`); o preview a desenha e a aba Código mostra o corpo dela.

    `width=` (em rem) dá largura ao palco para campos que ocupam a linha toda."""
    return Demo(fn, title, description, width)


class Dice:
    """Dados de exemplo sempre iguais: um gerador congruente simples, sem o módulo `random`."""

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
    """O corpo de `fn`: sem o `def`, sem a docstring e sem o recuo."""
    lines, _ = inspect.getsourcelines(fn)
    func = ast.parse(textwrap.dedent("".join(lines))).body[0]
    if not isinstance(func, ast.FunctionDef | ast.AsyncFunctionDef):
        raise TypeError(f"{fn!r} não é uma função")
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
        tabs = [(f"{d.id}:preview", "Preview"), (f"{d.id}:code", "Código")]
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
    """O tipo de um parâmetro, legível: `"a" | "b"`, `str | None`, `Handler`."""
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
        return "obrigatório"
    if isinstance(p.default, float):
        return f"{p.default:.4g}"  # 16/9 vira 1.778, não 1.7777777777777777
    if p.default is None or isinstance(p.default, bool | int):
        return str(p.default)
    if isinstance(p.default, str):
        return f'"{p.default}"' if p.default else '""'
    return _NO_DEFAULT  # valor interno (UNSET...) ou objeto: nada útil para mostrar


def props_rows(name: str, props: Mapping[str, str]) -> list[tuple[str, str, str, str]]:
    """(nome, tipo, padrão, descrição) de cada parâmetro de `props`, lidos da assinatura do componente."""
    try:
        params = inspect.signature(getattr(ardor, name), eval_str=True).parameters
    except ValueError, TypeError:  # sem assinatura legível (`raw` é um tipo embutido): tipo e padrão vêm vazios
        params = {}
    rows = []
    for pname, text in props.items():
        p = params.get(pname)
        rows.append((pname, fmt_type(p.annotation) if p else _NO_DEFAULT, fmt_default(p) if p else _NO_DEFAULT, text))
    return rows


def props_table(name: str, props: Mapping[str, str]):
    columns = "9rem 1.3fr 6rem 2fr"
    with Column(gap=3, key="props"):
        yield Heading("Propriedades", level=2)
        with Column(gap=0, css={"border": "1px solid var(--border)", "border-radius": "var(--radius)"}):
            with Grid(cols=columns, gap=4, pad=3, css={"border-bottom": "1px solid var(--border)"}):
                for head in ("Nome", "Tipo", "Padrão", "O que faz"):
                    yield Text(head, size="xs", weight="medium", muted=True, key=f"h-{head}")
            for i, (pname, ptype, default, text) in enumerate(props_rows(name, props)):
                border = {} if i == len(props) - 1 else {"border-bottom": "1px solid var(--border)"}
                with Grid(cols=columns, gap=4, pad=3, css=border, key=f"p-{pname}"):
                    yield Text(pname, mono=True, size="sm", weight="medium")
                    yield Text(ptype, mono=True, size="xs", muted=True)
                    yield Text(default, mono=True, size="xs", muted=True)
                    yield prose(text, muted=False)


# ---------------------------------------------------------------- página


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


IMPORT_WIDTH = 70  # caracteres de nomes que cabem na linha do import


def page(name: str, description: str, *demos: Demo, props: Mapping[str, str] | None = None, also: tuple[str, ...] = ()):
    """A página de um componente: título, descrição, import, as demos, a tabela de props e anterior/próximo.

    `also=("ItemGroup",)` junta peças ao import. `props` mapeia o parâmetro à descrição; o tipo e o padrão
    vêm da assinatura.
    """
    state = current_builder().state
    ui: DemoUi = state.ui  # ty: ignore[missing-attribute]
    names = ", ".join((name, *also))
    if len(names) > IMPORT_WIDTH:  # muitos nomes: um por linha, como o ruff formata
        names = "(\n" + "".join(f"    {n},\n" for n in (name, *also)) + ")"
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
