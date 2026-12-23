// BlockEditor, history. The browser's own undo knows nothing of blocks, so the editor keeps its steps: every change ends
// in `blocksCommit`, which compares the document with the last one seen and stores the blocks before and after. Typing in
// one block within a pause is one step; opening a toggle is none. A document from the app takes out the steps
// on what it changed (`blocksUndoOver`).
// `clip` has the addresses of the last copy or cut: a cut block has left the document but may come back by a paste.

const BLOCKS_UNDO_MAX = 200; // steps kept
const BLOCKS_UNDO_PAUSE = 800; // ms between two edits of a block that still make one step

const blocksUndoNew = (el) => ({
  seen: blocksBaseOf(blocksFrom(el._blocks)),
  past: [],
  next: [],
  busy: false,
  clip: [],
});
const blocksUndoCopy = (b) => blocksFrom([b])[0];

/** Stores what changed since the last call. `typed`: the change is text being typed, not an action. */
function blocksUndoRecord(el, typed = false) {
  const u = el._undo;
  const delta = blocksDeltaOf(u.seen, el._blocks);
  if (!delta) return;
  const now = new Map(el._blocks.map((b) => [b.id, b]));
  const pairs = new Map(); // id -> [before, after], `null` where the block does not exist
  for (const { id } of delta.blocks) pairs.set(id, [u.seen.by.get(id) || null, blocksUndoCopy(now.get(id))]);
  for (const [id, b] of u.seen.by) if (!now.has(id)) pairs.set(id, [b, null]);
  const step = { pairs, order: delta.order && [u.seen.ids, delta.order], typed: "", t: performance.now() };
  for (const [id, [, b]] of pairs) {
    if (b) u.seen.by.set(id, b);
    else u.seen.by.delete(id);
  }
  if (delta.order) u.seen.ids = delta.order;
  const quiet = !delta.order && delta.blocks.every((p) => Object.keys(p).every((k) => k === "id" || k === "open"));
  if (u.busy || quiet) return;
  u.next = [];
  if (typed && !step.order && pairs.size === 1) [step.typed] = pairs.keys();
  const last = u.past.at(-1);
  if (step.typed && last?.typed === step.typed && step.t - last.t < BLOCKS_UNDO_PAUSE) {
    last.pairs.get(step.typed)[1] = pairs.get(step.typed)[1];
    last.t = step.t;
    return;
  }
  u.past.push(step);
  if (u.past.length > BLOCKS_UNDO_MAX) u.past.shift();
}

/** The document of the app (`theirs`) with what the user wrote over it (`next`) takes the place of the one on the page. The
 *  steps on blocks the app left alone stay; so do the ones that add, remove or move blocks, if the app did none of it. */
function blocksUndoOver(el, theirs, next) {
  const u = el._undo;
  const { order, blocks, gone } = blocksDeltaOf(blocksBaseOf(el._blocks), next);
  const changed = [...blocks.map((b) => b.id), ...gone];
  const keep = (steps) => {
    const out = new Set(changed); // a step dropped takes along the older ones of its blocks
    let moved = !!order;
    const stays = (step) => {
      const ids = [...step.pairs.keys()];
      if (!(step.order && moved) && !ids.some((id) => out.has(id))) return true;
      for (const id of ids) out.add(id);
      moved ||= !!step.order;
      return false;
    };
    return steps.reverse().filter(stays).reverse();
  };
  u.past = keep(u.past);
  u.next = keep(u.next);
  const app = new Map(theirs.map((b) => [b.id, b]));
  u.seen = blocksBaseOf(blocksFrom(next.map((b) => (changed.includes(b.id) && app.get(b.id)) || b)));
  el._blocks = next;
  blocksUndoRecord(el, true);
}

/** The block the cursor goes to: the first one the step brings back or changes, or the one above what it removes. */
function blocksUndoTarget(el, step, side) {
  const hit = el._blocks.find((b) => step.pairs.has(b.id));
  if (hit || !step.order) return hit;
  const [from, to] = [step.order[1 - side], step.order[side]];
  const at = from.findIndex((id, i) => id !== to[i]);
  return el._blocks[Math.max(0, Math.min(at, el._blocks.length) - 1)];
}

