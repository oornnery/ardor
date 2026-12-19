"""Chat: Chat, ChatMessage e ChatInput."""

from __future__ import annotations

import time

from ardor import (
    Button,
    Chat,
    ChatInput,
    ChatMessage,
    Column,
    Field,
    State,
    Text,
    background,
    cancel,
    copy,
    toast,
)

from ..kit import demo, page
from ..registry import docs
from ._media import portrait

BOT = "Assistente"
REPLY = (
    "Claro! Aqui vai um exemplo em **Python**:\n\n"
    "```python\nfrom ardor import Chat, ChatMessage\n\n"
    'with Chat():\n    yield ChatMessage("Oi", role="user")\n```\n\n'
    "O texto chega aos poucos e o chat acompanha o fim, a menos que você role para cima."
)
WORDS_PER_CHUNK = 2
CHUNK_DELAY_S = 0.06
THINK_DELAY_S = 0.8

type Msg = tuple[str, str, bool]  # (papel, texto, pensando)


def stream(prompt: str):
    """Uma resposta simulada: primeiro "pensa", depois entrega o texto em pedaços."""
    time.sleep(THINK_DELAY_S)
    words = REPLY.split(" ")
    for i in range(0, len(words), WORDS_PER_CHUNK):
        time.sleep(CHUNK_DELAY_S)
        yield " ".join(words[i : i + WORDS_PER_CHUNK]) + " "


def wait(seconds: float) -> None:
    time.sleep(seconds)


class ChatState(State):
    composer: Field = Field()
    messages: tuple[Msg, ...] = (("assistant", "Olá! Pergunte qualquer coisa. Eu respondo com **Markdown**.", False),)
    busy: bool = False
    note: Field = Field()
    last: str = ""
    loading: bool = False

    def send(self, text: str) -> None:
        self.messages = (*self.messages, ("user", text, False), ("assistant", "", True))
        self.composer = Field()
        self.busy = True
        background(stream, text, on_progress=ChatState.chunk, on_done=ChatState.done, key="chat-reply")

    def chunk(self, piece: str) -> None:
        *rest, (role, text, _) = self.messages
        self.messages = (*rest, (role, text + piece, False))

    def done(self, _result: object = None) -> None:
        self.busy = False

    def stop(self) -> None:
        cancel("chat-reply")
        self.busy = False
        *rest, (role, text, _) = self.messages
        self.messages = (*rest, (role, text or "_Resposta interrompida._", False))

    def reset(self) -> None:
        self.messages = self.messages[:1]

    def copy_text(self, text: str) -> None:
        copy(text)
        toast("Copiado")

    def note_send(self, text: str) -> None:
        self.last, self.loading, self.note = text, True, Field()
        background(wait, 3, on_done=ChatState.note_done, key="chat-note")

    def note_done(self, _result: object = None) -> None:
        self.loading = False

    def note_stop(self) -> None:
        cancel("chat-note")
        self.loading = False


# ---------------------------------------------------------------- Chat


def chat_basic(s):
    with Column(gap=3, width="100%"):
        with Chat(height=80, width="100%", empty="Nenhuma mensagem ainda"):
            for i, (role, text, pending) in enumerate(s.chat.messages):
                yield ChatMessage(
                    text,
                    role=role,
                    name=BOT if role == "assistant" else None,
                    avatar=True if role == "assistant" else None,
                    pending=pending,
                    key=i,
                )
        yield ChatInput(
            s.chat.composer,
            on_submit=ChatState.send,
            loading=s.chat.busy,
            on_stop=ChatState.stop,
            placeholder="Escreva uma mensagem (Enter envia, Shift+Enter quebra a linha)",
        )
        yield Button("Recomeçar", variant="ghost", size="sm", on_click=ChatState.reset)


def chat_empty():
    yield Chat(height=48, width="100%", empty="Nenhuma mensagem ainda")


