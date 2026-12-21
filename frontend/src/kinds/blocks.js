// BlockEditor: block text editor. Each block is a `contenteditable`; the text goes to Python and back as
// line markdown (bold, italic, strike, code, link, colour, page link, mention), never HTML. Other files: the marks and
// cursor (blocks-inline.js), the lists at the caret (blocks-menu.js), the format bar (blocks-bar.js), toggle and
// columns (blocks-tree.js), table (blocks-table.js) and image (blocks-media.js).

const BLOCKS_DEBOUNCE_MS = 300; // ms of typing pause before sending the blocks to Python
const BLOCKS_INFLIGHT_MAX = 20; // sends without an echo kept (Python refusing does not make the list grow forever)
const BLOCKS_FOCUSABLE = 'a[href],button,input,select,textarea,[tabindex],[contenteditable="true"]';
const BLOCK_LABELS = UI.tmap({
  paragraph: "blocks.type.paragraph",
  h1: "blocks.type.h1",
  h2: "blocks.type.h2",
  h3: "blocks.type.h3",
  bullet: "blocks.type.bullet",
  number: "blocks.type.number",
  todo: "blocks.type.todo",
  quote: "blocks.type.quote",
  code: "blocks.type.code",
  callout: "blocks.type.callout",
  divider: "blocks.type.divider",
  toggle: "blocks.type.toggle",
  table: "blocks.type.table",
  image: "blocks.type.image",
  columns: "blocks.type.columns",
  file: "blocks.type.file",
  audio: "blocks.type.audio",
  video: "blocks.type.video",
  pdf: "blocks.type.pdf",
  bookmark: "blocks.type.bookmark",
  equation: "blocks.type.equation",
  synced: "blocks.type.synced",
});
const BLOCK_LISTS = ["bullet", "number", "todo"];
const BLOCKS_CONTAINERS = ["toggle", "columns"];
// markdown shortcuts: what is in the block (and only that) becomes the type
const BLOCKS_SHORTCUTS = {
  "# ": "h1",
  "## ": "h2",
  "### ": "h3",
  "- ": "bullet",
  "* ": "bullet",
  "1. ": "number",
  "[] ": "todo",
  "[ ] ": "todo",
  "> ": "quote",
  ">> ": "toggle",
  "```": "code",
  "---": "divider",
};
// ---------------------------------------------------------------- local state

const blocksFind = (el, id) => el._blocks.findIndex((b) => b.id === id);
const blocksFocusable = (dom) => dom?._focus; // what takes the cursor: the text, the divider, a cell, the picture
const BLOCK_FIELDS = [
  "id",
  "type",
  "text",
  "checked",
  "language",
  "indent",
  "open",
  "parent",
  "col",
  "cols",
  "rows",
  "header",
  "src",
  "width",
  "name",
  "size",
  "description",
  "image",
  "ref",
];
const blocksKey = (list) => JSON.stringify(list.map((b) => BLOCK_FIELDS.map((k) => b[k])));
// the fields of a block that only some types use, with their defaults and the type that owns them
const BLOCKS_OWN = {
  checked: ["todo"],
  language: ["code"],
  open: ["toggle"],
  cols: ["columns"],
  rows: ["table"],
  header: ["table"],
  src: ["image", "file", "audio", "video", "pdf", "bookmark"],
  width: ["image"],
  name: ["file", "pdf", "bookmark"],
  size: ["file", "pdf"],
  description: ["bookmark"],
  image: ["bookmark"],
  ref: ["synced"],
};
const BLOCKS_ATOMS = ["image", "file", "pdf", "audio", "video", "bookmark", "synced"]; // blocks the cursor cannot type in
const BLOCKS_DEFAULT = {
  checked: false,
  language: "",
  open: false,
  cols: 2,
  rows: [],
  header: false,
  src: "",
  width: 100,
  name: "",
  size: 0,
  description: "",
  image: "",
  ref: "",
};
const blocksFrom = (list) =>
  list.map((b) => ({
    id: b.id,
    type: b.type,
    text: b.text || "",
    checked: !!b.checked,
    language: b.language || "",
    indent: b.indent || 0,
    open: !!b.open,
    parent: b.parent || "",
    col: b.col || 0,
    cols: b.cols || 2,
    rows: (b.rows || []).map((r) => [...r]),
    header: !!b.header,
    src: b.src || "",
    width: b.width || 100,
    name: b.name || "",
    size: b.size || 0,
    description: b.description || "",
    image: b.image || "",
    ref: b.ref || "",
  }));
