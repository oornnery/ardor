// EmojiPicker panel: search over the names, category tabs and a grid moved with the arrows. Everything is in the
// page: the filter runs while typing and only the pick goes to Python.

const EMOJI_COLUMNS = 8; // grid columns: Up and Down move by this much
const EMOJI_MAX_QUERY = 100;

function emojiItems(p, st) {
  const q = st.query.trim().toLowerCase();
  if (q) return p.groups.flatMap((g) => g.items).filter(([, name]) => name.toLowerCase().includes(q));
  if (st.tab === "recent") return p.recent.map((e) => [e, e]);
  return p.groups[st.tab].items;
}

function emojiGrid(el, st) {
  const p = el._node.p;
  const items = emojiItems(p, st);
  el._grid.replaceChildren();
  el._grid.hidden = !items.length;
  el._empty.hidden = items.length > 0;
  items.forEach(([glyph, name], i) => {
    const btn = UI.h("button", "ui-emoji-item", glyph);
    btn.type = "button";
    btn.tabIndex = i === 0 ? 0 : -1;
    btn.title = name;
    btn.setAttribute("role", "option");
    btn.setAttribute("aria-label", name);
    btn.setAttribute("aria-selected", String(glyph === p.value));
    btn.addEventListener("click", () => emojiPick(el, glyph));
    el._grid.append(btn);
  });
}

function emojiPick(el, glyph) {
  UI.emit(el._node.id, "pick", glyph);
  el.closest("[popover]")?.hidePopover();
}

function emojiTabs(el, st) {
  const p = el._node.p;
  el._tabs.replaceChildren();
  const tabs = p.groups.map((g, i) => [i, g.icon, g.title]);
  if (p.recent.length) tabs.unshift(["recent", p.clock, UI.t("emoji.recent")]);
  for (const [id, icon, title] of tabs) {
    const btn = UI.h("button", "ui-emoji-tab");
    btn.type = "button";
    btn.title = title;
    btn.setAttribute("role", "tab");
    btn.setAttribute("aria-label", title);
    btn.setAttribute("aria-selected", String(!st.query && id === st.tab));
    btn.append(UI.icon(icon, 16));
    btn.addEventListener("click", () => {
      st.tab = id;
      emojiRender(el, st);
    });
    el._tabs.append(btn);
  }
}

function emojiRender(el, st) {
  emojiTabs(el, st);
  emojiGrid(el, st);
}

// Arrows move through the grid (Left/Right by one, Up/Down by a row); Down from the search enters it.
function emojiKey(el, ev) {
  const items = [...el._grid.children];
  const at = items.indexOf(document.activeElement);
  const step = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -EMOJI_COLUMNS, ArrowDown: EMOJI_COLUMNS }[ev.key];
  let next = null;
  if (at < 0) next = ev.key === "ArrowDown" && items.length ? 0 : null;
  else if (step) next = Math.max(0, Math.min(items.length - 1, at + step));
  else if (ev.key === "Home") next = 0;
  else if (ev.key === "End") next = items.length - 1;
  if (next == null) return;
  ev.preventDefault();
  for (const [i, btn] of items.entries()) btn.tabIndex = i === next ? 0 : -1;
  items[next].focus();
}

UI.kind("emoji-panel", {
  leaf: true,
  create(node) {
    const p = node.p;
    const el = UI.h("div", "ui-emoji");
    el._node = node;
    const search = UI.h("input", "ui-emoji-search");
    search.type = "search";
    search.placeholder = UI.t("emoji.search");
    search.maxLength = EMOJI_MAX_QUERY;
    search.setAttribute("aria-label", UI.t("emoji.search"));
    el._tabs = UI.h("div", "ui-emoji-tabs");
    el._tabs.setAttribute("role", "tablist");
    el._grid = UI.h("div", "ui-emoji-grid");
    el._grid.setAttribute("role", "listbox");
    el._grid.setAttribute("aria-label", p.label);
    el._empty = UI.h("p", "ui-emoji-empty", UI.t("emoji.none"));
    el._empty.setAttribute("role", "status");
    el.append(search, el._tabs, el._grid, el._empty);
    const st = { query: "", tab: p.recent.length ? "recent" : 0 };
    search.addEventListener("input", () => {
      st.query = search.value;
      emojiRender(el, st);
    });
    el.addEventListener("keydown", (ev) => emojiKey(el, ev));
    el._st = st;
    emojiRender(el, st);
    return el;
  },
  update(el, prop) {
    if (!["value", "recent"].includes(prop)) return false;
    emojiRender(el, el._st);
    return true;
  },
});
