// BlockEditor: typing in a block (Enter, Backspace, Tab, shortcuts) and the arrows between blocks.

// ---------------------------------------------------------------- editing

function blocksInput(el, t) {
  const b = el._blocks[blocksFind(el, t.closest(".ui-block").dataset.id)];
  if (!t.textContent) t.replaceChildren(); // removes the <br> the browser leaves
  const shortcut = b.type === "paragraph" && !el._synced && BLOCKS_SHORTCUTS[t.textContent.replaceAll(" ", " ")];
  if (shortcut) {
    blocksRetype(el, b, shortcut, "");
    return;
  }
  const text = blocksRead(t, b.type);
  if (text.length > el._node.p.max_text) {
    blocksFill(t, b); // went over the limit: what was valid stays
    blocksPlace(t, null);
    return blocksSay(el, UI.t("blocks.text_limit", { max: el._node.p.max_text }));
  }
  b.text = text;
  if (b.type === "equation") blocksEquationDraw(el._doms.get(b.id), b);
  if (!el._synced) blocksMenuCheck(el, t, b);
  blocksCommit(el);
}

function blocksPaste(el, t, ev) {
  if (t.contentEditable === "false") return ev.preventDefault(); // the paste event comes in read-only text too
  if (blocksClipPaste(el, t, ev)) return;
  ev.preventDefault();
  if (blocksPasteRich(el, t, ev)) return;
  const code = t.classList.contains("ui-code");
  const raw = ev.clipboardData.getData("text/plain");
  const text = code ? raw : blocksSafe(blocksPasteOneLine(raw), blocksPasteKnown(el));
  const room =
    el._node.p.max_text - blocksRead(t, code ? "code" : "paragraph").length + getSelection().toString().length;
  if (text.length > room) blocksSay(el, UI.t("blocks.paste_cut", { max: el._node.p.max_text }));
  document.execCommand("insertText", false, blocksCut(text, room));
}

function blocksEnter(el, t, b) {
  if (b.type === "code") return blocksCodeEnter(el, t, b);
  if (!b.text && b.type !== "paragraph" && !BLOCKS_ATOMS.includes(b.type)) {
    if (!b.indent) return blocksRetype(el, b, "paragraph", "");
    b.indent -= 1;
    return blocksResync(el, b);
  }
  if (!b.text && b.parent && b.type === "paragraph" && blocksUnnest(el, b)) return blocksResync(el, b);
  if (blocksFull(el)) return;
  const [head, tail] = blocksSplit(t, b.type);
  const list = BLOCK_LISTS.includes(b.type);
  b.text = head;
  const nb = blocksNew(el, list ? b.type : "paragraph", tail, list ? b.indent : 0, b);
  el._blocks.splice(blocksFind(el, b.id) + 1, 0, nb);
  blocksSync(el);
  blocksFocus(el, nb.id, 0);
  blocksCommit(el, true);
}

// In code, Enter breaks the line; Enter on an empty last line leaves the block, for a new paragraph.
function blocksCodeEnter(el, t, b) {
  const text = blocksRead(t, "code");
  if (text.endsWith("\n") && blocksCaret(t) === text.length) {
    if (blocksFull(el)) return;
    b.text = text.slice(0, -1);
    const nb = blocksNew(el, "paragraph", "", 0, b);
    el._blocks.splice(blocksFind(el, b.id) + 1, 0, nb);
    blocksSync(el);
    blocksFocus(el, nb.id);
    return blocksCommit(el, true);
  }
  document.execCommand("insertLineBreak");
}

/** The block takes the place of the one that has to go (children and focus included) and the document is sent. */
function blocksResync(el, b, at = 0) {
  blocksSync(el);
  blocksFocus(el, b.id, at);
  blocksCommit(el, true);
}

function blocksBackspace(el, b) {
  if (BLOCKS_ATOMS.includes(b.type)) return; // the picture goes away with Delete on its handle, not by accident
  if (b.type !== "paragraph") {
    if (b.indent) b.indent -= 1;
    else {
      blocksRetype(el, b, "paragraph");
      return blocksFocus(el, b.id, 0);
    }
    return blocksResync(el, b);
  }
  const prev = blocksNeighbor(el, b.id, -1);
  if (!prev) return;
  if (prev.type === "table" || BLOCKS_ATOMS.includes(prev.type)) return blocksFocus(el, prev.id);
  if (prev.type === "divider") el._blocks.splice(blocksFind(el, prev.id), 1);
  else {
    const at = blocksFocusable(el._doms.get(prev.id)).textContent.length;
    prev.text += b.text;
    if (!BLOCKS_RAW.includes(prev.type)) prev.text = blocksSafe(prev.text);
    el._blocks.splice(blocksFind(el, b.id), 1);
    return blocksResync(el, prev, at);
  }
  blocksResync(el, b);
}

