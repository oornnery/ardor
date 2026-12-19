// Dados: tabela virtual (só as linhas visíveis, fatias pedidas ao Python), lista, paginação, log e árvore.

const DATA_OVERSCAN = 8;
const DATA_MIN_COL = 56; // menor largura (px) ao arrastar a borda de uma coluna

// ---------------------------------------------------------------- tabela virtual

// Colunas do grid: [caixa de marcar] + colunas + [menu de ações]. `widths` vem do arrasto da borda.
function dataCols(p, widths) {
  const columns = p.columns || [];
  const parts = columns.map((col, i) => {
    const w = widths?.[i];
    if (w != null) return i === columns.length - 1 ? `minmax(${w}px, 1fr)` : `${w}px`;
    if (col.width == null) return "1fr";
    return typeof col.width === "number" ? `${col.width}px` : String(col.width);
  });
  if (p.checked != null) parts.unshift("2.5rem");
  if (p.actions) parts.push("3rem");
  return parts.join(" ") || "1fr";
}

function dataCheckbox(label) {
  const box = UI.h("input", "ui-checkbox");
  box.type = "checkbox";
  box.setAttribute("aria-label", label);
  return box;
}

function dataSortHead(el, cell, col) {
  const sort = el._table.st.sort;
  const dir = sort && sort[0] === col.name ? (sort[1] ? "descending" : "ascending") : "none";
  cell.setAttribute("aria-sort", dir);
  const btn = UI.h("button", "ui-table-sort");
  btn.type = "button";
  btn.append(UI.h("span", "", col.label));
  const icon = dir === "ascending" ? "arrowUp" : dir === "descending" ? "arrowDown" : "updown";
  const arrow = UI.glyph("span", "ui-table-arrow", icon, 14);
  arrow.setAttribute("aria-hidden", "true");
  btn.append(arrow);
  btn.addEventListener("click", () => {
    const now = el._table.st.sort;
    UI.emit(el._node.id, "sort", [col.name, now && now[0] === col.name ? !now[1] : false]);
  });
  cell.append(btn);
}

function dataResizeStart(el, index, ev) {
  const st = el._table.st;
  const cells = el._table.head.querySelectorAll("[data-col]");
  if (!st.widths) st.widths = [...cells].map((cell) => cell.getBoundingClientRect().width);
  const x0 = ev.clientX;
  const w0 = st.widths[index];
  const handle = ev.currentTarget;
  handle.setPointerCapture(ev.pointerId);
  const move = (e) => {
    st.widths[index] = Math.max(DATA_MIN_COL, w0 + e.clientX - x0);
    el.style.setProperty("--tcols", dataCols(el._node.p, st.widths));
  };
  const stop = () => {
    handle.removeEventListener("pointermove", move);
    handle.removeEventListener("pointerup", stop);
    handle.removeEventListener("pointercancel", stop);
  };
  handle.addEventListener("pointermove", move);
  handle.addEventListener("pointerup", stop);
  handle.addEventListener("pointercancel", stop);
}

function dataHeadCell(el, col, index, last) {
  const cell = UI.h("div", `ui-table-head-cell align-${col.align || "left"}`);
  cell.setAttribute("role", "columnheader");
  cell.dataset.col = String(index);
  if (col.sortable) dataSortHead(el, cell, col);
  else cell.append(UI.h("span", "", col.label));
  if (!last) {
    const grip = UI.h("span", "ui-table-resize");
    grip.setAttribute("aria-hidden", "true");
    grip.addEventListener("pointerdown", (ev) => dataResizeStart(el, index, ev));
    cell.append(grip);
  }
  return cell;
}

