"""Chat: `Chat`, `ChatMessage`, `ChatInput`, and the agent blocks `ChatThinking`, `ChatTool` and `ChatSuggestions`.

`ChatUsage` and `ChatSources` live in `chat_llm`."""

from __future__ import annotations

import json
import mimetypes
from collections.abc import Iterable
from html import escape
from pathlib import Path
from typing import Any, Literal

from ...effects.effects import _discard, deliver, open_file
from ...effects.page import _stream_replay
from ...l10n import format_number
from ...tree import Node, bind
from ...uploads import MAX_READ, read_props
from .._validate import _clean_handler, _clean_text
from ..content import _initials
from ..extras import _accepted
from ..form import Handler
from ..groups import _css_length
from ..markdown import render_markdown
from ..overlay import _clean_query
from .llm import _clean_version, _commands, _mentions, _meta, _version
from .tools import ChatToolOption, tools_menu

type ChatRole = Literal["user", "assistant", "system"]
type ToolStatus = Literal["running", "waiting", "done", "error"]
_ROLES = ("user", "assistant", "system")
_STATUSES = ("running", "waiting", "done", "error")
_FEEDBACK = ("up", "down")
_MAX_FILES = 10  # attachments per call and in the list
_MAX_NAME = 255
_MAX_TYPE = 127
_KILOBYTE = 1024


def _clean_message(data: object, *, allow_empty: bool = False) -> str:
    """The submitted text: never empty, except with an attachment (the JS no longer sends it; holds for whoever talks
    to the transport)."""
    text = _clean_text(data)
    if not allow_empty and not text.strip():
        raise ValueError("empty message")
    return text


def _clean_choice(data: object, options: tuple[str, ...]) -> str:
    if not isinstance(data, str) or data not in options:
        raise ValueError(f"one of the options expected: {options}")
    return data


def _clean_name(name: object) -> str:
    if not isinstance(name, str) or not name or len(name) > _MAX_NAME:
        raise ValueError(f"file name of 1 to {_MAX_NAME} characters expected")
    return name


def _page_name(name: object) -> str:
    """Name the page says it received: never a path. The system one (dialog, drag) comes from `Path.name`."""
    name = _clean_name(name)
    if name in (".", "..") or any(c in name for c in "/\\") or not name.isprintable():
        raise ValueError("file name without slash, without '..' and without control characters expected")
    return name


def _clean_files(data: object) -> tuple[dict[str, Any], ...]:
    """The files the page says it received (paste, drop): only name, size and type, never a path."""
    if not isinstance(data, (list, tuple)) or not 0 < len(data) <= _MAX_FILES:
        raise ValueError(f"from 1 to {_MAX_FILES} files expected")
    files = []
    for item in data:
        if not isinstance(item, dict):
            raise ValueError("file expected")
        size, kind = item.get("size"), item.get("type", "")
        if isinstance(size, bool) or not isinstance(size, int) or size < 0:
            raise ValueError("size expected")
        if not isinstance(kind, str) or len(kind) > _MAX_TYPE:
            raise ValueError("type expected")
        files.append({"name": _page_name(item.get("name")), "size": size, "type": kind})
    return tuple(files)


def _file_info(path: str) -> dict[str, Any]:
    """Name, size, type and path of a file the native transport delivered."""
    p = Path(path)
    return {"name": p.name, "size": p.stat().st_size, "type": mimetypes.guess_type(p.name)[0] or "", "path": str(p)}


def _size_text(size: int) -> str:
    if size < _KILOBYTE:
        return f"{size} B"
    if size < _KILOBYTE**2:
        return f"{size // _KILOBYTE} KB"
    return f"{format_number(size / _KILOBYTE**2, digits=(0, 1))} MB"


