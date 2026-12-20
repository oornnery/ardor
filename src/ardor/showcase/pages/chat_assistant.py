"""Assistant: every LLM chat piece together, with a fake model that thinks, asks to use a tool, then streams."""

from __future__ import annotations

import time
from typing import Any, Literal, NamedTuple

from ardor import (
    Chat,
    ChatInput,
    ChatMessage,
    ChatSources,
    ChatSuggestions,
    ChatThinking,
    ChatTool,
    ChatUsage,
    Column,
    Field,
    Select,
    State,
    Toggle,
    background,
    cancel,
)

from ..kit import demo, page
from ..registry import docs
from .chat_llm import FILES, SOURCES

BOT = "Assistant"
MODELS = [("sonnet", "Sonnet", "sparkles"), ("haiku", "Haiku", "zap"), ("opus", "Opus", "brain")]
EFFORTS = [("low", "Low effort"), ("medium", "Medium effort"), ("high", "High effort")]
COMMANDS = [
    ("clear", "Clear the conversation", "eraser"),
    ("model", "Switch to the next model", "cpu"),
    ("help", "List the commands", "circle-help"),
]
SUGGESTIONS = ("What is new in the chat?", "Compare @README.md with @docs/chat.md")
THOUGHT = "The question is about the chat. I will search first, then answer in a few short points."
REPLIES = (
    "The chat now has **model and effort pickers**, `/` commands and `@` files, a context ring, sources and "
    "answer versions.\n\nTool calls can ask for approval before they run.",
    "Short version: pick a model, type `/` or `@`, and watch the status, the caret and the meta line.",
    "Another take: everything above is plain Python in the view, and the page only sends clean events.",
)
DENIED = "Okay, I answered without searching. Allow the tool next time for sources."
CHUNK_DELAY_S = 0.04
TOOL_DELAY_S = 1.2
BASE_USED = 4_200
TOKENS = {"low": 6_000, "medium": 12_000, "high": 24_000}
SECONDS = {"low": 2.1, "medium": 4.6, "high": 9.3}
PRICE = {"sonnet": 0.000015, "haiku": 0.000004, "opus": 0.00008}  # dollars per token
WINDOW = 200_000
LABEL = {key: label for key, label, _ in MODELS}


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


def reason(effort: str):
    for word in THOUGHT.split(" ")[: {"low": 5, "medium": 10, "high": 20}[effort]]:
        time.sleep(CHUNK_DELAY_S)
        yield word + " "


def search() -> None:
    time.sleep(TOOL_DELAY_S)


def answer(text: str):
    words = text.split(" ")
    for i in range(0, len(words), 2):
        time.sleep(CHUNK_DELAY_S)
        yield " ".join(words[i : i + 2]) + " "


class AssistantState(State):
    composer: Field = Field()
    model: str = "sonnet"
    effort: str = "medium"
    web: bool = True
    query: str = ""
    turns: tuple[Turn, ...] = ()
    working: bool = False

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

    def deny(self) -> None:
        self._last(allowed=False)
        self.write()

    def write(self, _result: object = None) -> None:
        last = self.turns[-1]
        text = REPLIES[(len(last.texts) - 1) % len(REPLIES)] if last.allowed else DENIED
        self._last(phase="write", texts=(*last.texts[:-1], ""))
        background(answer, text, on_progress=AssistantState.chunk, on_done=AssistantState.finish, key="llm")

    def chunk(self, piece: str) -> None:
        last = self.turns[-1]
        self._last(texts=(*last.texts[:-1], last.texts[-1] + piece))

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

    def retry(self) -> None:
        last = self.turns[-1]
        self._last(texts=(*last.texts, ""), shown=len(last.texts) + 1, phase="write", allowed=True)
        self.working = True
        self.write()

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


def _message(i: int, turn: Turn, last: bool, a: AssistantState):
    text = turn.texts[turn.shown - 1]
    done = turn.phase == "done"
    status = ("Searching the web…" if a.web else "Reading 3 files…") if turn.phase == "run" else False
    with ChatMessage(
        text,
        name=BOT,
        avatar=True,
        pending=status,
        streaming=turn.phase == "write",
        meta=turn.meta if done else (),
        version=(turn.shown, len(turn.texts)) if last and done and len(turn.texts) > 1 else None,
        on_version=AssistantState.switch if last and done and len(turn.texts) > 1 else None,
        on_copy=bool(text) and done,
        on_retry=AssistantState.retry if last and done else None,
        on_feedback=AssistantState.rate if last and done else None,
        feedback=turn.rating,
        key=i,
    ):
        yield ChatThinking(turn.thought, pending=turn.phase == "think", duration=None if turn.phase == "think" else 2)
        if turn.phase != "think":
            waiting = turn.phase == "approve"
            yield ChatTool(
                "web_search" if a.web else "read_files",
                status="waiting" if waiting else "running" if turn.phase == "run" else "done",
                input={"query": "ardor chat features", "max_results": 3},
                output={"results": len(SOURCES)} if turn.phase in ("write", "done") and turn.allowed else None,
                on_approve=AssistantState.allow if waiting else None,
                on_deny=AssistantState.deny if waiting else None,
            )
        if done and turn.allowed:
            yield ChatSources(*SOURCES)


def assistant(s):
    a = s.assistant
    used = BASE_USED + sum(t.tokens for t in a.turns)
    files = [f for f in FILES if a.query.lower() in f[0].lower()]
    with Column(gap=3, width="100%"):
        with Chat(height=110, width="100%", empty="Ask the assistant"):
            if not a.turns:
                yield ChatSuggestions(*SUGGESTIONS, on_pick=AssistantState.ask)
            for i, turn in enumerate(a.turns):
                if turn.role == "assistant":
                    yield from _message(i, turn, i == len(a.turns) - 1, a)
                else:
                    edits = AssistantState.edit if turn.role == "user" and i == len(a.turns) - 2 else None
                    yield ChatMessage(turn.texts[0], role=turn.role, attachments=turn.files, on_edit=edits, key=i)
        yield ChatInput(
            a.composer,
            Select(AssistantState.model, MODELS, size="sm"),
            Select(AssistantState.effort, EFFORTS, size="sm"),
            Toggle(AssistantState.web, "Search", icon="globe"),
            ChatUsage(used, WINDOW),
            on_submit=AssistantState.ask,
            loading=a.working,
            on_stop=AssistantState.halt,
            commands=COMMANDS,
            mentions=files,
            on_command=AssistantState.command,
            on_mention_query=AssistantState.search_files,
            placeholder="Ask anything. / for commands, @ for files",
        )


@docs("chat", "Assistant")
def chat_assistant_page(s):
    yield page(
        "Assistant",
        "Every LLM chat piece working together on a fake model: pickers, `/` and `@`, the context ring, a status, "
        "a tool that asks for approval, streaming with a caret, sources, meta and answer versions.",
        demo(
            assistant,
            "A whole assistant",
            "Send a message: it thinks, asks to use a tool (Allow or Deny), then streams the answer. Change the model "
            "or effort and the meta line changes. Try `/clear`, `/model`, `@README.md`, retry for a second version, "
            "and edit your last message.",
            width=52,
        ),
        also=("ChatInput", "ChatMessage", "ChatSources", "ChatUsage"),
    )