function dataTableHead(el) {
  const t = el._table;
  const p = el._node.p;
  const columns = p.columns || [];
  t.head.replaceChildren();
  t.all = null;
  if (p.checked != null) {
    const cell = UI.h("div", "ui-table-head-cell ui-table-check");
    cell.setAttribute("role", "columnheader");
    t.all = dataCheckbox("Selecionar todas as linhas");
    t.all.addEventListener("change", () => UI.emit(el._node.id, "check_all", t.all.checked));
    cell.append(t.all);
    t.head.append(cell);
  }
  columns.forEach((col, i) => {
    t.head.append(dataHeadCell(el, col, i, i === columns.length - 1));
  });
  if (p.actions) {
    const cell = UI.h("div", "ui-table-head-cell");
    cell.setAttribute("role", "columnheader");
    cell.setAttribute("aria-label", "Ações");
    t.head.append(cell);
  }
  dataTableSyncAll(el);
}

// A caixa do cabeçalho: marcada se todas as linhas da tabela estão marcadas, mista se só algumas.
function dataTableSyncAll(el) {
  const box = el._table.all;
  if (!box) return;
  const p = el._node.p;
  const n = (p.checked || []).length;
  const count = Number(p.count) || 0;
  box.checked = count > 0 && n === count;
  box.indeterminate = n > 0 && n < count;
  if (box.indeterminate) box.setAttribute("aria-checked", "mixed");
  else box.removeAttribute("aria-checked");
}

function dataTableSync(el) {
  const t = el._table;
  const p = el._node.p;
  const count = Math.max(0, Number(p.count) || 0);
  const rowh = Number(p.row_height) || 40;
  t.st.count = count;
  t.spacer.style.height = `${count * rowh}px`;
  t.empty.hidden = count > 0;
  t.empty.textContent = p.empty || "";
  el.setAttribute("aria-rowcount", String(count + 1));
  if (t.st.selected != null && t.st.selected < count) {
    t.body.setAttribute("aria-activedescendant", `ui-tr-${el._node.id}-${t.st.selected}`);
  } else t.body.removeAttribute("aria-activedescendant");
}

// Linha escolhida (clique/Enter) e linha marcada (caixa) têm aparência própria; as duas valem aria-selected.
function dataRowFlags(el, row) {
  const st = el._table.st;
  const picked = st.selected === Number(row.dataset.index);
  const checked = st.checked.has(Number(row.dataset.id));
  row.classList.toggle("selected", picked);
  row.classList.toggle("checked", checked);
  row.setAttribute("aria-selected", String(picked || checked));
  const box = row.querySelector(".ui-table-check input");
  if (box) box.checked = checked;
}

function dataTableCell(col, value) {
  const cell = UI.h("div", `ui-table-cell align-${col.align || "left"}`);
  cell.setAttribute("role", "gridcell");
  if (value && typeof value === "object") cell.append(UI.h("span", `ui-badge ${value.tone || "default"}`, value.t));
  else cell.textContent = value ?? "";
  return cell;
}

function dataTableRow(el, index, cells) {
  const p = el._node.p;
  const rowh = Number(p.row_height) || 40;
  const data = cells && typeof cells === "object" ? cells : {};
  const row = UI.h("div", "ui-table-row");
  row.id = `ui-tr-${el._node.id}-${index}`;
  row.dataset.index = String(index);
  row.dataset.id = String(data._id ?? index);
  row.setAttribute("role", "row");
  row.setAttribute("aria-rowindex", String(index + 2));
  row.style.top = `${index * rowh}px`;
  row.style.height = `${rowh}px`;
  if (p.checked != null) {
    const cell = UI.h("div", "ui-table-cell ui-table-check");
    cell.setAttribute("role", "gridcell");
    cell.append(dataCheckbox(`Selecionar linha ${index + 1}`));
    row.append(cell);
  }
  for (const col of p.columns || []) row.append(dataTableCell(col, data[col.name]));
  if (p.actions) {
    const cell = UI.h("div", "ui-table-cell ui-table-actions");
    cell.setAttribute("role", "gridcell");
    const btn = UI.h("button", "ui-button ghost icon-only sm ui-table-actions-btn");
    btn.type = "button";
    btn.setAttribute("aria-label", `Ações da linha ${index + 1}`);
    btn.setAttribute("aria-haspopup", "menu");
    if (p.actions_icon) btn.append(UI.icon(p.actions_icon, 16));
    cell.append(btn);
    row.append(cell);
  }
  dataRowFlags(el, row);
  return row;
}

