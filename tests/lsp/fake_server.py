"""A fake language server for the tests: speaks LSP over stdio and answers from the text it was given.

`python fake_server.py [mode]`; mode `die` exits on a completion request, `garbage` sends an oversized frame, a
frame that is not JSON and one without Content-Length before the first diagnostics.
"""

from __future__ import annotations

import json
import os
import sys

MODE = sys.argv[1] if len(sys.argv) > 1 else "normal"
OUT = sys.stdout.buffer
IN = sys.stdin.buffer
OTHER = "file:///elsewhere/other.py"


def write(message: dict) -> None:
    body = json.dumps(message).encode()
    OUT.write(b"Content-Length: %d\r\n\r\n%b" % (len(body), body))
    OUT.flush()


def read() -> dict | None:
    length = 0
    while True:
        line = IN.readline()
        if not line:
            return None
        if not line.strip():
            break
        name, _, value = line.partition(b":")
        if name.strip().lower() == b"content-length":
            length = int(value)
    return json.loads(IN.read(length))


def utf16(text: str) -> int:
    return len(text.encode("utf-16-le")) // 2


def publish(uri: str, text: str) -> None:
    """A warning on each `bad`, with its column in UTF-16 units as LSP counts it."""
    found = []
    for number, line in enumerate(text.split("\n")):
        if (at := line.find("bad")) >= 0:
            start = {"line": number, "character": utf16(line[:at])}
            end = {"line": number, "character": utf16(line[: at + 3])}
            found.append({
                "range": {"start": start, "end": end}, "severity": 2, "message": "bad word", "code": "B1",
                "source": "fake",
            })  # fmt: skip
    found.append({"range": "nonsense", "message": "skipped"})  # malformed: the client drops it
    write({"jsonrpc": "2.0", "method": "textDocument/publishDiagnostics", "params": {"uri": uri, "diagnostics": found}})


def garbage() -> None:
    OUT.write(b"Content-Length: 5000\r\n\r\n" + b"x" * 5000)  # over the cap the test sets
    OUT.write(b"Content-Length: 7\r\n\r\n{nope!}")
    OUT.write(b"X-Nothing: 1\r\n\r\n")
    OUT.flush()


def answer(method: str, params: dict) -> object:
    where = params.get("position", {})
    if method == "initialize":
        return {"capabilities": {"textDocumentSync": 1, "hoverProvider": True, "completionProvider": {}}}
    if method == "textDocument/hover":
        text = f"```python\ndef thing()\n```\n<b>at {where['line']}:{where['character']}</b>"
        return {"contents": {"kind": "markdown", "value": text}}
    if method == "textDocument/completion":
        if MODE == "die":
            os._exit(1)
        return {"isIncomplete": False, "items": [
            {"label": "sqrt (import math)", "kind": 3, "additionalTextEdits": [{"newText": "import math\n"}]},
            {"label": "print", "kind": 3, "detail": "builtin"},
            {"label": "Path", "kind": 7, "textEdit": {"newText": "Path()"}},
            {"label": "snip", "insertText": "snip($1)", "insertTextFormat": 2},
            {"kind": 3},
        ]}  # fmt: skip
    if method == "textDocument/definition":
        uri = params["textDocument"]["uri"] if where["line"] == 0 else OTHER
        return [{"uri": uri, "range": {"start": {"line": 2, "character": 4}, "end": {"line": 2, "character": 9}}}]
    return None


def main() -> None:
    docs: dict[str, str] = {}
    while (message := read()) is not None:
        method, params = message.get("method"), message.get("params") or {}
        if method == "exit":
            return
        if method in ("textDocument/didOpen", "textDocument/didChange"):
            uri, changes = params["textDocument"]["uri"], params.get("contentChanges")
            docs[uri] = changes[-1]["text"] if changes else params["textDocument"]["text"]
            if MODE == "garbage":
                garbage()
            publish(uri, docs[uri])
        elif "id" in message:
            write({"jsonrpc": "2.0", "id": message["id"], "result": answer(str(method), params)})


main()
