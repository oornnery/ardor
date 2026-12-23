// BlockEditor, the tree: a toggle or columns block holds other blocks (`parent`, and `col` under columns) while the
// list stays flat. Here: reading order, the boxes that hold children, nesting, removing, moving and dragging.

const BLOCKS_DRAG_START = 4; // px of drag before the block leaves its place
const BLOCKS_COLUMN_COUNTS = [2, 3, 4];

const blocksKids = (el, id) => el._blocks.filter((b) => b.parent === id);
const blocksSiblings = (el, b) => el._blocks.filter((x) => x.parent === b.parent && x.col === b.col);

function blocksSubtree(el, id) {
  const out = [];
  for (const k of blocksKids(el, id)) out.push(k.id, ...blocksSubtree(el, k.id));
  return out;
}

const blocksDepth = (el, b) => (b.parent ? 1 + blocksDepth(el, el._blocks[blocksFind(el, b.parent)]) : 0);
const blocksHeight = (el, b) => Math.max(0, ...blocksKids(el, b.id).map((k) => 1 + blocksHeight(el, k)));

/** The blocks a person can put the cursor in, top to bottom: columns hold no text and a closed toggle hides its children. */
function blocksOrder(el) {
  const out = [];
  const walk = (parent) => {
    const kids = blocksKids(el, parent).sort((a, b) => a.col - b.col); // stable: list order stays inside a column
    for (const b of kids) {
      if (b.type !== "columns") out.push(b);
      if (b.type === "columns" || b.open) walk(b.id);
    }
  };
  if (el._root) {
    const root = el._blocks[blocksFind(el, el._root)];
    if (root.type !== "columns") out.push(root);
    if (root.type === "columns" || root.open) walk(root.id);
  } else walk("");
  return out;
}

function blocksNeighbor(el, id, dir) {
  const order = blocksOrder(el);
  return order[order.findIndex((b) => b.id === id) + dir];
}

// ---------------------------------------------------------------- boxes that hold children

/** The box for the children of block `parent` (one per column); it ends with a button that adds a block. */
function blocksKidsBox(el, parent, col) {
  const box = UI.h("div", "ui-block-kids");
  box.setAttribute("role", "group");
  if (!el._node.p.readonly) {
    const add = UI.h("button", "ui-block-kidadd");
    add.type = "button";
    add.setAttribute("aria-label", UI.t("blocks.add_inside"));
    add.append(UI.icon(el._node.p.plus_icon, 14));
    add.addEventListener("click", () => blocksAddKid(el, parent, col));
    box.append(add);
    box._end = add;
  }
  return box;
}

function blocksAddKid(el, parent, col) {
  if (blocksFull(el)) return;
  const owner = el._blocks[blocksFind(el, parent)];
  const nb = blocksNew(el, "paragraph", "", 0, { parent, col });
  el._blocks.push(nb);
  if (owner.type === "toggle") owner.open = true;
  blocksSync(el);
  blocksFocus(el, nb.id);
  blocksCommit(el, true);
}

function blocksToggleBuild(el, root, b, body) {
  const chev = UI.h("button", "ui-block-chev");
  chev.type = "button";
  chev.setAttribute("aria-label", UI.t("blocks.toggle"));
  chev.append(UI.icon(el._node.p.chevron_icon, 16));
  chev.disabled = !!el._node.p.readonly && !blocksKids(el, b.id).length;
  chev.addEventListener("click", () => {
    const cur = el._blocks[blocksFind(el, root.dataset.id)];
    cur.open = !cur.open;
    blocksRefresh(el, root, cur);
    blocksCommit(el, true);
  });
  body.prepend(chev);
  root._chev = chev;
  root._kids = [blocksKidsBox(el, b.id, 0)];
  root.append(root._kids[0]);
}

