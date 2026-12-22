// MarkdownEditor, live view, history. The editor replaces the nodes of the lines it draws again, which empties the
// native undo of the browser, so it keeps its own: a stack of edits `{at, del, ins, before, after}` (text removed and
// inserted at an offset, and the selection before and after). Typing, and runs of Backspace or Delete, within a pause
// of each other are one step. Ctrl+Z, Ctrl+Shift+Z and Ctrl+Y (and the undo of the browser menu) call it.

const MDL_UNDO_MAX = 200; // steps kept
const MDL_UNDO_PAUSE = 800; // ms between two edits that still make one step

/** Joins `op` into `last` when both are the same kind of run (typing, Backspace, Delete) and touch. */
function mdlMerge(last, op) {
  if (op.kind === "type" && op.at === last.at + last.ins.length) last.ins += op.ins;
  else if (op.kind === "back" && op.at + op.del.length === last.at) {
    last.at = op.at;
    last.del = op.del + last.del;
  } else if (op.kind === "fwd" && op.at === last.at) last.del += op.del;
  else return false;
  last.after = op.after;
  return true;
}

function mdlUndoPush(L, op) {
  const u = L.undo;
  u.redo.length = 0;
  op.t = performance.now();
  const last = u.stack.at(-1);
  if (last?.kind === op.kind && op.kind && op.t - last.t < MDL_UNDO_PAUSE && mdlMerge(last, op)) {
    last.t = op.t;
    return;
  }
  u.stack.push(op);
  if (u.stack.length > MDL_UNDO_MAX) u.stack.shift();
}

function mdlUndoApply(L, at, from, to, sel) {
  mdlSplice(L, at, at + from.length, to);
  mdlPlace(L, ...sel);
  L.onEdit?.();
}

function mdlUndo(L) {
  const op = L.undo.stack.pop();
  if (!op) return;
  mdlUndoApply(L, op.at, op.ins, op.del, op.before);
  L.undo.redo.push(op);
  if (L.undo.stack.length) L.undo.stack.at(-1).t = 0; // what is typed next is a new step
}

function mdlRedo(L) {
  const op = L.undo.redo.pop();
  if (!op) return;
  mdlUndoApply(L, op.at, op.del, op.ins, op.after);
  op.t = 0;
  L.undo.stack.push(op);
}

UI.md ??= {};
UI.md.undo = { push: mdlUndoPush, undo: mdlUndo, redo: mdlRedo };
