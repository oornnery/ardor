"""`AudioPlayer`: an audio file with one waveform per channel, seek and a mute per channel.

The page plays through an `<audio>` element and draws on canvas. The peaks of a PCM WAV are computed here (the stdlib,
a bounded sample of the file); other formats are decoded by the page.
"""

from __future__ import annotations

import os
import sys
import wave
from array import array
from collections.abc import Sequence
from functools import lru_cache
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit
from urllib.request import url2pathname

from ..icons import icon_svg
from ..l10n import pick
from ..tree import Node
from .pdf_view import _src

__all__ = ["AudioPlayer"]

MAX_CHANNELS = 8
NAME_MAX = 80
BUCKETS = 1000  # peaks per channel: more than the pixels of a wide track
WINDOW = 1000  # frames read per bucket at most, so an hour costs the same as a minute
CACHED = 256  # files; a page with more players than this reads them all again on each render
_ICONS = {"play": "play", "pause": "pause", "on": "volume-2", "off": "volume-x"}
_TYPECODES = {1: "B", 2: "h", 4: "i"}


def _samples(data: bytes, width: int) -> array[int]:
    """Little-endian PCM as signed numbers (8-bit stays unsigned); 24-bit keeps its two upper bytes."""
    if width == 3:
        upper = bytearray(len(data) // 3 * 2)
        upper[0::2], upper[1::2] = data[1::3], data[2::3]
        data, width = bytes(upper), 2
    out = array(_TYPECODES[width], data)
    if sys.byteorder == "big":
        out.byteswap()
    return out


def _peak(samples: array[int], width: int) -> float:
    if not samples:
        return 0.0
    middle = 128 if width == 1 else 0  # 8-bit WAV is unsigned
    full = 1 << (8 * samples.itemsize - 1)
    return round(min(1.0, max(max(samples) - middle, middle - min(samples)) / full), 3)


@lru_cache(maxsize=CACHED)
def _wav_peaks(path: str, mtime_ns: int, size: int) -> list[list[float]] | None:
    """Peaks (0 to 1) per channel, or `None` when the file is not a PCM WAV. `mtime_ns` and `size` key the cache."""
    try:
        with wave.open(path, "rb") as file:
            channels, width, frames = file.getnchannels(), file.getsampwidth(), file.getnframes()
            if not (1 <= channels <= MAX_CHANNELS and 1 <= width <= 4 and frames):
                return None
            count = min(BUCKETS, frames)
            peaks: list[list[float]] = [[] for _ in range(channels)]
            for i in range(count):
                start, end = i * frames // count, (i + 1) * frames // count
                file.setpos(start)
                data = file.readframes(min(end - start, WINDOW))
                samples = _samples(data[: len(data) - len(data) % (width * channels)], width)
                for c in range(channels):
                    peaks[c].append(_peak(samples[c::channels], width))
            return peaks
    except wave.Error, EOFError, OSError:
        return None


def _peaks_of(url: str) -> list[list[float]] | None:
    """The peaks of the local file behind a `file:` or `/media` URL (`media_url` already checked the folder)."""
    parts = urlsplit(url)
    if parts.scheme == "file":
        path = url2pathname(parts.path)
    elif parts.path == "/media" and not parts.netloc:
        path = parse_qs(parts.query).get("path", [""])[0]
    else:
        return None
    try:
        info = Path(path).stat()
    except OSError:
        return None
    return _wav_peaks(path, info.st_mtime_ns, info.st_size)


def _names(channels: Any) -> list[str] | None:
    if isinstance(channels, str) or not isinstance(channels, Sequence) or len(channels) > MAX_CHANNELS:
        raise ValueError(f"AudioPlayer: channels must be a list of up to {MAX_CHANNELS} names")
    if not all(isinstance(name, str) and len(name) <= NAME_MAX for name in channels):
        raise ValueError(f"AudioPlayer: a channel name is a text of up to {NAME_MAX} characters")
    return list(channels) or None


class AudioPlayer(Node):
    """An audio player with one waveform per channel: `AudioPlayer("call.wav", channels=("Agent", "Customer"))`.

    - `src`: a local path or `file:` URL inside a folder of `App(media=[...])` (a file that does not exist shows a
      message), or an `http(s)` address (not an internal network unless `trusted=True`).
    - `channels`: a name for each channel, in the file's order (up to 8). Without it: "Left" and "Right" for stereo.
    - `label`: the accessible name of the player.

    Play and pause, current time and duration, a mute per channel. A click or drag on a waveform seeks; with it
    focused, the arrows move 5 seconds, PageUp and PageDown 30, Home and End go to the ends.

    Waveforms: a PCM WAV of any length is read here, up to 1000 peaks per channel from a sample of each slice (in a
    long file a very short click may not show). Other formats are decoded by the page only up to 20 minutes and
    32 MB; above that, or where the page may not read the file (an `http(s)` server without CORS, a window that
    refuses `file:` reads), the track is flat and playing and seeking still work. Where the page may not read the
    file, or the number of channels is not known (not decoded and no `channels`), the mute buttons are off.
    """

    kind = "audio-player"

    def __init__(
        self,
        src: str | os.PathLike[str],
        *,
        channels: Sequence[str] = (),
        label: str | None = None,
        trusted: bool = False,
        **props: Any,
    ) -> None:
        url = _src(src, trusted, "AudioPlayer")
        super().__init__(
            src=url,
            channels=_names(channels),
            peaks=None if url is None else _peaks_of(url),
            label=str(pick(label, "audio.label")),
            icons={name: icon_svg(icon) for name, icon in _ICONS.items()},
            **props,
        )
