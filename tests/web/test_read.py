"""`read=True` under --web: the page sends the file's bytes in chunks and the handler gets a real path."""

from __future__ import annotations

import http.client
import json
import threading
from collections.abc import Iterator
from pathlib import Path
from typing import Any, cast

import pytest

from ardor import App, FileDrop, FileUpload, State
from ardor.session import Session
from ardor.testing import iter_nodes
from ardor.transport import web
from ardor.uploads import MAX_FILES, MAX_SESSION_BYTES, safe_name

RUN_KEY = "t0ken"


class Files(State):
    got: tuple[dict[str, Any], ...] = ()

    def add(self, files: tuple[dict[str, Any], ...]) -> None:
        self.got = files


def view(s: Files):
    yield FileUpload(on_files=Files.add, read=True, max_read=1000, multiple=True)
    yield FileUpload(on_files=Files.add, key="plain")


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
        uploads = [n for n in iter_nodes(tree) if n.kind == "file-upload"]
        self.node = next(n.id for n in uploads if n.props.get("read"))
        self.plain = next(n.id for n in uploads if not n.props.get("read"))

    def post(self, step: str, body: Any, *, sent: str = RUN_KEY) -> tuple[int, dict[str, Any]]:
        raw = body if isinstance(body, bytes) else json.dumps(body).encode()
        conn = http.client.HTTPConnection("127.0.0.1", self.http.server_address[1], timeout=3)
        conn.request("POST", f"/api/upload/{step}", raw, {web.TOKEN_HEADER: sent})
        response = conn.getresponse()
        return response.status, json.loads(response.read())

    def begin(self, *files: tuple[str, int], node: int | None = None) -> tuple[int, dict[str, Any]]:
        listed = [{"name": name, "size": size} for name, size in files]
        return self.post("begin", {"node": node or self.node, "files": listed})

    def send(self, upload: str, seq: int, data: bytes) -> int:
        return self.post(f"chunk?id={upload}&seq={seq}", data)[0]

    def done(self, ids: list[str]) -> tuple[int, dict[str, Any]]:
        status, body = self.post("done", {"node": self.node, "ids": ids})
        self.session.drain()
        return status, body

    def root(self) -> Path:
        folder = self.transport.uploads._dir
        assert folder is not None
        return Path(folder.name)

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


def test_a_file_sent_in_chunks_reaches_the_handler_with_a_real_path(server: Server) -> None:
    status, body = server.begin(("note.txt", 11))
    assert status == 200
    (upload,) = body["ids"]
    assert server.send(upload, 0, b"hello ") == 200
    assert server.send(upload, 1, b"world") == 200
    assert server.done([upload])[0] == 200
    (file,) = server.got()
    assert file["name"] == "note.txt"
    assert file["size"] == 11
    assert Path(file["path"]).read_bytes() == b"hello world"


def test_an_empty_file_arrives_without_chunks(server: Server) -> None:
    (upload,) = server.begin(("empty.txt", 0))[1]["ids"]
    assert server.done([upload])[0] == 200
    assert Path(server.got()[0]["path"]).read_bytes() == b""


def test_a_file_over_max_read_is_refused_and_nothing_is_kept(server: Server) -> None:
    status, body = server.begin(("big.bin", 1001))
    assert status == 413
    assert "larger" in body["error"]
    assert server.transport.uploads._dir is None


def test_the_session_total_is_capped(server: Server, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("ardor.uploads.MAX_SESSION_BYTES", 1500)
    assert server.begin(("a", 1000))[0] == 200
    status, body = server.begin(("b", 600))
    assert status == 413
    assert "session" in body["error"]
    assert MAX_SESSION_BYTES > 1500


def test_a_wrong_token_is_forbidden(server: Server) -> None:
    status, _ = server.post("begin", {"node": server.node, "files": []}, sent="nope")
    assert status == 403
    assert server.transport.uploads._dir is None


def test_an_unknown_upload_id_is_not_found(server: Server) -> None:
    assert server.send("not-an-id", 0, b"x") == 404
    assert server.done(["not-an-id"])[0] == 400


def test_a_component_without_read_has_no_ids(server: Server) -> None:
    assert server.begin(("a", 1), node=server.plain)[0] == 404
    assert server.begin(("a", 1), node=99999)[0] == 404


def test_a_truncated_upload_is_refused_and_removed(server: Server) -> None:
    (upload,) = server.begin(("cut.txt", 10))[1]["ids"]
    assert server.send(upload, 0, b"short") == 200
    assert server.done([upload])[0] == 400
    assert server.got() == ()
    assert server.send(upload, 1, b"more") == 404  # the id is gone with its file


def test_chunks_out_of_order_or_past_the_size_drop_the_file(server: Server) -> None:
    (first,) = server.begin(("a.txt", 4))[1]["ids"]
    assert server.send(first, 1, b"late") == 400
    assert server.send(first, 0, b"late") == 404
    (second,) = server.begin(("b.txt", 4))[1]["ids"]
    assert server.send(second, 0, b"too long") == 400


def test_an_upload_cannot_be_finished_twice(server: Server) -> None:
    (upload,) = server.begin(("a.txt", 1))[1]["ids"]
    server.send(upload, 0, b"x")
    assert server.done([upload])[0] == 200
    assert server.done([upload])[0] == 400


def test_a_name_with_a_path_is_reduced_to_a_basename_in_a_random_folder(server: Server) -> None:
    (upload,) = server.begin(("../../etc/passwd", 1))[1]["ids"]
    server.send(upload, 0, b"x")
    server.done([upload])
    path = Path(server.got()[0]["path"])
    root = server.root()
    assert path.name == "passwd"
    assert path.resolve().parent.parent == root.resolve()


@pytest.mark.parametrize(
    ("name", "safe"),
    [
        ("..\\..\\boot.ini", "boot.ini"),
        ("..", "file"),
        ("", "file"),
        (".hidden", "hidden"),
        ("a:b*c.txt", "a_b_c.txt"),
        (None, "file"),
        ("x" * 500, "x" * 120),
    ],
)
def test_safe_name(name: object, safe: str) -> None:
    assert safe_name(name) == safe


def test_too_many_files_in_one_pick_are_refused(server: Server) -> None:
    assert server.begin(*[("f", 1)] * (MAX_FILES + 1))[0] == 400


def test_the_temp_folder_is_removed_when_the_uploads_close(server: Server) -> None:
    (upload,) = server.begin(("a.txt", 1))[1]["ids"]
    server.send(upload, 0, b"x")
    server.done([upload])
    root = server.root()
    assert root.exists()
    server.transport.uploads.close()
    assert not root.exists()


def test_read_must_have_a_sane_max_read() -> None:
    with pytest.raises(ValueError, match="max_read"):
        FileUpload(read=True, max_read=0)
    with pytest.raises(ValueError, match="max_read"):
        FileDrop(on_pick=Files.add, read=True, max_read=10**12)


def test_without_read_the_components_have_no_read_props() -> None:
    assert "read" not in FileUpload().props
    assert FileUpload(read=True, accept=(".png",)).props["accept"] == ".png"
    assert FileDrop(on_pick=Files.add, read=True, types=("Images (*.png;*.jpg)",)).props["accept"] == ".jpg,.png"
