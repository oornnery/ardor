"""Sample images for the demos: SVGs in `data:`, so the showcase needs neither network nor files."""

from __future__ import annotations

import atexit
import io
import math
import shutil
import struct
import tempfile
import wave
from functools import cache
from pathlib import Path
from urllib.parse import quote, unquote

from .pdf import make_pdf, sample_pages


def landscape(sky: str, hill: str) -> str:
    """A simple landscape (sky, sun and two hills) as a `data:` URI, in the two given colors."""
    svg = (
        "<svg xmlns='http://www.w3.org/2000/svg' width='640' height='360' viewBox='0 0 640 360'>"
        f"<rect width='640' height='360' fill='{sky}'/><circle cx='480' cy='110' r='44' fill='#fde68a'/>"
        f"<path d='M0 300 L170 150 L320 290 L440 200 L640 320 L640 360 L0 360Z' fill='{hill}' opacity='.75'/>"
        f"<path d='M0 330 L200 240 L400 320 L640 250 L640 360 L0 360Z' fill='{hill}'/></svg>"
    )
    return f"data:image/svg+xml,{quote(svg)}"


PHOTO = landscape("#bfdbfe", "#334155")
PHOTO_WARM = landscape("#fed7aa", "#7c2d12")
PHOTO_GREEN = landscape("#bbf7d0", "#14532d")


def portrait(bg: str) -> str:
    """A generic bust (head and shoulders) on `bg`, for the demo avatars."""
    svg = (
        "<svg xmlns='http://www.w3.org/2000/svg' width='96' height='96'>"
        f"<rect width='96' height='96' fill='{bg}'/><circle cx='48' cy='38' r='17' fill='#fff' opacity='.9'/>"
        "<rect x='20' y='60' width='56' height='40' rx='24' fill='#fff' opacity='.9'/></svg>"
    )
    return f"data:image/svg+xml,{quote(svg)}"


AVATAR = portrait("#94a3b8")
AVATAR_WARM = portrait("#fb923c")
AVATAR_GREEN = portrait("#4ade80")


TONE_HZ = 440
TONE_RATE = 8000  # samples a second: telephone quality, 16 KB for the second
TONE_VOLUME = 0.4  # of the full scale
TONE_FADE = 0.1  # seconds of fade in and out, so the tone has no click


def tone_wav(seconds: float = 1.0) -> bytes:
    """A pure tone (A4) as a WAV file, made with the standard library: a sample for the audio block, no download."""
    count = int(TONE_RATE * seconds)
    fade = int(TONE_RATE * TONE_FADE)
    frames = bytearray()
    for n in range(count):
        gain = min(1.0, n / fade, (count - n) / fade)
        wave_at = math.sin(2 * math.pi * TONE_HZ * n / TONE_RATE)
        frames += struct.pack("<h", int(32767 * TONE_VOLUME * gain * wave_at))
    out = io.BytesIO()
    with wave.open(out, "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(TONE_RATE)
        file.writeframes(bytes(frames))
    return out.getvalue()


@cache
def sample_folder() -> Path:
    """A temporary folder with `photo.svg`, `sample.pdf`, `tone.wav` and `clip.webm`: what `App(media=[...])` allows."""
    folder = Path(tempfile.mkdtemp(prefix="ardor-showcase-"))
    atexit.register(shutil.rmtree, folder, ignore_errors=True)
    svg = unquote(PHOTO.removeprefix("data:image/svg+xml,"))
    (folder / "photo.svg").write_text(svg, encoding="utf-8")
    (folder / "sample.pdf").write_bytes(make_pdf(sample_pages()))
    (folder / "tone.wav").write_bytes(tone_wav())
    shutil.copy(Path(__file__).with_name("clip.webm"), folder / "clip.webm")  # a 2-second test pattern, 30 KB
    return folder
