// MarkdownEditor, live view, input. The browser never changes the lines itself: every `beforeinput` is cancelled and
// turned into an edit of the source (`mdlEdit`), so the one-element-per-line structure cannot break. Two paths stay
// native: an IME composition (nothing is touched between `compositionstart` and `compositionend`) and whatever else
// mutates the DOM, which `mdlReconcile` reads back from the line with the caret. Keys: the shortcuts of
// md/editor/keys.js, Ctrl+Z / Ctrl+Shift+Z / Ctrl+Y for the history, Ctrl+Enter toggles the task of the caret line
// (the box is one textbox, so a task cannot be a checkbox of its own: the change is announced by `onTask`).

const MDL_TASK = /^([ \t]*[-*+][ \t]+\[)([ xX])\]/;

/** Source offsets of the first target range of the event, when it is inside the editor. */
function mdlTarget(L, ev) {
  const r = ev.getTargetRanges?.()[0];
  if (!r || !L.box.contains(r.startContainer) || !L.box.contains(r.endContainer)) return null;
  const p = mdlPoint(L, r.startContainer, r.startOffset);
  const q = mdlPoint(L, r.endContainer, r.endOffset);
  return p && q ? [mdlOffset(L, ...p), mdlOffset(L, ...q)] : null;
}

/** [from, to, text, kind] of a deletion; the browser says how far a word or a line goes. */
function mdlDelete(L, type, [a, b]) {
  if (a !== b) return [a, b, "", null];
  const back = type.includes("Backward");
  const [line, col] = mdlLocate(L, a);
  if (back && col === 0) return line ? [a - 1, a, "", "back"] : null;
  if (!back && col === L.lines[line].length) return line < L.lines.length - 1 ? [a, a + 1, "", "fwd"] : null;
  const unit = type.includes("Word") ? "word" : type.includes("Line") ? "lineboundary" : "character";
  getSelection().modify("extend", back ? "backward" : "forward", unit);
  const [x, y] = mdlGetSel(L) ?? [a, a];
  mdlPlace(L, a);
  return x === y ? null : [x, y, "", unit === "character" ? (back ? "back" : "fwd") : null];
}

/** [from, to, text, kind] of an insertion event. */
function mdlInsert(L, ev, sel) {
  const type = ev.inputType;
  const fromData = ev.dataTransfer?.getData("text/plain") ?? ev.data ?? "";
  if (type === "insertText") {
    const text = ev.data ?? fromData;
    return [...sel, text, sel[0] === sel[1] && text.length <= 2 && !text.includes("\n") ? "type" : null];
  }
  if (type === "insertParagraph" || type === "insertLineBreak") return [...sel, "\n", null];
  const range = type === "insertFromDrop" || type === "insertReplacementText" ? mdlTarget(L, ev) : null;
  return [...(range ?? sel), fromData.replace(/\r\n?/g, "\n"), null];
}

function mdlBeforeInput(L, ev) {
  const type = ev.inputType;
  if (L.composing || ev.isComposing || type.includes("Composition")) return;
  ev.preventDefault();
  if (L.readOnly) return;
  if (type === "historyUndo") return UI.md.undo.undo(L);
  if (type === "historyRedo") return UI.md.undo.redo(L);
  const sel = mdlGetSel(L);
  if (!sel) return;
  const plan = type.startsWith("insert")
    ? mdlInsert(L, ev, sel)
    : type.startsWith("delete")
      ? mdlDelete(L, type, sel)
      : null;
  if (plan && (plan[2] || plan[0] !== plan[1])) mdlEdit(L, plan[0], plan[1], plan[2], undefined, undefined, plan[3]);
}

/** Reads back a change the browser made to the DOM (composition, a correction) from the line with the caret. */
function mdlReconcile(L) {
  const s = getSelection();
  const point = s.rangeCount && L.box.contains(s.anchorNode) ? mdlPoint(L, s.anchorNode, s.anchorOffset) : null;
  const intact = L.box.children.length === L.els.length && L.els.every((el, i) => L.box.children[i] === el);
  if (!intact) return mdlRebuild(L, point);
  if (!point) return;
  const [line, col] = point;
  const old = L.lines[line];
  const text = L.els[line].textContent;
  if (text === old) return;
  let head = 0;
  while (head < old.length && head < text.length && old[head] === text[head]) head++;
  let tail = 0;
  while (tail < old.length - head && tail < text.length - head && old.at(-1 - tail) === text.at(-1 - tail)) tail++;
  const at = mdlOffset(L, line, head);
  mdlEdit(L, at, at + old.length - head - tail, text.slice(head, text.length - tail), mdlOffset(L, line, col));
}

/** The structure is not ours any more: the text is read from the children and the editor is drawn again. */
function mdlRebuild(L, point) {
  const text = [...L.box.children].map((el) => el.textContent).join("\n");
  const at = point ? Math.min(point[0], L.box.children.length - 1) : 0;
  const caret = point ? point[1] : 0;
  mdlSetText(L, text);
  mdlPlace(L, mdlOffset(L, at, Math.min(caret, L.lines[at]?.length ?? 0)));
  L.onEdit?.();
}

