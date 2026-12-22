"""Effects that talk to a component already on the page, with no `State` and no tree diff.

`send` is the channel: it delivers `(name, data)` to the component with that `key`, whose JS `receive(el, name, data)`
handles it. `terminal_*` and `chat_append` are built on it. Like any effect they only work inside a handler and are
dropped if it raises.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Hashable, Sequence
from typing import TYPE_CHECKING, Any

from .effects import _sink

if TYPE_CHECKING:
    from ..session import Session

PAGE_KEY_MAX = 128  # characters of a component key
TERMINAL_KEY_MAX = PAGE_KEY_MAX
SEND_NAME_MAX = 64  # characters of the name of a `send`
SEND_DATA_MAX = 65_536  # characters of the JSON of one `send`
DELTA_MAX = 65_536  # characters of one `chat_append`


def deliver(session: Session, key: str | int, messages: Sequence[tuple[str, Any]], *, everywhere: bool = True) -> None:
    """Put `(name, data)` messages, in order, in one patch batch for the component with `key` in every window that
    has a view (or only in the window of the event). A key with no component on screen is ignored by the page."""
    patches: list[list[Any]] = [["send", {"key": key, "name": name, "data": data}] for name, data in messages]
    for screen in session.screens.values() if everywhere else (session.screen,):
        if screen.tree is not None:
            screen.transport.send({"op": "patch", "patches": patches})


def _page_key(owner: str, key: Any) -> str | int:
    if isinstance(key, bool) or not isinstance(key, (str, int)) or (isinstance(key, str) and not key):
        raise ValueError(f"{owner}: the key must be a non-empty text or a number, got {key!r}")
    if len(str(key)) > PAGE_KEY_MAX:
        raise ValueError(f"{owner}: the key has more than {PAGE_KEY_MAX} characters")
    return key


def send(key: str | int, name: str, data: Any = None) -> None:
    """Deliver `data` to the component with this `key=`: its JS `receive(el, name, data)` runs. Nothing goes through
    `State` and the tree is not touched, so it suits what changes too fast or too often for a prop (an animation, a
    progress, a chart point).

    `name` is a text of up to `SEND_NAME_MAX` characters; `data` is anything JSON can hold (text, numbers, bool,
    None, lists, dicts with text keys) and its JSON is at most `SEND_DATA_MAX` characters, else `ValueError`. Goes to
    every window that has a view. A key with no component on screen, or a component without `receive`, is ignored
    (in `--dev` the page warns once in the console): the component may simply not be there, and Python never knows.

    Order holds per key: the messages reach the page in the order the handlers ran."""
    _page_key("send", key)
    if not isinstance(name, str) or not 0 < len(name) <= SEND_NAME_MAX:
        raise ValueError(f"send: the name must be a text of 1 to {SEND_NAME_MAX} characters, got {name!r}")
    try:
        size = len(json.dumps(data, allow_nan=False))
    except (TypeError, ValueError) as exc:
        raise ValueError(f"send: data must be JSON (text, numbers, lists, dicts with text keys): {exc}") from None
    if size > SEND_DATA_MAX:
        raise ValueError(f"send: data is {size} characters of JSON, the limit is {SEND_DATA_MAX}")
    _sink("send").actions.append(lambda session: deliver(session, key, [(name, data)]))


# ---------------------------------------------------------------- chat


def chat_append(key: str | int, delta: str) -> None:
    """Append `delta` to the end of the `ChatMessage(key=...)` text, straight in the page: no `State`, no tree diff, no
    Markdown render per token. Use it to stream an answer; the message needs `streaming=True` meanwhile.

    The page shows the tail as plain text: paragraph breaks and line breaks are kept and a fenced code block (```)
    is monospace; nothing else is formatted (bold, lists and links show as typed). The text typed so far is kept in the
    session (the last `STREAM_MAX` characters, per key) so a message that is rebuilt while streaming shows it again.

    When the stream ends, store the whole text in the `State` and call `chat_append_end(key)` in the same handler:
    the page then renders the full Markdown once, and the kept text is dropped. The tail also leaves the page when the
    message gets another `text` or `streaming=False`. `delta` has at most `DELTA_MAX` characters (empty is ignored)."""
    _page_key("chat_append", key)
    if not isinstance(delta, str) or len(delta) > DELTA_MAX:
        raise ValueError(f"chat_append: delta must be a text of up to {DELTA_MAX} characters")
    if delta:
        _sink("chat_append").actions.append(lambda session: session.streams.append(session, key, delta))


def chat_append_end(key: str | int) -> None:
    """End the stream of `ChatMessage(key=...)`: forget the text kept for it and clear the tail in the page. Call it
    when the final text goes to the `State` (and when the stream is cancelled)."""
    _page_key("chat_append_end", key)
    _sink("chat_append_end").actions.append(lambda session: session.streams.end(session, key))


def _stream_replay(key: str | int) -> None:
    """Handler of a streaming message that just appeared: send it the text it missed."""
    _sink("chat_message").actions.append(lambda session: session.streams.replay(session, key))


# ---------------------------------------------------------------- async handlers


def cancellable(key: Hashable) -> None:
    """First line of an `async def` handler: from here `cancel(key)` cancels the handler, like `background(key=)`.
    `asyncio.CancelledError` is raised at the `await` it is waiting on; a `finally:` runs, and what the handler wrote
    to the state until then (also in the `finally:`) is kept, as at any `await`. Starting another handler with the
    same key cancels the first one::

        async def reply(self, text):
            cancellable("reply")
            try:
                async for piece in model.stream(text):
                    chat_append("answer", piece)
            finally:
                self.busy = False
                chat_append_end("answer")

        def stop(self):
            cancel("reply")
    """
    hash(key)
    task = asyncio.current_task()
    if task is None:
        raise RuntimeError("cancellable() only works inside an async def handler")
    _sink("cancellable").actions.append(lambda session: session.track_async(key, task))


# ---------------------------------------------------------------- terminal


def _terminal_key(name: str, key: Any) -> str:
    if not isinstance(key, str) or not 0 < len(key) <= TERMINAL_KEY_MAX:
        raise ValueError(f"{name}: the key must be a text of 1 to {TERMINAL_KEY_MAX} characters, got {key!r}")
    return key


def terminal_write(key: str, data: str | bytes) -> None:
    """Send output to the `Terminal(key)`. It goes straight to the page: no `State`, no tree diff.

    `bytes` are decoded as UTF-8 (bad bytes become U+FFFD; a character split between two writes is kept whole).
    The last 1 MB of output per key is kept in the session and replayed if the terminal is rebuilt (another page,
    a moved `Workspace` doc); a key with no terminal on screen just keeps the output. Like any effect, it is dropped
    if the handler raises. Pattern with a PTY (POSIX; on Windows use ConPTY, e.g. pywinpty, the same way)::

        def reader(fd):                       # runs in a thread: a generator, each yield is a handler call
            while data := os.read(fd, 65536):
                yield data

        def start(self):                      # a State method
            pid, fd = pty.fork()
            if pid == 0:
                os.execvp("sh", ["sh"])       # child
            self.fd = fd
            background(reader, fd, on_progress=Shell.output, key="pty")

        def output(self, data: bytes):        # one call per chunk; the state did not change: no tree diff
            terminal_write("sh", data)

        def typed(self, data: str):           # Terminal("sh", on_input=Shell.typed)
            os.write(self.fd, data.encode())

    Each chunk is one event of the queue, so read big chunks (64 KB) rather than line by line.
    """
    _terminal_key("terminal_write", key)
    if not isinstance(data, (str, bytes)):
        raise TypeError(f"terminal_write: data must be str or bytes, got {type(data).__name__}")
    _sink("terminal_write").actions.append(lambda session: session.terminals.write(session, key, data))


def terminal_clear(key: str) -> None:
    """Clear the `Terminal(key)` (screen and scrollback) and forget its kept output."""
    _terminal_key("terminal_clear", key)
    _sink("terminal_clear").actions.append(lambda session: session.terminals.clear(session, key))


def terminal_focus(key: str) -> None:
    """Put the keyboard focus in the `Terminal(key)`."""
    _terminal_key("terminal_focus", key)
    _sink("terminal_focus").patches.append(["send", {"key": key, "name": "focus", "data": ""}])


def _terminal_replay(key: str) -> None:
    """Handler of a terminal that just appeared: send it the output it missed."""
    _sink("terminal").actions.append(lambda session: session.terminals.replay(session, key))
