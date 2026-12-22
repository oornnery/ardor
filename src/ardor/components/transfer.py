"""Moving things: `FileUpload` (file drop area) and `TransferList` (two lists with moving between them)."""

from __future__ import annotations

import mimetypes
from collections.abc import Iterable
from typing import Any

from ..effects.effects import _discard, deliver, open_file, toast
from ..icons import icon_svg
from ..l10n import pick, t
from ..tree import Node, bind
from ..uploads import MAX_READ, read_props
from ._validate import _choice_cleaner, _options, _values
from .chat.chat import _clean_files, _clean_index, _clean_name, _file_info, _size_text
from .extras import _accepted
from .form import Handler

_MAX_FILES = 10  # per call (same limit as ChatInput)


def _kind_of(file: dict[str, Any]) -> str:
    return file.get("type") or mimetypes.guess_type(file["name"])[0] or ""


def _fits(file: dict[str, Any], accept: tuple[str, ...]) -> bool:
    """`accept` as in `<input>`: `.png`, `image/*` or `image/png`."""
    name, kind = file["name"].lower(), _kind_of(file).lower()
    return not accept or any(
        name.endswith(a) if a.startswith(".") else kind.startswith(a[:-1]) if a.endswith("/*") else kind == a
        for a in accept
    )


def _extensions(accept: tuple[str, ...]) -> set[str]:
    """The extensions the native dialog needs (it only filters by `*.ext`), from `accept`."""
    found: set[str] = set()
    for a in accept:
        if a.startswith("."):
            found.add(a)
        else:
            prefix = a[:-1] if a.endswith("/*") else a
            found.update(ext for ext, kind in mimetypes.types_map.items() if kind.startswith(prefix))
    return found


def _refusal(file: dict[str, Any], accept: tuple[str, ...], max_size: int | None) -> str | None:
    """Why a file does not fit (type outside `accept`, larger than `max_size`), or None."""
    if not _fits(file, accept):
        return t("upload.type_refused", types=", ".join(accept))
    if max_size is not None and file["size"] > max_size:
        return t("upload.too_large", size=_size_text(max_size))
    return None


def _rows(files: Iterable[Any]) -> list[dict[str, Any]]:
    """The list shown: each item is a name, `(name, bytes)` or a dict from `on_files` (`name`, `size`)."""
    rows = []
    for item in files:
        if isinstance(item, dict):
            name, size = item.get("name"), item.get("size")
        else:
            name, size = (item, None) if isinstance(item, str) else item
        rows.append({"name": _clean_name(name), "size": _size_text(size) if size is not None else None})
    return rows  # no cap here: the list comes from state, and raising during drawing would freeze the screen


