// BlockEditor, what a selection of whole blocks can do: remove, duplicate, indent, move (keys and drag), turn into
// another type, colour. The selection itself is in select.js; copy, cut and paste in clip.js.

const BLOCKS_TURN = ["paragraph", "h1", "h2", "h3", "bullet", "number", "todo", "toggle", "quote", "code", "callout"];
const BLOCKS_COLORED = ["paragraph", "h1", "h2", "h3", "bullet", "number", "todo", "toggle", "quote", "callout"];
const BLOCKS_TONE_MARK = /\[([^\][]{1,500})\]\(color:\w+\)/g;
const BLOCKS_COLOR_LIMIT = 500; // characters a colour mark may hold (Python checks the same)

/** Copies of `list` with new ids. A copy of a block whose parent is in the list follows its copy; the others go to
 * `where` (`{ parent, col }`), or stay where they were when it is `null`. */
function blocksClone(el, list, where) {
  const used = new Set(el._blocks.map((b) => b.id));
  const fresh = new Map();
  for (const b of list) {
    let id;
    do id = `b${Math.random().toString(36).slice(2, 9)}`;
    while (used.has(id));
    used.add(id);
    fresh.set(b.id, id);
  }
  const made = list.map((b) => {
    const inside = fresh.has(b.parent);
    const spot = inside || !where ? b : where;
    return {
      ...structuredClone(b),
      id: fresh.get(b.id),
      parent: inside ? fresh.get(b.parent) : spot.parent,
      col: spot.col,
      ref: fresh.get(b.ref) || b.ref, // a copy that comes with its source follows the new one
    };
  });
  return { made, roots: made.filter((_, i) => !fresh.has(list[i].parent)) };
}

/** Deepest nesting of the blocks in `list` (a block with no parent in the list is 0). */
function blocksForestHeight(list) {
  const by = new Map(list.map((b) => [b.id, b]));
  const depth = (b) => (by.has(b.parent) ? 1 + depth(by.get(b.parent)) : 0);
  return Math.max(0, ...list.map(depth));
}

// ---------------------------------------------------------------- remove, duplicate

function blocksSelDelete(el) {
  const gone = new Set(el._sel);
  const order = blocksOrder(el);
  const first = order.findIndex((b) => gone.has(b.id));
  const near =
    order.slice(0, Math.max(first, 0)).findLast((b) => !gone.has(b.id)) || order.find((b) => !gone.has(b.id));
  blocksSelClear(el);
  el._blocks = el._blocks.filter((b) => !gone.has(b.id));
  blocksSync(el);
  if (near) blocksFocus(el, near.id);
  blocksSay(el, UI.t("blocks.count_removed", { count: gone.size }));
  blocksCommit(el, true);
}

function blocksSelDuplicate(el) {
  const all = blocksSelList(el);
  const list = all.filter((b) => b.type !== "view"); // a view has one component: it is not copied
  if (!list.length) return blocksSay(el, UI.t("blocks.view_no_copy"));
  if (blocksFull(el, list.length)) return;
  const { made, roots } = blocksClone(el, list, null);
  const held = blocksClipHeld(el, made); // a copy whose source is gone has nothing to show
  if (!held.size) return blocksSay(el, UI.t("blocks.source_removed"));
  const last = Math.max(...all.map((b) => blocksFind(el, b.id)));
  el._blocks.splice(last + 1, 0, ...held);
  blocksSync(el);
  blocksSelSet(
    el,
    roots.filter((b) => held.has(b)).map((b) => b.id),
  );
  blocksCommit(el, true);
  if (held.size < made.length) blocksSay(el, UI.t("blocks.source_removed"));
}

// ---------------------------------------------------------------- indent and move

/** Tab (`1`) or Shift+Tab (`-1`) on the selection: list items change level, other blocks go in or out of a toggle. */
function blocksSelIndent(el, dir) {
  let changed = false;
  for (const b of blocksSelList(el)) {
    if (BLOCK_LISTS.includes(b.type)) {
      const indent = Math.max(0, Math.min(el._node.p.max_indent, b.indent + dir));
      changed = indent !== b.indent || changed;
      b.indent = indent;
    } else if (!el._sel.has(b.parent)) changed = (dir > 0 ? blocksNest(el, b) : blocksUnnest(el, b)) || changed;
  }
  if (!changed) return;
  blocksSync(el);
  blocksCommit(el, true);
}

/** Puts the `roots` (block objects, in list order) before or after block `targetId`, in the same box as it. */
function blocksMoveGroup(el, roots, targetId, after) {
  const target = el._blocks[blocksFind(el, targetId)];
  if (roots.some((r) => blocksDepth(el, target) + blocksHeight(el, r) > el._node.p.max_depth))
    return blocksSay(el, UI.t("blocks.nest_limit"));
  if (!blocksSyncedMayGo(el, roots, target.parent)) return;
  el._blocks = el._blocks.filter((b) => !roots.includes(b));
  for (const r of roots) [r.parent, r.col] = [target.parent, target.col];
  el._blocks.splice(blocksFind(el, targetId) + (after ? 1 : 0), 0, ...roots);
  blocksSync(el);
  blocksSay(el, UI.t("blocks.count_moved", { count: roots.length }));
  blocksCommit(el, true);
}

