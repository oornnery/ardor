"""Chat: `Chat` (a conversa), `ChatMessage` (uma mensagem) e `ChatInput` (o campo de envio)."""

from __future__ import annotations

from typing import Any, Literal

from ..tree import Node, bind
from ._validate import _clean_handler, _clean_text
from .content import _initials
from .form import Handler
from .markdown import render_markdown

type ChatRole = Literal["user", "assistant", "system"]
_ROLES = ("user", "assistant", "system")


def _clean_message(data: object) -> str:
    """O texto enviado: nunca vazio (o JS já não manda; isto vale para quem fala direto com o transporte)."""
    text = _clean_text(data)
    if not text.strip():
        raise ValueError("mensagem vazia")
    return text


class Chat(Node):
    """Conversa rolável: gruda no fim quando chega mensagem ou o texto da última cresce, a menos que o usuário
    tenha rolado para cima. `empty` é o texto mostrado sem mensagens.

    `Chat(ChatMessage("Oi", role="user"), ChatMessage("Olá!"), height=60)` ou `with Chat(): yield ChatMessage(...)`."""

    kind = "chat"

    def __init__(self, *messages: Any, empty: str | None = None, **props: Any) -> None:
        super().__init__(*messages, empty=empty, **props)


class ChatMessage(Node):
    """Uma mensagem. `text` é Markdown (código com botão de copiar). O usuário fica à direita, em bolha;
    o assistente à esquerda, sem bolha; `system` é um aviso centralizado.

    `avatar` é uma imagem (`src`) ou `True` para as iniciais de `name`. `pending=True` mostra três pontos
    animados (a resposta está a caminho). Os filhos são ações abaixo da mensagem (ex.: um `Button` ghost)."""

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
        **props: Any,
    ) -> None:
        if role not in _ROLES:
            raise ValueError(f"ChatMessage: role é 'user', 'assistant' ou 'system', veio {role!r}")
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
            **props,
        )


class ChatInput(Node):
    """Campo de envio: cresce até um limite, Enter envia, Shift+Enter quebra a linha; o botão de enviar fica
    desligado com o texto vazio. `loading=True` troca o envio por um botão de parar (`on_stop`).

    `ChatInput(s.composer, on_submit=Chat.send, loading=s.busy, on_stop=Chat.stop)`: `on_submit` recebe o texto;
    guardar e limpar o rascunho é com o handler (o campo se limpa na tela sozinho)."""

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
        **props: Any,
    ) -> None:
        current, setter = bind(target, kind="ChatInput")
        super().__init__(
            value=str(current), placeholder=placeholder, disabled=disabled, loading=loading or None, **props
        )
        self.on("change", on_change or _clean_handler(_clean_text, setter))
        self.on("submit", on_submit, clean=_clean_message)
        self.on("stop", on_stop)