def _chips(attachments: tuple[Any, ...], owner: str = "ChatInput") -> list[dict[str, Any]]:
    if len(attachments) > _MAX_FILES:
        raise ValueError(f"{owner}: at most {_MAX_FILES} attachments")
    chips = []
    for item in attachments:
        name, size = (item, None) if isinstance(item, str) else item
        chips.append({"name": _clean_name(name), "size": _size_text(size) if size is not None else None})
    return chips


def _text_or_json(value: Any) -> str | None:
    if value is None or isinstance(value, str):
        return value
    return json.dumps(value, ensure_ascii=False, indent=2, default=str)


class Chat(Node):
    """Scrollable conversation: sticks to the end when a message arrives or the last text grows, unless the user
    has scrolled up (then a button to jump to the end appears); a new user message always scrolls to the
    end. `empty` is the text shown with no messages (together with a `ChatSuggestions`, if any).
    `variant="flush"` drops the border and the radius and fills its container (default "card"); `max_width=` (px,
    or a CSS length like `"48rem"`) caps the message column and centres it.

    `Chat(ChatMessage("Hi", role="user"), ChatMessage("Hello!"), height=60)` or `with Chat(): yield
    ChatMessage(...)`."""

    kind = "chat"

    def __init__(
        self,
        *messages: Any,
        empty: str | None = None,
        variant: Literal["card", "flush"] = "card",
        max_width: float | str | None = None,
        **props: Any,
    ) -> None:
        if variant not in ("card", "flush"):
            raise ValueError(f"Chat: variant must be 'card' or 'flush', got {variant!r}")
        super().__init__(
            *messages, empty=empty, variant=variant, max_width=_css_length(max_width, "Chat: max_width"), **props
        )


def _plain(text: str) -> str:
    """Text as HTML: escaped, with the line breaks kept."""
    return "<p>" + "<br>".join(escape(line) for line in text.splitlines()) + "</p>" if text else ""


def _check_message(
    *,
    role: str,
    markdown: bool,
    on_edit: Handler | None,
    feedback: str | None,
    pending: bool | str,
    streaming: bool,
    actions_visible: str,
) -> None:
    if actions_visible not in ("hover", "always"):
        raise ValueError(f"ChatMessage: actions_visible must be 'hover' or 'always', got {actions_visible!r}")
    if role not in _ROLES:
        raise ValueError(f"ChatMessage: role must be 'user', 'assistant' or 'system', got {role!r}")
    if not isinstance(markdown, bool):
        raise ValueError(f"ChatMessage: markdown must be True or False, got {markdown!r}")
    if on_edit and role != "user":
        raise ValueError("ChatMessage: on_edit only applies to role='user'")
    if feedback is not None and feedback not in _FEEDBACK:
        raise ValueError(f"ChatMessage: feedback must be 'up' or 'down', got {feedback!r}")
    if not isinstance(pending, (bool, str)):
        raise ValueError(f"ChatMessage: pending must be True, False or a status text, got {pending!r}")
    if not isinstance(streaming, bool):
        raise ValueError(f"ChatMessage: streaming must be True or False, got {streaming!r}")


def _action_flags(
    on_version: Handler | None,
    on_copy: bool,
    on_retry: Handler | None,
    on_edit: Handler | None,
    on_feedback: Handler | None,
) -> dict[str, Any]:
    """Which ready-made actions the page draws."""
    return {
        "switch": bool(on_version) or None,
        "copy": on_copy or None,
        "retry": bool(on_retry) or None,
        "edit": bool(on_edit) or None,
        "rate": bool(on_feedback) or None,
    }


