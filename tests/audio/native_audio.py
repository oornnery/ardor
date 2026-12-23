"""Native scenario for `AudioPlayer`, in the real (headless) window: tracks per channel, seeking and mute.

    uv run python tests/audio/native_audio.py        # prints {"ok": true, ...} as JSON

Nothing reaches the speakers: every channel is muted (zero gain) before the first play.
"""

from __future__ import annotations

import io
import json
import os
import struct
import sys
import tempfile
import traceback
import wave
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from native_driver import Page

from ardor import App, AudioPlayer, Button, State
from ardor.showcase.data.media import call_wav
from ardor.transport.native import NativeTransport, run_native


class Player(State):
    shown: bool = True

    def close(self) -> None:
        self.shown = False


def float_wav(seconds: int = 2) -> bytes:
    """A stereo 32-bit float WAV: `wave` does not read it, so the page decodes it. Only the right side sounds."""
    data = struct.pack("<ff", 0.0, 0.5) * (8000 * seconds)
    fmt = struct.pack("<HHIIHH", 3, 2, 8000, 8000 * 8, 8, 32)
    body = b"WAVEfmt " + struct.pack("<I", len(fmt)) + fmt + b"data" + struct.pack("<I", len(data)) + data
    return b"RIFF" + struct.pack("<I", len(body)) + body


def third_wav(seconds: int = 4) -> bytes:
    """Three channels, sound only on the last: past the two speakers."""
    out = io.BytesIO()
    with wave.open(out, "wb") as file:
        file.setnchannels(3)
        file.setsampwidth(2)
        file.setframerate(8000)
        file.writeframes(struct.pack("<hhh", 0, 0, 16000) * (8000 * seconds))
    return out.getvalue()


