// BlockEditor: the block list and its constants, a new block, sending the document to Python.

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
  view: "blocks.type.view",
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
// blocks with no text of their own
const BLOCKS_TEXTLESS = ["divider", "table", "columns", "file", "pdf", "bookmark", "synced", "view"];
// blocks the cursor cannot type in
const BLOCKS_ATOMS = ["image", "file", "pdf", "audio", "video", "bookmark", "synced", "view"];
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
  blocksUndoRecord(el, !now);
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

UI.blocksModel = {
  BLOCKS_FOCUSABLE,
  BLOCK_LABELS,
  BLOCK_LISTS,
  BLOCKS_CONTAINERS,
  BLOCKS_SHORTCUTS,
  blocksFocusable,
  BLOCKS_OWN,
  BLOCKS_ATOMS,
  BLOCKS_TEXTLESS,
  BLOCKS_DEFAULT,
  blocksSig,
  blocksNew,
  blocksFull,
  blocksCommit,
};
