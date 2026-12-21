// MarkdownEditor, live view: ONE `contenteditable` element with one `.md-ln` element per source line. `lines` (strings)
// and `els` (elements) are the model: the text is `lines.join("\n")`, and the DOM only shows it. Edits never trust the
// browser to change the structure: md-live-input.js turns them into `mdlEdit(a, b, text)` on offsets of the source, and
// only the lines that changed are drawn again (md-live-render.js). The lines with the caret, or touched by the
// selection, get `.act`: CSS shows their markers (a whole code fence when the caret is in it). The caret is saved and
// restored as (line, column).

const MDL_MAX = 200000; // characters, as `MAX_MARKDOWN` in Python

UI.md ??= {};

// ---------------------------------------------------------------- positions

/** [line, column] of the offset `off` in the source. */
function mdlLocate(L, off) {
  let rest = off;
  for (let i = 0; i < L.lines.length; i++) {
    const n = L.lines[i].length;
    if (rest <= n) return [i, rest];
    rest -= n + 1;
  }
  const last = L.lines.length - 1;
  return [last, L.lines[last].length];
}

function mdlOffset(L, line, col) {
  let off = col;
  for (let i = 0; i < line; i++) off += L.lines[i].length + 1;
  return off;
}

/** The source between two offsets. */
function mdlSlice(L, a, b) {
  const [l1, c1] = mdlLocate(L, a);
  const [l2, c2] = mdlLocate(L, b);
  if (l1 === l2) return L.lines[l1].slice(c1, c2);
  return [L.lines[l1].slice(c1), ...L.lines.slice(l1 + 1, l2), L.lines[l2].slice(0, c2)].join("\n");
}

/** [line, column] of a DOM point inside the editor; null for a point outside the lines. */
function mdlPoint(L, node, offset) {
  if (node === L.box) {
    const at = Math.min(offset, L.els.length - 1);
    return [at, offset > at ? L.lines[at].length : 0];
  }
  let el = node;
  while (el && el.parentNode !== L.box) el = el.parentNode;
  const line = el ? L.els.indexOf(el) : -1;
  if (line < 0) return null;
  const range = document.createRange();
  range.setStart(el, 0);
  range.setEnd(node, offset);
  return [line, range.toString().length];
}

/** The DOM point (text node and offset) of a [line, column]. */
function mdlNode(L, line, col) {
  const el = L.els[line];
  const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
  let rest = col;
  for (let n = walker.nextNode(); n; n = walker.nextNode()) {
    if (rest <= n.length) return [n, rest];
    rest -= n.length;
  }
  return [el, 0];
}

/** The selection as source offsets [start, end], or null when it is not inside the editor. */
function mdlGetSel(L) {
  const s = getSelection();
  if (!s.rangeCount || !L.box.contains(s.anchorNode) || !L.box.contains(s.focusNode)) return null;
  const p = mdlPoint(L, s.anchorNode, s.anchorOffset);
  const q = mdlPoint(L, s.focusNode, s.focusOffset);
  if (!p || !q) return null;
  const [x, y] = [mdlOffset(L, ...p), mdlOffset(L, ...q)];
  return x <= y ? [x, y] : [y, x];
}

// ---------------------------------------------------------------- active lines

/** The line to start from, or to end at, to take the whole code fence that holds `i`. */
function mdlFenceEdge(L, i, dir) {
  const last = L.lines.length - 1;
  if (dir < 0 && (L.kinds[i] === MDL_BODY || L.kinds[i] === MDL_CLOSE)) {
    while (i > 0 && L.kinds[i] !== MDL_OPEN) i--;
  } else if (dir > 0 && mdlInside(L.kinds[i])) {
    while (i < last && L.kinds[i] !== MDL_CLOSE) i++;
  }
  return i;
}

/** `.act` on the lines `range` ([first, last]) touches, a whole fence included; none for `null`. */
function mdlSyncActive(L, range) {
  const next = new Set(range ? L.els.slice(mdlFenceEdge(L, range[0], -1), mdlFenceEdge(L, range[1], 1) + 1) : []);
  for (const el of L.act) if (!next.has(el)) el.classList.remove("act");
  for (const el of next) if (!L.act.has(el)) el.classList.add("act");
  L.act = next;
}

