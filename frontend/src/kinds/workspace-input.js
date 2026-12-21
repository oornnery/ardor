// Workspace tabs: drag to reorder, to move to another pane or to split at an edge; the tab's context menu.

const WS_DRAG_START = 4; // px of movement before a press becomes a drag
const WS_EDGE = 0.7; // beyond this fraction of a pane's width (or height) a drop splits it
const WS_SPLITS = [
  ["workspace.split_right", "horizontal"],
  ["workspace.split_down", "vertical"],
];

/** Where a drop at (x, y) would go: a tab strip (pane and position) or the right or bottom edge of a pane. */
function wsTarget(tabEl, x, y) {
  const under = document.elementsFromPoint(x, y);
  const bar = under.find((e) => e.matches(".ui-ws-tabbar"));
  if (bar) {
    const others = [...bar.querySelectorAll(".ui-ws-tab")].filter((t) => t !== tabEl);
    const at = others.filter((t) => t.getBoundingClientRect().right - t.offsetWidth / 2 < x).length;
    return {
      pane: bar.closest(".ui-ws-pane"),
      at,
      mark: others[at] || others[at - 1] || bar,
      side: others[at] ? "before" : "after",
    };
  }
  const pane = under.find((e) => e.matches(".ui-ws-pane"));
  if (!pane) return null;
  const rect = pane.getBoundingClientRect();
  const edge =
    (x - rect.left) / rect.width > WS_EDGE ? "horizontal" : (y - rect.top) / rect.height > WS_EDGE ? "vertical" : null;
  return edge && { pane, edge };
}

function wsMarkDrop(root, target) {
  for (const e of root.querySelectorAll(".drop-before, .drop-after, [data-drop]")) {
    e.classList.remove("drop-before", "drop-after");
    delete e.dataset.drop;
  }
  if (target?.edge) target.pane.dataset.drop = target.edge;
  else if (target) target.mark.classList.add(`drop-${target.side}`);
}

function wsDrop(pane, tab, target) {
  const to = UI.ws.path(target.pane);
  if (target.edge) UI.ws.split(pane, tab.id, to, target.edge);
  else UI.ws.move(pane, tab.id, to, target.at);
}

function wsPointer(pane, tabEl, tab, ev) {
  if (ev.button !== 0 || ev.target.closest(".ui-ws-mark")) return;
  const root = UI.ws.root(pane);
  const from = { x: ev.clientX, y: ev.clientY };
  let target = null;
  let moved = false;
  let ghost = null;
  const box = tabEl.getBoundingClientRect();
  const move = (e) => {
    if (!moved && Math.hypot(e.clientX - from.x, e.clientY - from.y) < WS_DRAG_START) return;
    if (!moved) {
      // the tab strip clips its own tabs: what follows the pointer is a copy
      ghost = tabEl.cloneNode(true);
      ghost.classList.add("ghost");
      ghost.setAttribute("aria-hidden", "true");
      ghost.style.height = `${box.height}px`;
      document.body.append(ghost);
      tabEl.classList.add("dragging");
    }
    moved = root._dragged = true;
    ghost.style.transform = `translate(${box.left + e.clientX - from.x}px, ${box.top + e.clientY - from.y}px)`;
    target = wsTarget(tabEl, e.clientX, e.clientY);
    wsMarkDrop(root, target);
  };
  const end = (e) => {
    for (const type of ["pointermove", "pointerup", "pointercancel"])
      document.removeEventListener(type, handlers[type]);
    ghost?.remove();
    tabEl.classList.remove("dragging");
    wsMarkDrop(root, null);
    setTimeout(() => {
      root._dragged = false; // a drag also ends in a click: only a press that did not move activates
    });
    if (moved && target && e.type === "pointerup") wsDrop(pane, tab, target);
  };
  const handlers = { pointermove: move, pointerup: end, pointercancel: end };
  for (const [type, fn] of Object.entries(handlers)) document.addEventListener(type, fn);
}

// ---- context menu: Split right, Split down, Close

function wsMenu(pane, tabEl, tab, ev) {
  ev.preventDefault();
  const panel = UI.h("div", "ui-menu");
  panel.setAttribute("popover", "auto");
  panel.setAttribute("role", "menu");
  const entry = (text, enabled, run) => {
    const btn = UI.h("button", "ui-menu-item", text);
    btn.type = "button";
    btn.disabled = !enabled;
    btn.setAttribute("role", "menuitem");
    btn.addEventListener("click", () => {
      panel.hidePopover();
      run();
    });
    return btn;
  };
  const many = pane._node.p.tabs.length > 1;
  const path = UI.ws.path(pane);
  panel.append(...WS_SPLITS.map(([text, dir]) => entry(UI.t(text), many, () => UI.ws.split(pane, tab.id, path, dir))));
  if (tab.closable !== false) panel.append(entry(UI.t("common.close"), true, () => UI.ws.close(pane, tab.id)));
  panel.addEventListener("keydown", (e) => {
    const items = [...panel.querySelectorAll(".ui-menu-item:not(:disabled)")];
    const by = { ArrowDown: 1, ArrowUp: -1 }[e.key];
    if (!by) return;
    e.preventDefault();
    items[(items.indexOf(document.activeElement) + by + items.length) % items.length]?.focus();
  });
  panel.addEventListener("toggle", (e) => {
    if (e.newState !== "closed") return;
    panel.remove();
    tabEl.focus();
  });
  pane.append(panel);
  panel.showPopover();
  positionPanel(panel, null, { point: { x: ev.clientX, y: ev.clientY } });
  panel.querySelector(".ui-menu-item:not(:disabled)")?.focus();
}

function wsWire(pane, tabEl, tab) {
  tabEl.addEventListener("pointerdown", (ev) => wsPointer(pane, tabEl, tab, ev));
  tabEl.addEventListener("contextmenu", (ev) => wsMenu(pane, tabEl, tab, ev));
  // the wheel scrolls the strip sideways
  tabEl.addEventListener("wheel", (ev) => {
    if (ev.deltaX === 0) pane._bar.scrollLeft += ev.deltaY;
  });
}

UI.wsInput = { wire: wsWire };
