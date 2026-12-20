"""Headless mode: flags and environment variables (no window) and a real screenshot (`-m native`)."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

from ardor import App, State, Text
from ardor import app as app_module
from ardor.transport.native import headless_env, quiet_qt_logs

ROOT = Path(__file__).resolve().parent.parent
linux_only = pytest.mark.skipif(not sys.platform.startswith("linux"), reason="headless only on Linux/Qt")


def parse(monkeypatch, *argv: str):
    monkeypatch.setattr(sys, "argv", ["app.py", *argv])
    return app_module._parse_args()


def test_flags_default_off(monkeypatch):
    args = parse(monkeypatch)
    assert (args.headless, args.screenshot, args.size) == (False, None, None)


def test_flags_parsed(monkeypatch):
    args = parse(monkeypatch, "--headless", "--screenshot", "a.png", "--size", "720x300")
    assert (args.headless, args.screenshot, args.size) == (True, "a.png", (720, 300))


@linux_only
def test_headless_env_keeps_existing_flags(monkeypatch):
    monkeypatch.setenv("QTWEBENGINE_CHROMIUM_FLAGS", "--foo")
    headless_env()
    headless_env()  # twice does not repeat the flag
    assert os.environ["QT_QPA_PLATFORM"] == "offscreen"
    assert os.environ["QT_QUICK_BACKEND"] == "software"
    assert os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] == "--foo --disable-gpu"


def test_web_headless_does_not_open_browser(monkeypatch):
    opened = []
    monkeypatch.setattr("webbrowser.open", lambda url: opened.append(url))
    monkeypatch.delenv("ARDOR_NO_BROWSER", raising=False)
    App(State(), lambda s: Text("oi")).run(web=True, smoke=0.5, headless=True)
    assert not opened


@pytest.mark.native
@linux_only
def test_screenshot_is_not_blank(tmp_path):
    out = tmp_path / "counter.png"
    done = subprocess.run(  # noqa: S603
        [sys.executable, str(ROOT / "examples" / "counter.py"), "--screenshot", str(out), "--size", "480x360"],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert out.exists(), done.stdout + done.stderr
    from qtpy.QtGui import QImage

    image = QImage(str(out))
    assert (image.width(), image.height()) == (480, 360)
    colors = {image.pixel(x, y) for x in range(0, image.width(), 8) for y in range(0, image.height(), 8)}
    assert len(colors) > 1


def test_qt_wayland_textinput_warning_is_muted_without_replacing_user_rules(monkeypatch):
    monkeypatch.delenv("QT_LOGGING_RULES", raising=False)
    quiet_qt_logs()
    assert os.environ["QT_LOGGING_RULES"] == "qt.qpa.wayland.textinput=false"
    monkeypatch.setenv("QT_LOGGING_RULES", "qt.network.*=true")
    quiet_qt_logs()
    assert os.environ["QT_LOGGING_RULES"] == "qt.network.*=true;qt.qpa.wayland.textinput=false"
    monkeypatch.setenv("QT_LOGGING_RULES", "qt.qpa.wayland.textinput=true")
    quiet_qt_logs()
    assert os.environ["QT_LOGGING_RULES"] == "qt.qpa.wayland.textinput=true"
