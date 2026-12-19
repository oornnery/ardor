"""Conteúdo: títulos, cartões, etiquetas, ícones, avisos, progresso, listas visuais...

Texto vindo do Python vai ao JS como prop e é escrito com `textContent`. Só ícones Lucide e o SVG dos
gráficos usam `innerHTML` (dados da lib, com rótulos escapados no Python).
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Sequence
from typing import Any, Literal

from ..effects import go
from ..icons import icon_svg
from ..tree import UNSET, Node
from .markdown import code_block, inline_html, render_markdown

type Handler = Callable[..., Any]
type Tone = Literal["default", "secondary", "outline", "success", "warning", "destructive", "info"]
type AlertTone = Literal["default", "info", "success", "warning", "destructive"]
type ImageFit = Literal["cover", "contain", "fill", "none", "scale-down"]
type AvatarSize = Literal["sm", "md", "lg"] | int | float

# Só esquemas seguros: nada de javascript: ou data: em links.
_SAFE_HREF = re.compile(r"^(?:https?:|mailto:|#|/(?!/)|\.\.?/)", re.IGNORECASE)


class Heading(Node):
    """Título `<h1>`–`<h4>`: `Heading("Galeria", level=2)`."""

    kind = "heading"

    def __init__(self, text: str, level: int = 1, **props: Any) -> None:
        if level not in (1, 2, 3, 4):
            raise ValueError(f"Heading: level deve ser 1 a 4, veio {level!r}")
        super().__init__(text=text, level=level, **props)


class Card(Node):
    """Cartão com `title`/`description` opcionais; filhos vão ao corpo, `CardAction` ao lado do título e
    `CardFooter` ao rodapé. `icon` (Lucide) vem antes do título e `meta` depois, apagado ("20 de 21 prontas")."""

    kind = "card"

    def __init__(
        self,
        *children: Any,
        title: str | None = None,
        description: str | None = None,
        icon: str | None = None,
        meta: str | None = None,
        **props: Any,
    ) -> None:
        super().__init__(
            *children,
            title=title,
            description=description,
            description_html=inline_html(description),
            icon=icon_svg(icon) if icon else None,
            meta=meta,
            **props,
        )


class CardAction(Node):
    """Ações no canto do cabeçalho do `Card` (um link "Logs ›", um botão de ícone)."""

    kind = "card-action"

    def __init__(self, *children: Any, **props: Any) -> None:
        super().__init__(*children, **props)


class CardFooter(Node):
    """Rodapé de `Card`, com ações alinhadas à direita."""

    kind = "card-footer"

    def __init__(self, *children: Any, **props: Any) -> None:
        super().__init__(*children, **props)


class Stat(Node):
    """Número em destaque com rótulo e variação opcional (`delta="+4%"`, `tone="success"`).

    `size="sm"` vira a caixinha compacta de painel; `dot="destructive"` põe um ponto de estado antes do valor.
    """

    kind = "stat"

    def __init__(
        self,
        label: str,
        value: Any = "",
        *,
        delta: str | None = None,
        tone: str | None = None,
        dot: Tone | None = None,
        size: Literal["default", "sm"] = "default",
        **props: Any,
    ) -> None:
        super().__init__(label=label, value=str(value), delta=delta, tone=tone, dot=dot, size=size, **props)


class Badge(Node):
    """Etiqueta curta; `tone` muda a cor. `dot=True` põe um ponto da cor do texto; `dot="success"` escolhe a cor
    (pílula neutra com ponto verde: `Badge("Gravando", tone="outline", dot="success")`)."""

    kind = "badge"

    def __init__(self, text: str = "", *, tone: Tone = "default", dot: bool | Tone = False, **props: Any) -> None:
        super().__init__(text=text, tone=tone, dot=dot or None, **props)


class Icon(Node):
    """Ícone Lucide pelo nome: `Icon("server", size=18)`."""

    kind = "icon"

    def __init__(self, name: str, *, size: int = 16, **props: Any) -> None:
        super().__init__(svg=icon_svg(name), size=int(size), **props)


def _initials(name: str) -> str:
    words = [word for word in name.split() if word]
    if not words:
        return "?"
    if len(words) == 1:
        return words[0][:2].upper()
    return (words[0][0] + words[-1][0]).upper()


class Avatar(Node):
    """Foto (`src`) ou as iniciais de `name` quando não há imagem.

    `size`: "sm", "md" (padrão), "lg" ou um número na escala comum (4 = 1rem), como `width`.
    """

    kind = "avatar"

    def __init__(self, *, src: str | None = None, name: str = "", size: AvatarSize = "md", **props: Any) -> None:
        if isinstance(size, bool) or not (size in ("sm", "md", "lg") or isinstance(size, int | float)):
            raise ValueError(f"Avatar: size é 'sm', 'md', 'lg' ou um número, veio {size!r}")
        super().__init__(src=src, initials=_initials(name), name=name, size=size, **props)


class Image(Node):
    """Imagem local, remota ou `data:`; `fit` é o `object-fit` (cover/contain/...)."""

    kind = "image"

    def __init__(self, src: str, *, alt: str = "", fit: ImageFit = "cover", **props: Any) -> None:
        super().__init__(src=src, alt=alt, fit=fit, **props)


class Link(Node):
    """Link externo (`href`, abre em nova aba) ou interno (`on_click` + `value=`, ou `to="orders"` para uma página)."""

    kind = "link"

    def __init__(
        self,
        text: str = "",
        *,
        href: str | None = None,
        on_click: Handler | None = None,
        value: Any = UNSET,
        to: str | None = None,
        **props: Any,
    ) -> None:
        if to is not None:
            on_click, value = go, to
        if href is not None and not _SAFE_HREF.match(href.strip()):
            raise ValueError(f"Link: href inseguro: {href!r}")
        super().__init__(text=text, href=href, **props)
        self.on("click", on_click, value)


class Kbd(Node):
    """Tecla ou atalho: `Kbd("Ctrl+K")`."""

    kind = "kbd"

    def __init__(self, text: str = "", **props: Any) -> None:
        super().__init__(text=text, **props)


class Code(Node):
    """Bloco de código com botão de copiar. `lang` (python, js, json, bash) liga o destaque de sintaxe.

    `Code("print('oi')", lang="python")`
    """

    kind = "code"

    def __init__(self, text: str = "", *, lang: str = "", **props: Any) -> None:
        super().__init__(text=text, lang=lang or None, html=code_block(text, lang), **props)


class Markdown(Node):
    """Texto em Markdown: títulos `#`–`####`, parágrafos, **negrito**, *itálico*, `código`, blocos ```lang,
    listas `-` e `1.`, links (http, https, mailto), citação `>` e `---`. Todo o resto é texto escapado."""

    kind = "markdown"

    def __init__(self, text: str = "", **props: Any) -> None:
        super().__init__(text=text, html=render_markdown(text), **props)


class Empty(Node):
    """Estado vazio: ícone, título, descrição e ação (filhos)."""

    kind = "empty"

    def __init__(
        self,
        *children: Any,
        icon: str | None = None,
        title: str | None = None,
        description: str | None = None,
        **props: Any,
    ) -> None:
        super().__init__(
            *children,
            icon=icon_svg(icon) if icon else None,
            title=title,
            description=description,
            title_html=inline_html(title),
            description_html=inline_html(description),
            **props,
        )


class Skeleton(Node):
    """Bloco pulsante de carregamento; aceita `width`/`height` na escala comum (4 = 1rem) ou CSS."""

    kind = "skeleton"

    def __init__(self, *, width: int | str | None = None, height: int | str | None = None, **props: Any) -> None:
        super().__init__(width=width, height=height, **props)


class Alert(Node):
    """Aviso fixo na página, com tom e ícone Lucide opcional. `on_close` mostra o botão de fechar."""

    kind = "alert"

    def __init__(
        self,
        title: str | None = None,
        text: str | None = None,
        *,
        tone: AlertTone = "default",
        icon: str | None = None,
        on_close: Handler | None = None,
        close_label: str = "Fechar aviso",
        **props: Any,
    ) -> None:
        super().__init__(
            close_label=close_label,
            title=title,
            text=text,
            title_html=inline_html(title),
            text_html=inline_html(text),
            tone=tone,
            icon=icon_svg(icon) if icon else None,
            **props,
        )
        self.on("close", on_close)


class Progress(Node):
    """Barra de progresso (`<progress>`). `value` de 0 a `max`; `None` = indeterminada.

    `label` é o nome para leitor de tela; `show_value=True` mostra a porcentagem ao lado.
    """

    kind = "progress"

    def __init__(
        self,
        value: float | None = None,
        *,
        max: float = 100,
        label: str | None = None,
        show_value: bool = False,
        **props: Any,
    ) -> None:
        if max <= 0:
            raise ValueError("Progress: max precisa ser positivo")
        if value is not None and not 0 <= value <= max:
            raise ValueError(f"Progress: value precisa estar entre 0 e {max}")
        super().__init__(
            value=value,
            indeterminate=value is None,
            max=float(max),
            label=label,
            show_value=show_value or None,
            **props,
        )


class Spinner(Node):
    """Indicador circular de carregamento (`role=status`)."""

    kind = "spinner"

    def __init__(self, *, label: str = "Carregando", **props: Any) -> None:
        super().__init__(label=label, **props)


def _timeline_entry(item: Sequence[Any]) -> list[str]:
    parts = [str(part) for part in item]
    return [parts[0] if parts else "", parts[1] if len(parts) > 1 else "", parts[2] if len(parts) > 2 else ""]


class Timeline(Node):
    """Eventos em ordem: `items=[(título, texto, horário)]`."""

    kind = "timeline"

    def __init__(self, items: Iterable[tuple[Any, ...]] = (), **props: Any) -> None:
        structured = [_timeline_entry(item) for item in items]
        super().__init__(items=structured, **props)


def _step_entry(step: Any) -> list[str]:
    if isinstance(step, str):
        return [step, ""]
    parts = [str(part) for part in step]
    return [parts[0] if parts else "", parts[1] if len(parts) > 1 else ""]


class Stepper(Node):
    """Passos de um assistente; `current` é o índice ativo (0-based)."""

    kind = "stepper"

    def __init__(self, steps: Iterable[str | tuple[str, ...]] = (), *, current: int = 0, **props: Any) -> None:
        structured = [_step_entry(step) for step in steps]
        super().__init__(steps=structured, current=int(current), **props)
