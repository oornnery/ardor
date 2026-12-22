// BlockEditor, view blocks: a component of the app between the text blocks. The children Python sends are the
// components; the `data-key` of each one is the id of the `view` block it belongs to. A child is always in the page: in
// the holder of its block, or in the hidden `el._park` while that block is not drawn (focus on another block, or gone
// from the document until Python takes the child away). Events inside a child are its own: `blocksInView` tells them.

function blocksViewBuild(el, root, body) {
  const holder = UI.h("div", "ui-block-view");
  holder.tabIndex = 0;
  holder.setAttribute("role", "group");
  holder.setAttribute("aria-label", UI.t("blocks.view_label"));
  if (!el._node.p.readonly) holder.addEventListener("keydown", (ev) => blocksPointKey(el, root, ev));
  root._view = root._focus = holder;
  body.append(holder);
}

/** What the core sees as the parent of the children (it builds, inserts, orders and carries them over a rebuild through
 * it). The key says where a child goes, so the position the core asks for is not needed. */
function blocksViewSlot(el) {
  const place = (child) => {
    const home = el._doms.get(child.dataset.key)?._view || el._park;
    if (child.parentElement !== home) home.append(child);
  };
  return {
    get children() {
      const holders = [...el._doms.values()].map((dom) => dom._view).filter(Boolean);
      return [el._park, ...holders].flatMap((box) => [...box.children]);
    },
    append: place,
    insertBefore: place,
  };
}

/** The block leaves the page: its child waits in the park. */
function blocksViewPark(el, dom) {
  if (dom._view) el._park.append(...dom._view.children);
}

/** After a draw: the children that wait go to their blocks, if these are drawn now. */
function blocksViewPlace(el) {
  if (el._park) for (const child of [...el._park.children]) el._slot.append(child); // a synced copy has no park
}

/** Is `target` inside a component a view block of this editor holds? Then the event is not the editor's. */
function blocksInView(el, target) {
  const holder = target?.parentElement?.closest(".ui-block-view");
  return !!holder && el.contains(holder);
}

// used by other files: Biome looks at one file at a time and would flag them as unused
UI.blocksView = { blocksViewBuild, blocksViewSlot, blocksViewPark, blocksViewPlace, blocksInView };
