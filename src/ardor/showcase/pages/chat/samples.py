"""Sample data of the chat pages: names, models, commands, files, sources and canned answers."""

from __future__ import annotations

BOT = "Assistant"
MODELS = [("sonnet", "Sonnet", "sparkles"), ("haiku", "Haiku", "zap"), ("opus", "Opus", "brain")]
LABEL = {key: label for key, label, _ in MODELS}
EFFORTS = [("low", "Low effort"), ("medium", "Medium effort"), ("high", "High effort")]
COMMANDS = [
    ("clear", "Clear the conversation", "eraser"),
    ("model", "Switch to the next model", "cpu"),
    ("help", "List the commands", "circle-help"),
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

# The assistant page: what the fake model says, what each effort costs.
REPLIES = (
    "The chat now has **model and effort pickers**, `/` commands and `@` files, a context ring, sources and "
    "answer versions.\n\nTool calls can ask for approval before they run.",
    "Short version: pick a model, type `/` or `@`, and watch the status, the caret and the meta line.",
    "Another take: everything above is plain Python in the view, and the page only sends clean events.",
)
DENIED = "Okay, I answered without searching. Allow the tool next time for sources."
TOKENS = {"low": 6_000, "medium": 12_000, "high": 24_000}
SECONDS = {"low": 2.1, "medium": 4.6, "high": 9.3}
PRICE = {"sonnet": 0.000015, "haiku": 0.000004, "opus": 0.00008}  # dollars per token

# The context ring of the input page.
TOTAL = 200_000
STEP = 20_000
