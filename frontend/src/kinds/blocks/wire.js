// BlockEditor, the change as it travels. Python holds a copy of the document (`el._base`, the last list it sent or
// echoed). The page sends the ids in order (`null` when the sequence did not change) and, for each block, all of it when
// it is new or only the fields that changed. `gone` names the blocks the page removed: one that is in neither list is new
// in the app. Python merges and validates (`components/blocks/wire.py`); a typed letter is one small
// event, not the whole document. An app with `on_blocks` gets the same event under that name.

const blocksSameField = (key, a, b) =>
  key === "rows" ? JSON.stringify(a.rows) === JSON.stringify(b.rows) : a[key] === b[key];

/** What Python holds, as the ids in order and the blocks by id. */
const blocksBaseOf = (list) => ({ ids: list.map((b) => b.id), by: new Map(list.map((b) => [b.id, b])) });

/** The patch that takes `old` to `b`: all of `b` when `old` is missing, `null` when nothing changed. */
function blocksPatch(old, b) {
  if (!old) return b;
  const patch = { id: b.id };
  for (const key of BLOCK_FIELDS) if (!blocksSameField(key, old, b)) patch[key] = b[key];
  return Object.keys(patch).length > 1 ? patch : null;
}

/** `{ order, blocks, gone }` for `list` against what Python holds (`base`), or `null` when there is nothing to tell. */
function blocksDeltaOf(base, list) {
  const { ids, by } = base;
  const blocks = [];
  for (const b of list) {
    const patch = blocksPatch(by.get(b.id), b);
    if (patch) blocks.push(patch);
  }
  const same = list.length === ids.length && list.every((b, i) => b.id === ids[i]);
  if (same) return blocks.length ? { order: null, blocks, gone: [] } : null;
  const order = list.map((b) => b.id);
  return { order, blocks, gone: blocksGone(ids, order) };
}

/** The ids of `ids` that are not in `order`. */
function blocksGone(ids, order) {
  const here = new Set(order);
  return ids.filter((id) => !here.has(id));
}

const BLOCKS_ECHO_FREE_MAX = 8; // same as `ECHO_FREE_MAX` in components/blocks/blocks.py

/** Python takes a change of this size without sending the document back (typing in blocks that exist). */
const blocksEchoFree = (data) => data.order === null && data.blocks.length <= BLOCKS_ECHO_FREE_MAX;

/** The change to tell. The fields in `el._ahead` (id -> their names) went to Python and `el._base` is behind on them: they
 *  go again, or a text typed back to what the base has would look like no change. The same goes for the order. */
function blocksDeltaNow(el) {
  const data = blocksDeltaOf(el._base, el._blocks) || { order: null, blocks: [], gone: [] };
  const orders = el._waiting.map((w) => w.data.order).filter(Boolean);
  if (orders.length) {
    const ids = el._blocks.map((b) => b.id);
    if (data.order || JSON.stringify(ids) !== JSON.stringify(orders.at(-1)))
      Object.assign(data, { order: ids, gone: blocksGone([...new Set([el._base.ids, ...orders].flat())], ids) });
    // a block removed and put back by an undo before Python took the removal goes whole
    const back = new Set(el._waiting.flatMap((w) => w.data.gone));
    const rest = data.blocks.filter((p) => !back.has(p.id));
    data.blocks = [...rest, ...el._blocks.filter((b) => back.has(b.id))];
  }
  const patches = new Map(data.blocks.map((p) => [p.id, p]));
  for (const b of el._ahead.size ? el._blocks : []) {
    if (!el._ahead.has(b.id)) continue;
    const patch = patches.get(b.id) || { id: b.id };
    if (!patches.has(b.id)) data.blocks.push(patch);
    for (const key of el._ahead.get(b.id)) patch[key] = b[key];
  }
  return data.order || data.blocks.length ? data : null;
}

/** Marks the fields of a change as told. */
function blocksAhead(el, data) {
  for (const { id, ...patch } of data.blocks) el._ahead.set(id, Object.keys(patch));
}

/** The change `data` as it goes out, a copy under a name of its own: it leaves later, and the blocks go on changing. It
 *  waits in `el._waiting` until Python says it took it (`blocksTook`); `source` is the id when it is of a source. */
function blocksGoing(el, data, source) {
  const n = Math.random().toString(36).slice(2);
  const copy = structuredClone(data);
  el._waiting.push({ n, data: copy, source });
  if (el._waiting.length > BLOCKS_INFLIGHT_MAX) el._waiting.shift();
  return { n, ...copy };
}

/** Sends the change to each handler the node has (`blocks` first: it must see the document as it was), in order.
 *  Returns whether Python will send the document back (the page then recognises the echo: `el._inflight`). */
function blocksEmit(el) {
  const data = blocksDeltaNow(el);
  const names = ["blocks", "change"].filter((name) => el._node.on?.includes(name));
  if (!data || !names.length) return false;
  const change = blocksGoing(el, data);
  const quiet = names.includes("change") && blocksEchoFree(data);
  blocksAhead(el, data);
  const id = el._node.id;
  const run = async () => {
    for (const name of names) await UI.emitNow(id, name, change);
  };
  blocksQueue(el, run);
  return !quiet;
}

/** Runs `send` after what the editor sent before it. `el._out` is there only while something is on its way. */
function blocksQueue(el, send) {
  const out = (el._out || Promise.resolve())
    .then(send)
    .catch(() => {})
    .then(() => {
      if (el._out === out) el._out = null;
    });
  el._out = out;
}

/** Sends the text that waits for a pause in the typing (`UI.held`). */
function blocksFlush(el) {
  if (el._timer) blocksCommit(el, true);
  return el._out;
}

// used by other files: Biome looks at one file at a time and would flag them as unused
UI.blocksWire = { blocksBaseOf, blocksDeltaOf, blocksAhead, blocksGoing, blocksEmit, blocksQueue, blocksFlush };
