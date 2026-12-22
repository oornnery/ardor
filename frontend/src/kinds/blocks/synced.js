// BlockEditor, synced blocks: a `synced` block shows its source block (and what is inside it) in place. The copy is a
// small editor of its own (`sub`) over the SAME block objects as the source, so a letter typed there is a change of the
// source: it goes out through the main editor on the source id (`on_blocks`). The copy only edits text, tasks and
// toggles; adding, removing and moving blocks happens at the source. A source from another document (`sources`) is
// held here and its edits go to the `source` event. Python checks everything again (`components/blocks/wire.py`).

/** The source blocks of `ref` (the top block, then what is inside it), or `null` when the source is gone. A view block
 * holds one component, at the source: the copy leaves it out. */
function blocksSyncedBlocks(el, ref) {
  let blocks = el._sources.get(ref)?.blocks;
  if (blocksFind(el, ref) >= 0) {
    const ids = new Set([ref, ...blocksSubtree(el, ref)]);
    blocks = el._blocks.filter((b) => ids.has(b.id));
  }
  return blocks?.filter((b) => b.type !== "view") || null;
}

/** `{ id: [block, ...] }` from Python as `{ blocks, base }` by id; `base` is what Python holds. */
const blocksSyncedSources = (data) =>
  new Map(
    Object.entries(data || {}).map(([id, list]) => [
      id,
      { blocks: blocksFrom(list), base: blocksBaseOf(blocksFrom(list)) },
    ]),
  );

/** The element the copy draws in: it works like an editor that cannot change the structure (`readonly`), except in text. */
function blocksSyncedContext(el) {
  const sub = UI.h("div", "ui-blocks-list ui-blocks-sub");
  Object.assign(sub, {
    _main: el,
    _synced: true,
    _node: { ...el._node, p: Object.assign(Object.create(el._node.p), { readonly: true }) }, // p follows the main one
    _list: sub,
    _root: "",
    _live: el._live,
    _blocks: [],
    _doms: new Map(),
    _sel: new Set(),
    _painted: new Set(),
    _menu: null,
    _bmenu: null,
  });
  Object.defineProperty(sub, "_hl", { get: () => el._hl });
  return sub;
}

function blocksSyncedBuild(el, root, body) {
  const holder = UI.h("div", "ui-block-synced");
  holder.tabIndex = 0;
  holder.setAttribute("role", "group");
  holder.setAttribute("aria-label", UI.t("blocks.synced_label"));
  holder.addEventListener("keydown", (ev) => blocksPointKey(el, root, ev));
  const chip = UI.h("span", "ui-block-synced-chip", UI.t("blocks.synced_chip"));
  chip.setAttribute("aria-hidden", "true");
  const gone = UI.h("p", "ui-block-synced-gone", UI.t("blocks.source_removed"));
  root._sub = blocksSyncedContext(el);
  root._gone = gone;
  root._focus = holder;
  holder.append(chip, root._sub, gone);
  body.append(holder); // `blocksRefresh` draws it
}

/** Draws the source in the copy again (or "Source removed"); the source's own place gets the same text. */
function blocksSyncedDraw(el, root, b) {
  const blocks = blocksSyncedBlocks(el, b.ref);
  const sub = root._sub;
  const local = blocksFind(el, b.ref) >= 0;
  root._focus.classList.toggle("gone", !blocks);
  root._gone.hidden = !!blocks;
  sub.hidden = !blocks;
  sub._node.p.opens_files = local && el._node.p.opens_files; // Python opens only files of its own document
  sub._blocks = blocks || [];
  blocksSync(sub);
  for (const s of local ? sub._blocks : []) {
    const dom = el._doms.get(s.id);
    if (dom) blocksRefresh(el, dom, s);
  }
}

/** After an edit: every copy shows the new text (and the source's own place too). */
function blocksSyncedRefresh(el) {
  for (const b of el._blocks) {
    const dom = b.type === "synced" && el._doms.get(b.id);
    if (dom) blocksSyncedDraw(el, dom, b);
  }
}

/** A text block inside a copy: Enter, formatting shortcuts and Alt+arrows would change the structure or need the bar. */
function blocksSyncedKey(ev, t) {
  const mod = (ev.ctrlKey || ev.metaKey) && !UI.appKey(ev);
  if (ev.key === "Enter" && !ev.isComposing) {
    ev.preventDefault();
    if (t.classList.contains("ui-code")) document.execCommand("insertLineBreak");
  } else if ((ev.altKey && ev.key.startsWith("Arrow")) || (mod && ["b", "i", "e", "k"].includes(ev.key.toLowerCase())))
    ev.preventDefault();
}

/** The block menu action: a synced copy of `src` goes right after it (and what is inside it). */
function blocksSyncedMake(el, src) {
  if (blocksFull(el)) return;
  blocksCommit(el, true); // Python must hold the source before a block points at it
  const nb = blocksNew(el, "synced", "", 0, src);
  nb.ref = src.id;
  const last = Math.max(...[src.id, ...blocksSubtree(el, src.id)].map((id) => blocksFind(el, id)));
  el._blocks.splice(last + 1, 0, nb);
  blocksSync(el);
  blocksFocus(el, nb.id);
  blocksSay(el, UI.t("blocks.synced_added"));
  blocksCommit(el, true);
}

/** Tells Python about edits to the sources of other documents (`source` event), once per change. */
function blocksSyncedSend(el) {
  if (!el._node.on?.includes("source")) return;
  for (const [id, src] of el._sources) {
    const data = blocksDeltaOf(src.base, src.blocks);
    if (!data) continue;
    src.base = blocksBaseOf(structuredClone(src.blocks));
    const run = () => UI.emit(el._node.id, "source", { id, ...data });
    el._out = (el._out || Promise.resolve()).then(run).catch(() => {});
  }
}

/** Python sent the sources again: they replace the local ones and the copies draw them. */
function blocksSyncedUpdate(el, data) {
  el._sources = blocksSyncedSources(data);
  blocksSyncedRefresh(el);
}

// used by other files: Biome looks at one file at a time and would flag them as unused
UI.blocksSynced = {
  blocksSyncedSources,
  blocksSyncedBuild,
  blocksSyncedDraw,
  blocksSyncedRefresh,
  blocksSyncedKey,
  blocksSyncedMake,
  blocksSyncedSend,
  blocksSyncedUpdate,
};