// Um menu só por tabela: o ⋯ de cada linha o abre e guarda a linha em `panel._row`.
function dataActionsMenu(el, items) {
  const panel = UI.h("div", "ui-menu");
  panel.setAttribute("popover", "auto");
  panel.setAttribute("role", "menu");
  panel._items = [];
  for (const item of items) {
    if (item.sep || item.label != null) continue;
    const btn = UI.h("button", `ui-menu-item${item.destructive ? " destructive" : ""}`);
    btn.type = "button";
    btn.setAttribute("role", "menuitem");
    btn.tabIndex = -1;
    btn.disabled = !!item.disabled;
    if (item.icon) btn.append(UI.icon(item.icon, 14));
    btn.append(UI.h("span", "ui-menu-text", item.text));
    btn.addEventListener("click", () => {
      panel.hidePopover();
      panel._trigger?.focus();
      UI.emit(el._node.id, "action", [panel._row, item.i]);
    });
    panel.append(btn);
    panel._items.push(btn);
  }
  panel.addEventListener("keydown", (ev) => menuKeydown(panel, ev));
  panel.addEventListener("toggle", (ev) => {
    const open = ev.newState === "open";
    panel._trigger?.setAttribute("aria-expanded", String(open));
    if (!open) return;
    positionPanel(panel, panel._trigger);
    focusFirstItem(panel);
  });
  return panel;
}

function dataTableReset(el) {
  const t = el._table;
  t.st.gen += 1;
  t.st.fetching = false;
  for (const row of t.st.rows.values()) row.remove();
  t.st.rows.clear();
  t.layer.replaceChildren();
}

function dataTableFill(el) {
  if (!el._node || !el.isConnected) return;
  const t = el._table;
  const st = t.st;
  const p = el._node.p;
  const rowh = Number(p.row_height) || 40;
  const count = Math.max(0, Number(p.count) || 0);
  t.spacer.style.height = `${count * rowh}px`;
  const viewTop = t.body.scrollTop;
  const viewH = t.body.clientHeight || 480;
  const first = Math.max(0, Math.floor(viewTop / rowh) - DATA_OVERSCAN);
  const last = Math.min(count, Math.ceil((viewTop + viewH) / rowh) + DATA_OVERSCAN);
  for (const [i, row] of st.rows) {
    if (i < first || i >= last) {
      row.remove();
      st.rows.delete(i);
    }
  }
  const missing = [];
  for (let i = first; i < last; i++) if (!st.rows.has(i)) missing.push(i);
  if (!missing.length || st.fetching) return;
  st.fetching = true;
  const gen = st.gen;
  const start = missing[0];
  const end = missing[missing.length - 1] + 1;
  Promise.resolve(UI.transport.rows(el._node.id, start, end))
    .then((data) => {
      if (gen !== st.gen || !el.isConnected) return;
      st.fetching = false;
      if (data && Number.isInteger(data.count) && data.count !== Number(el._node.p.count)) {
        // o servidor corrigiu a contagem: espera o próximo patch ou pede de novo com o total certo
        st.count = data.count;
      }
      if (data && Array.isArray(data.rows)) {
        data.rows.forEach((cells, k) => {
          const index = start + k;
          if (index >= count || st.rows.has(index)) return;
          const row = dataTableRow(el, index, cells);
          t.layer.append(row);
          st.rows.set(index, row);
        });
      }
      dataTableFill(el);
    })
    .catch(() => {
      st.fetching = false;
    });
}

function dataTableSelect(el, index, emitPick, scroll) {
  const t = el._table;
  const st = t.st;
  const count = Math.max(0, Number(el._node.p.count) || 0);
  if (!Number.isInteger(index) || index < 0 || index >= count) return;
  st.selected = index;
  for (const row of st.rows.values()) dataRowFlags(el, row);
  if (scroll) {
    const rowh = Number(el._node.p.row_height) || 40;
    const top = index * rowh;
    const bottom = top + rowh;
    if (top < t.body.scrollTop) t.body.scrollTop = top;
    else if (bottom > t.body.scrollTop + t.body.clientHeight) t.body.scrollTop = bottom - t.body.clientHeight;
  }
  if (emitPick) {
    // espera o patch de seleção? não: o índice é válido agora; a seleção visual já foi feita
    dataTableSync(el);
    UI.emit(el._node.id, "pick", index);
  } else dataTableFill(el);
}

