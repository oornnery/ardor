"""Native scenario for `followTrigger`: an open popover follows its trigger when the layout moves it, and the
frame loop ends when the panel closes (see native_driver)."""

from __future__ import annotations

import time
from typing import Any

from ardor import App, Button, Column, Popover, Row, State, Text

SHIFT = 100  # px the spacer pushes the trigger to the right


class Drift(State):
    shifted: bool = False

    def shift(self) -> None:
        self.shifted = not self.shifted


def drift_view(s: Drift):
    yield Button("shift", on_click=Drift.shift, key="shift")
    with Row(align="center"):
        yield Column(width=SHIFT if s.shifted else 0, key="spacer")
        yield Popover(Text("Panel"), trigger_text="More", key="pop")


def drift_app() -> App[Any]:
    return App(Drift(), drift_view)


COUNT_JS = """(() => {
  window.__steps = 0;
  const raf = window.requestAnimationFrame.bind(window);
  window.requestAnimationFrame = (cb) => { if (cb.name === 'step') window.__steps++; return raf(cb); };
  return 1;
})()"""
GAP_JS = """window.__gap = () => {
  const t = document.querySelector('[data-key=pop] .ui-popover-trigger').getBoundingClientRect();
  const p = document.querySelector('[data-key=pop] .ui-popover-panel');
  const want = Math.min(t.left, innerWidth - p.offsetWidth - 8); // the panel never leaves the window
  return [want, parseFloat(p.style.left)];
}"""


def popover_follow(page: Any) -> dict[str, Any]:
    page.js(COUNT_JS)
    page.js(GAP_JS)
    page.click("[data-key=pop] .ui-popover-trigger")
    page.until("document.querySelector('[data-key=pop] .ui-popover-panel').matches(':popover-open')")
    before = page.js("window.__gap()")
    assert abs(before[0] - before[1]) < 1, before  # opens under the trigger (align start)
    page.click("[data-key=shift]")  # a popover=auto panel light-dismisses on a real click, not on a synthetic one
    follows = f"(g => Math.abs(g[0] - g[1]) < 1 && g[0] > {before[0] + SHIFT / 2})(window.__gap())"
    page.until(follows, timeout=2)
    after = page.js("window.__gap()")
    page.js("document.querySelector('[data-key=pop] .ui-popover-panel').hidePopover()")
    page.until("!document.querySelector('[data-key=pop] .ui-popover-panel').matches(':popover-open')")
    time.sleep(0.2)  # the loop sees the closed panel on its next frame and does not ask for another
    steps = page.js("window.__steps")
    time.sleep(0.5)
    assert page.js("window.__steps") == steps, "the loop kept scheduling frames after the panel closed"
    assert steps > 1
    return {"before": before, "after": after, "steps": steps}
