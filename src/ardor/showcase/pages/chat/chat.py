"""The Chat page."""

from __future__ import annotations

from ardor import Button, Chat, ChatInput, ChatMessage, ChatSuggestions, ChatThinking, ChatTool, Column, Text

from ...components import FRAME, demo, page
from ...registry import docs
from .samples import BOT
from .state import ChatState

SUGGESTIONS = ("What can you do?", "Summarize the attached files", "Explain the ardor Chat")
FOLLOW_UPS = ("Show an example", "Summarize in one sentence")
THOUGHT_S = 2  # the time shown in "Thought for Ns"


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


def chat_flush(s):
    with Column(height=60, width="100%", css=FRAME), Chat(variant="flush", max_width="22rem"):
        yield ChatMessage("Does the column stay in the middle?", role="user")
        yield ChatMessage(
            "Yes: `max_width` caps the messages and centres them, and `flush` leaves the border to the container.",
            name=BOT,
            avatar=True,
        )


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
        demo(
            chat_flush,
            "Flush and narrow column",
            '`variant="flush"` has no border or radius and fills its container; `max_width` caps the message column '
            "and centres it, as chat apps do.",
            width=56,
        ),
        props={
            "empty": "Text shown while there are no messages.",
            "height": "Height of the area: a scale number or CSS.",
            "variant": '`"card"` (default), with a border and rounded corners, or `"flush"`, with neither, filling '
            "its container.",
            "max_width": "Caps the message column and centres it: px, or a CSS length like `48rem`.",
            "ChatSuggestions(*texts)": "Suggestion chips: each text becomes a button.",
            "ChatSuggestions on_pick": "Handler that receives the clicked text (one of those offered).",
        },
        also=("ChatMessage", "ChatInput", "ChatThinking", "ChatTool", "ChatSuggestions"),
    )
