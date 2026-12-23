"""The Assistant page."""

from __future__ import annotations

from ardor import (
    Button,
    Chat,
    ChatInput,
    ChatMessage,
    ChatSources,
    ChatSuggestions,
    ChatThinking,
    ChatTool,
    ChatToolOption,
    ChatUsage,
    Column,
    Row,
    Select,
    Text,
)

from ...components import demo, page
from ...registry import docs
from .samples import BOT, COMMANDS, EFFORTS, FILES, MODELS, PRICE, SOURCES
from .state import AssistantState, Turn

SUGGESTIONS = ("What is new in the chat?", "Compare @README.md with @docs/chat.md")
BASE_USED = 4_200
WINDOW = 200_000


def _status(turn: Turn, a: AssistantState) -> str | bool:
    if turn.phase != "run":
        return False
    return "Searching the web…" if "search" in a.tools else "Reading 3 files…"


def _tool_call(turn: Turn, a: AssistantState):
    waiting = turn.phase == "approve"
    return ChatTool(
        "web_search" if "search" in a.tools else "read_files",
        status="waiting" if waiting else "running" if turn.phase == "run" else "done",
        input={"query": "ardor chat features", "max_results": 3},
        output={"results": len(SOURCES)} if turn.phase in ("write", "done") and turn.allowed else None,
        on_approve=AssistantState.allow if waiting else None,
        on_deny=AssistantState.deny if waiting else None,
    )


def _message(i: int, turn: Turn, last: bool, a: AssistantState):
    text = turn.texts[turn.shown - 1]
    done = turn.phase == "done"
    latest = last and done
    versioned = latest and len(turn.texts) > 1
    with ChatMessage(
        text,
        name=BOT,
        avatar=True,
        pending=_status(turn, a),
        streaming=turn.phase == "write",
        meta=turn.meta if done else (),
        version=(turn.shown, len(turn.texts)) if versioned else None,
        on_version=AssistantState.switch if versioned else None,
        on_copy=bool(text) and done,
        on_retry=AssistantState.retry if latest else None,
        on_feedback=AssistantState.rate if latest else None,
        feedback=turn.rating,
        key=i,
    ):
        yield ChatThinking(turn.thought, pending=turn.phase == "think", duration=None if turn.phase == "think" else 2)
        if turn.phase != "think":
            yield _tool_call(turn, a)
        if done and turn.allowed:
            yield ChatSources(*SOURCES)


TOOLS = (
    ("search", "Search", "globe"),
    ("code", "Code", "code"),
    ("files", "Files", "folder"),
    ("images", "Images", "image"),
)


def _usage(a: AssistantState, used: int):
    """The ring and its popover: the numbers, and what is in the context (the system prompt, files, the tools on)."""
    attached = sorted({f for t in a.turns for f in t.files})
    items = [("System prompt", "4.2k", "file-text"), *((f, None, "paperclip") for f in attached)]
    items += [(label, "on", icon) for key, label, icon in TOOLS if key in a.tools]
    output = sum(t.tokens for t in a.turns)
    return ChatUsage(used, WINDOW, input=BASE_USED, output=output, cache=1_800, cost=used * PRICE[a.model], items=items)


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
            _usage(a, used),
            tools=[ChatToolOption(key, label, icon, key in a.tools) for key, label, icon in TOOLS],
            on_tools=AssistantState.set_tool,
            on_submit=AssistantState.ask,
            loading=a.working,
            on_stop=AssistantState.halt,
            commands=COMMANDS,
            mentions=files,
            on_command=AssistantState.command,
            on_mention_query=AssistantState.search_files,
            placeholder="Ask anything. / for commands, @ for files",
        )


def thread_push(s):
    a = s.assistant
    with Row(align="center", gap=3):
        yield Button(
            "Stop" if a.ticking else "Start",
            icon="square" if a.ticking else "play",
            on_click=AssistantState.tick_toggle,
        )
        yield Text(f"Ticks from a thread: {a.ticks}", muted=True)


@docs("chat", "Assistant")
def chat_assistant_page(s):
    yield page(
        "Assistant",
        "Every LLM chat piece working together on a fake model: pickers, `/` and `@`, the context ring, a status, "
        "a tool that asks for approval, streaming with a caret, sources, meta and answer versions.",
        demo(
            assistant,
            "A whole assistant",
            "Send a message: it thinks, asks to use a tool (Allow or Deny), then streams the answer with "
            "`chat_append` (plain text in the page; the Markdown is drawn once, at the end). Stop cancels the async "
            "handler. Change the model or effort and the meta line changes. Try `/clear`, `/model`, `@README.md`, "
            "retry for a second version, and edit your last message. The Tools menu turns tools on and off; click the "
            "ring to see the tokens, the cost and what is in the context.",
            width=52,
        ),
        demo(
            thread_push,
            "A thread that pushes",
            "A plain `threading.Thread` calls `app.post(AssistantState.tick, n)`: the handler runs on the worker as "
            "if a click had fired it, and the view updates. The same call works from another asyncio loop.",
        ),
        also=("ChatInput", "ChatMessage", "ChatSources", "ChatUsage"),
    )
