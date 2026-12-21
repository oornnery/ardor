"""The chat group state: the three conversations the demos change (agent, message and input, assistant)."""

from __future__ import annotations

from typing import Any, Literal, NamedTuple

from ardor import Field, State, background, cancel, cancellable, chat_append, chat_append_end, copy, toast

from . import ticker
from .models import agent, answer, play, reason, search, stream, wait
from .samples import COMMANDS, DENIED, FILES, LABEL, MODELS, PRICE, REPLIES, SECONDS, STEP, TOKENS, TOTAL

MAX_ATTACHED = 5
type Msg = tuple[str, str, bool]  # (role, text, thinking)
type AgentTurn = tuple[str, str, str, str]  # (role, text, reasoning, phase: think | tool | write | done)


class ChatState(State):
    composer: Field = Field()
    messages: tuple[Msg, ...] = (("assistant", "Hello! Ask anything. I answer with **Markdown**.", False),)
    busy: bool = False
    note: Field = Field()
    last: str = ""
    loading: bool = False
    working: bool = False
    turns: tuple[AgentTurn, ...] = ()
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
        self.messages = (*rest, (role, text or "_Answer interrupted._", False))

    def reset(self) -> None:
        self.messages = self.messages[:1]

    # ---- agent

    def ask(self, text: str) -> None:
        names = ", ".join(name for name, _ in self.files)
        shown = f"{text}\n\n_Attachments: {names}_" if self.files else text
        self.turns = (*self.turns, ("user", shown or "(no text)", "", "done"))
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
        self.turns = (*rest, (role, text or "_Answer interrupted._", thought, "done"))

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
        toast("Copied")

    def note_send(self, text: str) -> None:
        self.last, self.loading, self.note, self.files = text, True, Field(), ()
        background(wait, 3, on_done=ChatState.note_done, key="chat-note")

    def note_done(self, _result: object = None) -> None:
        self.loading = False

    def note_stop(self) -> None:
        cancel("chat-note")
        self.loading = False


class LlmState(State):
    note: Field = Field()
    note_b: Field = Field()
    note_c: Field = Field()
    note_d: Field = Field()
    model: str = "sonnet"
    effort: str = "medium"
    tools: tuple[str, ...] = ()
    queued: tuple[str, ...] = ()
    ran: str = ""
    query: str = ""
    used: int = 12_400
    version: int = 2
    approval: str = ""
    phase: str = "idle"
    played: str = ""

    def set_tool(self, tool: str, on: bool) -> None:
        self.tools = (*(t for t in self.tools if t != tool), *((tool,) if on else ()))

    def enqueue(self, text: str) -> None:
        self.queued = (*self.queued, text)
        self.note_d = Field()

    def clear_queue(self) -> None:
        self.queued = ()

    def ran_command(self, name: str) -> None:
        self.ran = name

    def search(self, text: str) -> None:
        self.query = text

    def more(self) -> None:
        self.used = min(self.used + STEP, TOTAL + STEP)

    def reset_usage(self) -> None:
        self.used = 12_400

    def pick_version(self, number: int) -> None:
        self.version = number

    def allow(self) -> None:
        self.approval = "allowed"

    def deny(self) -> None:
        self.approval = "denied"

    def ask_again(self) -> None:
        self.approval = ""

    def sent(self, _text: str) -> None:
        self.note = Field()

    def sent_b(self, _text: str) -> None:
        self.note_b = Field()

    def sent_c(self, _text: str) -> None:
        self.note_c = Field()

    def play(self) -> None:
        self.phase, self.played = "status", ""
        background(play, on_progress=LlmState.step, on_done=LlmState.finish, key="llm-play")

    def step(self, event: tuple[str, str]) -> None:
        kind, piece = event
        if kind == "write":
            self.phase = "write"
        else:
            self.played += piece

    def finish(self, _result: object = None) -> None:
        self.phase = "done"


class Turn(NamedTuple):
    role: str  # user | assistant | system
    texts: tuple[str, ...] = ("",)  # every version of an answer; the last one grows
    shown: int = 1
    phase: str = "done"  # think | approve | run | write | done
    thought: str = ""
    allowed: bool = True
    meta: tuple[str | tuple[str, str], ...] = ()
    files: tuple[str, ...] = ()
    tokens: int = 0
    rating: Literal["up", "down"] | None = None