/** Characters of the first line before its visible text: the hidden markers that "Select all" starts after. */
function mdlLead(el) {
  let n = 0;
  for (const kid of el.children) {
    if (!kid.classList.contains("md-mk")) break;
    n += kid.textContent.length;
  }
  return n;
}

function mdlSelectionChange(L) {
  if (document.activeElement !== L.box) return;
  let sel = mdlGetSel(L);
  if (!sel) return;
  // "Select all" from the context menu starts after the hidden marker of the first line and would leave it out
  if (sel[1] === L.size && sel[0] > 0 && sel[0] <= mdlLead(L.els[0])) {
    sel = [0, L.size];
    mdlPlace(L, ...sel);
  }
  L.sel = sel;
  mdlSyncActive(L, [mdlLocate(L, sel[0])[0], mdlLocate(L, sel[1])[0]]);
}

/** Selects `a..b` of the source (when the editor has the focus) and keeps the caret in view. */
function mdlPlace(L, a, b = a) {
  L.sel = [a, b];
  if (document.activeElement !== L.box) return;
  const [p, q] = [mdlLocate(L, a), mdlLocate(L, b)];
  mdlSyncActive(L, [p[0], q[0]]);
  const [n1, o1] = mdlNode(L, ...p);
  const [n2, o2] = mdlNode(L, ...q);
  getSelection().setBaseAndExtent(n1, o1, n2, o2);
  mdlReveal(L, q[0]);
}

/** Scrolls the editor (only it) so that the focus point of the selection shows. */
function mdlReveal(L, line) {
  const s = getSelection();
  const rect = (s.rangeCount && s.getRangeAt(0).getClientRects()[0]) || L.els[line].getBoundingClientRect();
  const box = L.box.getBoundingClientRect();
  const gap = rect.height;
  if (rect.bottom > box.bottom - gap) L.box.scrollTop += rect.bottom - box.bottom + gap;
  else if (rect.top < box.top + gap) L.box.scrollTop -= box.top + gap - rect.top;
}

// ---------------------------------------------------------------- the lines

/** Replaces `del` items of `arr` at `at` with `items` (no spread: a paste can have thousands); returns the removed. */
function mdlArr(arr, at, del, items) {
  const gone = arr.slice(at, at + del);
  if (del === items.length) {
    for (let i = 0; i < del; i++) arr[at + i] = items[i];
    return gone;
  }
  const tail = arr.splice(at + del);
  arr.length = at;
  for (const x of items) arr.push(x);
  for (const x of tail) arr.push(x);
  return gone;
}

/** A line is inside a code fence when the line before it opens the fence or is inside it. */
const mdlInside = (kind) => kind === MDL_OPEN || kind === MDL_BODY;
const mdlIn = (L, i) => i > 0 && mdlInside(L.kinds[i - 1]);

/** Draws `count` lines from `from`, then the lines after them whose place in a code fence changed. */
function mdlDrawFrom(L, from, count) {
  let i = from;
  for (; i < from + count; i++) L.kinds[i] = mdlDraw(L.els[i], L.lines[i], mdlIn(L, i));
  const wasIn = (k) => k === MDL_BODY || k === MDL_CLOSE;
  while (i < L.lines.length && wasIn(L.kinds[i]) !== mdlIn(L, i)) {
    L.kinds[i] = mdlDraw(L.els[i], L.lines[i], mdlIn(L, i));
    i++;
  }
}

/** The primitive: `a..b` of the source becomes `text`. Lines, elements and the draw; no caret, no history. */
function mdlSplice(L, a, b, text) {
  const [l1, c1] = mdlLocate(L, a);
  const [l2, c2] = mdlLocate(L, b);
  const mid = (L.lines[l1].slice(0, c1) + text + L.lines[l2].slice(c2)).split("\n");
  const del = l2 - l1 + 1;
  const keep = Math.min(del, mid.length);
  mdlArr(L.lines, l1, del, mid);
  mdlArr(
    L.kinds,
    l1,
    del,
    mid.map(() => MDL_NONE),
  );
  const fresh = mid.slice(keep).map(() => UI.h("div", "md-ln"));
  for (const el of mdlArr(L.els, l1 + keep, del - keep, fresh)) {
    el.remove();
    L.act.delete(el);
  }
  if (fresh.length) {
    const frag = document.createDocumentFragment();
    for (const el of fresh) frag.append(el);
    L.els[l1 + keep - 1].after(frag);
  }
  L.size += text.length - (b - a);
  L._v = null;
  mdlDrawFrom(L, l1, mid.length);
  L.box.toggleAttribute("data-empty", L.size === 0);
}

