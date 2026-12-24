// BlockEditor, synced blocks: a `synced` block shows its source block (and what is inside it) in place. The copy is a
// small editor of its own (`sub`) over the SAME block objects as the source, so a letter typed there is a change of the
// source: it goes out through the main editor on the source id (`on_blocks`). The copy only edits text, tasks and
// toggles; adding, removing and moving blocks happens at the source, and blocks pasted in a copy go under it. A source from
// another document (`sources`) is held here and its edits go to the `source` event. Python checks everything again
// (`components/blocks/wire.py`).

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
    _edits: el._edits ?? !el._node.p.readonly, // its text; in a copy inside a copy, the outer one says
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
  for (const key of ["_hl", "_plain", "_sources"]) Object.defineProperty(sub, key, { get: () => el[key] });
  return sub;
}

/** The editor of the document, from a synced copy (or a copy inside it). */
const blocksSyncedMain = (el) => (el._main ? blocksSyncedMain(el._main) : el);

/** The editor of the document and its own block that holds `node`: from inside a synced copy, the synced block. */
function blocksSyncedOuter(el, node) {
  const main = blocksSyncedMain(el);
  let dom = node.closest(".ui-block");
  while (main._doms.get(dom.dataset.id) !== dom) dom = dom.parentNode.closest(".ui-block");
  return [main, main._blocks[blocksFind(main, dom.dataset.id)]];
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

/** Is there a synced block inside a block that a copy shows (the copy itself, or another)? Python takes no such document. */
function blocksSyncedNested(list) {
  const by = new Map(list.map((b) => [b.id, b]));
  const synced = list.filter((b) => b.type === "synced");
  const shown = new Set(synced.map((b) => b.ref));
  const inside = (b) => !!b?.parent && (shown.has(b.parent) || inside(by.get(b.parent)));
  return synced.some(inside);
}

/** May `list` go inside block `parent`? Says why when a synced block among them (or inside them) may not. */
function blocksSyncedMayGo(el, list, parent) {
  const bad = blocksSyncedNested(el._blocks.map((b) => (list.includes(b) ? { ...b, parent } : b)));
  if (bad) blocksSay(el, UI.t("blocks.synced_nested"));
  return !bad;
}

/** The block menu action: a synced copy of `src` goes right after it (and what is inside it). */
function blocksSyncedMake(el, src) {
  if (blocksFull(el)) return;
  const nb = blocksNew(el, "synced", "", 0, src);
  nb.ref = src.id;
  if (blocksSyncedNested([...el._blocks, nb])) return blocksSay(el, UI.t("blocks.synced_nested"));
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
    const change = { id, ...blocksGoing(el, data, id) };
    blocksQueue(el, () => UI.emitNow(el._node.id, "source", change));
  }
}

/** Python sent the sources again: they replace the local ones, except for the text it had not taken (sent or still to be
 * sent), and the copies draw them. */
function blocksSyncedUpdate(el, data) {
  const old = el._sources;
  el._sources = blocksSyncedSources(data);
  for (const [id, now] of el._sources) {
    const src = old.get(id);
    const typed = el._timer && src ? blocksDeltaOf(src.base, src.blocks) : null;
    const going = el._waiting.filter((w) => w.source === id).map((w) => w.data);
    now.base = blocksBaseOf(blocksOver([...now.base.by.values()], going));
    now.blocks = blocksOver(now.blocks, typed ? [...going, typed] : going);
  }
  blocksSyncedRefresh(el);
}

// used by other files: Biome looks at one file at a time and would flag them as unused
UI.blocksSynced = {
  blocksSyncedSources,
  blocksSyncedBuild,
  blocksSyncedMain,
  blocksSyncedOuter,
  blocksSyncedNested,
  blocksSyncedMayGo,
  blocksSyncedDraw,
  blocksSyncedRefresh,
  blocksSyncedKey,
  blocksSyncedMake,
  blocksSyncedSend,
  blocksSyncedUpdate,
};
