// BlockEditor, the lists that open at the caret: "/" picks a block type, "[[" a page and "@" a person or item.
// One listbox (`popover="manual"`, focus stays in the text, popover.js positioning) serves the three.

const BLOCKS_MENU_MAX_QUERY = 30; // characters after the "/" for which the menu still follows the search
const BLOCKS_QUERY_MS = 150; // typing pause before `on_page_query` and `on_mention_query`, like the chat composer
const BLOCKS_PAGE_TOKEN = /\[\[([^\][]{0,60})$/;
const BLOCKS_MENTION_TOKEN = /(?:^|\s)@([^\s@]{0,60})$/;
// [type, markdown shortcut shown on the right, glyph, extra search words]
const BLOCKS_MENU = [
  ["paragraph", "", "Aa", "text paragraph plain"],
  ["h1", "#", "H1", "title heading large"],
  ["h2", "##", "H2", "title heading medium"],
  ["h3", "###", "H3", "title heading small"],
  ["bullet", "-", "•", "list bullets bullet"],
  ["number", "1.", "1.", "list numbered ordered"],
  ["todo", "[]", "☐", "task checkbox todo"],
  ["toggle", ">>", "▸", "toggle collapsible details fold"],
  ["quote", ">", "❝", "quote blockquote"],
  ["code", "```", "</>", "code snippet"],
  ["callout", "", "i", "notice callout highlight"],
  ["table", "", "▦", "table grid rows columns cells"],
  ["image", "", "▣", "image picture photo"],
  ["columns", "", "▥", "columns side by side layout"],
  ["divider", "---", "—", "divider line separator"],
  ["file", "", "▤", "file attachment document"],
  ["pdf", "", "▧", "pdf document file"],
  ["audio", "", "♪", "audio sound music player"],
  ["video", "", "▶", "video movie player"],
  ["bookmark", "", "⌁", "bookmark link url preview web"],
  ["equation", "", "Σ", "equation math formula tex latex"],
];

const blocksPlain = (s) => s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();

// ---------------------------------------------------------------- what the lists hold

/** The block types, then the app's own entries (`slash=`), that match what follows the "/". */
function blocksMenuItems(el, query) {
  const q = blocksPlain(query.trim());
  const types = BLOCKS_MENU.filter(([type, , , words]) =>
    blocksPlain(`${BLOCK_LABELS[type]} ${words}`).includes(q),
  ).map(([type, hint, glyph]) => ({ key: type, label: BLOCK_LABELS[type], hint, glyph }));
  const app = (el._node.p.slash || [])
    .filter((a) => !a.disabled && blocksPlain(a.text).includes(q))
    .map((a) => ({ app: a.i, label: a.text, hint: a.shortcut || "", icon: a.icon, glyph: "›" }));
  return [...types, ...app];
}

/** The pages (`[[`) or people and items (`@`) that match `query`; the app's own search is trusted as it is. With
 * `on_create_link`, a last row offers to create the page when no entry is called what was typed. */
function blocksPickItems(p, kind, query) {
  const all = (kind === "page" ? p.pages : p.mentions) || [];
  const q = blocksPlain(query);
  const shown = p[`search_${kind}s`]
    ? all
    : all.filter((i) => blocksPlain(`${i.name} ${i.description || ""}`).includes(q));
  const items = shown.map((i) => ({
    key: i.name,
    label: kind === "page" ? i.description || i.name : `@${i.name}`,
    hint: kind === "page" ? "" : i.description || "", // the id of a page is an internal key: never shown
    path: i.path,
    icon: i.icon,
    glyph: kind === "page" ? "↗" : "@",
  }));
  const typed = query.trim();
  if (kind === "page" && p.creates_pages && typed && !items.some((i) => blocksPlain(i.label) === blocksPlain(typed)))
    items.push({ create: typed, label: UI.t("blocks.create_link", { query: typed }), glyph: "+" });
  return items;
}

/** What the caret is after: `{ kind, query, start }` for "/", "[[" or "@" (`start` = text offset of the trigger). */
function blocksTrigger(el, t, b) {
  const [head] = blocksSplit(t, b.type);
  if (head.startsWith("/") && head.length <= BLOCKS_MENU_MAX_QUERY + 1) return { kind: "type", query: head.slice(1) };
  const r = getSelection().getRangeAt(0);
  const before = document.createRange();
  before.selectNodeContents(t);
  before.setEnd(r.startContainer, r.startOffset);
  const plain = before.toString();
  const p = el._node.p;
  const page = p.pages || p.search_pages || p.creates_pages ? BLOCKS_PAGE_TOKEN.exec(plain) : null;
  const who = p.mentions || p.search_mentions ? BLOCKS_MENTION_TOKEN.exec(plain) : null;
  const hit = page || who;
  if (!hit) return null;
  return { kind: page ? "page" : "mention", query: hit[1], start: plain.length - hit[1].length - (page ? 2 : 1) };
}

/** `on_page_query` and `on_mention_query`: the text after the trigger, sent after a pause ("" when the list closes). */
function blocksPickSearch(el, kind, text) {
  const q = el._query;
  clearTimeout(q.timer);
  if (!el._node.p[`search_${kind}s`] || text === q.sent[kind]) return;
  const send = () => {
    q.sent[kind] = text;
    UI.emit(el._node.id, `${kind}_query`, text);
  };
  if (text === "") send();
  else q.timer = setTimeout(send, BLOCKS_QUERY_MS);
}

// ---------------------------------------------------------------- the listbox

/** Opens, updates or closes the list from the text before the cursor. */
function blocksMenuCheck(el, t, b) {
  const sel = getSelection();
  if (BLOCKS_RAW.includes(b.type) || BLOCKS_ATOMS.includes(b.type) || !sel.rangeCount || !t.contains(sel.anchorNode))
    return blocksMenuClose(el);
  const hit = blocksTrigger(el, t, b);
  const sig = hit && `${hit.kind}|${hit.start}`;
  if (el._quiet === `${b.id}|${sig}`) return;
  el._quiet = null;
  if (hit && hit.kind !== "type") blocksPickSearch(el, hit.kind, hit.query);
  const items = !hit
    ? []
    : hit.kind === "type"
      ? blocksMenuItems(el, hit.query)
      : blocksPickItems(el._node.p, hit.kind, hit.query);
  if (!items.length) return blocksMenuClose(el, !!hit);
  if (!el._panel) {
    const panel = UI.h("div", "ui-menu ui-blocks-menu");
    panel.setAttribute("popover", "manual");
    panel.setAttribute("role", "listbox");
    panel.id = `ui-blocks-menu-${el._node.id}`;
    el.append(panel);
    el._panel = panel;
  }
  const keep = el._menu?.id === b.id && el._menu.sig === sig ? el._menu.active : 0;
  el._menu = { id: b.id, t, items, hit, sig, active: Math.min(keep, items.length - 1) };
  el._panel.setAttribute(
    "aria-label",
    UI.t({ type: "blocks.menu_types", page: "blocks.menu_pages", mention: "blocks.menu_mentions" }[hit.kind]),
  );
  blocksMenuDraw(el);
  if (!el._panel.matches(":popover-open")) el._panel.showPopover();
  positionPanel(el._panel, t, { side: "bottom", align: "start" });
  t.setAttribute("aria-haspopup", "listbox");
  t.setAttribute("aria-expanded", "true");
  t.setAttribute("aria-controls", el._panel.id);
}

/** A muted path that loses its start when it does not fit (`<bdi>` keeps the slashes where they are). */
function blocksPathLabel(path) {
  const span = UI.h("span", "ui-blocks-path");
  span.append(UI.h("bdi", "", path));
  return span;
}

function blocksMenuDraw(el) {
  const m = el._menu;
  el._panel.replaceChildren(
    ...m.items.map((it, k) => {
      const item = UI.h("button", "ui-menu-item");
      item.type = "button";
      item.id = `${el._panel.id}-${k}`;
      item.tabIndex = -1;
      item.setAttribute("role", "option");
      const glyph = UI.h("span", "ui-blocks-glyph", it.icon ? "" : it.glyph);
      if (it.icon) glyph.append(UI.icon(it.icon, 16));
      item.append(glyph, UI.h("span", "ui-menu-text", it.label));
      if (it.path) item.append(blocksPathLabel(it.path));
      if (it.hint) item.append(UI.h("span", "ui-menu-shortcut", it.hint));
      item.addEventListener("pointerdown", (ev) => ev.preventDefault()); // focus stays in the text
      item.addEventListener("pointerenter", () => {
        m.active = k;
        blocksMenuPaint(el);
      });
      item.addEventListener("click", () => blocksMenuPick(el, it));
      return item;
    }),
  );
  blocksMenuPaint(el);
}

function blocksMenuPaint(el) {
  const m = el._menu;
  [...el._panel.children].forEach((item, k) => {
    item.setAttribute("aria-selected", String(k === m.active));
    if (k === m.active) {
      m.t.setAttribute("aria-activedescendant", item.id);
      item.scrollIntoView({ block: "nearest" });
    }
  });
}

function blocksMenuPick(el, item) {
  const m = el._menu;
  const b = el._blocks[blocksFind(el, m.id)];
  if (item.create) {
    el._making = { t: m.t, start: m.hit.start };
    blocksMenuClose(el);
    return UI.emit(el._node.id, "create_link", item.create);
  }
  if (m.hit.kind !== "type") {
    blocksMenuClose(el);
    return blocksInsertRef(el, m.t, m.hit, item);
  }
  const [, tail] = blocksSplit(m.t, b.type); // what comes after the cursor stays in the block; the "/search" goes away
  blocksMenuClose(el);
  if (item.app === undefined) return blocksRetype(el, b, item.key, tail);
  blocksRetype(el, b, b.type, tail); // the "/search" goes away; the app decides what the block becomes
  const tell = () => UI.emit(el._node.id, "slash", [b.id, item.app]);
  el._out = (el._out || Promise.resolve()).then(tell).catch(() => {}); // after the change: Python has the clean text
}

function blocksMenuClose(el, searching = false) {
  if (!el._menu) return;
  const { t, hit } = el._menu;
  el._menu = null;
  if (el._panel.matches(":popover-open")) el._panel.hidePopover();
  for (const a of ["aria-haspopup", "aria-expanded", "aria-controls", "aria-activedescendant"]) t.removeAttribute(a);
  if (hit.kind !== "type" && !searching) blocksPickSearch(el, hit.kind, "");
}

function blocksMenuKey(el, ev) {
  const m = el._menu;
  const step = { ArrowDown: 1, ArrowUp: -1 }[ev.key];
  if (step) {
    m.active = (m.active + step + m.items.length) % m.items.length;
    blocksMenuPaint(el);
  } else if (ev.key === "Enter" || ev.key === "Tab") blocksMenuPick(el, m.items[m.active]);
  else if (ev.key === "Escape") {
    el._quiet = `${m.id}|${m.sig}`; // stays closed until the trigger changes
    blocksMenuClose(el);
    ev.stopPropagation(); // does not close the surrounding dialog
  } else return false;
  ev.preventDefault();
  return true;
}

// Arrows and Home/End move the cursor without typing: check again that it is still after the trigger.
function blocksMenuKeyup(el, t, ev) {
  if (!el._menu || !["ArrowLeft", "ArrowRight", "Home", "End"].includes(ev.key)) return;
  blocksMenuCheck(el, t, el._blocks[blocksFind(el, t.closest(".ui-block").dataset.id)]);
}

/** Replaces the trigger and what was typed after it with a page link or a mention (a mark Python checks), then a space. */
function blocksInsertRef(el, t, hit, item) {
  const kind = hit.kind;
  const label = item.label.replace(/[\][]/g, "").slice(0, 500);
  if (!BLOCKS_REF.test(item.key)) return blocksSay(el, UI.t("blocks.cannot_link"));
  const node = blocksMark(kind, item.key);
  node.append(label);
  const end = getSelection().getRangeAt(0);
  const r = blocksRangeAt(t, hit.start);
  r.setEnd(end.startContainer, end.startOffset);
  r.deleteContents();
  r.insertNode(node);
  const gap = document.createTextNode(" ");
  node.after(gap);
  getSelection().collapse(gap, 1);
  blocksInput(el, t);
}

/** The link Python made for `on_create_link`: it takes the place of the "[[query" if the caret is still after it. */
function blocksLinkMade(el, { page, title }) {
  const { t, start } = el._making || {};
  el._making = null;
  const sel = getSelection();
  if (!t?.isConnected || !sel.rangeCount || !t.contains(sel.anchorNode)) return;
  const hit = blocksTrigger(el, t, el._blocks[blocksFind(el, t.closest(".ui-block").dataset.id)]);
  if (hit?.kind === "page" && hit.start === start) blocksInsertRef(el, t, hit, { key: page, label: title });
}

// used by other files: Biome looks at one file at a time and would flag them as unused
UI.blocksMenu = { blocksMenuKey, blocksMenuKeyup, blocksLinkMade };