const blocksSig = (b) => `${b.type}|${b.indent}|${b.cols}`;

function blocksNewId(el) {
  let id;
  do id = `b${Math.random().toString(36).slice(2, 9)}`;
  while (blocksFind(el, id) >= 0);
  return id;
}

/** A new block; `at` (a block or `{ parent, col }`) says which toggle or column it belongs to. */
function blocksNew(el, type = "paragraph", text = "", indent = 0, at = null) {
  return blocksFrom([{ id: blocksNewId(el), type, text, indent, parent: at?.parent, col: at?.col }])[0];
}

function blocksSay(el, text) {
  el._live.textContent = "";
  requestAnimationFrame(() => {
    el._live.textContent = text;
  });
}

/** Reached `max_blocks`? Warns through the aria-live region (whoever inserts a block checks before touching anything). */
function blocksFull(el, more = 1) {
  const full = el._blocks.length + more > el._node.p.max_blocks;
  if (full) blocksSay(el, UI.t("blocks.block_limit", { max: el._node.p.max_blocks }));
  return full;
}

/** Sends the whole list to Python; `now` skips the pause (structure change, leaving focus). */
function blocksCommit(el, now = false) {
  if (el._main) return blocksCommit(el._main, now); // an edit in a synced copy goes out through the main editor
  blocksSyncedRefresh(el);
  clearTimeout(el._timer);
  const send = () => {
    el._timer = 0;
    blocksSyncedSend(el);
    const key = blocksKey(el._blocks);
    if (key === el._sent) return; // the same content that already went (and was maybe refused): do not send again
    el._sent = key;
    if (!blocksEmit(el)) return; // Python keeps the document it holds and sends nothing back
    if (el._inflight.at(-1) !== key) el._inflight.push(key);
    if (el._inflight.length > BLOCKS_INFLIGHT_MAX) el._inflight.shift();
  };
  if (now) send();
  else el._timer = setTimeout(send, BLOCKS_DEBOUNCE_MS);
}

// ---------------------------------------------------------------- drawing

function blocksMarker(el, b) {
  if (b.type === "bullet") return UI.h("span", "ui-block-marker", "•");
  if (b.type === "number") return UI.h("span", "ui-block-marker");
  if (b.type === "callout") return UI.glyph("span", "ui-block-marker", "info", 16);
  if (b.type !== "todo") return null;
  const box = UI.h("button", "ui-block-check");
  box.type = "button";
  box.setAttribute("role", "checkbox");
  box.setAttribute("aria-label", UI.t("blocks.done"));
  box.append(UI.icon(UI.ICONS.check, 12));
  box.disabled = !!el._node.p.readonly && !el._synced;
  box.addEventListener("click", () => {
    const cur = el._blocks[blocksFind(el, box.closest(".ui-block").dataset.id)];
    cur.checked = !cur.checked;
    blocksRefresh(el, box.closest(".ui-block"), cur);
    blocksCommit(el, true);
  });
  return box;
}