class ChatMessage(Node):
    """A message. `text` is Markdown (code with a copy button); `markdown=False` shows it as plain text
    (escaped, line breaks kept). The user sits on the right, in a bubble;
    the assistant on the left, without a bubble; `system` is a centered notice.

    `avatar` is an image (`src`) or `True` for the initials of `name`. `pending=True` shows three animated
    dots (the reply is on its way); `pending="Searching the web…"` shows that status, shimmering, instead.
    `streaming=True` puts a blinking caret at the end of the text while it grows; with a `key=`,
    `chat_append(key, text)` adds text to it straight in the page (see `chat_append`). `meta=["Sonnet", "1.2k tokens"]`
    is a muted line under the message (texts, or `(icon, text)`). `attachments=` shows read-only chips (the same
    format as `ChatInput`). `version=(2, 3)` shows "2/3" with arrows beside the actions; `on_version` receives the
    new 1-based number.

    The children are `ChatThinking` and `ChatTool` (above the text) and loose actions (a ghost `Button`, below).
    Ready-made actions, below the message (on hover/focus; always visible on the last): `on_copy=True` copies the text
    without going to Python; `on_retry` (no data); `on_edit` (only `role="user"`: the bubble becomes a field, Enter
    confirms and the handler receives the new text, Esc cancels); `on_feedback` receives "up" or "down" and
    `feedback=` marks the current one. `ChatSources` below the text lists the sources.
    `actions_visible="hover"` (default) shows the loose actions like the ready-made ones; `"always"` keeps them
    all showing."""

    kind = "chat-message"

    def __init__(
        self,
        text: str = "",
        *actions: Any,
        role: ChatRole = "assistant",
        name: str | None = None,
        avatar: str | bool | None = None,
        time: str | None = None,
        pending: bool | str = False,
        streaming: bool = False,
        meta: Iterable[Any] = (),
        attachments: Iterable[Any] = (),
        version: tuple[int, int] | None = None,
        on_version: Handler | None = None,
        markdown: bool = True,
        on_copy: bool = False,
        on_retry: Handler | None = None,
        on_edit: Handler | None = None,
        on_feedback: Handler | None = None,
        feedback: Literal["up", "down"] | None = None,
        actions_visible: Literal["hover", "always"] = "hover",
        **props: Any,
    ) -> None:
        _check_message(
            role=role,
            markdown=markdown,
            on_edit=on_edit,
            feedback=feedback,
            pending=pending,
            streaming=streaming,
            actions_visible=actions_visible,
        )
        steps = _version(version)
        key = props.get("key")
        if on_version and not steps:
            raise ValueError("ChatMessage: on_version needs version=(current, total)")
        super().__init__(
            *actions,
            text=text,
            html=render_markdown(text) if markdown else _plain(text),
            role=role,
            name=name,
            avatar=avatar if isinstance(avatar, str) else None,
            initials=_initials(name or "") if avatar is True else None,
            time=time,
            pending=pending or None,
            streaming=streaming or None,
            meta=_meta(meta) or None,
            attachments=_chips(tuple(attachments), "ChatMessage") or None,
            version=steps,
            **_action_flags(on_version, on_copy, on_retry, on_edit, on_feedback),
            feedback=feedback,
            actions_visible=actions_visible if actions_visible != "hover" else None,
            **props,
        )
        if key is not None and streaming:  # a rebuilt streaming message asks for the text `chat_append` added
            self.on("ready", lambda state: _stream_replay(key))
        self._bind_actions(on_retry, on_edit, on_feedback, on_version, steps[1] if steps else 0)

    def _bind_actions(
        self,
        on_retry: Handler | None,
        on_edit: Handler | None,
        on_feedback: Handler | None,
        on_version: Handler | None,
        total: int,
    ) -> None:
        self.on("retry", on_retry)
        self.on("edit", on_edit, clean=_clean_message)
        self.on("feedback", on_feedback, clean=lambda data: _clean_choice(data, _FEEDBACK))
        self.on("version", on_version, clean=lambda data: _clean_version(data, total))