// ---------------------------------------------------------------- clipboard, tasks, keys

function mdlCopy(L, ev, cut) {
  const sel = mdlGetSel(L);
  if (!sel || sel[0] === sel[1]) return;
  ev.preventDefault();
  ev.clipboardData.setData("text/plain", mdlSlice(L, ...sel));
  if (cut && !L.readOnly) mdlEdit(L, sel[0], sel[1], "");
}

/** `[ ]` to `[x]` and back on the line; the caret stays where it was. */
function mdlToggle(L, line) {
  const m = MDL_TASK.exec(L.lines[line]);
  if (!m || L.readOnly) return false;
  const at = mdlOffset(L, line, m[1].length);
  const sel = mdlGetSel(L) ?? L.sel;
  mdlEdit(L, at, at + 1, m[2] === " " ? "x" : " ", ...sel);
  L.onTask?.(m[2] === " ", L.lines[line].slice(m[0].length).trim());
  return true;
}

/** A mouse press on the box drawn for a task (inactive line): toggles it instead of placing the caret. */
function mdlPress(L, ev) {
  const line = ev.target;
  if (ev.button !== 0 || !line.classList?.contains("md-task") || line.classList.contains("act")) return;
  const box = getComputedStyle(line, "::before");
  const [left, width] = [parseFloat(box.left), parseFloat(box.width)];
  if (ev.offsetX < left || ev.offsetX > left + width) return;
  ev.preventDefault();
  mdlToggle(L, L.els.indexOf(line));
}

const MDL_VERTICAL = { ArrowDown: 1, ArrowUp: -1 };

/** A fence line out of the caret's reach shows nothing to land on, so the browser steps over it: the arrow keys enter
 *  the block at that fence line instead (the whole block then shows its markers) and the next key goes on from there. */
function mdlEnterFence(L, ev) {
  const step = MDL_VERTICAL[ev.key];
  const sel = getSelection();
  if (!step || ev.shiftKey || ev.altKey || ev.ctrlKey || ev.metaKey || !sel.rangeCount || !sel.isCollapsed)
    return false;
  const at = mdlGetSel(L);
  if (!at) return false;
  const [line, col] = mdlLocate(L, at[0]);
  const next = line + step;
  const kind = L.kinds[next];
  if ((kind !== MDL_OPEN && kind !== MDL_CLOSE) || L.els[next].classList.contains("act")) return false;
  const caret = sel.getRangeAt(0).getClientRects()[0] ?? L.els[line].getBoundingClientRect();
  const box = L.els[line].getBoundingClientRect();
  const edge = step > 0 ? box.bottom - caret.bottom : caret.top - box.top; // only the last row of a wrapped line
  if (edge > caret.height / 2) return false;
  ev.preventDefault();
  mdlPlace(L, mdlOffset(L, next, Math.min(col, L.lines[next].length)));
  return true;
}

function mdlKey(L, ev) {
  if (ev.isComposing || L.composing) return;
  const mod = (ev.ctrlKey || ev.metaKey) && !ev.altKey;
  const key = ev.key.toLowerCase();
  if (mod && (key === "z" || key === "y")) {
    ev.preventDefault();
    if (L.readOnly) return;
    if (key === "y" || ev.shiftKey) UI.md.undo.redo(L);
    else UI.md.undo.undo(L);
  } else if (mod && key === "a") {
    ev.preventDefault(); // the browser would start after the hidden marker of the first line
    mdlPlace(L, 0, L.size);
  } else if (mod && key === "enter") {
    if (mdlToggle(L, mdlLocate(L, L.selectionStart)[0])) ev.preventDefault();
  } else if (!mdlEnterFence(L, ev)) UI.mdEdit.key(L, ev);
}

/** Wires the events of the editor box. */
function mdlWire(L) {
  const box = L.box;
  box.addEventListener("beforeinput", (ev) => mdlBeforeInput(L, ev));
  box.addEventListener("input", () => {
    if (!L.composing) mdlReconcile(L);
  });
  box.addEventListener("compositionstart", () => {
    L.composing = true;
  });
  box.addEventListener("compositionend", () => {
    L.composing = false;
    mdlReconcile(L);
  });
  box.addEventListener("keydown", (ev) => mdlKey(L, ev));
  box.addEventListener("paste", (ev) => UI.mdEdit.paste(L, ev));
  box.addEventListener("copy", (ev) => mdlCopy(L, ev, false));
  box.addEventListener("cut", (ev) => mdlCopy(L, ev, true));
  box.addEventListener("mousedown", (ev) => mdlPress(L, ev));
  box.addEventListener("dragstart", (ev) => ev.preventDefault()); // text is moved with cut and paste
}

UI.md ??= {};
UI.md.wire = mdlWire;
