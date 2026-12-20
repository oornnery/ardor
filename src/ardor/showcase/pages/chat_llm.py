"""Chat for LLMs: the demos and props rows of the ChatMessage and ChatInput pages (composer controls, triggers,
usage, meta, status, sources, approval, versions, attachments)."""

from __future__ import annotations

import time

from ardor import (
    Button,
    Chat,
    ChatInput,
    ChatMessage,
    ChatSources,
    ChatTool,
    ChatUsage,
    Column,
    Field,
    Row,
    Select,
    State,
    Text,
    Toggle,
    background,
)
from ardor.components.chat import ToolStatus

from ..kit import demo

BOT = "Assistant"
MODELS = [("sonnet", "Sonnet", "sparkles"), ("haiku", "Haiku", "zap"), ("opus", "Opus", "brain")]
EFFORTS = [("low", "Low effort"), ("medium", "Medium effort"), ("high", "High effort")]
COMMANDS = [
    ("clear", "Clear the conversation", "eraser"),
    ("model", "Switch model", "cpu"),
    ("help", "List commands", "circle-help"),
]
FILES = (
    ("src/app.py", "Application"),
    ("src/state.py", "State"),
    ("README.md", "Readme"),
    ("docs/chat.md", "Chat guide"),
)
SOURCES = (
    ("Chat guide", "https://example.com/docs/chat"),
    ("Streaming answers", "https://www.example.org/blog/streaming"),
    ("Release notes", "https://example.net/notes"),
)
ANSWERS = ("Paris is the capital of France.", "It is **Paris**, on the Seine.", "The capital is Paris (since 987).")
TOTAL = 200_000
STEP = 20_000
CHUNK_DELAY_S = 0.05
STATUS_DELAY_S = 1.5
STREAM_TEXT = "Here is a longer answer that arrives bit by bit, so you can watch the caret blink at its end. "


def _play():
    time.sleep(STATUS_DELAY_S)
    yield "write", ""
    for word in STREAM_TEXT.split(" "):
        time.sleep(CHUNK_DELAY_S)
        yield "text", word + " "


class LlmState(State):
    note: Field = Field()
    note_b: Field = Field()
    note_c: Field = Field()
    model: str = "sonnet"
    effort: str = "medium"
    web: bool = False
    ran: str = ""
    query: str = ""
    used: int = 12_400
    version: int = 2
    approval: str = ""
    phase: str = "idle"
    played: str = ""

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
        background(_play, on_progress=LlmState.step, on_done=LlmState.finish, key="llm-play")

    def step(self, event: tuple[str, str]) -> None:
        kind, piece = event
        if kind == "write":
            self.phase = "write"
        else:
            self.played += piece

    def finish(self, _result: object = None) -> None:
        self.phase = "done"


# ---------------------------------------------------------------- ChatMessage demos


def message_meta(s):
    with Chat(height=32, width="100%"):
        yield ChatMessage(
            "Paris is the capital of France.",
            name=BOT,
            avatar=True,
            meta=["Sonnet", ("coins", "1.2k tokens"), ("timer", "3.4s"), "$0.004"],
        )


def message_status(s):
    a = s.llm
    with Column(gap=2, width="100%"):
        with Chat(height=36, width="100%"):
            if a.phase == "status":
                yield ChatMessage("", pending="Searching the web…", name=BOT, avatar=True)
            else:
                yield ChatMessage(
                    a.played or "Press Play to see a status, then a streamed answer.",
                    name=BOT,
                    avatar=True,
                    streaming=a.phase == "write",
                )
        yield Button(
            "Play", variant="outline", size="sm", on_click=LlmState.play, disabled=a.phase in ("status", "write")
        )


def message_sources(s):
    with Chat(height=40, width="100%"):
        yield ChatMessage(
            "Streaming keeps the chat responsive [1], and the caret shows it is still going [2].",
            ChatSources(*SOURCES),
            name=BOT,
            avatar=True,
            meta=["Haiku", "0.8s"],
        )


def message_versions(s):
    a = s.llm
    with Column(gap=2, width="100%"):
        with Chat(height=32, width="100%"):
            yield ChatMessage(
                ANSWERS[a.version - 1],
                name=BOT,
                avatar=True,
                version=(a.version, len(ANSWERS)),
                on_version=LlmState.pick_version,
                on_copy=True,
            )
        yield Text(f"Showing version {a.version} of {len(ANSWERS)}", tone="muted")


def message_attachments(s):
    with Chat(height=36, width="100%"):
        yield ChatMessage("Summarize these two files.", role="user", attachments=["notes.txt", ("report.pdf", 482_000)])


APPROVAL: dict[str, tuple[ToolStatus, str | None, str]] = {  # approval -> (tool status, output, message text)
    "": ("waiting", None, ""),
    "allowed": ("done", "Removed 3 files", "Done: 3 files removed."),
    "denied": ("error", "Denied by the user", "Okay, I left the files alone."),
}