function blocksTextEl(el, b) {
  const p = el._node.p;
  const t = UI.h("div", `ui-block-text${b.type === "code" ? " ui-code" : ""}`);
  const ro = p.readonly && !el._synced; // a synced copy is `readonly` for the structure, not for the text
  t.contentEditable = ro ? "false" : BLOCKS_RAW.includes(b.type) ? "plaintext-only" : "true";
  t.setAttribute("role", "textbox");
  t.setAttribute("aria-label", BLOCK_LABELS[b.type]);
  if (b.type === "code") t.setAttribute("aria-multiline", "true");
  if (ro) t.setAttribute("aria-readonly", "true");
  t.spellcheck = b.type !== "code";
  t.dataset.ph = b.type === "paragraph" ? p.placeholder : BLOCK_LABELS[b.type];
  blocksFill(t, b);
  t.addEventListener("input", () => blocksInput(el, t));
  t.addEventListener("keydown", (ev) => (el._synced ? blocksSyncedKey(ev, t) : blocksKeydown(el, t, ev)));
  t.addEventListener("keyup", (ev) => el._synced || blocksMenuKeyup(el, t, ev));
  t.addEventListener("paste", (ev) => blocksPaste(el, t, ev));
  t.addEventListener("blur", () => {
    const cur = el._blocks[blocksFind(el, b.id)];
    if (cur && t.isConnected) blocksHighlight(el, t.closest(".ui-block"), cur);
  });
  return t;
}

function blocksHandles(el, root) {
  const add = UI.h("button", "ui-block-add");
  add.type = "button";
  add.setAttribute("aria-label", UI.t("blocks.insert_below"));
  add.append(UI.icon(el._node.p.plus_icon, 16));
  add.addEventListener("click", () => {
    if (blocksFull(el)) return;
    const i = blocksFind(el, root.dataset.id);
    const nb = blocksNew(el, "paragraph", "/", 0, el._blocks[i]);
    el._blocks.splice(i + 1, 0, nb);
    blocksSync(el);
    blocksFocus(el, nb.id);
    blocksMenuCheck(el, blocksFocusable(el._doms.get(nb.id)), nb);
  });
  const grip = UI.h("button", "ui-block-grip");
  grip.type = "button";
  grip.setAttribute("aria-label", UI.t("blocks.block_help"));
  grip.append(UI.icon(el._node.p.grip_icon, 16));
  grip.addEventListener("pointerdown", (ev) => blocksDrag(el, root, ev));
  grip.addEventListener("click", (ev) => ev.detail === 0 && blocksGripClick(el, root, ev)); // Enter or Space on it
  grip.addEventListener("keydown", (ev) => {
    const b = el._blocks[blocksFind(el, root.dataset.id)];
    if (ev.key === "Delete" || ev.key === "Backspace") {
      ev.preventDefault();
      return blocksDelete(el, b.id);
    }
    const dir = { ArrowUp: -1, ArrowDown: 1 }[ev.key];
    if (!dir) return;
    ev.preventDefault();
    blocksStep(el, b, dir);
    el._doms.get(b.id)._grip.focus();
  });
  root._grip = grip;
  return [add, grip];
}

function blocksBuild(el, b) {
  const ro = !!el._node.p.readonly;
  const root = UI.h("div", `ui-block t-${b.type}`);
  root.dataset.id = b.id;
  root.dataset.type = b.type;
  root.style.setProperty("--indent", b.indent);
  root.setAttribute("role", "group");
  root.setAttribute("aria-label", BLOCK_LABELS[b.type]);
  root._sig = blocksSig(b);
  if (!ro) root.append(...blocksHandles(el, root));
  const body = UI.h("div", "ui-block-body");
  const mark = blocksMarker(el, b);
  if (mark) body.append(mark);
  if (b.type === "columns") blocksColumnsBuild(el, root, b);
  else root.append(body);
  if (b.type === "divider") {
    const hr = UI.h("div", "ui-block-divider");
    hr.tabIndex = 0;
    hr.setAttribute("role", "separator");
    hr.addEventListener("keydown", (ev) => blocksAtomKey(el, root, ev));
    body.append(hr);
    root._focus = hr;
  } else if (b.type === "table") blocksTableBuild(el, root, b, body);
  else if (b.type === "image") blocksImageBuild(el, root, b, body);
  else if (b.type === "synced") blocksSyncedBuild(el, root, body);
  else if (BLOCKS_POINTING.includes(b.type)) blocksPointBuild(el, root, b, body);
  else if (b.type === "equation") blocksEquationBuild(el, root, b, body);
  else if (b.type !== "columns") {
    root._text = root._focus = blocksTextEl(el, b);
    body.append(root._text);
    if (b.type === "code") body.append(blocksLangInput(el, root, b));
    if (b.type === "toggle") blocksToggleBuild(el, root, b, body);
  }
  blocksRefresh(el, root, b);
  return root;
}

