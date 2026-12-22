"""Preferences kept between runs: `App(store="name")` and `app.prefs`."""

from __future__ import annotations

import json
import logging
import os
import re
import sys
import tempfile
import threading
from pathlib import Path
from typing import Any

from .l10n import PRESETS, Locale

log = logging.getLogger("ardor")
FILE = "prefs.json"
MAX_BYTES = 256 * 1024  # the file never grows past this; a bigger one on disk is ignored
DATA_FILE = "data.json"
DATA_MAX_BYTES = 16 * 1024 * 1024  # the same for `app.data`
MAX_DEPTH = 32  # lists and dicts inside one another; the JSON encoder's own limit depends on the build
THEMES = ("light", "dark", "system")
_NAME = re.compile(r"\w([\w .-]{0,62}\w)?")  # no separators, not dots only, no dot or space at the ends
WINDOWS_DEVICE = re.compile(r"(?i:con|prn|aux|nul|(?:com|lpt)[1-9\u00b9\u00b2\u00b3])")  # a file name Windows reserves


def config_dir(name: str) -> Path:
    """The folder of the app `name` in the user's config folder (the folder may not exist yet)."""
    home = Path.home()
    if sys.platform == "win32":
        root = Path(os.environ.get("APPDATA") or home / "AppData" / "Roaming")
    elif sys.platform == "darwin":
        root = home / "Library" / "Application Support"
    else:
        xdg = Path(os.environ.get("XDG_CONFIG_HOME") or ".")
        root = xdg if xdg.is_absolute() else home / ".config"  # the XDG spec: a relative path is ignored
    return root / name


class Prefs:
    """The app's saved preferences: `app.prefs.get("sidebar", True)`, `app.prefs.set("sidebar", False)`.

    Values must be JSON (`None`, bool, number, text, list, dict with text keys). With `App(store="name")` each
    `set`, `set_theme` and `set_locale` (a preset) is written to `prefs.json` in the user's config folder
    (Linux `~/.config/name/`, macOS `~/Library/Application Support/name/`, Windows `%APPDATA%\\name\\`)
    through a temp file and `os.replace`, so the file is never half-written.
    Without a store the values live in memory only.
    A missing, broken or oversized file, or a field of the wrong type, is ignored (logged as a warning).
    `store` may also be a `pathlib.Path`: the folder itself, used as given (it must not be a file).
    `app.data` is a second `Prefs` for bigger app data (results, series), kept in `data.json` with a cap of
    `DATA_MAX_BYTES` (16 MiB); it never holds the theme or the locale.
    """

    def __init__(
        self, name: str | os.PathLike[str] | None = None, *, file: str = FILE, max_bytes: int = MAX_BYTES
    ) -> None:
        self.max_bytes = max_bytes
        self._what = Path(file).stem
        if isinstance(name, os.PathLike):
            folder = Path(name)
            if folder.exists() and not folder.is_dir():
                raise ValueError(f"store= must be a folder, got the file {folder}")
            self.path: Path | None = folder / file
        elif name is not None and (
            not isinstance(name, str)
            or not _NAME.fullmatch(name)
            or WINDOWS_DEVICE.fullmatch(name.split(".")[0].rstrip())  # `con.x` is the device too
        ):
            raise ValueError(f"store= must be a plain name (letters, digits, space, _ . -), got {name!r}")
        else:
            self.path = None if name is None else config_dir(name) / file
        self.theme: str | None = None  # the mode the user chose last
        self.locale: str | None = None  # the preset name of the locale the user chose last
        self._values: dict[str, Any] = {}
        self._lock = threading.Lock()
        if self.path is not None:
            self._load(self.path)

    def get(self, key: str, default: Any = None) -> Any:
        """The saved value of `key`, or `default`."""
        with self._lock:
            return self._values.get(key, default)

    def set(self, key: str, value: Any) -> None:
        """Save `value` under `key`. A key that is not text, a value that is not JSON, or a file that would pass
        `MAX_BYTES` raises `ValueError` and changes nothing."""
        if not isinstance(key, str):
            raise ValueError(f"{self._what} key must be text, got {key!r}")
        with self._lock:
            new = {**self._values, key: value}
            self._check(new)
            self._values = new
            self._save()

    def remember_theme(self, mode: str) -> None:
        with self._lock:
            self.theme = mode
            self._save()

    def remember_locale(self, locale: Locale) -> None:
        """Keep the name of a preset; a custom `Locale` has no name to restore, so the saved one is dropped."""
        with self._lock:
            self.locale = next((name for name, preset in PRESETS.items() if preset == locale), None)
            self._save()

    def _document(self, values: dict[str, Any]) -> str:
        return json.dumps({"theme": self.theme, "locale": self.locale, "prefs": values}, allow_nan=False)

    def _check(self, values: dict[str, Any]) -> None:
        if _too_deep(values):
            raise ValueError(f"{self._what} values must be JSON nested at most {MAX_DEPTH} levels")
        try:
            text = self._document(values)
        except (TypeError, ValueError, RecursionError) as err:
            raise ValueError(f"{self._what} values must be JSON: {err}") from err
        if len(text.encode()) > self.max_bytes:
            raise ValueError(f"{self._what} too big (maximum {self.max_bytes} bytes)")

    def _load(self, path: Path) -> None:
        try:
            if path.stat().st_size > self.max_bytes:
                raise ValueError(f"bigger than {self.max_bytes} bytes")
            data = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                raise ValueError("not a JSON object")
        except FileNotFoundError:
            return
        except (OSError, ValueError, RecursionError) as err:  # ValueError covers bad JSON and bad UTF-8
            log.warning("ardor: ignoring the preferences file %s: %s", path, err)
            return
        if data.get("theme") in THEMES:
            self.theme = data["theme"]
        if isinstance(data.get("locale"), str) and data["locale"] in PRESETS:
            self.locale = data["locale"]
        saved = data.get("prefs")
        if isinstance(saved, dict):
            self._values = {k: v for k, v in saved.items() if isinstance(k, str)}
        elif saved is not None:
            log.warning("ardor: ignoring prefs in %s: not an object", path)

    def _save(self) -> None:
        """Write the file; a disk that refuses is logged, never fatal (the values stay in memory)."""
        if self.path is None:
            return
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=self.path.parent, prefix=f".{self._what}-", suffix=".tmp")
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as out:
                    out.write(self._document(self._values))
                    out.flush()
                    os.fsync(out.fileno())  # the data is on disk before the name points at it
                os.replace(tmp, self.path)
            except BaseException:
                Path(tmp).unlink(missing_ok=True)
                raise
        except OSError as err:
            log.warning("ardor: could not save the preferences file %s: %s", self.path, err)


def _too_deep(value: Any) -> bool:
    level = [value]
    for _ in range(MAX_DEPTH + 1):
        level = [
            child
            for item in level
            if isinstance(item, (dict, list, tuple))
            for child in (item.values() if isinstance(item, dict) else item)
        ]
        if not level:
            return False
    return True