function blocksColumnsBuild(el, root, b) {
  const grid = UI.h("div", "ui-block-cols");
  grid.style.setProperty("--cols", b.cols);
  root._kids = Array.from({ length: b.cols }, (_, c) => {
    const box = blocksKidsBox(el, b.id, c);
    box.setAttribute("aria-label", UI.t("blocks.column_of", { at: c + 1, total: b.cols }));
    return box;
  });
  grid.append(...root._kids);
  root.append(grid);
  if (el._node.p.readonly) return;
  const count = UI.h("div", "ui-block-colcount");
  count.setAttribute("role", "group");
  count.setAttribute("aria-label", UI.t("blocks.columns_count"));
  for (const n of BLOCKS_COLUMN_COUNTS) {
    const btn = UI.h("button", "ui-button ghost sm", String(n));
    btn.type = "button";
    btn.setAttribute("aria-pressed", String(n === b.cols));
    btn.addEventListener("click", () => blocksSetColumns(el, root.dataset.id, n));
    count.append(btn);
  }
  root.append(count);
}

/** Changes the number of columns; blocks of the columns that go away join the last one. */
function blocksSetColumns(el, id, n) {
  const b = el._blocks[blocksFind(el, id)];
  if (b.cols === n) return;
  for (const k of blocksKids(el, id)) k.col = Math.min(k.col, n - 1);
  b.cols = n;
  blocksSync(el);
  blocksCommit(el, true);
}

/** What a toggle shows from its data: open or closed. */
function blocksContainerRefresh(dom, b) {
  if (b.type !== "toggle") return;
  dom.classList.toggle("open", b.open);
  dom._chev.setAttribute("aria-expanded", String(b.open));
  dom._kids[0].hidden = !b.open;
}

/** The blocks of one box, in order, with the leftovers removed; the box's own last button stays last. */
function blocksPlaceIn(box, doms) {
  const keep = new Set(doms);
  // what left goes first: then the blocks after it stay in place, with their focus and what a view holds
  for (const node of [...box.childNodes]) if (node !== box._end && !keep.has(node)) node.remove();
  let ref = box.firstChild;
  for (const dom of doms) {
    if (dom === ref) ref = ref.nextSibling;
    else box.insertBefore(dom, ref);
  }
}

/** Puts every block dom in its box: the list, or the toggle or column that holds it. */
function blocksPlaceAll(el, doms) {
  const groups = new Map([[el._list, []]]);
  for (const dom of doms.values()) for (const box of dom._kids || []) groups.set(box, []);
  for (const b of blocksShown(el)) {
    const box = (b.parent && doms.get(b.parent)?._kids?.[b.col]) || el._list; // an orphan stays on top
    groups.get(box).push(doms.get(b.id));
  }
  for (const [box, list] of groups) blocksPlaceIn(box, list);
}

// ---------------------------------------------------------------- nesting and removing

/** An empty paragraph gives its place to what is pasted in it, unless a synced copy shows it. */
const blocksBlank = (el, b) =>
  b?.type === "paragraph" && !b.text && !blocksKids(el, b.id).length && !el._blocks.some((x) => x.ref === b.id);

/** Tab in a block: goes inside the toggle just above it. `false` if there is none, or it would nest too deep. */
function blocksNest(el, b) {
  const sibs = blocksSiblings(el, b);
  const prev = sibs[sibs.indexOf(b) - 1];
  if (prev?.type !== "toggle" || blocksDepth(el, prev) + 1 + blocksHeight(el, b) > el._node.p.max_depth) return false;
  if (!blocksSyncedMayGo(el, [b], prev.id)) return false;
  b.parent = prev.id;
  b.col = 0;
  prev.open = true;
  return true;
}

/** Shift+Tab in a block of a container: comes out right after it. `false` if it is at the top. */
function blocksUnnest(el, b) {
  const owner = el._blocks[blocksFind(el, b.parent)];
  if (!owner) return false;
  [b.parent, b.col] = [owner.parent, owner.col];
  el._blocks.splice(blocksFind(el, b.id), 1);
  el._blocks.splice(blocksFind(el, owner.id) + 1, 0, b);
  return true;
}

/** The children of a block that stops being a container go up to its level. */
function blocksPromote(el, b) {
  for (const k of blocksKids(el, b.id)) [k.parent, k.col] = [b.parent, b.col];
}

