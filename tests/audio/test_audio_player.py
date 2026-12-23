"""AudioPlayer: what it sends to the page, the peaks of a WAV and the checks on `src` and `channels`."""

import struct
import wave
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import pytest

from ardor import App, AudioPlayer, State
from ardor.components.audio_player import BUCKETS, _peaks_of
from ardor.testing import Tester


def write_wav(path: Path, frames: list[tuple[int, ...]], width: int = 2) -> None:
    with wave.open(str(path), "wb") as file:
        file.setnchannels(len(frames[0]))
        file.setsampwidth(width)
        file.setframerate(8000)
        data = bytearray()
        for frame in frames:
            for value in frame:
                data += struct.pack("<B", value) if width == 1 else value.to_bytes(width, "little", signed=True)
        file.writeframes(bytes(data))


def player(folder: Path, src: Any, **props: Any) -> dict[str, Any]:
    tester = Tester(App(State(), lambda s: [AudioPlayer(src, key="a", **props)], media=[folder]))
    found = dict(tester.find("a").props)
    tester.close()
    return found


def test_stereo_wav_has_one_row_of_peaks_per_channel(tmp_path: Path) -> None:
    write_wav(tmp_path / "s.wav", [(16384, 0)] * 100 + [(0, -32768)] * 100)

    props = player(tmp_path, tmp_path / "s.wav", channels=("Agent", "Customer"))

    left, right = props["peaks"]
    assert (left[0], left[-1], right[0], right[-1]) == (0.5, 0.0, 0.0, 1.0)
    assert len(left) == 200
    assert props["channels"] == ["Agent", "Customer"]
    assert urlsplit(props["src"]).scheme == "file"


@pytest.mark.parametrize(("width", "value", "peak"), [(1, 192, 0.5), (3, -(1 << 22), 0.5), (4, 1 << 30, 0.5)])
def test_reads_every_pcm_width(tmp_path: Path, width: int, value: int, peak: float) -> None:
    write_wav(tmp_path / "w.wav", [(value,)] * 10, width)

    assert _peaks_of((tmp_path / "w.wav").as_uri()) == [[peak] * 10]


def test_long_file_gives_a_bounded_number_of_peaks(tmp_path: Path) -> None:
    write_wav(tmp_path / "l.wav", [(100,)] * (BUCKETS * 50))

    (peaks,) = player(tmp_path, tmp_path / "l.wav")["peaks"]

    assert len(peaks) == BUCKETS


def test_file_that_is_not_a_wav_has_no_peaks(tmp_path: Path) -> None:
    (tmp_path / "a.mp3").write_bytes(b"ID3 not really audio")

    props = player(tmp_path, tmp_path / "a.mp3")

    assert props["src"].endswith("a.mp3")
    assert props.get("peaks") is None


def test_a_page_with_many_players_reads_each_file_once(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    files = [tmp_path / f"{n}.wav" for n in range(40)]
    for file in files:
        write_wav(file, [(1,)])
    for file in files:
        assert _peaks_of(file.as_uri())
    monkeypatch.setattr(wave, "open", lambda *_: pytest.fail("read again"))

    for file in files:
        assert _peaks_of(file.as_uri())


def test_missing_file_has_no_source(tmp_path: Path) -> None:
    assert player(tmp_path, tmp_path / "gone.wav").get("src") is None


def test_file_outside_the_media_folders_is_refused(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    (tmp_path / "in").mkdir()
    write_wav(tmp_path / "out.wav", [(0,)])

    with pytest.raises(LookupError):
        player(tmp_path / "in", tmp_path / "out.wav")

    assert "must be inside App(media=" in caplog.text


@pytest.mark.parametrize("src", ["javascript:alert(1)", "data:audio/wav;base64,AA==", "http://127.0.0.1/a.wav", ""])
def test_refuses_addresses(src: str) -> None:
    with pytest.raises(ValueError, match="AudioPlayer"):
        AudioPlayer(src)


@pytest.mark.parametrize("channels", ["Agent", [1], ["x" * 81], ["c"] * 9])
def test_refuses_bad_channel_names(channels: Any) -> None:
    with pytest.raises(ValueError, match="AudioPlayer"):
        AudioPlayer("https://example.com/a.wav", channels=channels)
