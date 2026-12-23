"""LSP results to what the `CodeEditor` hooks take: `CodeCompletion`, hover text, `CodeLocation`, `CodeDiagnostic`.

Positions need no conversion: LSP counts `character` in UTF-16 code units (the default encoding, the only one this
client offers), and so does the editor, whose columns are CodeMirror offsets (JavaScript strings). Lines and columns
start at 0 in LSP and at 1 in the editor. Every value comes from another process: anything malformed is skipped.
"""

from __future__ import annotations

from typing import Any
from urllib.parse import unquote, urlsplit

from ..components.code_editor import (
    COMPLETIONS_MAX,
    DIAGNOSTICS_MAX,
    HOVER_MAX,
    INSERT_MAX,
    LABEL_MAX,
    MESSAGE_MAX,
    CodeCompletion,
    CodeDiagnostic,
    CodeLocation,
)

# CompletionItemKind 1..25 -> the editor's kinds
COMPLETION_KINDS = (
    "text", "method", "function", "function", "property", "variable", "class", "type", "namespace", "property",
    "constant", "constant", "type", "keyword", "text", "constant", "text", "variable", "text", "constant",
    "constant", "class", "property", "keyword", "type",
)  # fmt: skip
SEVERITIES = {1: "error", 2: "warning", 3: "info", 4: "hint"}
SNIPPET = 2  # InsertTextFormat.Snippet: `$1` placeholders the editor would type as is
MALFORMED = (KeyError, TypeError, ValueError, AttributeError)


def _at(position: Any) -> tuple[int, int]:
    """(line, column) from 1 of an LSP position; `ValueError` when it is not two whole numbers."""
    line, char = position["line"], position["character"]
    if not all(type(v) is int and v >= 0 for v in (line, char)):
        raise ValueError("bad position")
    return line + 1, char + 1


def _short(value: Any, limit: int) -> str | None:
    return value[:limit] if isinstance(value, str) and value else None


def completions(result: Any) -> list[CodeCompletion]:
    """A `CompletionItem[]` or a `CompletionList`, without the items that also edit another place (an automatic import):
    the editor only types at the caret."""
    items = result.get("items") if isinstance(result, dict) else result
    found: list[CodeCompletion] = []
    for item in items if isinstance(items, list) else ():
        if len(found) >= COMPLETIONS_MAX:
            break
        try:
            if not item.get("additionalTextEdits"):
                found.append(_completion(item))
        except MALFORMED:
            continue
    return found


def _completion(item: dict[str, Any]) -> CodeCompletion:
    edit = item.get("textEdit")
    insert = edit.get("newText") if isinstance(edit, dict) else item.get("insertText")
    if item.get("insertTextFormat") == SNIPPET or not isinstance(insert, str) or len(insert) > INSERT_MAX:
        insert = None
    kind = item.get("kind")
    return CodeCompletion(
        label=item["label"][:LABEL_MAX],
        detail=_short(item.get("detail"), LABEL_MAX),
        insert=insert or None,
        kind=COMPLETION_KINDS[kind - 1] if type(kind) is int and 1 <= kind <= len(COMPLETION_KINDS) else None,
    )


def hover_text(result: Any) -> str | None:
    """The text of a `Hover`, plain: Markdown fences are removed and the rest is shown as typed (never as HTML)."""
    contents = result.get("contents") if isinstance(result, dict) else None
    parts = contents if isinstance(contents, list) else [contents]
    texts = [p if isinstance(p, str) else p.get("value") if isinstance(p, dict) else None for p in parts]
    text = "\n\n".join(t for t in texts if isinstance(t, str))
    plain = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("```")).strip()
    return plain[:HOVER_MAX] or None


def location(result: Any) -> tuple[str, CodeLocation] | None:
    """(uri, place) of the first `Location` or `LocationLink`."""
    first = result[0] if isinstance(result, list) and result else result
    if not isinstance(first, dict):
        return None
    try:
        uri = first.get("uri") or first["targetUri"]
        where = first.get("range") or first.get("targetSelectionRange") or first["targetRange"]
        line, column = _at(where["start"])
        return (uri, CodeLocation(line, column)) if isinstance(uri, str) else None
    except MALFORMED:
        return None


def uri_path(uri: str) -> str:
    """The file path of a `file:` URI; any other URI as it is."""
    parts = urlsplit(uri)
    return unquote(parts.path) if parts.scheme == "file" else uri


def diagnostics(items: Any) -> tuple[CodeDiagnostic, ...]:
    """The `diagnostics` of a `publishDiagnostics`, the first `DIAGNOSTICS_MAX` that are well formed."""
    found: list[CodeDiagnostic] = []
    for item in items[:DIAGNOSTICS_MAX] if isinstance(items, list) else ():
        try:
            found.append(_diagnostic(item))
        except MALFORMED:
            continue
    return tuple(found)


def _diagnostic(item: dict[str, Any]) -> CodeDiagnostic:
    line, column = _at(item["range"]["start"])
    end_line, end_column = _at(item["range"]["end"])
    code = item.get("code")
    message = item["message"].strip()
    if isinstance(code, (str, int)) and not isinstance(code, bool):
        message = f"{message} ({code})"
    return CodeDiagnostic(
        line,
        column,
        end_line,
        end_column,
        SEVERITIES.get(item.get("severity"), "error"),
        message=message[:MESSAGE_MAX],
        source=_short(item.get("source"), LABEL_MAX),
    )
