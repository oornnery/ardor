"""File bytes under `--web`: what `read=True` on `FileUpload`, `FileDrop` and `ChatInput` uses.

The browser never tells Python a path, so with `read=True` the page sends the file itself, in three steps (all
`POST`, all with the run's token, see `transport/web.py`):

1. `begin`: the page names the files it picked; Python checks the caps and answers with one random id per file.
2. `chunk`: the page sends each file in order, `CHUNK` bytes at a time; Python appends them to a temp file.
3. `done`: Python checks every file is complete and calls the node's `drop` handler with the real paths, as the
   native transport does, so the app code is the same in both modes.

Everything is checked here: ids exist only for a pick Python agreed to, chunks come in order and never past the
declared size, a file is at most `max_read` and a session keeps at most `MAX_SESSION_BYTES`, and the name is
reduced to a safe basename inside a random folder. A pick that stops coming is forgotten after `PENDING_MINUTES`; a
delivered file stays until the app calls `release_upload(path)` (or the input refuses it), which deletes it and gives
its bytes back to the quota. The temp folder goes away with the transport.
"""

from __future__ import annotations

import json
import os
import re
import secrets
import shutil
import tempfile
import threading
import time
from dataclasses import dataclass
from http import HTTPStatus
from pathlib import Path
from typing import TYPE_CHECKING, Any

from .tree import Node, iter_nodes

if TYPE_CHECKING:
    from .session import Session

MAX_READ = 5_000_000  # default `max_read`: bytes of one file
MAX_READ_CEILING = 100_000_000  # the most an app may ask for in `max_read`
MAX_SESSION_BYTES = 500_000_000  # bytes kept by one session; they go away when it ends
PENDING_MINUTES = 30  # a pick with no chunk for this long is forgotten and its bytes go back to the quota
MAX_FILES = 10  # files in one pick (the same limit as `ChatInput`)
CHUNK = 512 * 1024  # bytes the page sends at a time; under `MAX_BODY` of the web transport
MAX_NAME = 120
_FORBIDDEN = re.compile(r"[\x00-\x1f\x7f/\\:*?\"<>|]")
_READ_KINDS = {"file-upload", "file-drop", "chat-input"}


def _now() -> float:
    return time.monotonic()


class UploadError(Exception):
    """A refused step: `status` and `message` go back to the page."""

    def __init__(self, status: HTTPStatus, message: str) -> None:
        super().__init__(message)
        self.status = status


def read_props(owner: str, read: bool, max_read: int, *, accept: str = "", multiple: bool = True) -> dict[str, Any]:
    """The props of a component with `read=True` (none otherwise); `accept` and `multiple` feed the web picker."""
    if isinstance(max_read, bool) or not isinstance(max_read, int) or not 0 < max_read <= MAX_READ_CEILING:
        raise ValueError(f"{owner}: max_read is a number of bytes from 1 to {MAX_READ_CEILING}")
    if not read:
        return {}
    return {"read": True, "max_read": max_read, "accept": accept or None, "multiple": multiple or None}


def safe_name(name: object) -> str:
    """The last part of `name`, with nothing the file system treats as special; never empty."""
    base = (name if isinstance(name, str) else "").replace("\\", "/").rsplit("/", 1)[-1]
    return _FORBIDDEN.sub("_", base).strip(" .")[:MAX_NAME] or "file"


def _size_text(size: int) -> str:
    return f"{size / 1_000_000:g} MB" if size >= 1_000_000 else f"{size // 1000} KB"


@dataclass(slots=True)
class _Pending:
    node: int
    size: int
    path: Path
    seq: int = 0  # the next chunk expected
    received: int = 0
    touched: float = 0.0  # when it began, or when its last chunk came


