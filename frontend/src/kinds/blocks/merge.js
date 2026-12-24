// BlockEditor, a document from the app while the user writes. It replaces the one on the page, except for what Python had
// not seen when it made it: the changes on their way (`el._waiting`; the `took` prop, which comes before `blocks`, names
// the last one Python took) and the text that waits for a pause in the typing. These go over the new document. A change
// Python took is never put back: the app may have refused it or written something else.

/** Python took the change `n`, and with it every one before. */
function blocksTook(el, n) {
  el._waiting.splice(0, el._waiting.findIndex((w) => w.n === n) + 1);
}

/** What the user typed since the page last sent the document, or got it; `null` when nothing. */
function blocksTyped(el) {
  if (!el._timer) return null;
  const named = (values) => Object.fromEntries(BLOCK_FIELDS.map((key, i) => [key, values[i]]));
  const last = el._sent ? blocksBaseOf(blocksFrom(JSON.parse(el._sent).map(named))) : el._base;
  return blocksDeltaOf(last, el._blocks);
}

/** Empties the fields the type of `b` does not have: the app may have changed it, and Python refuses such a block. */
function blocksFit(b) {
  if (BLOCKS_TEXTLESS.includes(b.type)) b.text = "";
  else if (b.type !== "code") b.text = b.text.replaceAll("\n", " ");
  if (!BLOCK_LISTS.includes(b.type)) b.indent = 0;
  for (const [field, owner] of Object.entries(BLOCKS_OWN))
    if (!owner.includes(b.type)) b[field] = structuredClone(BLOCKS_DEFAULT[field]);
}

/** The blocks `by` in the order of a change, less what the app removed. What the app added in `list` stays above the same
 *  block. */
function blocksLateOrder(list, by, { order, gone }) {
  const ids = order.filter((id) => by.has(id));
  const here = new Set(ids);
  const out = new Set(gone);
  const above = new Map(); // id -> the added ones right above it ("" is the end)
  let under = "";
  for (const { id } of [...list].reverse()) {
    if (here.has(id)) under = id;
    else if (!out.has(id)) above.set(under, [id, ...(above.get(under) || [])]);
  }
  return [...ids, ""].flatMap((id) => [...(above.get(id) || []), ...(id ? [id] : [])]).map((id) => by.get(id));
}

/** `list` with one change over it. A patch of a block the app removed has only some of the fields, and stays out. Same
 *  rules as `_late` in components/blocks/wire.py, so both sides reach the same document. */
function blocksOverOne(list, change) {
  const by = new Map(list.map((b) => [b.id, b]));
  for (const patch of structuredClone(change.blocks)) {
    const b = by.get(patch.id);
    if (b) {
      Object.assign(b, patch);
      blocksFit(b);
    } else if (change.order && Object.keys(patch).length === BLOCK_FIELDS.length)
      by.set(patch.id, blocksFrom([patch])[0]);
  }
  return change.order ? blocksLateOrder(list, by, change) : [...by.values()];
}

/** `list` with `changes` over it, in order. A block whose toggle or column is gone goes to the top level. */
function blocksOver(list, changes) {
  const out = changes.reduce(blocksOverOne, list);
  const by = new Map(out.map((b) => [b.id, b]));
  for (const b of out) {
    const box = by.get(b.parent);
    if (!BLOCKS_CONTAINERS.includes(box?.type)) b.parent = "";
    b.col = b.parent ? Math.min(b.col, box.type === "columns" ? box.cols - 1 : 0) : 0;
  }
  return out;
}

/** The `blocks` prop: what Python holds now. */
function blocksAdopt(el, value) {
  const typed = blocksTyped(el);
  const incoming = blocksFrom(value);
  el._base = blocksBaseOf(incoming); // the next change is told against it
  const key = blocksKey(incoming);
  const at = el._inflight.indexOf(key);
  if (at < 0 || key === el._sent) el._ahead.clear(); // the base is up to date (an older echo leaves later typing out)
  if (at >= 0) {
    el._inflight.splice(0, at + 1); // the echo of what the page sent: nothing to repaint
    return;
  }
  const going = el._waiting.filter((w) => !w.source).map((w) => w.data);
  for (const data of going) blocksAhead(el, data);
  const next = blocksOver(blocksFrom(value), typed ? [...going, typed] : going);
  if (blocksKey(next) !== blocksKey(el._blocks)) {
    el._inflight = [];
    el._sent = typed ? null : blocksKey(next);
    blocksUndoOver(el, incoming, next);
    blocksSync(el);
  }
  if (typed) blocksCommit(el, true);
}

// used by other files: Biome looks at one file at a time and would flag them as unused
UI.blocksMerge = { blocksTook, blocksLateOrder, blocksOver, blocksAdopt };
