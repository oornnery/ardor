// Virtual table: only the visible rows, slices requested from Python.

// ---------------------------------------------------------------- virtual table

function dataTableListen(el) {
  const t = el._table;
  t.body.addEventListener("scroll", () => {
    t.head.scrollLeft = t.body.scrollLeft;
    if (el._raf) return;
    el._raf = requestAnimationFrame(() => {
      el._raf = null;
      UI.dataRows.fill(el);
    });
  });
  new ResizeObserver(() => UI.dataRows.gutter(t)).observe(t.body);
  t.body.addEventListener("keydown", (ev) => UI.dataRows.key(el, ev));
  t.layer.addEventListener("change", (ev) => {
    const row = ev.target.closest(".ui-table-row");
    if (!row || !ev.target.closest(".ui-table-check")) return;
    UI.emit(el._node.id, "check", [Number(row.dataset.row), ev.target.checked]);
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
      UI.dataRows.select(el, Number(row.dataset.index), true, false);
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
    el.style.setProperty("--tcols", UI.dataHead.cols(p, null));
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
      menu: p.actions ? UI.dataRows.actionsMenu(el, p.actions) : null,
      colmenu: p.filters != null ? UI.dataHead.colMenu() : null,
      dragged: false,
      st: {
        rows: new Map(),
        version: p.version,
        fetching: false,
        stale: false,
        gen: 0,
        count: p.count ?? 0,
        selected: p.selected ?? null,
        sort: p.sort || null,
        filters: p.filters || {},
        picks: p.picks || {},
        checked: new Set(p.checked || []),
        widths: null,
      },
    };
    if (el._table.menu) el.append(el._table.menu);
    if (el._table.colmenu) el.append(el._table.colmenu);
    dataTableListen(el);
    UI.dataRows.tips(el);
    el._fill = () => UI.dataRows.fill(el);
    return el;
  },
  mounted(el) {
    UI.dataHead.render(el);
    UI.dataHead.sync(el);
    // the mount has not yet attached the element to the document: measure and request the slice in the next microtask
    queueMicrotask(() => UI.dataRows.fill(el));
  },
  update(el, prop, value, _node) {
    const t = el._table;
    if (prop === "version" || prop === "count") {
      if (prop === "version") t.st.version = value;
      UI.dataRows.refresh(el);
      UI.dataHead.sync(el);
      UI.dataHead.syncAll(el);
      UI.dataRows.fill(el);
    } else if (prop === "row_height") {
      el.style.setProperty("--rowh", `${value || 40}px`);
      UI.dataRows.reset(el);
      UI.dataHead.sync(el);
      UI.dataRows.fill(el);
    } else if (prop === "selected") {
      t.st.selected = value ?? null;
      for (const row of t.st.rows.values()) UI.dataRows.flags(el, row);
      UI.dataHead.sync(el);
    } else if (prop === "checked" && value != null && t.all) {
      t.st.checked = new Set(value);
      for (const row of t.st.rows.values()) UI.dataRows.flags(el, row);
      UI.dataHead.syncAll(el);
    } else if (prop === "sort") {
      t.st.sort = value || null;
      UI.dataHead.render(el);
    } else if ((prop === "filters" || prop === "picks") && t.colmenu) {
      t.st[prop] = value || {};
      UI.dataHead.render(el);
    } else if (prop === "empty") {
      t.empty.textContent = value || "";
    } else return false;
    return true;
  },
});
