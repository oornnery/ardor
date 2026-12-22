"""The locale and labels of the running app, for the code that renders.

The session sets them around every job (`using`); outside a session they are the defaults.
"""

from __future__ import annotations

from collections.abc import Generator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import Any

from ..labels.labels import CATALOGUE, Label, plain
from ..labels.pt import PT
from .locale import DEFAULT, Locale


@dataclass(frozen=True, slots=True)
class L10n:
    """What an app is localised to: the `Locale` and the final text of every label."""

    locale: Locale = DEFAULT
    labels: Mapping[str, Label] = field(default_factory=lambda: dict(CATALOGUE))

    @classmethod
    def build(cls, locale: Locale | str, overrides: Mapping[str, Label] | None = None) -> L10n:
        loc = Locale.of(locale)
        labels = dict(CATALOGUE) | (PT if loc.language == "pt" else {}) | dict(overrides or {})
        return cls(loc, labels)

    def to_json(self) -> dict[str, Any]:
        return {"locale": self.locale.to_json(), "labels": dict(self.labels)}


_active: ContextVar[L10n | None] = ContextVar("ardor_l10n", default=None)
_DEFAULT = L10n()


def current() -> L10n:
    return _active.get() or _DEFAULT


def activate(bundle: L10n) -> None:
    _active.set(bundle)


@contextmanager
def using(bundle: L10n) -> Generator[None]:
    token = _active.set(bundle)
    try:
        yield
    finally:
        _active.reset(token)


def t(key: str, **params: Any) -> str:
    """The text of a label in the app's language: `t("common.cancel")`, `t("grid.delete_rows", count=3)`. `count`
    picks the plural form (`one` / `other`); the other params fill the `{name}` holes."""
    bundle = current()
    return plain(bundle.labels[key], params, zero_is_one=bundle.locale.names.zero_is_one)


def pick(value: str | None, key: str, **params: Any) -> str:
    """What a component shows: the argument the app passed, or the catalogue's text when it passed none."""
    return t(key, **params) if value is None else value