def message_approval(s):
    a = s.llm
    status, output, text = APPROVAL[a.approval]
    waiting = status == "waiting"
    with Column(gap=2, width="100%"):
        with Chat(height=68, width="100%"), ChatMessage(text, name=BOT, avatar=True):
            yield ChatTool(
                "delete_files",
                status=status,
                input={"path": "build/", "files": 3},
                output=output,
                on_approve=LlmState.allow if waiting else None,
                on_deny=LlmState.deny if waiting else None,
            )
        yield Button("Ask again", variant="ghost", size="sm", on_click=LlmState.ask_again)


MESSAGE_DEMOS = (
    demo(message_meta, "Meta line", "`meta=` is a muted line under the message: texts, or `(icon, text)`.", width=44),
    demo(
        message_status,
        "Status and caret",
        "`pending=` with a text shimmers one line instead of the dots; `streaming=True` blinks a caret at the end "
        "while the text grows.",
        width=44,
    ),
    demo(
        message_sources,
        "Sources",
        "`ChatSources((title, url), ...)` inside the message: numbered chips with the host. Only http and https open.",
        width=44,
    ),
    demo(message_versions, "Versions", "`version=(current, total)` with `on_version`: the arrows switch.", width=44),
    demo(
        message_attachments,
        "Attachments",
        "`attachments=` shows read-only chips, in the same format as `ChatInput`.",
        width=44,
    ),
    demo(
        message_approval,
        "Tool approval",
        "`ChatTool(status='waiting', on_approve=, on_deny=)` opens on the input with Allow and Deny.",
        width=44,
    ),
)

MESSAGE_PROPS = {
    "pending (text)": 'A text instead of `True`: a shimmering status line ("Searching the web…") in place of the dots.',
    "streaming": "`True` shows a blinking caret at the end of the text while it grows (still with reduced motion).",
    "meta": "Muted items under the message, separated by a dot: texts or `(icon, text)`, up to 8.",
    "attachments": "Read-only file chips: names or `(name, size in bytes)`, up to 10.",
    "version": '`(current, total)`: shows "current/total" with arrows beside the actions.',
    "on_version": "Handler that receives the new 1-based number, always between 1 and `total`.",
    "ChatSources(*sources)": "Inside a message: `(title, url)` chips, numbered, with the host. Only http and https.",
    "ChatTool status='waiting'": "Asks for approval: opens on the input with Allow and Deny.",
    "ChatTool on_approve": "Handler (no data) of the Allow button.",
    "ChatTool on_deny": "Handler (no data) of the Deny button.",
}


# ---------------------------------------------------------------- ChatInput demos


def input_controls(s):
    a = s.llm
    with Column(gap=3, width="100%"):
        yield ChatInput(
            a.note,
            Select(LlmState.model, MODELS, size="sm"),
            Select(LlmState.effort, EFFORTS, size="sm"),
            Toggle(LlmState.web, "Search", icon="globe"),
            on_submit=LlmState.sent,
            placeholder="Message",
        )
        yield Text(f"{a.model} · {a.effort} effort · web search {'on' if a.web else 'off'}", tone="muted")


def input_triggers(s):
    a = s.llm
    found = [f for f in FILES if a.query.lower() in f[0].lower()]
    with Column(gap=3, width="100%"):
        yield ChatInput(
            a.note_b,
            commands=COMMANDS,
            mentions=found,
            on_command=LlmState.ran_command,
            on_mention_query=LlmState.search,
            on_submit=LlmState.sent_b,
            placeholder="Type / for commands or @ for files",
        )
        yield Text(f"Command run: {a.ran or '-'} · file search: {a.query or '-'}", tone="muted")


def input_usage(s):
    a = s.llm
    with Column(gap=3, width="100%"):
        yield ChatInput(a.note_c, ChatUsage(a.used, TOTAL), on_submit=LlmState.sent_c, placeholder="Message")
        with Row(gap=2):
            yield Button("Use 20k more", variant="outline", size="sm", on_click=LlmState.more)
            yield Button("Reset", variant="ghost", size="sm", on_click=LlmState.reset_usage)


INPUT_DEMOS = (
    demo(
        input_controls,
        "Controls",
        "Children go in the bottom row, left of Send: a model picker, an effort picker and a toggle here.",
        width=40,
    ),
    demo(
        input_triggers,
        "Commands and mentions",
        "`/` at the start opens the commands, `@` the files; arrows, Enter or Tab pick, Esc closes. The command runs "
        "in Python; the `@` search is sent after a pause and filters the files.",
        width=40,
    ),
    demo(
        input_usage,
        "Context usage",
        "`ChatUsage(used, total)` is a ring with the numbers in its hint; warning from 75%, destructive from 90%.",
        width=40,
    ),
)

INPUT_PROPS = {
    "*controls": "Children shown in the bottom row, left of Send: `Select`, `Toggle`, `ChatUsage`...",
    "commands": "Offered after a `/` at the start: names, `(name, description)` or `(name, description, icon)`.",
    "mentions": "Offered after an `@` at the start or after a space; the same item format as `commands`.",
    "on_command": "Handler that receives the picked command name (one of those offered); the typed token is removed.",
    "on_mention_query": "Handler that receives the text after `@` (after a pause, up to 200 characters). Update "
    "`mentions` with the result: the page then shows the list as it is.",
    "ChatUsage(used, total)": 'Ring with the hint "12.4k of 200k tokens (6%)". `label` replaces "tokens".',
}
