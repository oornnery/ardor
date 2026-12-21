"""The ChatInput page."""

from __future__ import annotations

from ardor import Button, ChatInput, ChatToolOption, ChatUsage, Column, Row, Select, Text

from ...components import demo, page
from ...registry import docs
from .samples import EFFORTS, FILES, MODELS, TOTAL
from .state import ChatState, LlmState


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
            read=True,
            placeholder="Attach with the clip, paste an image or drag a file",
        )
        yield Text(f"Sent: {s.chat.last}" if s.chat.last else "Nothing sent yet", tone="muted")


COMMANDS = [
    ("clear", "Clear the conversation", "eraser"),
    ("model", "Switch model", "cpu"),
    ("help", "List commands", "circle-help"),
]


def input_controls(s):
    a = s.llm
    with Column(gap=3, width="100%"):
        yield ChatInput(
            a.note,
            Select(LlmState.model, MODELS, size="sm"),
            Select(LlmState.effort, EFFORTS, size="sm"),
            tools=[ChatToolOption(key, label, icon, key in a.tools) for key, label, icon in TOOLS],
            on_tools=LlmState.set_tool,
            on_submit=LlmState.sent,
            placeholder="Message",
        )
        yield Text(f"{a.model} · {a.effort} effort · tools: {', '.join(a.tools) or 'none'}", tone="muted")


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


def input_queue(s):
    a = s.llm
    with Column(gap=3, width="100%"):
        yield ChatInput(
            a.note_d,
            loading=True,
            queue=True,
            on_submit=LlmState.enqueue,
            on_stop=LlmState.clear_queue,
            placeholder="A run is streaming: send anyway",
        )
        yield Text(f"Queued: {', '.join(a.queued) or '-'}", tone="muted")


def input_usage(s):
    a = s.llm
    with Column(gap=3, width="100%"):
        yield ChatInput(
            a.note_c,
            ChatUsage(
                a.used,
                TOTAL,
                input=a.used - 2_000,
                output=2_000,
                cache=1_500,
                cost=a.used * 0.000003,
                items=[("system.md", "1.2k", "file-text"), ("README.md", "3.4k", "paperclip")],
            ),
            on_submit=LlmState.sent_c,
            placeholder="Message",
        )
        with Row(gap=2):
            yield Button("Use 20k more", variant="outline", size="sm", on_click=LlmState.more)
            yield Button("Reset", variant="ghost", size="sm", on_click=LlmState.reset_usage)


TOOLS = (
    ("search", "Search", "globe"),
    ("code", "Code", "code"),
    ("files", "Files", "folder"),
    ("images", "Images", "image"),
)

INPUT_DEMOS = (
    demo(
        input_controls,
        "Controls",
        "Children go in the bottom row, left of Send: a model picker, an effort picker and, with `tools=`, a Tools "
        "menu of checkable items.",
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
        "`ChatUsage(used, total)` is a ring with the numbers in its hint; warning from 75%, destructive from 90%. "
        "With `input`, `output`, `cache`, `cost` or `items` the ring opens a popover: click it.",
        width=40,
    ),
    demo(
        input_queue,
        "Queue while running",
        "`loading=True, queue=True`: the Stop button shows, and Enter or Send still call `on_submit`.",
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
    "tools": "`ChatToolOption(id, label, icon=None, checked=False)` items of a Tools menu, first among the controls.",
    "on_tools": "Handler `(state, id, checked)` for a tool switched on or off. `tools` and `on_tools` go together.",
    "queue": "With `loading`, keep sending open: Stop shows beside Send, and `on_submit` still runs.",
    "ChatUsage(used, total)": 'Ring with the hint "12.4k of 200k tokens (6%)". `label` replaces "tokens".',
    "ChatUsage(..., input, output, cache, cost, items)": "The ring opens a popover with the numbers and the list "
    "of what is in the context (`name`, `(name, detail)` or `(name, detail, icon)`).",
}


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
            "read": "Under `--web`, upload each attached file to a temp folder so `on_attach` gets a `path`.",
            "max_read": "With `read`, the biggest file accepted, in bytes (5 MB by default).",
            **INPUT_PROPS,
        },
        also=("ChatUsage", "ChatToolOption"),
    )
