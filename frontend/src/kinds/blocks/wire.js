// BlockEditor, the change as it travels. Python holds a copy of the document (`el._base`, the last list it sent or
// echoed). The page sends the ids in order (`null` when the sequence did not change) and, for each block, all of it when
// it is new or only the fields that changed. Python merges and validates (`components/blocks/wire.py`); a typed letter is one small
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

/** `{ order, blocks }` for `list` against what Python holds (`base`), or `null` when there is nothing to tell. */
function blocksDeltaOf(base, list) {
  const { ids, by } = base;
  const blocks = [];
  for (const b of list) {
    const patch = blocksPatch(by.get(b.id), b);
    if (patch) blocks.push(patch);
  }
  const same = list.length === ids.length && list.every((b, i) => b.id === ids[i]);
  return blocks.length || !same ? { order: same ? null : list.map((b) => b.id), blocks } : null;
}

const BLOCKS_ECHO_FREE_MAX = 8; // same as `ECHO_FREE_MAX` in components/blocks/blocks.py

/** Python takes a change of this size without sending the document back (typing in blocks that exist). */
const blocksEchoFree = (data) => data.order === null && data.blocks.length <= BLOCKS_ECHO_FREE_MAX;

/** Sends the change to each handler the node has (`blocks` first: it must see the document as it was), in order.
 *  Returns whether Python will send the document back (the page then recognises the echo: `el._inflight`). */
function blocksEmit(el) {
  const data = blocksDeltaOf(el._base, el._blocks);
  const names = ["blocks", "change"].filter((name) => el._node.on?.includes(name));
  if (!data || !names.length) return false;
  const id = el._node.id;
  const run = async () => {
    for (const name of names) await UI.emit(id, name, data);
  };
  el._out = (el._out || Promise.resolve()).then(run).catch(() => {});
  return !(names.includes("change") && blocksEchoFree(data));
}

// used by other files: Biome looks at one file at a time and would flag them as unused
UI.blocksWire = { blocksBaseOf, blocksDeltaOf, blocksEmit };