/** An edit by the user or a shortcut: history, the caret at `selA..selB` and the change for Python. */
function mdlEdit(L, a, b, text, selA = a + text.length, selB = selA, kind = null) {
  if (L.size - (b - a) + text.length > MDL_MAX) return false;
  const before = mdlGetSel(L) ?? L.sel;
  const removed = mdlSlice(L, a, b);
  mdlSplice(L, a, b, text);
  UI.md.undo.push(L, { at: a, del: removed, ins: text, before, after: [selA, selB], kind });
  mdlPlace(L, selA, selB);
  L.onEdit?.();
  return true;
}

/** All the text at once (first draw, a new text from Python, a change of view). The history starts again. */
function mdlSetText(L, text) {
  L.lines = text.split("\n");
  L.size = text.length;
  L._v = text;
  L.act = new Set();
  L.kinds = [];
  L.els = L.lines.map(() => UI.h("div", "md-ln"));
  const frag = document.createDocumentFragment();
  L.lines.forEach((line, i) => {
    L.kinds[i] = mdlDraw(L.els[i], line, mdlIn(L, i));
    frag.append(L.els[i]);
  });
  L.box.replaceChildren(frag);
  L.box.toggleAttribute("data-empty", !text);
  L.undo = { stack: [], redo: [] };
  L.sel = [Math.min(L.sel[0], L.size), Math.min(L.sel[1], L.size)];
}

/** A text that comes from Python: the caret stays where it was, as far as the new text goes. */
function mdlReplaceAll(L, text) {
  const sel = mdlGetSel(L) ?? L.sel;
  mdlSetText(L, text);
  mdlPlace(L, Math.min(sel[0], L.size), Math.min(sel[1], L.size));
}

// ---------------------------------------------------------------- the editor

function mdlBox(label) {
  const box = UI.h("div", "ui-mdlive");
  box.setAttribute("role", "textbox");
  box.setAttribute("aria-multiline", "true");
  box.setAttribute("aria-label", label);
  box.spellcheck = true;
  return box;
}

/** The live editor of `el`: it has the shape of the text model (md-model.js) plus what the kind needs. */
function mdlCreate(label) {
  const L = {
    box: mdlBox(label),
    lines: [""],
    els: [],
    kinds: [],
    act: new Set(),
    size: 0,
    sel: [0, 0],
    readOnly: false,
    composing: false,
    _v: null,
    addEventListener: (...args) => L.box.addEventListener(...args),
    get value() {
      return (L._v ??= L.lines.join("\n"));
    },
    get selectionStart() {
      return (mdlGetSel(L) ?? L.sel)[0];
    },
    get selectionEnd() {
      return (mdlGetSel(L) ?? L.sel)[1];
    },
    edit(from, to, text, a, b) {
      L.box.focus({ preventScroll: true });
      mdlEdit(L, from, to, text, a, b);
    },
    setText: (text) => mdlSetText(L, text),
    replaceAll: (text) => mdlReplaceAll(L, text),
    setReadOnly(on) {
      L.readOnly = on;
      L.box.contentEditable = on ? "false" : "plaintext-only";
      if (!on && L.box.contentEditable !== "plaintext-only") L.box.contentEditable = "true"; // no plaintext-only here
      L.box.setAttribute("aria-readonly", String(on));
    },
  };
  mdlSetText(L, "");
  L.onSel = () => mdlSelectionChange(L);
  document.addEventListener("selectionchange", L.onSel);
  L.box.addEventListener("focusout", () => mdlSyncActive(L, null));
  return L;
}

function mdlDestroy(L) {
  document.removeEventListener("selectionchange", L.onSel);
}

UI.md.live = mdlCreate;
UI.md.destroy = mdlDestroy;
