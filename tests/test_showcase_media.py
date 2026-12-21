"""The sample media the showcase makes at start: no network, nothing downloaded."""

from __future__ import annotations

import wave
from pathlib import Path

from ardor.showcase.data.media import TONE_HZ, TONE_RATE, sample_folder, tone_wav
from ardor.showcase.pages.blocks.samples import AUDIO, FILES


def test_the_sample_tone_is_a_one_second_wav_of_the_stated_rate(tmp_path):
    path = tmp_path / "tone.wav"
    path.write_bytes(tone_wav())
    with wave.open(str(path)) as file:
        assert (file.getnchannels(), file.getsampwidth(), file.getframerate()) == (1, 2, TONE_RATE)
        assert file.getnframes() == TONE_RATE
        samples = file.readframes(file.getnframes())
    assert len(samples) == 2 * TONE_RATE
    assert any(samples), f"a {TONE_HZ} Hz tone is not silence"


def test_the_blocks_demo_plays_a_local_file_the_showcase_made():
    assert Path(AUDIO) == sample_folder() / "tone.wav"
    assert (sample_folder() / "tone.wav").is_file()
    sources = [b.src for b in FILES if b.type in ("audio", "video")]
    assert len(sources) == 2
    assert all(Path(src).is_file() for src in sources)