/** Visible offset where `after` stops differing from `before`, seen from the end. */
function blocksUndoCaret(before, after) {
  let same = 0;
  const max = Math.min(before.length, after.length);
  while (same < max && before.at(-1 - same) === after.at(-1 - same)) same++;
  return after.length - same;
}

/** Focus where the step acted; a table goes back to the cell that changed. */
function blocksUndoFocus(el, target, was, text) {
  const dom = el._doms.get(target?.id);
  if (!dom) return el.focus({ preventScroll: true }); // outside the block in focus: the keys still reach the editor
  const r = target.type === "table" && was ? target.rows.findIndex((row, i) => `${row}` !== `${was.rows[i]}`) : -1;
  if (r >= 0) {
    const c = target.rows[r].findIndex((cell, i) => cell !== was.rows[r]?.[i]);
    blocksCellAt(dom, r, Math.max(c, 0)).focus();
  } else
    blocksFocus(el, target.id, dom._text && text !== undefined ? blocksUndoCaret(text, dom._text.textContent) : null);
  if (!el.contains(document.activeElement)) el.focus({ preventScroll: true });
  dom.scrollIntoView({ block: "nearest" });
}

/** Takes the document to one side of `step`: 0 is before it, 1 after it. */
function blocksUndoApply(el, step, side) {
  const by = new Map(el._blocks.map((b) => [b.id, b]));
  const before = new Map(by);
  for (const [id, pair] of step.pairs) {
    const b = pair[side];
    if (b) by.set(id, { ...blocksUndoCopy(b), open: by.has(id) ? by.get(id).open : b.open });
    else by.delete(id);
  }
  el._blocks = (step.order ? step.order[side] : el._blocks.map((b) => b.id)).map((id) => by.get(id));
  const target = blocksUndoTarget(el, step, side);
  for (let box = by.get(target?.parent); box; box = by.get(box.parent)) if (box.type === "toggle") box.open = true;
  const text = el._doms.get(target?.id)?._text?.textContent;
  blocksMenuClose(el);
  blocksSelClear(el);
  blocksSync(el);
  blocksUndoFocus(el, target, before.get(target?.id), text);
  el._undo.busy = true;
  blocksCommit(el, true);
  el._undo.busy = false;
}

function blocksUndoRun(el, back) {
  const u = el._undo;
  blocksUndoRecord(el); // what was not sent yet is a step too
  const step = (back ? u.past : u.next).pop();
  if (!step) return;
  step.typed = ""; // what is typed next is a new step
  (back ? u.next : u.past).push(step);
  blocksUndoApply(el, step, back ? 0 : 1);
  blocksSay(el, UI.t(back ? "blocks.undone" : "blocks.redone"));
}

/** Is the event the field's own? A form field, a component of the app, or a copy of a block of another document. */
function blocksUndoForeign(el, target) {
  if (target.matches("input,textarea,select") || blocksInView(el, target)) return true;
  const copy = target.closest(".ui-blocks-sub")?.closest(".ui-block");
  return !!copy && blocksFind(el, el._blocks[blocksFind(el, copy.dataset.id)]?.ref) < 0;
}

function blocksUndoWire(el) {
  el.addEventListener("keydown", (ev) => {
    const key = ev.key.toLowerCase();
    if (!(ev.ctrlKey || ev.metaKey) || ev.altKey || ev.defaultPrevented || (key !== "z" && key !== "y")) return;
    if (UI.appKey(ev) || blocksUndoForeign(el, ev.target)) return;
    ev.preventDefault();
    blocksUndoRun(el, key === "z" && !ev.shiftKey);
  });
  el.addEventListener("beforeinput", (ev) => {
    // the browser's menu
    if (!["historyUndo", "historyRedo"].includes(ev.inputType) || blocksUndoForeign(el, ev.target)) return;
    ev.preventDefault();
    blocksUndoRun(el, ev.inputType === "historyUndo");
  });
}

// used by other files: Biome looks at one file at a time and would flag them as unused
UI.blocksUndo = { blocksUndoNew, blocksUndoOver, blocksUndoRecord, blocksUndoWire };
