// Data: list, pagination, log and tree.

// ---------------------------------------------------------------- list, pagination and log

const TYPEAHEAD_MS = 700; // pause that resets what was typed

// Finds the enabled item that starts with what was typed; the same letter repeated steps item by item.
function listTypeahead(el, all, key, at) {
  const st = el._list;
  clearTimeout(st.typedTimer);
  st.typed = (st.typed || "") + key.toLowerCase();
  st.typedTimer = setTimeout(() => {
    st.typed = "";
  }, TYPEAHEAD_MS);
  const word = [...st.typed].every((c) => c === st.typed[0]) ? st.typed[0] : st.typed;
  const from = word.length === 1 ? at + 1 : Math.max(at, 0);
  for (let i = 0; i < all.length; i++) {
    const pos = (from + i) % all.length;
    if (all[pos].textContent.trim().toLowerCase().startsWith(word)) return pos;
  }
  return -1;
}

UI.kind("list", {
  create(node) {
    const el = UI.h("div", "ui-list");
    el.setAttribute("role", "listbox");
    el.tabIndex = 0;
    if (node.p.label) el.setAttribute("aria-label", node.p.label);
    el._list = { selected: node.p.selected ?? null };
    const items = () => [...el.querySelectorAll(":scope > .ui-list-item")];
    const sync = () => {
      const sel = el._list.selected;
      let current = null;
      for (const item of items()) {
        const on = sel != null && Number(item.dataset.index) === sel;
        item.classList.toggle("selected", on);
        item.setAttribute("aria-selected", String(on));
        if (on) current = item;
      }
      if (current) el.setAttribute("aria-activedescendant", current.id);
      else el.removeAttribute("aria-activedescendant");
    };
    const pick = (index, emit) => {
      el._list.selected = index;
      sync();
      const cur = items().find((item) => Number(item.dataset.index) === index);
      cur?.scrollIntoView({ block: "nearest" });
      if (emit) UI.emit(el._node.id, "pick", index);
    };
    el._list.sync = sync;
    el.addEventListener("click", (ev) => {
      const item = ev.target.closest(".ui-list-item");
      if (!item || item.parentElement !== el || item.classList.contains("disabled")) return;
      pick(Number(item.dataset.index), true);
    });
    el.addEventListener("keydown", (ev) => {
      const all = items().filter((item) => !item.classList.contains("disabled"));
      if (!all.length) return;
      const indices = all.map((item) => Number(item.dataset.index));
      const at = indices.indexOf(el._list.selected);
      const last = indices.length - 1;
      const page = Math.max(1, Math.floor(el.clientHeight / (all[0].offsetHeight || 1)) - 1);
      const move = (from, delta) => pick(indices[Math.max(0, Math.min(last, from + delta))], false);
      if (ev.key === "ArrowDown" || ev.key === "ArrowUp") {
        ev.preventDefault();
        const delta = ev.key === "ArrowDown" ? 1 : -1;
        move(at < 0 ? (delta > 0 ? -1 : last + 1) : at, delta);
      } else if (ev.key === "PageDown" || ev.key === "PageUp") {
        ev.preventDefault();
        const delta = ev.key === "PageDown" ? page : -page;
        move(at < 0 ? (delta > 0 ? -1 : last + 1) : at, delta);
      } else if (ev.key === "Home" || ev.key === "End") {
        ev.preventDefault();
        pick(indices[ev.key === "Home" ? 0 : last], false);
      } else if ((ev.key === "Enter" || ev.key === " ") && !el._list.typed && at >= 0) {
        ev.preventDefault();
        UI.emit(el._node.id, "pick", el._list.selected);
      } else if (ev.key.length === 1 && !ev.ctrlKey && !ev.metaKey && !ev.altKey) {
        ev.preventDefault();
        const found = listTypeahead(el, all, ev.key, at);
        if (found >= 0) pick(indices[found], false);
      }
    });
    return el;
  },
  mounted(el) {
    el._list.sync();
  },
  update(el, prop, value) {
    if (prop !== "selected") return false;
    el._list.selected = value ?? null;
    el._list.sync();
    return true;
  },
});

