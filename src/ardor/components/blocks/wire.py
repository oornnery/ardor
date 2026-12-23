"""`BlockEditor` events as they travel: the page sends what changed, Python merges and validates it.

`change` carries `{"order": [id, ...] | None, "blocks": [...]}`: the ids of the new document in order (`None` when
the sequence did not change) and a dict for each block that is new (all fields) or changed (`id` plus the fields
that changed). Every id of `order` must be a block the document holds or one of `blocks`: the page cannot name what
neither side has. With `gone`, the ids the page removed, the change may be older than the document the app holds now,
and it is read over that one (`_late`). A plain list of blocks (the whole document) is still accepted. `on_blocks` gets
the same event as a list of `BlockChange`.
"""

from __future__ import annotations

from bisect import bisect_left
from collections.abc import Callable, Collection
from dataclasses import dataclass, fields
from typing import Any, Literal

from ...tree import Args
from .media import MAX_SRC
from .model import BLOCK_FIELDS, CONTAINERS, MAX_BLOCKS, NO_TEXT, Block, block_json, check_tree, clean_blocks

FIELDS = frozenset(f.name for f in fields(Block))
OWNED = tuple((name, types, Block.__dataclass_fields__[name].default) for name, types in BLOCK_FIELDS.items())
REMOTE = ("http://", "https://")  # the address a page may bring; anything else is a local file
MAX_TOTAL_SRC = 25_000_000  # characters of picture data and addresses in a whole document


@dataclass(frozen=True, slots=True)
class BlockChange:
    """One change to a document, for an app that stores each block on its own (`on_blocks`).

    `kind` is `"add"`, `"update"`, `"remove"` or `"move"`. `block` is the block as it is now (`None` for a removal) and
    `index` its position in the new document (`-1` for a removal).
    """

    kind: Literal["add", "update", "remove", "move"]
    id: str
    block: Block | None = None
    index: int = -1


def _local(b: Block) -> dict[str, str]:
    """The addresses of a block only the app may give, by field: not on the web, nor a picture's data. (A picture
    keeps the `Image` check only.)"""
    out = {}
    if b.src and b.type != "image" and not b.src.strip().lower().startswith(REMOTE):
        out["src"] = b.src
    if b.image and not b.image.strip().lower().startswith((*REMOTE, "data:image/")):
        out["image"] = b.image
    return out


def _check_origin(held: dict[str, Block], blocks: list[Block]) -> None:
    """A local address (`file:` or a path) the page puts on a block must be one the document already holds: the page
    keeps what the app put there and never names a new file."""
    known = {v for b in held.values() for v in (b.src, b.image) if v}
    for b in blocks:
        for field, value in _local(b).items():
            if value not in known:
                raise ValueError(
                    f"{field} {value!r:.60} is a local file the document does not hold; only the app adds one"
                )


def _check_refs(held: dict[str, Block], blocks: list[Block], sources: Collection[str], ids: set[str]) -> None:
    """A synced block the page makes (or whose `ref` it changes) names a block of the document as it will be (`ids`: a
    source and its copy may be pasted together) or one of `sources`."""
    for b in blocks:
        before = held.get(b.id)
        if b.type == "synced" and not (before and before.ref == b.ref) and b.ref not in ids and b.ref not in sources:
            raise ValueError(f"ref {b.ref!r:.40} is not a block this document holds")


def _check_views(held: dict[str, Block], blocks: list[Block]) -> None:
    """Only Python makes a `view` block: the page sends back the ones the document holds."""
    for b in blocks:
        before = held.get(b.id)
        if b.type == "view" and not (before and before.type == "view"):
            raise ValueError(f"block {b.id!r:.40} is a view this document does not hold; only the app adds one")


class Removed:
    """What the page took out of a document and could not add by itself (a view, a local file, a synced copy), so that
    its undo may bring it back. It lasts while the document changes only through the page: `follow` empties it when the
    app shows another one."""

    def __init__(self, items: tuple[Block, ...]) -> None:
        self.items = self.expected = items
        self.blocks: dict[str, Block] = {}

    def take(self, new: tuple[Block, ...]) -> None:
        """The page changed the document to `new`."""
        now = {b.id: b for b in new}
        for b in self.items:
            if b != now.get(b.id) and (b.type in ("view", "synced") or _local(b)):
                self.blocks.pop(b.id, None)  # the newest goes last
                self.blocks[b.id] = b
        while len(self.blocks) > MAX_BLOCKS:
            del self.blocks[next(iter(self.blocks))]
        self.expected = new

    def follow(self, old: Removed) -> None:
        """`old` is the same editor in the previous build."""
        if self.items in (old.items, old.expected):
            self.blocks, self.expected = old.blocks, old.expected


def _check_total(blocks: tuple[Block, ...]) -> None:
    if sum(len(b.src) + len(b.image) for b in blocks) > MAX_TOTAL_SRC:
        raise ValueError(f"a document holds up to {MAX_TOTAL_SRC} characters of picture data and addresses")


