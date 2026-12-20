"""Chat: `Chat`, `ChatMessage`, `ChatInput`, e os blocos de agente `ChatThinking`, `ChatTool` e `ChatSuggestions`."""

from __future__ import annotations

import json
import mimetypes
from pathlib import Path
from typing import Any, Literal

from ..effects import deliver, open_file
from ..tree import Node, bind
from ._validate import _clean_handler, _clean_text
from .content import _initials
from .extras import _accepted
from .form import Handler
from .markdown import render_markdown

type ChatRole = Literal["user", "assistant", "system"]
type ToolStatus = Literal["running", "done", "error"]
_ROLES = ("user", "assistant", "system")
_STATUSES = ("running", "done", "error")
_FEEDBACK = ("up", "down")
_MAX_FILES = 10  # anexos por vez e na lista
_MAX_NAME = 255
_MAX_TYPE = 127
_KILOBYTE = 1024


def _clean_message(data: object, *, allow_empty: bool = False) -> str:
    """O texto enviado: nunca vazio, salvo com anexo (o JS já não manda; vale para quem fala com o transporte)."""
    text = _clean_text(data)
    if not allow_empty and not text.strip():
        raise ValueError("mensagem vazia")
    return text


def _clean_choice(data: object, options: tuple[str, ...]) -> str:
    if not isinstance(data, str) or data not in options:
        raise ValueError(f"uma das opções esperada: {options}")
    return data


def _clean_name(name: object) -> str:
    if not isinstance(name, str) or not name or len(name) > _MAX_NAME:
        raise ValueError(f"nome de arquivo de 1 a {_MAX_NAME} caracteres esperado")
    return name


def _page_name(name: object) -> str:
    """Nome que a página diz ter recebido: nunca um caminho. O do sistema (diálogo, arrasto) vem de `Path.name`."""
    name = _clean_name(name)
    if name in (".", "..") or any(c in name for c in "/\\") or not name.isprintable():
        raise ValueError("nome de arquivo sem barra, sem '..' e sem caractere de controle esperado")
    return name


def _clean_files(data: object) -> tuple[dict[str, Any], ...]:
    """Os arquivos que a página diz ter recebido (colar, soltar): só nome, tamanho e tipo, nunca um caminho."""
    if not isinstance(data, (list, tuple)) or not 0 < len(data) <= _MAX_FILES:
        raise ValueError(f"de 1 a {_MAX_FILES} arquivos esperados")
    files = []
    for item in data:
        if not isinstance(item, dict):
            raise ValueError("arquivo esperado")
        size, kind = item.get("size"), item.get("type", "")
        if isinstance(size, bool) or not isinstance(size, int) or size < 0:
            raise ValueError("tamanho esperado")
        if not isinstance(kind, str) or len(kind) > _MAX_TYPE:
            raise ValueError("tipo esperado")
        files.append({"name": _page_name(item.get("name")), "size": size, "type": kind})
    return tuple(files)


def _file_info(path: str) -> dict[str, Any]:
    """Nome, tamanho, tipo e caminho de um arquivo que o transporte nativo entregou."""
    p = Path(path)
    return {"name": p.name, "size": p.stat().st_size, "type": mimetypes.guess_type(p.name)[0] or "", "path": str(p)}


def _size_text(size: int) -> str:
    if size < _KILOBYTE:
        return f"{size} B"
    if size < _KILOBYTE**2:
        return f"{size // _KILOBYTE} KB"
    return f"{size / _KILOBYTE**2:.1f} MB".replace(".0 ", " ").replace(".", ",")


def _chips(attachments: tuple[Any, ...]) -> list[dict[str, Any]]:
    if len(attachments) > _MAX_FILES:
        raise ValueError(f"ChatInput: no máximo {_MAX_FILES} anexos")
    chips = []
    for item in attachments:
        name, size = (item, None) if isinstance(item, str) else item
        chips.append({"name": _clean_name(name), "size": _size_text(size) if size is not None else None})
    return chips


def _text_or_json(value: Any) -> str | None:
    if value is None or isinstance(value, str):
        return value
    return json.dumps(value, ensure_ascii=False, indent=2, default=str)


