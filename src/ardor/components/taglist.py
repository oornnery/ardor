"""`TagList`: tags with their counts, a click selects (several at once); and `count_tags`."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Iterable
from typing import Any, Literal

from ._validate import Handler
from .content import Badge
from .form import Toggle
from .layout import Row

__all__ = ["TagList", "count_tags"]
MAX_TAGS = 500  # tags in a list
MAX_TAG = 64  # characters of a tag


def count_tags(items: Iterable[Iterable[str]]) -> tuple[tuple[str, int], ...]:
    """How many items hold each tag: `count_tags([("a", "b"), ("a",)])` is `(("a", 2), ("b", 1))`.

    The most used tag comes first; the same count sorts by name. A tag repeated inside one item counts once.
    """
    count = Counter(tag for tags in items for tag in set(tags))
    return tuple(sorted(count.items(), key=lambda pair: (-pair[1], pair[0])))


def _check(tags: Iterable[Any]) -> list[tuple[str, int]]:
    out = []
    for item in tags:
        ok = isinstance(item, (tuple, list)) and len(item) == 2
        tag, n = item if ok else ("", -1)
        if (
            not (isinstance(tag, str) and 0 < len(tag) <= MAX_TAG)
            or isinstance(n, bool)
            or not isinstance(n, int)
            or n < 0
        ):
            raise ValueError(f"TagList: each tag is (name, count) with a name up to {MAX_TAG} characters")
        out.append((tag, n))
    if len(out) > MAX_TAGS or len({t for t, _ in out}) != len(out):
        raise ValueError(f"TagList: up to {MAX_TAGS} tags, each once")
    return out


def _toggled(tag: str, selected: tuple[str, ...]) -> Callable[[Any], tuple[str, ...]]:
    def clean(data: Any) -> tuple[str, ...]:
        if not isinstance(data, bool):
            raise ValueError("boolean expected")
        return (*(t for t in selected if t != tag), *((tag,) if data else ()))

    return clean


class TagList(Row):
    """Tags with counts: `TagList(count_tags(notes), selected=S.tags, on_select=Notes.pick_tags)`.

    `tags` are `(name, count)` pairs; `sort` is `"count"` (the most used first, the default) or `"name"`. Each tag is a
    toggle (the look of `Toggle`) that shows its count. A click calls `on_select(state, selected)` with the new tuple
    of selected tags, in the order they were picked; only a listed tag can be selected. Without `on_select` the tags
    are plain `Badge`s. `selected` must hold listed tags.
    """

    def __init__(
        self,
        tags: Iterable[tuple[str, int]],
        selected: Iterable[str] = (),
        on_select: Handler | None = None,
        *,
        sort: Literal["count", "name"] = "count",
        **props: Any,
    ) -> None:
        if sort not in ("count", "name"):
            raise ValueError(f"TagList: sort is 'count' or 'name', got {sort!r}")
        rows = _check(tags)
        chosen = tuple(dict.fromkeys(selected))
        if unknown := next((t for t in chosen if t not in {r[0] for r in rows}), None):
            raise ValueError(f"TagList: selected {unknown!r} is not a listed tag")
        rows.sort(key=(lambda r: (-r[1], r[0])) if sort == "count" else (lambda r: r[0]))
        if on_select is None:
            nodes = [Badge(f"{tag} {n}", tone="default" if tag in chosen else "secondary") for tag, n in rows]
        else:
            nodes = [
                Toggle(tag in chosen, f"{tag} {n}", key=f"tag-{tag}").on(
                    "change", on_select, clean=_toggled(tag, chosen), echo=True
                )
                for tag, n in rows
            ]
        super().__init__(*nodes, gap=1, wrap=True, cls=f"ui-tag-list {props.pop('cls', '')}".strip(), **props)
