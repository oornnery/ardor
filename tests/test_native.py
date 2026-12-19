"""Ponta a ponta na janela nativa: o JS do renderizador, a ponte e o Python juntos.

uv run pytest -m native               # sem aparecer na tela (headless)
ARDOR_SHOW=1 uv run pytest -m native  # com as janelas visíveis
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

DRIVER = Path(__file__).resolve().parent / "native_driver.py"
HAS_DISPLAY = bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")) or sys.platform != "linux"
MAX_P95_MS = 50  # o spike mediu ~10 ms; acima disso algo regrediu de verdade

LINUX = sys.platform == "linux"
pytestmark = [pytest.mark.native, pytest.mark.skipif(not HAS_DISPLAY, reason="precisa de uma tela")]


def run(scenario: str) -> dict:
    done = subprocess.run(  # noqa: S603  roda o próprio driver do projeto
        [sys.executable, str(DRIVER), scenario], capture_output=True, text=True, timeout=120, check=False
    )
    lines = [line for line in done.stdout.splitlines() if line.startswith("{")]
    assert lines, f"o driver não respondeu:\n{done.stdout[-2000:]}\n{done.stderr[-2000:]}"
    result = json.loads(lines[-1])
    assert result["ok"], result.get("error", "") + "\n" + result.get("trace", "")
    return result


@pytest.mark.parametrize("scenario", ["todo", "debounce", "dashboard", "gallery-layout", "gallery-inputs"])
def test_scenario(scenario):
    run(scenario)


@pytest.mark.parametrize("scenario", ["bench-counter", "bench-dashboard"])
def test_click_to_screen_latency(scenario):
    result = run(scenario)
    print(f"\n{scenario}: p50 {result['p50_ms']} ms, p95 {result['p95_ms']} ms")
    assert result["p95_ms"] < MAX_P95_MS


def test_fast_typing_keeps_text_order_and_caret_at_the_end():
    result = run("typing")
    for burst in result["runs"]:
        print(f"\ntecla a cada {burst['gap_ms']} ms: {burst['stale_writes']} escritas antigas no campo")


@pytest.mark.skipif(not LINUX, reason="mede a memória do processo por /proc")
@pytest.mark.parametrize("scenario", ["mem-counter", "mem-list"])
def test_memory_and_dom_stay_flat_over_thousands_of_events(scenario):
    result = run(scenario)
    print(f"\n{scenario}: {result['events']} eventos, crescimento {result['growth']}")


def test_every_showcase_page_renders_without_js_errors_and_starts_at_the_top():
    assert run("showcase-pages")["pages"] > 100


@pytest.mark.skipif(
    not LINUX, reason="simula o arrasto gravando no estado do Qt; no WebView2 e no WKWebView é outro caminho"
)
def test_file_drop_delivers_real_paths_through_the_native_bridge():
    run("filedrop")


@pytest.mark.skipif(not LINUX, reason="confere pelo Qt que a segunda janela nasce escondida")
def test_second_window_is_headless_shares_state_and_closes_by_its_titlebar():
    run("windows")


def test_dialog_popover_and_removed_nodes_leave_animated_and_come_back():
    run("motion")