function dataTableKey(el, ev) {
  const t = el._table;
  const st = t.st;
  if (ev.target !== t.body) return; // teclas dos botões e caixas dentro das linhas são deles
  const count = Math.max(0, Number(el._node.p.count) || 0);
  if (!count) return;
  const page = Math.max(1, Math.floor((t.body.clientHeight || 400) / (Number(el._node.p.row_height) || 40)));
  const cur = st.selected == null ? null : st.selected;
  let next = null;
  if (ev.key === "ArrowDown") next = cur == null ? 0 : Math.min(count - 1, cur + 1);
  else if (ev.key === "ArrowUp") next = cur == null ? count - 1 : Math.max(0, cur - 1);
  else if (ev.key === "Home") next = 0;
  else if (ev.key === "End") next = count - 1;
  else if (ev.key === "PageDown") next = Math.min(count - 1, (cur ?? 0) + page);
  else if (ev.key === "PageUp") next = Math.max(0, (cur ?? 0) - page);
  else if (ev.key === "Enter") {
    if (cur == null) return;
    ev.preventDefault();
    UI.emit(el._node.id, "pick", cur);
    return;
  } else if (ev.key === " " && cur != null && el._node.p.checked != null) {
    const id = Number(st.rows.get(cur)?.dataset.id);
    ev.preventDefault();
    if (Number.isInteger(id)) UI.emit(el._node.id, "check", [id, !st.checked.has(id)]);
    return;
  } else return;
  ev.preventDefault();
  dataTableSelect(el, next, false, true);
}

function dataTableListen(el) {
  const t = el._table;
  t.body.addEventListener("scroll", () => {
    t.head.scrollLeft = t.body.scrollLeft;
    if (el._raf) return;
    el._raf = requestAnimationFrame(() => {
      el._raf = null;
      dataTableFill(el);
    });
  });
  t.body.addEventListener("keydown", (ev) => dataTableKey(el, ev));
  t.layer.addEventListener("change", (ev) => {
    const row = ev.target.closest(".ui-table-row");
    if (!row || !ev.target.closest(".ui-table-check")) return;
    UI.emit(el._node.id, "check", [Number(row.dataset.id), ev.target.checked]);
  });
  t.layer.addEventListener("click", (ev) => {
    const row = ev.target.closest(".ui-table-row");
    if (!row || row.parentElement !== t.layer) return;
    const more = ev.target.closest(".ui-table-actions-btn");
    if (more && t.menu) {
      t.menu._trigger = more;
      t.menu._row = Number(row.dataset.index);
      t.menu.showPopover();
    } else if (!ev.target.closest(".ui-table-check")) {
      t.body.focus({ preventScroll: true });
      dataTableSelect(el, Number(row.dataset.index), true, false);
    }
  });
}