/** Removes up to two spaces from the start of the cursor line, in code; `false` if there was nothing to remove. */
function blocksOutdent(t) {
  const at = blocksCaret(t);
  const text = blocksRead(t, "code");
  if (at === null) return false;
  const start = at ? text.lastIndexOf("\n", at - 1) + 1 : 0;
  const n = /^ {1,2}/.exec(text.slice(start))?.[0].length;
  if (!n) return false;
  const r = blocksRangeAt(t, start);
  const end = blocksRangeAt(t, start + n);
  r.setEnd(end.startContainer, end.startOffset);
  const sel = getSelection();
  sel.removeAllRanges();
  sel.addRange(r);
  document.execCommand("delete");
  return true;
}

/** Tab in the block: indents in lists and code, puts a block inside the toggle above (Shift+Tab takes it out); only
 * returns `true` (and the browser does not move focus) if something changed. */
function blocksTab(el, t, b, ev) {
  if (b.type === "code") {
    if (!ev.shiftKey) return document.execCommand("insertText", false, "  ");
    return blocksOutdent(t);
  }
  const indent = Math.max(0, Math.min(el._node.p.max_indent, b.indent + (ev.shiftKey ? -1 : 1)));
  if (BLOCK_LISTS.includes(b.type) && indent !== b.indent) b.indent = indent;
  else if (!(ev.shiftKey ? blocksUnnest(el, b) : blocksNest(el, b))) return false; // into the toggle above, or out of it
  blocksResync(el, b, blocksCaret(t));
  return true;
}

/** After Esc, Tab leaves the editor: focus on the next (or previous, with Shift) focusable element outside it. */
function blocksLeave(el, ev) {
  const pos = ev.shiftKey ? Node.DOCUMENT_POSITION_PRECEDING : Node.DOCUMENT_POSITION_FOLLOWING;
  const out = [...document.querySelectorAll(BLOCKS_FOCUSABLE)].filter(
    (x) => !el.contains(x) && !x.closest("[inert],[hidden]") && x.tabIndex >= 0 && el.compareDocumentPosition(x) & pos,
  );
  const target = ev.shiftKey ? out.at(-1) : out[0];
  if (target) target.focus();
  else document.activeElement.blur();
}

/** Ctrl+B, Ctrl+I, Ctrl+U (underline), Ctrl+E (code) and Ctrl+K (link): only in a text block, over the selection. */
function blocksFormat(el, t, b, ev) {
  const key = ev.key.toLowerCase();
  if (!(ev.ctrlKey || ev.metaKey) || ev.altKey || !["b", "i", "u", "e", "k"].includes(key)) return false;
  if (UI.appKey(ev)) return false; // an app shortcut on the same combination wins; the page handler runs it
  ev.preventDefault();
  if (key === "k") ev.stopPropagation(); // the link prompt only: not the command palette
  if (BLOCKS_RAW.includes(b.type)) return true;
  if (key === "k") blocksLinkOpen(el, t);
  else blocksApply(el, t, key);
  return true;
}

