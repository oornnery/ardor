// BlockEditor, block selection: whole blocks chosen by the handle, Shift or Ctrl click, a rectangle in the margin,
// Shift+Arrow past the edge of a block, Esc from the caret or Ctrl+A twice. `el._sel` holds the ids (a block brings
// its children); while it is not empty the keyboard focus is on the editor itself and the keys act on the blocks
// (ops.js has what they do, actions.js the menu).

const BLOCKS_MARQUEE_MIN = 4; // px of drag before a rectangle starts
const BLOCKS_CLICK_MS = 60; // the click of a mouseup comes in the same moment

const blocksSelRoots = (el) => el._blocks.filter((b) => el._sel.has(b.id) && !el._sel.has(b.parent));
const blocksSelList = (el) => el._blocks.filter((b) => el._sel.has(b.id));

/** The ids of `ids` and of everything inside them. */
function blocksSelClosed(el, ids) {
  const all = new Set();
  for (const id of ids) {
    all.add(id);
    for (const kid of blocksSubtree(el, id)) all.add(kid);
  }
  return all;
}

/** Paints `aria-selected` and the `selected` class on what changed since the last time (and forgets gone blocks). */
function blocksSelPaint(el) {
  for (const id of [...el._sel]) if (blocksFind(el, id) < 0) el._sel.delete(id);
  const before = el._painted;
  el._painted = new Set(el._sel);
  for (const id of new Set([...before, ...el._sel])) {
    const dom = el._doms.get(id);
    if (!dom) continue;
    dom.classList.toggle("selected", el._sel.has(id));
    if (el._sel.has(id)) dom.setAttribute("aria-selected", "true");
    else dom.removeAttribute("aria-selected");
  }
  el.classList.toggle("selecting", el._sel.size > 0);
}

/** Selects `ids` (and their children). `anchor` stays where a Shift range starts, `head` is the end that moves. */
function blocksSelSet(el, ids, anchor = ids[0], head = ids.at(-1)) {
  if (!ids.length) return blocksSelClear(el);
  blocksSelApply(el, blocksSelClosed(el, ids), anchor, head);
}

function blocksSelApply(el, set, anchor, head) {
  el._sel = set;
  [el._anchor, el._head] = [anchor, head];
  blocksMenuClose(el);
  blocksSelPaint(el);
  if (document.activeElement !== el) el.focus({ preventScroll: true });
  el._doms.get(head)?.scrollIntoView({ block: "nearest" });
  const n = blocksSelRoots(el).length;
  blocksSay(el, `${n} ${n === 1 ? "block" : "blocks"} selected.`);
}

function blocksSelClear(el) {
  if (!el._sel.size) return;
  el._sel = new Set();
  blocksActionsClose(el);
  blocksSelPaint(el);
}

/** The ids from `a` to `b` in reading order. */
function blocksSelRange(el, a, b) {
  const order = blocksOrder(el).map((x) => x.id);
  const [i, j] = [order.indexOf(a), order.indexOf(b)];
  if (i < 0 || j < 0) return [b];
  return order.slice(Math.min(i, j), Math.max(i, j) + 1);
}

const blocksSelAll = (el) => {
  const order = blocksOrder(el).map((b) => b.id);
  blocksSelSet(el, order, order[0], order.at(-1));
};

/** A block (not its text) is chosen: Esc from the caret, the handle. `extend` grows the range from the anchor. */
function blocksSelPick(el, id, extend = false) {
  if (extend && (el._anchor || el._sel.size))
    return blocksSelSet(el, blocksSelRange(el, el._anchor, id), el._anchor, id);
  blocksSelSet(el, [id], id, id);
}

/** Moves the selection one block (Shift grows it from the anchor). */
function blocksSelMove(el, dir, extend) {
  const order = blocksOrder(el).map((b) => b.id);
  const at = Math.max(0, Math.min(order.length - 1, order.indexOf(el._head) + dir));
  const id = order[at];
  if (extend) blocksSelSet(el, blocksSelRange(el, el._anchor, id), el._anchor, id);
  else blocksSelSet(el, [id], id, id);
}

// ---------------------------------------------------------------- from the caret

