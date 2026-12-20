"""Chat: Chat, ChatMessage, ChatInput and the agent blocks (ChatThinking, ChatTool, ChatSuggestions)."""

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
from .chat_llm import INPUT_DEMOS, INPUT_PROPS, MESSAGE_DEMOS, MESSAGE_PROPS

BOT = "Assistant"
REPLY = (
    "Sure! Here is an example in **Python**:\n\n"
    "```python\nfrom ardor import Chat, ChatMessage\n\n"
    'with Chat():\n    yield ChatMessage("Hi", role="user")\n```\n\n'
    "The text arrives bit by bit and the chat follows the end, unless you scroll up."
)
WORDS_PER_CHUNK = 2
CHUNK_DELAY_S = 0.06
THINK_DELAY_S = 0.8

SUGGESTIONS = ("What can you do?", "Summarize the attached files", "Explain the ardor Chat")
FOLLOW_UPS = ("Show an example", "Summarize in one sentence")
THOUGHT = "I will check the ardor docs and then build the answer with a short example."
THOUGHT_S = 2  # the time shown in "Thought for Ns"
TOOL_DELAY_S = 1.2
MAX_ATTACHED = 5

type Msg = tuple[str, str, bool]  # (role, text, thinking)
type Turn = tuple[str, str, str, str]  # (role, text, reasoning, phase: think | tool | write | done)


def agent(prompt: str):
    """The simulated agent: thinks (reasoning bit by bit), calls a tool and answers by streaming."""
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
    """A simulated answer: first it "thinks", then it delivers the text in chunks."""
    time.sleep(THINK_DELAY_S)
    words = REPLY.split(" ")
    for i in range(0, len(words), WORDS_PER_CHUNK):
        time.sleep(CHUNK_DELAY_S)
        yield " ".join(words[i : i + WORDS_PER_CHUNK]) + " "


def wait(seconds: float) -> None:
    time.sleep(seconds)


class ChatState(State):
    composer: Field = Field()
    messages: tuple[Msg, ...] = (("assistant", "Hello! Ask anything. I answer with **Markdown**.", False),)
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


# ---------------------------------------------------------------- Chat


def chat_agent(s):
    a = s.chat
    with Column(gap=3, width="100%"):
        with Chat(height=104, width="100%", empty="Ask the agent something"):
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
                            "search_docs",
                            status="running" if phase == "tool" else "done",
                            input={"query": "ardor Chat"},
                            output={"results": 3} if phase != "tool" else None,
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
            placeholder="Write, attach a file or paste an image",
        )


def chat_basic(s):
    with Column(gap=3, width="100%"):
        with Chat(height=80, width="100%", empty="No messages yet"):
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
            placeholder="Write a message (Enter sends, Shift+Enter breaks the line)",
        )
        yield Button("Start over", variant="ghost", size="sm", on_click=ChatState.reset)


def chat_empty(s):
    with Chat(height=56, width="100%", empty="How can I help?"):
        yield ChatSuggestions("Summarize a text", "Explain an error", "Write an email", on_pick=ChatState.pick)
    yield Text(f"Picked: {s.chat.picked}" if s.chat.picked else "No suggestion picked", tone="muted")


@docs("chat", "Chat")
def chat_page(s):
    yield page(
        "Chat",
        "The conversation: a scrollable area that follows the end when a message arrives or the last one grows. "
        "If you scroll up, it stops following and shows a button to jump back to the end; a message of yours "
        "always goes to the end.",
        demo(
            chat_agent,
            "Agent",
            "Thinks, calls a tool and answers by streaming. Attach (clip, paste an image or drag), "
            "use the suggestions, copy, give 👍/👎, retry or edit your last message.",
            width=48,
        ),
        demo(
            chat_basic,
            "Conversation",
            "Send something: the simulated answer arrives in chunks, after three dots; the button becomes Stop.",
            width=44,
        ),
        demo(chat_empty, "Empty and suggestions", "`empty=` and a `ChatSuggestions` show with no messages.", width=36),
        props={
            "empty": "Text shown while there are no messages.",
            "height": "Height of the area: a scale number or CSS.",
            "ChatSuggestions(*texts)": "Suggestion chips: each text becomes a button.",
            "ChatSuggestions on_pick": "Handler that receives the clicked text (one of those offered).",
        },
        also=("ChatMessage", "ChatInput", "ChatThinking", "ChatTool", "ChatSuggestions"),
    )


# ---------------------------------------------------------------- ChatMessage


def message_roles(s):
    with Chat(height=96, width="100%"):
        yield ChatMessage("How do I make a list in Python?", role="user", name="You", time="10:02")
        yield ChatMessage(
            'With brackets: `names = ["Ann", "Bea"]`.\n\n- `append` adds\n- `pop` removes the last',
            role="assistant",
            name=BOT,
            avatar=portrait("#6366f1"),
            time="10:02",
        )
        yield ChatMessage("The conversation was archived", role="system")
        yield ChatMessage("Thanks!", role="user")


def message_ready(s):
    a = s.chat
    with Column(gap=2, width="100%"):
        with Chat(height=64, width="100%"):
            yield ChatMessage("What is the capital of France?", role="user", on_edit=ChatState.edited_to)
            yield ChatMessage(
                "The capital of France is **Paris**.",
                name=BOT,
                avatar=True,
                on_copy=True,
                on_retry=ChatState.retried,
                on_feedback=ChatState.rate,
                feedback=a.rating,
            )
        yield Text(f"Retries: {a.retries} · Feedback: {a.rating or '-'} · Edited: {a.edited or '-'}", tone="muted")