def player_app() -> App[Any]:
    folder = Path(tempfile.mkdtemp(prefix="ardor-audio-"))
    (folder / "call.wav").write_bytes(call_wav())
    (folder / "float.wav").write_bytes(float_wav())
    (folder / "third.wav").write_bytes(third_wav())
    with wave.open(str(folder / "mono.wav"), "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(8000)
        file.writeframes(bytes(16000))

    def view(s: Player):
        yield Button("close", on_click=Player.close, key="close")
        if s.shown:
            yield AudioPlayer(folder / "call.wav", channels=("Agent", "Customer"), key="call")
            yield AudioPlayer(folder / "mono.wav", key="mono")
            yield AudioPlayer(folder / "float.wav", key="float")
            yield AudioPlayer(folder / "third.wav", key="third")

    return App(Player(), view, media=[folder])


CALL = "document.querySelector('[data-key=call]')"
STATE = f"{CALL}._audio"
TRACK = f"{CALL}.querySelectorAll('[role=slider]')"
MUTE = f"{CALL}.querySelectorAll('.ui-audio-head button')"
INKED = "(c => c.getContext('2d').getImageData(0, 0, c.width, c.height).data.some((v, i) => i % 4 === 3 && v > 0))"
# the signal at a node of the graph, 0 to 1
LEVEL = (
    f"(node, out) => {{ const a = {STATE}.ctx.createAnalyser(); node.connect(a, out);"
    " return new Promise(done => setTimeout(() => { const d = new Float32Array(a.fftSize);"
    " a.getFloatTimeDomainData(d); node.disconnect(a, out); done(Math.max(...d.map(Math.abs))); }, 300)); }"
)


def scenario(page: Page) -> dict[str, Any]:
    page.until(f"{CALL}.querySelector('.ui-audio-head button:not(:disabled)')")
    page.until(f"{STATE}.audio.duration === 24")
    assert page.js(f"{TRACK}.length") == 2
    assert page.js("document.querySelector('[data-key=mono] [role=slider]') !== null")
    assert page.js("document.querySelectorAll('[data-key=mono] [role=slider]').length") == 1
    assert page.texts("[data-key=call] .ui-audio-name") == ["Agent", "Customer"]
    page.until(f"[...{CALL}.querySelectorAll('canvas')].every({INKED})")
    # a format Python does not read: the page decodes it, two tracks, silent left and loud right
    page.until("document.querySelector('[data-key=float]')._audio.peaks?.length === 2")
    loud = "document.querySelector('[data-key=float]')._audio.peaks.map(p => Math.max(...p))"
    left, right = page.js(loud)
    assert left < 0.01 < 0.4 < right, (left, right)
    assert page.js("document.querySelectorAll('[data-key=float] [role=slider]').length") == 2
    # seek: a click in the middle, then the keys
    page.js(
        f"(() => {{ const t = {TRACK}[1], r = t.getBoundingClientRect(); t.setPointerCapture = () => {{}};"
        " t.dispatchEvent(new PointerEvent('pointerdown', {button: 0, clientX: r.left + r.width / 2, bubbles: true}));"
        " })()"
    )
    page.until(f"Math.abs({STATE}.audio.currentTime - 12) < 0.1")
    for key, at in (("ArrowRight", 17), ("ArrowLeft", 12), ("End", 24), ("Home", 0), ("PageUp", 24)):
        page.js(f"{TRACK}[0].dispatchEvent(new KeyboardEvent('keydown', {{key: '{key}', bubbles: true}}))")
        page.until(f"Math.abs({STATE}.audio.currentTime - {at}) < 0.1")
        page.until(f"{TRACK}[0].getAttribute('aria-valuenow') === '{at}'")
    page.js(f"{STATE}.audio.currentTime = 1")
    # mute both before playing, so nothing is heard
    for i in (0, 1):
        page.js(f"{MUTE}[{i}].click()")
    assert page.js(f"{STATE}.gains.map(g => g.gain.value)") == [0, 0]
    assert page.js(f"[...{MUTE}].map(b => b.getAttribute('aria-pressed'))") == ["true", "true"]
    page.js(f"{CALL}.querySelector('.ui-audio-bar button').click()")
    page.until(f"!{STATE}.audio.paused && {STATE}.audio.currentTime > 1.2")
    # the file reaches the graph (not silenced as cross-origin) and stops at each muted gain
    page.js(
        f"window.__levels = null; (async () => {{ const level = {LEVEL}, s = {STATE};"
        " window.__levels = [await level(s.split, 0), await level(s.gains[0], 0)]; })(); true"
    )
    before, after = page.until("window.__levels")
    assert before > 0.01, before
    assert after == 0, after
    page.js(f"{CALL}.querySelector('.ui-audio-bar button').click()")
    page.until(f"{STATE}.audio.paused")
    page.js(f"{MUTE}[1].click()")
    assert page.js(f"{STATE}.gains.map(g => g.gain.value)") == [0, 1]
    # a mute does not lose the channels past the speakers (measured with the speakers unplugged)
    third = "document.querySelector('[data-key=third]')"
    page.until(f"{third}.querySelector('.ui-audio-head button:not(:disabled)')")
    page.js(
        f"(() => {{ const el = {third}, s = el._audio; el.querySelector('.ui-audio-head button').click();"
        " s.out.disconnect(); s.probe = s.ctx.createAnalyser(); s.probe.channelCount = 2;"
        " s.probe.channelCountMode = 'explicit'; s.out.connect(s.probe); s.audio.play(); })()"
    )
    page.until(
        f"(() => {{ const a = {third}._audio.probe, d = new Float32Array(a.fftSize); a.getFloatTimeDomainData(d);"
        " return Math.max(...d) > 0.05; })()"
    )
    # leaving frees the audio
    page.js(f"window.__gone = {STATE}")
    page.click("[data-key=close]")
    page.until("window.__gone.ctx.state === 'closed' && !window.__gone.audio.getAttribute('src')")
    return {"level": before}


def run_scenario() -> dict[str, Any]:
    """Run it in this process (one window system per process) and return the report."""
    result: dict[str, Any] = {}
    # a JS click is not a user gesture: without this the page may not play
    flags = os.environ.get("QTWEBENGINE_CHROMIUM_FLAGS", "")
    os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = f"{flags} --autoplay-policy=no-user-gesture-required".strip()

    def drive(transport: NativeTransport) -> None:
        try:
            result.update(scenario(Page(transport)), ok=True)
        except Exception as exc:  # the report goes back for the test to show
            result.update(ok=False, error=f"{type(exc).__name__}: {exc}", trace=traceback.format_exc(limit=3))
        finally:
            transport.close()

    run_native(player_app(), driver=drive, headless=True)
    return result


def child(queue: Any) -> None:
    """The process of the pytest run: sends the report back."""
    queue.put(run_scenario())


if __name__ == "__main__":
    print(json.dumps(run_scenario()))