class FileUpload(Node):
    """File drop area (dashed, with icon, text and a "Choose" button) and the list of chosen ones.

    `FileUpload(S.files, on_files=S.add, on_remove=S.drop, multiple=True, accept=(".png", "image/*"), max_size=2**21)`.
    `files=` is the list the state holds (names, `(name, bytes)` or the dicts `on_files` received); storing and
    removing is up to the handlers. `on_files(state, files)` receives a tuple of dicts `{"name", "size", "type"}` (plus
    `"path"` when it came from the dialog or a drag in native mode, the same path as `ChatInput`); only what
    passed the rules arrives: name without `/`, `\\` or `..`, type in `accept` (as in `<input>`: extension, `image/*`),
    up to `max_size` bytes. The rest becomes a notice. `on_remove(state, index)` binds the × of each row.

    Under `--web` the page cannot tell a path. With `read=True` it sends each file (up to `max_read` bytes, at most
    `MAX_SESSION_BYTES` per session, see `uploads.py`) to a temp folder, and `on_files` gets a real `"path"` as in
    native mode; the same handler works in both. Clicking opens the browser's picker. A file that `accept` or
    `max_size` refuses is deleted at once. A file that arrives stays until the app ends, so an app that keeps
    receiving files should copy each one and then call `release_upload(path)`: that deletes it and gives its bytes
    back to the session quota (`MAX_SESSION_BYTES`), which otherwise only goes down. A pick that stalls is forgotten
    after `PENDING_MINUTES`. Without `read` nothing changes.
    """

    kind = "file-upload"

    def __init__(
        self,
        files: Iterable[Any] = (),
        *,
        on_files: Handler | None = None,
        on_remove: Handler | None = None,
        multiple: bool = False,
        accept: Iterable[str] = (),
        max_size: int | None = None,
        title: str | None = None,
        description: str | None = None,
        disabled: bool | None = None,
        read: bool = False,
        max_read: int = MAX_READ,
        **props: Any,
    ) -> None:
        types = tuple(a.lower() for a in accept)
        if max_size is not None and (isinstance(max_size, bool) or max_size <= 0):
            raise ValueError("FileUpload: max_size is a number of bytes greater than zero")
        rows = _rows(files)
        hint = description or ", ".join([*types, *([t("upload.up_to", size=_size_text(max_size))] if max_size else [])])
        super().__init__(
            files=rows or None,
            title=pick(title, "transfer.drop_title"),
            description=hint or None,
            disabled=disabled,
            removable=bool(on_remove) or None,
            upload_icon=icon_svg("upload"),
            file_icon=icon_svg("file"),
            **read_props("FileUpload", read, max_read, accept=",".join(types), multiple=multiple),
            **props,
        )
        if on_files:
            self._wire(on_files, types, max_size, multiple, bool(disabled))
        self.on("remove", on_remove, clean=lambda data: _clean_index(data, len(rows)))

    def _wire(self, on_files: Handler, types: tuple[str, ...], max_size: int | None, multiple: bool, off: bool) -> None:
        def receive(state: Any, files: tuple[dict[str, Any], ...]) -> None:
            if off or (len(files) > 1 and not multiple):
                _discard(f.get("path") for f in files)
                if not off:
                    toast(t("upload.single"))
                return
            refused = [(f, why) for f in files if (why := _refusal(f, types, max_size))]
            if refused:
                toast(t("upload.rejected"), description="; ".join(f"{f['name']}: {why}" for f, why in refused))
                _discard(f.get("path") for f, _ in refused)
            if good := tuple(f for f in files if not _refusal(f, types, max_size)):
                deliver(on_files, good)

        def picked(state: Any, paths: Any) -> None:  # the native picker and drag deliver paths
            receive(state, tuple(_file_info(p) for p in _accepted(paths, ())[:_MAX_FILES]))

        extensions = sorted(_extensions(types))
        filters = (t("upload.filter", types=";".join(f"*{e}" for e in extensions)),) if extensions else ()
        self.on("files", receive, clean=_clean_files)  # paste/drop on the page: only what it knows, never the path
        self.on("pick", lambda state: None if off else open_file(picked, types=filters, multiple=multiple))
        self.on("drop", lambda state, paths: picked(state, paths))


class TransferList(Node):
    """Two lists, available and chosen, with ticking, search on each side and moving between them.

    `TransferList([("a", "Alpha"), ("b", "Beta")], S.chosen, on_change=S.set_chosen, titles=("All", "In the group"))`.
    `value` are the chosen values, in the order they entered (a field or a tuple); `on_change(state, tuple)`
    receives the new list and only accepts values from `options`. Each side shows "n of m" (ticked of total).
    Moving all takes what the side search leaves in view. Keyboard: arrows move, space ticks, Enter moves the
    ticked ones (or the focused item) to the other side.
    """

    kind = "transfer-list"

    def __init__(
        self,
        options: Iterable[Iterable[Any]] = (),
        value: Any = (),
        *,
        on_change: Handler | None = None,
        titles: tuple[str, str] | None = None,
        searchable: bool = True,
        disabled: bool | None = None,
        **props: Any,
    ) -> None:
        titles = titles or (t("transfer.available"), t("transfer.chosen"))
        if len(titles) != 2:
            raise ValueError("TransferList: titles are two texts (available, chosen)")
        opts = _options(options)
        values = _values(opts)
        current, setter = bind(value, kind="TransferList")
        chosen = [v for v in dict.fromkeys(current) if v in values] if isinstance(current, (list, tuple)) else []
        super().__init__(
            options=opts,
            value=chosen,
            titles=list(map(str, titles)),
            searchable=searchable or None,
            disabled=disabled,
            icons={
                name: icon_svg(name)
                for name in ("chevron-right", "chevrons-right", "chevron-left", "chevrons-left", "search")
            },
            **props,
        )
        self.on("change", on_change or setter, clean=_choice_cleaner(values, multi=True))  # also holds with on_change
