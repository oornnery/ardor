// BlockEditor, focus on one block with its children ("zoom"): only that toggle or columns block and what is inside it
// shows, with a breadcrumb back. The root is the `root` prop (an id) and, when the app has `on_root`, also an event;
// without a handler the editor keeps it itself. The document and what is sent to Python do not change.

const blocksPlainText = (text) =>
  text
    .replace(/\[([^\][]*)\]\([^)\s]*\)/g, "$1")
    .replace(/[*~`]/g, "")
    .trim();

/** The blocks that are drawn: all of them, or the root and what is inside it. */
function blocksShown(el) {
  if (!el._root) return el._blocks;
  const keep = new Set([el._root, ...blocksSubtree(el, el._root)]);
  return el._blocks.filter((b) => keep.has(b.id));
}

/** The ancestors of block `id` from the top, then the block itself. */
function blocksChain(el, id) {
  const chain = [];
  for (let b = el._blocks[blocksFind(el, id)]; b; b = el._blocks[blocksFind(el, b.parent)]) chain.unshift(b);
  return chain;
}

/** The breadcrumb: UI.t("blocks.document"), the blocks above the root (buttons) and the root (the current one). */
function blocksCrumbs(el) {
  const nav = el._crumbs;
  nav.hidden = !el._root;
  nav.replaceChildren();
  if (!el._root) return;
  const chain = blocksChain(el, el._root);
  const step = (label, id) => {
    const btn = UI.h("button", "ui-blocks-crumb", label);
    btn.type = "button";
    btn.addEventListener("click", () => blocksSetRoot(el, id));
    return btn;
  };
  nav.append(step(UI.t("blocks.document"), ""));
  for (const b of chain.slice(0, -1))
    nav.append(UI.h("span", "ui-blocks-crumb-sep", "/"), step(blocksCrumbLabel(b), b.id));
  const here = UI.h("span", "ui-blocks-crumb here", blocksCrumbLabel(chain.at(-1)));
  here.setAttribute("aria-current", "page");
  nav.append(UI.h("span", "ui-blocks-crumb-sep", "/"), here);
}

const blocksCrumbLabel = (b) => blocksPlainText(b.text).slice(0, 40) || BLOCK_LABELS[b.type];

/** Shows block `id` and what is inside it (`""` shows the whole document); tells Python when it has `on_root`. */
function blocksSetRoot(el, id, tell = true) {
  const next = id && BLOCKS_CONTAINERS.includes(el._blocks[blocksFind(el, id)]?.type) ? id : "";
  if (next === el._root) return;
  blocksSelClear(el);
  el._root = next;
  blocksSync(el);
  blocksCrumbs(el);
  const first = blocksOrder(el)[0];
  if (first) blocksFocus(el, first.id, 0);
  blocksSay(
    el,
    next
      ? UI.t("blocks.focus_on", { name: blocksCrumbLabel(el._blocks[blocksFind(el, next)]) })
      : UI.t("blocks.back_to_document"),
  );
  if (tell && el._node.on?.includes("root")) UI.emit(el._node.id, "root", next || null);
}

/** A root that is no longer in the document: back to the whole document. */
function blocksRootCheck(el) {
  if (el._root && blocksFind(el, el._root) < 0) {
    el._root = "";
    blocksCrumbs(el);
  }
}

/** `block_goto`: shows block `id` (leaves a focus root that hides it, opens the toggles above it), scrolls and focuses. */
function blocksGoto(el, id) {
  if (typeof id !== "string" || blocksFind(el, id) < 0) return;
  const chain = blocksChain(el, id);
  if (el._root && !chain.some((b) => b.id === el._root)) blocksSetRoot(el, "");
  const closed = chain.slice(0, -1).filter((b) => b.type === "toggle" && !b.open);
  for (const b of closed) b.open = true;
  if (closed.length) {
    blocksSync(el);
    blocksCommit(el, true);
  }
  el._doms.get(id)?.scrollIntoView({ block: "center" });
  blocksFocus(el, id, 0);
}

// used by other files: Biome looks at one file at a time and would flag them as unused
UI.blocksFocus = { blocksShown, blocksCrumbs, blocksSetRoot, blocksRootCheck, blocksGoto };
