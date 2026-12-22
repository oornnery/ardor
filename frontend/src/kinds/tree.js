// Tree extras: the row menus (right click, Shift+F10, the ⋯ action) and moving nodes (pointer drag, Alt+arrows).
// The tree itself (rows, keys, toggling) is in datalist.js.

const TREE_DRAG_START = 4; // px before a press becomes a drag
const TREE_OPEN_DELAY = 600; // ms hovering a closed branch while dragging before it opens
const TREE_EDGE = 0.25; // the top and bottom share of a row drop before/after it; the middle drops inside
const TREE_SCROLL_EDGE = 24; // px from the tree's top or bottom where a drag scrolls it
const TREE_SCROLL_STEP = 8; // px scrolled per pointer move there

function treeRowEl(el, key) {
  return [...el.querySelectorAll(":scope > .ui-tree-item")].find((row) => row.dataset.key === key);
}

// A row's menu: its own (a menu per row) or the tree's.
function treeEntries(el, key, field) {
  return el._tree.index.get(key)?.item[field] ?? el._node.p[field] ?? null;
}

// A lazy branch whose children are not loaded: the page cannot count them, so a move into it sends index null ("at the
// end", `TreeMove.index` None).
function treeUnloaded(st, key) {
  const item = st.index.get(key).item;
  return item.lazy === true && !(item.children || []).length;
}

function treeSiblings(st, parent) {
  if (parent == null) return [...st.index].filter(([, entry]) => entry.parent == null).map(([key]) => key);
  return (st.index.get(parent).item.children || []).map((kid) => String(kid.id));
}

// ---------------------------------------------------------------- menus

function treeMenuEntry(el, panel, key, event, item) {
  if (item.sep) {
    const sep = UI.h("div", "ui-menu-sep");
    sep.setAttribute("role", "separator");
    return sep;
  }
  if (item.label != null) return UI.h("div", "ui-menu-label", item.label);
  const btn = UI.h("button", `ui-menu-item${item.destructive ? " destructive" : ""}`);
  btn.type = "button";
  btn.setAttribute("role", "menuitem");
  btn.tabIndex = -1;
  btn.disabled = !!item.disabled;
  if (item.icon) btn.append(UI.icon(item.icon, 14));
  btn.append(UI.h("span", "ui-menu-text", item.text));
  if (item.shortcut) btn.append(menuShortcut(item.shortcut));
  btn.addEventListener("click", () => {
    panel.hidePopover();
    panel._trigger.focus();
    UI.emit(el._node.id, event, [key, item.i]);
  });
  panel._items.push(btn);
  return btn;
}

// `field` is "menu" or "actions"; `at` has the ⋯ `button`, or the click `point`, or neither (under the row).
function treeOpenMenu(el, key, field, at) {
  const items = treeEntries(el, key, field);
  if (!items?.length) return false;
  el._menu?.hidePopover();
  const panel = UI.h("div", "ui-menu");
  panel.setAttribute("popover", "auto");
  panel.setAttribute("role", "menu");
  panel._items = [];
  panel._trigger = at.button || treeRowEl(el, key);
  const event = field === "menu" ? "menu" : "action";
  for (const item of items) panel.append(treeMenuEntry(el, panel, key, event, item));
  panel.addEventListener("keydown", (ev) => menuKeydown(panel, ev));
  panel.addEventListener("toggle", (ev) => {
    if (ev.newState === "open") return;
    at.button?.setAttribute("aria-expanded", "false");
    panel.remove();
    if (el._menu === panel) el._menu = null;
  });
  el.append(panel);
  el._menu = panel;
  panel.showPopover();
  at.button?.setAttribute("aria-expanded", "true");
  positionPanel(panel, panel._trigger, at.point ? { point: at.point } : { align: at.button ? "end" : "start" });
  focusFirstItem(panel);
  return true;
}

