// BlockEditor: block text editor. Each block is a `contenteditable`; the text goes to Python and back as
// line markdown (bold, italic, strike, code, link, colour, page link, mention), never HTML. Other files: the marks and
// cursor (inline.js), the lists at the caret (menu.js), the format bar (bar.js), toggle and columns (tree.js),
// table (table.js), image (media.js), clipboard (clip.js, paste.js), the app's own components (view.js), the block list (model.js), drawing (draw.js)
// and typing (edit.js).

// ---------------------------------------------------------------- the component

UI.kind("block_editor", {
  create(node) {
    const el = UI.h("div", "ui-blocks");
    const list = UI.h("div", "ui-blocks-list");
    list.setAttribute("role", "group");
    list.setAttribute("aria-label", UI.t("blocks.document_help"));
    const crumbs = UI.h("nav", "ui-blocks-crumbs");
    crumbs.setAttribute("aria-label", UI.t("blocks.focused"));
    crumbs.hidden = true;
    const tail = UI.h("div", "ui-blocks-tail");
    const live = UI.h("div", "ui-blocks-live");
    live.setAttribute("aria-live", "polite");
    const park = UI.h("div");
    park.hidden = true;
    el.append(crumbs, list, tail, live, park);
    Object.assign(el, {
      _list: list,
      _park: park,
      _slot: blocksViewSlot(el),
      _crumbs: crumbs,
      _root: node.p.root || "",
      _live: live,
      _doms: new Map(),
      _hl: node.p.hl,
      _inflight: [],
      _ahead: new Map(),
      _sent: null,
      _leave: false,
      _plain: false,
      _timer: 0,
      _menu: null,
      _bmenu: null,
      _sel: new Set(),
      _painted: new Set(),
      _anchor: "",
      _head: "",
      _query: { timer: 0, sent: { page: "", mention: "" } },
      _sources: blocksSyncedSources(node.p.sources),
    });
    el._node = node; // the first draw already needs the node (the core restores it later)
    el._blocks = blocksFrom(node.p.blocks);
    el._base = blocksBaseOf(blocksFrom(node.p.blocks)); // a copy of its own: the blocks change in place
    el._undo = node.undo || blocksUndoNew(el);
    blocksSync(el);
    blocksCrumbs(el);
    tail.addEventListener("click", () => blocksTailClick(el));
    el.addEventListener("focusout", (ev) => blocksFocusOut(el, ev));
    blocksBarInit(el);
    blocksPreviewWire(el);
    if (!node.p.readonly) blocksSelWire(el);
    el.addEventListener("click", (ev) => blocksOpenPage(el, ev.target.closest?.("[data-page]")));
    el.addEventListener("keydown", (ev) => {
      if (ev.key === "Enter" && ev.target.matches?.("a[data-page]")) blocksOpenPage(el, ev.target);
    });
    if (!node.p.readonly) blocksMediaWire(el);
    if (!node.p.readonly) blocksPasteWire(el);
    if (!node.p.readonly) blocksUndoWire(el);
    return el;
  },
  receive(el, name, data) {
    if (name === "link") UI.blocksMenu.blocksLinkMade(el, data);
    else if (name === "goto") UI.blocksFocus.blocksGoto(el, data);
  },
  removed(el) {
    document.removeEventListener("selectionchange", el._onSel);
    if (el._timer) blocksCommit(el, true); // the last change is not lost when the node leaves
    el._node.p.blocks = el._blocks; // Python sends no echo for typing: a rebuild draws what the page holds
    el._node.undo = el._undo; // and it keeps the history
  },
  update(el, prop, value) {
    if (prop === "pages" || prop === "mentions") {
      const open = el._menu; // the app answered a query: the list that is open shows the new items
      if (open) blocksMenuCheck(el, open.t, el._blocks[blocksFind(el, open.id)]);
      return true;
    }
    if (prop === "previews") return true; // read when a link opens its card
    if (prop === "media") {
      blocksPointMedia(el);
      return true;
    }
    if (prop === "sources") {
      blocksSyncedUpdate(el, value);
      return true;
    }
    if (prop === "root") {
      blocksSetRoot(el, value || "", false);
      return true;
    }
    if (prop === "hl") {
      el._hl = value;
      for (const b of el._blocks) blocksHighlight(el, el._doms.get(b.id), b);
      return true;
    }
    if (prop !== "blocks") return false;
    const incoming = blocksFrom(value);
    el._base = blocksBaseOf(incoming); // what Python holds now: the next change is told against it
    const key = blocksKey(incoming);
    const at = el._inflight.indexOf(key);
    if (at < 0 || key === el._sent) el._ahead.clear(); // the base is up to date (an older echo leaves later typing out)
    if (at >= 0)
      el._inflight.splice(0, at + 1); // the echo of what the page sent: nothing to repaint
    else if (key !== blocksKey(el._blocks)) {
      el._inflight = [];
      el._sent = null;
      el._blocks = blocksFrom(value);
      el._undo = blocksUndoNew(el);
      blocksSync(el);
    }
    return true;
  },
});

/** A page link was clicked (or Enter, or Ctrl+Enter in the text): Python opens it if the document links to it. */
function blocksOpenPage(el, link) {
  if (link && el._node.p.opens_pages && !blocksInView(el, link)) UI.emit(el._node.id, "open_page", link.dataset.page);
}

function blocksTailClick(el) {
  if (el._node.p.readonly) return;
  if (el._root) return blocksAddKid(el, el._root, 0); // in a focused block the new one goes inside it
  const last = el._blocks.filter((b) => !b.parent).at(-1);
  if (last?.type !== "paragraph" || last.text) {
    if (blocksFull(el)) return;
    el._blocks.push(blocksNew(el));
    blocksSync(el);
    blocksCommit(el, true);
  }
  blocksFocus(el, el._blocks.filter((b) => !b.parent).at(-1).id);
}

function blocksFocusOut(el, ev) {
  if (!el.contains(ev.relatedTarget)) {
    blocksMenuClose(el);
    el._leave = false;
    if (el._timer) blocksCommit(el, true);
  }
}