class Chat(Node):
    """Conversa rolável: gruda no fim quando chega mensagem ou o texto da última cresce, a menos que o usuário
    tenha rolado para cima (aí aparece um botão para ir ao fim); uma mensagem nova do usuário sempre rola para o
    fim. `empty` é o texto mostrado sem mensagens (junto de um `ChatSuggestions`, se houver).

    `Chat(ChatMessage("Oi", role="user"), ChatMessage("Olá!"), height=60)` ou `with Chat(): yield ChatMessage(...)`."""

    kind = "chat"

    def __init__(self, *messages: Any, empty: str | None = None, **props: Any) -> None:
        super().__init__(*messages, empty=empty, **props)


class ChatMessage(Node):
    """Uma mensagem. `text` é Markdown (código com botão de copiar). O usuário fica à direita, em bolha;
    o assistente à esquerda, sem bolha; `system` é um aviso centralizado.

    `avatar` é uma imagem (`src`) ou `True` para as iniciais de `name`. `pending=True` mostra três pontos
    animados (a resposta está a caminho).

    Os filhos são `ChatThinking` e `ChatTool` (acima do texto) e ações soltas (um `Button` ghost, abaixo).
    Ações prontas, abaixo da mensagem (no hover/foco; sempre visíveis na última): `on_copy=True` copia o texto
    sem ir ao Python; `on_retry` (sem dado); `on_edit` (só `role="user"`: a bolha vira um campo, Enter confirma e
    o handler recebe o texto novo, Esc cancela); `on_feedback` recebe "up" ou "down" e `feedback=` marca o atual."""

    kind = "chat-message"

    def __init__(
        self,
        text: str = "",
        *actions: Any,
        role: ChatRole = "assistant",
        name: str | None = None,
        avatar: str | bool | None = None,
        time: str | None = None,
        pending: bool = False,
        on_copy: bool = False,
        on_retry: Handler | None = None,
        on_edit: Handler | None = None,
        on_feedback: Handler | None = None,
        feedback: Literal["up", "down"] | None = None,
        **props: Any,
    ) -> None:
        if role not in _ROLES:
            raise ValueError(f"ChatMessage: role é 'user', 'assistant' ou 'system', veio {role!r}")
        if on_edit and role != "user":
            raise ValueError("ChatMessage: on_edit só vale para role='user'")
        if feedback is not None and feedback not in _FEEDBACK:
            raise ValueError(f"ChatMessage: feedback é 'up' ou 'down', veio {feedback!r}")
        super().__init__(
            *actions,
            text=text,
            html=render_markdown(text),
            role=role,
            name=name,
            avatar=avatar if isinstance(avatar, str) else None,
            initials=_initials(name or "") if avatar is True else None,
            time=time,
            pending=pending or None,
            copy=on_copy or None,
            retry=bool(on_retry) or None,
            edit=bool(on_edit) or None,
            rate=bool(on_feedback) or None,
            feedback=feedback,
            **props,
        )
        self.on("retry", on_retry)
        self.on("edit", on_edit, clean=_clean_message)
        self.on("feedback", on_feedback, clean=lambda data: _clean_choice(data, _FEEDBACK))