/** Alt+Arrow on the selection: one place up or down among the siblings of its first block. */
function blocksSelShift(el, dir) {
  const roots = blocksSelRoots(el);
  const [first] = roots;
  if (!roots.every((r) => r.parent === first.parent && r.col === first.col)) return;
  const sibs = blocksSiblings(el, first);
  const to = sibs[(dir < 0 ? sibs.indexOf(first) : sibs.indexOf(roots.at(-1))) + dir];
  if (to) blocksMoveGroup(el, roots, to.id, dir > 0);
}

/** Dragging the handle of a selected block moves the whole selection: a line shows where it lands. */
function blocksGroupDrag(el, grabbed, ev) {
  let top = el._doms.get(grabbed.dataset.id);
  while (el._sel.has(top.parentElement.closest(".ui-block")?.dataset.id)) top = top.parentElement.closest(".ui-block");
  const box = top.parentElement;
  const rest = [...box.children].filter((d) => d.classList.contains("ui-block") && !el._sel.has(d.dataset.id));
  const line = UI.h("div", "ui-blocks-drop");
  let [to, after, moving] = [null, false, false];
  const move = (e) => {
    if (!moving && Math.abs(e.clientY - ev.clientY) < BLOCKS_DRAG_START) return;
    moving = true;
    el.classList.add("reordering");
    const at = rest.findLast((d) => e.clientY >= d.getBoundingClientRect().top + d.getBoundingClientRect().height / 2);
    [to, after] = at ? [at, true] : [rest[0], false];
    if (!to) return;
    const r = to.getBoundingClientRect();
    const host = el.getBoundingClientRect();
    el.append(line);
    Object.assign(line.style, {
      top: `${(after ? r.bottom : r.top) - host.top}px`,
      left: `${r.left - host.left}px`,
      width: `${r.width}px`,
    });
  };
  const stop = (e) => {
    for (const type of ["pointermove", "pointerup", "pointercancel"])
      document.removeEventListener(type, type === "pointermove" ? move : stop);
    line.remove();
    el.classList.remove("reordering");
    if (!moving) return blocksGripClick(el, grabbed, e);
    if (e.type === "pointerup" && to) blocksMoveGroup(el, blocksSelRoots(el), to.dataset.id, after);
  };
  document.addEventListener("pointermove", move);
  document.addEventListener("pointerup", stop);
  document.addEventListener("pointercancel", stop);
}

// ---------------------------------------------------------------- turn into, colour

/** The block as another text type, in place (children of a toggle that stops being one go up a level). */
function blocksTurnOne(el, b, type) {
  if (BLOCKS_CONTAINERS.includes(b.type) && type !== b.type) blocksPromote(el, b);
  b.type = type;
  if (type !== "code") b.text = b.text.replaceAll("\n", " ");
  if (!BLOCK_LISTS.includes(type)) b.indent = 0;
  for (const [field, owner] of Object.entries(BLOCKS_OWN))
    if (!owner.includes(type)) b[field] = structuredClone(BLOCKS_DEFAULT[field]);
  if (type === "toggle") b.open = true;
}

function blocksSelTurn(el, type) {
  const list = blocksSelList(el).filter((b) => BLOCKS_TURN.includes(b.type) && b.type !== type);
  for (const b of list) blocksTurnOne(el, b, type);
  if (!list.length) return;
  blocksSync(el);
  blocksSay(el, UI.t("blocks.turned_into", { type: BLOCK_LABELS[type] }));
  blocksCommit(el, true);
}

/** The whole text of the blocks in `tone` (`""` takes the colour off); a text a mark cannot hold stays as it is. */
function blocksSelColor(el, tone) {
  let kept = 0;
  for (const b of blocksSelList(el).filter((x) => BLOCKS_COLORED.includes(x.type))) {
    const plain = b.text.replace(BLOCKS_TONE_MARK, "$1");
    const text = !tone || !plain ? plain : `[${plain}](color:${tone})`;
    if (tone && plain && (/[\][]/.test(plain) || plain.length > BLOCKS_COLOR_LIMIT)) kept++;
    else b.text = text;
  }
  blocksSync(el);
  if (kept) blocksSay(el, UI.t("blocks.too_marked", { count: kept }));
  blocksCommit(el, true);
}

// used by other files: Biome looks at one file at a time and would flag them as unused
UI.blocksOps = {
  blocksSelDelete,
  blocksSelDuplicate,
  blocksSelIndent,
  blocksSelShift,
  blocksGroupDrag,
  blocksSelTurn,
  blocksSelColor,
  blocksClone,
  blocksForestHeight,
  blocksMoveGroup,
};