UI.kind("listitem", {
  create(node) {
    const el = UI.h("div", "ui-list-item");
    el.id = `ui-li-${node.id}`;
    el.dataset.index = String(node.p.index ?? 0);
    el.setAttribute("role", "option");
    el.setAttribute("aria-selected", "false");
    if (node.p.disabled) {
      el.classList.add("disabled");
      el.setAttribute("aria-disabled", "true");
    }
    return el;
  },
});

// Lucide ellipsis icon: a font "…" sits on the baseline and does not center
const PAGE_DOTS = '<circle cx="12" cy="12" r="1"/><circle cx="19" cy="12" r="1"/><circle cx="5" cy="12" r="1"/>';

function dataPageList(page, pages) {
  if (pages <= 7) return Array.from({ length: pages }, (_, i) => i + 1);
  const out = [1];
  const start = Math.max(2, page - 1);
  const end = Math.min(pages - 1, page + 1);
  if (start > 2) out.push("…");
  for (let p = start; p <= end; p++) out.push(p);
  if (end < pages - 1) out.push("…");
  out.push(pages);
  return out;
}

function dataPaginationRender(el) {
  const p = el._node.p;
  const page = Number(p.page) || 1;
  const pages = Math.max(1, Number(p.pages) || 1);
  el.replaceChildren();
  const add = (text, target, aria, disabled, current) => {
    const cls = `ui-pagination-item${current ? " active" : ""}${aria ? " nav" : ""}`;
    const btn = aria ? UI.glyph("button", cls, text) : UI.h("button", cls, text);
    btn.type = "button";
    if (aria) btn.setAttribute("aria-label", aria);
    if (current) btn.setAttribute("aria-current", "page");
    btn.disabled = !!disabled;
    btn.dataset.page = String(target);
    el.append(btn);
  };
  add("left", page - 1, UI.t("pagination.previous"), page <= 1, false);
  for (const item of dataPageList(page, pages)) {
    if (item === "…") {
      const dots = UI.h("span", "ui-page-dots");
      dots.setAttribute("aria-hidden", "true");
      dots.append(UI.icon(PAGE_DOTS, 16));
      el.append(dots);
    } else add(String(item), item, null, false, item === page);
  }
  add("right", page + 1, UI.t("pagination.next"), page >= pages, false);
}

UI.kind("pagination", {
  leaf: true,
  create(_node) {
    const el = UI.h("nav", "ui-pagination");
    el.setAttribute("aria-label", UI.t("pagination.label"));
    el.addEventListener("click", (ev) => {
      const btn = ev.target.closest("button[data-page]");
      if (!btn || btn.disabled) return;
      const page = Number(btn.dataset.page);
      if (page === el._node.p.page) return;
      UI.emit(el._node.id, "change", page);
    });
    return el;
  },
  mounted(el) {
    dataPaginationRender(el);
  },
  update(el, prop) {
    if (prop !== "page" && prop !== "pages") return false;
    dataPaginationRender(el);
    return true;
  },
});

const LOG_END_SLACK_PX = 24;

UI.kind("log", {
  leaf: true,
  create(node) {
    const el = UI.h("div", "ui-log");
    el.setAttribute("role", "log");
    el.setAttribute("aria-live", "polite");
    el.tabIndex = 0;
    el._paint = (lines) => {
      // only follows if it was already at the end (or it is the first paint); whoever scrolled up to read is not pulled
      const atEnd = el._painted !== true || el.scrollHeight - el.scrollTop - el.clientHeight < LOG_END_SLACK_PX;
      el._painted = true;
      el.replaceChildren();
      for (const line of lines || []) el.append(UI.h("div", "ui-log-line", line));
      if (node.p.follow !== false && atEnd) {
        queueMicrotask(() => {
          el.scrollTop = el.scrollHeight;
        });
      }
    };
    el._paint(node.p.lines || []);
    UI.watchScroll(el, node.id);
    return el;
  },
  update(el, prop, value, node) {
    if (prop === "lines") el._paint(value || []);
    else if (prop === "follow") {
      if (node.p.follow !== false) {
        queueMicrotask(() => {
          el.scrollTop = el.scrollHeight;
        });
      }
    } else return false;
    return true;
  },
});

// ---------------------------------------------------------------- tree (ARIA tree)