def message_actions(s):
    text = "Use `copy(text)` in a handler to put the text on the clipboard."
    with Chat(height=48, width="100%"):
        yield ChatMessage(
            text,
            Button(icon="copy", variant="ghost", size="sm", tooltip="Copy", on_click=ChatState.copy_text, value=text),
            Button(icon="thumbs-up", variant="ghost", size="sm", tooltip="Like"),
            name=BOT,
            avatar=True,
        )


def message_blocks():
    with Chat(height=96, width="100%"), ChatMessage("Found three results.", name=BOT, avatar=True):
        yield ChatThinking("I need to **search** the docs before answering.", duration=2.4, open=True)
        yield ChatTool("search_docs", status="done", input={"query": "chat"}, output={"results": 3})
        yield ChatTool("open_file", status="error", input="README.md", output="File not found")
        yield ChatTool("summarize", status="running", input={"items": 3})


def message_pending():
    with Chat(height=32, width="100%"):
        yield ChatMessage("", pending=True, name=BOT, avatar=True)


def message_plain(s):
    with Chat(height=56, width="100%"):
        yield ChatMessage("Reply with <b>HTML</b> and **stars**, as typed.\nSecond line.", role="user", markdown=False)
        yield ChatMessage("The same text in **Markdown**.\nSecond line.", role="user")


@docs("chat", "ChatMessage")
def chat_message_page(s):
    yield page(
        "ChatMessage",
        "A Markdown message. The user is on the right, in a subtle bubble; the assistant on the left, with none.",
        demo(message_roles, "Roles", "`user`, `assistant` and `system`, with name, avatar and time.", width=44),
        demo(
            message_ready,
            "Ready actions",
            "Hover (or focus) the message: copy does not go through Python; retry, 👍/👎 and edit "
            "(`user` only: Enter confirms, Esc cancels) call the handler. On the last one they are always visible.",
            width=44,
        ),
        demo(message_actions, "Loose actions", "Children that are not blocks go below the message.", width=44),
        demo(
            message_blocks,
            "Reasoning and tools",
            "`ChatThinking` and `ChatTool` sit above the text; click to open the input and output.",
            width=44,
        ),
        demo(message_pending, "Thinking", "`pending=True` shows three animated dots.", width=30),
        demo(message_plain, "Plain text", "`markdown=False` escapes the text and keeps the line breaks.", width=44),
        *MESSAGE_DEMOS,
        props={
            "text": "The content, in Markdown (code blocks have a copy button).",
            "role": "'user', 'assistant' (default) or 'system'.",
            "name": "Name shown above the message.",
            "avatar": "An image, or `True` for the initials of `name`.",
            "time": "Time or date shown beside the name.",
            "pending": "Shows three animated dots: the answer is on its way.",
            "markdown": "`True` (default) reads `text` as Markdown; `False` shows it as plain text.",
            "on_copy": "`True` shows the copy-text button (done in the page, no handler).",
            "on_retry": "Handler (no data) of the retry button.",
            "on_edit": "`role='user'` only: handler that receives the new text.",
            "on_feedback": "Handler that receives 'up' or 'down'.",
            "feedback": "'up' or 'down': the thumb marked now.",
            "ChatThinking(text)": "Collapsible reasoning, in Markdown. `open`, `duration` (seconds) and `pending`.",
            "ChatTool(name)": "Tool call. `status` ('running', 'waiting', 'done', 'error'), `input` and `output`.",
            **MESSAGE_PROPS,
        },
        also=("ChatSources",),
    )


# ---------------------------------------------------------------- ChatInput


def input_basic(s):
    with Column(gap=3, width="100%"):
        yield ChatInput(
            s.chat.note,
            on_submit=ChatState.note_send,
            loading=s.chat.loading,
            on_stop=ChatState.note_stop,
            placeholder="Write and press Enter",
        )
        yield Text(f"Sent: {s.chat.last}" if s.chat.last else "Nothing sent yet", tone="muted")


def input_attach(s):
    with Column(gap=3, width="100%"):
        yield ChatInput(
            s.chat.note,
            on_submit=ChatState.note_send,
            attachments=s.chat.files,
            on_attach=ChatState.attach,
            on_remove=ChatState.unattach,
            placeholder="Attach with the clip, paste an image or drag a file",
        )
        yield Text(f"Sent: {s.chat.last}" if s.chat.last else "Nothing sent yet", tone="muted")


@docs("chat", "ChatInput")
def chat_input_page(s):
    yield page(
        "ChatInput",
        "The send field: grows up to a limit, Enter sends, Shift+Enter breaks the line. "
        "With `loading=True` the send button becomes Stop.",
        demo(
            input_basic,
            "Send and stop",
            "Sending takes 3 seconds; meanwhile the button becomes Stop. Empty text does not send.",
            width=36,
        ),
        demo(
            input_attach,
            "Attachments",
            "Attachments become removable chips; sending works with empty text. Dragging a file brings the real "
            "path only in the native app.",
            width=36,
        ),
        *INPUT_DEMOS,
        props={
            "target": "The draft: a state `Field` (`s.chat.composer`) or a fixed text.",
            "on_submit": "Handler that receives the sent text. Storing and clearing the draft is up to it.",
            "placeholder": "Hint text of the field.",
            "disabled": "Turns off the field and sending.",
            "loading": "Swaps the send button for the stop one.",
            "on_stop": "Handler of the stop button.",
            "attachments": "List of names or `(name, size in bytes)`, shown as removable chips (up to 10).",
            "on_attach": "Handler that receives the files (name, size, type and, in native, path). Wires the clip, "
            "image paste and file drop.",
            "on_remove": "Handler that receives the index of the removed attachment.",
            **INPUT_PROPS,
        },
        also=("ChatUsage",),
    )