/** Is the caret (or the end of the selection that moves) on the first or last visual line of the block? */
function blocksFocusEdge(t, up) {
  const sel = getSelection();
  if (!sel.focusNode || !t.contains(sel.focusNode)) return false;
  const r = document.createRange();
  r.setStart(sel.focusNode, sel.focusOffset);
  r.collapse(true);
  return Math.abs(blocksRect(r, t).top - blocksRect(blocksRangeAt(t, up ? 0 : null), t).top) < 2;
}

/** Shift+Arrow at the edge of the block: this block and the next one are selected. */
function blocksSelFromCaret(el, b, dir) {
  const next = blocksNeighbor(el, b.id, dir);
  if (!next) return false;
  blocksSelSet(el, blocksSelRange(el, b.id, next.id), b.id, next.id);
  return true;
}

/** Is all the text of the block selected (or is it empty)? Then Ctrl+A goes on to the blocks. */
function blocksTextAll(t) {
  const sel = getSelection();
  return !t.textContent || (t.contains(sel.anchorNode) && sel.toString().length === t.textContent.length);
}

// ---------------------------------------------------------------- the keyboard on the selection

function blocksSelKey(el, ev) {
  if (ev.target !== el) return false;
  if (el._bmenu && blocksActionsKey(el, ev)) return true;
  const mod = ev.ctrlKey || ev.metaKey;
  const key = ev.key;
  if (key === "Tab" && el._leave) {
    ev.preventDefault();
    el._leave = false;
    blocksLeave(el, ev);
    return true;
  }
  if (!el._sel.size) {
    if (key !== "Escape") return false;
    el._leave = true;
    blocksSay(el, UI.t("blocks.editor_paused"));
    return true;
  }
  const arrow = { ArrowUp: -1, ArrowDown: 1 }[key];
  const act = () => {
    if (key === "Escape") {
      blocksSelClear(el);
      el._leave = true;
      blocksSay(el, UI.t("blocks.editor_paused"));
    } else if (arrow && ev.altKey) blocksSelShift(el, arrow);
    else if (arrow) blocksSelMove(el, arrow, ev.shiftKey);
    else if (key === "Enter") blocksSelEdit(el);
    else if (key === "Delete" || key === "Backspace") blocksSelDelete(el);
    else if (key === "Tab") blocksSelIndent(el, ev.shiftKey ? -1 : 1);
    else if (mod && key.toLowerCase() === "d") blocksSelDuplicate(el);
    else if (mod && key.toLowerCase() === "a") blocksSelAll(el);
    else if (mod && key === "/") blocksActionsOpen(el);
    else if (key === "ContextMenu" || (ev.shiftKey && key === "F10")) blocksActionsOpen(el);
    else return false;
    return true;
  };
  const done = act();
  if (done) ev.preventDefault();
  return done;
}

/** Enter on a selection: back to the text of the block the selection ended on. */
function blocksSelEdit(el) {
  const id = el._head;
  blocksSelClear(el);
  blocksFocus(el, id);
}

// ---------------------------------------------------------------- the mouse

/** Where Shift, Ctrl and a click in the margin put the selection; `true` when the click was used. */
function blocksSelMouse(el, ev) {
  if (ev.button !== 0 || el._node.p.readonly || ev.target.closest?.(".ui-blocks-menu,.ui-blocks-bar,.ui-block-actions"))
    return;
  if (blocksInView(el, ev.target)) return;
  const dom = ev.target.closest?.(".ui-block");
  if (dom && !ev.target.closest(".ui-block-add,.ui-block-grip")) {
    const typing = document.activeElement?.closest?.(".ui-block");
    const from = el._sel.size ? el._anchor : typing?.dataset.id;
    if (ev.shiftKey && from && from !== dom.dataset.id) {
      ev.preventDefault();
      blocksSelSet(el, blocksSelRange(el, from, dom.dataset.id), from, dom.dataset.id);
    } else if ((ev.ctrlKey || ev.metaKey) && (el._sel.size || typing)) {
      ev.preventDefault();
      blocksSelToggle(el, dom.dataset.id, typing?.dataset.id);
    }
    return;
  }
  if (ev.target === el || ev.target === el._list) blocksMarquee(el, ev);
}

/** Ctrl+click: the block (and what is in it) joins the selection, or leaves it; `current` is the block being typed in. */
function blocksSelToggle(el, id, current) {
  const next = new Set(el._sel.size ? el._sel : current ? blocksSelClosed(el, [current]) : []);
  const on = next.has(id);
  for (const x of blocksSelClosed(el, [id])) {
    if (on) next.delete(x);
    else next.add(x);
  }
  if (!next.size) return blocksSelClear(el);
  blocksSelApply(el, next, id, id);
}