class Uploads:
    """The files being received, and those received, of one `--web` run."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._dir: tempfile.TemporaryDirectory[str] | None = None
        self._pending: dict[str, _Pending] = {}
        self._delivered: dict[Path, int] = {}  # received files the handler has, by real path, with their size
        self._total = 0  # bytes reserved or kept

    def close(self) -> None:
        with self._lock:
            if self._dir is not None:
                self._dir.cleanup()
                self._dir = None
            self._pending.clear()
            self._delivered.clear()
            self._total = 0

    # ------------------------------------------------------------ the steps

    def handle(self, step: str, query: dict[str, list[str]], raw: bytes, session: Session) -> dict[str, Any]:
        """Run one step for the web handler; raises `UploadError` with what the page is told."""
        if step == "chunk":
            self._chunk(query.get("id", [""])[0], query.get("seq", [""])[0], raw)
            return {"ok": True}
        body = _json(raw)
        reader = _reader(session, body.get("node"))
        if step == "begin":
            return {"ids": self._begin(reader.id, body.get("files"), reader.props["max_read"])}
        ids = body.get("ids")
        if not isinstance(ids, list) or not all(isinstance(i, str) for i in ids):
            raise UploadError(HTTPStatus.BAD_REQUEST, "ids expected")
        if step == "cancel":
            self._discard(ids)
            return {"ok": True}
        if step == "done":
            session.drop(reader.id, self._finish(reader.id, ids))
            return {"ok": True}
        raise UploadError(HTTPStatus.NOT_FOUND, "not found")

    def _begin(self, node: int, files: Any, limit: int) -> list[str]:
        if not isinstance(files, list) or not 0 < len(files) <= MAX_FILES:
            raise UploadError(HTTPStatus.BAD_REQUEST, f"from 1 to {MAX_FILES} files expected")
        asked = []
        for item in files:
            size = item.get("size") if isinstance(item, dict) else None
            if isinstance(size, bool) or not isinstance(size, int) or size < 0:
                raise UploadError(HTTPStatus.BAD_REQUEST, "size expected")
            if size > limit:
                raise UploadError(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, f"larger than {_size_text(limit)}")
            asked.append((safe_name(item.get("name")), size))
        with self._lock:
            self._expire()
            if self._total + sum(size for _, size in asked) > MAX_SESSION_BYTES:
                raise UploadError(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "too many files received in this session")
            if self._dir is None:
                self._dir = tempfile.TemporaryDirectory(prefix="ardor-")
            ids = []
            for name, size in asked:
                folder = Path(self._dir.name) / secrets.token_hex(8)  # random folder: names never collide
                folder.mkdir()
                path = folder / name
                path.touch()
                ids.append(secrets.token_urlsafe(16))
                self._pending[ids[-1]] = _Pending(node, size, path, touched=_now())
                self._total += size
            return ids

    def _chunk(self, upload: str, seq: str, data: bytes) -> None:
        with self._lock:
            item = self._pending.get(upload)
            if item is None:
                raise UploadError(HTTPStatus.NOT_FOUND, "unknown upload")
            if seq != str(item.seq) or not data or item.received + len(data) > item.size:
                self._forget(upload)  # out of order, empty, or past the size it declared: nothing is kept
                raise UploadError(HTTPStatus.BAD_REQUEST, "chunk refused")
            with item.path.open("ab") as out:
                out.write(data)
            item.seq += 1
            item.received += len(data)
            item.touched = _now()

    def _finish(self, node: int, ids: list[str]) -> list[str]:
        if not 0 < len(ids) <= MAX_FILES:
            raise UploadError(HTTPStatus.BAD_REQUEST, f"from 1 to {MAX_FILES} files expected")
        with self._lock:
            items = [self._pending.get(i) for i in ids]
            if len(set(ids)) != len(ids) or any(i is None or i.node != node or i.received != i.size for i in items):
                for upload in ids:
                    if (item := self._pending.get(upload)) and item.node == node:
                        self._forget(upload)
                raise UploadError(HTTPStatus.BAD_REQUEST, "upload incomplete")
            for upload in ids:
                del self._pending[upload]  # delivered once: the ids are spent, the files stay until released or the end
            kept = [i for i in items if i]
            self._delivered.update({i.path.resolve(): i.size for i in kept})
            return [str(i.path) for i in kept]

    def owned(self, path: str | os.PathLike[str]) -> Path:
        """The real path of a file this run delivered and nobody released; `ValueError` for any other."""
        target = Path(path).expanduser().resolve()
        with self._lock:
            known = target in self._delivered
        if not known:
            raise ValueError(
                f"release_upload: {os.fspath(path)!r:.80} is not a file received in this run (or it is gone)"
            )
        return target

    def release(self, target: Path) -> None:
        """Delete a delivered file and give its bytes back; releasing twice does nothing the second time."""
        with self._lock:
            size = self._delivered.pop(target, None)
            if size is not None:
                self._total -= size
                shutil.rmtree(target.parent, ignore_errors=True)

    def _discard(self, ids: list[str]) -> None:
        with self._lock:
            for upload in ids:
                self._forget(upload)

    def _expire(self) -> None:
        """Forget the picks that stopped coming. Call with the lock held; there is no timer: `begin` looks."""
        limit = _now() - PENDING_MINUTES * 60
        for upload in [u for u, item in self._pending.items() if item.touched < limit]:
            self._forget(upload)

    def _forget(self, upload: str) -> None:
        """Drop a pending file and give its bytes back. Call with the lock held."""
        item = self._pending.pop(upload, None)
        if item is not None:
            self._total -= item.size
            shutil.rmtree(item.path.parent, ignore_errors=True)


def _json(raw: bytes) -> dict[str, Any]:
    try:
        body = json.loads(raw or b"{}")
    except ValueError:
        raise UploadError(HTTPStatus.BAD_REQUEST, "json") from None
    if not isinstance(body, dict):
        raise UploadError(HTTPStatus.BAD_REQUEST, "json")
    return body


def _reader(session: Session, node: object) -> Node:
    """The component with this id; it must exist and have `read=True`."""
    tree = session.tree
    found = None
    if tree is not None and isinstance(node, int) and not isinstance(node, bool):
        found = next((n for n in iter_nodes(tree) if n.id == node), None)
    if found is None or found.kind not in _READ_KINDS or not found.props.get("read"):
        raise UploadError(HTTPStatus.NOT_FOUND, "this component does not read files")
    return found
