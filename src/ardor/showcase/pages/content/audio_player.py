"""The AudioPlayer page."""

from __future__ import annotations

from ardor import AudioPlayer

from ...components import demo, page
from ...data.media import sample_folder
from ...registry import docs


def audio_player_call():
    yield AudioPlayer(sample_folder() / "call.wav", channels=("Agent", "Customer"), label="Support call")


def audio_player_mono():
    yield AudioPlayer(sample_folder() / "tone.wav")


@docs("content", "AudioPlayer")
def audio_player_page(s):
    yield page(
        "AudioPlayer",
        "Plays an audio file and draws one waveform per channel, with seek and a mute per channel.",
        demo(
            audio_player_call,
            "A call, one speaker per channel",
            "`channels` names them. Click or drag a waveform to seek; with it focused, use the arrows.",
            width=40,
        ),
        demo(audio_player_mono, "Mono", "One channel, one track.", width=40),
        props={
            "src": "A path or `file:` URL inside `App(media=[...])`, or an `http(s)` address. A PCM WAV is drawn at "
            "any length; other formats up to 20 minutes and 32 MB, where the page may read the file.",
            "channels": "A name for each channel, in the file's order. Default: Left and Right.",
            "label": "The accessible name of the player.",
            "trusted": "True: accepts `src` on localhost or an internal network (your own address).",
        },
    )