class AssistantState(State):
    composer: Field = Field()
    model: str = "sonnet"
    effort: str = "medium"
    tools: tuple[str, ...] = ("search",)
    query: str = ""
    turns: tuple[Turn, ...] = ()
    working: bool = False
    ticks: int = 0
    ticking: bool = False

    def set_tool(self, tool: str, on: bool) -> None:
        self.tools = (*(t for t in self.tools if t != tool), *((tool,) if on else ()))

    def tick_toggle(self) -> None:
        """A plain thread posts into the app with `App.post`; the handler below runs as if a click had fired it."""
        self.ticking = not self.ticking
        if self.ticking:
            ticker.start(AssistantState.tick)
        else:
            ticker.stop()

    def tick(self, n: int) -> None:
        self.ticks = n

    def _last(self, **changes: Any) -> None:
        *rest, last = self.turns
        self.turns = (*rest, last._replace(**changes))

    # ---- sending and the fake model

    def ask(self, text: str) -> None:
        files = tuple(w[1:] for w in text.split() if w[:1] == "@" and w[1:] in dict(FILES))
        self.turns = (*self.turns, Turn("user", (text,), files=files), Turn("assistant", phase="think"))
        self.composer, self.query, self.working = Field(), "", True
        background(reason, self.effort, on_progress=AssistantState.thought, on_done=AssistantState.ask_tool, key="llm")

    def thought(self, piece: str) -> None:
        self._last(thought=self.turns[-1].thought + piece)

    def ask_tool(self, _result: object = None) -> None:
        self._last(phase="approve")

    def allow(self) -> None:
        self._last(phase="run")
        background(search, on_done=AssistantState.write, key="llm")

    async def deny(self) -> None:
        self._last(allowed=False)
        await self.write()

    async def write(self, _result: object = None) -> None:
        """The answer goes to the page with `chat_append`: the State holds the text only when it ends or is stopped."""
        cancellable("llm")  # Stop calls `cancel("llm")`
        last = self.turns[-1]
        text = REPLIES[(len(last.texts) - 1) % len(REPLIES)] if last.allowed else DENIED
        self._last(phase="write", texts=(*last.texts[:-1], ""))
        key, shown = len(self.turns) - 1, ""
        try:
            async for piece in answer(text):
                chat_append(key, piece)
                shown += piece
            self.finish()
        finally:  # also when stopped: keep what was written, once, as the message text
            if shown and self.turns:
                self._last(texts=(*self.turns[-1].texts[:-1], shown))
            chat_append_end(key)

    def finish(self, _result: object = None) -> None:
        tokens = TOKENS[self.effort]
        meta = (
            LABEL[self.model],
            ("coins", f"{tokens:,} tokens"),
            ("timer", f"{SECONDS[self.effort]:.1f}s"),
            f"${tokens * PRICE[self.model]:.3f}",
        )
        self._last(phase="done", meta=meta, tokens=tokens)
        self.working = False

    def halt(self) -> None:
        cancel("llm")
        text = self.turns[-1].texts[-1] or "_Stopped._"
        self._last(phase="done", texts=(*self.turns[-1].texts[:-1], text))
        self.working = False

    # ---- what the person does with an answer

    async def retry(self) -> None:
        last = self.turns[-1]
        self._last(texts=(*last.texts, ""), shown=len(last.texts) + 1, phase="write", allowed=True)
        self.working = True
        await self.write()

    def switch(self, number: int) -> None:
        self._last(shown=number)

    def rate(self, way: Literal["up", "down"]) -> None:
        self._last(rating=None if self.turns[-1].rating == way else way)

    def edit(self, text: str) -> None:
        user = max(i for i, turn in enumerate(self.turns) if turn.role == "user")
        self.turns = self.turns[:user]
        self.ask(text)

    # ---- composer

    def command(self, name: str) -> None:
        if name == "clear":
            self.turns = ()
        elif name == "model":
            keys = [key for key, *_ in MODELS]
            self.model = keys[(keys.index(self.model) + 1) % len(keys)]
        else:
            help_text = "Commands: " + ", ".join(f"/{n}" for n, *_ in COMMANDS)
            self.turns = (*self.turns, Turn("system", (help_text,)))

    def search_files(self, text: str) -> None:
        self.query = text