class ChatInput(Node):
    """Send field: grows up to a limit, Enter sends, Shift+Enter breaks the line; the send button stays
    disabled with empty text. `loading=True` swaps send for a stop button (`on_stop`).

    `ChatInput(s.composer, on_submit=Chat.send, loading=s.busy, on_stop=Chat.stop)`: `on_submit` receives the text;
    storing and clearing the draft is up to the handler (the field clears itself on screen).

    Attachments: `attachments=` is the list (names, or `(name, size in bytes)`) shown as removable chips above
    the text; `on_remove(state, index)` removes one. With `on_attach` the field gets the paperclip button (opens the
    picker), accepts pasted images and dropped files, and the handler receives a tuple of dicts `{"name", "size",
    "type"}` (plus
    `"path"` when the file came from the dialog or a drag in native mode; pasted images and drags under `--web`
    have no path). Storing the list is up to the handler. With an attachment, sending works even with empty text.
    With `read=True`, under `--web` too the handler gets a `"path"`: the page sends each file (up to `max_read`
    bytes, see `uploads.py`) to a temp folder first, as `FileUpload(read=True)` does.

    Children are `controls`, in the bottom row left of the send button: a model `Select`, a `Toggle`, a `ChatUsage`...
    `tools=[ChatToolOption("search", "Search", icon="globe", checked=True), ...]` adds a Tools menu with a checkable
    item each, first among the controls; `on_tools(state, id, checked)` receives the tool and its new state.
    `queue=True` keeps sending open while `loading` (the stop button shows and Enter or the send button still call
    `on_submit`): for an app that queues messages while a run streams.

    Triggers: `/` at the very start of the text opens `commands` and `@` (at the start or after a space) opens
    `mentions`, filtered as the person types. Items are `"name"`, `(name, description)` or `(name, description,
    icon)`, with no spaces in the name. Picking a mention inserts `@value `; picking a command inserts `/name `, or,
    with `on_command(state, name)` (always one of the offered), removes the typed token and calls it.
    `on_mention_query(state, text)` receives what follows the `@` (after a pause) so the app can search and update
    `mentions`; the page then trusts the list and does not filter it."""

    kind = "chat-input"

    def __init__(
        self,
        target: Any = "",
        *controls: Any,
        on_submit: Handler | None = None,
        placeholder: str | None = None,
        disabled: bool | None = None,
        loading: bool = False,
        queue: bool = False,
        on_stop: Handler | None = None,
        on_change: Handler | None = None,
        attachments: tuple[Any, ...] | list[Any] = (),
        on_attach: Handler | None = None,
        on_remove: Handler | None = None,
        tools: Iterable[ChatToolOption] = (),
        on_tools: Handler | None = None,
        commands: Iterable[Any] = (),
        mentions: Iterable[Any] = (),
        on_command: Handler | None = None,
        on_mention_query: Handler | None = None,
        read: bool = False,
        max_read: int = MAX_READ,
        **props: Any,
    ) -> None:
        current, setter = bind(target, kind="ChatInput")
        chips = _chips(tuple(attachments))
        offered = _commands(commands)
        if on_command and not offered:
            raise ValueError("ChatInput: on_command needs commands")
        offered_tools = tuple(tools)
        if bool(offered_tools) != bool(on_tools):
            raise ValueError("ChatInput: tools and on_tools go together")
        if on_tools:
            controls = (tools_menu(offered_tools, on_tools), *controls)
        super().__init__(
            *controls,
            value=str(current),
            commands=offered or None,
            mentions=_mentions(mentions) or None,
            run_command=bool(on_command) or None,
            search_mentions=bool(on_mention_query) or None,
            placeholder=placeholder,
            disabled=disabled,
            loading=loading or None,
            queue=queue or None,
            attachments=chips or None,
            attachable=bool(on_attach) or None,
            **read_props("ChatInput", read and bool(on_attach), max_read),
            **props,
        )
        self.on("change", on_change or _clean_handler(_clean_text, setter))
        self.on("submit", on_submit, clean=lambda data: _clean_message(data, allow_empty=bool(chips)))
        self.on("stop", on_stop)
        self.on("remove", on_remove, clean=lambda data: _clean_index(data, len(chips)))
        self.on("command", on_command, clean=lambda data: _clean_choice(data, tuple(c["name"] for c in offered)))
        self.on("mention_query", on_mention_query, clean=_clean_query)
        if on_attach:
            self._wire_attach(on_attach, disabled)

    def _wire_attach(self, on_attach: Handler, disabled: bool | None) -> None:
        def picked(state: Any, paths: Any) -> None:  # the native picker and drag deliver paths
            paths = paths if isinstance(paths, (list, tuple)) else ()
            kept = _accepted(paths, ())[:_MAX_FILES]
            if files := tuple(_file_info(p) for p in kept):
                deliver(on_attach, files)
            _discard(p for p in paths if p not in kept)  # received and not delivered (past the limit, not a file)

        self.on("attach", on_attach, clean=_clean_files)  # paste and (under --web) drop: only what the page knows
        self.on("pick", lambda state: None if disabled else open_file(picked, multiple=True))
        self.on("drop", lambda state, paths: _discard(paths) if disabled else picked(state, paths))


