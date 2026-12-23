"""Native scenarios on showcase pages: the frame and its menus, the Stepper finishes, a Table row click
patches only what changed and the Terminal page runs a real shell (see native_driver)."""

from __future__ import annotations

import json
import os
import time
from typing import Any

NAV_S = 0.8  # the page change and its first paint
STEPS = "[...document.querySelector('.ui-stepper').querySelectorAll('.ui-step')]"
RECORD = """(() => { window._sent = []; window._gone = 0; const receive = UI.receive;
  UI.receive = (m) => { window._sent.push(JSON.stringify(m)); return receive(m); };
  new MutationObserver((ms) => ms.forEach((m) => m.removedNodes.forEach((n) => { window._gone += n.nodeType === 1; })))
    .observe(document.querySelector('.ui-table'), { subtree: true, childList: true }); return 1; })()"""
SHELL_TERM = "document.querySelector('[data-key=echo]')"


def _open(page: Any, label: str) -> None:
    page.js(f"[...document.querySelectorAll('.ui-nav-item')].find(e => e.textContent.trim() === {json.dumps(label)})"
            ".click(); 1")  # fmt: skip
    time.sleep(NAV_S)


def stepper(page: Any) -> dict[str, Any]:
    """Continue, Continue, Finish: every step ends done with its check; Start over goes back to the first."""
    _open(page, "Stepper")
    for label in ("Continue", "Continue", "Finish"):
        page.click_text("button", label)
        time.sleep(0.3)
    page.until(f"{STEPS}.every(s => s.classList.contains('done') && s.querySelector('svg'))")
    page.click_text("button", "Start over")
    page.until(f"{STEPS}[0].classList.contains('current')")
    return {"steps": page.js(f"{STEPS}.length")}


RECT = "document.querySelector('{}').getBoundingClientRect()"
BRAND = "document.querySelector('.ui-shell > .ui-sidebar .ui-sidebar-brand')"


def frame(page: Any) -> dict[str, Any]:
    """The menu bar spans the top, the panel sits under it beside the sidebar, the brand opens its menu and the back
    button goes to the page before."""
    menubar, side, inset, status = (
        page.js(
            f"(() => {{ const r = {RECT.format(f'.ui-shell > {css}')}; return [r.left, r.top, r.right, r.bottom]; }})()"
        )
        for css in (".ui-menubar", ".ui-sidebar", ".ui-inset", ".ui-statusbar")
    )
    assert menubar[1] < 8, menubar
    assert menubar[3] <= min(side[1], inset[1]) + 1, (menubar, side, inset)
    assert side[2] <= inset[0] + 1, (side, inset)
    assert inset[3] <= status[1] + 1, (inset, status)
    assert page.js("document.documentElement.scrollHeight <= innerHeight"), "the frame is taller than the window"
    page.js(f"{BRAND}.click()")
    page.until(f"{BRAND}.getAttribute('aria-expanded') === 'true'")
    page.js("[...document.querySelectorAll('.ui-sidebar .ui-menu:popover-open .ui-menu-item')]"
            ".find(e => e.textContent.includes('Settings')).click(); 1")  # fmt: skip
    page.until("document.querySelector('.ui-page h1, .ui-page h2').textContent === 'Settings'")
    page.until(f"{BRAND}.getAttribute('aria-expanded') === 'false'")
    page.js("document.querySelector('.ui-shell .ui-header [data-key=back]').click()")
    page.until("document.querySelector('.ui-page h1, .ui-page h2').textContent === 'ardor'")
    # two columns after the panel, with the sidebar and without it: the bars still span the window
    page.js("for (const w of [90, 60]) { const d = document.createElement('div'); d.className = 'probe';"
            "d.style.width = w + 'px'; document.querySelector('.ui-shell').append(d); }; 1")  # fmt: skip
    for hide in ("", "document.querySelector('.ui-shell > .ui-sidebar').remove();"):
        panel, first, second, bar, shell_right = page.js(
            f"(() => {{ {hide} const x = (e) => {{ const r = e.getBoundingClientRect(); return [r.left, r.right]; }};"
            "const shell = document.querySelector('.ui-shell'), extra = shell.querySelectorAll(':scope > .probe');"
            "return [x(shell.querySelector(':scope > .ui-inset')), x(extra[0]), x(extra[1]),"
            "x(shell.querySelector(':scope > .ui-statusbar')), x(shell)[1]]; })()"
        )
        assert panel[1] <= first[0] + 1, (panel, first)
        assert first[1] <= second[0] + 1, (first, second)
        assert abs(bar[1] - second[1]) <= 1, (bar, second)
        assert shell_right - bar[1] <= 9, (bar, shell_right)
    return {"panel": inset}


def table_click(page: Any) -> dict[str, Any]:
    """A row click sends only the text that changed: no rows version, no row taken out of the DOM."""
    _open(page, "Table")
    page.js(RECORD)
    page.js("document.querySelectorAll('.ui-table [role=row]:not(.head)')[2].click()")
    page.until("document.body.textContent.includes('Picked order: 1')")
    time.sleep(0.3)
    sent = page.js("window._sent")
    assert not any('"version"' in m for m in sent), f"a click refetched the rows: {sent}"
    assert page.js("window._gone") == 0, "a click replaced the table rows"
    return {"messages": len(sent), "bytes": sum(len(m) for m in sent)}


def shell(page: Any) -> dict[str, Any]:
    """The Terminal page's first demo is a real shell: a command typed there runs and prints."""
    if os.name != "posix":
        return {"skipped": "POSIX only"}
    _open(page, "Terminal")
    page.until(f"!!{SHELL_TERM}?._x")
    area = f"{SHELL_TERM}.querySelector('textarea')"
    page.js(
        f"(() => {{ const dt = new DataTransfer(); dt.setData('text/plain', 'echo ardor-$((6*7))'); "
        f"{area}.dispatchEvent(new ClipboardEvent('paste', {{clipboardData: dt, bubbles: true}})); }})()"
    )
    page.js(f"{area}.dispatchEvent(new KeyboardEvent('keydown', {{key: 'Enter', keyCode: 13, bubbles: true}}))")
    buf = f"{SHELL_TERM}._x.term.buffer.active"
    lines = f"[...Array({buf}.length).keys()].map(i => {buf}.getLine(i).translateToString(true))"
    page.until(f"{lines}.some(l => l.trim() === 'ardor-42')", timeout=15)
    return {"ok_line": "ardor-42"}