def _delta(held: dict[str, Block], raw_blocks: Any) -> dict[str, Block]:
    sent: dict[str, Block] = {}
    for raw in raw_blocks:
        if not isinstance(raw, dict) or not set(raw) <= FIELDS or not isinstance(raw.get("id"), str):
            raise ValueError("invalid block")
        if raw["id"] in sent:
            raise ValueError("duplicate block ids")
        if any(isinstance(raw.get(f), str) and len(raw[f]) > MAX_SRC for f in ("src", "image")):
            raise ValueError("image too large")  # the page's own cap; a larger one the app holds is never resent
        before = held.get(raw["id"])
        try:
            sent[raw["id"]] = Block(**((block_json(before) if before else {}) | raw))
        except TypeError as exc:  # missing field (the `type` of a new block)
            raise ValueError("invalid block") from exc
    return sent


def _check(known: dict[str, Block], blocks: list[Block], sources: Collection[str], out: tuple[Block, ...]) -> None:
    _check_origin(known, blocks)
    _check_refs(known, blocks, sources, {b.id for b in out})
    _check_views(known, blocks)
    _check_total(out)


def _envelope(data: Any) -> tuple[list[Any] | None, list[Any], list[Any] | None]:
    """`order`, `blocks` and `gone` of a delta, with their shape and size checked."""
    if not isinstance(data, dict) or set(data) - {"gone"} != {"order", "blocks"}:
        raise ValueError("invalid change")
    order, raw_blocks, gone = data["order"], data["blocks"], data.get("gone")
    if gone is not None and not (isinstance(gone, list) and all(isinstance(i, str) for i in gone)):
        raise ValueError("invalid change")
    if not isinstance(raw_blocks, list) or len(raw_blocks) > MAX_BLOCKS:
        raise ValueError("invalid change")
    if order is not None and (not isinstance(order, list) or len(order) > MAX_BLOCKS):
        raise ValueError("invalid change")
    return order, raw_blocks, gone


def _fit(before: Block, raw: dict[str, Any]) -> dict[str, Any]:
    """The patch `raw` without what the type of the block does not take: the app may have changed it since."""
    was = block_json(before)
    now = was | raw
    for name, types, default in OWNED:
        if name in now and now["type"] not in types:
            now[name] = default
    if now["type"] in (*NO_TEXT, "divider"):
        now["text"] = ""
    elif now["type"] != "code" and isinstance(now.get("text"), str):
        now["text"] = now["text"].replace("\n", " ")
    return {k: v for k, v in now.items() if k in raw or v != was.get(k, getattr(before, k))}


def _late_order(items: tuple[Block, ...], order: list[Any], new: Collection[str], gone: list[Any]) -> list[str]:
    """`order` less what the app removed, with what it added in the place it gave it: above the same block."""
    held = {b.id for b in items}
    ids = [i for i in order if isinstance(i, str) and (i in held or i in new)]
    here, out = set(ids), set(gone)
    above: dict[str, list[str]] = {}  # id -> the added ones right above it, from the bottom up ("" is the end)
    under = ""
    for b in reversed(items):
        if b.id in here:
            under = b.id
        elif b.id not in out:
            above.setdefault(under, []).append(b.id)
    return [x for i in (*ids, "") for x in (*reversed(above.get(i, [])), i) if x]


def _late(
    items: tuple[Block, ...], order: list[Any] | None, raw_blocks: list[Any], gone: list[Any]
) -> tuple[list[str] | None, list[Any]]:
    """A change the page made before it saw this document of the app, in the terms of this document: what the app
    removed stays out and what it added stays in. A patch of a block the app removed has only some of the fields. The
    page does the same (blocks/merge.js)."""
    held = {b.id: b for b in items}
    patches: dict[str, dict[str, Any]] = {}
    for raw in raw_blocks:
        if not isinstance(raw, dict) or not set(raw) <= FIELDS or not isinstance(raw.get("id"), str):
            raise ValueError("invalid block")
        if raw["id"] in patches:
            raise ValueError("duplicate block ids")
        if before := held.get(raw["id"]):
            patches[before.id] = _fit(before, raw)
        elif order is not None and set(raw) == FIELDS:
            patches[raw["id"]] = raw
    ids = None if order is None else _late_order(items, order, patches, gone)
    _late_parents(held, patches, list(held) if ids is None else ids)
    return ids, list(patches.values())


def _late_parents(held: dict[str, Block], patches: dict[str, dict[str, Any]], ids: list[str]) -> None:
    """A block whose toggle or column is gone goes to the top level."""
    there = set(ids)

    def value(i: str, name: str) -> Any:
        patch = patches.get(i, {})
        return patch[name] if name in patch else getattr(held.get(i), name, None)

    for i in ids:
        parent, col = value(i, "parent"), value(i, "col")
        if not parent or not isinstance(parent, str) or not isinstance(col, int):
            continue
        kind = value(parent, "type") if parent in there else ""
        cols = value(parent, "cols") if kind == "columns" else 1
        last = cols - 1 if isinstance(cols, int) else col  # `Block` refuses the rest
        if kind not in CONTAINERS:
            patches.setdefault(i, {"id": i}).update(parent="", col=0)
        elif col > last:
            patches.setdefault(i, {"id": i}).update(col=last)