function blocksKeydown(el, t, ev) {
  const b = el._blocks[blocksFind(el, t.closest(".ui-block").dataset.id)];
  if (el._menu && blocksMenuKey(el, ev)) return;
  if (blocksFormat(el, t, b, ev)) return;
  if (ev.key === "F10" && ev.altKey && blocksBarFocus(el)) return ev.preventDefault();
  const link = ev.key === "Enter" && (ev.ctrlKey || ev.metaKey) && getSelection().anchorNode;
  if (link && blocksElement(link).closest("[data-page]")) {
    blocksOpenPage(el, blocksElement(link).closest("[data-page]"));
    return ev.preventDefault();
  }
  if (ev.key === "Escape" && blocksBarEscape(el)) return ev.stopPropagation(); // hides the bar first
  const sel = getSelection();
  const edge = sel.isCollapsed && !ev.shiftKey;
  const plain = !ev.ctrlKey && !ev.metaKey && !ev.altKey;
  const leaving = el._leave;
  if (ev.key !== "Tab" && ev.key !== "Shift") el._leave = false;
  if (ev.key === "Escape" && plain) return blocksSelPick(el, b.id); // then Esc, Esc and Tab leave the editor
  if ((ev.ctrlKey || ev.metaKey) && !ev.altKey && ev.key.toLowerCase() === "a" && blocksTextAll(t)) {
    ev.preventDefault();
    return blocksSelAll(el);
  }
  const arrow = { ArrowUp: -1, ArrowDown: 1 }[ev.key];
  if (arrow && ev.shiftKey && plain && blocksFocusEdge(t, arrow < 0) && blocksSelFromCaret(el, b, arrow))
    return ev.preventDefault();
  if (ev.key === "Tab" && plain && leaving) {
    ev.preventDefault();
    el._leave = false;
    return blocksLeave(el, ev);
  }
  let handled = true;
  if (ev.key === "Enter" && plain && !ev.isComposing) blocksEnter(el, t, b);
  else if (ev.key === "Backspace" && plain && edge && blocksCaret(t) === 0) blocksBackspace(el, b);
  else if (ev.key === "Tab" && plain) handled = blocksTab(el, t, b, ev);
  else if (ev.altKey && (ev.key === "ArrowUp" || ev.key === "ArrowDown"))
    blocksStep(el, b, ev.key === "ArrowUp" ? -1 : 1);
  else if ((ev.key === "ArrowUp" || ev.key === "ArrowDown") && plain && edge) handled = blocksArrow(el, t, b, ev.key);
  else handled = false;
  if (handled) ev.preventDefault();
}

// ---------------------------------------------------------------- arrows between blocks

/** Is the cursor on the first (`up`) or last visual line of the block? */
function blocksAtEdge(t, up) {
  const r = getSelection().getRangeAt(0).cloneRange();
  r.collapse(true);
  return Math.abs(blocksRect(r, t).top - blocksRect(blocksRangeAt(t, up ? 0 : null), t).top) < 2;
}

function blocksArrow(el, t, b, key) {
  const up = key === "ArrowUp";
  if (!blocksAtEdge(t, up)) return false;
  const next = blocksNeighbor(el, b.id, up ? -1 : 1);
  if (!next) return false;
  const r = getSelection().getRangeAt(0).cloneRange();
  r.collapse(true);
  blocksStepTo(el, next.id, up, blocksRect(r, t).left);
  return true;
}

// Focus on the neighboring block, on the entry line (the last going up, the first going down) and near column `x`.
function blocksStepTo(el, id, up, x) {
  const f = blocksFocusable(el._doms.get(id));
  f.focus();
  if (!f.classList.contains("ui-block-text")) return;
  const edge = blocksRect(blocksRangeAt(f, up ? null : 0), f);
  const at = document.caretRangeFromPoint?.(x, edge.top + edge.height / 2);
  const sel = getSelection();
  sel.removeAllRanges();
  sel.addRange(at && f.contains(at.startContainer) ? at : blocksRangeAt(f, up ? null : 0));
}

/** Keys on a block with no text of its own (divider, picture): arrows, Enter adds a paragraph, Delete removes it. */
function blocksAtomKey(el, root, ev) {
  const b = el._blocks[blocksFind(el, root.dataset.id)];
  if (ev.key === "ArrowUp" || ev.key === "ArrowDown") {
    const next = blocksNeighbor(el, b.id, ev.key === "ArrowUp" ? -1 : 1);
    if (next) blocksFocus(el, next.id, ev.key === "ArrowUp" ? null : 0);
  } else if (ev.key === "Enter") {
    if (blocksFull(el)) return ev.preventDefault();
    const nb = blocksNew(el, "paragraph", "", 0, b);
    el._blocks.splice(blocksFind(el, b.id) + 1, 0, nb);
    blocksResync(el, nb);
  } else if (ev.key === "Backspace" || ev.key === "Delete") blocksDelete(el, b.id);
  else return;
  ev.preventDefault();
}

UI.blocksEdit = { blocksInput, blocksPaste, blocksKeydown, blocksAtomKey };
