"""Extras: Fieldset, Banner, DescriptionList, RelativeTime e FileDrop."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping
from datetime import datetime
from pathlib import Path
from typing import Any, Literal

from ..effects.effects import _discard, deliver, open_file, toast
from ..icons import icon_svg
from ..l10n import format_datetime, pick, t
from ..tree import Node
from ..uploads import MAX_READ, read_props
from .content import AlertTone
from .markdown import inline_html

type Handler = Callable[..., Any]

# ---------------------------------------------------------------- Fieldset


class Fieldset(Node):
    """Group of fields with legend and description (a real `<fieldset>`): `disabled=True` disables the children.

    `with Fieldset(legend="Address", description="Where to deliver."): yield Input(...)`
    """

    kind = "fieldset"

    def __init__(
        self,
        *children: Any,
        legend: str | None = None,
        description: str | None = None,
        disabled: bool | None = None,
        **props: Any,
    ) -> None:
        super().__init__(
            *children,
            legend=legend,
            description=description,
            description_html=inline_html(description),
            disabled=disabled,
            **props,
        )


# ---------------------------------------------------------------- Banner


class Banner(Node):
    """Notice strip at the top of the page, with the `Alert` tone. `on_close` shows the close button.

    `Banner("New version available.", tone="info", icon="info", on_close=App.dismiss)`
    """

    kind = "banner"

    def __init__(
        self,
        text: str,
        *,
        tone: AlertTone = "default",
        icon: str | None = None,
        on_close: Handler | None = None,
        close_label: str | None = None,
        **props: Any,
    ) -> None:
        super().__init__(
            text=text,
            tone=tone,
            icon=icon_svg(icon) if icon else None,
            close_label=pick(close_label, "alert.close"),
            **props,
        )
        self.on("close", on_close)


# ---------------------------------------------------------------- DescriptionList


class DescriptionList(Node):
    """Label: value pairs in a `<dl>`. Accepts a dict or a list of pairs.

    `DescriptionList({"Name": "Ann", "Plan": "Pro"}, orientation="vertical")`

    `orientation="horizontal"` (default) puts the label beside the value; "vertical" stacks them. A value is text
    or a component (`{"Status": Badge("Active"), "Owner": Text("Ann", cls="font-bold")}`), shown in its place.
    """

    kind = "description-list"

    def __init__(
        self,
        items: Mapping[str, Any] | Iterable[tuple[str, Any]],
        *,
        orientation: Literal["horizontal", "vertical"] = "horizontal",
        **props: Any,
    ) -> None:
        if orientation not in ("horizontal", "vertical"):
            raise ValueError(f"DescriptionList: orientation must be 'horizontal' or 'vertical', got {orientation!r}")
        pairs = items.items() if isinstance(items, Mapping) else items
        rows = [(str(k), v) for k, v in pairs]
        parts = [v for _, v in rows if isinstance(v, Node)]  # a component value is a child: the page puts it in its row
        super().__init__(
            *parts,
            items=[[k, None if isinstance(v, Node) else str(v)] for k, v in rows],
            orientation=orientation,
            **props,
        )


# ---------------------------------------------------------------- RelativeTime

_MINUTE, _HOUR, _DAY = 60, 3600, 86400


def relative_text(when: datetime, now: datetime) -> str:
    """ "3 min ago", "in 2 days", "now": the text for the distance between the two dates, in the app's language."""
    seconds = int((now - when).total_seconds())
    span = abs(seconds)
    if span < _MINUTE:
        return t("relative.now")
    if span < _HOUR:
        label = t("relative.minutes", count=span // _MINUTE)
    elif span < _DAY:
        label = t("relative.hours", count=span // _HOUR)
    elif span < 30 * _DAY:
        label = t("relative.days", count=span // _DAY)
    elif span < 365 * _DAY:
        label = t("relative.months", count=span // (30 * _DAY))
    else:
        label = t("relative.years", count=span // (365 * _DAY))
    return t("relative.ago" if seconds > 0 else "relative.in", span=label)


class RelativeTime(Node):
    """Date as "3 min ago" (`<time>`; the full date stays in `title`). The text is computed at mount time:
    to keep it up to date, use `every` and let the view redo it.

    `RelativeTime(s.saved_at)`; `now=` fixes the "now" (useful in tests).
    """

    kind = "relative-time"

    def __init__(self, when: datetime, *, now: datetime | None = None, **props: Any) -> None:
        text = relative_text(when, now or datetime.now(when.tzinfo))
        super().__init__(text=text, datetime=when.isoformat(), full=format_datetime(when), **props)


# ---------------------------------------------------------------- FileDrop


class FileDrop(Node):
    """Area to pick files in the shadcn style. Clicking (or Enter/Space) opens the native open dialog;
    `on_pick(state, paths)` receives the tuple of paths.

    `FileDrop(on_pick=App.picked, types=("Images (*.png;*.jpg)",), multiple=True)`

    Dropping files on the area also works, but only in native mode: there pywebview delivers the real path of
    the file. Only those that exist, are files and match `types` reach `on_pick`; without `multiple`, dropping more
    than one file is refused with a notice. Under `--web` the browser does not reveal the path: dropping shows a
    notice and clicking remains the way to choose. With `read=True` it works under `--web` too: the page sends the
    files (up to `max_read` bytes each, see `uploads.py`) to a temp folder and `on_pick` gets their paths, as in
    native mode; clicking opens the browser's picker and `types` filters it by extension.
    """

    kind = "file-drop"

    def __init__(
        self,
        *,
        on_pick: Handler,
        title: str | None = None,
        description: str | None = None,
        icon: str = "upload",
        types: tuple[str, ...] = (),
        multiple: bool = False,
        disabled: bool | None = None,
        read: bool = False,
        max_read: int = MAX_READ,
        **props: Any,
    ) -> None:
        extensions = ",".join(sorted(_suffixes(types)))
        super().__init__(
            title=pick(title, "filedrop.title"),
            description=description,
            icon=icon_svg(icon),
            disabled=disabled,
            **read_props("FileDrop", read, max_read, accept=extensions, multiple=multiple),
            **props,
        )

        def open_dialog(state: Any) -> None:
            open_file(on_pick, types=types, multiple=multiple)

        def dropped(state: Any, names: Any) -> None:
            names = names if isinstance(names, (list, tuple)) else ()
            paths = [] if disabled else _accepted(names, types)
            if not disabled and not paths:
                toast(t("filedrop.none_accepted"), description=_wanted(types))
            elif len(paths) > 1 and not multiple:
                toast(t("filedrop.single"))
                paths = []
            elif paths:
                deliver(on_pick, tuple(paths))
            _discard(n for n in names if n not in paths)  # what was received and not delivered

        self.on("click", open_dialog)
        self.on("drop", dropped)  # the page never sends `drop`: the native transport calls it, with the real path


def _suffixes(types: tuple[str, ...]) -> set[str]:
    """The extensions of the dialog filters ("Images (*.png;*.jpg)"); empty when any file will do."""
    found = {f".{ext.lower()}" for text in types for ext in re.findall(r"\*\.(\w+)", text)}
    return set() if any("*.*" in text for text in types) else found


def _wanted(types: tuple[str, ...]) -> str | None:
    return t("filedrop.types", types=", ".join(sorted(_suffixes(types)))) if _suffixes(types) else None


def _accepted(names: Any, types: tuple[str, ...]) -> list[str]:
    """The paths that are real files and match `types`; the rest (odd text, folder) is dropped."""
    suffixes = _suffixes(types)
    paths: list[str] = []
    for name in names if isinstance(names, (list, tuple)) else ():
        path = Path(name) if isinstance(name, str) and name else None
        if path and path.is_absolute() and path.is_file() and (not suffixes or path.suffix.lower() in suffixes):
            paths.append(str(path))
    return paths
