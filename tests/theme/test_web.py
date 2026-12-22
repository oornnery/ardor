"""Theme (AA contrast) and browser mode (token, static, SSE)."""

import json
import threading
import time
import urllib.error
import urllib.request

import pytest

from ardor import App, Button, State, Text
from ardor.theme import DARK, LIGHT, contrast_warnings, luminance, theme_css


def test_default_theme_passes_contrast():
    assert contrast_warnings() == []
    css = theme_css({}, {})
    assert css.startswith("@layer tokens")
    assert f"--primary:{LIGHT['primary']}" in css
    assert f"--primary:{DARK['primary']}" in css


def test_bad_contrast_is_reported():
    assert contrast_warnings({"primary": "#777777", "primary-foreground": "#888888"})


class S(State):
    n: int = 0

    def inc(self) -> None:
        self.n += 1


def view(s: S):
    yield Text(str(s.n))
    yield Button("+", on_click=S.inc)


@pytest.fixture
def web_app(monkeypatch):
    from ardor.transport import web

    monkeypatch.setenv("ARDOR_NO_BROWSER", "1")
    printed = []
    monkeypatch.setattr("builtins.print", lambda *a, **k: printed.append(" ".join(map(str, a))))
    app = App(S(), view)
    thread = threading.Thread(target=web.run_web, args=(app,), kwargs={"smoke": 3}, daemon=True)
    thread.start()
    deadline = time.monotonic() + 3
    while not printed and time.monotonic() < deadline:
        time.sleep(0.01)
    url = printed[0].split(" at ")[1]
    base, token = url.split("/#token=")
    yield base, token
    thread.join(timeout=5)


def _post(url: str, body: dict, token: str | None) -> dict:
    headers = {"Content-Type": "application/json"} | ({"X-Ardor-Token": token} if token else {})
    req = urllib.request.Request(url, json.dumps(body).encode(), headers)  # noqa: S310  127.0.0.1 of the test
    with urllib.request.urlopen(req, timeout=3) as r:  # noqa: S310
        return json.loads(r.read())


def test_web_mode_requires_the_token_and_serves_static(web_app):
    base, _ = web_app
    with urllib.request.urlopen(base + "/", timeout=3) as r:  # noqa: S310
        assert b"renderer.js" in r.read()
    with pytest.raises(urllib.error.HTTPError) as err:
        _post(base + "/api/ready", {}, None)
    assert err.value.code == 403
    with pytest.raises(urllib.error.HTTPError):
        urllib.request.urlopen(base + "/../pyproject.toml", timeout=3)  # noqa: S310


def test_web_mode_streams_mount_and_patches(web_app):
    base, token = web_app
    stream = urllib.request.urlopen(f"{base}/api/stream?token={token}", timeout=3)  # noqa: S310
    _post(base + "/api/ready", {}, token)
    mount = json.loads(stream.readline().decode().removeprefix("data: "))
    stream.readline()
    assert mount["op"] == "mount"
    button = mount["tree"]["c"][1]
    _post(base + "/api/event", {"id": button["id"], "name": "click"}, token)
    patch = json.loads(stream.readline().decode().removeprefix("data: "))
    assert patch == {"op": "patch", "patches": [["set", mount["tree"]["c"][0]["id"], "text", "1"]]}
    stream.close()


def test_dark_series_colors_stand_out_from_the_card_by_3_to_1():
    card = luminance(DARK["card"])
    for n in range(1, 6):
        series = luminance(DARK[f"chart-{n}"])
        assert card is not None
        assert series is not None
        high, low = max(series, card), min(series, card)
        assert (high + 0.05) / (low + 0.05) >= 3, f"chart-{n}"
