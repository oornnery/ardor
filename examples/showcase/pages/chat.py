"""Chat: Chat, ChatMessage, ChatInput e os blocos de agente (ChatThinking, ChatTool, ChatSuggestions)."""

from __future__ import annotations

import time

from ardor import (
    Button,
    Chat,
    ChatInput,
    ChatMessage,
    ChatSuggestions,
    ChatThinking,
    ChatTool,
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

SUGGESTIONS = ("O que você sabe fazer?", "Resuma os arquivos anexados", "Explique o Chat do Ardor")
FOLLOW_UPS = ("Mostre um exemplo", "Resuma em uma frase")
THOUGHT = "Vou consultar a documentação do Ardor e depois montar a resposta com um exemplo curto."
THOUGHT_S = 2  # o tempo mostrado em "Pensou por Ns"
TOOL_DELAY_S = 1.2
MAX_ATTACHED = 5

type Msg = tuple[str, str, bool]  # (papel, texto, pensando)
type Turn = tuple[str, str, str, str]  # (papel, texto, raciocínio, fase: think | tool | write | done)


def agent(prompt: str):
    """O agente simulado: pensa (raciocínio aos poucos), chama uma ferramenta e responde em streaming."""
    for word in THOUGHT.split(" "):
        time.sleep(CHUNK_DELAY_S)
        yield "thought", word + " "
    yield "tool", ""
    time.sleep(TOOL_DELAY_S)
    yield "write", ""
    words = REPLY.split(" ")
    for i in range(0, len(words), WORDS_PER_CHUNK):
        time.sleep(CHUNK_DELAY_S)
        yield "text", " ".join(words[i : i + WORDS_PER_CHUNK]) + " "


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
    working: bool = False
    turns: tuple[Turn, ...] = ()
    agent_input: Field = Field()
    files: tuple[tuple[str, int], ...] = ()
    rating: str | None = None
    picked: str = ""
    retries: int = 0
    edited: str = ""
    kept: tuple[str, ...] = ()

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

    def agent_done(self, _result: object = None) -> None:
        self.working = False
        *rest, (role, text, thought, _) = self.turns
        self.turns = (*rest, (role, text, thought, "done"))

    def stop(self) -> None:
        cancel("chat-reply")
        self.busy = False
        *rest, (role, text, _) = self.messages
        self.messages = (*rest, (role, text or "_Resposta interrompida._", False))

    def reset(self) -> None:
        self.messages = self.messages[:1]

    # ---- agente

    def ask(self, text: str) -> None:
        names = ", ".join(name for name, _ in self.files)
        shown = f"{text}\n\n_Anexos: {names}_" if self.files else text
        self.turns = (*self.turns, ("user", shown or "(sem texto)", "", "done"))
        self.agent_input, self.files, self.rating = Field(), (), None
        self._run(text)

    def _run(self, prompt: str) -> None:
        self.turns = (*self.turns, ("assistant", "", "", "think"))
        self.working = True
        background(agent, prompt, on_progress=ChatState.step, on_done=ChatState.agent_done, key="agent")

    def step(self, event: tuple[str, str]) -> None:
        kind, piece = event
        *rest, (role, text, thought, phase) = self.turns
        if kind == "thought":
            thought += piece
        elif kind == "text":
            text += piece
        else:
            phase = kind
        self.turns = (*rest, (role, text, thought, phase))

    def halt(self) -> None:
        cancel("agent")
        self.working = False
        *rest, (role, text, thought, _) = self.turns
        self.turns = (*rest, (role, text or "_Resposta interrompida._", thought, "done"))

    def retry(self) -> None:
        *rest, (_, _, _, _) = self.turns
        prompt = next((t for r, t, *_ in reversed(rest) if r == "user"), "")
        self.turns, self.rating = tuple(rest), None
        self._run(prompt)

    def edit(self, text: str) -> None:
        user = max(i for i, (role, *_) in enumerate(self.turns) if role == "user")
        self.turns, self.rating = self.turns[:user], None
        self.ask(text)

    def rate(self, way: str) -> None:
        self.rating = way

    def attach(self, files: tuple[dict, ...]) -> None:
        self.files = (*self.files, *((f["name"], f["size"]) for f in files))[:MAX_ATTACHED]

    def unattach(self, index: int) -> None:
        self.files = self.files[:index] + self.files[index + 1 :]

    def pick(self, text: str) -> None:
        self.picked = text

    def retried(self) -> None:
        self.retries += 1

    def edited_to(self, text: str) -> None:
        self.edited = text

    def keep(self, files: tuple[dict, ...]) -> None:
        self.kept = tuple(f["name"] for f in files)

    def copy_text(self, text: str) -> None:
        copy(text)
        toast("Copiado")

    def note_send(self, text: str) -> None:
        self.last, self.loading, self.note, self.files = text, True, Field(), ()
        background(wait, 3, on_done=ChatState.note_done, key="chat-note")

    def note_done(self, _result: object = None) -> None:
        self.loading = False

    def note_stop(self) -> None:
        cancel("chat-note")
        self.loading = False


# ---------------------------------------------------------------- Chat


def chat_agent(s):
    a = s.chat
    with Column(gap=3, width="100%"):
        with Chat(height=104, width="100%", empty="Pergunte algo ao agente"):
            if not a.turns:
                yield ChatSuggestions(*SUGGESTIONS, on_pick=ChatState.ask)
            last = len(a.turns) - 1
            for i, (role, text, thought, phase) in enumerate(a.turns):
                if role == "user":
                    yield ChatMessage(text, role="user", on_edit=ChatState.edit if i == last - 1 else None, key=i)
                    continue
                with ChatMessage(
                    text,
                    name=BOT,
                    avatar=True,
                    on_copy=bool(text),
                    on_retry=ChatState.retry if i == last and phase == "done" else None,
                    on_feedback=ChatState.rate if phase == "done" else None,
                    feedback=a.rating if i == last else None,
                    key=i,
                ):
                    yield ChatThinking(
                        thought, pending=phase == "think", duration=None if phase == "think" else THOUGHT_S
                    )
                    if phase != "think":
                        yield ChatTool(
                            "buscar_docs",
                            status="running" if phase == "tool" else "done",
                            input={"consulta": "Chat do Ardor"},
                            output={"resultados": 3} if phase != "tool" else None,
                        )
        if a.turns and not a.working:
            yield ChatSuggestions(*FOLLOW_UPS, on_pick=ChatState.ask)
        yield ChatInput(
            a.agent_input,
            on_submit=ChatState.ask,
            loading=a.working,
            on_stop=ChatState.halt,
            attachments=a.files,
            on_attach=ChatState.attach,
            on_remove=ChatState.unattach,
            placeholder="Escreva, anexe um arquivo ou cole uma imagem",
        )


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


def chat_empty(s):
    with Chat(height=56, width="100%", empty="Como posso ajudar?"):
        yield ChatSuggestions("Resumir um texto", "Explicar um erro", "Escrever um e-mail", on_pick=ChatState.pick)
    yield Text(f"Escolhida: {s.chat.picked}" if s.chat.picked else "Nenhuma sugestão escolhida", tone="muted")


@docs("chat", "Chat")
def chat_page(s):
    yield page(
        "Chat",
        "A conversa: uma área rolável que acompanha o fim quando chega mensagem ou o texto da última cresce. "
        "Se você rolar para cima, ela para de seguir e mostra um botão para voltar ao fim; uma mensagem sua "
        "sempre leva ao fim.",
        demo(
            chat_agent,
            "Agente",
            "Pensa, chama uma ferramenta e responde em streaming. Anexe (clipe, colar imagem ou arrastar), "
            "use as sugestões, copie, dê 👍/👎, tente de novo ou edite sua última mensagem.",
            width=48,
        ),
        demo(
            chat_basic,
            "Conversa",
            "Envie algo: a resposta simulada chega em pedaços, com os três pontos antes, e o botão vira Parar.",
            width=44,
        ),
        demo(chat_empty, "Vazio e sugestões", "`empty=` e um `ChatSuggestions` aparecem sem mensagens.", width=36),
        props={
            "empty": "Texto mostrado enquanto não há mensagens.",
            "height": "Altura da área: número na escala ou CSS.",
            "ChatSuggestions(*textos)": "Chips de sugestão: cada texto vira um botão.",
            "ChatSuggestions on_pick": "Handler que recebe o texto clicado (um dos oferecidos).",
        },
        also=("ChatMessage", "ChatInput", "ChatThinking", "ChatTool", "ChatSuggestions"),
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


def message_ready(s):
    a = s.chat
    with Column(gap=2, width="100%"):
        with Chat(height=64, width="100%"):
            yield ChatMessage("Qual a capital da França?", role="user", on_edit=ChatState.edited_to)
            yield ChatMessage(
                "A capital da França é **Paris**.",
                name=BOT,
                avatar=True,
                on_copy=True,
                on_retry=ChatState.retried,
                on_feedback=ChatState.rate,
                feedback=a.rating,
            )
        yield Text(f"Tentativas: {a.retries} · Feedback: {a.rating or '-'} · Editado: {a.edited or '-'}", tone="muted")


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


def message_blocks():
    with Chat(height=96, width="100%"), ChatMessage("Achei três resultados.", name=BOT, avatar=True):
        yield ChatThinking("Preciso **buscar** na documentação antes de responder.", duration=2.4, open=True)
        yield ChatTool("buscar_docs", status="done", input={"consulta": "chat"}, output={"resultados": 3})
        yield ChatTool("abrir_arquivo", status="error", input="README.md", output="Arquivo não encontrado")
        yield ChatTool("resumir", status="running", input={"itens": 3})


def message_pending():
    with Chat(height=32, width="100%"):
        yield ChatMessage("", pending=True, name=BOT, avatar=True)


@docs("chat", "ChatMessage")
def chat_message_page(s):
    yield page(
        "ChatMessage",
        "Uma mensagem em Markdown. O usuário fica à direita, numa bolha discreta; o assistente à esquerda, sem bolha.",
        demo(message_roles, "Papéis", "`user`, `assistant` e `system`, com nome, avatar e hora.", width=44),
        demo(
            message_ready,
            "Ações prontas",
            "Passe o mouse (ou foque) na mensagem: copiar não passa pelo Python; tentar de novo, 👍/👎 e editar "
            "(só `user`: Enter confirma, Esc cancela) chamam o handler. Na última, ficam sempre visíveis.",
            width=44,
        ),
        demo(message_actions, "Ações soltas", "Os filhos que não são blocos ficam abaixo da mensagem.", width=44),
        demo(
            message_blocks,
            "Raciocínio e ferramentas",
            "`ChatThinking` e `ChatTool` ficam acima do texto; clique para abrir a entrada e a saída.",
            width=44,
        ),
        demo(message_pending, "Pensando", "`pending=True` mostra três pontos animados.", width=30),
        props={
            "text": "O conteúdo, em Markdown (blocos de código têm botão de copiar).",
            "role": "'user', 'assistant' (padrão) ou 'system'.",
            "name": "Nome mostrado acima da mensagem.",
            "avatar": "Uma imagem, ou `True` para as iniciais de `name`.",
            "time": "Hora ou data mostrada ao lado do nome.",
            "pending": "Mostra três pontos animados: a resposta está a caminho.",
            "on_copy": "`True` mostra o botão de copiar o texto (feito na página, sem handler).",
            "on_retry": "Handler (sem dado) do botão de tentar de novo.",
            "on_edit": "Só `role='user'`: handler que recebe o texto novo.",
            "on_feedback": "Handler que recebe 'up' ou 'down'.",
            "feedback": "'up' ou 'down': o polegar marcado agora.",
            "ChatThinking(text)": "Raciocínio recolhível, em Markdown. `open`, `duration` (segundos) e `pending`.",
            "ChatTool(name)": "Chamada de ferramenta. `status` ('running', 'done', 'error'), `input` e `output`.",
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


def input_attach(s):
    with Column(gap=3, width="100%"):
        yield ChatInput(
            s.chat.note,
            on_submit=ChatState.note_send,
            attachments=s.chat.files,
            on_attach=ChatState.attach,
            on_remove=ChatState.unattach,
            placeholder="Anexe com o clipe, cole uma imagem ou arraste um arquivo",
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
        demo(
            input_attach,
            "Anexos",
            "Os anexos viram chips removíveis; enviar vale com o texto vazio. Arrastar arquivo traz o caminho "
            "real só no app nativo.",
            width=36,
        ),
        props={
            "target": "O rascunho: um `Field` do estado (`s.chat.composer`) ou um texto fixo.",
            "on_submit": "Handler que recebe o texto enviado. Guardar e limpar o rascunho é com ele.",
            "placeholder": "Texto de apoio do campo.",
            "disabled": "Desliga o campo e o envio.",
            "loading": "Troca o botão de enviar pelo de parar.",
            "on_stop": "Handler do botão de parar.",
            "attachments": "Lista de nomes ou `(nome, tamanho em bytes)`, mostrada como chips removíveis (até 10).",
            "on_attach": "Handler que recebe os arquivos (nome, tamanho, tipo e, no nativo, caminho). Liga o clipe, "
            "o colar imagem e o soltar arquivo.",
            "on_remove": "Handler que recebe o índice do anexo removido.",
        },
    )