function treeActionButton(el, key, item) {
  const btn = UI.h("button", "ui-tree-action");
  btn.type = "button";
  btn.tabIndex = -1;
  btn.setAttribute("aria-label", UI.t("tree.row_actions", { label: item.label || key }));
  btn.setAttribute("aria-haspopup", "menu");
  btn.setAttribute("aria-expanded", "false");
  btn.append(UI.icon(el._node.p.actions_icon, 16));
  btn.addEventListener("click", () => treeOpenMenu(el, key, "actions", { button: btn }));
  return btn;
}

function treeContextMenu(el, ev) {
  const row = ev.target.closest(".ui-tree-item");
  const key = row?.parentElement === el ? row.dataset.key : undefined;
  if (!key || !treeEntries(el, key, "menu")?.length) return;
  ev.preventDefault();
  dataTreeMove(el, el._tree, key);
  treeOpenMenu(el, key, "menu", { point: { x: ev.clientX, y: ev.clientY } });
}

// ---------------------------------------------------------------- moving

function treeEmitMove(el, key, parent, index) {
  const st = el._tree;
  st.active = key; // the redraw with the new items keeps the focus on the moved row
  if (parent != null && !st.expanded.has(parent)) {
    st.expanded.add(parent);
    UI.emit(el._node.id, "toggle", [parent, true]);
  }
  UI.emit(el._node.id, "move", [key, parent, index]);
  return true;
}

// Alt+Up/Down: one place among the siblings; Alt+Left: out, right after the parent; Alt+Right: last child of the
// node above.
function treeStep(el, key, arrow) {
  const st = el._tree;
  const entry = st.index.get(key);
  const sibs = treeSiblings(st, entry.parent);
  const at = sibs.indexOf(key);
  if (arrow === "ArrowUp" && at > 0) return treeEmitMove(el, key, entry.parent, at - 1);
  if (arrow === "ArrowDown" && at < sibs.length - 1) return treeEmitMove(el, key, entry.parent, at + 1);
  if (arrow === "ArrowLeft" && entry.parent != null) {
    const up = st.index.get(entry.parent).parent;
    return treeEmitMove(el, key, up, treeSiblings(st, up).indexOf(entry.parent) + 1);
  }
  if (arrow === "ArrowRight" && at > 0)
    return treeEmitMove(
      el,
      key,
      sibs[at - 1],
      treeUnloaded(st, sibs[at - 1]) ? null : treeSiblings(st, sibs[at - 1]).length,
    );
  return true; // at an edge nothing moves, but the key is still the tree's
}

// The row keys the tree adds: the menu keys, and Alt+arrows when rows can move. True when handled.
function treeKey(el, key, ev) {
  if ((ev.key === "F10" && ev.shiftKey) || ev.key === "ContextMenu") return treeOpenMenu(el, key, "menu", {});
  const arrows = ["ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight"];
  if (!ev.altKey || !el._node.p.movable || !arrows.includes(ev.key)) return false;
  return treeStep(el, key, ev.key);
}

// Where dragging `from` over row `to` in `zone` lands: `{parent, index}`, or null (its own branch, or no change).
function treeDropAt(st, from, to, zone) {
  for (let k = to; k != null; k = st.index.get(k).parent) if (k === from) return null;
  const parent = zone === "inside" ? to : st.index.get(to).parent;
  const sibs = treeSiblings(st, parent);
  const rest = sibs.filter((k) => k !== from);
  const end = treeUnloaded(st, to) ? null : rest.length;
  const index = zone === "inside" ? end : rest.indexOf(to) + (zone === "after" ? 1 : 0);
  return st.index.get(from).parent === parent && sibs.indexOf(from) === index ? null : { parent, index };
}

function treeDragClear(el) {
  el.querySelector(":scope > .ui-tree-drop-line")?.remove();
  for (const row of el.querySelectorAll(":scope > :is(.drop-inside, .drag-source)"))
    row.classList.remove("drop-inside", "drag-source");
}