function blocksLangInput(el, root, b) {
  const input = UI.h("input", "ui-block-lang");
  input.placeholder = UI.t("blocks.code_language");
  input.maxLength = 32;
  input.setAttribute("aria-label", UI.t("blocks.code_language"));
  input.readOnly = !!el._node.p.readonly;
  input.value = b.language;
  input.addEventListener("input", () => {
    el._blocks[blocksFind(el, root.dataset.id)].language = input.value.replace(/[^\w+#.-]/g, "");
    blocksCommit(el);
  });
  return input;
}

/** Applies to the DOM of an existing block what changed in the data: task mark, text, toggle, table, image, highlight. */
function blocksRefresh(el, dom, b) {
  if (b.type === "synced") return blocksSyncedDraw(el, dom, b);
  const t = dom._text;
  dom.classList.toggle("checked", b.checked);
  dom.querySelector(".ui-block-check")?.setAttribute("aria-checked", String(b.checked));
  const lang = dom.querySelector(".ui-block-lang");
  if (lang && lang.value !== b.language) lang.value = b.language;
  if (t && blocksRead(t, b.type) !== b.text) blocksFill(t, b);
  blocksContainerRefresh(dom, b);
  if (b.type === "table") blocksTableRefresh(el, dom, b);
  if (b.type === "image") blocksImageRefresh(el, dom, b);
  if (BLOCKS_POINTING.includes(b.type)) blocksPointRefresh(el, dom, b);
  if (b.type === "equation") blocksEquationDraw(dom, b);
  blocksHighlight(el, dom, b);
}

// The highlight comes from Python (`hl`: id -> [text, html]); it only applies if the text is still the same and the block is not focused.
function blocksHighlight(el, dom, b) {
  const t = dom._text;
  const hl = el._hl[b.id];
  if (b.type !== "code" || !hl || hl[0] !== b.text || t === document.activeElement || t.dataset.hl === hl[1]) return;
  t.innerHTML = hl[1]; // html from `highlight` (already escaped by Python)
  t.dataset.hl = hl[1];
}

function blocksNumbers(el) {
  const counts = [];
  for (const b of blocksOrder(el)) {
    if (b.type !== "number") {
      counts.length = 0;
      continue;
    }
    counts.length = b.indent + 1;
    counts[b.indent] = (counts[b.indent] || 0) + 1;
    const mark = el._doms.get(b.id).querySelector(".ui-block-marker");
    mark.textContent = `${counts[b.indent]}.`;
  }
}

/** Syncs the DOM with `_blocks`: creates, swaps, moves and removes blocks; focus returns to the same block and position. */
function blocksSync(el) {
  if (!el._blocks.length && !el._node.p.readonly) el._blocks.push(blocksNew(el));
  const active = document.activeElement;
  const own = el.contains(active) ? active.closest(".ui-block") : null;
  const at = own?.contains(active) && active.classList.contains("ui-block-text") ? blocksCaret(active) : null;
  const keep = new Map();
  blocksRootCheck(el);
  for (const b of blocksShown(el)) {
    let dom = el._doms.get(b.id);
    if (!dom || dom._sig !== blocksSig(b)) dom = blocksBuild(el, b);
    else blocksRefresh(el, dom, b);
    keep.set(b.id, dom);
  }
  for (const [id, dom] of el._doms) if (keep.get(id) !== dom) blocksPdfDispose(dom); // a viewer goes with its block
  el._doms = keep;
  blocksPlaceAll(el, keep);
  blocksNumbers(el);
  blocksSelPaint(el);
  if (own && !el.contains(document.activeElement) && keep.has(own.dataset.id)) blocksFocus(el, own.dataset.id, at);
}

/** Focus on block `id`; in a text block, the cursor goes to `offset` (`null` = end). */
function blocksFocus(el, id, offset = null) {
  const f = blocksFocusable(el._doms.get(id));
  if (!f) {
    const kid = el._blocks.find((b) => b.parent === id); // columns hold no text: the cursor goes to the first block inside
    if (kid) blocksFocus(el, kid.id, offset);
    return;
  }
  f.focus();
  if (f.classList.contains("ui-block-text")) blocksPlace(f, offset);
}

function blocksRetype(el, b, type, text = b.text) {
  const more =
    {
      divider: [["paragraph", 0]],
      columns: [
        ["paragraph", 0],
        ["paragraph", 1],
      ],
    }[type] || []; // blocks that come with it
  if (more.length && blocksFull(el, more.length)) return;
  if (BLOCKS_CONTAINERS.includes(b.type) && type !== b.type) blocksPromote(el, b);
  b.type = type;
  b.text = ["divider", "table", "columns", "file", "pdf", "bookmark"].includes(type) ? "" : text;
  if (!BLOCK_LISTS.includes(type)) b.indent = 0;
  for (const [field, owner] of Object.entries(BLOCKS_OWN))
    if (!owner.includes(type)) b[field] = structuredClone(BLOCKS_DEFAULT[field]);
  if (type === "table") Object.assign(b, { rows: Array.from({ length: 3 }, () => ["", "", ""]), header: true });
  if (type === "toggle") b.open = true;
  const added = more.map(([kind, col]) => {
    const nb = blocksNew(el, kind, "", 0, type === "columns" ? { parent: b.id, col } : b);
    el._blocks.splice(blocksFind(el, b.id) + 1, 0, nb);
    return nb;
  });
  blocksSync(el);
  const first = added[0] || b;
  blocksFocus(el, first.id, first === b && (type === "code" || !text) ? 0 : null);
  blocksSay(el, BLOCK_LABELS[type]);
  blocksCommit(el, true);
}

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
  if (!el._synced && blocksClipPaste(el, t, ev)) return;
  ev.preventDefault();
  const code = t.classList.contains("ui-code");
  const raw = ev.clipboardData.getData("text/plain");
  const text = code ? raw : raw.replace(/\s*\n\s*/g, " ");
  const room =
    el._node.p.max_text - blocksRead(t, code ? "code" : "paragraph").length + getSelection().toString().length;
  if (text.length > room) blocksSay(el, UI.t("blocks.paste_cut", { max: el._node.p.max_text }));
  document.execCommand("insertText", false, text.slice(0, Math.max(room, 0)));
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
  ev.preventDefault();
  if (key === "k") ev.stopPropagation(); // the link prompt only: not the app's Ctrl+K or the command palette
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
  blocksGoto(el, next.id, up, blocksRect(r, t).left);
  return true;
}

// Focus on the neighboring block, on the entry line (the last going up, the first going down) and near column `x`.
function blocksGoto(el, id, up, x) {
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

// ---------------------------------------------------------------- the component

UI.kind("block_editor", {
  leaf: true,
  create(node) {
    const el = UI.h("div", "ui-blocks");
    const list = UI.h("div", "ui-blocks-list");
    list.setAttribute("role", "group");
    list.setAttribute("aria-label", UI.t("blocks.document_help"));
    const crumbs = UI.h("nav", "ui-blocks-crumbs");
    crumbs.setAttribute("aria-label", UI.t("blocks.focused"));
    crumbs.hidden = true;
    const tail = UI.h("div", "ui-blocks-tail");
    const live = UI.h("div", "ui-blocks-live");
    live.setAttribute("aria-live", "polite");
    el.append(crumbs, list, tail, live);
    Object.assign(el, {
      _list: list,
      _crumbs: crumbs,
      _root: node.p.root || "",
      _live: live,
      _doms: new Map(),
      _hl: node.p.hl,
      _inflight: [],
      _sent: null,
      _leave: false,
      _timer: 0,
      _menu: null,
      _bmenu: null,
      _sel: new Set(),
      _painted: new Set(),
      _anchor: "",
      _head: "",
      _query: { timer: 0, sent: { page: "", mention: "" } },
      _sources: blocksSyncedSources(node.p.sources),
    });
    el._node = node; // the first draw already needs the node (the core restores it later)
    el._blocks = blocksFrom(node.p.blocks);
    el._base = blocksBaseOf(blocksFrom(node.p.blocks)); // a copy of its own: the blocks change in place
    blocksSync(el);
    blocksCrumbs(el);
    tail.addEventListener("click", () => blocksTailClick(el));
    el.addEventListener("focusout", (ev) => blocksFocusOut(el, ev));
    blocksBarInit(el);
    blocksPreviewWire(el);
    if (!node.p.readonly) blocksSelWire(el);
    el.addEventListener("click", (ev) => blocksOpenPage(el, ev.target.closest?.("[data-page]")));
    el.addEventListener("keydown", (ev) => {
      if (ev.key === "Enter" && ev.target.matches?.("a[data-page]")) blocksOpenPage(el, ev.target);
    });
    if (!node.p.readonly) blocksMediaWire(el);
    return el;
  },
  receive(el, name, data) {
    if (name === "link") UI.blocksMenu.blocksLinkMade(el, data);
  },
  removed(el) {
    document.removeEventListener("selectionchange", el._onSel);
    if (el._timer) blocksCommit(el, true); // the last change is not lost when the node leaves
  },
  update(el, prop, value) {
    if (prop === "pages" || prop === "mentions") {
      const open = el._menu; // the app answered a query: the list that is open shows the new items
      if (open) blocksMenuCheck(el, open.t, el._blocks[blocksFind(el, open.id)]);
      return true;
    }
    if (prop === "previews") return true; // read when a link opens its card
    if (prop === "media") {
      blocksPointMedia(el);
      return true;
    }
    if (prop === "sources") {
      blocksSyncedUpdate(el, value);
      return true;
    }
    if (prop === "root") {
      blocksSetRoot(el, value || "", false);
      return true;
    }
    if (prop === "hl") {
      el._hl = value;
      for (const b of el._blocks) blocksHighlight(el, el._doms.get(b.id), b);
      return true;
    }
    if (prop !== "blocks") return false;
    const incoming = blocksFrom(value);
    el._base = blocksBaseOf(incoming); // what Python holds now: the next change is told against it
    const key = blocksKey(incoming);
    const at = el._inflight.indexOf(key);
    if (at >= 0)
      el._inflight.splice(0, at + 1); // the echo of what the page sent: nothing to repaint
    else if (key !== blocksKey(el._blocks)) {
      el._inflight = [];
      el._sent = null;
      el._blocks = blocksFrom(value);
      blocksSync(el);
    }
    return true;
  },
});

/** A page link was clicked (or Enter, or Ctrl+Enter in the text): Python opens it if the document links to it. */
function blocksOpenPage(el, link) {
  if (link && el._node.p.opens_pages) UI.emit(el._node.id, "open_page", link.dataset.page);
}

function blocksTailClick(el) {
  if (el._node.p.readonly) return;
  if (el._root) return blocksAddKid(el, el._root, 0); // in a focused block the new one goes inside it
  const last = el._blocks.filter((b) => !b.parent).at(-1);
  if (last?.type !== "paragraph" || last.text) {
    if (blocksFull(el)) return;
    el._blocks.push(blocksNew(el));
    blocksSync(el);
    blocksCommit(el, true);
  }
  blocksFocus(el, el._blocks.filter((b) => !b.parent).at(-1).id);
}

function blocksFocusOut(el, ev) {
  if (!el.contains(ev.relatedTarget)) {
    blocksMenuClose(el);
    el._leave = false;
    if (el._timer) blocksCommit(el, true);
  }
}