function dataTreeIndex(nodes) {
  const map = new Map();
  const walk = (items, parent, level) => {
    for (const item of items || []) {
      const key = String(item.id);
      map.set(key, { item, parent, level });
      walk(item.children, key, level + 1);
    }
  };
  walk(nodes, null, 1);
  return map;
}

function dataTreeVisible(st) {
  const out = [];
  const roots = [];
  for (const [key, entry] of st.index) if (entry.parent == null) roots.push(key);
  const walk = (key) => {
    const entry = st.index.get(key);
    out.push(key);
    const kids = entry.item.children || [];
    if (kids.length && st.expanded.has(key)) for (const kid of kids) walk(String(kid.id));
  };
  for (const key of roots) walk(key);
  return out;
}

function dataTreeKids(item) {
  return (item.children || []).length > 0 || item.lazy === true;
}

function dataTreeRow(el, st, key, entry) {
  const item = entry.item;
  const hasKids = dataTreeKids(item);
  const open = st.expanded.has(key);
  const row = UI.h("div", "ui-tree-item");
  row.dataset.key = key;
  row.setAttribute("role", "treeitem");
  row.setAttribute("aria-level", String(entry.level));
  row.setAttribute("aria-selected", String(st.selected === key));
  row.classList.toggle("selected", st.selected === key);
  row.style.setProperty("--level", String(entry.level - 1));
  if (hasKids) row.setAttribute("aria-expanded", String(open));
  const caret = hasKids
    ? UI.glyph("span", "ui-tree-caret", open ? "down" : "right", 14)
    : UI.h("span", "ui-tree-caret");
  caret.setAttribute("aria-hidden", "true");
  row.append(caret);
  if (item.icon) row.append(UI.icon(item.icon, 14));
  row.append(UI.h("span", "ui-tree-label", item.label || ""));
  if (el._node.p.actions_icon && (item.actions ?? el._node.p.actions)) row.append(treeActionButton(el, key, item));
  dataTreeTab(row, key === st.active);
  if (hasKids && open && item.loading) row.setAttribute("aria-busy", "true");
  return row;
}

function dataTreeLoadingRow(entry) {
  const row = UI.h("div", "ui-tree-item ui-tree-loading");
  row.setAttribute("aria-hidden", "true");
  row.style.setProperty("--level", String(entry.level));
  row.append(UI.h("span", "ui-tree-caret"), UI.h("span", "ui-spinner"));
  return row;
}

function dataTreeRender(el, st) {
  const hadFocus = el.contains(document.activeElement);
  const visible = dataTreeVisible(st);
  if (st.active == null || !visible.includes(st.active)) st.active = visible[0] || null;
  el.replaceChildren();
  for (const key of visible) {
    const entry = st.index.get(key);
    el.append(dataTreeRow(el, st, key, entry));
    if (entry.item.loading && st.expanded.has(key)) el.append(dataTreeLoadingRow(entry));
  }
  if (hadFocus && st.active) {
    const cur = [...el.children].find((row) => row.dataset.key === st.active);
    cur?.focus();
  }
}

// The active row is the tree's tab stop; its ⋯ action is the next one.
function dataTreeTab(row, on) {
  row.tabIndex = on ? 0 : -1;
  const action = row.querySelector(":scope > .ui-tree-action");
  if (action) action.tabIndex = on ? 0 : -1;
}

function dataTreeMove(el, st, key) {
  if (!key) return;
  st.active = key;
  for (const row of el.querySelectorAll(":scope > .ui-tree-item")) dataTreeTab(row, row.dataset.key === key);
  const cur = [...el.children].find((row) => row.dataset.key === key);
  cur?.focus();
}

function dataTreeSelect(el, st, key) {
  st.selected = key;
  st.active = key;
  for (const row of el.querySelectorAll(":scope > .ui-tree-item")) {
    const on = row.dataset.key === key;
    row.classList.toggle("selected", on);
    row.setAttribute("aria-selected", String(on));
    dataTreeTab(row, on);
  }
  UI.emit(el._node.id, "pick", key);
}

function dataTreeToggle(el, st, key, open) {
  if (open) st.expanded.add(key);
  else st.expanded.delete(key);
  st.active = key;
  dataTreeRender(el, st);
  const cur = [...el.children].find((row) => row.dataset.key === key);
  cur?.focus();
  UI.emit(el._node.id, "toggle", [key, open]);
}

