"""Conteúdo: títulos, cartões, etiquetas, ícones, avisos, progresso, listas visuais...

Texto vindo do Python vai ao JS como prop e é escrito com `textContent`. Só ícones Lucide e o SVG dos
gráficos usam `innerHTML` (dados da lib, com rótulos escapados no Python).
"""

from __future__ import annotations

import ipaddress
import re
from collections.abc import Callable, Iterable, Mapping
from typing import Any, Literal
from urllib.parse import urlsplit

from ..effects import go
from ..icons import icon_svg
from ..tree import UNSET, Node, bind
from ._validate import _clean_number
from .markdown import code_block, highlight_tokens, inline_html, render_markdown
from .overlay import Tooltip

type Handler = Callable[..., Any]
type Tone = Literal["default", "secondary", "outline", "success", "warning", "destructive", "info"]
type AlertTone = Literal["default", "info", "success", "warning", "destructive"]
type ImageFit = Literal["cover", "contain", "fill", "none", "scale-down"]
type AvatarSize = Literal["sm", "md", "lg"] | int | float

# Só esquemas seguros: nada de javascript: ou data: em links.
_SAFE_HREF = re.compile(r"^(?:https?:|mailto:|#|/(?!/)|\.\.?/)", re.IGNORECASE)


_IMAGE_DATA = re.compile(r"^data:image/(?:png|jpe?g|gif|webp|svg\+xml)[;,]", re.IGNORECASE)


def _inside_host(host: str) -> bool:
    """`localhost` ou IP de loopback, rede privada ou link-local: a página não deve buscar lá por dado alheio."""
    if host.lower() == "localhost" or host.lower().endswith(".localhost"):
        return True
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return False
    return ip.is_loopback or ip.is_private or ip.is_link_local


def _image_src(src: str, who: str) -> str:
    """Confere o `src` de uma imagem: `http(s)` para fora, `data:image/…`, `file:` ou caminho.

    Uma URL vinda de dado não confiável (avatar de perfil, mensagem) não pode fazer a página buscar em
    `localhost` ou na rede interna, nem usar outro esquema. `trusted=True` no componente pula a checagem.
    """
    url = urlsplit(src.strip())
    if len(url.scheme) <= 1 and not src.strip().startswith("//"):  # caminho (ou `C:\…` no Windows)
        return src
    if url.scheme == "file" or _IMAGE_DATA.match(src.strip()):
        return src
    if url.scheme in ("http", "https") and url.hostname and not _inside_host(url.hostname):
        return src
    raise ValueError(f"{who}: src recusado: {src!r} (use trusted=True se o endereço é seu)")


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

    `size`: "sm", "md" (padrão), "lg" ou um número na escala comum (4 = 1rem), como `width`. `src` segue a
    regra do `Image` (nada de `localhost` ou rede interna sem `trusted=True`).
    """

    kind = "avatar"

    def __init__(
        self, *, src: str | None = None, name: str = "", size: AvatarSize = "md", trusted: bool = False, **props: Any
    ) -> None:
        if isinstance(size, bool) or not (size in ("sm", "md", "lg") or isinstance(size, int | float)):
            raise ValueError(f"Avatar: size é 'sm', 'md', 'lg' ou um número, veio {size!r}")
        if src and not trusted:
            _image_src(src, "Avatar")
        super().__init__(src=src, initials=_initials(name), name=name, size=size, **props)


class AvatarGroup(Node):
    """Avatares sobrepostos: `AvatarGroup(Avatar(...), Avatar(...), max=4, size="sm")`.

    Passando de `max`, o resto vira um "+N" com a dica dos nomes. `size` (o do `Avatar`) vale para todos.
    """

    kind = "avatar-group"

    def __init__(self, *avatars: Avatar, max: int = 4, size: AvatarSize | None = None, **props: Any) -> None:
        if isinstance(max, bool) or not isinstance(max, int) or max < 1:
            raise ValueError(f"AvatarGroup: max deve ser um inteiro >= 1, veio {max!r}")
        if not all(isinstance(a, Avatar) for a in avatars):
            raise ValueError("AvatarGroup: os filhos devem ser Avatar")
        if size is not None:
            Avatar(size=size)  # valida o tamanho como o Avatar
            for avatar in avatars:
                avatar.props["size"] = size
        shown, hidden = avatars[:max], avatars[max:]
        children: list[Node] = list(shown)
        if hidden:
            names = ", ".join(a.props["name"] for a in hidden if a.props.get("name"))
            more = Avatar(name=f"+{len(hidden)}", size=size or "md", focusable=bool(names) or None)  # Tab mostra a dica
            children.append(Tooltip(more, names) if names else more)
        super().__init__(*children, **props)


class Image(Node):
    """Imagem local, remota ou `data:`; `fit` é o `object-fit` (cover/contain/...).

    `src` aceita caminho, `file:`, `data:image/…` e `http(s)` para fora. Endereço em `localhost` ou na rede
    interna e outros esquemas levantam `ValueError`, para uma URL vinda de dado alheio não fazer a página
    buscar onde não deve; `trusted=True` libera quando o endereço é seu. A imagem remota vai sem `Referer`.
    """

    kind = "image"

    def __init__(
        self, src: str, *, alt: str = "", fit: ImageFit = "cover", trusted: bool = False, **props: Any
    ) -> None:
        super().__init__(src=src if trusted else _image_src(src, "Image"), alt=alt, fit=fit, **props)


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

    Para uma linguagem que a lib não conhece, mande os tokens já separados: `Code(tokens=[("SELECT", "keyword"),
    (" ", "name"), ("1", "number")])`. Classes: name (sem cor), keyword, string, number, comment, function,
    builtin, decorator, tag, attribute, punctuation. O texto é sempre escapado; classe fora da lista levanta
    `ValueError`. Não vale junto com `text`.
    """

    kind = "code"

    def __init__(
        self,
        text: str = "",
        *,
        lang: str = "",
        tokens: Iterable[tuple[str, str]] | None = None,
        **props: Any,
    ) -> None:
        if tokens is None:
            super().__init__(text=text, lang=lang or None, html=code_block(text, lang), **props)
            return
        if text:
            raise ValueError("Code: use text ou tokens, não os dois")
        tokens = list(tokens)
        body = highlight_tokens(tokens)
        super().__init__(
            text="".join(t[0] for t in tokens), lang=lang or None, html=code_block("", lang, body), **props
        )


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


