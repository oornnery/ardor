"""`--web` uploads give their bytes back: pending picks expire, `release_upload`, files an input refuses."""

from __future__ import annotations

import http.client
import json
import threading
from collections.abc import Iterator
from pathlib import Path
from typing import Any, cast

import pytest

from ardor import App, FileUpload, State, release_upload
from ardor.session import Session
from ardor.testing import iter_nodes
from ardor.transport import web
from ardor.uploads import PENDING_MINUTES

RUN_KEY = "t0ken"
STRANGER = __file__  # a real file on every system that this run never received


class Files(State):
    got: tuple[dict[str, Any], ...] = ()

    def keep(self, files: tuple[dict[str, Any], ...]) -> None:
        self.got = files

    def copy_and_release(self, files: tuple[dict[str, Any], ...]) -> None:
        self.got = files
        for file in files:
            release_upload(file["path"])

    def release_a_stranger(self, files: tuple[dict[str, Any], ...]) -> None:
        release_upload(STRANGER)


def view(s: Files):
    yield FileUpload(on_files=Files.keep, read=True, key="keep")
    yield FileUpload(on_files=Files.copy_and_release, read=True, key="release")
    yield FileUpload(on_files=Files.keep, read=True, accept=(".txt",), max_size=5, key="strict")
    yield FileUpload(on_files=Files.release_a_stranger, read=True, key="stranger")


class Server:
    def __init__(self) -> None:
        self.transport = web.WebTransport(RUN_KEY)
        self.session = Session(App(Files(), view), self.transport)
        self.http = web._Server(("127.0.0.1", 0), web._handler(self.session, self.transport, RUN_KEY))
        threading.Thread(target=self.http.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        self.session.ready()
        self.session.drain()
        tree = self.session.tree
        assert tree is not None
        self.nodes = {n.key: n.id for n in iter_nodes(tree) if n.kind == "file-upload"}
        self.uploads = self.transport.uploads

    def post(self, step: str, body: Any) -> tuple[int, dict[str, Any]]:
        raw = body if isinstance(body, bytes) else json.dumps(body).encode()
        conn = http.client.HTTPConnection("127.0.0.1", self.http.server_address[1], timeout=3)
        conn.request("POST", f"/api/upload/{step}", raw, {web.TOKEN_HEADER: RUN_KEY})
        response = conn.getresponse()
        return response.status, json.loads(response.read())

    def upload(self, key: str, name: str, data: bytes) -> str:
        """Begin, send and finish one file in `key`'s input; the upload id."""
        node = self.nodes[key]
        (upload,) = self.post("begin", {"node": node, "files": [{"name": name, "size": len(data)}]})[1]["ids"]
        if data:
            assert self.post(f"chunk?id={upload}&seq=0", data)[0] == 200
        assert self.post("done", {"node": node, "ids": [upload]})[0] == 200
        self.session.drain()  # the component's own handler ran and queued the app's
        self.session.drain()
        return upload

    def got(self) -> tuple[dict[str, Any], ...]:
        return cast("Files", self.session.state).got


@pytest.fixture
def server() -> Iterator[Server]:
    srv = Server()
    yield srv
    srv.http.shutdown()
    srv.http.server_close()
    srv.session.stop()
    srv.transport.uploads.close()


def test_a_pick_that_stalls_is_forgotten_and_its_bytes_come_back(
    server: Server, monkeypatch: pytest.MonkeyPatch
) -> None:
    clock = [1000.0]
    monkeypatch.setattr("ardor.uploads._now", lambda: clock[0])
    node = server.nodes["keep"]
    (old,) = server.post("begin", {"node": node, "files": [{"name": "a", "size": 100}]})[1]["ids"]
    assert server.uploads._total == 100
    clock[0] += PENDING_MINUTES * 60 + 1
    assert server.post("begin", {"node": node, "files": [{"name": "b", "size": 7}]})[0] == 200
    assert server.uploads._total == 7
    assert server.post(f"chunk?id={old}&seq=0", b"x")[0] == 404


def test_a_chunk_keeps_a_slow_pick_alive(server: Server, monkeypatch: pytest.MonkeyPatch) -> None:
    clock = [1000.0]
    monkeypatch.setattr("ardor.uploads._now", lambda: clock[0])
    node = server.nodes["keep"]
    (slow,) = server.post("begin", {"node": node, "files": [{"name": "a", "size": 4}]})[1]["ids"]
    clock[0] += PENDING_MINUTES * 60 - 1
    assert server.post(f"chunk?id={slow}&seq=0", b"ab")[0] == 200
    clock[0] += PENDING_MINUTES * 60 - 1
    server.post("begin", {"node": node, "files": [{"name": "b", "size": 1}]})
    assert server.post(f"chunk?id={slow}&seq=1", b"cd")[0] == 200


def test_a_file_the_handler_keeps_holds_its_bytes_until_released(server: Server) -> None:
    server.upload("keep", "a.txt", b"hello")
    path = Path(server.got()[0]["path"])
    assert path.exists()
    assert server.uploads._total == 5
    server.uploads.release(server.uploads.owned(path))
    assert not path.exists()
    assert server.uploads._total == 0


def test_release_upload_in_a_handler_deletes_the_file_and_returns_the_bytes(server: Server) -> None:
    server.upload("release", "a.txt", b"hello")
    assert not Path(server.got()[0]["path"]).exists()
    assert server.uploads._total == 0


def test_a_file_that_was_not_received_in_this_run_is_refused(server: Server, tmp_path: Path) -> None:
    mine = tmp_path / "mine.txt"
    mine.write_text("keep me")
    with pytest.raises(ValueError, match="not a file received"):
        server.uploads.owned(mine)
    with pytest.raises(ValueError, match="not a file received"):
        server.uploads.owned(STRANGER)
    server.upload("keep", "a.txt", b"x")
    path = server.got()[0]["path"]
    server.uploads.release(server.uploads.owned(path))
    with pytest.raises(ValueError, match="not a file received"):
        server.uploads.owned(path)  # released once: nothing to release again
    assert mine.exists()


def test_a_handler_that_releases_a_stranger_changes_nothing(server: Server) -> None:
    server.upload("stranger", "a.txt", b"x")
    assert Path(STRANGER).exists()
    assert server.uploads._total == 1  # the handler raised: the file it received is still held


def test_a_file_that_accept_or_max_size_refuses_is_deleted_at_once(server: Server) -> None:
    server.upload("strict", "big.txt", b"too big for five")
    server.upload("strict", "wrong.bin", b"ok")
    assert server.got() == ()
    assert server.uploads._total == 0
    folder = server.uploads._dir
    assert folder is not None
    assert not [p for p in Path(folder.name).rglob("*") if p.is_file()]


def test_a_file_that_fits_is_delivered_and_kept(server: Server) -> None:
    server.upload("strict", "ok.txt", b"ok")
    assert Path(server.got()[0]["path"]).read_bytes() == b"ok"
    assert server.uploads._total == 2
