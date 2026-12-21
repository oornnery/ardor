"""What Python remembers about each `Terminal`: the UTF-8 decoder and the recent output, per key.

The output never goes through `State` or the tree diff: `terminal_write` decodes it here, keeps the last
`BUFFER_MAX` characters (so a terminal that was hidden or rebuilt gets them back) and sends it to the page.
"""

from __future__ import annotations

import codecs
from collections import deque
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from .session import Session

BUFFER_MAX = 1_000_000  # characters of recent output kept per terminal, for the replay
KEYS_MAX = 64  # terminals with a buffer in one session; `terminal_clear(key)` frees one
SEND_MAX = 65_536  # characters per message to the page: a big write goes in pieces


class _Buffer:
    """One terminal: the incremental decoder (a character split between two writes is not lost) and the ring."""

    def __init__(self) -> None:
        self.decoder = codecs.getincrementaldecoder("utf-8")("replace")
        self.chunks: deque[str] = deque()
        self.size = 0

    def add(self, text: str) -> None:
        self.chunks.append(text)
        self.size += len(text)
        while self.size > BUFFER_MAX:  # drop the oldest; a single chunk over the cap loses its start
            over = self.size - BUFFER_MAX
            if len(self.chunks[0]) > over:
                self.chunks[0] = self.chunks[0][over:]
                self.size -= over
            else:
                self.size -= len(self.chunks.popleft())

    def text(self) -> str:
        return "".join(self.chunks)


class Terminals:
    def __init__(self) -> None:
        self._buffers: dict[str, _Buffer] = {}

    def write(self, session: Session, key: str, data: str | bytes) -> None:
        buffer = self._buffers.get(key)
        if buffer is None:
            if len(self._buffers) >= KEYS_MAX:
                raise ValueError(f"terminal_write: more than {KEYS_MAX} terminals; terminal_clear(key) frees one")
            buffer = self._buffers[key] = _Buffer()
        if isinstance(data, bytes):
            text = buffer.decoder.decode(data)
        else:
            text = data if data.isascii() else data.encode("utf-8", "replace").decode()  # no lone surrogates
        if text:
            buffer.add(text)
            self._send(session, key, "write", text)

    def clear(self, session: Session, key: str) -> None:
        self._buffers.pop(key, None)
        self._send(session, key, "clear", "")

    def replay(self, session: Session, key: str) -> None:
        """A terminal appeared (first mount, or rebuilt): give it what it missed, to the window that asked."""
        buffer = self._buffers.get(key)
        if buffer is not None and buffer.size:
            self._send(session, key, "replay", buffer.text(), everywhere=False)

    def _send(self, session: Session, key: str, act: str, data: str, *, everywhere: bool = True) -> None:
        screens = session.screens.values() if everywhere else (session.screen,)
        pieces = [data[i : i + SEND_MAX] for i in range(0, len(data), SEND_MAX)] or [""]
        for screen in screens:
            if screen.tree is None:
                continue
            patches: list[list[Any]] = [
                ["term", {"key": key, "act": act if i == 0 else "write", "data": piece}]
                for i, piece in enumerate(pieces)
            ]
            screen.transport.send({"op": "patch", "patches": patches})