UI.kind("tree", {
  create(node) {
    const p = node.p;
    const el = UI.h("div", `ui-tree${p.variant === "flush" ? " flush" : ""}`);
    el.setAttribute("role", "tree");
    if (p.max_height != null) el.style.maxHeight = UI.size(p.max_height);
    el.tabIndex = -1;
    if (p.label) el.setAttribute("aria-label", p.label);
    const st = {
      index: dataTreeIndex(p.nodes || []),
      expanded: new Set((p.expanded || []).map(String)),
      selected: p.selected != null ? String(p.selected) : null,
      active: p.selected != null ? String(p.selected) : null,
    };
    el._tree = st;
    el.addEventListener("click", (ev) => {
      const row = ev.target.closest(".ui-tree-item");
      if (!row || row.parentElement !== el || el._dragged || ev.target.closest(".ui-tree-action")) return;
      const key = row.dataset.key;
      const entry = st.index.get(key);
      if (!entry) return;
      const hasKids = dataTreeKids(entry.item);
      if (ev.target.closest(".ui-tree-caret") && hasKids) dataTreeToggle(el, st, key, !st.expanded.has(key));
      else dataTreeSelect(el, st, key);
      const cur = [...el.children].find((item) => item.dataset.key === key);
      cur?.focus();
    });
    el.addEventListener("keydown", (ev) => {
      const row = ev.target.closest(".ui-tree-item");
      if (!row || ev.target !== row) return; // the ⋯ action keeps its own keys
      const key = row.dataset.key;
      const entry = st.index.get(key);
      if (!entry) return;
      if (treeKey(el, key, ev)) return ev.preventDefault();
      const visible = dataTreeVisible(st);
      const at = visible.indexOf(key);
      const hasKids = dataTreeKids(entry.item);
      const open = st.expanded.has(key);
      let handled = true;
      if (ev.key === "ArrowDown") dataTreeMove(el, st, visible[Math.min(visible.length - 1, at + 1)]);
      else if (ev.key === "ArrowUp") dataTreeMove(el, st, visible[Math.max(0, at - 1)]);
      else if (ev.key === "Home") dataTreeMove(el, st, visible[0]);
      else if (ev.key === "End") dataTreeMove(el, st, visible[visible.length - 1]);
      else if (ev.key === "ArrowRight") {
        if (hasKids && !open) dataTreeToggle(el, st, key, true);
        else if (hasKids && open) dataTreeMove(el, st, visible[at + 1]);
        else handled = false;
      } else if (ev.key === "ArrowLeft") {
        if (hasKids && open) dataTreeToggle(el, st, key, false);
        else if (entry.parent) dataTreeMove(el, st, entry.parent);
        else handled = false;
      } else if (ev.key === "Enter" || ev.key === " ") dataTreeSelect(el, st, key);
      else handled = false;
      if (handled) ev.preventDefault();
    });
    el.addEventListener("focusin", (ev) => {
      // a row focused by the pointer or a script becomes the tab stop, and its ⋯ action the next one
      const key = ev.target.parentElement === el ? ev.target.dataset.key : undefined;
      if (key && key !== st.active) dataTreeMove(el, st, key);
    });
    el.addEventListener("contextmenu", (ev) => treeContextMenu(el, ev));
    if (p.movable) el.addEventListener("pointerdown", (ev) => treeDrag(el, ev));
    el._node = node; // the rows read the props (the ⋯ action) before UI.build sets it
    dataTreeRender(el, st);
    return el;
  },
  update(el, prop, value) {
    const st = el._tree;
    if (prop === "nodes") {
      st.index = dataTreeIndex(value || []);
      dataTreeRender(el, st);
    } else if (prop === "expanded") {
      st.expanded = new Set((value || []).map(String));
      dataTreeRender(el, st);
    } else if (prop === "selected") {
      st.selected = value != null ? String(value) : null;
      if (st.selected) st.active = st.selected;
      for (const row of el.querySelectorAll(":scope > .ui-tree-item")) {
        const on = row.dataset.key === st.selected;
        row.classList.toggle("selected", on);
        row.setAttribute("aria-selected", String(on));
        dataTreeTab(row, row.dataset.key === st.active);
      }
    } else return false;
    return true;
  },
});
