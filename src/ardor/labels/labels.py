"""The text the library draws itself, by stable key: the English source of truth for translators.

A key is `group.name`; a value is a string with `{name}` holes, or `{"one": ..., "other": ...}` when the text depends
on a count (`t("x", count=2)`). `App(labels={"dialog.cancel": "Annuler"})` replaces any of them; an unknown key
raises `ValueError` with the nearest names. `ardor.label_keys()` returns this table. Portuguese ships built in
(`pt.py`); it is picked when the locale's language is `pt`. A `label=` or `placeholder=` passed to a component
always wins over the catalogue.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from difflib import get_close_matches
from typing import Any

from .en import LABELS

type Label = str | Mapping[str, str]
_HOLE = re.compile(r"\{(\w+)\}")
NEAREST = 3  # how many close keys an unknown key error lists

CATALOGUE: dict[str, Label] = dict(LABELS)


def label_keys() -> dict[str, Label]:
    """Every label of the library with its English text: the list a translator starts from."""
    return dict(CATALOGUE)


def check_keys(labels: Mapping[str, Any]) -> dict[str, Label]:
    """`App(labels=...)`: the same mapping, or `ValueError` naming the keys that do not exist."""
    unknown = [key for key in labels if key not in CATALOGUE]
    if unknown:
        hints = [
            f"{key!r} (did you mean {', '.join(get_close_matches(key, CATALOGUE, NEAREST)) or 'no close key'}?)"
            for key in unknown
        ]
        raise ValueError(f"unknown label keys: {'; '.join(hints)}")
    return dict(labels)


def plain(entry: Label, params: Mapping[str, Any], *, zero_is_one: bool = False) -> str:
    """The final text of one label: the plural form for `count`, then the holes filled."""
    if not isinstance(entry, str):
        count = params.get("count")
        entry = entry["one" if count == 1 or (count == 0 and zero_is_one) else "other"]
    return _HOLE.sub(lambda m: str(params.get(m.group(1), "")), entry)