UI.kind("table", {
  leaf: true,
  create(node) {
    const p = node.p;
    const el = UI.h("div", `ui-table${p.fit ? " fit" : ""}`);
    el.setAttribute("role", "grid");
    if (p.label) el.setAttribute("aria-label", p.label);
    if (p.checked != null) el.setAttribute("aria-multiselectable", "true");
    el.setAttribute("aria-colcount", String((p.columns || []).length + (p.checked != null) + !!p.actions));
    el.style.setProperty("--tcols", dataCols(p, null));
    el.style.setProperty("--rowh", `${p.row_height || 40}px`);
    const head = UI.h("div", "ui-table-head");
    head.setAttribute("role", "row");
    head.setAttribute("aria-rowindex", "1");
    const body = UI.h("div", "ui-table-body");
    body.setAttribute("role", "rowgroup");
    body.tabIndex = 0;
    const spacer = UI.h("div", "ui-table-spacer");
    const layer = UI.h("div", "ui-table-layer");
    body.append(spacer, layer);
    const empty = UI.h("div", "ui-table-empty", p.empty || "");
    el.append(head, body, empty);
    el._table = {
      head,
      body,
      spacer,
      layer,
      empty,
      all: null,
      menu: p.actions ? dataActionsMenu(el, p.actions) : null,
      st: {
        rows: new Map(),
        version: p.version,
        fetching: false,
        gen: 0,
        count: p.count ?? 0,
        selected: p.selected ?? null,
        sort: p.sort || null,
        checked: new Set(p.checked || []),
        widths: null,
      },
    };
    if (el._table.menu) el.append(el._table.menu);
    dataTableListen(el);
    el._fill = () => dataTableFill(el);
    return el;
  },
  mounted(el) {
    dataTableHead(el);
    dataTableSync(el);
    // a montagem ainda não ligou o elemento ao documento: mede e pede a fatia no próximo microtask
    queueMicrotask(() => dataTableFill(el));
  },
  update(el, prop, value, _node) {
    const t = el._table;
    if (prop === "version" || prop === "count") {
      if (prop === "version") t.st.version = value;
      dataTableReset(el);
      dataTableSync(el);
      dataTableSyncAll(el);
      dataTableFill(el);
    } else if (prop === "row_height") {
      el.style.setProperty("--rowh", `${value || 40}px`);
      dataTableReset(el);
      dataTableSync(el);
      dataTableFill(el);
    } else if (prop === "selected") {
      t.st.selected = value ?? null;
      for (const row of t.st.rows.values()) dataRowFlags(el, row);
      dataTableSync(el);
    } else if (prop === "checked" && value != null && t.all) {
      t.st.checked = new Set(value);
      for (const row of t.st.rows.values()) dataRowFlags(el, row);
      dataTableSyncAll(el);
    } else if (prop === "sort") {
      t.st.sort = value || null;
      dataTableHead(el);
    } else if (prop === "empty") {
      t.empty.textContent = value || "";
    } else return false;
    return true;
  },
});

// ---------------------------------------------------------------- lista, paginação e log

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
      if (!item || item.parentElement !== el) return;
      pick(Number(item.dataset.index), true);
    });
    el.addEventListener("keydown", (ev) => {
      const all = items();
      if (!all.length) return;
      const indices = all.map((item) => Number(item.dataset.index));
      const at = indices.indexOf(el._list.selected);
      if (ev.key === "ArrowDown" || ev.key === "ArrowUp") {
        ev.preventDefault();
        const delta = ev.key === "ArrowDown" ? 1 : -1;
        const next =
          at < 0 ? (delta > 0 ? 0 : indices.length - 1) : Math.max(0, Math.min(indices.length - 1, at + delta));
        pick(indices[next], false);
      } else if (ev.key === "Home" || ev.key === "End") {
        ev.preventDefault();
        pick(indices[ev.key === "Home" ? 0 : indices.length - 1], false);
      } else if ((ev.key === "Enter" || ev.key === " ") && el._list.selected != null) {
        ev.preventDefault();
        UI.emit(el._node.id, "pick", el._list.selected);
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
    return el;
  },
});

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
  add("left", page - 1, "Página anterior", page <= 1, false);
  for (const item of dataPageList(page, pages)) {
    if (item === "…") {
      const dots = UI.h("span", "ui-page-dots", "…");
      dots.setAttribute("aria-hidden", "true");
      el.append(dots);
    } else add(String(item), item, null, false, item === page);
  }
  add("right", page + 1, "Próxima página", page >= pages, false);
}