TIMELINE_TONES = ("success", "warning", "info", "destructive")


def _timeline_entry(item: Any) -> list[Any]:
    """`(título, texto, horário)`, com um 4º item `{"icon":, "tone":}`, ou um dict `{"title":, "text":, "time":,
    "icon":, "tone":}`."""
    if isinstance(item, Mapping):
        parts, opts = [item.get("title", ""), item.get("text", ""), item.get("time", "")], item
    else:
        parts = list(item[:3])
        opts = item[3] if len(item) > 3 else {}
    entry: list[Any] = [str(part) for part in parts] + [""] * (3 - len(parts))
    extra: dict[str, Any] = {}
    if opts.get("icon"):
        extra["icon"] = icon_svg(opts["icon"])
    if opts.get("tone"):
        if opts["tone"] not in TIMELINE_TONES:
            raise ValueError(f"Timeline: tone precisa ser um de {', '.join(TIMELINE_TONES)}")
        extra["tone"] = opts["tone"]
    return [*entry, extra] if extra else entry


class Timeline(Node):
    """Eventos em ordem: `items=[(título, texto, horário)]`. Um 4º item `{"icon": "check", "tone": "success"}`
    (ou um dict com `title`, `text`, `time`, `icon`, `tone`) põe ícone e cor no evento."""

    kind = "timeline"

    def __init__(self, items: Iterable[Any] = (), **props: Any) -> None:
        structured = [_timeline_entry(item) for item in items]
        super().__init__(items=structured, **props)


def _step_entry(step: Any) -> list[str]:
    if isinstance(step, str):
        return [step, ""]
    parts = [str(part) for part in step]
    return [parts[0] if parts else "", parts[1] if len(parts) > 1 else ""]


class Stepper(Node):
    """Passos de um assistente; `current` é o índice ativo (0-based).

    Com `on_change=` (ou `current` ligado a um campo) os passos viram botões e emitem o índice. `error=` marca
    um passo com erro; `orientation="vertical"` empilha os passos.
    """

    kind = "stepper"

    def __init__(
        self,
        steps: Iterable[str | tuple[str, ...]] = (),
        *,
        current: Any = 0,
        on_change: Handler | None = None,
        orientation: Literal["horizontal", "vertical"] = "horizontal",
        error: int | None = None,
        **props: Any,
    ) -> None:
        if orientation not in ("horizontal", "vertical"):
            raise ValueError("Stepper: orientation é 'horizontal' ou 'vertical'")
        position, setter = bind(current, kind="Stepper")
        structured = [_step_entry(step) for step in steps]
        last = len(structured) - 1
        if error is not None and not 0 <= error <= last:
            raise ValueError(f"Stepper: error precisa ser um índice de 0 a {last}")
        handler = on_change or setter
        super().__init__(
            steps=structured,
            current=int(position),
            error=error,
            orientation=orientation if orientation != "horizontal" else None,
            clickable=handler is not None or None,
            **props,
        )
        self.on("change", handler, clean=lambda data: _clean_number(data, minimum=0, maximum=last, integer=True))