/** A rectangle dragged from the margin selects the blocks it touches; a plain click there picks the block at that height. */
function blocksMarquee(el, ev) {
  ev.preventDefault();
  const [x0, y0] = [ev.clientX, ev.clientY];
  const box = UI.h("div", "ui-blocks-marquee");
  let drawing = false;
  const touched = (r) =>
    [...el._doms].filter(([, dom]) => {
      const body = dom.querySelector(":scope > .ui-block-body");
      const b = body?.getBoundingClientRect();
      return b && b.top < r.bottom && b.bottom > r.top && b.left < r.right && b.right > r.left;
    });
  const move = (e) => {
    if (!drawing && Math.hypot(e.clientX - x0, e.clientY - y0) < BLOCKS_MARQUEE_MIN) return;
    if (!drawing) el.append(box);
    drawing = true;
    const r = {
      left: Math.min(x0, e.clientX),
      right: Math.max(x0, e.clientX),
      top: Math.min(y0, e.clientY),
      bottom: Math.max(y0, e.clientY),
    };
    Object.assign(box.style, {
      left: `${r.left}px`,
      top: `${r.top}px`,
      width: `${r.right - r.left}px`,
      height: `${r.bottom - r.top}px`,
    });
    const ids = touched(r).map(([id]) => id);
    if (ids.length) blocksSelSet(el, ids, ids[0], ids.at(-1));
    else blocksSelClear(el);
  };
  const stop = () => {
    document.removeEventListener("mousemove", move);
    document.removeEventListener("mouseup", stop);
    box.remove();
    if (drawing) blocksSwallowClick(el);
    else blocksSelAtHeight(el, y0);
  };
  document.addEventListener("mousemove", move);
  document.addEventListener("mouseup", stop);
}

/** The click that ends a rectangle must not reach the tail (it adds a block); a click that never comes is forgotten. */
function blocksSwallowClick(el) {
  const swallow = (e) => e.stopPropagation();
  el.addEventListener("click", swallow, { capture: true, once: true });
  setTimeout(() => el.removeEventListener("click", swallow, true), BLOCKS_CLICK_MS);
}

/** A click in the margin: the block at that height is chosen (nothing there: the selection goes away). */
function blocksSelAtHeight(el, y) {
  const row = [...el._doms.values()].findLast((dom) => {
    const r = dom.querySelector(":scope > .ui-block-body")?.getBoundingClientRect();
    return r && r.top <= y && y <= r.bottom;
  });
  if (row) blocksSelPick(el, row.dataset.id);
  else blocksSelClear(el);
}

/** A click on the handle that did not drag: Shift extends, Ctrl toggles, otherwise it picks the block and opens the menu. */
function blocksGripClick(el, dom, ev) {
  const id = dom.dataset.id;
  if (ev.shiftKey) return blocksSelPick(el, id, true);
  if (ev.ctrlKey || ev.metaKey) return blocksSelToggle(el, id);
  const same = el._sel.size > 1 && el._sel.has(id);
  if (!same) blocksSelPick(el, id);
  blocksActionsOpen(el, dom._grip);
}

function blocksSelWire(el) {
  el.tabIndex = -1;
  el.addEventListener("mousedown", (ev) => blocksSelMouse(el, ev), true);
  el.addEventListener("focusin", (ev) => {
    if (el._sel.size && ev.target !== el && !ev.target.closest(".ui-block-actions")) blocksSelClear(el);
  });
  el.addEventListener("keydown", (ev) => blocksSelKey(el, ev));
  el.addEventListener("focusout", (ev) => !el.contains(ev.relatedTarget) && blocksActionsClose(el));
  el.addEventListener("contextmenu", (ev) => {
    if (!el._sel.size || blocksInView(el, ev.target)) return;
    ev.preventDefault();
    blocksActionsOpen(el);
  });
  blocksClipWire(el);
}

// used by other files: Biome looks at one file at a time and would flag them as unused
UI.blocksSelect = {
  blocksSelList,
  blocksSelWire,
  blocksSelPaint,
  blocksSelFromCaret,
  blocksFocusEdge,
  blocksTextAll,
  blocksSelAll,
  blocksSelPick,
  blocksGripClick,
};
