"""Chat: one module per page; importing the package registers the pages."""

from . import (
    assistant,
    chat,
    chat_input,
    chat_message,
)

__all__ = [
    "assistant",
    "chat",
    "chat_input",
    "chat_message",
]
