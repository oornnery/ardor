"""The ChatMessage page."""

from __future__ import annotations

from ardor import Button, Chat, ChatMessage, ChatSources, ChatThinking, ChatTool, Column, Text
from ardor.components.chat.chat import ToolStatus

from ...components import demo, page
from ...data.media import portrait
from ...registry import docs
from .samples import BOT, SOURCES
from .state import ChatState, LlmState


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


def message_always(s):
    with Chat(height=64, width="100%"):
        for mode in ("hover", "always"):
            yield ChatMessage(
                f'`actions_visible="{mode}"`',
                Button(icon="copy", variant="ghost", size="sm", tooltip="Copy"),
                Button(icon="thumbs-up", variant="ghost", size="sm", tooltip="Like"),
                name=BOT,
                avatar=True,
                actions_visible=mode,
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


ANSWERS = ("Paris is the capital of France.", "It is **Paris**, on the Seine.", "The capital is Paris (since 987).")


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
            message_always,
            "Always visible actions",
            "Loose actions show on hover or focus, like the ready-made ones, and stay on the last message. "
            '`actions_visible="always"` keeps them showing on every message.',
            width=44,
        ),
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
            "actions_visible": "`hover` (default): actions show on hover or focus, and always on the last "
            "message; `always` shows them on every message.",
            "ChatThinking(text)": "Collapsible reasoning, in Markdown. `open`, `duration` (seconds) and `pending`.",
            "ChatTool(name)": "Tool call. `status` ('running', 'waiting', 'done', 'error'), `input` and `output`.",
            **MESSAGE_PROPS,
        },
        also=("ChatSources",),
    )