UI.kind("pagination", {
  leaf: true,
  create(_node) {
    const el = UI.h("nav", "ui-pagination");
    el.setAttribute("aria-label", "Paginação");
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

UI.kind("log", {
  leaf: true,
  create(node) {
    const el = UI.h("div", "ui-log");
    el.setAttribute("role", "log");
    el.setAttribute("aria-live", "polite");
    el.tabIndex = 0;
    el._paint = (lines) => {
      el.replaceChildren();
      for (const line of lines || []) el.append(UI.h("div", "ui-log-line", line));
      if (node.p.follow !== false) {
        queueMicrotask(() => {
          el.scrollTop = el.scrollHeight;
        });
      }
    };
    el._paint(node.p.lines || []);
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

// ---------------------------------------------------------------- árvore (ARIA tree)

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

function dataTreeRow(_el, st, key, entry) {
  const item = entry.item;
  const hasKids = (item.children || []).length > 0;
  const open = st.expanded.has(key);
  const row = UI.h("div", "ui-tree-item");
  row.dataset.key = key;
  row.setAttribute("role", "treeitem");
  row.setAttribute("aria-level", String(entry.level));
  row.setAttribute("aria-selected", String(st.selected === key));
  row.classList.toggle("selected", st.selected === key);
  row.tabIndex = key === st.active ? 0 : -1;
  row.style.setProperty("--level", String(entry.level - 1));
  if (hasKids) row.setAttribute("aria-expanded", String(open));
  const caret = hasKids
    ? UI.glyph("span", "ui-tree-caret", open ? "down" : "right", 14)
    : UI.h("span", "ui-tree-caret");
  caret.setAttribute("aria-hidden", "true");
  row.append(caret, UI.h("span", "ui-tree-label", item.label || ""));
  return row;
}

function dataTreeRender(el, st) {
  const hadFocus = el.contains(document.activeElement);
  const visible = dataTreeVisible(st);
  if (st.active == null || !visible.includes(st.active)) st.active = visible[0] || null;
  el.replaceChildren();
  for (const key of visible) el.append(dataTreeRow(el, st, key, st.index.get(key)));
  if (hadFocus && st.active) {
    const cur = [...el.children].find((row) => row.dataset.key === st.active);
    cur?.focus();
  }
}

function dataTreeMove(el, st, key) {
  if (!key) return;
  st.active = key;
  for (const row of el.children) row.tabIndex = row.dataset.key === key ? 0 : -1;
  const cur = [...el.children].find((row) => row.dataset.key === key);
  cur?.focus();
}

function dataTreeSelect(el, st, key) {
  st.selected = key;
  st.active = key;
  for (const row of el.children) {
    const on = row.dataset.key === key;
    row.classList.toggle("selected", on);
    row.setAttribute("aria-selected", String(on));
    row.tabIndex = on ? 0 : -1;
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
    const el = UI.h("div", "ui-tree");
    el.setAttribute("role", "tree");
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
      if (!row || row.parentElement !== el) return;
      const key = row.dataset.key;
      const entry = st.index.get(key);
      if (!entry) return;
      const hasKids = (entry.item.children || []).length > 0;
      if (ev.target.closest(".ui-tree-caret") && hasKids) dataTreeToggle(el, st, key, !st.expanded.has(key));
      else dataTreeSelect(el, st, key);
      const cur = [...el.children].find((item) => item.dataset.key === key);
      cur?.focus();
    });
    el.addEventListener("keydown", (ev) => {
      const row = ev.target.closest(".ui-tree-item");
      if (!row) return;
      const key = row.dataset.key;
      const entry = st.index.get(key);
      if (!entry) return;
      const visible = dataTreeVisible(st);
      const at = visible.indexOf(key);
      const hasKids = (entry.item.children || []).length > 0;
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
    dataTreeRender(el, st);
    return el;
  },
  update(el, prop, value) {
    const st = el._tree;
    if (prop === "expanded") {
      st.expanded = new Set((value || []).map(String));
      dataTreeRender(el, st);
    } else if (prop === "selected") {
      st.selected = value != null ? String(value) : null;
      if (st.selected) st.active = st.selected;
      for (const row of el.children) {
        const on = row.dataset.key === st.selected;
        row.classList.toggle("selected", on);
        row.setAttribute("aria-selected", String(on));
        row.tabIndex = row.dataset.key === st.active ? 0 : -1;
      }
    } else return false;
    return true;
  },
});