class ChatInput(Node):
    """Campo de envio: cresce até um limite, Enter envia, Shift+Enter quebra a linha; o botão de enviar fica
    desligado com o texto vazio. `loading=True` troca o envio por um botão de parar (`on_stop`).

    `ChatInput(s.composer, on_submit=Chat.send, loading=s.busy, on_stop=Chat.stop)`: `on_submit` recebe o texto;
    guardar e limpar o rascunho é com o handler (o campo se limpa na tela sozinho).

    Anexos: `attachments=` é a lista (nomes, ou `(nome, tamanho em bytes)`) mostrada como chips removíveis acima
    do texto; `on_remove(state, índice)` tira um. Com `on_attach` o campo ganha o botão de clipe (abre o seletor),
    aceita imagem colada e arquivo solto, e o handler recebe uma tupla de dicts `{"name", "size", "type"}` (mais
    `"path"` quando o arquivo veio do diálogo ou do arrasto no modo nativo; imagem colada e arrasto no `--web`
    não têm caminho). Guardar a lista é com o handler. Com anexo, enviar vale mesmo com o texto vazio."""

    kind = "chat-input"

    def __init__(
        self,
        target: Any = "",
        *,
        on_submit: Handler | None = None,
        placeholder: str | None = None,
        disabled: bool | None = None,
        loading: bool = False,
        on_stop: Handler | None = None,
        on_change: Handler | None = None,
        attachments: tuple[Any, ...] | list[Any] = (),
        on_attach: Handler | None = None,
        on_remove: Handler | None = None,
        **props: Any,
    ) -> None:
        current, setter = bind(target, kind="ChatInput")
        chips = _chips(tuple(attachments))
        super().__init__(
            value=str(current),
            placeholder=placeholder,
            disabled=disabled,
            loading=loading or None,
            attachments=chips or None,
            attachable=bool(on_attach) or None,
            **props,
        )
        self.on("change", on_change or _clean_handler(_clean_text, setter))
        self.on("submit", on_submit, clean=lambda data: _clean_message(data, allow_empty=bool(chips)))
        self.on("stop", on_stop)
        self.on("remove", on_remove, clean=lambda data: _clean_index(data, len(chips)))
        if on_attach:
            self._wire_attach(on_attach, disabled)

    def _wire_attach(self, on_attach: Handler, disabled: bool | None) -> None:
        def picked(state: Any, paths: Any) -> None:  # o seletor e o arrasto nativo entregam caminhos
            if files := tuple(_file_info(p) for p in _accepted(paths, ())[:_MAX_FILES]):
                deliver(on_attach, files)

        self.on("attach", on_attach, clean=_clean_files)  # colar e (no --web) soltar: só o que a página sabe
        self.on("pick", lambda state: None if disabled else open_file(picked, multiple=True))
        self.on("drop", lambda state, paths: None if disabled else picked(state, paths))


def _clean_index(data: object, size: int) -> int:
    if isinstance(data, bool) or not isinstance(data, int) or not 0 <= data < size:
        raise ValueError("índice de anexo esperado")
    return data


class ChatThinking(Node):
    """Bloco recolhível com o raciocínio do agente, dentro de um `ChatMessage`. `text` é Markdown; abre sozinho
    com `open=True`. Com `pending=True` o título é "Pensando…" animado; senão "Pensou por Ns" (`duration` em
    segundos) ou só "Pensamento"."""

    kind = "chat-thinking"

    def __init__(
        self, text: str = "", *, open: bool = False, duration: float | None = None, pending: bool = False, **props: Any
    ) -> None:
        if duration is not None and (isinstance(duration, bool) or not duration >= 0):
            raise ValueError("ChatThinking: duration é um número de segundos, 0 ou mais")
        super().__init__(
            html=render_markdown(text), open=open or None, duration=duration, pending=pending or None, **props
        )


class ChatTool(Node):
    """Uma chamada de ferramenta do agente, dentro de um `ChatMessage`: uma linha com o nome e o ícone do estado
    (`status`: "running", "done" ou "error"), recolhível, com `input` e `output` em blocos de código (texto, ou
    qualquer coisa que vire JSON)."""

    kind = "chat-tool"

    def __init__(
        self,
        name: str,
        *,
        status: ToolStatus = "running",
        input: Any = None,
        output: Any = None,
        **props: Any,
    ) -> None:
        if status not in _STATUSES:
            raise ValueError(f"ChatTool: status é 'running', 'done' ou 'error', veio {status!r}")
        super().__init__(name=name, status=status, input=_text_or_json(input), output=_text_or_json(output), **props)


class ChatSuggestions(Node):
    """Chips de sugestão: clicar emite `on_pick(state, texto)`, sempre um dos oferecidos. Use no estado vazio de
    um `Chat` ou acima do `ChatInput`.

    `ChatSuggestions("Resumir o texto", "Explicar o erro", on_pick=Chat.send)`"""

    kind = "chat-suggestions"

    def __init__(self, *texts: str, on_pick: Handler | None = None, **props: Any) -> None:
        if not all(isinstance(t, str) and t for t in texts):
            raise ValueError("ChatSuggestions: cada sugestão é um texto não vazio")
        super().__init__(items=list(texts), **props)
        self.on("pick", on_pick, clean=lambda data: _clean_choice(data, texts))
