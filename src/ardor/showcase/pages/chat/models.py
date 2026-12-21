"""The fake models behind the chat demos: generators `background` runs, each `yield` becoming a progress event."""

from __future__ import annotations

import asyncio
import time

REPLY = (
    "Sure! Here is an example in **Python**:\n\n"
    "```python\nfrom ardor import Chat, ChatMessage\n\n"
    'with Chat():\n    yield ChatMessage("Hi", role="user")\n```\n\n'
    "The text arrives bit by bit and the chat follows the end, unless you scroll up."
)
WORDS_PER_CHUNK = 2
CHUNK_DELAY_S = 0.06
THINK_DELAY_S = 0.8
THOUGHT = "I will check the ardor docs and then build the answer with a short example."
TOOL_DELAY_S = 1.2
ASSISTANT_THOUGHT = "The question is about the chat. I will search first, then answer in a few short points."
ASSISTANT_CHUNK_DELAY_S = 0.04
PLAY_CHUNK_DELAY_S = 0.05
STATUS_DELAY_S = 1.5
STREAM_TEXT = "Here is a longer answer that arrives bit by bit, so you can watch the caret blink at its end. "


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


def reason(effort: str):
    for word in ASSISTANT_THOUGHT.split(" ")[: {"low": 5, "medium": 10, "high": 20}[effort]]:
        time.sleep(ASSISTANT_CHUNK_DELAY_S)
        yield word + " "


def search() -> None:
    time.sleep(TOOL_DELAY_S)


async def answer(text: str):
    """The answer in pieces, for an `async def` handler: it `await`s between them and the handler can be cancelled."""
    words = text.split(" ")
    for i in range(0, len(words), 2):
        await asyncio.sleep(ASSISTANT_CHUNK_DELAY_S)
        yield " ".join(words[i : i + 2]) + " "


def play():
    time.sleep(STATUS_DELAY_S)
    yield "write", ""
    for word in STREAM_TEXT.split(" "):
        time.sleep(PLAY_CHUNK_DELAY_S)
        yield "text", word + " "