/** Removes block `id` and everything inside it; focus goes to the block above (or below). */
function blocksDelete(el, id) {
  const order = blocksOrder(el);
  const gone = new Set([id, ...blocksSubtree(el, id)]);
  const at = order.findIndex((b) => b.id === id);
  const near = order.slice(0, Math.max(at, 0)).findLast((b) => !gone.has(b.id)) || order.find((b) => !gone.has(b.id));
  el._blocks = el._blocks.filter((b) => !gone.has(b.id));
  blocksSync(el);
  if (near && !gone.has(near.id)) blocksFocus(el, near.id);
  blocksCommit(el, true);
}

// ---------------------------------------------------------------- move and drag

/** Puts block `id` before or after sibling `targetId` (children travel with it: they follow `parent`, not position). */
function blocksMoveTo(el, id, targetId, after) {
  const [b] = el._blocks.splice(blocksFind(el, id), 1);
  el._blocks.splice(blocksFind(el, targetId) + (after ? 1 : 0), 0, b);
  const sibs = blocksSiblings(el, b);
  blocksSync(el);
  blocksSay(el, UI.t("blocks.moved", { type: BLOCK_LABELS[b.type], at: sibs.indexOf(b) + 1, total: sibs.length }));
  blocksCommit(el, true);
}

/** One place up (`-1`) or down among the siblings. */
function blocksStep(el, b, dir) {
  const sibs = blocksSiblings(el, b);
  const to = sibs[sibs.indexOf(b) + dir];
  if (to) blocksMoveTo(el, b.id, to.id, dir > 0);
}

// Pointer drag (without native drag, which freezes Qt): the block follows the mouse and its siblings make room.
function blocksDrag(el, dom, ev) {
  if (ev.button !== 0) return;
  ev.preventDefault();
  if (el._sel.size > 1 && el._sel.has(dom.dataset.id)) return blocksGroupDrag(el, dom, ev);
  const doms = [...dom.parentElement.children].filter((d) => d.classList.contains("ui-block"));
  const rects = doms.map((d) => d.getBoundingClientRect());
  const from = doms.indexOf(dom);
  const step = rects[from].height + (Number.parseFloat(getComputedStyle(dom.parentElement).rowGap) || 0);
  let to = from;
  let moving = false;
  const move = (e) => {
    const dy = e.clientY - ev.clientY;
    if (!moving && Math.abs(dy) < BLOCKS_DRAG_START) return;
    moving = true;
    el.classList.add("reordering");
    dom.classList.add("dragging");
    dom.style.transform = `translateY(${dy}px)`;
    const mid = rects[from].top + rects[from].height / 2 + dy;
    to = rects.filter((r, k) => k !== from && r.top + r.height / 2 < mid).length;
    doms.forEach((d, k) => {
      if (k === from) return;
      const at = k < from ? k : k - 1; // position among the others
      const shift = k < from ? (at >= to ? step : 0) : at < to ? -step : 0;
      d.style.transform = shift ? `translateY(${shift}px)` : "";
    });
  };
  const stop = (e) => {
    for (const type of ["pointermove", "pointerup", "pointercancel"])
      document.removeEventListener(type, type === "pointermove" ? move : stop);
    for (const d of doms) d.style.transform = "";
    dom.classList.remove("dragging");
    el.classList.remove("reordering");
    if (!moving && e.type === "pointerup") return blocksGripClick(el, dom, e); // a click, not a drag
    if (!moving || e.type !== "pointerup" || to === from) return;
    const sibs = doms.map((d) => el._blocks[blocksFind(el, d.dataset.id)]);
    blocksMoveTo(el, sibs[from].id, sibs[to].id, to > from);
  };
  document.addEventListener("pointermove", move);
  document.addEventListener("pointerup", stop);
  document.addEventListener("pointercancel", stop);
}

// used by other files: Biome looks at one file at a time and would flag them as unused
UI.blocksTree = {
  blocksNeighbor,
  blocksToggleBuild,
  blocksColumnsBuild,
  blocksContainerRefresh,
  blocksPlaceAll,
  blocksBlank,
  blocksNest,
  blocksUnnest,
  blocksPromote,
  blocksDelete,
  blocksStep,
  blocksDrag,
};