// The dragged row fades; the target row lights up (inside) or a line marks the gap (before/after).
function treeDragShow(el, from, to, zone) {
  treeDragClear(el);
  treeRowEl(el, from)?.classList.add("drag-source");
  const row = to && treeRowEl(el, to);
  if (!row) return;
  if (zone === "inside") return row.classList.add("drop-inside");
  const line = UI.h("div", "ui-tree-drop-line");
  line.setAttribute("aria-hidden", "true");
  line.style.top = `${row.offsetTop + (zone === "after" ? row.offsetHeight : 0)}px`;
  line.style.setProperty("--level", row.style.getPropertyValue("--level"));
  el.append(line);
}

function treeDragOver(el, drag, e) {
  const st = el._tree;
  const rect = el.getBoundingClientRect();
  if (e.clientY < rect.top + TREE_SCROLL_EDGE) el.scrollTop -= TREE_SCROLL_STEP;
  else if (e.clientY > rect.bottom - TREE_SCROLL_EDGE) el.scrollTop += TREE_SCROLL_STEP;
  const row = document.elementFromPoint(e.clientX, e.clientY)?.closest(".ui-tree-item");
  const key = row?.parentElement === el ? row.dataset.key : undefined;
  let zone = null;
  if (key) {
    const r = row.getBoundingClientRect();
    const y = (e.clientY - r.top) / r.height;
    zone = y < TREE_EDGE ? "before" : y > 1 - TREE_EDGE ? "after" : "inside";
  }
  drag.drop = zone && treeDropAt(st, drag.key, key, zone);
  treeDragShow(el, drag.key, drag.drop && key, zone);
  const closed = drag.drop && zone === "inside" && dataTreeKids(st.index.get(key).item) && !st.expanded.has(key);
  const wait = closed ? key : null;
  if (wait === drag.wait) return;
  clearTimeout(drag.timer);
  drag.wait = wait;
  if (wait) drag.timer = setTimeout(() => dataTreeToggle(el, st, wait, true), TREE_OPEN_DELAY);
}

// Pointer drag (native drag freezes Qt). Esc cancels; releasing over a valid place emits `move`.
function treeDrag(el, ev) {
  const row = ev.target.closest(".ui-tree-item");
  if (ev.button !== 0 || row?.parentElement !== el || !row.dataset.key || ev.target.closest(".ui-tree-action")) return;
  const drag = { key: row.dataset.key, on: false, drop: null, wait: null, timer: 0 };
  const move = (e) => {
    if (!drag.on && Math.hypot(e.clientX - ev.clientX, e.clientY - ev.clientY) < TREE_DRAG_START) return;
    drag.on = true;
    el.classList.add("dragging");
    treeDragOver(el, drag, e);
  };
  const stop = (e) => {
    document.removeEventListener("pointermove", move);
    document.removeEventListener("pointerup", stop);
    document.removeEventListener("pointercancel", stop);
    document.removeEventListener("keydown", cancel, true);
    clearTimeout(drag.timer);
    treeDragClear(el);
    el.classList.remove("dragging");
    if (!drag.on) return;
    el._dragged = true; // the click that follows the release is not a pick
    setTimeout(() => {
      el._dragged = false;
    });
    if (e.type === "pointerup" && drag.drop) treeEmitMove(el, drag.key, drag.drop.parent, drag.drop.index);
  };
  const cancel = (e) => {
    if (e.key !== "Escape") return;
    e.preventDefault();
    e.stopPropagation();
    stop(e);
  };
  document.addEventListener("pointermove", move);
  document.addEventListener("pointerup", stop);
  document.addEventListener("pointercancel", stop);
  document.addEventListener("keydown", cancel, true);
}

// used by datalist.js: Biome looks at one file at a time and would flag them as unused
UI.treeExtras = { treeActionButton, treeContextMenu, treeKey, treeDrag };
