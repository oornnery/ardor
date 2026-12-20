"""Peças da moldura de um app: lua do tema, busca do cabeçalho, botão flutuante, atalhos e o painel de aparência."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import fields, replace
from typing import Any

from ..effects import set_theme
from ..icons import icon_svg
from ..theme import ACCENTS, BASES, RADII, SCALES, Look, look_css
from ..tree import UNSET, Node, bind
from ._validate import _clean_handler

type Handler = Callable[..., Any]

MODES = (("light", "Light", "sun"), ("dark", "Dark", "moon"), ("system", "System", "monitor"))
ACCENT_LABELS = {
    "blue": "Blue",
    "violet": "Violet",
    "pink": "Pink",
    "red": "Red",
    "orange": "Orange",
    "yellow": "Yellow",
    "green": "Green",
}
# Rótulos do painel de aparência: o que `Appearance(labels=...)` pode trocar (chave -> texto padrão).
APPEARANCE_LABELS = {
    "title": "Appearance",
    "description": "Applies instantly.",
    "mode": "Mode",
    "base": "Base color",
    "accent": "Accent",
    "radius": "Radius",
    "scale": "Scale",
    "motion": "Animations",
    "motion_description": "Off, takes effect instantly.",
    "default": "Default",
    **{mode: label for mode, label, _ in MODES},
    **ACCENT_LABELS,
}


def _clean_labels(labels: Mapping[str, str] | None) -> dict[str, str]:
    """Junta os rótulos dados aos padrões; chave desconhecida ou valor que não é texto levanta ValueError."""
    labels = {} if labels is None else labels
    if not isinstance(labels, Mapping):
        raise ValueError("Appearance: labels é um dict de texto para texto")
    bad = [k for k in labels if k not in APPEARANCE_LABELS]
    if bad or not all(isinstance(v, str) for v in labels.values()):
        raise ValueError(f"Appearance: labels aceita só textos, nas chaves {', '.join(APPEARANCE_LABELS)}")
    return {**APPEARANCE_LABELS, **labels}


def _theme_mode(mode: Any) -> str:
    """Valida o modo que a página mandou e aplica o tema; o handler do usuário recebe "light" ou "dark"."""
    if mode not in ("light", "dark"):
        raise ValueError("tema esperado: light ou dark")
    set_theme(mode)
    return mode


def _theme_handler(setter: Any) -> Handler:
    def handler(state: Any, mode: Any) -> None:
        _theme_mode(mode)
        if setter is not None:
            setter(state, mode == "dark")

    return handler


class ThemeToggle(Node):
    """A lua (ou sol) que troca claro/escuro, no canto do cabeçalho como nos templates shadcn.

    `ThemeToggle()` não precisa de campo; `ThemeToggle(S.dark)` também grava o campo, para quem lê o tema no State.
    `on_change=S.themed` roda depois de trocar o tema e recebe "light" ou "dark".
    """

    kind = "theme-toggle"

    def __init__(self, target: Any = None, *, on_change: Handler | None = None, **props: Any) -> None:
        _current, setter = bind(target)
        super().__init__(moon=icon_svg("moon"), sun=icon_svg("sun"), **props)
        if on_change is not None:
            self.on("change", on_change, clean=_theme_mode)
        else:
            self.on("change", _theme_handler(setter))


class SearchButton(Node):
    """Campo de busca falso do cabeçalho, com o atalho em chips. Sem `on_click`, abre a `CommandPalette` montada."""

    kind = "search-button"

    def __init__(
        self,
        text: str = "Search...",
        *,
        on_click: Handler | None = None,
        value: Any = UNSET,
        shortcut: str = "ctrl+k",
        **props: Any,
    ) -> None:
        super().__init__(text=text, shortcut=shortcut, search_icon=icon_svg("search"), **props)
        self.on("click", on_click, value)


class Fab(Node):
    """Botão redondo flutuante no canto inferior direito. `label` é o nome lido pelo leitor de tela e a dica."""

    kind = "fab"

    def __init__(
        self, icon: str, label: str, *, on_click: Handler | None = None, value: Any = UNSET, **props: Any
    ) -> None:
        super().__init__(icon=icon_svg(icon), label=label, **props)
        self.on("click", on_click, value)


class Shortcuts(Node):
    """Lista de atalhos em grupos, em duas colunas (ponha dentro de um `Dialog`).

    `Shortcuts({"Geral": [("ctrl+k", "Buscar"), ("ctrl+b", "Recolher a barra")], "Lista": [("up", "Anterior")]})`
    """

    kind = "shortcuts"

    def __init__(self, groups: Mapping[str, Iterable[tuple[str, str]]], **props: Any) -> None:
        data = [{"title": title, "keys": [[keys, text] for keys, text in rows]} for title, rows in groups.items()]
        super().__init__(groups=data, **props)


def _swatch(hue: float, chroma: float) -> str:
    return f"oklch(0.6 {chroma} {hue})"


def _clean_look(data: Any) -> Look:
    """O JS manda a aparência inteira; cada campo precisa ser uma das opções do painel."""
    if not isinstance(data, dict):
        raise ValueError("aparência esperada")
    look = replace(Look(), **{f.name: data[f.name] for f in fields(Look) if f.name in data})
    if (
        look.mode not in {m for m, *_ in MODES}
        or look.base not in BASES
        or (look.accent != "default" and look.accent not in ACCENTS)
        or look.radius not in RADII
        or look.scale not in SCALES
        or not isinstance(look.motion, bool)
    ):
        raise ValueError("aparência fora das opções")
    return look


class Appearance(Node):
    """Painel de aparência (modo, cor base, destaque, raio, escala e animações), como o do shadcn.

    Liga a um campo `Look`: `Popover(Button(icon="moon"), Appearance(S.look))`. Aplica na hora; para guardar
    entre aberturas, salve `state.look` onde preferir. Fica valendo enquanto o painel estiver na árvore.
    `heading=False` tira o título, para pôr o painel num `Card` que já tem o seu.
    `on_change=S.restyle` substitui a gravação no campo e recebe o `Look` já validado.
    `labels={"title": "Appearance", "mode": "Mode"}` traduz os textos do painel (dict parcial; o resto fica em
    português). Chaves: title, description, mode, base, accent, radius, scale, motion, motion_description,
    default, light, dark, system e o nome de cada destaque (blue, violet, pink, red, orange, yellow, green).
    """

    kind = "appearance"

    def __init__(
        self,
        target: Any = None,
        *,
        on_change: Handler | None = None,
        value: Any = UNSET,
        labels: Mapping[str, str] | None = None,
        **props: Any,
    ):
        text = _clean_labels(labels)
        current, setter = bind(target if target is not None else Look(), kind="Appearance")
        look = current if isinstance(current, Look) else Look()
        super().__init__(
            mode=look.mode,
            base=look.base,
            accent=look.accent,
            radius=look.radius,
            scale=look.scale,
            motion=look.motion,
            css=look_css(look),
            labels=text,
            modes=[[m, text[m], icon_svg(icon)] for m, _, icon in MODES],
            bases=[[name, name.capitalize(), _swatch(h, c or 0)] for name, (h, c) in BASES.items()],
            accents=[["default", text["default"], "var(--foreground)"]]
            + [[name, text[name], _swatch(h, 0.2)] for name, h in ACCENTS.items()],
            radii=list(RADII),
            scales=list(SCALES),
            **props,
        )
        if on_change is not None:
            self.on("change", on_change, value, clean=_clean_look)
        else:
            self.on("change", _clean_handler(_clean_look, setter))