@docs("chat", "Chat")
def chat_page(s):
    yield page(
        "Chat",
        "A conversa: uma área rolável que acompanha o fim quando chega mensagem ou o texto da última cresce. "
        "Se você rolar para cima, ela para de seguir até você voltar ao fim.",
        demo(
            chat_basic,
            "Conversa",
            "Envie algo: a resposta simulada chega em pedaços, com os três pontos antes, e o botão vira Parar.",
            width=44,
        ),
        demo(chat_empty, "Vazio", "`empty=` aparece enquanto não há mensagens.", width=30),
        props={
            "empty": "Texto mostrado enquanto não há mensagens.",
            "height": "Altura da área: número na escala ou CSS.",
        },
        also=("ChatMessage", "ChatInput"),
    )


# ---------------------------------------------------------------- ChatMessage


def message_roles(s):
    with Chat(height=96, width="100%"):
        yield ChatMessage("Como faço uma lista em Python?", role="user", name="Você", time="10:02")
        yield ChatMessage(
            'Com colchetes: `nomes = ["Ana", "Bia"]`.\n\n- `append` acrescenta\n- `pop` remove o último',
            role="assistant",
            name=BOT,
            avatar=portrait("#6366f1"),
            time="10:02",
        )
        yield ChatMessage("A conversa foi arquivada", role="system")
        yield ChatMessage("Obrigado!", role="user")


def message_actions(s):
    text = "Use `copy(texto)` num handler para levar o texto à área de transferência."
    with Chat(height=48, width="100%"):
        yield ChatMessage(
            text,
            Button(icon="copy", variant="ghost", size="sm", tooltip="Copiar", on_click=ChatState.copy_text, value=text),
            Button(icon="thumbs-up", variant="ghost", size="sm", tooltip="Gostei"),
            name=BOT,
            avatar=True,
        )


def message_pending():
    with Chat(height=32, width="100%"):
        yield ChatMessage("", pending=True, name=BOT, avatar=True)


@docs("chat", "ChatMessage")
def chat_message_page(s):
    yield page(
        "ChatMessage",
        "Uma mensagem em Markdown. O usuário fica à direita, numa bolha discreta; o assistente à esquerda, sem bolha.",
        demo(message_roles, "Papéis", "`user`, `assistant` e `system`, com nome, avatar e hora.", width=44),
        demo(message_actions, "Ações", "Os filhos ficam abaixo da mensagem.", width=44),
        demo(message_pending, "Pensando", "`pending=True` mostra três pontos animados.", width=30),
        props={
            "text": "O conteúdo, em Markdown (blocos de código têm botão de copiar).",
            "role": "'user', 'assistant' (padrão) ou 'system'.",
            "name": "Nome mostrado acima da mensagem.",
            "avatar": "Uma imagem, ou `True` para as iniciais de `name`.",
            "time": "Hora ou data mostrada ao lado do nome.",
            "pending": "Mostra três pontos animados: a resposta está a caminho.",
        },
    )


# ---------------------------------------------------------------- ChatInput


def input_basic(s):
    with Column(gap=3, width="100%"):
        yield ChatInput(
            s.chat.note,
            on_submit=ChatState.note_send,
            loading=s.chat.loading,
            on_stop=ChatState.note_stop,
            placeholder="Escreva e tecle Enter",
        )
        yield Text(f"Enviado: {s.chat.last}" if s.chat.last else "Nada enviado ainda", tone="muted")


@docs("chat", "ChatInput")
def chat_input_page(s):
    yield page(
        "ChatInput",
        "O campo de envio: cresce até um limite, Enter envia, Shift+Enter quebra a linha. "
        "Com `loading=True` o botão de enviar vira Parar.",
        demo(
            input_basic,
            "Enviar e parar",
            "Enviar leva 3 segundos; nesse tempo o botão vira Parar. Texto vazio não envia.",
            width=36,
        ),
        props={
            "target": "O rascunho: um `Field` do estado (`s.chat.composer`) ou um texto fixo.",
            "on_submit": "Handler que recebe o texto enviado. Guardar e limpar o rascunho é com ele.",
            "placeholder": "Texto de apoio do campo.",
            "disabled": "Desliga o campo e o envio.",
            "loading": "Troca o botão de enviar pelo de parar.",
            "on_stop": "Handler do botão de parar.",
        },
    )