def _clean_index(data: object, size: int) -> int:
    if isinstance(data, bool) or not isinstance(data, int) or not 0 <= data < size:
        raise ValueError("attachment index expected")
    return data


class ChatThinking(Node):
    """Collapsible block with the agent reasoning, inside a `ChatMessage`. `text` is Markdown; opens on its own
    with `open=True`. With `pending=True` the title is an animated "Thinking…"; otherwise "Thought for Ns"
    (`duration` in seconds) or just "Thoughts"."""

    kind = "chat-thinking"

    def __init__(
        self, text: str = "", *, open: bool = False, duration: float | None = None, pending: bool = False, **props: Any
    ) -> None:
        if duration is not None and (isinstance(duration, bool) or not duration >= 0):
            raise ValueError("ChatThinking: duration is a number of seconds, 0 or more")
        super().__init__(
            html=render_markdown(text), open=open or None, duration=duration, pending=pending or None, **props
        )


class ChatTool(Node):
    """An agent tool call, inside a `ChatMessage`: a line with the name and the state icon
    (`status`: "running", "waiting", "done" or "error"), collapsible, with `input` and `output` in code blocks (text,
    or anything that becomes JSON).

    `status="waiting"` asks for approval: the block opens on the input with Allow and Deny buttons, one for each of
    `on_approve` and `on_deny` given (handlers take no data); the app then changes the status."""

    kind = "chat-tool"

    def __init__(
        self,
        name: str,
        *,
        status: ToolStatus = "running",
        input: Any = None,
        output: Any = None,
        on_approve: Handler | None = None,
        on_deny: Handler | None = None,
        **props: Any,
    ) -> None:
        if status not in _STATUSES:
            raise ValueError(f"ChatTool: status must be 'running', 'waiting', 'done' or 'error', got {status!r}")
        super().__init__(
            name=name,
            status=status,
            input=_text_or_json(input),
            output=_text_or_json(output),
            approve=bool(on_approve) or None,
            deny=bool(on_deny) or None,
            **props,
        )
        self.on("approve", on_approve)
        self.on("deny", on_deny)


class ChatSuggestions(Node):
    """Suggestion chips: clicking emits `on_pick(state, text)`, always one of those offered. Use in the empty state of
    a `Chat` or above the `ChatInput`.

    `ChatSuggestions("Summarize the text", "Explain the error", on_pick=Chat.send)`"""

    kind = "chat-suggestions"

    def __init__(self, *texts: str, on_pick: Handler | None = None, **props: Any) -> None:
        if not all(isinstance(t, str) and t for t in texts):
            raise ValueError("ChatSuggestions: each suggestion is a non-empty text")
        super().__init__(items=list(texts), **props)
        self.on("pick", on_pick, clean=lambda data: _clean_choice(data, texts))