def _new_ids(
    items: tuple[Block, ...], held: dict[str, Block], sent: dict[str, Block], order: list[Any] | None
) -> list[str]:
    """The ids of the new document in order; each block held or sent, and each sent one placed."""
    if order is None:
        if unknown := [i for i in sent if i not in held]:
            raise ValueError(f"block id {unknown[0]!r:.40} is not in the document: send `order` with it")
        return [b.id for b in items]
    if not all(isinstance(i, str) for i in order) or len(set(order)) != len(order):
        raise ValueError("`order` must list each block id once")
    if unknown := [i for i in order if i not in held and i not in sent] or [i for i in sent if i not in set(order)]:
        raise ValueError(f"block id {unknown[0]!r:.40} is not in the document or not in `order`")
    return order


def merge(
    items: tuple[Block, ...], data: Any, sources: Collection[str] = (), removed: Removed | None = None
) -> tuple[Block, ...]:
    """The document the page means: `items` with `data` applied (see the module doc); any defect raises ValueError.
    `sources` are the ids of the blocks the editor gets from other documents: a synced block may point at them.
    `removed` holds what the page may bring back."""
    held = {b.id: b for b in items}
    known = (removed.blocks if removed else {}) | held
    if isinstance(data, (list, tuple)):  # the whole document: the same origin and size checks as a delta
        whole = clean_blocks(data)
        _check(known, list(whole), sources, whole)
        return whole
    order, raw_blocks, gone = _envelope(data)
    if gone is not None:
        order, raw_blocks = _late(items, order, raw_blocks, gone)
    sent = _delta(held, raw_blocks)
    ids = _new_ids(items, held, sent, order)
    out = tuple(sent[i] if i in sent else held[i] for i in ids)
    check_tree({b.id: b for b in out})
    _check(known, list(sent.values()), sources, out)
    return out


def page_cleaner(
    items: tuple[Block, ...], sources: Collection[str] = (), removed: Removed | None = None
) -> Callable[[Any], tuple[Block, ...]]:
    """Validates what the page sends on `change`: the whole document as `items` would be after the event."""

    def clean(data: Any) -> tuple[Block, ...]:
        new = merge(items, data, sources, removed)
        if removed:
            removed.take(new)
        return new

    return clean


def _moved(old_ids: list[str], new_ids: list[str]) -> set[str]:
    """The ids that changed place: those outside the longest run that kept its relative order."""
    where = {i: n for n, i in enumerate(old_ids)}
    common = [i for i in new_ids if i in where]
    tails: list[int] = []  # smallest tail of an increasing run of each length
    link: list[int] = []  # index in `common` of the previous element of the run each element ends
    best: list[int] = []  # index in `common` of the tail of each length
    for n, i in enumerate(common):
        at = bisect_left(tails, where[i])
        link.append(best[at - 1] if at else -1)
        if at == len(tails):
            tails.append(where[i])
            best.append(n)
        else:
            tails[at], best[at] = where[i], n
    keep: set[str] = set()
    n = best[-1] if best else -1
    while n >= 0:
        keep.add(common[n])
        n = link[n]
    return {i for i in common if i not in keep}


def block_changes(old: tuple[Block, ...], new: tuple[Block, ...]) -> list[BlockChange]:
    """What took `old` to `new`: removals, additions, updates and moves, in that order."""
    before = {b.id: b for b in old}
    after = {b.id: b for b in new}
    index = {b.id: n for n, b in enumerate(new)}
    moved = _moved([b.id for b in old], [b.id for b in new])
    out = [BlockChange("remove", i) for i in before if i not in after]
    out += [BlockChange("add", b.id, b, index[b.id]) for b in new if b.id not in before]
    out += [BlockChange("update", b.id, b, index[b.id]) for b in new if b.id in before and before[b.id] != b]
    out += [BlockChange("move", i, after[i], index[i]) for i in index if i in moved]
    return out


def changes_cleaner(
    items: tuple[Block, ...], sources: Collection[str] = (), removed: Removed | None = None
) -> Callable[[Any], list[BlockChange]]:
    """Validates what the page sends and gives the handler of `on_blocks` the list of changes."""
    clean = page_cleaner(items, sources, removed)
    return lambda data: block_changes(items, clean(data))


def source_cleaner(sources: dict[str, tuple[Block, ...]]) -> Callable[[Any], Args]:
    """Validates an edit of a source from another document, `{"id", "order", "blocks"}`, and gives `on_source` its
    `(source_id, changes)`. Only changes to blocks the source holds are accepted: the page adds, removes and moves
    nothing there, and no synced block."""

    def clean(data: Any) -> Args:
        if not isinstance(data, dict) or set(data) - {"gone"} != {"id", "order", "blocks"} or data["order"] is not None:
            raise ValueError("invalid source change")
        held = sources.get(data["id"]) if isinstance(data["id"], str) else None
        if held is None:
            raise ValueError("not a source this editor holds")
        new = merge(held, {k: v for k, v in data.items() if k != "id"})
        if any(b.type == "synced" for b in new):
            raise ValueError("a source holds no synced block")
        return Args((data["id"], block_changes(held, new)))

    return clean
